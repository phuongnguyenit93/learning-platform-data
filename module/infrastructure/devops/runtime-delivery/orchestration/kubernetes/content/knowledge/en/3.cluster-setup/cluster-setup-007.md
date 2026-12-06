# Setting Up Essential Utilities and Distinguishing Core Components from Add-ons

## Lesson Objectives

To deploy a Kubernetes workload, you usually need more than a single `kubectl apply` command. A cluster needs components to control and run Pods, network paths between Pods, management tools, and sometimes DNS, metrics collection, storage, Ingress/Gateway, or monitoring. Without distinguishing these groups, beginners often make two mistakes: **installing too many things before there is a need** and **assuming that successfully creating a cluster means every operational capability is ready**.

After this lesson, you will be able to:

- Distinguish **core control-plane components**, **Node components**, **add-ons**, **admin workstation tools**, and **applications running on the cluster**.
- Explain why CNI, CoreDNS, kube-proxy or alternatives, Metrics Server, CSI drivers, and Ingress controllers serve different roles.
- Choose an appropriate toolset for learning with `kind`/`kubectl` or building a cluster with `kubeadm`, and understand responsibility boundaries in managed Kubernetes.
- Check host prerequisites, access permissions, `kubectl` contexts, tool versions, Node resources, DNS, and Pod/Service connectivity.
- Observe which components come pre-installed and evaluate an add-on by **need → dependencies → permission scope → verification method → removal method**.
- Practice creating a lab cluster, deploying a sample workload, verifying DNS/Services, and exploring Metrics Server installation via Helm.
- Diagnose common scenarios such as Nodes `NotReady` due to Pod networking, `kubectl top` returning no data, Ingress not routing, or PVCs stuck `Pending`.

**Scope:** This lesson is in the *Cluster Setup* chapter of the Kubernetes module covering orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Content uses desired-state and safe operational principles; it does not assume every cluster shares the same add-ons or bootstrap method. New installation commands in the hands-on sections are strictly for a **lab cluster you own**.

## 1. First Question: "What Needs to Be Installed" Means Installed Where?

Consider an engineer wanting to release a three-replica HTTP application onto Kubernetes. There are at least four distinct locations to separate:

1. **Admin machine (workstation/CI runner):** runs `kubectl`, Helm, or GitOps/CI tools. This machine usually does not run cluster Pods.
2. **Control plane:** where the Kubernetes API receives changes, stores configuration, and makes control decisions.
3. **Worker Node:** where kubelet coordinates with the container runtime to run containers of assigned Pods.
4. **Cluster services/add-ons:** provide Pod networking, DNS, metrics, storage capabilities, or routing as required by applications.

```mermaid
flowchart TB
    Operator["Workstation / CI<br/>kubectl, Helm, kubeconfig"] -->|"Kubernetes API (TLS)"| API["Control plane<br/>kube-apiserver"]
    subgraph CP["Control plane"]
       API <--> E[("etcd")]
       SCH["kube-scheduler"]
       CM["kube-controller-manager"]
    end
    API <--> SCH
    API <--> CM
    API -->|"PodSpec, status"| N1
    subgraph N1["Worker Node A"]
       K1["kubelet"]
       CRI1["Container runtime"]
       P1["Application Pod"]
       K1 --> CRI1 --> P1
    end
    API -->|"PodSpec, status"| N2
    subgraph N2["Worker Node B"]
       K2["kubelet"]
       CRI2["Container runtime"]
       P2["Application Pod"]
       K2 --> CRI2 --> P2
    end
    subgraph ADD["Optional services / add-ons per configuration"]
       CNI["Pod networking / CNI"]
       DNS["CoreDNS"]
       MET["Metrics Server"]
       CSI["CSI / storage"]
       ING["Ingress / Gateway controller"]
    end
    N1 -. "Networking and services" .-> ADD
    N2 -. "Networking and services" .-> ADD
```

This diagram illustrates functions, not a fixed process layout. A single-Node cluster may place control plane and workloads on the same machine; add-on services may run as Pods inside the cluster, DaemonSets across Nodes, or externally managed by a provider.

**Classify by role, not command name:** `kubectl` is a client running on the admin machine; `kubelet` is an agent on Nodes; `kubeadm` is a bootstrap tool; `CoreDNS` is a DNS service; `Metrics Server` is a metrics source add-on. Having the client CLI installed does not mean a cluster has been built.

## 2. Distinguishing "Core", "Node", "Add-on", and "Utility"

### 2.1. Core Control-Plane Components

| Component | Responsibility | Role During Cluster Operation |
|---|---|---|
| `kube-apiserver` | Serves the Kubernetes API; handles authn, authz, admission, and reading/writing state via the datastore | Central entry point for admin commands and controllers |
| `etcd` | Key-value store holding cluster state data | Must be protected, backed up, and managed for availability |
| `kube-scheduler` | Selects suitable Nodes for unassigned Pods | Decides Pod placement based on requests and constraints |
| `kube-controller-manager` | Runs multiple state-reconciliation controllers (Deployment, ReplicaSet, Node, Job, etc.) | Continuously works to drive observed state toward target |
| `cloud-controller-manager` (if cloud-integrated) | Connects certain Kubernetes features to cloud infrastructure APIs | May be essential per environment; not present in every self-managed cluster |

These components handle control, state storage, and scheduling; they **do not replace the container runtime for running applications**.

### 2.2. Node Components

| Component | Function |
|---|---|
| `kubelet` | Watches Pods assigned to the Node, instructs the runtime to run containers, executes probes, and reports status |
| CRI-compatible container runtime | Pulls images, manages Pod sandboxes and container lifecycles (e.g., containerd, CRI-O) |
| Node networking implementation | Connects Pods to the network, allocates/routes IPs per the chosen solution; usually via CNI |
| `kube-proxy` or alternative dataplane | Forwards Service traffic according to the cluster's deployment model |

**Distinguish `kube-proxy` carefully:** it is commonly listed as a Node component in Kubernetes architecture and installed by default by bootstrap tools, yet some networking solutions can replace kube-proxy's Service forwarding function. Therefore do not assert that "every valid cluster must have kube-proxy Pods."

### 2.3. What Is an Add-on?

An **add-on** is a component adding specific functionality to a cluster, usually deployed and upgraded independently of the Kubernetes control plane. Familiar examples include CoreDNS, Metrics Server, CSI drivers, Ingress controllers, dashboards, or observability agents.

Key point: **"add-on" does not mean "optional/unnecessary."** A Linux cluster created with kubeadm normally needs a Pod network solution (typically a CNI plugin) for Pods to have full network connectivity. Even if networking is distributed as an add-on, it remains a **critical functional dependency** for most workloads.

Classify using three questions:

1. **Is it a control-plane component or basic Pod execution mechanism?** If yes, group it as core/Node by function.
2. **Does it add a capability needed by applications or the cluster deployment?** If yes, treat it as an add-on/integration.
3. **Is it purely a CLI used to operate, install charts, or inspect the system?** If yes, it is an operator-side tool, even if it creates objects inside the cluster.

### 2.4. Summary Classification Table

| Name | Primary Category | Present by Default in Every Cluster? | When Actually Needed? |
|---|---|---|---|
| `kube-apiserver`, `etcd`, scheduler, controller-manager | Core control plane | Management architecture differs in managed services; functions are foundational | To operate the Kubernetes API and control the cluster |
| `kubelet`, CRI runtime | Node Pod-execution components | Equivalent mechanism needed on Nodes running workloads | To execute Pods |
| `kube-proxy` | Common Node/Service dataplane component | May be replaced by another dataplane | When implementing Service forwarding via kube-proxy |
| CNI/network implementation | Pod network integration, often packaged as an add-on | No single mandatory choice across all distributions | So Pods have cluster-model network connectivity |
| CoreDNS | DNS add-on | Common, may be bootstrapped by default | When workloads need Service discovery and cluster DNS |
| Metrics Server | Resource metrics add-on | Not default in every cluster | `kubectl top`; HPA using CPU/memory metrics |
| CSI driver / StorageClass | Storage integration | Depends on infrastructure or distribution | PVCs, persistent storage, dynamic volume provisioning when needed |
| Ingress controller | Edge HTTP routing add-on | Not default | When using Ingress resources to route HTTP(S) into the cluster |
| Gateway API controller | Additional edge/network controller | Not default | When using Gateway API and needing an implementation |
| cert-manager | Certificate automation add-on | Not default | When managing certificate lifecycles through Kubernetes |
| Prometheus/log agents/OTel collector | Observability add-ons | Not default | Monitoring, logs, and traces per operational requirements |
| `kubectl` | Admin machine CLI | Must be installed where used, or pre-provided in an environment | Sending queries and changes via the Kubernetes API |
| `kubeadm` | Self-managed cluster bootstrap and upgrade tool | Not needed on workstation when using managed or kind | Used when building clusters with kubeadm |
| `kind`/Minikube | Local learning cluster tools | Not components running inside clusters | Creating test environments |
| Helm | Application/chart management CLI | Optional | Packaging/installing/upgrading/rolling back apps or add-ons via charts |
| Kustomize | Manifest transformation tool; built into `kubectl -k` | Workflow-dependent | Producing config variants across environments |

The "core vs. add-on" classification reflects **roles and operational responsibilities**; installation packaging differs across kubeadm, kind, cloud managed services, and other distributions.

## 3. Identifying Requirements Before Installing Utilities

Teams running a stateless API, a stateful database API, and a multi-service public platform have different needs. Use this matrix to avoid installing every add-on just because "Kubernetes usually has it."

| Requirement | Components/Capabilities to Consider | Evidence to Verify |
|---|---|---|
| Cluster accepts manifests and runs Pods | API/control plane, scheduler, kubelet, runtime, Pod network | Nodes `Ready`, Pods scheduled to Nodes and `Ready` |
| Pods call Services by name | CoreDNS or equivalent DNS, Service dataplane, Pod network | DNS resolution succeeds and Service connection works |
| Monitor CPU/RAM via `kubectl top` | Metrics Server and compatible metrics API | `kubectl top nodes/pods` returns data |
| HPA on CPU/RAM | Metrics API, HPA, proper requests, Node capacity | HPA receives metrics and Pods can be scheduled |
| PVCs with durable data | Corresponding CSI/in-tree integration, StorageClass, storage backend | PVC `Bound`, Pod mounts volume cleanly, backups exist |
| Public HTTP by hostname/path | Ingress/Gateway controller, external DNS, TLS, load balancer/entrypoint | Requests traverse entrypoint to Service/Pods |
| Administrative authorization | RBAC, ServiceAccount, identity integration, admission policies | Only authorized identities can modify resources |
| Logs/metrics/traces and alerts | Observability platform per organizational standards | Data, dashboards, and alerts verified |
| Chart-based releases | Helm, reviewed charts, version management | Can inspect diff, history, and scoped rollbacks |

One capability can require **multiple pieces**. For example, an Ingress object accepted by the API does not mean the Internet can reach it: you still need an Ingress controller, a path bringing external traffic to the controller, DNS, and TLS. Likewise, creating a PVC does not mean a driver and storage backend exist to provision disks.

## 4. Three Ways to Set Up a Cluster and What Comes Pre-Installed

### 4.1. Local Learning Clusters: kind or Minikube

`kind` runs Kubernetes Nodes as containers on a development machine, useful for learning manifests, Pods, Deployments, Services, and basic networking/control behaviors. Minikube is another option providing a local environment with an appropriate driver.

Pros: fast creation/deletion, reproducible, narrow blast radius. Limitations: networking and storage differ from production, certain LoadBalancer/CSI/cloud-controller integrations may be absent, and HA or fault domains do not reflect real infrastructure.

### 4.2. Self-Managed Clusters with kubeadm

`kubeadm` helps create the control plane and join Nodes. It **does not replace** kubelet, the container runtime, or choosing a Pod networking solution.

Usually before bootstrapping you must prepare:

- Linux machines, stable Node addresses and connectivity, valid DNS/hostnames.
- A CRI-compatible container runtime, matching cgroup config, and kernel/network/port prerequisites for the Kubernetes version.
- Compatible `kubelet` and `kubeadm` versions; a supported sequential upgrade plan.
- Strategy for control-plane endpoint, certificates, PKI, etcd, backups, authorization, and resilience suited to the environment.
- Pod networking design and CIDR ranges not overlapping infrastructure networks; exact ranges depend on the CNI and architecture.

When running `kubeadm init`, control-plane components and some default add-ons like CoreDNS/kube-proxy may be installed; **you must install an appropriate Pod network add-on** per your chosen solution's docs. Depending on distribution, CoreDNS may remain `Pending` until Pod networking works. Do not treat that `Pending` Pod as proof that "`kubeadm init` failed completely" while network prerequisites are incomplete.

**Never run `kubeadm init/reset/join` on a machine serving production just to try a lesson.** Those commands alter cluster/Node state and belong in dedicated runbooks. This lesson uses kind as a safe lab.

### 4.3. Managed Kubernetes (Cloud/Enterprise Services)

Providers may operate the control plane and pre-install Pod networking, DNS, certain CSI drivers, load balancer integrations, or metrics collection. You generally manage Node pools or compute settings, namespaces, permissions, app manifests, and any extra add-ons you install yourself.

Do not blindly apply CNI or kube-proxy installation guides from a kubeadm cluster onto a managed cluster: they may be provider-managed or use different implementations. Before installing an add-on, consult documentation for the **exact distribution and cluster version**.

| Question | kind | kubeadm | Managed Kubernetes |
|---|---|---|---|
| Who creates and runs the control plane? | kind creates simulated Nodes via containers | Self-managed by your team | Provider handles most responsibilities |
| Who provides runtime/Nodes? | kind Node image and host container engine | Configured by your team | Provider and/or team per Node pool model |
| Who sets up the Pod network? | kind provides a default network per config | Team selects and installs suitable solution | Usually provider integration/configuration |
| CoreDNS/Service dataplane built in? | Usually present by default in basic kind clusters | Depends on bootstrap steps and network add-on | Service-dependent; verify |
| Metrics Server/CSI/Ingress by default? | Do not assume all are present | Team decides per requirement | Varies by provider/plan configuration |
| Suitable for this lab? | **Yes**, easy to create/delete | Only with dedicated lab Nodes | Possible, if granted an isolated test environment and proper permissions |

## 5. Setting Up Tools on the Admin Machine

### 5.1. Minimal Toolset

Depending on goals, you can prepare:

| Tool | Where Needed? | When Used? | Check Presence |
|---|---|---|---|
| `kubectl` | Workstation or CI runner | Querying/administering Kubernetes API | `kubectl version --client` |
| `kind` | Learning machine with container engine | Creating local lab clusters | `kind version` |
| Docker or kind-supported container engine | Machine running kind | Base platform running kind Node containers | `docker info` or engine-specific command |
| Helm | Machine releasing apps/add-ons via charts | Templating, install/upgrade, rollback | `helm version` |
| `kubeadm` | Nodes of a kubeadm cluster | Init/join/upgrade per workflow | `kubeadm version` |
| `kubelet` | Nodes running Pods | Maintaining containers and reporting Pod status | Usually managed via Node system service |
| `crictl` (cri-tools) | Node or debug environment with CRI access | Inspecting runtime state when `kubectl` is insufficient | `crictl --version` |

**You do not need `kubeadm`, `kubelet`, or containerd on a workstation just to send `kubectl` requests to an existing cluster.** Conversely, having `kubectl` installed does not mean a cluster exists or that you hold admin rights.

### 5.2. Where to Get Packages?

Because installation steps and versions vary by OS, follow official instructions for your version rather than copying unverified binary download commands:

- `kubectl`: [Install Tools](https://kubernetes.io/docs/tasks/tools/) — supports common platforms.
- `kind`: [kind – Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/).
- Helm: [Helm – Installing Helm](https://helm.sh/docs/intro/install/).
- `kubeadm`/`kubelet`: [Installing kubeadm](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/).
- Runtime/CRI tools: follow Kubernetes and Node distribution guides; avoid unintentionally installing multiple runtimes/sockets.

On Windows you can use PowerShell and an appropriate package manager; on macOS/Linux you can use system package managers. In enterprises, follow mirror/proxy, checksum/signature, and approved package source policies.

### 5.3. Checking Tools and Versions

```bash
kubectl version --client
kubectl config get-contexts
kubectl config current-context

# When using kind for lab environments
kind version
docker info

# When deploying charts
helm version
```

Not every machine needs all tools installed. If `kind version` or `helm version` prints "command not found", install them only when your lesson or work actually requires them.

**Version compatibility:** `kubectl` and the API server must fall within Kubernetes' supported skew range; `kubeadm`, `kubelet`, runtimes, and add-ons also have their own version matrices. Do not treat "the CLI runs" as proof of compatibility when upgrading a cluster. For existing clusters, read the server version and consult the version skew policy before updating tools.

### 5.4. kubeconfig: Connectivity and Permissions

`kubectl` uses **kubeconfig** to locate the API endpoint, CA/trust material, authentication credentials, and contexts combining cluster + user + default namespace. A kubeconfig file can contain tokens or credential references; treat it as sensitive data.

Verification commands:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i list pods --all-namespaces
```

If `cluster-info` fails to connect, check missing kubeconfig, wrong API endpoint, DNS/VPN, certificates, or credentials. If connectivity succeeds yet `auth can-i` returns `no`, that is an RBAC/admission permission issue, not a dead cluster.

**Mandatory habit before making changes:** inspect the context, target the exact namespace, and act only on clusters you are permitted to operate. When working across multiple environments, passing `--context <context-name>` to `kubectl` reduces the risk of acting on the wrong cluster.

## 6. Practice Part A: Creating a Lab Cluster with kind

The lab uses the fixed name `addons-lab`; kind usually creates the corresponding context `kind-addons-lab`. Before creating, ensure:

- The machine has sufficient CPU/RAM/disk and the container engine is running. If the machine runs many workloads, reduce lab resources or use a single-Node config.
- You are allowed to create/delete local clusters. Never use these commands to manage production Nodes.
- Needed registries are reachable; network proxies/firewalls can cause image pull errors.
- No existing kind cluster named `addons-lab` is already being used by someone else.

### 6.1. Creating a Two-Node Configuration

Save `kind-config.yaml`:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
```

This creates one control-plane Node and one worker Node. It is a minimal lab cluster for observing scheduling; **it is not a production HA control-plane model**.

### 6.2. Creating and Inspecting the Cluster

```bash
kind create cluster --name addons-lab --config kind-config.yaml --wait 180s

# Use explicit context to avoid impacting other clusters
kubectl --context kind-addons-lab cluster-info
kubectl --context kind-addons-lab get nodes -o wide
kubectl --context kind-addons-lab get pods -A -o wide
```

If creation succeeds, you will see kind Nodes reach `Ready` status once required components come up. If image registries are unreachable or the container engine lacks resources, `kind create cluster` may fail; read the actual error instead of retrying blindly without fixing the cause.

### 6.3. Viewing Existing Core Components and Add-ons

```bash
# List system resources on the lab cluster
kubectl --context kind-addons-lab -n kube-system get pods -o wide
kubectl --context kind-addons-lab -n kube-system get deployments,daemonsets,services

# View Nodes and allocatable capacity
kubectl --context kind-addons-lab describe nodes

# View registered storage drivers (if any)
kubectl --context kind-addons-lab get storageclasses
kubectl --context kind-addons-lab get csidrivers
```

In a typical kind cluster, you may see Pods for `kube-apiserver`, `etcd`, scheduler, controller-manager, CoreDNS, and kube-proxy, alongside the cluster's networking component. Some control-plane components run as **static Pods**, maintained by kubelet from local manifests. The exact list depends on the kind version/configuration; **do not infer that every production cluster must have identical Pod and DaemonSet names**.

Note: `kubectl get storageclasses` may return no StorageClass; that does not affect running a stateless app, though it matters when PVCs are needed. `get csidrivers` only shows CSI drivers registered in the API; it does not prove a real backend can provision volumes.

### 6.4. Interpreting Output Rather Than Memorizing Names

Ask yourself:

| Resource Observed | Question to Answer |
|---|---|
| Pod `kube-apiserver` on control-plane Node | Which component receives requests from `kubectl`? |
| Pod `kube-scheduler` | What decides where to place unassigned Pods? |
| `kubelet` does not appear as a regular Pod | Why is kubelet a Node agent rather than a Deployment workload? |
| Deployment `coredns` | Why does DNS run as an in-cluster service that can be updated independently? |
| DaemonSet `kube-proxy` (if present) | How does it support Service forwarding, and can another dataplane replace it? |
| No Metrics Server visible | Is `kubectl top` guaranteed to work? |
| StorageClass present | Is there evidence that a PVC will become `Bound` and mount cleanly? |

In managed clusters, some items do not appear because the provider does not expose control-plane internals. That does not prove those components are missing; read how the provider implements them.

## 7. Practice Part B: Verifying Pod Networking, DNS, and Services

To verify the cluster runs workloads rather than just bringing up the API, create a namespace, an NGINX Deployment, an internal Service, and a DNS/HTTP test Pod. No external add-ons are needed yet: the goal is **measuring how default capabilities behave**.

### 7.1. Creating the Test Workload

```bash
# Only on the lab cluster just created
kubectl --context kind-addons-lab create namespace addon-check

kubectl --context kind-addons-lab -n addon-check \
  create deployment web --image=nginx:1.28-alpine

kubectl --context kind-addons-lab -n addon-check \
  expose deployment web --port=80 --target-port=80

kubectl --context kind-addons-lab -n addon-check \
  rollout status deployment/web --timeout=180s

kubectl --context kind-addons-lab -n addon-check get pods,deployments,services -o wide
```

Reading the results:

- Deployment manages Pods according to desired state.
- Scheduler assigns a Node to the Pod; kubelet and the runtime run NGINX.
- Service `web` of type `ClusterIP` provides a stable internal logical address. Pod IPs may change while the Service name remains stable.

If a Pod stays `Pending`, check scheduling and Nodes first; if `ImagePullBackOff`, check image/registry; if `Running` yet not Ready, check app/probes. **Do not blame every startup failure on CNI or CoreDNS.**

### 7.2. Testing DNS and HTTP from Inside the Cluster

```bash
kubectl --context kind-addons-lab -n addon-check run dns-check \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sh -c 'nslookup web.addon-check.svc.cluster.local && wget -q -O - http://web.addon-check.svc.cluster.local/'

kubectl --context kind-addons-lab -n addon-check get pod dns-check -w

# Once the Pod has finished, stop the watch with Ctrl+C and read logs
kubectl --context kind-addons-lab -n addon-check logs pod/dns-check
```

Expected results on success:

1. `nslookup` resolves `web.addon-check.svc.cluster.local` to the Service address.
2. `wget` sends an HTTP request to the Service and receives the default NGINX page.
3. The test Pod finishes in phase `Succeeded` and does not need to keep running.

**What this experiment verifies:** Pod networking supports Pod-to-Pod communication, cluster DNS Service resolution works, and the Service dataplane forwards traffic to backend Pods. It **does not yet** verify public Ingress, TLS, persistent storage, HA, or HPA.

If it fails, inspect:

```bash
kubectl --context kind-addons-lab -n addon-check describe pod dns-check
kubectl --context kind-addons-lab -n addon-check get endpointslices \
  -l kubernetes.io/service-name=web
kubectl --context kind-addons-lab -n kube-system get pods -o wide
kubectl --context kind-addons-lab -n kube-system get services
```

Distinguish three cases:

- DNS fails to resolve the name: check CoreDNS, networking, and Pod DNS settings.
- DNS resolves yet HTTP fails to connect: check Service selector, EndpointSlice, NGINX port, readiness, and dataplane/network policies.
- Pod `dns-check` has not even run: check scheduling, image, runtime, and CNI before evaluating DNS output.

### 7.3. Testing Access from the Host Machine

You can use port-forward to directly test a lab Service without Ingress/LoadBalancer:

```bash
kubectl --context kind-addons-lab -n addon-check port-forward service/web 8080:80
```

In another terminal:

```bash
curl -i http://localhost:8080/
```

Press `Ctrl+C` to close port-forward. This is a tunnel for testing and debugging; it **is not a configuration for Internet or production exposure**.

## 8. CNI and kube-proxy: Networking Foundation, Not a Single Package

### 8.1. What Does CNI Solve?

In Kubernetes, regular Pods need IP addresses and connectivity to other Pods per the cluster network model. CNI is the interface/standard for integrating container network plugins; CNI solutions implement IP allocation, routing, overlays, or network dataplanes using various technologies.

When a kubeadm cluster lacks an appropriate Pod network implementation, Nodes may stay `NotReady` or Pods may stall at sandbox creation; CoreDNS may remain inactive even though its Deployment exists. Some network solutions use agent DaemonSets alongside custom CRDs/controllers.

Before choosing Pod networking, examine:

- Do Pod CIDR, Service CIDR, and the Node network overlap?
- On-prem or cloud deployment—does it need overlay, direct routing, or another technology?
- Are NetworkPolicy, egress, IPv6, dual-stack, or encryption required?
- Does the CNI support your Kubernetes version, kernel, and Node environment?
- How does it handle iptables/nftables/eBPF or replacing kube-proxy?

**Never install two primary CNIs simultaneously on one cluster just to "add features."** Switching networking implementations requires a dedicated migration procedure because it can sever Pod and Service connectivity.

### 8.2. Kube-proxy and the Service Dataplane

Kube-proxy typically configures Service forwarding rules on Nodes. Some CNIs or dataplanes replace this function. Therefore verify **Services are reachable from Pods** rather than merely inferring from the presence of a kube-proxy DaemonSet.

A cluster with working Pod networking yet broken Service forwarding can show these symptoms: Pod A calls Pod B's IP successfully, yet calling the Service ClusterIP fails. Conversely, if Pod sandboxes cannot even be created, inspect CNI/runtime before testing Services.

### 8.3. NetworkPolicy Is Not Enforced by Default

The Kubernetes API lets you declare NetworkPolicies, yet the network plugin/dataplane must support and **enforce** policies. Creating a NetworkPolicy object successfully does not prove traffic is blocked. Test specific ingress/egress flows and review the CNI solution's documentation.

## 9. CoreDNS: A Small Add-on That Is Often an Application Dependency

CoreDNS generally provides in-cluster DNS, including Service names and other names following Kubernetes DNS rules. Pods are typically configured to query names like:

```text
web.addon-check.svc.cluster.local
orders-api.production.svc.cluster.local
```

The `cluster.local` suffix is a common default that **can be changed** via `clusterDomain`. Within the same namespace, Pods can usually reach a Service via its short name `web`.

### What to Check When DNS Does Not Work?

```bash
kubectl --context kind-addons-lab -n kube-system get deployment coredns
kubectl --context kind-addons-lab -n kube-system get pods -l k8s-app=kube-dns
kubectl --context kind-addons-lab -n kube-system get service kube-dns
kubectl --context kind-addons-lab -n kube-system logs deployment/coredns --tail=100
```

These are common names in standard kind clusters; other distributions may use different labels/names, so check with `get deployments,pods,services` first.

Do not assume "CoreDNS Pod Running = DNS definitely works." Other dependencies include Pod networking, reachability to the `kube-dns` Service, the Pod's `resolv.conf` config, CoreDNS Corefile, and upstream DNS queries.

## 10. Metrics Server: Add-on for Resource Metrics

Metrics Server aggregates Node/Pod CPU/memory usage metrics from architecture-appropriate sources and exposes them via the **Metrics API** (typically group `metrics.k8s.io`). Tools using it include:

- `kubectl top nodes` and `kubectl top pods`.
- Horizontal Pod Autoscaler (HPA) when scaling on resource metrics such as CPU/memory, provided workloads and HPA are configured correctly.

**Metrics Server is not a long-term metrics history store, comprehensive observability dashboard, or tracing system.** Storing and analyzing history, alerting, and SLIs/SLOs require an appropriate observability stack.

### 10.1. Check First, Do Not Rush to Install

On the lab cluster:

```bash
kubectl --context kind-addons-lab get apiservices | grep metrics.k8s.io
kubectl --context kind-addons-lab -n kube-system get deployments
kubectl --context kind-addons-lab top nodes
```

`grep` is a standard CLI utility on Linux/macOS; in PowerShell, use `Select-String 'metrics.k8s.io'` instead. If `top` reports the Metrics API is unavailable, check whether Metrics Server is installed and healthy. Do not mistake a missing add-on for a kubelet failure; kubelet can still run workloads normally.

### 10.2. Workflow for Evaluating Installation via Helm (Lab or Approved Environment)

Helm is a **CLI/package manager for Kubernetes charts**. Helm 3 does not require an in-cluster Tiller process. Before installing a chart, review what objects it creates, RBAC/ClusterRole permissions, APIServices, and compatibility requirements.

Example querying the official Metrics Server project chart:

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update
helm show chart metrics-server/metrics-server

# Render manifests only, without applying changes to the cluster
helm template metrics-server metrics-server/metrics-server \
  --namespace kube-system
```

At this step, review the chart source, app/chart version, and rendered manifests. In production workflows, **pin the chart version**, store values configs in version control, and verify signatures/provenance if supported. `helm repo update` can make outputs depend on the latest repo state, so never rely on it to pin deployment versions.

**Only after deciding to install the add-on in your own lab cluster and confirming no existing Metrics Server release is managed by another system**, run:

```bash
helm --kube-context kind-addons-lab upgrade --install metrics-server \
  metrics-server/metrics-server \
  --namespace kube-system \
  --wait --timeout 5m

kubectl --context kind-addons-lab -n kube-system get deployment metrics-server
kubectl --context kind-addons-lab get apiservice v1beta1.metrics.k8s.io
kubectl --context kind-addons-lab top nodes
kubectl --context kind-addons-lab -n addon-check top pods
```

**Known limitation with kind:** in some local setups, the TLS certificates presented by kubelet or the network address/connectivity between Metrics Server and kubelet do not match the add-on's defaults. Helm may create the resources yet the Metrics API still fails to serve data. Read Metrics Server logs and fix the trust chain/certificates or connection settings per the version's documentation; **never disable TLS verification on a real cluster just to bypass an error quickly**.

Diagnostic commands:

```bash
kubectl --context kind-addons-lab -n kube-system describe deployment metrics-server
kubectl --context kind-addons-lab -n kube-system logs deployment/metrics-server --tail=100
kubectl --context kind-addons-lab describe apiservice v1beta1.metrics.k8s.io
kubectl --context kind-addons-lab -n kube-system get events \
  --sort-by=.metadata.creationTimestamp
```

If `kubectl top` does not work after installation, do not mark this step successful; verify the APIService and actual metrics data. This illustrates the rule **object created ≠ add-on providing functionality**.

### 10.3. Why Does HPA Need More Than Just Metrics Server?

HPA can increase/decrease Pod counts based on metrics, yet whether requested Pods actually run depends on the scheduler, Node capacity, quotas, Pod requests, images, and networking. CPU utilization-based HPA requires valid CPU requests and matching metric data. If Nodes run out of room, HPA can raise desired replicas while new Pods stay `Pending`; Node autoscaling is an independent mechanism.

## 11. CSI, Ingress/Gateway, and Other Add-ons: Selecting by Function

### 11.1. Storage and CSI

Containers normally have ephemeral filesystems unsuitable for data that must survive Pod replacement. Kubernetes uses PV/PVC/StorageClass to express requests and manage volumes; **CSI drivers** integrate with specific storage backends.

```bash
kubectl --context kind-addons-lab get storageclasses
kubectl --context kind-addons-lab get csidrivers
kubectl --context kind-addons-lab get persistentvolumes
```

When a PVC is `Pending`, causes may include no default StorageClass, no dynamic provisioner, mismatched access/size parameters, or a failing backend. Having a CSI driver present does not guarantee backups/snapshots or volume portability across Nodes. For critical data, design replication, backups, restores, permissions, and RPO/RTO testing.

### 11.2. Ingress and Gateway API

A `ClusterIP` Service normally serves traffic only inside the cluster. To let external clients reach HTTP(S), you can use:

- **Ingress + an appropriate Ingress controller**.
- **Gateway API + an appropriate Gateway controller/implementation**.
- LoadBalancer/NodePort infrastructure and environment-specific network policies.

An Ingress or Gateway object accepted by the API **does not create a controller by itself**. If the cluster lacks a controller or has no external network path to it, hostname/path rules will not yield real external access.

```bash
kubectl --context kind-addons-lab get ingressclasses
kubectl --context kind-addons-lab get gatewayclasses
kubectl --context kind-addons-lab get services -A
```

`get gatewayclasses` may report the server does not recognize the resource type if Gateway API CRDs are not installed. That indicates an optional API is absent, not that the core control plane is broken. Installing Gateway API CRDs/controllers requires checking version compatibility and cluster-wide permissions.

### 11.3. cert-manager, Observability, and Security

cert-manager automates certificate lifecycles when configured with a valid issuer, yet it does not guarantee you own the DNS or hold issuance permissions. Prometheus, OpenTelemetry Collector, and logging solutions collect signals; they do not replace application logic and usually require dedicated storage/access management.

RBAC, ServiceAccounts, and API admission are **built-in Kubernetes mechanisms**, not add-ons by default. Certain policy engines, scanners, or workload identity integrations are extensions/add-ons installed as needed. Similarly, the NetworkPolicy object exists in the Kubernetes API, yet enforcement depends on the networking implementation.

## 12. Process for Choosing and Installing an Add-on by Desired State

For an add-on, do not start with `helm install`. First state the **goal** and **post-install verification**.

```mermaid
flowchart TD
    Need["Specific need<br/>e.g., CPU HPA needs Metrics API"] --> Existing{"Does cluster already have<br/>a suitable capability?"}
    Existing -->|Yes| Verify["Measure/verify existing capability"]
    Existing -->|No| Compatibility["Check distro, version,<br/>dependencies, RBAC, network, storage"]
    Compatibility --> Source["Choose add-on source and version<br/>Review chart/manifests"]
    Source --> Plan["Render/diff, review scope of changes"]
    Plan --> Install["Apply carefully to the right cluster"]
    Install --> Health{"Pods/controller/API<br/>and use case working?"}
    Health -->|No| Diagnose["Inspect Events, logs, status,<br/>fix root cause"]
    Diagnose --> Health
    Health -->|Yes| Operate["Record owner, config,<br/>monitoring, backup/upgrade/rollback"]
    Verify --> Operate
```

### Pre-Install Checklist

1. **Why is it needed?** E.g., "reading CPU/RAM from `kubectl top`" differs from "retaining 30 days of historical metrics."
2. **Who manages it?** Has a managed cluster already installed or claimed ownership of that add-on? Are there release/CRD/DaemonSet conflicts?
3. **What is the compatibility?** Check Kubernetes version, kernel, architecture, container runtime, CNI, TLS, StorageClass, and API versions.
4. **What is the permission scope?** Review ClusterRoles, ServiceAccounts, hostNetwork/privileged rights, hostPath volumes, APIServices, or CRDs created by the chart.
5. **Is the configuration reviewed?** Pin versions, store values/manifests, review diffs, and check cross-namespace impact.
6. **What are the success criteria?** Not merely Pods Running; require a functional test, such as Metrics API returning metrics or a PVC actually becoming Bound.
7. **Who operates it post-install?** Define logs, metrics, alerts, upgrades, rollbacks, backups, and safe removal steps.

### How Do Helm and Kustomize Differ?

| Tool | Purpose | Things to Keep in Mind |
|---|---|---|
| Helm | Install/upgrade/release/charts, managing values parameters and release history | Charts can create cluster-scoped resources; review templates and hooks |
| Kustomize | Composing and transforming YAML manifests, e.g., varying replicas/images/namespaces across environments | Integrated via `kubectl apply -k`, does not inherently manage rollbacks or add-on upgrades |
| `kubectl apply` | Submits declarative configs to the Kubernetes API | Does not guarantee controllers have converged or add-ons work properly |
| GitOps controller (if installed) | Watches Git sources and syncs desired state per policy | Not built-in just because a cluster runs; clarify ownership against manual changes |

For example, Helm is not a Kubernetes "core component" even though many teams use Helm to install essential add-ons.

## 13. Troubleshooting: Missing Core, Missing Add-on, or Missing Permissions?

### 13.1. Start from API, then Nodes, Then Add-ons

```bash
# Replace kind-addons-lab with your real context if checking another environment
kubectl --context kind-addons-lab cluster-info
kubectl --context kind-addons-lab get nodes -o wide
kubectl --context kind-addons-lab get pods -A -o wide
kubectl --context kind-addons-lab -n kube-system get events \
  --sort-by=.metadata.creationTimestamp
```

Reasoning order:

1. **Cannot reach the API:** check kubeconfig, VPN/network, endpoint, TLS, credentials, and control-plane status.
2. **API responds yet Nodes are not Ready:** inspect Node conditions, kubelet/runtime, Pod networking, and resources; do not rush to install random add-ons.
3. **Nodes Ready yet Pods Pending/ContainerCreating:** inspect scheduling, images, volumes, network sandbox, or policies.
4. **Pods Running yet Services unreachable:** inspect readiness, Service selector, EndpointSlice, DNS, dataplane, and NetworkPolicy.
5. **Basic workloads run yet advanced features are missing:** identify the matching add-on, API/CRD, and real integration capability.

### 13.2. Typical Symptom Table

| Symptom | Component to Inspect | Reasonable Verification Action |
|---|---|---|
| `kubectl get nodes` fails to connect to server | API endpoint, kubeconfig, network, certificates | `kubectl config current-context`, `kubectl cluster-info`, connectivity |
| API reachable yet returns `Forbidden` | RBAC/admission/identity | `kubectl auth can-i ...`, inspect roles/bindings per permission |
| CoreDNS `Pending` after kubeadm bootstrap | Pod network, Node readiness, scheduling | `describe pod`, Node conditions, install CNI per docs |
| Pod fails with `FailedCreatePodSandBox` | Runtime/CNI | Pod events, kubelet/CNI logs with proper access |
| Pod reaches another Pod IP yet ClusterIP fails | Service dataplane, EndpointSlice | Check Service selector, endpoints, kube-proxy/alternative |
| `nslookup` for Service name fails | CoreDNS/cluster DNS, networking | CoreDNS health/logs, `kube-dns` Service, Pod DNS config |
| `kubectl top nodes` reports Metrics API not available | Metrics Server/APIService | Check deployment, `apiservice`, and Metrics Server logs |
| HPA reports unable to get CPU utilization | Metrics API and resource requests | `kubectl describe hpa`, Metrics API, CPU requests |
| PVC `Pending` | StorageClass, CSI, provisioner/backend | `describe pvc`, `get sc/csidrivers`, Events |
| Ingress created yet no routing happens | Ingress controller, IngressClass, entrypoint | `get ingressclasses`, controller logs, DNS/TLS/load balancer |
| `LoadBalancer` Service `EXTERNAL-IP <pending>` in local lab | No LoadBalancer integration | Check Service type and environment-appropriate LB solution |
| Node has `MemoryPressure` or `DiskPressure` | Node/kubelet resources | `describe node`, resource requests, image/log storage |

### 13.3. Wrong Inferences to Avoid

**Wrong:** "Once the cluster is created, all needed add-ons are definitely available."  
**Right:** verify each capability by distribution, especially DNS, Pod networking, Metrics API, CSI, and Ingress.

**Wrong:** "CNI is an add-on, so Pod networking can be skipped."  
**Right:** add-on describes packaging/integration; a working network solution is an essential dependency for most Kubernetes workloads.

**Wrong:** "`kubectl top` failing proves kubelet is dead."  
**Right:** Metrics API/Metrics Server may not be installed or healthy yet; kubelet can still be running Pods.

**Wrong:** "Installing Metrics Server is enough to enable Node autoscaling."  
**Right:** resource metrics serve monitoring/HPA; Node scaling requires its own solution and infrastructure integration.

**Wrong:** "Creating an Ingress makes it accessible from the Internet."  
**Right:** you need a controller along with network path, DNS, TLS, and proper permissions/policies.

**Wrong:** "Installing a Helm chart successfully means the add-on is healthy."  
**Right:** watch the rollout, check APIService/CRD/driver state, and run real functional tests.

## 14. Operations and Security When Adding Components to a Cluster

An add-on often holds higher privileges than regular applications: running DaemonSets across every Node, reading metadata across namespaces, mounting hostPath, or registering cluster-wide APIServices/CRDs. Thus, an add-on's impact extends beyond its installation namespace.

Principles to apply:

1. **Prefer platform-managed components when appropriate.** Avoid overwriting pre-installed CoreDNS/CNI/CSI/Ingress on managed Kubernetes without understanding ownership.
2. **Enforce least privilege.** Review ClusterRoles/RoleBindings, ServiceAccounts, admission, Pod Security, and Node/host permissions.
3. **Choose trusted sources and versions.** Use official docs, verify version compatibility and provenance/checksums when available; pin charts and images per workflow.
4. **Separate lab/staging/production.** Test upgrades, rollbacks, and networking/storage configs in non-user-facing environments before rollout.
5. **Keep configs reproducible.** Store manifests/Helm values/Kustomize in version control with reviews; avoid untracked manual edits.
6. **Plan monitoring and updates.** Track Pod status, APIServices, logs, latency, resource usage, CVEs, and add-on certificate lifecycles.
7. **Protect data and certificates.** PVCs/CSI, etcd, Secrets, and certificate issuers have separate backup/trust requirements; base64 in Secrets is not encryption.
8. **Prepare safe removal procedures.** Removing CNI/CSI/Ingress is unlike deleting a normal app; it can disrupt workloads, network paths, or volumes en masse. Map dependencies before uninstalling.

With Helm, `helm uninstall` removes many release-managed resources, yet **does not guarantee** removal of all CRDs, stored data, or independently created resources. Never remove core add-ons from a live cluster just to "clean up."

## 15. Cleaning Up the Lab and Verifying Results

This section applies only if you created a **dedicated kind cluster named `addons-lab`** for this lesson.

### 15.1. Cleaning Up Test Workloads

```bash
kubectl --context kind-addons-lab -n addon-check get all
kubectl --context kind-addons-lab delete namespace addon-check
```

Deleting a Namespace removes all resources inside that Namespace per Kubernetes mechanics. Do this only when certain the namespace belongs exclusively to this lesson.

### 15.2. If Metrics Server Was Installed via Helm in the Lab

Only uninstall the `metrics-server` release if **you installed that release yourself in the lab cluster** and nothing else depends on it:

```bash
helm --kube-context kind-addons-lab list --namespace kube-system
helm --kube-context kind-addons-lab uninstall metrics-server --namespace kube-system
```

If you skipped the optional Metrics Server installation, skip this step.

### 15.3. Deleting the Entire Dedicated kind Cluster

```bash
kind get clusters
kind delete cluster --name addons-lab
```

`kind delete cluster` deletes **the entire local cluster** with that name, not just the sample Pods. Only run this when it is your cluster and no workloads/data need to be kept. Deleting the cluster does not delete manifest files saved on your admin machine.

## 16. Synthesis Scenario: Setting Up to Run an API with HPA and Storage

Suppose a team needs to deploy an `inventory-api` service with three Pods, reading config and calling a stateful backend. External users call the API over HTTPS, and the system must automatically scale replicas by CPU.

Analysis order:

1. **Cluster functioning:** API/control plane, Nodes, kubelet, runtime, Pod networking, and Service dataplane work. Until these work, do not discuss HPA.
2. **Internal service naming:** verify CoreDNS/equivalent, Services, and Pod connectivity; never rely on Pod IPs.
3. **External HTTP(S) reachability:** inspect Ingress/Gateway controller, entrypoint, DNS, TLS, and NetworkPolicy. If a managed cluster provides an integrated mechanism, prefer that mechanism.
4. **Metrics for autoscaling:** install/enable Metrics API if absent, configure proper requests and HPA. Also check whether the Node pool has capacity or a Node scaling mechanism.
5. **Storage:** only if the workload needs persistent volumes should you evaluate StorageClass/CSI and backend alongside backups. If the database is an externally managed service outside the cluster, installing CSI just to connect to the database over the network is unnecessary.
6. **Security and monitoring:** proper ServiceAccounts/RBAC, Secrets per policy, network restrictions, and logs/metrics/traces; test rollouts, rollbacks, and dependency failures.

Treat this as a **dependency graph** rather than an independent list of install commands:

```mermaid
flowchart TD
    A["Control plane + Nodes + runtime"] --> B["Pod networking / Service dataplane"]
    B --> C["Application Pods Ready"]
    B --> D["CoreDNS / DNS Service"]
    C --> S["Backend Service"]
    D --> S
    S --> E["Ingress / Gateway + TLS + entrypoint"]
    C --> F["Resource requests + Metrics API"]
    F --> G["HPA scales replicas up / down"]
    G --> H["Scheduler + Node capacity"]
    C --> I["PVC/CSI if workload needs volumes"]
    I --> J["Storage backend + backups"]
```

Order can vary by environment, yet a system only has "enough components" when **each functional need has been verified**. Seeing an add-on name in a system namespace is insufficient evidence.

## 17. Self-Check Exercises

### Exercise 1: Classify by Role

Place each item into **control plane**, **Node**, **add-on/integration**, **admin CLI**, or **application**: `kube-apiserver`, `containerd`, `kubelet`, `Helm`, `CoreDNS`, `Metrics Server`, `kubeadm`, `CNI`, `kube-controller-manager`, `kubectl`, `ingress-nginx`, `orders-api`.

**Hint:** items like CNI or kube-proxy can appear under "Node networking components" or "add-ons" depending on how the mechanism and distribution are described. State your classification criteria clearly.

### Exercise 2: Evaluating a Newly Created Cluster

An engineer ran `kubeadm init`. The API works, yet Nodes are `NotReady`, CoreDNS is `Pending`, and applications do not come up. Write three verification steps **in order** and explain why Pod networking/CNI must be verified before installing Metrics Server or Ingress.

### Exercise 3: Checking Outcomes Instead of Names

A managed cluster shows a `metrics-server` Deployment in `Running` state, yet `kubectl top nodes` returns an error. Which components will you inspect? Why is Pod status alone insufficient to conclude "Metrics Server is installed successfully"?

### Exercise 4: Choosing Minimal Add-ons

For each need below, choose the corresponding component:

| Need | Hint |
|---|---|
| Pod calls `http://payments` by short name in the same namespace | DNS Service and Service dataplane |
| Scale API Pods when CPU utilization exceeds threshold | Metrics API, HPA, requests/capacity |
| PV/PVC for a database running inside the cluster | StorageClass/CSI/backend and backups |
| Serve hostname `shop.example.com` externally | Ingress/Gateway controller, DNS, TLS, entrypoint |
| Deploy multiple manifests with dev/staging configs | Kustomize or Helm per workflow |
| Check whether an engineer is allowed to create Deployments | RBAC and `kubectl auth can-i` |

### Review Questions

1. Why is `kubectl` an admin tool rather than a control-plane component?
2. How does `kubeadm` creating a cluster differ from `kubelet` maintaining Pods?
3. Why can CNI be an add-on yet essential for networking?
4. Must `kube-proxy` exist as a DaemonSet in every cluster?
5. Which metrics system do `kubectl top` and CPU HPA typically rely on?
6. Why does creating an Ingress without an Ingress controller usually not provide external access?
7. Why is a `Pending` PVC insufficient to conclude the problem is the Pod image?
8. Does a Helm chart installation returning success mean the add-on passes functional checks?
9. Why must workload dependencies be checked before uninstalling CNI, CSI, or a cluster-wide add-on?
10. After creating a new cluster, how do you verify Pod-to-Pod, DNS, and Service capabilities?

## 18. Summary

To set up a Kubernetes cluster that can be operated safely, clearly distinguish **core control components**, **Node execution components**, **functional add-ons**, and **operator-side tools**. API server, etcd, scheduler, and controller-manager control state; kubelet and the container runtime execute Pods; networking implementations provide connectivity; add-ons such as CoreDNS, Metrics Server, CSI, and Ingress/Gateway supply specific capabilities.

**"Installed" differs from "working properly."** For each capability, verify actual behavior: Pods Ready, Services reachable, DNS resolving, Metrics API returning data, PVCs Bound and mountable, or HTTPS requests reaching the right backend. Using `kind` and `kubectl` for labs helps identify each layer; using Helm/Kustomize and review workflows enables repeatable, controlled deployments.

Understanding the boundary between core and add-ons is essential preparation before diving deeper into Kubernetes networking, storage, scheduling, RBAC, autoscaling, rollouts, monitoring, and desired-state workload troubleshooting.
