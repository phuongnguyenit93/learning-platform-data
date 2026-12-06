# What is Kubernetes and what container orchestration problems does it solve?

## Lesson Objectives

After this lesson, you will be able to:

- Explain what Kubernetes (often abbreviated as **K8s**) is and why packaging an application into containers is not enough to operate a distributed system.
- Identify the problems Kubernetes solves: placing workloads on suitable machines, maintaining replica counts, recovering from failures, routing traffic, rolling out new versions, and scaling.
- Describe the relationship between **cluster → Node → Pod → container**, the role of the control plane, and how controllers drive actual state toward desired state.
- Distinguish the foundational roles of Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling.
- Deploy a sample HTTP application yourself, observe Pod recovery, update/roll back versions, and troubleshoot when a workload does not run as expected.

**Prerequisites:** understanding of container images, TCP/HTTP ports, and basic terminal commands. You do not need an existing cluster to understand the theory; the hands-on section requires a Kubernetes cluster that `kubectl` has access to.

## 1. Why is running containers not enough?

Suppose a team builds an e-commerce application with three components: a frontend, an API, and a background order processor. During testing, each component runs as a container on a single host. The team can use container runtime commands to start, view logs, and stop containers. This approach fits small environments, but when the system spans multiple machines, multiple replicas, and requires continuous availability, the questions change:

1. There are 20 API replicas and 5 hosts: **which replica goes on which machine** so each has enough CPU and RAM without overloading a single host?
2. A container or host dies at midnight: **who detects it, who creates a replacement replica**, and on which machine?
3. The number of API replicas changes from 3 to 10: **how do clients find ready replicas** if IP addresses change?
4. A new version needs to be released: **how do you update gradually**, minimize disruption, and revert to the previous version?
5. Traffic surges multiple times over: **who adds replicas**, and what happens when there is no room left on existing machines?
6. Applications need data, configuration, and access permissions: **through what mechanisms do you attach storage, distribute configuration, and restrict permissions**?

That is the **container orchestration** problem: managing the deployment and lifecycle of many workloads across a set of machines under continuously changing states and demands.

| Operational problem | Manual management | What Kubernetes provides |
|---|---|---|
| Workload placement | Selecting machines and allocating resources one by one | Scheduler selects a Node that satisfies constraints |
| Maintaining replicas | Manually checking and restarting containers | Controllers continuously reconcile desired replica count against actual state |
| Node/Pod failure | Restarting and reconfiguring access manually | Detects changes and creates replacement Pods when resources and conditions allow |
| Changing replica IPs | Updating endpoint lists manually | Services and service discovery via DNS |
| Version releases | Stopping/starting all at once, prone to downtime | Deployment performs rolling updates, tracks rollout status, and supports rollbacks |
| Fluctuating traffic | Manually scaling replicas up/down | HPA adjusts Pod count based on metrics if required dependencies are configured |
| Data and configuration | Attaching disks and copying parameters manually | Volume/PVC, ConfigMap, and Secret with corresponding limits |
| Permissions and policies | Ad-hoc per script and per machine | API, RBAC, admission policies, quotas, and policy objects |

**Limitation to remember:** Kubernetes is an orchestration mechanism, not a guarantee that your system is always available. If the image is invalid, the application has bugs, the cluster runs out of resources, or data is not backed up, controllers cannot automatically fix all of those root causes.

## 2. What is Kubernetes?

**Kubernetes is an open-source platform for automating the deployment, scaling, and management of containerized applications across a cluster.** Instead of specifying every step of where and how each container must run on a specific machine, you declare the **desired state** using API objects: for example, “the API application must have 3 replicas, use image X, each replica requests 100 millicores of CPU, and is accessed via a Service named `api`.”

Kubernetes stores this declaration, observes the current state, and continuously takes valid actions to close the gap between the two states. That approach is called **reconciliation**.

Kubernetes typically runs containers through a **container runtime** compatible with the Container Runtime Interface (CRI), such as containerd or CRI-O. Kubernetes and image/container build tools serve different roles:

| Component | Primary responsibility |
|---|---|
| Docker/Podman and image build tools | Packaging, building, running, or testing containers at the machine/developer-tool level |
| Registry | Storing and serving container images |
| Kubernetes | Deciding how workloads should exist on the cluster, choosing where they run, recovering, and updating workloads |
| CI/CD or GitOps | Testing, approving, and delivering new configuration/image versions to the Kubernetes API via workflows |

Kubernetes **does not build images itself**, does not replace application-level error handling logic, does not provide a complete centralized monitoring/logging stack out of the box, and does not by default manage components outside the cluster, such as a database operated by an external provider.

### When is orchestration actually useful?

For a small service on a single machine, Docker Compose or a managed container service can be easier to deploy with lower operational overhead. Kubernetes shines when there are many workloads, multiple Nodes, repeated rollouts, automatic recovery needs, and a shared mechanism for enforcing operational policies. In return, the team must invest in skills, monitoring, security, upgrades, and cluster management costs.

## 3. Foundational Model: Cluster, Node, Pod, and Container

Imagine a cluster consisting of multiple machines. Each machine runs one or more Pods, and each Pod contains one or more containers that need to work closely together.

```mermaid
flowchart TB
    C["Kubernetes cluster"]
    C --> CP["Control plane: receives requests, schedules, controls"]
    C --> N1["Worker Node A"]
    C --> N2["Worker Node B"]
    N1 --> P1["Pod API #1"]
    N1 --> P2["Pod worker"]
    N2 --> P3["Pod API #2"]
    N2 --> P4["Pod API #3"]
    P1 --> I1["Container API"]
    P2 --> I2["Container worker"]
    P3 --> I3["Container API"]
    P4 --> I4["Container API"]
```

- **Cluster:** the collection of the control plane and Nodes working together to serve a Kubernetes system.
- **Node:** a physical or virtual machine providing CPU, memory, and an environment to run Pods.
- **Pod:** the smallest deployable and schedulable unit in Kubernetes. Containers in the same Pod share a network namespace (IP, port space) and can share declared volumes. They are placed on the same Node.
- **Container:** the application process and its dependencies packaged in an image, running inside a Pod.

**A Pod is not synonymous with a container.** A typical Pod has a single application container, but it can also include sidecar containers for supporting functions. Containers in the same Pod can reach each other via `localhost`; two different Pods normally communicate over the Pod/Service network.

**A Pod is not a permanent server.** Pods can be deleted and recreated with a different name, IP, or Node. Therefore, clients should use Service/DNS rather than storing Pod IP addresses as a long-term access contract.

## 4. How does Kubernetes control the system using desired state?

Consider a Deployment with `replicas: 3`. If the cluster currently has only two matching Pods, the Deployment controller will work to create an additional Pod through a ReplicaSet. If there are four Pods managed by the ReplicaSet exceeding the desired count, the controller can scale the count down. The **Scheduler** is responsible for assigning Pods that do not yet have a Node; **kubelet** on the chosen Node is responsible for running the containers.

```mermaid
flowchart TD
    U["Operator / CI-CD system"] -->|kubectl apply or API| API["kube-apiserver"]
    API <--> DB[("etcd: cluster state")]
    API --> CT["Controllers reconciling state"]
    CT -->|Create / modify objects| API
    API --> SCH["Scheduler: selects Node for unassigned Pod"]
    SCH -->|Write Node assignment| API
    API --> K["kubelet on target Node"]
    K --> CR["Container runtime: create/run container"]
    CR --> OBS["Actual Pod and container"]
    OBS -. "Status, events" .-> K
    K -. "Report status" .-> API
```

A typical lifecycle:

1. You submit a YAML manifest via `kubectl apply` or call the Kubernetes API.
2. The API server authenticates identity, checks authorization, applies configured admission steps, and stores the valid object state in `etcd`.
3. The Deployment controller sees that a Deployment needs three replicas, so it manages the corresponding ReplicaSet; the ReplicaSet controller creates the missing Pods.
4. The Scheduler inspects Pods without a Node, evaluates CPU/memory requests and scheduling constraints, and assigns a suitable Node to each Pod.
5. kubelet on the Node instructs the container runtime to pull images, create, and monitor containers; networking/storage components provide the capabilities the Pod declared.
6. kubelet and controllers update status in the Kubernetes API. If state changes, subsequent reconciliation loops continue performing the necessary work.
7. Services point to eligible Pod endpoints so other components can access them via a stable name.

This is an **eventual convergence** system: changes do not necessarily take effect instantaneously, and convergence is not guaranteed if conditions are not met. A Pod can remain `Pending` because no Node has enough resources; Kubernetes continues recording the issue, but it cannot conjure CPU/RAM out of thin air.

### Distinguishing `spec` from `status`

In many objects, `spec` describes what you **want**, while `status` reflects what the system **observes**:

```yaml
spec:
  replicas: 3             # Target declared by the user
status:
  replicas: 3             # Observed replica count (illustrative)
  readyReplicas: 2        # Only 2 replicas are ready to receive traffic
```

The snippet above only illustrates two fields of a Deployment object, not a complete manifest to `apply`. If `readyReplicas` is less than `spec.replicas`, you need to inspect Pods, probes, resources, events, and rollout status to understand why. **The number of running Pods and the number of Pods ready to serve traffic are two different concepts.**

## 5. Which components make those decisions?

Kubernetes architecture is commonly divided into the **control plane** and **worker nodes**.

### 5.1. Control plane

| Component | Role | Key notes |
|---|---|---|
| `kube-apiserver` | Entry point to the Kubernetes API; accepts/validates changes and serves state queries | `kubectl` talks to the API server, not directly to individual containers |
| `etcd` | Key-value store holding critical cluster state data | Requires access protection and proper backup/restore procedures when self-managed |
| `kube-scheduler` | Finds a suitable Node for unassigned Pods | Relies on requests, filter predicates, affinity, taints/tolerations, and other constraints |
| `kube-controller-manager` | Runs multiple controllers, such as Deployment (with ReplicaSet), Node, and Job controllers | Controllers continuously watch and reconcile state |
| `cloud-controller-manager` (if present) | Integrates certain functions with cloud infrastructure | Environment-dependent; not every cluster needs or uses it the same way |

In managed Kubernetes services, most of the control plane may be operated by the cloud provider; the application team remains responsible for manifests, permissions, resources, costs, and operating their workloads.

### 5.2. Worker Node

| Component | Role |
|---|---|
| `kubelet` | Agent watching Pods assigned to the Node; instructs the runtime to run containers and reports status |
| Container runtime (such as containerd, CRI-O) | Pulls images, creates, and manages container lifecycles upon request |
| CNI and networking components | Connects Pod networking according to the cluster's networking implementation |
| `kube-proxy` or alternative mechanism | Implements part of Service traffic forwarding; some CNIs use alternatives such as eBPF-based solutions |

**Responsibility boundaries:** the scheduler decides *where to place a Pod*; kubelet/runtime handles *running it on the chosen Node*; controllers decide *how many objects are needed and what state they should be in*. Separating these three roles clearly helps diagnose incidents faster.

## 6. Key Objects and the Problems They Solve

| Object/Mechanism | When to use | Common misconceptions to avoid |
|---|---|---|
| **Pod** | Unit running one or more containers with a shared lifecycle | A standalone Pod does not automatically guarantee replica count after deletion |
| **ReplicaSet** | Maintains the number of Pods matching a selector | For stateless apps, usually let a Deployment manage ReplicaSets |
| **Deployment** | Manages versions, replica counts, and rollouts for apps that typically do not store local state | Deployment does not automatically handle safe data movement or database migrations |
| **Service** | Provides a stable logical access address to matching Pods | A Service does not create Pods and does not verify that application business logic works |
| **StatefulSet** | Workloads needing stable Pod identities and usually stable storage | Does not replace database-layer replication/backup design |
| **DaemonSet** | Runs Pods across matching Nodes, typically for log/monitoring/network agents | Not used to scale arbitrary replica counts for a web API |
| **Job / CronJob** | Run-to-completion tasks / scheduled tasks | Different from continuously running services |
| **ConfigMap / Secret** | Passes configuration and sensitive data via Kubernetes objects | Secret does not automatically mean data is securely encrypted in `etcd` |
| **PersistentVolumeClaim (PVC)** | Workload requests storage capacity, potentially provisioned via StorageClass/CSI | Data durability depends on the backend, storage policies, and backups |
| **ServiceAccount / RBAC** | Defines workload identity and permissions on the Kubernetes API | Cluster/API permissions differ from network access or application-level authorization |
| **HPA** | Adjusts workload replica count based on metrics | Does not automatically add Nodes and requires an appropriate metrics source |

### 6.1. Deployment, Pod, and Service solve three different problems

Suppose there are three Pods running the same API:

```mermaid
flowchart LR
    Client["App calling API"] --> S["Service: api"]
    S --> P1["Pod api-1"]
    S --> P2["Pod api-2"]
    S --> P3["Pod api-3"]
    D["Deployment: replicas = 3"] --> RS["ReplicaSet"]
    RS -. "maintains Pod count" .-> P1
    RS -. "maintains Pod count" .-> P2
    RS -. "maintains Pod count" .-> P3
```

- **Pod** is where the application code executes.
- **Deployment** declares and manages how that set of Pods exists, scales replica counts, and updates versions.
- **Service** selects Pods by label, providing a logical target so clients do not need to know which Pod was recently replaced.

Services come in several types. `ClusterIP` is the common choice for internal cluster access; `NodePort` opens a port on Nodes; `LoadBalancer` requires infrastructure integration supporting an external load balancer. To route HTTP by hostname/path, you can use **Ingress** or **Gateway API** with a corresponding controller/implementation. Simply creating an Ingress or Gateway object does not guarantee a controller is active to enforce it.

Service DNS typically follows `<service>.<namespace>.svc.cluster.local` (the cluster domain suffix may be configured differently). Within the same namespace, Pods usually reach a Service using its short name, such as `http://web`.

### 6.2. Scheduler and resources

The scheduler does not guess how many resources a workload needs: it uses the **requests** and constraints you declare to find a suitable Node. For example:

```yaml
resources:
  requests:
    cpu: 100m       # 0.1 CPU
    memory: 64Mi
  limits:
    memory: 128Mi    # Exceeding memory limit can cause OOMKilled
```

`requests` affect scheduling; `limits` enforce runtime caps. The CPU unit `m` stands for millicores: `1000m = 1` CPU. Setting CPU limits too low can cause throttling; setting memory limits too low can cause containers to be terminated. Unrealistic requests lead to packing too many Pods onto a Node or underutilizing resources.

The scheduler also evaluates factors such as `nodeSelector`, node affinity/anti-affinity, topology spread constraints, taints/tolerations, and volume requirements. **A toleration allows a Pod to consider a Node with a matching taint; by itself it does not force the scheduler to pick that Node.**

### 6.3. Networking and readiness state

Pods have their own IPs within the cluster network, but those IPs can change when Pods are recreated. A Service uses a selector to find Pods and associates them with matching endpoints, typically represented via **EndpointSlice**. Several factors affect reachability:

- **Readiness probe:** checks whether a container is ready to receive traffic. When failing, the Pod can be removed from the Service's ready endpoints; readiness **does not restart the container**.
- **Liveness probe:** detects when a container needs to be restarted. Overly aggressive settings can cause restart loops.
- **Startup probe:** gives slow-starting applications time to initialize before liveness/readiness probes evaluate according to probe rules.
- **NetworkPolicy:** can restrict ingress/egress traffic if the CNI enforces NetworkPolicy; creating a policy will not take effect as expected if the dataplane does not support it.

You should not treat “Pod is in `Running` state” as sufficient to conclude the application is reachable and healthy. Check `READY`, endpoints, probes, DNS, and application logs.

### 6.4. Storage, security, and scaling

A container filesystem is generally not the right place to store data that must survive Pod replacement. For stateful workloads, applications typically need a volume/PVC and a supporting storage backend (often through CSI). The volume mechanism **does not automatically guarantee** snapshots, backups, replication, or disaster recovery; those capabilities depend on the storage solution and operational processes.

RBAC grants Kubernetes API permissions following the principle of **least privilege** for users and ServiceAccounts. Namespaces help organize resources and scope policies, but they are not strong security isolation boundaries by default. Secrets must be protected with RBAC, encryption at rest in `etcd` (when appropriate), and secret management solutions meeting system requirements; base64 data in YAML is not secure encryption.

**Horizontal Pod Autoscaler (HPA)** can adjust Pod count based on CPU, memory, or custom/external metrics. CPU-utilization-based HPA requires metrics data and appropriate CPU requests; if Nodes have no remaining capacity, new Pods can remain `Pending`. Node scaling mechanisms (such as Cluster Autoscaler or equivalents) are a separate piece and depend on infrastructure.

## 7. Hands-On: From YAML to an Application Running on the Cluster

### 7.1. Context and prerequisites

We will create a **Deployment running 3 NGINX replicas** and a **ClusterIP Service**. This is a simple stateless workload for observing orchestration behavior, not a complete production configuration.

You need:

- A Kubernetes cluster with at least one Node with sufficient resources; verify your current context before taking action.
- `kubectl` configured to access the cluster, with permissions to create Namespaces, Deployments, and Services.
- `curl` or a browser on the machine running `kubectl` to test HTTP.

To avoid affecting other environments, the entire exercise uses a dedicated Namespace `kube-intro`. **Only run the Namespace deletion command in the cleanup step if this Namespace was created by you specifically for this lab.**

Check context and cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

If the context points to a shared or production cluster, switch to an authorized lab environment before continuing.

### 7.2. Create the `demo.yaml` manifest

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kube-intro
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kube-intro
spec:
  replicas: 3
  revisionHistoryLimit: 5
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
        - name: nginx
          image: nginx:1.28.0-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kube-intro
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Manifest breakdown:**

| Field | Meaning |
|---|---|
| `kind: Namespace` | Creates an isolated management scope for the lab |
| `kind: Deployment` and `replicas: 3` | Requests maintaining 3 Pods based on the template below |
| `selector.matchLabels` and `template.metadata.labels` | Defines the set of Pods managed by the Deployment; both sides must match |
| `strategy.rollingUpdate` | Allows creating at most 1 Pod above the desired count during updates and aims not to reduce available Pods during voluntary rollout |
| `containers[].image` | Image the runtime needs to pull; in production use maintained versions and consider pinning by digest |
| `readinessProbe` | Signals Pod readiness when HTTP endpoint `/` responds successfully |
| `resources.requests` | Basis for the scheduler to calculate resources reserved for the Pod |
| `Service.spec.selector` | Selects Pods carrying label `app: web-demo` |
| `Service.spec.ports` | Service listens on port 80 and forwards to the Pod port named `http` |

The `maxUnavailable: 0` parameter helps preserve the target available replica count during a **rolling update**, though it does not guarantee zero downtime if a Node, network, application, or cluster fails. This example sets limits for the container only and does not include TLS, application RBAC, NetworkPolicy, PodDisruptionBudget, autoscaling, or production log management.

### 7.3. Apply and observe status

```bash
# Validate manifest via the API server before persisting
kubectl apply --dry-run=server -f demo.yaml

# Create/update the declared objects
kubectl apply -f demo.yaml

# View Deployment, ReplicaSet, Pod, and Service
kubectl -n kube-intro get deployments,replicasets,pods,services -o wide

# Wait for the Deployment rollout to finish within a timeout
kubectl -n kube-intro rollout status deployment/web --timeout=120s

# View endpoints created for the Service
kubectl -n kube-intro get endpointslices \
  -l kubernetes.io/service-name=web
```

Once the image pulls successfully and resources are sufficient, you typically see the Deployment at `READY 3/3`, 3 corresponding Pods, and a Service named `web` with a `ClusterIP`. The temporary Pod count during rollout may differ from 3 due to `maxSurge`.

If server-side dry-run fails due to permissions or specific admission policies, inspect the error before applying; never ignore signs of operating on the wrong cluster.

### 7.4. Call the application through the Service

In one terminal:

```bash
kubectl -n kube-intro port-forward service/web 8080:80
```

In another terminal:

```bash
curl -i http://localhost:8080/
```

If successful, you will receive an HTTP response from NGINX. `port-forward` creates a testing tunnel from the machine running `kubectl` to a resource inside the cluster; it is **not** a way to expose Internet/production services. Press `Ctrl+C` to close the tunnel.

**Connection mental model:** the client calls `Service/web`, and the Service selects Pods by label and endpoint readiness. Thus, replacing a Pod does not force clients to update Pod IPs.

### 7.5. Observe Deployment self-healing

List the Pods, pick an actual name, and delete **only a lab Pod**:

```bash
kubectl -n kube-intro get pods -l app=web-demo
kubectl -n kube-intro delete pod <ten-pod-trong-lab>
kubectl -n kube-intro get pods -l app=web-demo -w
```

Replace `<ten-pod-trong-lab>` with a name returned by the first command. You will see the deleted Pod disappear and a new Pod created to bring the replica count back to 3. The replacement may have a different name, IP, or Node. This is the **ReplicaSet/Deployment controller** working with the scheduler and kubelet.

Note: `kubectl delete pod` in this experiment intentionally introduces drift; do not use Pod deletion as a general fix before investigating the root cause. If Pods repeatedly fail due to misconfiguration, recreating them will repeat the same error.

### 7.6. Update the version and roll back when needed

Change the image from the Alpine NGINX build to the standard NGINX build of the same version to trigger an observable rollout:

```bash
kubectl -n kube-intro set image deployment/web nginx=nginx:1.28.0
kubectl -n kube-intro rollout status deployment/web --timeout=120s
kubectl -n kube-intro rollout history deployment/web
kubectl -n kube-intro get pods -l app=web-demo -o wide
```

Deployment updates the Pod template, creates a ReplicaSet for the new revision, and replaces Pods via rolling update. Run `kubectl -n kube-intro describe deployment web` to view events if a rollout is slow.

Try rolling back:

```bash
kubectl -n kube-intro rollout undo deployment/web
kubectl -n kube-intro rollout status deployment/web --timeout=120s
```

**Deployment rollback only restores the Pod template of a revision**; it does not revert written data, schema migrations, external configuration, or changes in other services. For stateful systems, update strategies must verify backward compatibility and include a dedicated recovery plan.

### 7.7. Manual scaling

```bash
kubectl -n kube-intro scale deployment/web --replicas=5
kubectl -n kube-intro rollout status deployment/web --timeout=120s
kubectl -n kube-intro get pods -l app=web-demo
```

If the cluster has capacity, the Deployment scales up to 5 replicas. If resources are insufficient, some Pods may remain `Pending`. The `scale` command is an example of a manual change; if an HPA controls the same workload, HPA may subsequently adjust replicas according to its metrics and policy.

### 7.8. Clean up the lab environment

Only delete when you are sure the `kube-intro` Namespace was created specifically for this lesson and contains no resources belonging to others:

```bash
kubectl delete namespace kube-intro
```

Deleting a Namespace removes all resources inside that namespace per the Kubernetes deletion lifecycle; verify the right context and scope before running it.

## 8. When Something Goes Wrong: What Kubernetes Tries to Do and What You Must Check

### 8.1. Four common scenarios

**Scenario A — A Deployment Pod is deleted.** The controller detects the missing replica and creates a replacement Pod. If the scheduler assigns the Pod to a suitable Node and the container starts successfully, availability recovers. This is the clearest example of desired-state maintenance.

**Scenario B — A Node loses connectivity.** The control plane can mark the Node not ready and, after appropriate detection/eviction steps, allow controller-managed Pods to be replaced on other Nodes. Timing and outcome depend on cluster configuration, workload type, remaining capacity, and storage. Data stored solely on the failed Node's local disk does not automatically return when a new Pod is created.

**Scenario C — The image does not exist or the app starts and exits.** The Pod may report `ErrImagePull`/`ImagePullBackOff` or `CrashLoopBackOff`. Kubernetes retries pulling/starting according to policy and backoff, but it cannot fix an invalid tag, registry credentials, misconfigured ports, or application bugs. An operator must investigate the root cause.

**Scenario D — The Pod is running, but clients cannot reach the Service.** The Pod may not be passing readiness, the Service selector may be wrong, the application may not be listening on the configured port, EndpointSlice may have no ready endpoints, or network policy may be blocking traffic. Looking only at Deployment replica counts will miss this issue.

### 8.2. Symptom-reading workflow

Proceed from the high-level object down to the specific root cause:

```bash
# 1. Inspect Pod status and placement
kubectl -n kube-intro get deployment,replicaset,pod,service -o wide

# 2. Inspect conditions, event history, and Pod description
kubectl -n kube-intro describe deployment web
kubectl -n kube-intro describe pod <ten-pod>
kubectl -n kube-intro get events --sort-by=.metadata.creationTimestamp

# 3. Read current logs or previous container logs (if restarted)
kubectl -n kube-intro logs <ten-pod> -c nginx --tail=100
kubectl -n kube-intro logs <ten-pod> -c nginx --previous --tail=100

# 4. Check Service selector and endpoints
kubectl -n kube-intro describe service web
kubectl -n kube-intro get endpointslices \
  -l kubernetes.io/service-name=web
```

`--previous` only makes sense when a container has a previous run to fetch logs from; otherwise the command may report that no previous logs exist. For Kubernetes API permission errors, check RBAC for the current identity, e.g., `kubectl -n kube-intro auth can-i get pods`.

| Symptom | What to inspect first | Evidence-based remediation |
|---|---|---|
| Pod `Pending` | `describe pod`, Events, resource requests, taint/affinity, PVC | Adjust requests/constraints or add appropriate capacity/volumes |
| `ImagePullBackOff` | Image name/tag, registry, `imagePullSecrets`, events | Fix image existence and pull credentials; check network access to registry |
| `CrashLoopBackOff` | Current/previous logs, startup command, env vars, probes, OOM | Fix app/config errors; adjust probes and resources based on root cause |
| Pod `Running` but `READY 0/1` | Readiness probe and HTTP endpoint | Verify the app actually listens and returns a valid status |
| Service has no matching endpoints | Service selector, Pod labels, readiness, EndpointSlice | Fix selector/labels or readiness issues |
| Rollout stalled | `rollout status`, `describe deployment`, Events, quotas, requests | Verify the new revision has ready Pods and sufficient resources |
| A Node runs out of capacity | `kubectl describe node`, Pod requests, capacity status | Optimize requests, adjust Pod distribution, or scale Nodes per cluster policy |

**Avoid treating symptoms by scaling replicas indefinitely.** If every Pod fails on startup due to a bad image/config or an unreachable external database, scaling up Pods only multiplies the failures and consumes more resources.

## 9. Principles for Safe Kubernetes Operations

Kubernetes enables automation, but clear operational standards are required for automation to deliver intended results.

1. **Version-control your manifests.** Put YAML/Helm/Kustomize and configuration changes through review, CI/CD, or GitOps workflows. Use `kubectl diff` and server-side dry-run where appropriate to preview changes before applying.
2. **Verify cluster and namespace.** Check `kubectl config current-context` and specify `-n <namespace>` explicitly before modifying or deleting resources; prefer lab environments for experimentation.
3. **Configure requests, probes, and rollout strategies.** Never treat replica count as a guarantee of availability; monitor actual `readyReplicas`, startup duration, and latency/error thresholds.
4. **Minimize privileges and access paths.** Use least-privilege RBAC, dedicated ServiceAccounts where appropriate, restrict network flows with NetworkPolicy when supported by the backend, and handle Secrets properly; avoid granting `cluster-admin` to every workload.
5. **Protect data.** Distinguish stateless from stateful workloads; design PVCs, backups, restores, migration testing, and RPO/RTO targets when applications persist critical data.
6. **Manage capacity and autoscaling.** HPA only scales Pods up/down; during rapid workload growth, also monitor Node capacity, quotas, cost, and dependencies such as databases.
7. **Maintain observability.** Collect appropriate logs, metrics, events, and traces; set alerts on user-impacting signals such as error rates, latency, unready Pods, and failed rollouts.
8. **Test failures and updates.** Choose appropriate rolling update strategies, readiness checks, voluntary disruption budgets (`PodDisruptionBudget` when needed), and practice recovery drills; PDBs do not prevent unexpected failures.

In particular, `maxUnavailable`, PodDisruptionBudgets, or multiple replicas do not replace fault-tolerant application design: in-flight requests, sessions, database connections, graceful shutdown, and data consistency still must be handled properly by the application.

## 10. When to Choose Kubernetes and What Expectations to Avoid

| Context | Assessment |
|---|---|
| A single experimental app, one machine, infrequent changes | A simpler deployment approach is usually sufficient, easier to learn, and easier to operate |
| Multiple APIs/workers needing repeatable deployments and independent scaling | Kubernetes benefits through shared Deployments, Services, and scheduling |
| Multiple Nodes requiring automatic workload replacement and redistribution on Node failure | Cluster controllers and scheduler reduce manual intervention |
| Organization needing resource limits, access control, and standardized deployments across teams | Namespaces, quotas, RBAC, and policies support governance, though intentional configuration is required |
| Critical database workloads requiring high consistency/durability | Can run on Kubernetes, but you must evaluate operators, storage, backups, and operational maturity; a managed database service may be a better fit |

Things you **should not assume**:

- Kubernetes automatically guarantees zero downtime: **no**; it also depends on resources, probes, rollout settings, networking, and application behavior.
- Increasing replicas always increases throughput: **no**, if the bottleneck is the database, Node resources, quotas, or an external dependency.
- Creating a Service automatically exposes it to the Internet: **no**; `ClusterIP` is generally internal to the cluster network.
- Running a Pod means data survives Node loss: **no**; persistent storage and backups must be designed explicitly.
- Default Namespaces provide security isolation equivalent to separate clusters: **no**; additional policies and controls are needed.
- Kubernetes automatically provides CI/CD pipelines or centralized observability: **no**; appropriate tools and workflows must be integrated.

## 11. End-to-End Scenario: Traffic Surges and a Node Fails

Let us apply this mental model to an ordering API with `replicas: 3` and a Service `orders-api`:

**Steady state:** Deployment maintains 3 eligible Pods. The Service provides a stable access name for internal components. The scheduler places Pods across Nodes according to declared requests and constraints; to prevent all 3 replicas from landing in a single failure domain, the team must configure topology spread or anti-affinity rules.

**When traffic surges:** HPA (if installed and receiving metrics) may raise the target to 6 Pods. The ReplicaSet creates new Pods, and the scheduler looks for Nodes. If capacity is sufficient, the Pods become ready and join the Service's endpoints. If capacity is lacking, Pods wait in `Pending`; HPA cannot turn those Pods into `Running` by itself.

**When a Node loses connectivity:** Some Pods may stop serving. Kubernetes components detect the condition according to configured mechanisms and timeouts. Controllers can work to bring the workload back toward the desired replica count on remaining available Nodes. Readiness and the endpoint system help prevent routing new traffic to Pods not marked ready, though users may still see errors during the transition window.

**When deploying a new API version:** Deployment replaces Pods gradually according to its update strategy. If new Pods fail readiness, the rollout can stall. Engineers inspect Events/logs, fix the manifest, or undo the revision—while checking data and dependencies before deciding to roll back.

From this scenario, we can separate four layers of responsibility:

1. **Deployment/ReplicaSet:** how many replicas are needed and how should versions transition?
2. **Scheduler/Node/kubelet:** does the Pod have somewhere to run and can it actually run?
3. **Service/endpoint/network:** do requests reach an eligible replica?
4. **Application/operations:** are requests processed correctly, is data safe, and do users have a good experience?

Kubernetes primarily handles the first three layers through orchestration mechanisms and policies. The fourth layer requires coordinated application design, data engineering, observability, and operational processes.

## 12. Key Terms to Remember and Next Steps

| Term | Quick takeaway |
|---|---|
| **Declarative configuration** | Describing the target end state rather than writing step-by-step imperative commands |
| **Desired state / observed state** | What you want / what the system currently observes |
| **Reconciliation loop** | Control loop continuously reducing the gap between the two states |
| **Control plane / Node** | Decision-making and management layer / where Pods execute |
| **Pod / Deployment / Service** | Where containers run / replica and version lifecycle manager / logical access endpoint |
| **Scheduler / kubelet** | Selects the Node / runs and monitors the Pod on the Node |
| **Readiness / liveness** | Whether ready to receive traffic / whether the container needs to be restarted |
| **PVC / RBAC / HPA** | Storage request / API authorization / automatic replica scaling based on metrics |

**Post-lab self-check:**

- Why does deleting a Pod managed by a Deployment usually result in a new Pod, whereas deleting a standalone Pod without a controller provides no such guarantee?
- If a Deployment shows `replicas: 5` but only `readyReplicas: 2`, which objects and signals would you check first?
- Why can a Service with a stable DNS name still have no endpoints to serve traffic?
- HPA requested additional Pods, yet they remain `Pending`: which orchestration mechanism should you inspect?
- In what scenarios does Kubernetes automatically recover a workload but **fail** to recover its data?

Core takeaway: **Kubernetes orchestrates the process of converging containerized workloads toward a desired state across a dynamic cluster.** Pods are the execution units; Deployments manage replicas and versions; Services stabilize access paths; and the scheduler, kubelet, and controllers coordinate via the Kubernetes API to turn declarations into running operations. Subsequent topics on networking, storage, scheduling, RBAC, and autoscaling build directly on this model to operate systems under control.
