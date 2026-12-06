# Upgrading the Control Plane Then Node Groups by Tool or Provider

Upgrading Kubernetes means changing the **orchestration system maintaining desired state** for the entire cluster. It is not just the version numbers of `kube-apiserver` or `kubelet` that change: APIs used by manifests and controllers may have been removed, CNI/CSI/CoreDNS may require compatible releases, nodes may be drained, and Pods must be recreated or relocated within finite disruption budgets. Consequently, a safe upgrade workflow normally **upgrades the control plane first, then updates nodes or node groups according to the specific tool and provider**, with health gates after every stage.

This lesson belongs to the **Cluster Upgrades** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. Building on Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, learners will design and practice an upgrade procedure that **preserves availability, controls change, verifies live state, and maintains recovery paths**. The lesson explains general principles, illustrates with self-managed kubeadm, and distinguishes workflows on managed Kubernetes services.

## 1. Why Is the Control Plane Normally Upgraded Before Nodes?

The control plane comprises the API server, controller manager, scheduler, and etcd state store (or provider-managed backend). Nodes run kubelet, the container runtime, and agents for networking, storage, and monitoring. Kubernetes enforces a **version skew policy** across components; in standard upgrade paths, node kubelets **must not be newer than kube-apiserver**. Therefore, advancing nodes before the control plane supports that version can put the cluster into an unsupported state.

```mermaid
flowchart TD
    A[Inventory versions, APIs, and add-ons] --> B[Test on staging and prepare backups]
    B --> C[Upgrade control plane per tool or provider]
    C --> D{API, etcd, and controllers healthy?}
    D -->|No| E[Halt node upgrades, remediate or recover control plane]
    D -->|Yes| F[Upgrade add-ons per compatibility matrix]
    F --> G[Upgrade nodes or node pools sequentially]
    G --> H{Nodes Ready, Pods Available, SLOs met?}
    H -->|No| I[Halt next group, diagnose and recover]
    H -->|Yes| J{More node groups to upgrade?}
    J -->|Yes| G
    J -->|No| K[Sign off cluster and update runbook]
```

This is a **principled order**, not a rule that all add-ons always upgrade at the exact same moment. Some providers require upgrading CNI beforehand, some update CoreDNS/kube-proxy after the control plane, and CSI or admission webhooks may require compatibility before upgrading the API. Final sequencing must follow the **support matrix of the target version, cluster installer, and provider**.

### Version Upgrades and Config Changes Are Coupled

| Component Group | What Can Change on Upgrade? | Signals to Verify |
| --- | --- | --- |
| `kube-apiserver` | Supported APIs, admission, authentication, TLS/config versions | `/readyz`, request errors, deprecated/removed APIs |
| Controller manager and scheduler | Reconciliation, scheduling, and resource handling behavior | Deployment, Job, HPA, StatefulSet, scheduler events |
| etcd | Storage format/state, version compatibility, and quorum | Endpoint health, snapshots, quorum, disk latency |
| kubelet and container runtime | Pod creation, CRI, cgroups, and API interaction | Node Ready, Pod sandboxes, kubelet/runtime logs |
| CNI, kube-proxy, or Service dataplane alternative | Pod IPs, routing, NetworkPolicy, Service NAT/eBPF | Pod-to-Pod, Service, DNS, network agents |
| CoreDNS and CSI | Name resolution, volume attach/mount | DNS lookups, PVC bound, StatefulSet readiness |
| Webhooks, CRDs, operators, metrics | API compatibility, conversion, reconciliation | Admission errors, CRD conditions, operator logs |

**A successful upgrade objective** does not stop when `kubectl get nodes` displays the new version. The cluster must schedule Pods, serve traffic, handle storage, enforce network policies, and continue reconciling workloads without breaching agreed availability targets.

## 2. Choosing an Upgrade Path Matching Running Versions

Before acting, determine **current version, target version, cluster creation tool, and supported upgrade paths**. Kubeadm typically requires stepping sequentially through minor versions when spanning multiple minors; managed providers may restrict allowed steps and add prerequisites. A *patch* release and a minor step carry different risk scopes. Never skip multiple minor versions simply because a package manager can install a much newer binary.

```bash
# Collect information without modifying the cluster.
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion
kubectl get --raw=/version
```

`kubectl version` shows client/server versions when the API is reachable; output format varies slightly by kubectl version. `status.nodeInfo.kubeletVersion` may differ across nodes during an upgrade. Never infer control plane versions from one node or from your local `kubectl` version alone.

### Version Skew: What to Cross-Check

- Kubelet **must not be newer** than the kube-apiserver it connects to under supported policy. How many minors kubelet may be **older** has version-specific limits; do not assume a fixed range for every minor.
- In HA clusters, kube-apiserver instances may temporarily run different minor versions within supported limits, yet should not remain skewed long-term or have nodes upgraded arbitrarily beyond the matrix.
- `kube-controller-manager`, `kube-scheduler`, `kubectl`, `kube-proxy`, kubeadm, and add-ons have **distinct skew limits**. Check the [Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/) for the **exact source and target versions**.
- When an API is removed, manifests, Helm charts, CRDs/webhooks, or controllers calling old APIs can break **even when all binaries satisfy skew**. Fix APIs before upgrading the server.

Hypothetical example: a cluster is on minor `N` and wants to reach `N+2`. With kubeadm, plan two separate waves `N → N+1` and `N+1 → N+2`, upgrading the control plane, verifying, and upgrading nodes per rules in each wave. Do not assume `kubeadm upgrade apply v1.(N+2).x` is supported directly from `N`.

## 3. Preflight: Inventorying Workloads, APIs, and Disruption Risks

An upgrade plan needs a **verifiable baseline** and explicit halt criteria. Collect at minimum:

```bash
kubectl get nodes -L topology.kubernetes.io/zone
kubectl get namespaces
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pods -A -o wide
kubectl get pdb -A
kubectl get hpa -A
kubectl get pvc -A
kubectl get storageclass
kubectl get apiservices
kubectl get crds
kubectl get events -A --sort-by=.lastTimestamp
```

Not every operator holds cluster-wide read access; if `Forbidden` is returned, check RBAC and delegate to an authorized role rather than misinterpreting "no resources exist." Capture monitoring/incident baselines per policy, recording `Ready` Pods, `Available` replicas, application error rates, and node capacity.

| Area | Pre-Upgrade Questions | Preparation Actions |
| --- | --- | --- |
| Deprecated/removed APIs | Which API groups/versions are removed in target? Do Helm charts/operators call old APIs? | Check [API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/), API metrics/audit logs, and update manifests/controllers |
| Admission/webhooks | Do webhooks support the new version, or could timeouts/failurePolicy block Pod creation? | Test workloads in staging, verify CA bundles/serving certs and conversion webhooks |
| etcd and control plane | Does etcd have quorum/backups, valid certs, and enough HA nodes? | Verify per-member health, snapshots, and runbook restore capability |
| Add-ons | Are CNI, CSI, CoreDNS, kube-proxy/Service dataplane, metrics-server, ingress, and policy engines compatible? | Record current versions, compatibility matrices, and vendor-mandated upgrade order |
| Node capacity | When one node temporarily leaves, are CPU/memory requests, Pod IPs, and storage resources sufficient? | Provision spare capacity, check autoscalers/quotas and scheduling constraints |
| PDBs/replicas | Is `disruptionsAllowed` enough to drain each node? Are there single-replica or quorum workloads? | Adjust replicas safely and wait for Ready; coordinate StatefulSets/quorum |
| Data and networking | Can stateful Pods move volumes? Do NetworkPolicies/routing/DNS work on new nodes? | Test CSI/PVCs, topology/zones, sample services, and real traffic |
| GitOps/CI tooling | Will controllers overwrite changes or trigger post-upgrade hooks? | Pin chart/versions cleanly, pause conflicting syncs if needed, coordinate schedules |

### PDBs Are Not Zero-Downtime Guarantees

Standard `kubectl drain` uses the Eviction API and is constrained by PDBs. However, PDBs **cannot prevent** node crashes, kubelet pressure evictions, direct Pod `DELETE` calls, CNI outages, or readiness failures. Nor do PDBs create capacity so replacement Pods can schedule. Before each node wave, verify `disruptionsAllowed`, replica counts, Pod distribution across zones/nodes, and scheduler headroom.

A three-replica workload with all three Pods on the same node cannot survive turning off that node. Preserving service requires aligning replicas, topology spread/anti-affinity, readiness probes, PDBs, and spare capacity. Data-bearing workloads additionally require quorum/leaders, replication, and volume constraints.

### Testing Earlier on Staging or a Canary Cluster

Replicate target versions, APIs, and add-ons closely to test: Pod deploy/eviction, Service DNS, cross-node traffic, PVC mount/unmount, Ingress, NetworkPolicy, HPA, webhooks, and CI/CD pipelines. Measure step durations, drain retries, and recovery capability. Where feasible, test **one canary node** or a new node pool before rolling the full worker fleet to the target version.

## 4. Distinguishing kubeadm, Managed Kubernetes, and Infrastructure Tools

| Cluster Type | Who Upgrades the Control Plane? | Who Upgrades Worker Nodes? | Common Approach |
| --- | --- | --- | --- |
| **Self-managed via kubeadm** | Operations updates kubeadm and runs `kubeadm upgrade apply`/`upgrade node` on control planes | Operations upgrades kubeadm/kubelet/runtime per node | Upgrade control planes one by one, verify, drain each worker, upgrade/uncordon |
| **Managed control plane** (e.g., EKS/GKE/AKS) | Provider operates control plane components; users select/authorize target version | Managed node groups/pools, or operations if self-managing nodes | Use provider console/API/CLI, update add-ons per matrix, canary or roll node pools |
| **Clusters built with other tools** (e.g., Kubespray, specialized distros/operators) | Tool provides its own playbooks/controllers and backup/reconcile workflows | Per tool pipeline or node provider | Follow that tool's runbook; avoid mixing manual kubeadm commands if unsupported |

**Never use the same script for every cluster.** When a provider manages the control plane, operators usually cannot log into hosts to edit `/etc/kubernetes/manifests` or run kubeadm. Modifying kubelet/etcd directly inside managed node pools can also be overwritten by the provider or void support.

Likewise, upgrading via `kubeadm` does not automatically upgrade **workload images, CNI operators, CSI drivers, Ingress controllers, or auxiliary services** outside kubeadm's scope. Separate ownership per component while maintaining a unified verification schedule.

## 5. Reference Workflow: kubeadm Upgrades Control Plane First

This section applies to clusters **created and operated with kubeadm**. Commands are a **runbook skeleton**, not copy-paste scripts for direct production execution. Exact target versions, package managers, runtime setup, and local/external etcd architecture must match your OS and cluster release.

### Phase A — Safeguard Recoverability

1. Verify source/target versions, skew policy, kubeadm tooling on each control-plane node, and package repository requirements.
2. Inspect API `/readyz`, controllers/scheduler, logs, and **etcd quorum**. For external etcd, follow the external etcd cluster runbook.
3. Capture a **recoverable etcd snapshot**, static Pod manifests, kubeadm config, and required PKI data in access-controlled storage. Test restoring per runbook rather than treating file creation as sufficient.
4. Confirm certificates/CAs are not nearing expiration, disk space is ample, NTP is synced, and out-of-band node access works even if the API becomes unreachable.
5. Enforce stop criteria if the API, etcd, add-ons, or app baselines are already failing beforehand.

```bash
# Observe. Run kubeadm commands on a kubeadm-managed control-plane node.
sudo kubeadm version
sudo kubeadm upgrade plan

# Observe via API while reachable.
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl -n kube-system get pods -o wide
```

`kubeadm upgrade plan` reports upgradeability and supported target versions for the installed kubeadm version. Prior to upgrading, **upgrade the `kubeadm` binary per package manager instructions** to the version matching the upgrade hop. Never run `kubeadm upgrade apply` with an old binary expecting it to automatically download/install kubelet or container runtime versions.

### Phase B — First Control-Plane Node

For a verified target minor (`v1.X.Y`), the general workflow is:

```bash
# PSEUDOCODE: v1.X.Y is the approved target version.
# Prerequisite: install the right kubeadm version on this control-plane node.
sudo kubeadm upgrade plan
sudo kubeadm upgrade apply v1.X.Y

# After kubeadm completes and kubelet packages are updated per runbook,
# reload service config and restart kubelet if required by the procedure.
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

`kubeadm upgrade apply` on the first control-plane node updates kubeadm-managed configs/components and required static Pods. It can cause brief API interruptions; on single-control-plane clusters, schedule a **maintenance window**. Updating `kubelet`/`kubectl` packages uses the OS package manager, pinning supported versions at the exact step dictated by kubeadm docs; the snippet above does not perform package installation automatically.

**HA cluster note:** verify API backend health and etcd quorum after the first node rather than upgrading all control planes simultaneously. One API server behind a load balancer returning Ready does not prove every backend succeeded; verify the specific affected node via health and network endpoints directly. With stacked etcd, this is critical because losing multiple members together breaks quorum.

### Phase C — Remaining Control-Plane Nodes in an HA Cluster

On each subsequent control-plane node, update the matching **kubeadm binary**, run the join/secondary node upgrade (`kubeadm upgrade node`), update kubelet/kubectl per runbook, and restart kubelet cleanly.

```bash
# Only on additional control-plane nodes, after the previous node is healthy.
# Matching kubeadm version must be installed for the upgrade hop.
sudo kubeadm upgrade node

# After updating kubelet via package manager:
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

`kubeadm upgrade node` updates node-local configuration; it does not replace `kubeadm upgrade apply` on the first control-plane node. Sequencing among API server, controller/scheduler, and etcd is coordinated by kubeadm/current-version documentation. If application workloads run on control-plane nodes, handle drains/PDBs separately to limit disruption; control-plane static Pods are **not** migrated by drains like regular Deployments.

### Phase D — Verify Control Plane Before Touching Workers

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl -n kube-system get pods -o wide
kubectl get apiservices
kubectl get events -A --sort-by=.lastTimestamp
```

Inspect `kube-apiserver`, controller manager, scheduler, and etcd logs via admin channels; check etcd members/leader and response latencies. Execute a **safe read/write test in a test namespace** if permitted to confirm API and reconciliation loops. Advance to workers only after proving the control plane runs on the target version and key dependencies remain compatible.

## 6. Upgrading Worker Nodes or Node Groups Sequentially

Once the control plane is healthy, update workers **one node or one small group at a time**. Concurrency depends on PDBs, spare capacity, replica distribution, and SLO constraints; no single batch size is safe for all workloads.

### Single Self-Managed Worker Node Workflow

Suppose the node is named `worker-2`:

```bash
NODE=worker-2

# Preflight from an operator workstation with kubectl.
kubectl get node "$NODE" -o wide
kubectl get pods -A --field-selector spec.nodeName="$NODE" -o wide
kubectl get pdb -A

# Run only after impact review and verifying spare capacity exists.
kubectl drain "$NODE" --ignore-daemonsets --timeout=15m

# Next steps run ON the worker node after updating the kubeadm package.
# kubeadm upgrade node
# Update kubelet and kubectl via package manager without violating version skew.
# systemctl daemon-reload && systemctl restart kubelet

# After upgrading the node: check kubelet/Pods and re-enable scheduling once healthy.
kubectl get node "$NODE" -o wide
kubectl uncordon "$NODE"
kubectl get node "$NODE" -o wide
```

Lines starting with `#` are descriptive comments and **do not execute** when copied. On the worker node after updating kubeadm via the package manager per target instructions, the node config update is typically:

```bash
sudo kubeadm upgrade node

# After installing the matching kubelet version:
sudo systemctl daemon-reload
sudo systemctl restart kubelet
sudo systemctl status kubelet --no-pager
```

Do not `uncordon` on a fixed timer: confirm the node reports `Ready`, kubelet/runtime/CNI operate properly, no Pods fail due to runtime or network errors, and application state has recovered. Only then consider the next node. Node `Ready` status **does not guarantee** Service requests succeed; also verify Pod readiness, EndpointSlices, and workload SLOs.

### Why Can a Drain Stall?

| Symptom | Cause to Inspect | Remediation |
| --- | --- | --- |
| `Cannot evict pod as it would violate the pod's disruption budget` | PDB `disruptionsAllowed=0`, other Pods NotReady, or pending eviction | Inspect PDBs and Ready Pods, wait for controller recovery; do not blindly drop PDBs |
| Replacement Pod `Pending` | Insufficient CPU/memory requests, taint/affinity/topology limits, PVC attach failure | Add capacity or adjust constraints safely, wait for scheduler |
| Pod uses `emptyDir` | `drain` refuses to wipe local ephemeral data unless explicitly permitted | Classify data; consider `--delete-emptydir-data` only if loss is acceptable |
| Standalone Pod without controller | Eviction permanently deletes the Pod | Identify owner/runbook; do not abuse `--force` |
| DaemonSet remains on node | DaemonSets are not evicted like normal workloads | Understand DaemonSet semantics; use `--ignore-daemonsets` when appropriate |
| Pod stuck `Terminating` | PreStop/grace period, node/kubelet, volume detach, finalizers | Troubleshoot shutdown lifecycle and storage before force-deleting |

`--force` on `kubectl drain` does **not** bypass PDBs; `--disable-eviction` switches drain to deleting Pods directly and **skips PDB checks**. Such flags can empty a node quickly at the cost of downtime or data loss, so never use them to push past safeguards without root-cause analysis.

### Node Group and Canary Upgrades

With multiple node groups: pick a small group carrying low-risk workloads as a **canary**, upgrade one node or small batch, verify SLOs, and only then expand scope. For quorum StatefulSets, databases, or zone-pinned PVCs, order nodes based on replica placement, leader role, and replication health—not alphabetically by node name.

You can use **new node groups (blue/green)** instead of in-place upgrades: provision a pool on the supported target version, verify CNI/CSI and capacity, gradually cordon/drain the old pool, and decommission the old pool once all Pods and data are safe. Blue/green lets you fall back to the **old node configuration** if the new pool fails, though it does not revert an already-upgraded control plane.

## 7. Managed Kubernetes: Follow Provider Tools and Sequencing

In managed Kubernetes, the provider owns at least part of the control plane. Providers may automate API rollout, enforce upgrade windows, target versions, maintenance schedules, and skew rules, and offer node pool upgrade APIs. Therefore **never run `kubeadm upgrade apply` on a managed control plane**.

| Platform | What You Manage During Upgrades | Key Points to Note |
| --- | --- | --- |
| **Amazon EKS** | Upgrade cluster/control plane via EKS API/console/CLI; then check Amazon EKS add-ons and upgrade managed node groups or self-managed nodes | VPC CNI, CoreDNS, kube-proxy, and CSI drivers have independent lifecycles/compatibility; managed node groups follow rollout configs and update limits |
| **Google Kubernetes Engine (GKE)** | Choose release channel/version, monitor control plane and node pools across Standard/Autopilot; select supported pool upgrade strategy | Auto-upgrade, surge or blue/green, maintenance windows/exclusions, and add-on compatibility may be orchestrated by GKE |
| **Azure Kubernetes Service (AKS)** | Upgrade Kubernetes control plane/cluster via AKS CLI/API/portal; upgrade individual node pools and related components along supported paths | Node image upgrades, maintenance configs, max surge, Azure CNI/CSI, and independent pool upgrades must be checked per SKU/config |

This table is a **responsibility map**, not a claim that a provider upgrades control plane and workers immediately on a single click. Some platforms auto-upgrade control planes on schedule, some require user-initiated cluster upgrades, and some upgrade node pools in separate flows. Commands and features evolve by service release. Read docs for your **exact provider, cluster mode, release channel, and target version** on the day of execution.

### General Workflow for Managed Node Groups / Node Pools

1. Verify the control plane upgrade succeeded on the provider side with zero health, skew, or removed-API errors.
2. Check **provider-certified** add-on/driver versions, upgrading before or after in vendor-specified order, verifying DNS/Service/CSI.
3. Prepare canary node pool or surge capacity; confirm VM quotas, IP capacity, zones, OS/runtime images, and Pod disruption policies.
4. Upgrade node pools with concurrency suited to PDBs/SLOs or create a new pool and migrate gradually; monitor operation progress via provider API/console.
5. Check `kubectl get nodes`, Pods, PDBs, and application tests; start the next pool only after the current pool meets acceptance criteria.
6. Finally, review auto-upgrade settings, maintenance windows, and end-of-support dates for older versions to prevent surprise out-of-band changes.

Do not manually edit agents or kubelet packages on managed nodes when the provider expects node image/pool replacements; in-place edits may be overwritten automatically and cause managed-state drift.

## 8. Rules for Add-ons, CRDs, and API Compatibility

Many upgrade incidents originate **not** in the API server, but in add-ons or applications relying on legacy APIs:

| Compatibility Type | Example Issue | How to Verify |
| --- | --- | --- |
| Deprecated/removed APIs | Manifest still uses `policy/v1beta1` PDB or another API removed in target | Inventory GVKs, update manifests/Helm/operators, check deprecation guide and API request metrics |
| CRD conversion webhooks | API server cannot convert object versions or webhook service errors | Inspect `kubectl get crd -o yaml`, APIService/webhook health, and test custom resource access |
| Admission webhooks | Pod creation rejected or times out during upgrade | Check Mutating/ValidatingWebhookConfiguration, service endpoints, TLS CA bundles, and webhook logs |
| CNI/network policies | New Pods start without networking or cross-node traffic times out | Verify CNI agent Ready, Pod-to-Pod, ClusterIP, DNS, and live policy enforcement |
| CoreDNS | Pods are Ready yet Service names fail to resolve | Run DNS queries from test Pods, inspect CoreDNS deployment and logs |
| CSI/storage | PVCs stay Bound yet new Pods fail to mount volumes | Check CSI DaemonSet/controller, volume attachments, topology, and Events |
| Metrics/HPA/monitoring | HPAs report missing metrics, alerts/telemetry drop data | Check `kubectl get hpa -A`, metrics APIService, and dashboards |

Never migrate YAML to a new API version using text search-and-replace when the **schema or semantics** changed. Fields valid in older versions may have been dropped or behave differently. Run server-side dry-run **against a cluster with target-compatible APIs** and test in staging:

```bash
# Run only on manifests from a controlled deployment repository/plan.
kubectl apply --dry-run=server -f app-manifests/
kubectl diff -f app-manifests/
```

`--dry-run=server` against the **current** cluster does not guarantee the **target** version will accept the manifest. `kubectl diff` may return exit code `1` when differences exist; that is not necessarily an error. In GitOps systems, update the canonical source repo rather than making live edits that controllers will overwrite.

## 9. When to Halt the Upgrade and Troubleshoot

Never keep moving additional nodes to the new version after a checkpoint fails. Stopping early limits blast radius and preserves healthy nodes/versions for recovery.

| Post-Phase Symptom | Layer to Isolate | Initial Investigation |
| --- | --- | --- |
| API `/readyz` fails, kubectl unreachable | API server, etcd, certs, LB, or control-plane network | Use node/provider admin channel, inspect control-plane logs and etcd health; verify quorum before further edits |
| One HA control-plane node fails while others are healthy | Static Pods on that node, etcd member, cert, or LB health | Halt further upgrades, inspect failed backend and skew across control planes |
| New node `NotReady` | Kubelet, container runtime, CNI, certs, config | `kubectl describe node`, agent Pods, kubelet/runtime logs via admin channel |
| New Pod `Pending` | Capacity, taints/affinity, topology, PVC, quotas | `kubectl describe pod`, events, allocatable/requests, and CSI |
| Pod `Running` yet Service fails | CoreDNS, CNI, kube-proxy/eBPF, EndpointSlice, readiness, or app | Query DNS/Service/PodIP and read logs along the path |
| `kubectl drain` waits on PDB | Budget, other Pods NotReady, replicas/quorum | `kubectl get pdb -A`, `describe pdb`, readiness, scheduler, and capacity |
| CRD/webhook API calls fail | Removed API, incompatible conversion/admission webhook | Inspect APIService, webhook configuration, CRDs, and supported versions |
| StatefulSet fails to recover | CSI, PV topology, attach/detach, startup/quorum | Read PVC/PV/VolumeAttachment, Pod events, database state |
| HPA/metrics stop updating | Metrics API or version-dependent collector | Check metrics-server/APIService and monitoring pipeline |

A read-only command set to re-run at every checkpoint:

```bash
kubectl get --raw='/readyz?verbose'
kubectl get nodes -o wide
kubectl get pods -A -o wide
kubectl get deployments,statefulsets -A
kubectl get pdb -A
kubectl get events -A --sort-by=.lastTimestamp
```

If a node group fails, proceed to the next group only once the root cause is demonstrably fixed and SLOs have recovered. Never use `kubectl delete pod --force --grace-period=0` or `drain --disable-eviction` as a default accelerator: they bypass graceful shutdowns and PDB budgets, risking data corruption or outage.

## 10. Rollback, Recovery, and Limits of Downgrading

**Upgrading Kubernetes does not guarantee a safe direct downgrade path.** In particular, once control plane or etcd versions change, reinstalling old binaries on the same cluster can be unsupported due to schema, data, feature gate, and version skew changes. Recovery plans must be designed **before upgrading**, not invented mid-outage.

| Failing Layer | Recovery Plan to Prepare | Key Limits to Remember |
| --- | --- | --- |
| Workloads/manifests | Roll back compatibility-tested app/Helm/GitOps revision | APIs removed on the new version can block applying legacy rollback manifests |
| Managed or blue/green node pools | Keep old pool long enough to shift Pods back if skew allows; fix new pool separately | Old nodes cannot stay indefinitely once provider drops support; does not revert control plane |
| In-place workers | Halt rollout, fix kubelet/CRI/CNI per vendor runbook, or replace node with known-good image | Direct kubelet/node-image downgrades depend on provider support policy |
| kubeadm control plane | Recover from backups and version-specific cluster recovery procedure | Never assume `kubeadm upgrade` has an undo command; etcd/PKI restore drops post-snapshot changes |
| etcd/quorum | Snapshots/backups, rehearsed member/quorum recovery runbook | Restoring loses post-snapshot changes; mistakes can break quorum |

**Backups are insufficient unless restore has been tested.** Define RPO/RTO, owners, node/cluster/provider access, snapshot storage locations, and certificate/secret/trust recovery steps. On managed control planes, provider recovery options may forbid minor rollbacks; confirm explicit constraints upfront.

During an incident, preserve evidence of every component's version and change timestamps. Pause automated upgrade pipelines or conflicting GitOps syncs as needed through authorized workflows, avoiding split configuration sources.

## 11. Practice Scenarios for Both Cluster Types

### Scenario A — kubeadm with Three Control Planes and Six Workers

**Context:** An HA cluster with three control-plane nodes running stacked etcd and six workers hosting web apps and databases. Target is minor `N` to `N+1`. Web workloads have multiple replicas and PDBs; the database has quorum and zonal PVCs.

**Plan:**

1. Inventory deprecated APIs, version skew, add-on compatibility; back up etcd and verify restore. Inspect every etcd member/quorum, certificates, and application baselines.
2. Update kubeadm on the **first control plane**, run `upgrade apply` to target version, update kubelet per runbook; monitor API, etcd, and controllers.
3. Upgrade the remaining two control planes **one node at a time** with `kubeadm upgrade node` and kubelet packages; verify quorum and endpoint health after each node.
4. Upgrade CoreDNS/CNI/CSI and remaining components per verified compatibility matrix; test DNS, Services, and PVCs.
5. Select a canary worker, `drain`, upgrade kubeadm/kubelet/CRI per guide, verify Node Ready and workloads, `uncordon`. Repeat for other workers in small batches.
6. Before draining a database node, inspect leader/quorum and PVC/CSI, ensuring Pods move cleanly and data syncs before moving to the next node.

**If PDB blocks:** inspect `disruptionsAllowed` and locate unready Pods or replica shortages; add capacity or restore readiness rather than deleting Pods past the PDB. **If etcd loses quorum:** halt all node upgrades and execute etcd recovery first; never restart all members simultaneously.

### Scenario B — Managed Cluster with Three Node Pools

**Context:** A managed cluster has `web`, `batch`, and `stateful` node pools, each with distinct images/runtimes and Pod policies. The provider permits upgrading the control plane to the target minor while node pools remain temporarily on a supported older version.

**Plan:** Verify the control-plane operation succeeds, upgrade add-ons per vendor list, and spin up a target-version canary pool. Migrate multi-replica web workloads first while measuring error rates/latency. Next upgrade the batch pool around job checkpoints and runtime windows; finally upgrade the stateful pool respecting replication/PVCs/quorum and an appropriate maintenance window. Decommission old pools only after apps, storage, network policies, and autoscaling are verified.

**If new CNI fails on canary:** halt updates to remaining pools, consult provider/CNI support docs, and roll back or replace the canary pool; there is no basis to upgrade the full cluster. Reverting a node pool does not imply the control plane can downgrade to the previous version.

### Scenario C — Server Upgrades Yet Applications Cannot Create Pods

**Context:** Post-upgrade control plane stays Ready, yet deployment pipelines fail with `no matches for kind ... in version ...`, and a webhook returns `Failed calling webhook`.

**Analysis:** An API may have been removed, a controller/Helm chart may be incompatible, or a conversion/admission webhook may be broken. Such errors block Pod creation even while `kubectl get nodes` looks completely green.

**Action:** Halt further node upgrades, check the target version's API deprecation guide, update manifests/controllers/webhooks in declarative source repos, verify webhook CA/endpoints, and dry-run on target staging. Proceed only once deploy and reconciliation flows are confirmed.

## 12. Post-Cluster-Upgrade Sign-Off Checklist

An upgrade is complete only when **control plane, nodes, add-ons, and applications** all meet defined criteria:

1. Control plane and all node pools/nodes fall within supported version skew; no unintended `NotReady` or `SchedulingDisabled` nodes remain.
2. API `/readyz`, HA API server backends, scheduler/controller manager, and etcd are healthy; zero certificate, removed-API, or quorum errors.
3. CNI/Service dataplane, CoreDNS, CSI, metrics, ingress, admission webhooks, operators, and CRDs match the chosen compatibility matrix and pass live tests.
4. Deployments/StatefulSets meet Ready/Available Pod targets, PDBs recover, and HPA/scaling and scheduling operate normally.
5. Pod-to-Pod, cross-node, Service DNS, NetworkPolicy, ingress/egress traffic, and PVC mount/read/write work properly.
6. Error rates, latency, throughput, business transactions, and monitoring metrics match or beat pre-upgrade baselines over a meaningful observation window.
7. CI/CD pipelines, Helm/GitOps, backups, logs/audits, RBAC permissions, and routine ops tasks re-tested.
8. Final versions, per-stage timings, updated rollback/recovery plans, test results, and follow-up items recorded in runbooks.

### Common Conceptual Errors

- **"New nodes can upgrade first because kubelet is compatible."** Skew rules prohibit kubelet from being newer than the API server in standard upgrade paths; check before changing any node.
- **"`kubeadm upgrade apply` upgrades everything."** It does not install worker kubelet packages or manage external CNI/CSI/Ingress or provider add-ons.
- **"Healthy control plane means the upgrade is done."** Workloads can still break on DNS, webhooks, storage, or removed APIs even when `/readyz` succeeds.
- **"With a PDB, draining all nodes in parallel is safe."** A PDB is a limiting budget; parallel drains can stall or reduce availability if other Pods fail.
- **"Every upgrade must upgrade all nodes at once."** Canary/per-pool upgrades bound blast radius and preserve healthy capacity.
- **"If something breaks, just downgrade kube-apiserver."** Control plane/etcd downgrades may be unsupported; maintain rehearsed recovery, snapshots, and backups.
- **"Managed clusters must run kubeadm commands."** The provider controls the control plane; use provider API/CLI/console workflows and docs.

### Self-Check Questions

1. Why is the standard upgrade sequence control plane first then worker nodes, and how does version skew apply?
2. Beyond Kubernetes versions, which add-ons or APIs must be inventoried before starting?
3. In kubeadm HA, what are the distinct roles of `kubeadm upgrade apply` and `kubeadm upgrade node`?
4. When `kubectl drain` is blocked by a PDB during worker upgrades, what evidence should you inspect and which flags should you avoid?
5. How do managed node pools and self-managed workers differ in upgrade tooling and rollback options?
6. Why can a new node pool on the target version report `Ready` while applications still fail post-upgrade?
7. Why can't you assume downgrading the control plane or etcd is the default rollback path?
8. Which sign-off criteria prove a cluster upgraded successfully from a user's perspective?

### Official Reference Documentation

- [Kubernetes — Upgrading kubeadm clusters](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/): sequence and procedures for upgrading kubeadm-managed control planes and workers.
- [Kubernetes — Version Skew Policy](https://kubernetes.io/releases/version-skew-policy/): per-component compatibility limits by version.
- [Kubernetes — Upgrade a Cluster](https://kubernetes.io/docs/tasks/administer-cluster/cluster-upgrade/): general cluster upgrade principles and different tooling.
- [Kubernetes — API Deprecation Guide](https://kubernetes.io/docs/reference/using-api/deprecation-guide/): APIs altered or removed across minor versions.
- [Kubernetes — Safely Drain a Node](https://kubernetes.io/docs/tasks/administer-cluster/safely-drain-node/): cordon, Eviction API, PDBs, and Pod eviction notes.
- [Amazon EKS — Update a cluster](https://docs.aws.amazon.com/eks/latest/userguide/update-cluster.html): control plane procedure and EKS component upgrade requirements.
- [Google Kubernetes Engine — Upgrading a cluster](https://cloud.google.com/kubernetes-engine/docs/how-to/upgrading-a-cluster): release channels, control plane, and node pools.
- [Azure Kubernetes Service — Upgrade an AKS cluster](https://learn.microsoft.com/en-us/azure/aks/upgrade-aks-cluster): control plane and node pool upgrades in AKS.
