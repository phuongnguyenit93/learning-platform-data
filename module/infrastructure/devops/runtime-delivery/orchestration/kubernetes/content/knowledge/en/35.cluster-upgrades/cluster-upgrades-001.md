# Inventorying Kubernetes Versions, Nodes, Runtimes, and Add-ons Before an Upgrade

## 1. Why Must You Inventory Before Upgrading a Cluster?

Kubernetes is not a single program whose version can be changed with one command. A cluster consists of control plane components, the kubelet on each node, the container runtime, the CNI networking layer, DNS, CSI storage, and many controllers/add-ons with independent lifecycles. During an upgrade, one component may already support the new version while another is not yet compatible. The inventory step creates an **evidenced snapshot of the current state** to determine a safe upgrade path.

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module, covering Kubernetes operations from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Under the **Cluster Upgrades** topic, we focus on collecting and cross-checking versions before modifying cluster state; executing the upgrade, updating workloads, and recovering from incidents are separate stages once a plan is in place.

After this lesson, you should be able to:

- Distinguish the versions of the **API server**, **kubectl**, **kubeadm**, **kubelet**, **kube-proxy**, and **container runtime**.
- Inventory all nodes, including control plane nodes, workers, special node pools, and temporarily NotReady nodes.
- Identify the version, installation method, and owner of add-ons, including provider-managed components.
- Cross-check the **version skew policy**, deprecated/removed APIs, and vendor compatibility matrices against a **specific target version**.
- Produce an evidence catalog and a list of blockers that must be resolved before giving the green light for an upgrade.

### Diagram of Layers to Inventory

```mermaid
flowchart TD
    CP[Control plane<br/>kube-apiserver, scheduler, controller-manager, etcd]
    N[Node<br/>kubelet, kube-proxy, OS/kernel]
    R[Container runtime<br/>containerd, CRI-O...]
    A[Add-on<br/>CNI, CoreDNS, CSI, ingress, metrics, autoscaling]
    W[Workload<br/>API versions, CRD, webhook, PDB, storage]
    CP --> N
    N --> R
    CP --> A
    A --> W
    N --> W
```

**Mandatory output:** an inventory record with a timestamp, cluster/context, source and target versions, evidence from commands or management consoles, compatibility status, owners, and remaining upgrade blockers. If a target version has not been chosen yet, you can only complete a **current-state baseline** and cannot conclude compatibility.

## 2. Defining Inventory Scope and Sources of Truth

Before running commands, document what kind of cluster this is: self-managed with `kubeadm`, a dedicated distribution such as K3s/RKE2/OpenShift, or a managed service such as EKS/GKE/AKS. The upgrade method and where component versions are checked will differ.

| Subject | Version to Record | Preferred Verification Source | Notes |
| --- | --- | --- | --- |
| Kubernetes control plane | Current API server, target version | Kubernetes API and cluster/provider management | Multiple control-plane nodes may temporarily run different patch versions during a rolling upgrade |
| Management CLI | `kubectl` client | Operator workstation | **Do not** conflate client version with cluster version |
| Upgrade tool | `kubeadm` or provider tooling | Control-plane host, management tooling, or provider docs | Not every cluster uses `kubeadm` |
| Node | `kubelet`, `kube-proxy`, role, pool | Kubernetes Node API, DaemonSet, host | Inventory every node; pools can differ |
| Runtime/OS | `containerd`/CRI-O, OS, kernel, architecture | `Node.status.nodeInfo`, host inventory | Runtime version is reported via CRI, not as the Kubernetes version |
| Add-on | Application version, image digest/tag, chart/operator | Helm/GitOps manifests, workload images, provider inventory | Chart version may differ from app version; image tags may not reflect the actual build |
| API extensions | CRD versions, APIService, webhooks | Kubernetes API, manifests/GitOps | Can block an upgrade even when nodes and control plane are compatible |

For production clusters, create an inventory run ID (for example `prod-apac-2026-11-29-preupgrade`), record **UTC or full timezone**, environment name, cluster owner, the target Kubernetes version, and the compatibility policy documents used for cross-checking. Do not export kubeconfigs containing tokens, secrets, private keys, or credentials into the inventory record.

## 3. Collecting Control Plane Evidence

The examples below assume `kubectl` is configured with appropriate read permissions; commands are run from an operator workstation. Always verify the context first, as it may be pointing to production or another cluster.

```bash
# Identify the right cluster and timestamp for the evidence.
date -u +'%Y-%m-%dT%H:%M:%SZ'
kubectl config current-context
kubectl cluster-info

# Distinguish the client-side kubectl version from the API server.
kubectl version --client
kubectl version
kubectl get --raw /version

# Collect API server readiness only; do not write changes.
kubectl get --raw='/readyz?verbose'
```

Interpreting the output:

1. **Client Version** belongs to the machine running the command. It may differ from the server version.
2. **Server Version** or the `/version` output describes the API server that responded from the endpoint. With a multi-replica control plane, a result through a load balancer **does not prove** that all replicas are on the same version.
3. `/readyz` reports the readiness status of the reached API server at the time of the check. It does not replace evaluating the entire control plane or etcd.

For self-managed clusters, additionally cross-check each control-plane host or static pod mirror pods:

```bash
# Inspect control-plane pods and where they run; names/labels may vary by distribution.
kubectl -n kube-system get pods -o wide

# Only on control-plane hosts managed by kubeadm:
kubeadm version
kubeadm upgrade plan
```

`kubeadm upgrade plan` is useful for referencing upgrade paths and some preflight checks, but **does not replace** the compatibility matrices for CNI, CSI, and operators. Do not run actual upgrade commands during the inventory phase. With managed Kubernetes, retrieve the control plane version, release channel/extended support, support lifecycle schedule, and provider-managed add-ons from the corresponding CLI/API or console; direct access to control plane processes or etcd may not be available.

### Questions to Resolve

- How many control-plane replicas, failure domains, and API endpoints does the cluster have?
- Are the control-plane configuration and versions uniform, or is a previous upgrade partially complete?
- Which release channel, maintenance schedule, and support policy does the cluster follow?
- Is the target version still supported, and is the upgrade path from the source version permitted by the provider?
- For self-managed clusters: have the etcd version, snapshot/restore procedure, and etcd compatibility with the target Kubernetes version been verified?

## 4. Inventorying All Nodes, Kubelet, and Runtime

A cluster's Kubernetes version cannot represent all nodes: in practice, a group of nodes may still be on an older version, cordoned, temporarily NotReady, or running a different runtime/OS. Therefore, you must use the **actual list of nodes**, rather than merely counting Ready nodes.

```bash
kubectl get nodes -o wide
kubectl get nodes -o json

# List of control-plane nodes (applies when the cluster uses this standard label).
kubectl get nodes -l node-role.kubernetes.io/control-plane

# Nodes marked unschedulable/cordoned still need to be inventoried.
kubectl describe node NODE_NAME  # Replace NODE_NAME with the actual node name.
```

When `jq` is available, you can extract a concise list for the inventory table:

```bash
kubectl get nodes -o json | jq -r '
  .items[] |
  [
    .metadata.name,
    (.metadata.labels["kubernetes.io/arch"] // "-"),
    .status.nodeInfo.kubeletVersion,
    (.status.nodeInfo.kubeProxyVersion // "-"),
    .status.nodeInfo.containerRuntimeVersion,
    .status.nodeInfo.osImage,
    .status.nodeInfo.kernelVersion,
    ([.status.conditions[]? | select(.type == "Ready") | .status][0] // "Unknown")
  ] | @tsv'
```

Additional fields to collect from labels, annotations, node pool labels, or inventory systems: **role**, region/zone, CPU architecture (`amd64`, `arm64`), node management method, node image/AMI version, kernel version, `Ready` status, `SchedulingDisabled`, taints, allocatable resources, and which nodes run critical workloads. `kubectl get nodes -o wide` is fast but not detailed enough for an audit record.

**Kubelet is distinct from kube-proxy.** `kubeletVersion` in the Node API describes the kubelet. `kubeProxyVersion` may not be completely reported or may not apply in clusters using a dataplane that replaces kube-proxy; in that case, check the image/configuration version of the corresponding DaemonSet or add-on. Do not assume a cluster runs kube-proxy just because it is a common Kubernetes architecture.

**Runtime is not identical to the Docker CLI.** For example, `containerd://1.x.y` in `containerRuntimeVersion` is the runtime that kubelet uses through CRI. If deep verification is needed, run on each host with granted operational permissions:

```bash
# Run only on hosts you are authorized to access, if the tools are installed:
kubelet --version
crictl version
crictl info
```

`crictl info` may contain endpoint addresses, configurations, or internal details; keep only the necessary fields in shared records. For managed node pools, also cross-check the node image version, runtime, and upgrade constraints published by the provider. Do not infer that the runtime or kernel is compatible solely because the kubelet reports the right version.

### Reference Node Baseline Table

| Node/pool (illustrative) | Role/zone | kubelet | Runtime | OS/arch | Status | Action |
| --- | --- | --- | --- | --- | --- | --- |
| `cp-01` | control plane / zone-a | `v1.32.6` | `containerd 1.7.x` | Linux/amd64 | Ready | Check skew rules for target control plane |
| `worker-a-01` | workload / zone-a | `v1.32.6` | `containerd 1.7.x` | Linux/amd64 | Ready | Verify node image and node replacement capability |
| `worker-b-01` | workload / zone-b | `v1.31.9` | `containerd 1.6.x` | Linux/arm64 | NotReady | Investigate failure, check runtime/OS compatibility |

*Versions in the table only illustrate how to record data; they are not recommendations for choosing a version or claims that those versions remain within support at the time of reading.*

## 5. Inventorying Running Add-ons and Controllers

An add-on may be installed via Helm, GitOps, an Operator, manual manifests, or managed by the provider. **Declared versions in Helm/GitOps and actual running images must be cross-checked**, because live state can drift from desired state.

### Finding Workloads and Deployment Details

```bash
# Workloads with pod templates across all namespaces.
kubectl get deployments,daemonsets,statefulsets -A

# Display container images declared on workloads.
kubectl get deployments,daemonsets,statefulsets -A \
  -o custom-columns='NAMESPACE:.metadata.namespace,KIND:.kind,NAME:.metadata.name,IMAGES:.spec.template.spec.containers[*].image'

# System components are often concentrated in kube-system, though not all of them.
kubectl -n kube-system get pods,deployments,daemonsets -o wide

# If Helm is available and you have sufficient permissions, inspect releases, charts, and app versions.
helm list -A
```

Do not look only for resources in `kube-system`: ingress controllers, service meshes, cert-manager, external-dns, observability tools, or some CSI operators often live in separate namespaces. If an image only has the `latest` tag, lacks a digest, or a chart does not clearly declare an app version, record it as **unverified** rather than guessing the version. When exact build tracing is needed, cross-check the actual image digest, release notes, and the vendor's SBOM/manifests.

| Category | What to Inventory | What to Cross-Check Before Upgrading |
| --- | --- | --- |
| **CNI/network policy** | Cilium, Calico, Flannel...; operator/agent; kube-proxy replacement mode | Kubernetes version matrix, kernel/eBPF, dataplane, NetworkPolicy, Pod–Service path |
| **DNS and service networking** | CoreDNS, kube-proxy if present, NodeLocal DNSCache | Image/config, CoreDNS plugin compatibility, service discovery, kube-proxy skew |
| **Storage** | CSI controller/node plugins, sidecars, snapshot controller, provisioner | CSI sidecar matrix, snapshot API/CRDs, StorageClass, volume attach/mount/expand |
| **Ingress/gateway** | Ingress controller, Gateway API controller, CRDs | API versions, configuration, routing/TLS, controller lifecycle |
| **Metrics/autoscaling** | metrics-server, HPA/VPA, cluster-autoscaler/Karpenter | Metrics API, Kubernetes/node provider support, RBAC permissions, autoscaling policy |
| **Policy/certificate** | admission webhooks, Kyverno/Gatekeeper, cert-manager | Conversion/mutation/validation webhooks, CRD versions, certificates and timeouts |
| **Observability/security/mesh** | OpenTelemetry/Prometheus agents, Falco, Istio/Linkerd... | API access permissions, deprecated APIs, admission chain, sidecar/DaemonSet compatibility |

Additional inventory commands by category:

```bash
# Storage and CSI registration components.
kubectl get csidrivers
kubectl get csinodes
kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io  # Only when Snapshot CRDs exist

# API extensions, aggregation APIs, and admission webhooks.
kubectl get crds
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations

# Components related to keeping workloads available during node operations.
kubectl get pdb -A
kubectl get hpa -A
```

When `kubectl get` reports `the server doesn't have a resource type` for an **optional** resource type (such as VolumeSnapshotClass), this may simply mean the cluster does not have that CRD installed; record the fact and determine whether workloads need that feature. When it reports `Forbidden`, the cause may be RBAC: escalate the read request to an authorized party rather than assuming the resource is absent.

For managed add-ons, provider documentation is usually the **source of truth** for supported versions. Some add-ons may need to be upgraded before or after the control plane according to specific instructions; do not impose a single order across every platform.

## 6. Checking APIs and Compatibility Dependencies

Trouble often lies in APIs removed in the target version. For instance, a custom controller might still use a deprecated API to create resources even while existing Pods operate normally. Upgrading the control plane can cause that controller to fail during reconciliation.

### Three Layers to Check

1. **API surface:** List the resources/API versions currently supported by the cluster; CRDs have `served` and `storage` versions, not just resource names.
2. **API usage:** Identify manifests, Helm/GitOps, controllers, and clients that actually send requests to soon-to-be-removed APIs. `kubectl api-resources` does not provide a complete list of APIs actively in use.
3. **Software support:** Check release notes and compatibility matrices for CNI, CSI, operators, webhooks, admission plugins, runtime, OS, kernel, and provider against the **target** Kubernetes version.

```bash
# List APIs and resources served by the current API server.
kubectl api-versions
kubectl api-resources

# Inspect served/stored versions of a specific CRD.
kubectl get crd CRD_NAME -o yaml  # Replace CRD_NAME with the actual CRD name.

# Check API aggregation services and Available conditions.
kubectl get apiservices -o wide

# On clusters with /metrics read permission, look for traces of old API requests.
kubectl get --raw /metrics | grep '^apiserver_requested_deprecated_apis'
```

The `apiserver_requested_deprecated_apis` metric (if exposed) is a **detection signal**, not an exhaustive list: the data depends on the observation window, which API server was queried, metrics access permissions, and whether clients made requests during that window. Cross-check with audit logs, GitOps manifests, CRD/operator inventories, and deprecated-API scanning tools (if used by the organization). On managed Kubernetes, provider-supplied deprecated API dashboards/insights may be available.

Pay special attention to CRD **conversion webhooks** and **admission webhooks**: if a webhook is unavailable, has an invalid certificate, or does not yet support the target version, creating/updating resources can be blocked. Also check `storedVersions` in `.status` and the data migration strategy for CRDs; removing a version from the schema before migrating data can cause errors accessing older resources.

### Version Skew: Compare Pairwise, Not by Intuition

The **version skew** policy defines the supported version difference between components. When evaluating a target version, consult the **official table applicable to that exact version** and the cluster topology (single vs. multiple API servers), especially for these pairs:

- `kube-apiserver` with `kubelet` on each node.
- API servers with each other and with `kube-controller-manager` / `kube-scheduler` in an HA control plane.
- `kube-apiserver` with `kube-proxy` (if used).
- `kubectl` with `kube-apiserver`, and separately upgrade tools such as `kubeadm`.

Do not rely on generalizations like "being off by a couple of minors is fine" to approve an upgrade. During a rolling upgrade, some API servers may still be on an older version; this narrows the compatibility window for kubelet/kube-proxy. Both patch and minor versions must be recorded explicitly. Beyond Kubernetes skew, CNI/CSI/operators have their **own support matrices** and compatibility must not be inferred from core Kubernetes version skew.

Primary reference sources to cross-check during planning:

- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/)
- [Upgrading a Kubernetes Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/)
- [Kubeadm Upgrade](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/)
- [Kubernetes API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/)

Finalize a plan only once the source–target versions and the current release notes/provider matrices have been verified; this lesson does not assume any particular Kubernetes release remains supported.

## 7. Recording Baseline Health and Upgrade Readiness

Inventorying versions while ignoring current health makes it hard to distinguish pre-existing issues from upgrade-induced failures. Before making changes, capture a baseline for nodes, Pods, the API, networking, DNS, storage, monitoring, and workload eviction capacity.

```bash
# Node and Pod status across namespaces.
kubectl get nodes
kubectl get pods -A -o wide

# Recent events and workloads not running normally.
kubectl get events -A --sort-by=.lastTimestamp
kubectl get pods -A --field-selector=status.phase=Pending

# Check PodDisruptionBudgets and autoscaling.
kubectl get pdb -A
kubectl get hpa -A

# If Metrics Server is running and you have permission.
kubectl top nodes
```

During review, check ready replica counts, PDB `DISRUPTIONS ALLOWED`, spare capacity, node affinity/anti-affinity, topology spread, local storage, PVC attachments, and single-replica workloads. Later on, `kubectl drain` can be blocked by PDBs or Pods using local storage; these constraints must be identified during inventory even though draining is not performed yet.

For self-managed clusters, confirm etcd backup capability and **restore testing** according to organizational procedures; for managed clusters, confirm provider backup/restore options and responsibility boundaries. Also verify monitoring, alerting, logs, rollback/recovery runbooks, and maintenance windows; merely having a backup file does not prove recoverability.

## 8. Turning Raw Data into a Compatibility Matrix

A useful inventory must tie each finding to the **target version**, evidence, and a decision. The template below can be copied into change tickets or operational documentation.

| Component | Current State / Evidence | Target Version or Requirement | Conclusion | Owner / Next Step |
| --- | --- | --- | --- | --- |
| Control plane | `kubectl get --raw /version`, provider | Target Kubernetes version and valid upgrade path | Pass / Unknown / Block | Platform team verifies release channel |
| Kubelet per node pool | Node API + node image | Valid skew in **every phase** of rolling upgrade | Pass / Unknown / Block | Node team remediates skewed nodes |
| Runtime + OS/kernel | Node API, host image | Runtime/OS/kernel supported by target and CNI | Pass / Unknown / Block | Infra team verifies images |
| CNI / DNS / proxy | Image/chart, actual config | Vendor matrix for API, dataplane, kernel | Pass / Unknown / Block | Network team schedules update |
| CSI / snapshot | CSI driver, sidecars, CRDs | Storage matrix for target Kubernetes | Pass / Unknown / Block | Storage team tests mount/attach |
| Ingress / webhook / operator | Workloads, Helm, CRDs | API-compatible version and valid certificates | Pass / Unknown / Block | Add-on owner updates manifests |
| Deprecated APIs | Audit/metrics, source manifests | No clients relying on APIs removed in target | Pass / Unknown / Block | Workload owner updates client/chart |
| Operability | Ready, PDB, backups, monitoring | Sufficient maintenance and recovery capability | Pass / Unknown / Block | SRE verifies runbook |

**Rating conventions**:

- **Pass:** verified against reliable sources, backed by evidence, and compatible with the target version.
- **Unknown:** insufficient data, component inaccessible, or missing support confirmation from the provider/vendor.
- **Block:** confirmed incompatibility, removed API still in use, broken component, or unmet mandatory operational prerequisite.

Every **Unknown** and **Block** item must have an owner, due date, and re-verification criteria; never assume "no errors seen yet" means "compatible."

### Case Analysis Example

Suppose a cluster is running Kubernetes `v1.32.x` and plans to upgrade to `v1.33.x` (an **academic example only**, not implying this version is currently supported). There are three node pools, one of which runs kubelet `v1.31.x`; the CNI is known to support the target version, but the CSI driver has no confirmation yet, and a webhook uses an API that will be removed in the target version.

Reasonable inventory conclusions:

1. Record all actual patch versions and check **version skew for every upgrade step**, including control plane state during the rolling upgrade. Do not infer from a node being Ready that it will remain supported after the upgrade.
2. Mark CSI as **Unknown**, request compatibility confirmation from the vendor or official release docs; prepare volume attach/mount tests in staging.
3. Mark the webhook as **Block**, locate the manifests/controllers calling the old API, upgrade or fix API usage, and verify through testing.
4. Propose an upgrade window only when all mandatory items are **Pass** and an approved remediation/recovery plan is in place.

## 9. Recommended Practice Workflow

An operations team can conduct an inventory session in the following sequence:

1. **Define the target:** record cluster/context, environment, owner, timestamp of data collection, Kubernetes distribution, and planned target version. Verify necessary read permissions; do not modify workloads.
2. **Capture control plane:** record API server version, release channel, replica count, managed components, and readiness. If self-managed, check `kubeadm`, etcd, and upgrade documentation.
3. **Scan every node:** export node list, labels/pools, kubelet, kube-proxy if present, runtime, kernel, OS, architecture, Ready status, and pools missing data.
4. **Build add-on inventory:** walk through workloads across all namespaces, Helm/GitOps, and CSI/CRD/webhook resources; add provider-managed add-ons and confirm ownership.
5. **Identify API risks:** combine the deprecation guide, metrics/audit logs, CRDs, and manifests; inspect controllers, webhooks, and policies relying on old APIs.
6. **Capture health baseline:** Node/Pod/Service/DNS/storage, PDBs, capacity, alerts, backups, and recovery capability. Record pre-existing issues.
7. **Fill the matrix:** cross-check evidence against version skew and up-to-date compatibility matrices; mark Pass / Unknown / Block, assign owners and re-test conditions.
8. **Pre-change review:** align with platform, network, storage teams, and workload owners to confirm blockers are resolved; archive the inventory as a post-upgrade comparison baseline.

**Completion criteria for the exercise:** a complete list of nodes and node pools, an add-on catalog including managed components, a current/target version table linked to evidence, a list of at-risk APIs, a health baseline report, and a justified **go / no-go** decision. If access permissions or vendor documentation are insufficient, the right outcome is **no-go or pending verification**, not guessing versions.

## 10. Common Pitfalls and How to Avoid Them

| Pitfall | Consequence | Mitigation |
| --- | --- | --- |
| Using `kubectl version --client` as the cluster version | Choosing the wrong upgrade path | Obtain server version via the Kubernetes API and inspect the actual control plane |
| Checking only Ready nodes or one sample node | Missing older node pools, taints/cordons, different architectures | Inventory **all** Node objects and cross-check the provider node list |
| Assuming installed `containerd`/Docker is the runtime kubelet uses | Misjudging CRI compatibility | Check `containerRuntimeVersion` and the CRI endpoint on the host when needed |
| Assuming chart version equals running app version | Missing drift between GitOps/Helm and workloads | Compare chart, app version, image tag/digest, and rollout status |
| Inspecting only add-ons in `kube-system` | Missing ingress, cert-manager, service mesh, operators | Scan all namespaces and the provider-managed add-on inventory |
| Checking `kubectl api-resources` and concluding there is no deprecated API usage | Controllers still call removed APIs after upgrade | Use audit/metrics, scan manifests, and read client/operator release notes |
| Ignoring webhooks, CRD `storedVersions`, CSI sidecars | Admission failures, CRD conversion errors, or volume mount issues | Verify version matrices, schemas, and staging tests |
| Not saving baseline and evidence | Hard to distinguish old vs. new issues, hard to execute rollback | Record timestamp, context, data sources, health results, and owners |

## 11. Self-Check Questions

1. Why are an API server at `vX.Y.Z` and all nodes `Ready` **not enough** to conclude an upgrade is safe?
2. If `kubectl version --client` is one minor higher than the server, what information must you check before using it to administer the cluster?
3. What source would you use to verify the version of a provider-managed CSI driver if no Helm release is visible?
4. When the deprecated API metric returns no rows, why must you still inspect manifests, CRDs, and audit logs?
5. A node pool uses a different kernel and an eBPF-based CNI: who needs to confirm compatibility before upgrading, and how should the status be recorded if evidence is missing?

Remember that **inventorying is a decision-making step grounded in actual state and evidence**. A list of versions only has value when every critical component is cross-checked against the target Kubernetes release, the cluster's operational model, and that component's official support matrix.
