# Relationship Between Container Image, Container, Pod, Node, and Cluster

> **Context:** This is a foundational lesson of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module on orchestrating workloads on Kubernetes. Understanding these five concepts accurately helps you read manifests, follow deployments, perform updates, monitor workloads, and find root causes before diving deeper into Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish a **container image** (software package), **container** (running instance), **Pod** (deployment unit), **node** (execution machine), and **cluster** (orchestration system).
- Explain the **one-to-many** relationships among images, containers, Pods, and nodes, and know which component Kubernetes schedules.
- Describe the path from workload declaration to running containers and receiving application traffic.
- Read a Deployment/Service manifest, use `kubectl` to inspect which node a Pod runs on, and troubleshoot at the right layer.
- Recognize the consequences of Pod replacement, node failures, image updates, or persistent data requirements.

## 1. The Big Picture

Imagine you have a web application. You package the application into a **container image**, run the image as a **container**, place the container inside a **Pod**, Kubernetes schedules the Pod onto an eligible **node**, and multiple nodes are managed within a **cluster**.

~~~text
Container image
    │ used to create one or more runtime instances
    ▼
Container (running application process)
    │ is a member of
    ▼
Pod (unit Kubernetes deploys and schedules)
    │ is assigned to exactly one node at a time
    ▼
Node (physical or virtual machine running Pods)
    │ belongs to
    ▼
Cluster (control plane + managed nodes)
~~~

This is a chain of **relationships**, not five concentric wrappers of equal size: an image is a **software artifact** that can live in an external registry; a container is an **execution instance**; a Pod is a **Kubernetes API object**; a node is **compute capacity**; a cluster is the **orchestration boundary**. In practice, one image can spawn hundreds of containers, a Pod can hold multiple containers, a node runs many Pods, and a cluster contains many nodes.

For instance, when running an application with three replicas, you may have **one image version → three application containers → three Pods → distributed across one or more nodes → within the same cluster**. Kubernetes *can* place all three Pods on a single node if resources suffice and no spread rules exist; replica count does not automatically equal node count.

## 2. Five Concepts at the Right Abstraction Level

| Component | Nature | Primary creator/manager | Relationship to other components |
| --- | --- | --- | --- |
| **Container image** | Read-only package of filesystem layers, app code, libraries, metadata, and startup config | Build/CI pipeline, registry; pulled by container runtime | One image can back many containers; an image does not run by itself |
| **Container** | A running process execution created from an image, with its own environment and resource limits | Container runtime (typically containerd or CRI-O) at kubelet's request | Each container in a Pod has its own image; containers execute on a node |
| **Pod** | Smallest deployable/schedulable unit in Kubernetes, grouping one or more cooperating containers | Kubernetes API and controllers; maintained on the node by kubelet | Containers in the same Pod share a node, network namespace, and can share volumes |
| **Node** | Physical or virtual machine with CPU, memory, disk, and OS to run Pods | Operating system, kubelet, runtime; monitored by control plane | One node runs multiple Pods depending on capacity and policies |
| **Cluster** | Collection of control plane and nodes orchestrated together | Kubernetes control plane and underlying infrastructure | Manages desired state, scheduling, networking, and workload lifecycles |

**Key point:** Kubernetes **schedules Pods onto nodes**, rather than scheduling individual containers inside a Pod independently. You declare images inside the Pod's container specification, yet when we say “deploy two replicas of the app,” the objects created and placed are **two Pods**, each containing containers built from the same template.

## 3. Container Image → Container: From Package to Execution

### 3.1. What is an image?

A container image is built during application packaging, for instance from a `Dockerfile`. An image can contain a minimal OS layer, runtime, libraries, application files, startup commands, and filesystem layers. Images are typically stored in a **container registry** such as Docker Hub, a private corporate registry, or a cloud provider registry.

An image is commonly referenced as:

~~~text
nginx:stable-alpine
│     └─ tag: version label or release channel
└─────── repository name

registry.example.com/team/web@sha256:<digest-hex>
└───────────────────────┘ └────────────────┘
       repository          content digest
~~~

- **Tags** like `stable-alpine` are easy to read but can be reassigned to different image contents over time.
- **Digests** (`sha256:...`) uniquely identify exact image content; use digests in environments requiring reproducibility and strict version control.
- An image **is not** a Pod and has no network IP or `Running` status. It becomes an active workload only when the runtime creates a container from it.

### 3.2. What is a container?

A container is an execution environment for one or more application processes instantiated from an image. A container has its own processes, a writable filesystem layer during runtime, and OS-provided isolation/resource controls (such as Linux namespaces and cgroups).

The same image can spawn multiple containers with **independent lifecycles**:

~~~text
Image web:v1
  ├── Container web (Pod web-1)
  ├── Container web (Pod web-2)
  └── Container web (Pod web-3)
~~~

Containers can share read-only image layers cached on the node, but they **do not share processes or ephemeral writable layers**. Writing data inside one container does not automatically propagate to the others. When a container is recreated, ephemeral writes to its container filesystem are typically lost; durable data must reside in an appropriate volume.

**Kubernetes does not build applications into images.** Typically CI builds and pushes images to a registry; when a Pod starts, kubelet instructs the runtime to pull the image (or use a cached copy depending on the pull policy) and create the container.

## 4. Container → Pod: Why Does Kubernetes Need Pods?

If a container is a single runtime instance, a **Pod is the unit Kubernetes tracks, assigns networking to, and schedules**. A Pod holds one or more tightly coupled containers that must be deployed together.

### 4.1. What does a Pod typically contain?

Key elements of a Pod:

- **Application container(s):** for example, a container running nginx or an API.
- **Supporting container(s) (optional):** for example, a log-collecting sidecar or proxy operating alongside the app.
- **Init container(s) (optional):** complete initialization tasks before application containers start; init-style sidecars follow distinct lifecycle rules.
- **Pod network:** typically one IP address per Pod; in dual-stack clusters, a Pod may receive both IPv4 and IPv6 addresses.
- **Volumes (if declared):** storage locations that containers inside the Pod can mount to exchange data or persist files.

A Pod **can** contain multiple containers, but that does not mean unrelated services should always be combined into one Pod. Components in the same Pod must have a reason to **share lifecycle, placement, and network resources**. Two services that need independent deployment or scaling usually belong in **two separate Pods**.

### 4.2. What do containers inside a Pod share?

Suppose a Pod has container `api` listening on port 8080 and container `proxy` listening on port 15000:

~~~text
Pod orders-abc (Pod IP: 10.244.1.42)
├── Container api   (port 8080)
├── Container proxy (port 15000)
└── Volume shared-data (accessible only to containers that mount it)
~~~

Container `proxy` can call `http://localhost:8080` to reach `api` because containers within a Pod share a **network namespace**. Consequently, they also share the Pod's TCP/UDP port space: two containers cannot bind the same address/port in conflict.

Containers in a Pod can share a **volume if both declare a mount for that volume**. However, they **do not by default share** a root filesystem, all processes, or application memory; sharing the process namespace requires explicit configuration. Each container retains its own image, command, resource limits, health checks, and status.

### 4.3. Pod lifecycle differs from container lifecycle

A Pod is scheduled onto a node and receives its own UID. Within an existing Pod, kubelet can **restart a container** when it exits depending on `restartPolicy`; this does not necessarily create a new Pod. Conversely, if a Pod is deleted or replaced by a controller, Kubernetes creates a **new Pod with a new UID**, potentially with a different name/IP and on a different node.

Common states to distinguish:

| Observation | Practical meaning |
| --- | --- |
| Pod phase `Pending` | The Pod has not completed preparation/startup; it may be waiting on the scheduler, image pulls, or initialization |
| Pod phase `Running` | The Pod is bound to a node, containers have been created, and at least one container is running or starting/restarting; **not necessarily Ready** |
| Condition `Ready=True` | The Pod meets readiness requirements to accept traffic based on container readiness configuration |
| `CrashLoopBackOff` | Waiting/backoff state of a container exiting repeatedly; **not** a Pod phase |
| `ImagePullBackOff` | Container could not be created because image pulling failed and the runtime is backing off before retrying |

**Do not equate “Pod Running” with “application serving normally.”** When a readiness probe is configured, Kubernetes marks the Pod ready only after the probe succeeds; Services generally route traffic only to ready endpoints.

## 5. Pod → Node: Which Machine Does Kubernetes Place the Workload On?

A **Node** is a machine participating in the cluster—physical or virtual. A node typically runs:

- **kubelet**: the agent receiving Pod specs assigned to the node and instructing the container runtime to maintain required state.
- **Container runtime**: runs containers via the CRI interface, such as containerd or CRI-O.
- **Node networking components**: CNI plugin and required dataplane components depending on the cluster setup.
- System processes and possibly system Pods such as monitoring/networking agents.

The **Scheduler** in the control plane selects an appropriate node for each **unassigned Pod**. Decisions are based on resource requests, selectors, affinity/anti-affinity, taints/tolerations, topology spread, and other constraints. Once assigned, kubelet on that node is responsible for running the Pod.

Example cluster with two worker nodes:

~~~text
Cluster demo
├── Control plane
├── Worker node A (4 CPU, 8 GiB RAM)
│   ├── Pod web-1 → container web
│   └── Pod api-1 → container api
└── Worker node B (2 CPU, 4 GiB RAM)
    ├── Pod web-2 → container web
    └── Pod worker-1 → queue worker container
~~~

The CPU/RAM figures above are illustrative. Pod `web-1` cannot place one container on node A and another on node B: **all containers in the same Pod always run on the same node**. When evaluating capacity, the scheduler sums resource demands across the **entire Pod** (including special rules for init containers), rather than placing individual containers on separate nodes.

Once created, a Pod **does not “live-migrate” directly to another node**. If a node loses connectivity severely, control mechanisms can replace the Pod with a new Pod on an available node, depending on workload type, failure detection timeouts, and cluster state. Data written only to ephemeral container filesystems or `emptyDir` on the old Pod does not move to the new Pod.

## 6. Node → Cluster: Who Orchestrates Everything?

A **Kubernetes cluster** comprises the control plane and execution nodes. Not every cluster is laid out identically: in managed Kubernetes, the provider may operate the control plane on the user's behalf.

| Component | Primary responsibility |
| --- | --- |
| **API server** | Entry point accepting and validating Kubernetes resource declarations and state queries |
| **etcd** | Control plane store persisting cluster configuration and object state |
| **Scheduler** | Picks an appropriate node for unscheduled Pods |
| **Controller manager** | Runs control loops reconciling current state against desired state |
| **kubelet on nodes** | Maintains containers for Pods assigned to that node |
| **Container runtime on nodes** | Pulls images, creates, starts, and stops containers |

Kubernetes' core idea is **desired state**. You declare that you want *two Pods of a web application* via a Deployment. Controllers observe the cluster and work to maintain two replicas. If one Pod is deleted, the controller can create a replacement Pod. When you update the Deployment's image, the controller rolls out the new version according to its rollout strategy instead of requiring you to log into every node to run containers.

~~~mermaid
flowchart TD
    M["Declare Deployment: replicas = 2"] --> API["API server stores desired state"]
    API --> C["Deployment/ReplicaSet controller creates needed Pods"]
    C --> S["Scheduler picks a node for each Pod"]
    S --> KA["Kubelet on node A"]
    S --> KB["Kubelet on node B"]
    R["Image registry"] --> KA
    R --> KB
    KA --> PA["Pod web-1: container web"]
    KB --> PB["Pod web-2: container web"]
~~~

This diagram illustrates a scenario where two Pods are spread across two nodes; this **is not a placement guarantee** of a default Deployment. Spreading across zones/nodes requires appropriate constraints and sufficient infrastructure capacity.

## 7. How Do the Five Layers Connect During Application Deployment?

Consider the workflow for deploying a real web application:

1. **Build the image.** CI packages source code and dependencies into an image, tags/digests it, and pushes it to a registry. The image is the packaged input for execution.
2. **Declare the workload.** You submit a Deployment manifest to the API server specifying the replica count and `spec.template.spec.containers[].image`.
3. **Controllers create Pods.** The Deployment manages a ReplicaSet, and the ReplicaSet creates the required number of Pods from the Pod template.
4. **Scheduler assigns nodes.** Each Pod is assigned a node meeting constraints; multiple Pods may land on the same node.
5. **Kubelet executes.** Kubelet on the node coordinates with the runtime to pull the image if needed and create containers; networking sets up Pod connectivity and volumes are prepared per config.
6. **Pods become ready.** The application starts; once the readiness probe succeeds, the Pod can receive traffic via an appropriate Service.
7. **Continuous operation.** Controllers intervene when replicas drop, roll out new versions, or replace failed Pods; kubelet monitors and restarts containers according to policy.

Thus, **the image describes what will run**, **the container is the execution instance**, **the Pod groups containers that must run together**, **the node determines where it runs**, and **the cluster orchestrates actual state toward desired state**.

## 8. Example Manifest: One Image Creating Two Pods on a Cluster

The manifest below describes a simple nginx application. Assume the cluster is running Kubernetes and you have permission to create resources in your active namespace.

~~~yaml
# web.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
spec:
  selector:
    app: web
  type: ClusterIP
  ports:
    - name: http
      port: 80
      targetPort: 80
      protocol: TCP
~~~

### 8.1. Reading the manifest by layer relationship

| Config line | Layer | Effect |
| --- | --- | --- |
| `kind: Deployment` | Workload controller | Maintains Pod count and orchestrates Pod template updates |
| `replicas: 2` | Deployment → Pod | Desires two Pod replicas |
| `template.metadata.labels` | Pod | Attaches label `app: web` to each Pod |
| `containers[].name: nginx` | Container | Container name inside each Pod |
| `containers[].image` | Image | Image the runtime uses to create the container |
| `requests` / `limits` | Container/Pod → node | Declares resource needs for scheduling and runtime caps |
| `readinessProbe` | Container → Pod readiness | Checks serving health before marking the container ready |
| `kind: Service` with `selector` | In-cluster networking | Creates a stable access point finding Pods labeled `app: web` |

Once the Deployment reaches two replicas, you have **two Pods** with distinct names; inside each Pod is **one nginx container** built from `nginx:stable-alpine`. Which node runs each Pod depends on the scheduler and current conditions. Service `web` provides a stable DNS/VIP endpoint **inside the cluster**, forwarding connections to matching, ready Pod endpoints; a Service is not a container, Pod, or node.

**Note on images:** `nginx:stable-alpine` works well for illustration, but it is a **mutable tag**. For production releases, specify exact versions and prefer pinning an **immutable digest**, scanning images, and following controlled rollout processes. Updating the image behind a tag does not cause already running containers to automatically switch to the new build.

### 8.2. Apply and inspect

~~~bash
kubectl apply -f web.yaml

# View replica count via Deployment
kubectl get deployment web

# View each Pod and its assigned NODE
kubectl get pods -l app=web -o wide

# View nodes in the cluster
kubectl get nodes -o wide

# Inspect the Service and its endpoints
kubectl get service web
kubectl get endpointslices -l kubernetes.io/service-name=web

# Inspect details, events, and logs
kubectl describe pod TEN_POD
kubectl logs deployment/web -c nginx
~~~

In `kubectl describe pod TEN_POD`, replace `TEN_POD` with a Pod name from `kubectl get pods`. The `-o wide` output shows the **NODE** and **IP** columns for Pods; you will see that **the image is not the node** and **the Pod name is not the container name**.

To access the Service from your local machine when no external cluster ingress is configured:

~~~bash
# Terminal 1: keep this command running
kubectl port-forward service/web 8080:80

# Terminal 2: send an HTTP request
curl http://localhost:8080/
~~~

`ClusterIP` has default reachability **inside the cluster only**. `port-forward` opens a temporary path through the Kubernetes API to a Pod selected by the Service; it is a functional check, **not** a production service exposure mechanism. Receiving external cluster traffic typically requires Ingress/Gateway or another Service type depending on your architecture.

### 8.3. Try scaling replicas

~~~bash
kubectl scale deployment/web --replicas=3
kubectl get pods -l app=web -o wide
~~~

Kubernetes will attempt to create another Pod to reach three replicas. The same image can instantiate an additional container on an existing node or another node. If node capacity is insufficient or scheduling constraints block placement, the new Pod may remain `Pending`; increasing replicas **does not automatically create new nodes** unless the cluster has node autoscaling configured.

To return to the original manifest state, set `replicas` back to `2` in the declaration and apply; note that some management/deployment tools may override replica counts via their own controllers, such as HPA.

## 9. Three Address Types to Avoid Confusing

When applications communicate over the network, these five layers give rise to distinct IP concepts:

| Address/target | Attached to | Stability and usage |
| --- | --- | --- |
| **Node IP** | Node machine | Used for administration/communicating with the node; does not replace workload Service names |
| **Pod IP** | Pod network environment | Can change when the Pod is replaced; containers inside the Pod normally share this IP |
| **Service ClusterIP + DNS** | Service object in the cluster | Provides a stable logical access point to selected Pods; DNS typically takes the form `web.<namespace>.svc.cluster.local` |

For example: two web application Pods have different IPs and may reside on two nodes. Another Pod in the same namespace can call `http://web` via the Service rather than keeping a list of Pod IPs. Actual networking behavior depends on the CNI, kube-proxy, or alternative dataplane implementation; Pod endpoints are updated as Pods become ready or get replaced.

**`localhost` only connects processes/containers within the same Pod's network namespace.** From Pod A, `localhost:8080` never points to a container in Pod B, even if both Pods use the same image or run on the same node.

## 10. Changes and Failures: Which Layer Is Responsible?

| Situation | What is happening | How to investigate/respond |
| --- | --- | --- |
| Edited code and reapplied the old manifest | Containers still run the specified image; local dev code does not automatically enter the image | Build/push a new image; update the image reference/roll out the Deployment |
| `ErrImagePull` / `ImagePullBackOff` | The node cannot pull the image, possibly due to name/tag, registry credentials, or network connectivity | Check `kubectl describe pod`, Events section, image name, and `imagePullSecrets` |
| Container `CrashLoopBackOff` | Container starts and fails repeatedly while the Pod object may still exist | Check `kubectl logs POD -c CONTAINER --previous`, command, env, probes, resources |
| Pod `Pending` | Pod has not finished preparation; often due to insufficient CPU/RAM, scheduler constraints, or container setup issues | Check `kubectl describe pod` and Events; review requests, node selector, taints, PVC |
| Node `NotReady` | Node fails readiness conditions; Pods on the node may lose serving capability | Inspect node status, kubelet/runtime, resources; watch controllers replace Pods |
| New Pod has a different name/IP | Controller created a replacement Pod, **did not migrate the old Pod** | Use Service/DNS for access; keep durable state in an appropriate external store/volume |
| Pod `Running` but Service has no ready endpoints | Label selector, readiness, or application port may be mismatched | Inspect Pod labels, Service selector, readiness probe, and EndpointSlice |
| App loses data after Pod replacement | Data resided on the ephemeral filesystem or `emptyDir` | Review storage design; use PVC/PersistentVolume or external storage service when needed |

When investigating, follow the order **declared state → Pod and events → assigned node → container/image status → readiness and Service networking → storage**. This avoids the common mistake of intervening at the wrong layer: for instance, an image pull failure cannot be fixed by modifying a Service; a Pod failing to schedule onto a node cannot be fixed by restarting containers.

### 10.1. Does a node failure take down the application?

That depends on replica count, Pod placement, readiness, replacement capability, and infrastructure capacity. If two Pods both run on the failed node, both may go down. If they run on different nodes, healthy replicas can continue serving while the system recovers. To improve fault tolerance, beyond replica counts, consider **topology spread constraints**, **pod anti-affinity**, **PodDisruptionBudget**, and adequate node capacity. Never assume “having two replicas always survives losing one node.”

### 10.2. Which layer do HPA and cluster autoscaling act on?

**Horizontal Pod Autoscaler (HPA)** normally adjusts a workload's **Pod replica count** based on metrics and configuration. HPA does not directly fix images or add CPU to a single container. A **Node autoscaler**, if deployed, can adjust the number of nodes to satisfy unscheduled Pod demand. These two mechanisms operate at **two different levels**, and not every cluster configures both.

### 10.3. Where does access control live?

**RBAC** primarily governs which user or component can perform operations on the Kubernetes API. It does not turn a Pod into a node or directly filter all network connections. Applications needing to call the Kubernetes API should use a **ServiceAccount** with least privilege; network traffic between Pods typically requires NetworkPolicy if filtering is desired. Container and image security settings act as an additional control layer.

## 11. Common Misconceptions

**“An image is a running container.”** False. An image is a packaged artifact; a container is a running instance instantiated from an image. One image can serve many containers, and an image sitting in a registry has no `Running` state.

**“A Pod always contains only one container.”** False. One application container is common; a Pod can also contain multiple cooperating containers, init containers, and declared shared volumes.

**“One Pod can spread its containers across multiple nodes.”** False. The Pod is the scheduling unit; all of its containers execute on **a single node**.

**“Three replicas means three nodes.”** False. Replicas specify the desired Pod count. The scheduler may pack multiple Pods onto the same node if policies and resources allow.

**“Changing an image tag in the registry automatically updates all containers.”** False. Running containers do not transform into a different version on their own. For reliable rollouts, publish immutable images and update the Pod template/Deployment to create new Pods with that version.

**“A Pod IP is a permanent application address.”** False. Pods are typically replaceable resources; IP addresses can change. Service/DNS provides a much more stable access layer for multi-replica workloads.

**“A Running Pod definitely receives traffic.”** False. Readiness, Service selectors, ports, and networking must all align; a Pod can be `Running` without being `Ready`.

**“If a node dies, Kubernetes moves the exact container to another machine.”** False. Normally controllers/kubelet handle it and may **create a new Pod** on another node; ephemeral state from the old node/Pod does not automatically move over.

## 12. Knowledge Check

**Exercise 1 — Count objects accurately.** A Deployment has `replicas: 4`, and each Pod template contains two containers (`api` and `sidecar`) using two different images. Assuming sufficient resources and all four Pods are running, how many Pods and containers exist? Are four nodes required?

**Suggested answer:** There are **4 Pods** and **8 application/sidecar containers** running; only **one or more eligible nodes** are needed, not strictly four nodes. Each Pod hosts both of its containers on the same node and within the same Pod network environment.

**Exercise 2 — Error analysis.** `kubectl get pods -o wide` shows a Pod in `Pending` with an empty NODE column. Is this an image, container, Pod, or node issue? Which command would you run first?

**Suggested answer:** This is an issue at the **Pod unassigned to a node** or preparation stage; start with `kubectl describe pod TEN_POD`, especially examining Events regarding scheduling and resources. When NODE is empty, do not conclude the container failed to start.

**Exercise 3 — Access design.** A Deployment has three Pods, each with its own IP, and Pods can be replaced. Another service needs to call this API long term. Should you store the list of Pod IPs in configuration or access the Service via DNS?

**Suggested answer:** Use an appropriate **Service/DNS**, because Service endpoints update as Pods change. Connectivity still relies on Pod readiness, label selectors, and network policies.

## 13. Key Takeaways for Upcoming Lessons

The link among the five layers can be summarized in one sentence: **“Package with an image, execute with a container, deploy by Pod, run on a node, orchestrate in a cluster.”**

As you expand into other Kubernetes topics, keep returning to this model:

- **Deployment** modifies and maintains a set of **Pods** according to desired state.
- **Service/networking** ensures **Pods** whose addresses change remain reachable through stable endpoints.
- **Storage** determines what data outlives **container/Pod** lifecycles.
- **Scheduling** selects a **node** for each **Pod** based on resources and constraints.
- **RBAC** governs actions against the **cluster** API; **autoscaling** can scale **Pods** and, when configured, scale **nodes**.

Grasping these boundaries enables you to explain accurately **what gets built, what is running, what Kubernetes manages, where failures occur**, and why safe operations rely on desired state rather than manual container manipulation.
