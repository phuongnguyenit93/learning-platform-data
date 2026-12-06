# Processing Flow from Submitting a Manifest to Running Pods Serving Traffic

A Kubernetes manifest file is only a **declaration of desired state**. From running `kubectl apply` until users receive an HTTP response, many cluster components must coordinate: **kube-apiserver** receives the request, **controllers** create dependent resources, the **scheduler** chooses a node, **kubelet** launches containers, and networking components update paths to Ready Pods.

Within the **Cluster Architecture** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, understanding this flow underpins deploying, updating, monitoring, and troubleshooting workloads under desired-state principles. This lesson centers on a **Deployment + Service** example while pinpointing where networking, storage, scheduling, RBAC, and autoscaling participate. The goal is not merely "getting a Pod running," but knowing **who does what, which signals confirm each stage succeeded, and where real traffic flows**.

After studying this, you can:

- Describe the journey from manifest, API request, and etcd storage to Deployment, ReplicaSet, and Pods.
- Distinguish the roles of controller-manager, scheduler, kubelet, container runtime, CNI, CSI, CoreDNS, and the Service execution layer.
- Explain why a `Running` Pod is not necessarily `Ready` and why a Service can exist without yet serving successful requests.
- Use `kubectl` to determine whether an issue lies in resource creation, scheduling, container startup, readiness, or the traffic path.

## 1. Architecture map: control plane and data plane

Kubernetes has two primary groups of components:

| Group | Component | Role in the flow |
| --- | --- | --- |
| **Control plane** | `kube-apiserver` | Gateway for reading/writing resources; enforces authentication, authorization, admission, and validation |
| **Control plane** | `etcd` | Key-value data store persisting cluster API state; standard components interact via the API server, not directly with etcd |
| **Control plane** | `kube-controller-manager` | Runs control loops, including Deployment/ReplicaSet and other controllers driving reality toward desired state |
| **Control plane** | `kube-scheduler` | Detects unassigned Pods, filters/scores eligible nodes, and binds Pods to nodes |
| **Worker node** | `kubelet` | Picks up Pods assigned to its node and coordinates launching, monitoring, and status reporting |
| **Worker node** | Container runtime (e.g., containerd) | Pulls images, creates and manages containers via the CRI interface |
| **Networking** | CNI plugin | Sets up Pod network connectivity, assigning addresses/routes per implementation |
| **Networking** | CoreDNS | Answers DNS queries, such as internal Service names |
| **Networking** | `kube-proxy` or replacement dataplane | Implements traffic forwarding to Pods backing a Service; some CNI/eBPF solutions replace this role |
| **Storage** | CSI driver / storage backend | Provisions or attaches/mounts volumes when Pods require persistent storage, if configured |

The following diagram highlights two distinct flows: **control flow creating resources** and **data flow serving requests**.

```mermaid
flowchart TD
    U["Operator: kubectl apply"] --> API["kube-apiserver"]
    API <--> ETCD[("etcd: API state")]
    API -. "watch resources" .-> DC["Deployment controller"]
    DC --> RS["ReplicaSet"]
    RS --> POD["Pod created, unassigned"]
    POD -. "observed by scheduler" .-> SCH["kube-scheduler"]
    SCH --> BIND["Bind Pod to node"]
    BIND --> KUB["kubelet on worker node"]
    KUB --> RT["CRI: image and container"]
    KUB --> CNI["CNI: Pod networking"]
    KUB --> READY["Pod status / readiness"]
    API -. "watch Service and Pod" .-> ES["EndpointSlice controller"]
    READY -. "status updated via API" .-> ES
    ES --> ENDPOINTS["EndpointSlice: eligible endpoint addresses"]
    CL["Client"] --> DNS["DNS or Service address"]
    DNS --> SVC["Service VIP / dataplane"]
    ENDPOINTS -. "backend data" .-> SVC
    SVC --> TARGET["Selected Ready Pod"]
```

This diagram is conceptual: controllers, the scheduler, and kubelet mainly watch and update **API objects** via the API server. Arrows connecting resources show causal progression, not that one component directly invokes the next via RPC. When clients send requests, **the API server is not on the application's HTTP data path**.

## 2. Step 1 — From manifest to persisted state in the API

Suppose an operator declares two objects:

- **Deployment**: maintains two replicas of an HTTP application.
- **Service**: provides a stable name and address to reach Pods carrying matching labels.

When running:

```bash
kubectl apply -f web-demo.yaml
```

the high-level sequence is:

1. `kubectl` reads the YAML file, resolves the active context (cluster, credentials, namespace), and sends HTTPS requests to **kube-apiserver**.
2. The API server performs **authentication** (who you are), **authorization** (whether RBAC or another policy permits the action), **admission** processing, and resource validation. Admission can set defaults, mutate fields, or reject by policy.
3. Once accepted, the new state is persisted via the API server into **etcd**. `metadata`, `spec`, and subsequently `status` are key sections to inspect.
4. The API server responds that the resource create/update request succeeded. **Success at this step does not mean Pods are running or the app is receiving traffic.**

Default `kubectl apply` uses client-side apply; server-side apply (`kubectl apply --server-side`) is also available with different field-ownership semantics. Both rely on the Kubernetes API and do not turn deployment into an end-to-end synchronous transaction.

### `spec` and `status` are two distinct dimensions

| Data section | Who primarily drives it | Example |
| --- | --- | --- |
| `spec` | Users, GitOps tools, or authoritative controllers | Deployment wants `replicas: 2`, image, Pod template, selector |
| `status` | Updated by controllers and kubelet via the API | Ready replica count, `PodScheduled`, `Ready`, error reasons |
| `metadata` | API system and authorized actors | Name, namespace, labels, owner references, generation, resourceVersion |

**Reconciliation loops** continuously compare desired state against reality and correct drift. If a Pod is lost, controllers work to create another Pod. However, insufficient CPU, bad images, volume failures, or security policies can prevent reaching desired state even though the API accepted the manifest.

**Note on ordering:** If a file contains multiple objects, `kubectl apply -f` submits separate API requests. Never assume Deployment, Service, Pods, and endpoints appear instantaneously in a strict order or commit atomically together. Controllers process events asynchronously.

## 3. Step 2 — Deployment controller creates ReplicaSet, ReplicaSet creates Pods

Once the Deployment exists in the API:

1. The **Deployment controller** observes the Deployment and creates or updates a **ReplicaSet** matching the declared Pod template.
2. The **ReplicaSet controller** drives its owned Pod count toward the requested replica count. If short, it creates new Pod objects via the API server.
3. Each new Pod carries `metadata.ownerReferences` recording ownership. The standard hierarchy is **Deployment → ReplicaSet → Pod**.

At this point, **Pods may already exist in the API while still having no node assigned**, no containers, and no ability to serve traffic.

With `replicas: 2`, the target is one ReplicaSet with two active Pods. When the Pod template changes—such as updating the image—the Deployment controller typically creates a **new ReplicaSet** and scales the new and old ReplicaSets up/down per the rolling update strategy. A successful update still depends on the new Pods actually becoming ready, not merely creating the ReplicaSet.

Inspect the resource chain:

```bash
kubectl get deployment
kubectl get replicasets
kubectl get pods -o wide
kubectl describe deployment web-demo
```

Watch metrics like `DESIRED`, `CURRENT`, `READY`, `AVAILABLE`, or `UP-TO-DATE` depending on the resource and output format. If a Deployment wants two replicas yet no Pods are ready, the cause lies in subsequent steps.

## 4. Step 3 — Scheduler finds an eligible node

The scheduler watches Pods lacking `spec.nodeName`. It filters for **eligible** nodes first, then ranks remaining candidates to pick a placement.

Typical factors influencing placement:

| Factor | Scheduler's question |
| --- | --- |
| `resources.requests` | Does the node have enough allocatable CPU/memory to cover the requests? |
| `nodeSelector`, node affinity | Must the Pod run on nodes with specific labels? |
| Taints and tolerations | Is the Pod permitted to run on a tainted node? |
| Pod affinity/anti-affinity, topology spread | Must it sit near or apart from other Pods, or spread across zones/nodes? |
| Volume topology | Can the volume be accessed from the chosen node/zone? |
| Node conditions | Is the node ready and schedulable for this Pod? |

If an eligible node exists, the scheduler **binds the Pod to the node**, typically reflected in `spec.nodeName`. Otherwise, the Pod stays `Pending` and emits `FailedScheduling` events. Raising `replicas` or adding a Service **does not fix** a Pod lacking an eligible placement.

Hypothetical example: a Pod requests `cpu: 1000m`, yet all nodes only have 500 millicores of allocatable capacity left per scheduling accounting; the Pod will not schedule even if live measured CPU usage looks low. The scheduler accounts for resource requests and constraints, not simply instantaneous CPU consumption.

Inspect:

```bash
kubectl get pods -o wide
kubectl describe pod <pod-name>
kubectl get events --sort-by=.metadata.creationTimestamp
```

If a workload uses a **PVC**, node selection also depends on the StorageClass, provisioning mode, and volume topology. With `volumeBindingMode: WaitForFirstConsumer`, node selection and volume binding are coordinated rather than provisioning the volume immediately when the PVC is created.

## 5. Step 4 — Kubelet launches the Pod on the worker node

Once the Pod is assigned to a node, **kubelet** on that node reads the Pod specification from the API server and orchestrates execution:

1. Handles required volumes; may coordinate with CSI drivers to attach/mount volumes from a storage backend.
2. Instructs the **container runtime** via **CRI** to prepare a Pod sandbox, pull images if needed, and create containers.
3. Uses **CNI** infrastructure to configure Pod networking and assign an IP address per cluster setup.
4. Runs init containers (if any), followed by main containers; applies environment variables, commands, resource settings, and policies.
5. Executes probes, monitors containers, and sends Pod status back to the API server.

Exact technical ordering among sandbox, networking, image pulling, and volume setup can vary by runtime/CNI/CSI. Key takeaway: **the scheduler does not pull images or run containers; kubelet and the runtime on the node do that work**.

Common statuses/reasons:

| Observation | Common meaning | Where to look |
| --- | --- | --- |
| `Pending`, `FailedScheduling` | No eligible node found yet | `kubectl describe pod` and Events |
| `ContainerCreating` | Preparing sandbox, networking, volumes, or containers | Events, node/CNI/CSI info if permitted |
| `ErrImagePull` / `ImagePullBackOff` | Image pull failed or waiting to retry | Image name, registry, credentials, network permissions |
| `CrashLoopBackOff` | Container starts then exits/fails repeatedly, with backoff | `kubectl logs --previous`, command, config, probes |
| `Running`, `READY 0/1` | Container may be running, yet fails readiness conditions | `readinessProbe` and `kubectl describe pod` |
| `Running`, `READY 1/1` | Container in single-container Pod is evaluated Ready | Proceed to verify Service and real request path |

`Running` is a Pod **phase**, whereas `ContainerCreating`, `ImagePullBackOff`, and `CrashLoopBackOff` are container-related **reasons**/display states. The `STATUS` column of `kubectl get pods` is a convenient summary, not a strict list of Pod phases.

### Readiness, liveness, and startup probes serve different roles

- **Readiness probe** answers: *Can the container accept requests yet?* When readiness fails, the Pod is typically omitted from the Service's ready backend set.
- **Liveness probe** answers: *Does the container need to be restarted?* Misconfiguration can trigger restart loops; it is not a traffic gate substituting for readiness.
- **Startup probe** helps slow-starting apps: while the startup probe has not yet succeeded, kubelet holds off normal liveness/readiness checks.

Without a readiness probe, Kubernetes usually treats a container as ready as soon as it starts running, even if the app cannot handle requests yet. Design probes to reflect real serving capability without overloading check endpoints.

## 6. Step 5 — Service discovers eligible Pods and establishes traffic paths

A **Service** describes a stable access point for a group of Pods. Services typically define a `selector` based on Pod **labels**, such as `app: web-demo`. Deployments and Services can be created in any order; a Service existing before any Ready Pods exist is still a valid API object.

Typical flow for `type: ClusterIP`:

1. The Service is created and gets a virtual **ClusterIP**; CoreDNS exposes a name like `web-demo.demo-k8s-flow.svc.cluster.local`.
2. The **EndpointSlice controller** watches Services and label-matching Pods and maintains **EndpointSlices** describing endpoints and their conditions.
3. Once a Pod is scheduled, has an IP, and passes readiness checks, its IP becomes an eligible serving backend. EndpointSlices track conditions like `ready`, `serving`, and `terminating`; exact handling of terminating endpoints depends on implementation.
4. Internal clients dial the Service name; DNS returns the appropriate address (for ClusterIP Services, typically the virtual IP). The Service execution layer—usually `kube-proxy` or a replacement eBPF dataplane—uses Service/EndpointSlice info to forward traffic to an endpoint.
5. The container inside the Pod receives packets/requests on `targetPort` and replies back to the client across cluster networking.

```mermaid
sequenceDiagram
    participant C as In-cluster client
    participant D as CoreDNS
    participant V as Service dataplane
    participant P as Ready Pod
    C->>D: Resolve web-demo
    D-->>C: Service ClusterIP
    C->>V: HTTP to ClusterIP:80
    V->>P: Forward to PodIP:80
    P-->>C: HTTP response over network
```

The path in the diagram is a logical model; actual forwarding may use iptables, IPVS, or eBPF, and return paths depend on network setup. **CoreDNS resolves names, not load-balances HTTP; kube-apiserver does not proxy all application requests.**

### External access to the cluster is an additional hop

- **ClusterIP**: access point primarily inside the cluster. Creating a ClusterIP Service does not expose the app to the Internet.
- **NodePort**: opens a port on nodes per cluster mechanism; still subject to firewalls, network routing, and node reachability.
- **LoadBalancer**: requires a supporting provider/controller to provision an external endpoint or load balancer; not every cluster automatically provides load balancers.
- **Ingress** or **Gateway API**: defines HTTP/HTTPS rules or advanced routing, requiring a controller/implementation plus proper TLS, DNS, and public addressing.

Example HTTP path from the Internet:

```text
Browser → Public DNS → Load Balancer → Ingress/Gateway controller
        → Service (ClusterIP) → Ready Pod → application
```

With NetworkPolicy, firewalls, or CNI issues, packets can be blocked even when Pods are Ready and EndpointSlices are accurate. Routing objects declare and coordinate paths; they do not substitute for working underlying networking.

## 7. Hands-on: tracing a Deployment and Service end-to-end

The example below targets a test cluster with `kubectl` configured, permission to create namespaces/Deployments/Services/Pods, and ability to pull images. A dedicated namespace makes observation and cleanup easy. Do not deploy untested examples into production.

### 7.1. Sample manifest

Create `web-demo.yaml` with:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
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
  name: web-demo
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Key fields to cross-check:

| Field | Purpose | Common mistake |
| --- | --- | --- |
| `Deployment.spec.selector.matchLabels` | Identifies Pods managed by the Deployment | Mismatching `template.metadata.labels`; API rejects invalid Deployment |
| `template.metadata.labels` | Labels stamped onto created Pods | Mismatching Service selector, yielding zero backends |
| `replicas: 2` | Desired state of the Deployment | Assuming two replicas are guaranteed across two distinct nodes |
| `resources.requests` | Key input for scheduling | Too large leaves Pods Pending; too low invites resource contention |
| `readinessProbe` | Determines when container can accept traffic | Wrong path/port leaves Pod Running yet unready |
| `Service.spec.ports[].port` | Port clients dial on the Service | Confusing it with `containerPort` |
| `targetPort: http` | Named target port on the container | Container does not declare matching name/port, traffic fails to reach app |

The image uses a version tag for simplicity. In deployments requiring strict reproducibility and security, use vetted images pinned by digest with a patch update process.

### 7.2. Apply and observe step by step

```bash
# Verify cluster/context before writing resources
kubectl config current-context
kubectl cluster-info

# Create a dedicated namespace for this example
kubectl create namespace demo-k8s-flow

# Ask the API server to validate manifests without creating Deployment/Service
kubectl -n demo-k8s-flow apply --dry-run=server -f web-demo.yaml

# Submit desired state
kubectl -n demo-k8s-flow apply -f web-demo.yaml

# Watch the Deployment → ReplicaSet → Pod chain
kubectl -n demo-k8s-flow get deploy,rs,pod -o wide
kubectl -n demo-k8s-flow rollout status deployment/web-demo

# Inspect Service and discovered endpoints
kubectl -n demo-k8s-flow get service web-demo -o wide
kubectl -n demo-k8s-flow get endpointslices \
  -l kubernetes.io/service-name=web-demo

# Inspect Pod status and Events closely
kubectl -n demo-k8s-flow get pods -l app=web-demo -o wide
kubectl -n demo-k8s-flow get events \
  --sort-by=.metadata.creationTimestamp
```

These commands observe a system that **converges over time**. In the first few seconds, Deployment and Service may exist while ReplicaSet has not created all Pods yet, Pods are Pending, or endpoints are not Ready. That is not necessarily an error. Use `kubectl describe` and Events to check whether convergence is progressing or blocked.

### 7.3. Verify real internal requests through the Service

If cluster policy permits creating test Pods and pulling an HTTP client image, send a request from a temporary Pod in the same namespace:

```bash
kubectl -n demo-k8s-flow run curl-test \
  --image=curlimages/curl:8.11.1 \
  --restart=Never --rm -i \
  -- curl -fsS http://web-demo:80/
```

This command exercises **internal DNS and Service routing**; on success, you see nginx's default HTML page. To test the FQDN, use `http://web-demo.demo-k8s-flow.svc.cluster.local:80/`. If creating test Pods is disallowed, use an operations-approved debug workload instead.

Another way to view the page from your workstation:

```bash
# Run and keep this terminal open
kubectl -n demo-k8s-flow port-forward svc/web-demo 8080:80

# From another terminal
curl -fsS http://127.0.0.1:8080/
```

**Limitation of this check:** `port-forward svc/web-demo` picks one Pod behind the Service and tunnels directly to it, so it does not fully validate the in-cluster DNS → ClusterIP → Service dataplane path. To confirm real Service routing, test from an in-cluster client like the `curl-test` example.

When finished, delete the sample namespace only if you created it specifically for this lesson and it holds no others' resources:

```bash
kubectl delete namespace demo-k8s-flow
```

## 8. Debugging at the exact stage of the flow

The fastest way to avoid guesswork is stepping from **parent object to Pod, then to endpoints and requests**.

| Stage | Symptom | Valuable check | Common fix |
| --- | --- | --- | --- |
| Submit manifest | `Forbidden`, `Unauthorized`, schema/admission errors | `kubectl auth can-i create deployments -n demo-k8s-flow`; read API message | Fix RBAC, namespace, YAML, or admission policy compliance |
| Deployment → ReplicaSet | Deployment exists, expected Pods not created | `kubectl describe deployment web-demo`, `kubectl get rs`, Events | Check selector, quota, admission, controller errors |
| ReplicaSet → Pod | RS requests Pods, none created | `kubectl describe rs <rs-name>`, Events | Check ResourceQuota, policies, permissions, Pod creation errors |
| Scheduling | Pod `Pending`, `FailedScheduling` | `kubectl describe pod <pod-name>`, node resources | Adjust requests, taints/tolerations, affinity, node pools, volume topology |
| Runtime/volume/network | Stuck `ContainerCreating`, `ErrImagePull`, mount errors | Pod Events, `kubectl describe pod` | Fix imagePullSecret, registry, CSI volume, CNI, node health |
| App/probes | `CrashLoopBackOff` or `Running` yet unready | `kubectl logs <pod-name>`, `--previous`, `kubectl describe pod` | Inspect crashes, ports, config, readiness/liveness, resources |
| Service → endpoints | Service exists, no Ready endpoints | `kubectl get pods --show-labels`; `kubectl get endpointslices` | Fix selector, wait/fix readiness, verify namespace |
| Endpoint → request | Endpoint Ready, yet requests time out/refuse/5xx | Test from internal Pod, DNS, policies, ports, app logs | Check targetPort, listener, NetworkPolicy, CNI, Service dataplane, app |
| External traffic | Works inside cluster, fails from Internet | Ingress/Gateway, LB, DNS, TLS, firewalls | Check controller, public IP, certificates, routing, firewalls |

A minimal diagnostic command sequence inside the lab namespace:

```bash
kubectl -n demo-k8s-flow describe deployment web-demo
kubectl -n demo-k8s-flow get rs -l app=web-demo
kubectl -n demo-k8s-flow get pods -l app=web-demo -o wide
kubectl -n demo-k8s-flow describe service web-demo
kubectl -n demo-k8s-flow get endpointslices \
  -l kubernetes.io/service-name=web-demo -o yaml
kubectl -n demo-k8s-flow get events \
  --sort-by=.metadata.creationTimestamp
```

**Diagnostic example:** `kubectl get pods` shows two Pods `Running` yet `READY 0/1`; Service `web-demo` has a ClusterIP, yet curling the Service fails. Before investigating IPs or firewalls, inspect `readinessProbe`, logs, and Pod Events. While readiness fails, endpoints are normally excluded from serving traffic; the issue likely lies in the app or probe path.

**Another example:** Pod is `Pending` and Events report insufficient CPU. Services, DNS, or Ingress cannot fix that; solve scheduling via capacity, Pod sizing, or resource allocation policies.

## 9. Changes after the system is already running

Once stable, controllers keep operating continuously. Kubernetes does not "finish once and stop."

### 9.1. A Pod dies

If a Pod owned by a ReplicaSet is deleted or disappears, the ReplicaSet controller creates a replacement Pod to converge toward desired `replicas`. The new Pod passes through scheduling → kubelet → readiness → endpoint inclusion just like the initial ones. **There is no guarantee in-flight requests automatically resume**; apps need retries, graceful shutdown, and idempotency where appropriate.

### 9.2. Updating the Deployment image

```bash
kubectl -n demo-k8s-flow set image deployment/web-demo web=nginx:1.28-alpine
kubectl -n demo-k8s-flow rollout status deployment/web-demo
kubectl -n demo-k8s-flow rollout history deployment/web-demo
```

This illustrates specifying an image; if the same tag is supplied, the Pod template does not change and no new rollout happens. With a new tag/digest, the Deployment controller creates a matching ReplicaSet and performs a rolling update per `maxSurge`, `maxUnavailable`, and readiness. You can run `kubectl rollout undo deployment/web-demo` to revert to a previous revision, though rolling back manifests **does not automatically revert** external database data or schema changes.

### 9.3. HPA scales up replicas

When a Horizontal Pod Autoscaler (HPA) is properly configured, it monitors metrics and updates the Deployment's target replica count. The ReplicaSet creates additional Pods, which **must still** pass scheduling, startup, and readiness. If nodes run out of capacity, additional Pods stay Pending until capacity frees up; node autoscaling helps only if the cluster configures a node autoscaler within scaling limits.

### 9.4. Node failure or planned node drain

When a node fails or is cleanly drained, controllers can spawn replacement Pods on other nodes once appropriate conditions trigger. Actual availability depends on replica counts, topology, `PodDisruptionBudget` (for certain voluntary disruptions), spare capacity, volumes, and failure detection timeouts. Kubernetes supports **recovering desired state**, without promising zero downtime in every scenario.

## 10. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "`kubectl apply` succeeded, so the app is online." | The API accepted the declaration; verify Deployment, Pod readiness, EndpointSlice, and real requests. |
| "Deployment directly runs containers." | Deployment controller manages ReplicaSets; ReplicaSets create Pods; kubelet and runtime run containers on nodes. |
| "Scheduler starts Pods." | Scheduler chooses placement; kubelet and runtime execute Pods. |
| "A Pod in `Running` phase definitely receives traffic." | `Running` differs from `Ready`, and Pods must also match Service selectors, ports, and network paths. |
| "Service creates Pods." | Service selects existing backends; Deployments/ReplicaSets or other workload controllers create and manage Pods. |
| "Service name resolving via DNS is enough to reach it." | DNS is just one step; working endpoints, networking, ports, and healthy app listeners are also needed. |
| "Application requests flow through the API server." | Application traffic normally flows through the data plane, not the API server. |
| "HPA automatically creates nodes when scaling replicas." | HPA adjusts Pod counts; node scaling is a separate mechanism requiring configuration. |

## 11. Self-check questions

1. Right after `kubectl apply` returns success, why might `kubectl get pod` show no Pods yet?
2. Distinguish the work of the Deployment controller, ReplicaSet controller, scheduler, and kubelet when deploying two replicas.
3. A Pod has an IP and phase `Running`, yet readiness fails. How will a Service typically handle this backend?
4. If both Pods are Ready and the Service has endpoints, yet HTTP from another namespace times out, which layers should you inspect?
5. When HPA scales replicas from 2 to 6, which components must coordinate before the four new Pods can receive traffic?
6. Why is `kubectl port-forward svc/web-demo` succeeding insufficient to prove DNS and ClusterIP routing work?

**Hints:** (1) Controllers operate asynchronously or Pod creation is blocked by policy/quota. (2) Deployment manages ReplicaSets; ReplicaSet maintains Pods; scheduler assigns nodes; kubelet coordinates runtime execution. (3) Unready endpoints are normally excluded from normal traffic distribution. (4) Check DNS, namespace/Service, selector and endpoints, Service dataplane, NetworkPolicy/CNI, ports/listeners, and app logs. (5) HPA updates replicas, ReplicaSet creates Pods, scheduler assigns nodes, kubelet starts containers, readiness confirms, and EndpointSlice/dataplane sync. (6) Port-forward picks a target Pod and tunnels through a special forwarding mechanism; it does not exercise the in-cluster client data path.

**Chain to remember:** **Manifest → API server/etcd → controllers create ReplicaSet/Pods → scheduler selects node → kubelet/runtime/CNI/CSI start Pod → Pod Ready → EndpointSlice/Service dataplane → client receives response**. Each arrow is an independent checkpoint; reading `spec`, `status`, Events, and network flows in order locates root causes instead of trial-and-error edits.
