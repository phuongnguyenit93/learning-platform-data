# Creating a Local Kubernetes Cluster and Inspecting Nodes and System Components

## 1. Lesson Objectives

In Kubernetes, a *cluster* is a set of machines running workloads under the coordination of a **control plane**. Before deploying applications, you need to verify that the Kubernetes API is reachable, nodes are ready, system components are healthy, and internal networking can serve Pods.

After this lesson, you will be able to:

- Create a local Kubernetes cluster consisting of **1 control-plane node and 2 worker nodes** using **kind** (*Kubernetes IN Docker*).
- Distinguish the roles of the control plane, kubelet, container runtime, and networking/DNS components.
- Use `kubectl` to verify the right context, node status, control plane health, and workloads in the `kube-system` namespace.
- Deploy a small workload to verify scheduling, DNS resolution, and Service connectivity.
- Read initial failure symptoms, gather evidence with `describe`, `logs`, and `events`, and clean up test resources.

**Scope:** This guide sets up a cluster on a development machine for learning. The cluster has a single control plane so it **does not have high availability (HA)**, and does not represent production security, backup, or upgrade procedures.

## 2. How Does a Local Kubernetes Cluster Work?

With **kind**, each Kubernetes node runs inside a **container on a Docker host**. Inside the node container are `kubelet` and a container runtime (typically `containerd`); application Pods are in turn managed by the node's runtime. Thus, Docker on your personal machine hosts the containers representing nodes, while Kubernetes orchestrates Pods **inside the cluster**.

```mermaid
flowchart TB
    user["Dev machine: kubectl, kind, Docker"] -->|"kubectl calls HTTPS API"| api["kube-apiserver<br/>control-plane node"]
    api <-->|"Read/write state"| etcd["etcd"]
    sched["kube-scheduler"] -->|"Watches and assigns Pods to nodes via API"| api
    ctrl["kube-controller-manager"] -->|"Reconciles desired state"| api
    cpK["kubelet on control-plane node"] -->|"Reports status, receives PodSpec"| api
    w1["kubelet on worker 1"] -->|"Reports status, receives PodSpec"| api
    w2["kubelet on worker 2"] -->|"Reports status, receives PodSpec"| api
    cpK --> sys["System Pods"]
    w1 --> p1["Application Pods"]
    w2 --> p2["Application Pods"]
```

| Component | Function to Understand | Verifiable Evidence |
| --- | --- | --- |
| `kube-apiserver` | Entry point for commands and Kubernetes API requests | `kubectl cluster-info`, `/readyz` endpoint |
| `etcd` | Stores cluster configuration state | Pod `etcd-...` on the control plane |
| `kube-scheduler` | Selects an appropriate node for unassigned Pods | Pod `kube-scheduler-...`, Pod's `NODE` field |
| `kube-controller-manager` | Drives actual state toward desired state | Pod `kube-controller-manager-...` |
| `kubelet` | Agent on **each node**, manages Pods via the container runtime and reports node status | `kubectl describe node`; does not run as a dedicated `kubelet` Pod by default |
| `kube-proxy` | Implements Service networking in the default kind configuration | DaemonSet/Pod `kube-proxy` in `kube-system` |
| CNI, e.g., `kindnet` | Establishes Pod network connectivity | DaemonSet/Pod `kindnet` in the default kind cluster |
| `CoreDNS` | Resolves DNS names for Services and Pods | Deployment/Pod `coredns`, `nslookup` queries |

**Desired state principle:** When creating a Deployment with one replica, Kubernetes records that request via the API. Controllers create/maintain the corresponding Pod, the scheduler picks a node, and kubelet on that node makes the Pod run. Observing with `kubectl` verifies each link in the orchestration chain.

> Do not assume that the Docker host, node containers, and Pods are at the same layer. Running `docker ps` on the development machine shows **the kind nodes**; running `kubectl get pods` shows **Kubernetes Pods**.

## 3. Environment Preparation

This guide uses **Docker + kind + kubectl**. Install the tools for your OS from official sources before running commands. Command examples are written to work in both Bash and PowerShell, except for creating the config file in the next step.

- **Docker Engine** running; on Windows you can use Docker Desktop with the WSL 2 backend and Linux containers mode.
- **kind** to create, list, and delete local clusters.
- **kubectl** compatible with the cluster's Kubernetes version (ideally within one minor version skew of the API server).
- Internet access to pull node images and container images on the first run.
- Recommended resources for the three-node example: around **4 logical CPUs, 6–8 GiB available RAM**, and sufficient disk space for images. Actual needs vary by OS and images.

Verify tools:

```bash
docker version
docker info --format '{{.OSType}}'
kind version
kubectl version --client
```

`docker info` should report an appropriate container OS type, usually `linux`; `docker version` must reach the server. If Docker has not started or is in Windows containers mode, resolve that before creating the cluster.

**Protecting your existing context:** If your machine already accesses other clusters, note the current context before doing the lab:

```bash
kubectl config current-context
kubectl config get-contexts
```

The first command may report no current context on a freshly installed machine, which is not an error. When finished with the lab, you can switch back to your original context.

## 4. Creating a Three-Node Cluster with kind

### 4.1. Writing the Cluster Configuration

In a practice directory on your machine, create `kind-config.yaml` with the exact content:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

This configuration declares **one control plane** to manage state and **two workers** to execute workloads. kind handles the default foundational components needed for the exercise. There is no need to install kubeadm, etcd, or a separate CNI on your development machine.

### 4.2. Initializing the Cluster

Run in the directory containing `kind-config.yaml`:

```bash
kind create cluster --name lab-k8s --config kind-config.yaml --wait 5m
```

- `--name lab-k8s`: names the cluster to avoid confusion with other clusters.
- `--config`: applies the node count/role configuration.
- `--wait 5m`: tells kind to wait up to five minutes for the control plane to reach readiness. Returning successfully **does not replace** the end-to-end checks below.

kind usually creates a Kubernetes context named **`kind-lab-k8s`** in kubeconfig. Verify and explicitly select the context before any further commands:

```bash
kind get clusters
kubectl config get-contexts
kubectl config use-context kind-lab-k8s
kubectl config current-context
kubectl cluster-info --context kind-lab-k8s
```

Expect `kind get clusters` to list `lab-k8s`, `current-context` to be `kind-lab-k8s`, and `cluster-info` to display the Kubernetes control plane and API address (usually a localhost address with a port mapped from Docker). Do not hardcode the API port because kind may choose a different port each time a cluster is created.

### 4.3. Inspecting the Nodes

```bash
kubectl get nodes -o wide
kubectl wait --for=condition=Ready nodes --all --timeout=180s
```

**Illustrative** example (version, IP, age, and order may differ):

```text
NAME                    STATUS   ROLES           AGE   VERSION
lab-k8s-control-plane   Ready    control-plane   ...   v1.x.y
lab-k8s-worker          Ready    <none>          ...   v1.x.y
lab-k8s-worker2         Ready    <none>          ...   v1.x.y
```

Passing criteria: **all three nodes** present with `STATUS=Ready`. `ROLES=<none>` on workers can be **normal** since it is just a display label, not an error signal. Worker roles do not require a dedicated label; use status, taints, and scheduled Pods to analyze scheduling.

Inspect a node, replacing the name with the actual output if needed:

```bash
kubectl describe node lab-k8s-worker
```

Focus on these sections:

| Section from `describe node` | How to Interpret |
| --- | --- |
| `Conditions` | `Ready=True` indicates the node serves workloads; also inspect `MemoryPressure`, `DiskPressure`, `PIDPressure`, `NetworkUnavailable` if present |
| `Capacity` / `Allocatable` | Total resources and resources available for Pods |
| `Taints` | Constraints affecting the scheduler's ability to place Pods |
| `Non-terminated Pods` | List of Pods currently on the node |
| `Events` | Events related to node lifecycle, if still within the event retention period |

**Note:** `Ready=True` is a necessary condition, but it does not prove applications can pull images, resolve DNS, or reach Services. Therefore you must continue checking system components and running a smoke test.

## 5. Inspecting the Control Plane and System Components

### 5.1. API Server and Readiness Status

```bash
kubectl cluster-info
kubectl get --raw='/readyz'
kubectl get --raw='/readyz?verbose'
```

Expect `/readyz` to return `ok`; the verbose variant lists individual readiness checks of the API server. This endpoint checks the **API server**, not all nodes, DNS, or applications. If the API is unreachable, check the context, Docker status, and kind cluster first.

### 5.2. Observing the kube-system Namespace

```bash
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets,services -n kube-system
kubectl rollout status deployment/coredns -n kube-system --timeout=180s
kubectl get pods -A -o wide
```

Typically in a default kind cluster you will see:

- **Static Pods** of the control plane: `kube-apiserver`, `etcd`, `kube-controller-manager`, `kube-scheduler` on the control-plane node. These Pods are managed by kubelet from static manifests and represented in the API as *mirror Pods*.
- Deployment `coredns`: provides internal cluster DNS; needs enough ready replicas.
- DaemonSet `kube-proxy`: runs the Service networking agent on nodes in the default configuration.
- CNI DaemonSet `kindnet` in kind clusters using the default network configuration; Pod count typically matches the appropriate nodes.

Focus on `READY`, `STATUS`, `RESTARTS`, `NODE`, and Pod age. Shortly after creation, some Pods may briefly show `ContainerCreating`; wait a short time and check again. Pods belonging to a finished Job may display `Completed` without being an error.

**Do not assume a fixed Pod list for every kind version:** Kubernetes configuration, kind release, and networking options can change deployed components. The goal is to know **roles**, verify which components are actually enabled, and explain differences.

### 5.3. Checking Events and StorageClass

```bash
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl get storageclass
```

Events help trace `FailedScheduling`, `FailedMount`, image pull errors, and container startup errors. Events have a finite retention period and do not replace logs or long-term observability systems.

`StorageClass` shows whether the cluster has a dynamic volume provisioning class. Some kind versions/distributions install a default storage class for testing, but **do not assume every Kubernetes cluster has one**. This lesson does not create a PVC yet, as the focus is node and network readiness.

`kubectl top nodes` requires **Metrics Server** or an equivalent metrics API; kind does not provide Metrics Server by default. If `top` reports no Metrics API, you cannot conclude the cluster is broken.

## 6. End-to-End Testing: Scheduling, DNS, and Service

To prove the cluster is usable, create a dedicated namespace and run an nginx Deployment, an internal Service, and a DNS/HTTP test Pod.

### 6.1. Creating the Test Workload

First re-verify that the context points to the local cluster:

```bash
kubectl config current-context
```

The output must be `kind-lab-k8s`. Then run:

```bash
kubectl create namespace cluster-lab
kubectl -n cluster-lab create deployment web --image=nginx:stable-alpine
kubectl -n cluster-lab rollout status deployment/web --timeout=180s
kubectl -n cluster-lab expose deployment web --name=web --port=80 --target-port=80
kubectl -n cluster-lab get deployment,pods,services -o wide
kubectl -n cluster-lab get endpointslices -l kubernetes.io/service-name=web
```

Expected results:

1. Deployment `web` has its replica available; the corresponding Pod has `STATUS=Running`.
2. The Pod is assigned to a node in the `NODE` column, showing that the scheduler and kubelet processed the workload.
3. Service `web` has type `ClusterIP` and TCP port 80; EndpointSlice has an endpoint for the ready `web` Pod. Pod IP and ClusterIP may change on each creation.

Deployment is a clear illustration of desired state: if the container has not started yet, the Deployment may exist while `AVAILABLE` remains 0. Do not treat a successful `create` command as proof that the application is ready.

### 6.2. Testing DNS and Service Access from Inside the Cluster

Create a BusyBox Pod that stays up long enough to run commands via `kubectl exec`:

```bash
kubectl -n cluster-lab run toolbox --image=busybox:1.36 --restart=Never -- sleep 3600
kubectl -n cluster-lab wait --for=condition=Ready pod/toolbox --timeout=180s
kubectl -n cluster-lab exec toolbox -- nslookup kubernetes.default.svc.cluster.local
kubectl -n cluster-lab exec toolbox -- nslookup web.cluster-lab.svc.cluster.local
kubectl -n cluster-lab exec toolbox -- wget -qO- http://web:80
```

Interpretation:

- `kubernetes.default.svc.cluster.local` resolves to the ClusterIP of the built-in `kubernetes` Service in the `default` namespace: proof that cluster DNS works.
- `web.cluster-lab.svc.cluster.local` resolves: CoreDNS recognizes Service names in namespace `cluster-lab`.
- `wget` returns the default nginx HTML page: at least one traffic path from the test Pod through the Service reached a backend Pod.

The short name `web` works because Pod `toolbox` and Service `web` are in the same namespace. Using the full name helps avoid namespace confusion. This test verifies basic Service/DNS paths; it **does not automatically prove** that traffic crossed two different workers. To evaluate inter-node networking, check the `NODE` of both Pods and explicitly schedule them on two different nodes.

When finished:

```bash
kubectl -n cluster-lab get pods -o wide
kubectl delete namespace cluster-lab
```

Deleting the namespace deletes the Deployment, Service, and test Pods inside it. Only run this while the context is still `kind-lab-k8s`.

## 7. Evidence-Based Troubleshooting

Start from the **narrowest failing scope**: tools/Docker → context/API → node → system Pods → application Pods → DNS/Service. Common diagnostic commands:

```bash
kind get clusters
kubectl config current-context
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
kubectl describe node lab-k8s-worker
```

When you know a specific Pod name, use `kubectl describe pod <pod-name> -n <namespace>`, `kubectl logs <pod-name> -n <namespace>`, and `kubectl logs <pod-name> -n <namespace> --previous` (if a container previously ran and restarted). In PowerShell/Bash, **replace** strings in `<...>` with the actual names before running.

| Symptom | Check First | Common Causes and Remediation |
| --- | --- | --- |
| `kind create cluster` cannot connect to Docker | `docker version`, `docker info` | Docker daemon not running; Docker Desktop using Windows containers; switch to Linux containers |
| Cluster creation fails pulling images | Output of `kind create cluster`, registry connectivity | Internet connection, DNS, proxy, firewall, or disk; check image pull capability and environment proxy settings |
| `kubectl` reports `connection refused` or timeout | `kubectl config current-context`, `kind get clusters`, `docker ps` | Wrong context; cluster deleted; node/control-plane container not started |
| Node `NotReady` | `kubectl describe node ...` and `kubectl get pods -n kube-system` | Insufficient CPU/RAM/disk, kubelet or CNI failure; read `Conditions` and `Events` before fixing |
| CoreDNS `Pending` / `CrashLoopBackOff` | `kubectl describe pod`, `kubectl logs -n kube-system deployment/coredns` | Scheduling, networking, configuration, or resource limits; cannot conclude from status name alone |
| Test Pod `Pending` | `kubectl -n cluster-lab describe pod ...` | Resource shortage, taint/affinity, or scheduler cannot find a node; read `FailedScheduling` |
| Pod `ImagePullBackOff` | `kubectl describe pod` and Events | Wrong image, registry error, network restriction, or authentication |
| DNS resolves but HTTP fails | `get pods,svc,endpointslices`; `describe` Pod | Backend not Ready, Service has no ready endpoints, port or selector mismatch, or network issue |
| `kubectl top nodes` errors | `kubectl get apiservices` | Metrics API not installed; not direct evidence of a node being `NotReady` |

If API objects do not provide enough information or the cluster has not started, collect logs from kind:

```bash
kind export logs --name lab-k8s ./kind-logs
```

The `kind-logs` directory holds evidence to inspect kubelet, the control plane, and the node environment. Avoid deleting cluster data just to "retry" before identifying the root cause; recreating can erase failure traces.

### Analysis Example: Pod Stuck in Pending

Suppose `kubectl -n cluster-lab get pods` shows `web-...` in `Pending`. Follow this order:

1. `kubectl -n cluster-lab describe pod <pod-name>`: inspect `Events` for `FailedScheduling`.
2. `kubectl get nodes` and `kubectl describe node ...`: cross-check `Ready`, `Allocatable`, and `Taints`.
3. If `FailedScheduling` reports insufficient CPU/memory, reduce the workload or increase Docker host resources; if it reports a taint, review tolerations and eligible nodes.
4. If the Pod already has a `NODE` assigned but the container is not running, move on to inspect image pulling, volume mounts, and container logs. Stop blaming the scheduler for every failure.

This approach moves from symptoms → evidence → hypothesis → small verifiable change.

## 8. Cleanup and Environment Safety

If you still need the cluster for upcoming lessons, **keep the cluster** and delete only the `cluster-lab` namespace as in step 6. If you no longer need the cluster, verify its name and delete it:

```bash
kind get clusters
kind delete cluster --name lab-k8s
kind get clusters
```

Deleting a cluster destroys all Kubernetes data **inside that kind cluster**, including Pods, Services, and local volumes attached to the cluster. Do not run this command on a cluster holding data you want to keep.

If you were originally using another context, return `kubectl` to the previous context with:

```bash
kubectl config get-contexts
kubectl config use-context PREVIOUS_CONTEXT_NAME
```

Replace `PREVIOUS_CONTEXT_NAME` with the name noted in step 3. After deleting a kind cluster, its corresponding context is usually also removed from kubeconfig by kind.

## 9. Self-Assessment of Results

A cluster meets the lab objective when you can **explain the evidence yourself**, rather than copying a screen of successful commands:

| What to Prove | Minimum Evidence |
| --- | --- |
| Operating on the right cluster | `kubectl config current-context` is `kind-lab-k8s` |
| Control plane accepts requests | `kubectl cluster-info` is reachable and `/readyz` returns `ok` |
| Nodes can accept workloads | All three nodes are `Ready`; `describe node` shows no blocking pressure/conditions |
| Core components are serving | CoreDNS is ready; control plane Pods and enabled network components are running normally |
| Scheduling and kubelet work | Deployment `web` has `Available` replicas, Pod is `Running` and assigned to a node |
| DNS/Service available | Pod `toolbox` resolves the Service name and receives HTML from `http://web:80` |

**Review Questions**

1. Why is `kubectl get nodes` showing `Ready` insufficient to prove DNS and Services work?
2. Why can you see three nodes in a kind cluster with `docker ps`, yet must use `kubectl` to see Pods running inside the nodes?
3. When a Deployment exists but its Pod is `Pending`, which stages might the scheduler, kubelet, and container runtime be at?
4. Why does a worker with `ROLES=<none>` not mean the node cannot serve workloads?
5. If `nslookup web.cluster-lab.svc.cluster.local` succeeds but `wget http://web:80` fails, which objects do you check next and why?

Connecting to broader orchestration: the cluster just created is your environment to continue learning **Deployments/ReplicaSets**, **Service networking**, **storage**, **scheduling**, **RBAC**, and **autoscaling**. These capabilities all rely on desired-state control loops, though some may require additional addons or configuration before testing.

### References

- [kind – Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Kubernetes – Install Tools](https://kubernetes.io/docs/tasks/tools/)
- [Kubernetes – Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/)
- [Kubernetes – API Health Endpoints](https://kubernetes.io/docs/reference/using-api/health-checks/)
- [Kubernetes – Debugging a Cluster](https://kubernetes.io/docs/tasks/debug/debug-cluster/)
