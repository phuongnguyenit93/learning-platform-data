# Checking Version Skew Policy and Supported Upgrade Paths

Upgrading Kubernetes is not as simple as swapping an image tag from an old version to a new one. A cluster has many components communicating with each other: `kube-apiserver`, `kube-controller-manager`, `kube-scheduler`, `kubelet`, `kube-proxy`, `kubectl`, and more. During a rolling upgrade, these components may **temporarily run different versions**. Kubernetes calls the accepted version difference **version skew**.

If the upgrade order is wrong, the cluster can fall into an unsupported configuration even when both the **pre-upgrade** and **post-upgrade** states are valid. For example, overly old nodes may be right at the current version skew limit, but will exceed that limit the moment the API Server advances by one minor version. Operators must verify **every intermediate state** as well as the upgrade procedure supported by the installation tool or provider.

This lesson belongs to the **Cluster Upgrades** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The goal is to apply desired-state principles, understand dependencies between the control plane and nodes, prepare safe rollouts, read cluster health accurately, and build a verifiable, recoverable upgrade plan.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain `major.minor.patch`, version skew, version support, and why **technical compatibility** differs from a **supported upgrade path**.
- Check the actual versions of the API Server, control plane components, kubelet, kube-proxy, and kubectl.
- Apply version skew rules for single-control-plane clusters and HA clusters running multiple API Server versions concurrently.
- Detect hazardous situations early: kubelet newer than API Server, kubelet too old, API Servers skewed by more than one minor, or kubectl outside the supported range.
- Plan an upgrade **one consecutive minor version at a time**, choosing the sequence among control plane, controllers, nodes, and add-ons.
- Use the `kubeadm upgrade plan` check in kubeadm clusters, while distinguishing kubeadm runbooks from managed clusters.
- Check removed APIs, CRDs, admission webhooks, CNI/CSI, PDBs, certificates, etcd, and recovery capability before modifying production.

## 2. Understanding "Version", "Supported", and "Upgrade"

### 2.1. Reading Version Numbers

A Kubernetes version typically has the form:

```text
v1.36.4
 | |  |
 | |  +-- patch: bug/security fixes within the minor branch
 | +----- minor: feature branch and API changes
 +------- major
```

- **Patch upgrade**, e.g. `v1.36.2 → v1.36.4`: updating within the same minor release; using recommended patches is good practice, though you must still check release notes and add-on compatibility.
- **Minor upgrade**, e.g. `v1.36.x → v1.37.y`: moving to a new minor branch, which may involve behavior changes or removal of previously deprecated APIs.
- **Skipping minors**, e.g. `v1.35 → v1.37`: bypassing v1.36. For `kube-apiserver`, official upgrade policy does not allow skipping minor versions; kubeadm also does not support this jump path.

Version skew is defined primarily in terms of **minor versions**. Two components on the same minor but different patch versions may satisfy skew rules, yet that does not mean every patch combination is vendor-certified or bug-free.

### 2.2. Three Mandatory Layers of Conditions

| Layer | Verification Question | Example |
| --- | --- | --- |
| **Version skew among Kubernetes components** | How many minor versions may component A differ from B? | Kubelet must not be newer than the API Server it talks to. |
| **Tooling/platform upgrade path** | Does the installer/provider support the specific upgrade step? | Kubeadm requires consecutive minor steps; managed services expose a permitted target list. |
| **Workload and add-on compatibility** | Do CNI, CSI, CoreDNS, CRDs, webhooks, autoscalers, and manifests still work on the target? | A beta API has been removed or a webhook cannot parse a new resource version. |

Passing the first layer **does not guarantee** the other two pass. Conversely, a provider UI displaying "Upgrade available" does not replace checking applications, network/storage configurations, and disruption budgets.

### 2.3. References Must Match the Time and Version

The official version skew policy is at `https://kubernetes.io/releases/version-skew-policy/`. This document describes both inter-component limits and supported upgrade order. The kubeadm guide is at `https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/`. For older releases, check the archived documentation for the corresponding minor version.

**As of the writing date 2026-11-29**, Kubernetes documentation lists the minor branches currently maintained by the project as **1.37, 1.36, and 1.35**. This list changes with each release cycle; before executing in practice, re-verify the Supported Versions page and your provider's policy rather than treating the numbers in this lesson as permanent.

## 3. Version Skew Policy for Core Components

The limits below are based on current Kubernetes policy and apply to **modern minor releases**, particularly 1.25 and newer. Always check the rules and exceptions in the documentation for the **minor version in use**, especially for older clusters.

| Component | Main Rule Relative to `kube-apiserver` | Notes |
| --- | --- | --- |
| `kube-apiserver` in HA cluster | Newest and oldest API Server may differ by **at most 1 minor**. | Do not run 1.35 and 1.37 concurrently in one HA cluster. |
| `kubelet` | **Not newer than** the API Server it communicates with; may be up to **3 minors older**. | `kubelet` prior to 1.25 had a stricter historical limit: at most 2 minors older. |
| `kube-proxy` | Not newer than API Server; may be up to **3 minors older**. | Also must stay within 3 minors, **in either direction**, of the kubelet on the same node; historical exceptions exist prior to 1.25. |
| `kube-controller-manager` | Not newer than the API Server it communicates with; typically same minor or at most **1 minor older**. | In HA behind a load balancer, must be compatible with **every API Server that could be selected**. |
| `kube-scheduler` | Same rule as controller-manager. | Watch leader election and API connectivity during HA upgrades. |
| `cloud-controller-manager` | Same baseline rule as controller-manager/scheduler. | Exact support also depends on the cloud integration release. |
| `kubectl` | Up to **±1 minor** difference relative to API Server. | In HA, must lie within the compatible range for all API Servers the CLI may hit. |
| `kubeadm` | Has its own compatibility rules with the cluster and kubelet; do not mechanically apply `kubectl`'s range. | Choose the kubeadm version matching the upgrade step and read the installer guide. |

**Important distinction:** "kubelet may be three minors older than API Server" does not mean every installation workflow lets you leave old nodes behind indefinitely. After several control plane upgrades, a once-valid node can become too old. In addition, add-ons outside core Kubernetes have **separate version matrices** and are not governed by the table above.

### 3.1. Example: Single API Server at v1.37

Suppose the sole `kube-apiserver` is at `v1.37`. Under the minor limits above:

| Component | Compatible Minors in This Example |
| --- | --- |
| `kube-apiserver` | 1.37 |
| `kubelet` | 1.37, 1.36, 1.35, 1.34 |
| `kube-proxy` | 1.37, 1.36, 1.35, 1.34; must also satisfy skew with co-located kubelet |
| `kube-controller-manager` / `kube-scheduler` / `cloud-controller-manager` | 1.37 or 1.36 |
| `kubectl` | 1.38, 1.37, or 1.36 |

This is the **supported version skew range**, not a recommendation to mix all versions in production. In the example of kube-proxy 1.37 and kubelet 1.34 on the same node, the difference is exactly three minors, meeting that limit; if kubelet were older, you could not evaluate its compatibility with the API Server in isolation.

### 3.2. HA Cluster When API Servers Are on Two Different Minors

Suppose an HA cluster is in the middle of a rolling upgrade with:

```text
kube-apiserver A: v1.37.x
kube-apiserver B: v1.36.y
kube-apiserver C: v1.36.y
```

This is a permitted intermediate state because the newest and oldest API Servers differ by only one minor. However, the valid version set for components connecting **through a load balancer that can hit any API Server** narrows:

| Component | Valid Range During 1.36/1.37 Mixed HA Phase | Reason |
| --- | --- | --- |
| `kubelet` | 1.36, 1.35, 1.34 | Must not be newer than API Server 1.36; must not be more than 3 minors older than API Server 1.37. |
| `kube-proxy` | 1.36, 1.35, 1.34, while also satisfying co-located kubelet limits | Same as kubelet, plus the kubelet-to-kube-proxy limit. |
| `kube-controller-manager` / `kube-scheduler` / `cloud-controller-manager` | **1.36** | 1.37 is newer than API Server 1.36; 1.35 is more than 1 minor older than API Server 1.37. |
| `kubectl` | 1.36 or 1.37 | Intersection of the two ±1 minor ranges. |

**Ordering consequence:** if controllers/schedulers talk through an LB to all API Servers, you must wait until **all relevant API Servers reach v1.37** before upgrading them to v1.37. Tools like kubeadm coordinate this according to topology and component lifecycle; do not manually edit an individual static Pod manifest to bypass the rules.

```mermaid
flowchart LR
    A["APIServer: 1.36 / 1.36 / 1.36"] --> B["Upgrade API Servers one by one"]
    B --> C["APIServer: 1.37 / 1.36 / 1.36"]
    C --> D["APIServer: 1.37 / 1.37 / 1.36"]
    D --> E["APIServer: 1.37 / 1.37 / 1.37"]
    E --> F["Complete 1.37 control plane components per installer"]
    F --> G["Upgrade kubelet, kube-proxy, nodes, and add-ons"]
```

The diagram shows **logical version constraints**, not an immutable manual command sequence. An installer may manage static Pods, certificates, etcd, and other components in separate phases. Follow your installer/provider runbook and verify quorum/HA before touching each node.

## 4. Collecting Actual Cluster Versions

Do not plan using a single "cluster version" number. Build a **per-component inventory**; the version returned by an API Server behind an LB may represent only one instance.

### 4.1. Collecting via the Kubernetes API (Read-Only)

```bash
# Client and server that the current command connects to
kubectl version
kubectl version --client
kubectl get --raw /version

# Nodes Ready/SchedulingDisabled, kubelet version, and runtime
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion'

# Components and add-ons managed as Pods/Deployments/DaemonSets
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system -o wide
```

Interpreting the output:

- `kubectl version` shows client and server versions if the API is reachable; `kubectl get --raw /version` is the version of the API endpoint that answered **that** request.
- `kubectl get nodes` and `nodeInfo.kubeletVersion` report the kubelet version sent to the API; do not infer kube-proxy or CNI versions from this column.
- Control planes deployed by kubeadm as static Pods usually have mirror Pods in `kube-system`; however, a managed cluster may **not expose** them. Do not treat missing Pods in `kube-system` as proof the control plane is not running.
- If kube-proxy is deployed as a DaemonSet, inspect the DaemonSet's and actual Pods' image/args. Some environments use a kube-proxy replacement, so an absent DaemonSet is not always an error.

When managing an HA cluster, retrieve the version of **each API Server instance** from its dedicated endpoint or provider/installer status; hitting `/version` multiple times through the same LB does not guarantee you reached every backend. Also record the LB, etcd, and control plane topology to analyze the mixed-version phase.

### 4.2. Checking Versions from Images and Runtime

For Kubernetes components visible via the API:

```bash
kubectl get pod -n kube-system -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .spec.containers[*]}{.name}={.image}{" "}{end}{"\n"}{end}'

# If the cluster actually uses a DaemonSet named kube-proxy:
kubectl get daemonset kube-proxy -n kube-system \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}={.image}{"\n"}{end}'
```

Image tags are reference evidence, though digests or custom tags may be used. For exact verification, retrieve the build version from the process/container or cluster management tooling if available. This is especially important when some nodes have not yet rolled out.

### 4.3. Reading kubeadm Version in the Right Place

On a **self-managed kubeadm** node and with appropriate privileges:

```bash
kubeadm version
sudo kubeadm upgrade plan
```

`kubeadm upgrade plan` checks upgradeability, certain version/preflight requirements, and suggests target version options. This is a **planning** step and does not perform an upgrade. The kubeadm version running the command and the package/repository sources must match the intended minor release, otherwise the output may not reflect the desired upgrade path.

If you need to preview expected static Pod manifest changes, kubeadm provides `kubeadm upgrade diff`; read the help and version-specific documentation before using it. Do not run `kubeadm upgrade apply` on a managed cluster or a distribution whose control plane is not managed by kubeadm.

### 4.4. Recording the Minimum Inventory for Decision-Making

| Component | Current (example) | Target (example) | Verification Source | Issues to Check |
| --- | --- | --- | --- | --- |
| API Server A/B/C | 1.36.x / 1.36.x / 1.36.x | 1.37.x | Instance endpoint/provider | HA skew and failover capability. |
| Controller-manager/scheduler | 1.36.x | 1.37.x | Manifest/image/binary | API connectivity during the mixed-version window. |
| Kubelet node group 1 | 1.36.x | 1.37.x | NodeInfo/runtime | Drain, PDBs, and replacement capacity. |
| Kubelet node group 2 | 1.33.x | 1.37.x after intermediate steps | NodeInfo/runtime | **Upgrade through supported versions to reach at least 1.35** before upgrading API Server to 1.37. |
| Kube-proxy | 1.36.x | 1.37.x | DaemonSet/implementation | Constraints against both kubelet and API Server. |
| Operator kubectl | 1.36.x | 1.37.x or compatible version | `kubectl version` | Within ±1 of every API Server in use. |
| CNI/CSI/CoreDNS/Gateway controller | Per vendor | Certified release | Release notes/support matrix | CRD, API, data plane, and kernel/CRI compatibility. |

The numbers are an **illustrative scenario**, not observations from a real cluster. The official list must reflect all node pools, control plane instances, add-ons, and environments. On managed Kubernetes, actual patch/control plane versions may be published by the provider under a different structure.

## 5. Validating the Upgrade Path Before Starting

An upgrade path must answer:

1. **Starting point:** what minor/patch is the cluster on, is the cluster healthy, and are any components violating current policy?
2. **Target:** minor/patch supported by Kubernetes **and** the installer/provider, with available images/packages and add-on compatibility?
3. **Intermediate hops:** if advancing two minors, which `N → N+1 → N+2` steps are needed? Is any component already too old for the first hop?
4. **Order:** in what sequence must API Server, controller-manager/scheduler, kubelet, kube-proxy, add-ons, and node pools proceed?
5. **Maintenance conditions:** intact etcd quorum, API Server redundancy, PDBs and capacity, valid snapshots/backups, monitoring, and recovery procedure?
6. **Completion signals per stage:** API Ready, nodes Ready, workloads Available, serving endpoints, normal metrics/SLOs, and no versions outside policy.

### 5.1. Why Not Skip Minor Versions?

Suppose a cluster is on `1.35` and needs to reach `1.37`. With kubeadm and the `kube-apiserver` upgrade policy, the valid path is:

```text
1.35.latest-patch
      |
      v
1.36.latest-patch
      |
      v
1.37.latest-patch
```

At each hop, check components for version skew, API deprecations, and the corresponding upgrade documentation. Jumping straight from `1.35 → 1.37` by swapping image tags can push components outside compatibility windows and leaves you outside the supported upgrade scope.

If a managed service defines its own path (for instance requiring control plane upgrade to an intermediate version or updating add-ons first), the **provider's upgrade path** is an additional constraint. Do not apply package/kubeadm procedures verbatim to managed clusters.

### 5.2. "Control Plane First, Nodes Second" Has a Crucial Exception

The baseline order documented for kubeadm is:

1. Upgrade the first control plane node following the kubeadm procedure.
2. Upgrade additional control plane nodes one by one.
3. Upgrade worker nodes in groups respecting availability budgets.

However, the **pre-API-Server upgrade check** must ensure all kubelets/kube-proxies remain within the supported range **after the API Server advances a minor**, while also meeting **the documented upgrade-order prerequisites**. In the 1.36 → 1.37 example, Kubernetes requires kubelets to be at **1.35 or 1.36** before starting the API Server upgrade. Once the API Server is at 1.37, kubelet 1.34 still falls within *operational version skew*, but that does not alter the upgrade-path prerequisite. If nodes are too old, adjust their versions per installer rules within the current API Server's compatibility range, draining nodes before each kubelet minor upgrade.

**Example:** API Server is currently `1.36`, and one worker node's kubelet is `1.33`. That is a 3-minor difference and is valid under general skew limits. If you upgrade the API Server to `1.37` while kubelet remains `1.33`, the difference becomes 4 minors: **unsupported**. To satisfy the official prerequisite for going to 1.37, bring the kubelet through installer-supported versions to reach **1.35 or 1.36** while the API Server is still 1.36; drain and verify at each step. Only then upgrade the control plane per procedure.

This path is an example of a **pre-upgrade alignment step**, not license for ad-hoc kubelet upgrades. You must confirm the installer supports intermediate versions, package versions, kubeadm/kubelet compatibility, and node configuration.

## 6. Controlled Upgrade Sequencing

### 6.1. Preparation Phase

Before changing any component:

- Identify the cluster type: **self-managed kubeadm**, another distribution, or **managed**; determine what actually owns the control plane, etcd, node pools, and add-ons.
- Choose a supported target minor and appropriate patch; read **release notes**, breaking changes, removed APIs, and runtime/OS/container registry requirements.
- List API Server instances, kubelet/kube-proxy, controller-manager/scheduler, cloud-controller-manager, CNI/CSI/CoreDNS, metrics, cluster-autoscaler, ingress/Gateway controllers, CRDs, and admission webhooks.
- Compute skew currently and after **each phase**. If a hop pushes any node/agent out of bounds, stop to design a pre-alignment step.
- Verify control plane health, etcd/quorum, backups/snapshots, and recovery procedures. Backing up etcd does not replace backing up data in PVCs or application databases.
- Verify PDBs, Ready Pod counts, workload `maxUnavailable`, quotas, remaining capacity, and node affinity/taints/topology/PV zones for draining node groups.

Do not plan solely based on "the cluster looks green." For example, an API deprecation may not fail today, yet will break legacy manifests, webhooks, or controllers after the upgrade.

### 6.2. Control Plane and the Mixed-Version Window

In HA, upgrade API Server instances one by one using the management tool. At each milestone, verify the API Server is serving, the load balancer routes to healthy instances, etcd maintains quorum, and skew between API Servers **does not exceed one minor**. Only upgrade controller-manager/scheduler once all API Servers they may connect to satisfy skew requirements.

With kubeadm, control plane upgrade operations handle static Pod manifests, certificates, and certain add-ons via kubeadm phases. Do not use the logical diagram above to manually edit image tags on individual static Pods when the installer has its own workflow.

For **single-control-plane** clusters, every change can make the API temporarily unavailable. Schedule an appropriate downtime/unavailability window and prepare an out-of-band recovery path outside the API Server. In HA, do not mistake control plane replica count for guaranteed zero downtime: LB, etcd, certificates, and topology determine actual fault tolerance.

### 6.3. Worker Nodes and Kubelet

Once the control plane reaches the proper state:

1. Pick a canary node/pool first; observe workloads and add-ons on that node.
2. Check PodDisruptionBudgets, Ready replica counts, replacement capacity, and storage/scheduling constraints.
3. Cordon/drain per procedure, upgrade kubeadm/kubelet or node management tooling per guide, and restart kubelet if that step requires it.
4. Verify reported kubelet version, node `Ready`, CNI/CSI, kube-proxy, and workload serving health; uncordon only when the node is truly healthy.
5. Expand in batches small enough to stay within disruption budgets and recovery capacity.

`kubectl drain` primarily uses the Eviction API and can be blocked by PDBs. Do not bypass it with `--disable-eviction` or delete Pods directly just to keep an upgrade moving if doing so causes service outage. Kubelet patch/minor upgrades can also affect processes/Pods on the node, so verify operational conditions per runbook.

### 6.4. Kube-proxy, CNI, CSI, and Add-ons

Kube-proxy must satisfy skew with both the API Server and the kubelet on each node. CNI and CSI are separate software with their own version compatibility matrices and specific kernel/CRI/Kubernetes API requirements. Kubeadm can manage CoreDNS/kube-proxy according to config; on managed clusters, add-ons may have independent upgrade tracks or provider schedules.

Verify specifically:

| Component | Before Upgrade | After Upgrade |
| --- | --- | --- |
| CNI / NetworkPolicy | Does the release support target Kubernetes? What are dataplane/BPF/iptables requirements? | Pod-to-Pod, Service, DNS, NetworkPolicy, and egress work. |
| CSI / StorageClass | Does the driver support target APIs/sidecars, volume topology/attach? | PVC attach/mount works, StatefulSets serve, no stuck volumes. |
| CoreDNS | Compatible manifest/ConfigMap/plugins, enough Ready endpoints? | Internal DNS resolves accurately, CoreDNS not CrashLooping. |
| Metrics / Autoscaler | Metrics API, HPA/cluster autoscaler match target release? | HPA scales on metrics, node pools auto-scale when needed. |
| Ingress / Gateway | Compatible controller, CRDs, webhooks, and API versions? | Host/path/TLS and HTTPRoute/Gateway conditions healthy, requests reach backends. |
| Admission / Policy | Do webhooks handle new schemas/APIs, are certs/CAs still valid? | Does not block all creates/updates; admission decisions behave as expected. |

Specific add-on upgrade order must follow the vendor. Some add-ons must be upgraded **before** the control plane for compatibility; others **after**. This table is a technical checklist, not a substitute for release notes.

## 7. API Deprecation and Admission: Pre-Upgrade Checks

Binary version skew is only part of the picture. A manifest using a removed API will be rejected by the new API Server even when all binaries satisfy skew.

### 7.1. What Can Change Between Minors?

- Old API versions become deprecated and then stop being served; clients/manifests must migrate to supported API versions.
- CRD storage/served versions, conversion webhooks, schemas, and defaulting may require review.
- Admission webhooks may encounter new resource versions/fields or TLS/network errors during the upgrade window.
- Third-party controllers may rely on API behavior no longer guaranteed.
- Client components may need Kubernetes SDK library or RBAC updates for new API behavior.

Read the **Deprecated API Migration Guide** at `https://kubernetes.io/docs/reference/using-api/deprecation-guide/` and release notes for **every intermediate minor**, not just the final minor.

### 7.2. Useful Observation Commands

```bash
kubectl api-resources
kubectl get apiservices
kubectl get crd
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get --raw='/readyz?verbose'
```

The output above shows existing API extensions and admission hooks, **and does not automatically confirm** all API usage is safe. You also need API server metrics/audit logs, manifest/Helm/GitOps inventories, deprecated API warning analysis, controller/webhook version verification, and staging tests on the target version.

When testing the new release, check whether webhooks understand incoming versions and new fields; `matchPolicy: Equivalent` can help for some admission webhooks but will not fix conversion or application logic automatically. A critical webhook failing can break workload deployments; have a dedicated recovery path before upgrading.

## 8. Backups, Availability, and Recovery Plans

### 8.1. Minimum Prerequisites Before Upgrading

- Recorded **etcd/control plane** state or provider snapshot/backup mechanism matching real topology, plus a verified compatible restore procedure.
- Kubeadm/distribution config, PKI/certificates, manifests, add-on versions, and GitOps/IaC history needed for recovery.
- Backups of critical application data (databases, PVCs/volume snapshots), since Kubernetes state backup does not equal data backup.
- Halt criteria and rollback/roll-forward plans: API error rate, scheduling delay, Pod Ready, storage/network errors, SLOs.
- Wave/canary schedule, sufficient spare nodes, PDBs, quorum, and traffic-shifting mechanisms.

**Control plane rollback is not by default just reverting image tags.** Kubernetes API/etcd schemas may have changed; downgrading is not always a supported reverse path. Recovery plans must be confirmed by the installer/provider; in many cases fixing the issue and **rolling forward** per guidance is safer than ad-hoc version downgrades.

### 8.2. PDBs Do Not Protect Against All Disruptions

PDBs limit **voluntary evictions** going through the Eviction API, such as node drains. They do not prevent node power loss, control plane downtime, Pod crashes, volume failures, or controller changes not using the Eviction API. Beyond PDBs, you need enough replicas spread across nodes/zones, accurate readiness probes, Service endpoints, and graceful termination. A replacement Pod stuck Pending due to missing volumes or node capacity can still stall a drain even when skew is valid.

## 9. Safe Kubeadm Upgrade Verification Runbook

This section outlines a **skeleton** runbook for self-managed kubeadm clusters; it is not a universal automated script for every cluster. Substitute real versions/namespaces/nodes and follow the kubeadm guide for the **exact source and target minors**.

### Step 1: Establish Current State

```bash
kubectl version
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns='NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion'
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get --raw='/readyz?verbose'
```

Specifically verify each API Server in an HA cluster, kube-proxy on nodes, and etcd health; these cannot be fully inferred from `kubectl version` alone. Also identify the oldest node version, as that is often what must be handled first.

### Step 2: Select Upgrade Path and Run Preflight

On a **kubeadm control plane node**:

```bash
kubeadm version
sudo kubeadm upgrade plan
```

Inspect the output for viable targets, preflight errors, current version differences, and requirements. Verify the installer/package repository supports the target patch. Prepare release notes, API deprecations, and add-on compatibility tables.

Do not use `--force` or `--ignore-preflight-errors=all` as a shortcut past risks. If a preflight check fails, resolve the root cause first.

### Step 3: Build an Intermediate State Table

For a `1.36 → 1.37` target:

| Milestone | API Server | Controller/scheduler via LB | Node Kubelet | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| T0 | All 1.36 | 1.36 | 1.35–1.36 per upgrade prerequisite | API/nodes/etcd healthy, other checks pass. |
| T1 | Some 1.36, some 1.37 | 1.36 | Still 1.35–1.36 | API Server skew at most 1; all communicating components within skew. |
| T2 | All 1.37 | 1.36, then 1.37 per installer | 1.35–1.36 | Controller-manager/scheduler conditions met. |
| T3 | All 1.37 | 1.37 | Upgraded in waves to 1.37 | Nodes Ready, kube-proxy/add-ons compatible, workloads healthy. |

The range at T0 incorporates the **official prerequisite permitting T1**, which is tighter than pure skew limits. If any kubelets are at 1.34 or 1.33, add a dedicated prep step to upgrade them to at least 1.35 before upgrading the API Server to 1.37. In practice, upgrading control plane components may consist of installer-combined phases; the plan must accurately reflect how those phases are implemented.

### Step 4: Upgrade per Official Procedure and Observe Each Milestone

Actual mutating steps use version-specific kubeadm documentation, OS package tools, and approved node replacement procedures. No single hardcoded `kubeadm upgrade apply` command fits all clusters, as that step depends on version/packages, etcd topology, and control plane node count.

Before moving to the next node, verify API readiness, healthy LB backend counts, etcd quorum, controller activity, component logs, and system Pods. If the control plane has a single instance, plan for potential API unavailability windows. Do not manually edit static manifest files for a "quick version swap."

### Step 5: Upgrade Nodes in Waves and Verify Data/Traffic

For each node group: check PDBs, confirm workloads can be evicted, `cordon/drain`, upgrade the node per guide, verify kubelet/CNI/CSI/kube-proxy, and `uncordon` once the node is healthy. Keep sufficient nodes available for critical workloads. Monitor metrics, Service/Ingress/Gateway requests, PVC status, Pod restarts, and HPAs.

### Step 6: Close the Upgrade Window

```bash
kubectl get nodes -o wide
kubectl get pods -A
kubectl get deployments -A
kubectl get pdb -A
kubectl get apiservices
kubectl get --raw='/readyz?verbose'
```

Verify each component has actually reached the target version or **remains within an intentional supported range**, rather than merely checking `Ready`. Test applications, APIs, networking, storage, DNS, admission, autoscalers, and SLOs over a sufficiently long observation window; archive the final inventory, any incidents, and remaining follow-up items.

## 10. Managed Kubernetes: How Does It Differ from Kubeadm?

With managed clusters, the provider typically owns the control plane, upgrade schedule, and certain system components. Users can manage node pools, add-ons, and workloads, but cannot necessarily run `kubeadm` or access control plane nodes.

A typical verification workflow is:

1. Identify current control plane version and **target versions actually permitted by the provider**, considering region, tier, and lifecycle policy.
2. Cross-check the provider's **control plane ↔ node pool ↔ add-on** matrix: additional provider limits may be stricter than upstream Kubernetes policy.
3. Check API deprecation alerts, CNI/CSI plugins, admission webhooks, Ingress/Gateway, and test the new version in staging.
4. Prepare new node pools or wave upgrades per platform capabilities, accounting for PDBs/capacity and provider-supported rollback/recovery plans.
5. Execute the control plane upgrade via provider API/console; then update node pools/add-ons in the documented order and run end-to-end tests.

Features labeled "automatic upgrade" or "surge upgrade" do not guarantee zero application disruption. Understand how the provider replaces nodes, how many Pods may be evicted concurrently, PDB limits, and replacement Pod readiness times.

## 11. Real-World Scenarios

### Scenario A: Kubelet Still at 1.33 Before API Server Goes to 1.37

**Current state:** API Server 1.36, one worker kubelet 1.33, remaining nodes 1.36. The team wants to upgrade the API Server to 1.37.

**Analysis:** Kubelet 1.33 is valid with API Server 1.36 under the 3-minor skew limit, but once the API Server becomes 1.37, kubelet 1.33 would be 4 minors older. This is an invalid upgrade path.

**Action:** Following the installer and maintenance runbook, drain and upgrade the old node through supported intermediate minors to reach at least 1.35 before starting the API Server upgrade, matching the 1.36 → 1.37 prerequisite. Then re-verify the entire cluster, kube-proxy, and intermediate HA stages. Never assume "control plane always goes first" and bypass prerequisites.

### Scenario B: Mixed 1.36/1.37 HA, Controller-Manager Upgraded Early

**Current state:** Two API Servers are on 1.37, one is still 1.36. Controller-manager was upgraded to 1.37 and can connect via LB to all three.

**Analysis:** Controller-manager 1.37 can hit API Server 1.36; the component is **newer** than the API Server it talks to, outside supported skew. The system can behave erratically even though the newer API Servers look healthy.

**Action:** Return to the installer-supported sequence: keep controller-manager at 1.36 while any API Server 1.36 remains reachable, complete the API Server rollout, then upgrade controller-manager. Inspect LB targets and logs to verify actual behavior.

### Scenario C: Same Minor, Legacy Admission Webhook Causes Failures

**Current state:** API Server upgraded successfully, kubelets are Ready, but Deployment creation requests return webhook errors. Existing Pods continue running.

**Analysis:** Binary skew is not necessarily the culprit. A webhook/CRD may not support the new API representation, its CA may have expired, its service endpoint may be broken, or webhook logic may choke on new fields.

**Action:** Inspect the admission webhook config, image version, TLS, and logs; cross-check release notes, migration guides, staging tests, and `matchPolicy` settings if applicable. Do not bypass admission or relax policies in production without assessing impact.

### Scenario D: Managed Cluster Wants to Jump 1.35 → 1.37

**Current state:** Provider currently only offers the 1.35 → 1.36 upgrade option; node pools also run legacy add-ons.

**Analysis:** The provider UI shows the path it supports. Just because Kubernetes 1.37 has been released does not mean the current cluster/region/node pool can jump straight there.

**Action:** Plan the 1.35 → 1.36 hop, update required add-ons, verify, and only then select the next hop when the provider allows it. Do not attempt to swap images/control plane components outside the managed workflow.

### Scenario E: Kubectl and Multiple API Servers Out of Alignment

**Current state:** HA has 1.36 and 1.37 API Servers. The operator's laptop uses kubectl 1.38.

**Analysis:** Kubectl 1.38 is 1 minor away from 1.37, but 2 minors away from 1.36. If the LB can route to API Server 1.36, kubectl 1.38 is **not within the supported range for the mixed-version cluster**.

**Action:** Use kubectl 1.36 or 1.37 during the upgrade window, check client/server versions, and do not assume one successful request through an LB proves all endpoints are compatible.

## 12. Applied Exercises

### Exercise A: Computing the Intersection of Version Ranges

An HA cluster has API Server A = 1.37, B = 1.36. All kubelets, kube-proxies, and kubectl may hit both A and B; controller-managers also go through the LB.

1. Is kubelet 1.33 valid? Is kubelet 1.37 valid?
2. Which minor range is valid for kubelet?
3. Is controller-manager 1.37 valid?
4. Are kubectl 1.35 and 1.38 valid?

**Guidance answers:** (1) Kubelet 1.33 is four minors older than 1.37 so no; 1.37 is newer than API Server 1.36 so no. (2) Intersection range is 1.34–1.36. (3) No, because it could hit API Server 1.36. (4) 1.35 is 2 minors from 1.37; 1.38 is 2 minors from 1.36; neither is valid. Valid kubectl is 1.36 or 1.37.

### Exercise B: Fixing an Upgrade Plan

A team's initial plan:

```text
1. Upgrade all worker kubelets from 1.35 to 1.37.
2. Upgrade API Server from 1.35 to 1.37.
3. Upgrade controller-manager and scheduler to 1.37.
```

**Task:** Point out at least three issues and rewrite a valid sequence.

**Guidance answers:** Kubelet 1.37 cannot be newer than API Server 1.35; API Server cannot jump 1.35 → 1.37; the plan lacks add-on checks, backups, PDBs, and HA controls. Verify current 1.35 state, go 1.35 → 1.36 per installer, verify all components/health, then 1.36 → 1.37; at each hop align kubelet per current policy, run control plane/worker upgrades per runbook, and before each new minor verify no nodes remain too old.

### Exercise C: Node Upgrade Conditions When PDB Budget Is Exhausted

A Deployment has 4 desired replicas and PDB `minAvailable: 3`, yet currently only 3 Pods are Ready; a node holding one Ready Pod needs maintenance to upgrade kubelet.

**Task:** Can that node be drained immediately? Is valid version skew enough to ensure a safe upgrade?

**Guidance answers:** `disruptionsAllowed` will typically be 0 because healthy Pods are right at the threshold, so the Eviction API will reject it; check `kubectl describe pdb` and why the missing Pod is not Ready. Restore replica count/scheduling capacity before draining. Version skew only confirms version compatibility, not application availability.

### Exercise D: Building a Pre-Upgrade Checklist

A kubeadm cluster has a 1.36 control plane, 3 API Servers, heterogeneous worker pools, third-party CNI/CSI, kubeadm-managed certs, and an in-house admission webhook.

**Task:** Create a check checklist for `1.36 → 1.37`, covering inventory, version support, HA, API issues, data plane, intermediate states, and completion criteria.

**Guidance answers:** Verify each API Server and kubelet/kube-proxy version, `kubeadm upgrade plan`, version skew docs, release notes/API deprecation, CNI/CSI/webhook matrices, etcd quorum/backup/certs, PDB/capacity, wave/canary plan, mixed HA conditions, Pod/Service/PVC metrics, and applications. Every phase must have an observation step and halt/recovery criteria.

## 13. Go / No-Go Upgrade Decision Checklist

- [ ] Identify cluster type and owning tool: kubeadm, another distribution, or managed service.
- [ ] Record version/patch of **every** API Server, scheduler, controller-manager, kubelet, kube-proxy, kubectl, and critical add-on.
- [ ] Verify version skew policy for the current minor; in HA compute the **intersection of compatible ranges** across all reachable endpoints.
- [ ] Ensure no kubelet/kube-proxy becomes too old when API Server increments by one minor.
- [ ] Choose a non-minor-skipping path, valid patch branch, and installer/provider-supported workflow.
- [ ] Read release notes, API deprecations, and compatibility matrices for CNI, CSI, CoreDNS, autoscalers, Ingress/Gateway, and admission.
- [ ] Confirm backups/snapshots, etcd quorum, LB/API health, certificates, and supported recovery plans.
- [ ] Check PDBs, Ready Pod counts, capacity, topology, volumes, and wave drain/node upgrade schedule.
- [ ] Build an intermediate state table stating which versions run concurrently and phase-transition conditions.
- [ ] Observe API readiness, controller reconciliation, node Ready, kube-proxy/networking, storage/DNS, and business requests after every phase.
- [ ] Save the final inventory, compare against goals, and verify all remaining components are within supported ranges.

## 14. Official Reference Documentation

- [Kubernetes Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) — per-component compatibility limits, upgrade order, and exceptions.
- [Upgrading kubeadm clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/) — kubeadm cluster upgrade sequence and pre/post conditions.
- [kubeadm upgrade reference](https://kubernetes.io/docs/reference/setup-tools/kubeadm/kubeadm-upgrade/) — how to use `plan`, `diff`, `apply`, and `node`.
- [Deprecated API Migration Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/) — removed API versions and migration paths.

**Remember:** Checking version skew is not just comparing the start and end versions. You must check **every component, every API Server in HA, and every intermediate upgrade hop**. A safe path must also satisfy the installer/provider workflow, add-on and API compatibility, workload resilience during drains, and recovery plans if the control plane or nodes fail.
