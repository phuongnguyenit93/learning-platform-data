# Static Pods, Mirror Pods, and Managing System Components by Cluster Installation Method

When learning Kubernetes, we typically create Pods via Deployments, DaemonSets, or StatefulSets and let the API Server and controllers maintain the desired state. However, in certain installation models, core components such as `kube-apiserver`, `kube-scheduler`, `kube-controller-manager`, and `etcd` must start **before the API Server is operating normally**. The **static Pod** mechanism lets kubelet on a node run Pods directly from local manifests without needing a workload controller in the API Server.

When the API Server is reachable, kubelet typically creates a corresponding **mirror Pod** so operators can *observe* the static Pod with `kubectl`. A mirror Pod is not the configuration source controlling the static Pod. This distinction directly affects control plane troubleshooting: modifying a Pod object on the API Server usually does not modify the manifest kubelet is watching on the node.

This lesson belongs to the **Control Plane Operations** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The goal is to understand orchestration, networking, and desired state at the platform layer, then diagnose and operate safely **in accordance with how the cluster was installed and who manages it**. A cluster created with `kubeadm`, a self-managed Kubernetes distribution, and a managed Kubernetes service can use very different control plane deployment models.

## 1. Learning outcomes

After this lesson, you will be able to:

- Distinguish static Pods, mirror Pods, controller-managed Pods, and system components running as OS processes/services.
- Explain how kubelet loads static Pod manifests from a node, why static Pods continue being managed when the API Server is temporarily unreachable, and why mirror Pods are not configuration targets.
- Recognize common control plane deployment patterns in `kubeadm` clusters, other self-managed distributions, and managed clusters.
- Choose the right diagnostic path: `kubectl` when the API works; `journalctl`, `crictl`, manifests, and node logs when the API Server is unreachable.
- Understand the impact of manifest edits, certificates, etcd configuration, access permissions, and HA on Kubernetes availability.
- Design runbooks for controlled changes, backup/recovery, and post-maintenance verification of control plane components.

## 2. What is the control plane and why does installation method dictate operations?

Core components:

| Component | Role | Typical symptoms when failing |
| --- | --- | --- |
| `kube-apiserver` | Kubernetes API gateway; authentication, authorization, admission, and cluster state access. | `kubectl` disconnects/times out, API requests fail, controllers cannot sync. |
| `etcd` | Key-value store persisting control plane state data. | API cannot read/write state or reports storage/quorum errors; requires identifying etcd topology. |
| `kube-controller-manager` | Runs multiple control loops to converge actual state toward desired state. | Nodes/Pods/ReplicaSets or other resources fail to converge as expected. |
| `kube-scheduler` | Assigns unscheduled Pods to suitable nodes based on constraints/resources. | Pods remain Pending because no node is assigned, though other Pending reasons must be ruled out. |
| `kubelet` on the node | Manages container/Pod lifecycle, watches static Pod manifests, and reports status to the API when possible. | Static Pods fail to run, mirror Pods not created/updated, CRI/image/mount errors, or kubelet inactive. |

`kube-apiserver`, scheduler, controller-manager, and etcd are not required to be deployed in **the exact same format** across every cluster. Kubernetes "system" resources also have no single fixed workload type: `CoreDNS` is commonly a Deployment; node agents like `kube-proxy`/CNI are DaemonSets in many environments; some clusters use alternative components or manage add-ons via the platform. Always inspect the actual deployment architecture before intervening.

### 2.1. Relationship between node and API Server

```mermaid
flowchart TD
    FILE["Static Pod manifest on node"] --> K["kubelet"]
    K --> CRI["Container runtime / CRI"]
    CRI --> CP["Control plane container"]
    K -. "creates/updates reflection when API is available" .-> MIRROR["Mirror Pod on API Server"]
    API["API Server"] --- MIRROR
    DEP["Deployment/StatefulSet/DaemonSet"] --> CTRL["Corresponding controller"]
    CTRL --> API
    API --> ORD["Pod object processed by scheduler/kubelet"]
```

Key point: for a static Pod, the **local manifest file is the direct input** to kubelet. For an ordinary Pod, the API object and its controller are the source expressing desired state. A mirror Pod merely reflects static Pod status onto the API.

## 3. Static Pods: managed directly by kubelet

### 3.1. Definition and mechanism

A **static Pod** is a Pod managed directly by kubelet on a **specific node**, typically from YAML/JSON files in a configured directory. Kubelet watches for manifest changes and creates, updates, or stops the corresponding Pod through the container runtime. This Pod does not require a Deployment, ReplicaSet, or StatefulSet owner.

Kubelet can be configured with a manifest path via the `staticPodPath` field in kubelet's config; some launch modes/versions use an equivalent flag such as `--pod-manifest-path`. On common `kubeadm` clusters, the control plane manifest directory is:

```text
/etc/kubernetes/manifests/
  kube-apiserver.yaml
  kube-controller-manager.yaml
  kube-scheduler.yaml
  etcd.yaml             # present only if using a compatible local/stacked etcd setup
```

This is a **common kubeadm pattern**, not a mandatory convention for every cluster. With external etcd topology, kubeadm does not necessarily place `etcd.yaml` on control plane nodes. On managed platforms, users typically cannot access control plane nodes or these files.

### 3.2. When is a static Pod recreated?

Kubelet continuously monitors static Pods. If a container exits, kubelet restarts it according to its mechanism and applicable `restartPolicy`; if the manifest changes, kubelet detects the change and updates the Pod/container accordingly. If the manifest is deleted or moved out of the watched directory, kubelet no longer has configuration to maintain that Pod and stops the workload.

This explains two important behaviors:

1. **Deleting a mirror Pod on the API Server does not stop the real static Pod.** Kubelet still has the manifest and can recreate the mirror Pod.
2. **Editing or deleting a manifest on the node can disrupt the control plane immediately.** A bad flag, wrong certificate path, or malformed YAML can prevent the API Server or scheduler from starting back up.

With kubeadm, control plane static Pods commonly use `hostNetwork: true` so foundational components can operate without depending completely on Pod/CNI networking. However, do not assume every static Pod or distribution uses this network configuration.

### 3.3. Limitations and characteristics

| Characteristic | Static Pod |
| --- | --- |
| Configuration source | Manifest file/source read by kubelet on a specific node. |
| Lifecycle controller | Kubelet on the node, not a Deployment controller. |
| Scheduling | Bound to the node holding the manifest; no scheduler placement onto other nodes like ordinary Pods. |
| Replication/migration | Kubelet does not create replicas on other nodes. Achieving HA requires multiple instances/nodes per the cluster deployment design. |
| API relationship | May have a mirror Pod if the API Server is ready; static Pod execution does not depend on mirror Pod existence. |
| API object dependencies | Static Pods are not designed to reference other API objects like ConfigMaps, Secrets, or ServiceAccounts as ordinary Pods do. |
| Configuration edits | Edited at the manifest source managed by kubelet, following the distribution/installer procedure. |

Do not arbitrarily substitute static Pods for Deployments/DaemonSets in application workloads. Static Pods suit bootstrap or node-bound system components; they lack workload orchestration features like ReplicaSets, rollouts, and multi-node scheduling.

## 4. Mirror Pods: an observation window on the API Server

When kubelet manages a static Pod and can communicate with the API Server, it typically attempts to create a **mirror Pod** in the API. Mirror Pod names usually carry a node-name suffix, such as `kube-apiserver-cp-01`. In `kubectl get pods -n kube-system` output, a mirror Pod looks like an ordinary Pod with status, restarts, node, and image fields—which easily leads to the misconception that it can be controlled via the API.

### 4.1. Distinguishing by data source

| Question | Real Static Pod | Mirror Pod |
| --- | --- | --- |
| Where does it live? | Operated by kubelet on the node from a local manifest. | An object on the API Server reflecting the static Pod. |
| Who creates it? | Kubelet from static Pod configuration. | Kubelet creates/updates it when able to reach the API. |
| Can you edit `spec` with `kubectl edit pod` to change the workload? | No: change the proper manifest source. | Mirror Pods cannot be used as the configuration source for static Pods. |
| Does deleting the mirror Pod stop the container? | No, the manifest still exists. | The object may be recreated; deleting the mirror does not replace node-side actions. |
| Can it be absent when the API fails? | The static Pod can still run if kubelet and runtime remain healthy. | May fail to be created/updated when the API is unavailable. |
| How to inspect when the API is completely unreachable? | Use kubelet, CRI, processes/logs, and manifests on the node. | Do not rely on `kubectl` when the API cannot be reached. |

### 4.2. Identification cues

If the cluster has a working API Server, a kubeadm cluster may show:

```bash
kubectl get pods -n kube-system -o wide
kubectl describe pod kube-apiserver-cp-01 -n kube-system
kubectl get pod kube-apiserver-cp-01 -n kube-system -o yaml
```

`cp-01` is an illustrative node name; do not assume a real cluster has this Pod. On a mirror Pod, metadata typically includes an annotation keyed `kubernetes.io/config.mirror` indicating it is a mirror; kubelet may attach additional metadata reflecting the file source. Exact display details depend on version/implementation and should be verified from the live object.

**Do not modify or delete a Pod just because it is in the `kube-system` namespace.** Some system components are Deployments/DaemonSets, some are static Pods, and some are provider-managed. Recovery methods differ completely.

### 4.3. Why `kubectl delete pod` is not how you fix a static Pod

For a Deployment Pod, deleting the Pod typically causes the ReplicaSet to create a replacement Pod according to `replicas`. For a static Pod, the desired source lives in kubelet's manifest. Deleting the mirror Pod only touches the reflection object while kubelet keeps managing the real container. Depending on permissions and API state, operations on a mirror Pod may be rejected or the object recreated; **do not** use it to change control plane flags, images, or certificates.

To locate where changes belong, trace **cluster installation method → node/runtime owner → manifest/process source of truth**, then modify according to that deployment method's runbook.

## 5. Comparing installation models: no single runbook fits everywhere

| Deployment model | Where does the control plane typically run? | Component management | What users can typically observe |
| --- | --- | --- | --- |
| **Self-managed `kubeadm`** | Core control plane components run as static Pods on control plane nodes; `etcd` may be local/stacked or external. | Managed via nodes, kubelet, manifests, certificates, and the organization's `kubeadm`/infrastructure workflow. | `kube-system` mirror Pods, local manifests, kubelet and CRI logs. |
| **Self-managed Kubernetes via another distribution** | May be static Pods, OS processes/services, containers launched by a custom manager, or another architecture. | Per the distribution's configuration and lifecycle tooling. | May see mirror Pods, system workloads, or no control plane Pods at all. |
| **Managed Kubernetes (cloud service)** | Provider operates most of the control plane; users typically manage only worker nodes and exposed add-ons. | Use provider APIs and upgrade, maintenance, and incident processes; do not edit control plane host files. | API, platform-provided metrics/events, health/status info; API Server/etcd mirror Pods may not appear. |
| **Hybrid or out-of-cluster control plane** | One or more components run outside workload nodes or as separate services. | Cluster management tooling alongside infrastructure outside Kubernetes. | Visible API/add-on objects may not fully reflect where core components run. |

For instance, when `kubectl -n kube-system get pods` **does not show `kube-apiserver`**, there are at least two very different possibilities: the cluster uses a deployment model that does not expose the API Server as a Pod in user-visible space, **or** the component genuinely failed. Never diagnose solely from a missing Pod name.

### 5.1. With kubeadm

`kube-apiserver`, `kube-controller-manager`, and `kube-scheduler` are typically launched by kubelet from static manifests in `/etc/kubernetes/manifests`. With local/stacked etcd, `etcd` may also be a static Pod. `kubeadm` manages initialization, upgrades, and certificate rotation through its own mechanisms; manual YAML edits do not replace the standard upgrade workflow.

In a multi-node control plane, each node may run its own set of static Pods. HA depends on traffic distribution via load balancer/API endpoint, individual component readiness, and etcd topology. **Never update manifests on all control plane nodes simultaneously** without proving the system can tolerate the disruption.

### 5.2. With other self-managed distributions

Do not assume every distribution uses `/etc/kubernetes/manifests` or runs `kube-apiserver` as an isolated container. Some tools manage components via systemd services or a unified launcher; others use static Pods with different paths, flags, and file-syncing mechanisms. Configuration may be automatically rewritten by management tooling, so editing generated files directly can be overwritten.

Before intervening, identify the **installer, HA topology, source-of-truth config location, certificate mechanism, backup method, and change history**. Without permissions or deployment documentation, perform observation only and escalate to the cluster-owning team.

### 5.3. With managed Kubernetes

In a managed service, permissions on worker nodes, the `kube-system` namespace, or `cluster-admin` in the Kubernetes API **do not equate** to access to control plane machines. A failing API/etcd component may require provider action. Operators focus on API health, zone/region availability, their own nodes/add-ons, metrics, and platform support workflows.

Upgrading the Kubernetes version, replacing control plane instances, issuing certificates, or managing etcd must follow provider-approved operations. Avoid applying `kubeadm` guides to a cloud service merely because both expose the Kubernetes API.

## 6. Identify the cluster model before debugging

Answer in order:

1. **Who created and administers the cluster?** `kubeadm`, a managed provider, infrastructure tooling, or a self-managed distribution?
2. **Who manages control plane nodes?** Is OS/CRI access available on nodes? Is there multi-control-plane HA?
3. **Where is etcd?** Local/stacked on control planes, an external cluster, or provider-managed?
4. **What is the actual configuration source?** Static manifests, systemd units, distribution management tools, or an API/cloud management layer?
5. **Does the provider/platform have dedicated upgrade/recovery runbooks?** Are compatible snapshots/backups and rollback paths in place?

While the API is still responsive, begin with read-only commands:

```bash
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system
kubectl get events -n kube-system --sort-by=.metadata.creationTimestamp
kubectl get --raw='/readyz?verbose'
```

`kubectl get --raw='/readyz?verbose'` queries the readiness of the API Server **serving that specific request**. A successful response indicates the current API endpoint is ready, not that the entire control plane or every API Server behind a load balancer is healthy. The command may be denied by RBAC or connectivity issues; distinguish HTTP responses from network/auth failures.

If the API is unreachable, **do not keep looping `kubectl` commands indefinitely**. Shift investigation to nodes and the corresponding cluster management system. Run the OS-level commands below only when authorized to access self-managed control plane nodes.

## 7. Diagnosing a static control plane on a self-managed node

### 7.1. Checking manifest source and kubelet

On a Linux node using a typical kubeadm layout, you can inspect:

```bash
# Run on a self-managed control plane node, not on a client machine
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet -n 200 --no-pager
sudo grep -n staticPodPath /var/lib/kubelet/config.yaml
sudo ls -la /etc/kubernetes/manifests/
```

These paths are kubeadm references only. If `staticPodPath` is empty or the file does not exist, verify how the distribution configures kubelet before looking elsewhere for manifests. Never create `/etc/kubernetes/manifests` yourself assuming kubelet will use it.

In `journalctl`, look for YAML parse errors, manifest permissions/paths, certificate errors, kubelet unable to reach CRI, image pull failures, or repeated restarts. Check file modification timestamps alongside deployment history.

**Special hazard of static manifest directories:** kubelet inspects files in the configured directory and is not necessarily limited strictly to `.yaml` extensions. A copy such as `kube-apiserver.yaml.bak` inside the same directory may be read by kubelet as a second manifest or cause unintended behavior. If you need a backup copy during changes, store it **outside** the directory watched by kubelet.

### 7.2. Inspecting the container runtime directly

When the API Server is down, `kubectl logs` will not work. If the node uses a CRI-compatible runtime with `crictl` configured for its endpoint:

```bash
sudo crictl pods
sudo crictl ps -a
sudo crictl logs CONTAINER_ID
sudo crictl inspect CONTAINER_ID
```

Replace `CONTAINER_ID` with the real ID from `crictl ps -a`. Check whether the container exists, its exit/restart status, image, args, and logs. If `crictl` cannot reach the runtime, verify the environment's CRI socket (`containerd` or another runtime); **do not guess a fixed socket path** when the cluster setup is unknown.

Check local listeners and OS resources:

```bash
sudo ss -lntp
df -h
free -h
```

With kubeadm, the API Server typically serves on port `6443`, though the actual address/port depends on configuration. An open port only proves a process is listening, not that the API and etcd are healthy; combine with health endpoints, logs, and data store status.

### 7.3. Following symptoms before touching manifests

| Symptom | Priority suspicion | Evidence to check |
| --- | --- | --- |
| `kubectl` reports connection refused/timeout; node OS still reachable | API Server container not running, wrong listener, LB/firewall error, or endpoint not pointing to the node. | `crictl ps -a`, kubelet/API logs, socket listeners, LB target health. |
| Mirror Pod `kube-apiserver-*` exists but `CrashLoopBackOff` | Container restarted repeatedly by kubelet; cause could be flags, certificates, etcd, image, or resources. | Pre-crash/current container logs, active manifest, kubelet journal. |
| API Server has no mirror Pod yet local container is running | API not ready to create/sync mirror Pod, or deployment model does not expose that reflection. | Kubelet logs, CRI status, cluster installation model. |
| API works but Pods remain Pending without a node | Scheduler unhealthy, no eligible nodes, or scheduling constraints. | Scheduler logs and `FailedScheduling` Events; do not immediately blame a scheduler crash. |
| Replicas fail to converge, node status updates lag | Controller-manager, API connectivity, or multiple controllers/workloads failing. | Controller-manager logs, API health, Events, and controller status. |
| API repeatedly throws storage/timeout errors | etcd unhealthy, quorum lost, high latency, disk or network/TLS issues between API and etcd. | API/etcd logs, endpoint/quorum status, and disk space per real topology. |
| `kube-apiserver` container fails to start after file edit | Invalid YAML manifest/flags/image/volume mount, unreadable certificates. | `journalctl -u kubelet`, `crictl logs`, manifest change history. |

When only one API endpoint behind a load balancer fails, requests may succeed and fail intermittently; distinguish **per-API-Server-instance health** from the health of a shared hostname/LB. Under HA, verify healthy instance counts and etcd status before taking the next instance down for maintenance.

## 8. Editing a static Pod manifest: what actually happens?

Suppose a self-managed cluster has a `kube-scheduler` static Pod on a node. When an operator changes image paths, flags, certs, or volumes in the manifest watched by kubelet, kubelet detects the change and updates the Pod. This can involve stopping/restarting the container.

**Never edit static manifests on a production control plane just to observe the mechanism.** Changes can break API availability and affect the entire cluster. For `kubeadm`, version upgrades or certificate changes should follow the tool's supported workflow with compatible backups.

### 8.1. Dedicated lab illustration of a static Pod

On a **test node** whose kubelet is configured to read static manifests, you can create a lightweight Pod to demonstrate the mechanism:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: static-demo
  namespace: default
  labels:
    lab: static-pod
spec:
  containers:
    - name: worker
      image: busybox:1.36
      command: ["sh", "-c", "echo static-pod-started; sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
  restartPolicy: Always
```

Save the manifest as a file inside the **lab node's `staticPodPath`**; do not use `kubectl apply` to create a static Pod. Kubelet will start the container; when the API works, a mirror Pod named similarly to `static-demo-NODE` becomes visible. If you delete the mirror Pod via the API, the file causes kubelet to keep maintaining the real container. If you move the manifest outside the watched directory, kubelet stops running that static Pod.

This example has deliberate limitations: the image must be pullable by the runtime, the node needs sufficient resources, the `sleep` command does not demonstrate control plane component behavior, and the `default` namespace is for lab use only. **Never place test files into a production control plane's manifest directory.**

### 8.2. Safer change mechanism in real environments

1. Confirm whether the configuration source is a manually managed static file or generated by installation tooling.
2. Record Kubernetes version, runtime, cluster topology, relevant flags/certificates, change history, and baseline health.
3. Prepare a backup/snapshot **outside** the manifest directory watched by kubelet and a tested recovery plan.
4. Validate configuration before applying using distribution-appropriate tools/procedures; schedule changes one node at a time if HA and quorum allow.
5. After changing, watch the kubelet journal, container runtime, API readiness, scheduler/controller-manager, etcd, and business requests.
6. If an issue arises, roll back using the management tool's supported config source; never modify multiple nodes at once in an uncontrolled state.

A "rollback" by dropping an old file back into the manifest directory is also a **direct modification to a control plane component**. Perform it only when certain that the backup file, API/flag versions, and certificates remain compatible and impact has been assessed.

## 9. Certificate management, etcd, and control plane availability

### 9.1. Certificates and expiration

The API Server, etcd, kubelet, and control plane components use TLS/mTLS according to cluster design. If a certificate expires or has the wrong CA/SAN, symptoms may include inability to reach the API, rejected TLS handshakes, components unable to read etcd, or controllers continuously erroring.

On kubeadm, certificate inspection tools are available such as:

```bash
# Applies only on authorized self-managed kubeadm nodes
sudo kubeadm certs check-expiration
```

This command checks certificates within kubeadm's management scope; it does not necessarily list every infrastructure certificate, especially external CAs or external etcd. Certificate renewal and distribution must follow the **cluster runbook**, checking SANs, CAs, endpoints, system time, and component restart schedules. Never swap certificate files in a Pod manifest without understanding the full trust chain.

### 9.2. etcd and quorum

Etcd is the foundational state store. In multi-member etcd clusters, read/write availability depends on quorum. **Quorum loss cannot be fixed by arbitrarily restarting every node**. Identify the topology type:

- **Stacked/local etcd:** etcd members reside on control plane nodes (commonly static Pods in kubeadm).
- **External etcd:** etcd members run on separate nodes/infrastructure, accessed by the API Server via endpoint and TLS config.
- **Provider-managed:** customers do not operate etcd directly; check provider status/incidents.

Check latency and disk space, inter-member connectivity, member health/quorum, and logs; run `etcdctl`/snapshots only with **cluster-verified endpoints and certificates**. Etcd restore is a high-impact operation requiring a dedicated runbook, version-matched backups, and a whole-control-plane recovery plan.

### 9.3. HA control plane is not "three Pods is enough"

Three API Server instances on three different nodes can tolerate one instance failure **only if** the load balancer/API endpoint, certificates, etcd, and relevant controllers all remain healthy. Scheduler/controller-manager in HA setups use leader election; a `Running` Pod does not prove that instance holds leadership or can reconcile effectively.

For safe operations, confirm etcd quorum, healthy API Server endpoint counts, LB failover, node capacity, backups, and rollback paths before maintenance. Avoid editing or upgrading all control plane nodes simultaneously simply because each node uses static Pods.

## 10. Diagnostic runbook when the API Server loses connectivity

Suppose an operator is troubleshooting a **self-managed kubeadm** cluster with at least one control plane node. Clients report:

```text
The connection to the server CLUSTER_ENDPOINT was refused
```

This message alone cannot distinguish an API Server failure from LB misconfiguration, firewall blocks, or client misconfiguration.

### Step 1: Isolate scope of impact

Record the timestamp, endpoint, most recent changes, scope of affected clients, and whether any nodes can still reach the API. Test connectivity from an appropriate network location to the endpoint, DNS/LB, port, and TLS. If another API Server is still serving, collect API evidence to compare nodes.

### Step 2: Verify node and kubelet

On an **authorized control plane node**:

```bash
sudo systemctl status kubelet --no-pager
sudo journalctl -u kubelet -n 200 --no-pager
sudo ls -la /etc/kubernetes/manifests/
sudo crictl ps -a
```

Read the journal to see whether kubelet loaded static manifests and the runtime successfully. Cross-reference manifest names/timestamps against the last change before the incident. Do not edit manifests before identifying where the error lies.

### Step 3: Distinguish API Server from etcd

If the `kube-apiserver` container is stopped or crashing repeatedly, inspect `crictl logs` for that container. If the API Server runs yet is not Ready, check logs for etcd connection, TLS, or storage errors. If etcd is also failing, examine member/quorum status, disks, and network paths per the real topology.

Never conclude "the mirror Pod is missing so I need to create a Pod on the API": while the API Server is disconnected, mirror Pods may fail to reflect current state even though kubelet is still running the container.

### Step 4: Recover via the configuration owner

If the issue stemmed from a recently altered flag/manifest in a self-managed cluster, use the installer's supported rollback mechanism with a verified configuration. If caused by certificates or etcd, follow the dedicated procedure; if a managed cluster, check provider health/status and open an incident per process. Avoid "deleting Pods" or restarting the entire control plane at once.

### Step 5: Verify end-to-end

Once the API returns, verify:

```bash
kubectl cluster-info
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get pods -n kube-system -o wide
kubectl get deployments -A
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Verify Ready nodes, system components, scheduler assigning Pods, controllers reconciling Deployments, actual Services having Ready backends, and stable error rates/latency. In HA setups, test individual instance health via authorized methods and inspect the load balancer; one successful `kubectl get nodes` is not enough to declare the incident over.

## 11. Four scenarios for reasoning practice

### Scenario A: Mirror Pod disappears while API Server container keeps running

**Facts:** `kubectl get pods -n kube-system` works intermittently; on the node, `crictl ps` still shows `kube-apiserver` Running. Kubelet logs repeatedly report failing to update Pod status to the API.

**Analysis:** Kubelet can still manage static Pods. The mirror Pod fails to appear/update due to an unstable API path, not necessarily a deleted manifest. Check API readiness, LB/DNS, certificates, and networking; correlate kubelet logs with API logs. **Do not create a new `kube-apiserver` Deployment** just to compensate for a missing mirror Pod.

### Scenario B: Deleting a mirror Pod causes the static Pod to "reappear"

**Facts:** An operator deletes `kube-scheduler-cp-01` via the API, yet the Pod reappears. Checking the node shows `kube-scheduler.yaml` still sits in the manifest directory.

**Analysis:** The deleted object was only the mirror; kubelet keeps the static Pod running from the file and re-mirrors its state when possible. To change scheduler flags or images, use the real manifest source or distribution configuration tool. Editing the spec in the API will not trigger a Deployment-style rollout.

### Scenario C: After backing up YAML, the API Server restarts continuously

**Facts:** Before maintenance, the manifest directory held `kube-apiserver.yaml`. The operator copied it to `kube-apiserver.yaml.backup` **inside the same directory** and edited the original file. Kubelet logs errors parsing/syncing manifests.

**Analysis:** Kubelet may process the backup file too because it reads files in the manifest directory per kubelet rules rather than strictly filtering `*.yaml`. Having two definitions or an invalid file can create conflicts. Move backup files outside the watched path and re-verify the valid source file per the runbook. Never bulk-delete files before identifying which is the valid source.

### Scenario D: Managed control plane shows no static Pods

**Facts:** A user has `kubectl` access to worker nodes but finds no `kube-apiserver-*`, `etcd-*`, or `/etc/kubernetes/manifests` directory on workers.

**Analysis:** This can be completely normal behavior: the provider operates the control plane on infrastructure not exposed to customers. Check API status, cluster health per the provider, add-ons/workers, and actual access rights; do not install an API Server onto a worker or try to "create mirror Pods."

## 12. Exercises in reading state and deciding actions

### Exercise 1: Choose the configuration source

Cluster X uses kubeadm with one control plane node and a static Pod manifest `kube-apiserver.yaml`. Cluster Y is managed Kubernetes, giving the user only API and worker node access.

**Questions:**

1. For Cluster X, is `kubectl edit pod kube-apiserver-NODE` the way to change the API Server image? Why or why not?
2. If Cluster X loses API access, what tools can inspect control plane logs?
3. For Cluster Y, why isn't `kube-apiserver.yaml` found on workers?

**Answers:** (1) No: the mirror Pod is not the configuration source; use the kubeadm-managed workflow/manifest on the control plane. (2) Inspect the `kubelet` journal and `crictl ps/logs` on the control plane node; verify the runtime endpoint if needed. (3) The provider owns the control plane; workers do not hold those files or processes.

### Exercise 2: Trace the failure chain

A multi-control-plane kubeadm cluster returns unstable API errors after maintenance on one node. The API Server container on the maintained node reports etcd connection errors while the other two nodes remain Running.

**Identify:** What evidence must be checked before restarting another node? Should all API Server static manifests be modified simultaneously?

**Guidance:** Check etcd topology/quorum, member health, API/etcd logs, certificates, and network path between the maintained node and etcd; verify each API endpoint/LB, impact on user requests, and the rollback plan. Never modify or restart all control plane nodes simultaneously without verifying fault tolerance.

### Exercise 3: Mirror Pod does not reflect reality

Kubelet logs report failing to create a mirror Pod because the API is unreachable, yet `crictl` on the node shows static `kube-controller-manager` Running.

**Question:** Is this component definitely inactive just because the mirror Pod is missing? What is the next verification check?

**Answer:** No. A missing mirror Pod does not prove the container stopped. Read controller-manager logs, API connectivity, leader election (if HA), reconciliation signals once the API returns, and runtime/kubelet status.

## 13. Control plane operations checklist

- [ ] Identify whether the cluster is kubeadm, another self-managed distribution, or managed; determine who owns the control plane and source of truth.
- [ ] Distinguish static Pods on nodes from mirror Pods meant only for API observation.
- [ ] Know the actual `staticPodPath`; do not assume every cluster uses `/etc/kubernetes/manifests`.
- [ ] Never run `kubectl edit/delete` on mirror Pods expecting to alter static Pods.
- [ ] When the API fails, use kubelet journal, CRI/container logs, and local manifests on authorized nodes.
- [ ] Inspect API Server, etcd, controller-manager, and scheduler by their distinct roles and evidence; avoid inferring from a single `STATUS` column.
- [ ] Check etcd topology/quorum, HA, load balancer/API endpoint, and certificates before maintenance.
- [ ] Never keep YAML copies/backups inside the static manifest directory watched by kubelet.
- [ ] Change certificates/images/flags via the installer's workflow; roll out incrementally with verified rollback.
- [ ] For managed clusters, use provider health/upgrade/support workflows instead of self-managed control plane node procedures.
- [ ] After edits, verify API readiness, nodes, scheduling, controller reconciliation, networking, and business requests.

**Remember:** Static Pods are controlled by **kubelet on the node** from manifests; mirror Pods are **reflections in the API Server**. Where `kube-apiserver`, scheduler, controller-manager, and etcd run—and how they are managed—**depends on the cluster installation method**. Identifying the true source of desired state before making changes prevents acting on the wrong layer, preserves recoverability, and keeps Kubernetes operations safe.
