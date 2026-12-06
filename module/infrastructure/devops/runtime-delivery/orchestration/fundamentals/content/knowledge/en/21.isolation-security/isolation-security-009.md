# Managing Patches for Nodes, Runtimes, and Orchestration Platforms

## Why Is Multi-Layered Patch Management Necessary?

A Kubernetes cluster comprises multiple software layers: the node operating system, kernel, container runtime, kubelet, kube-proxy or equivalent dataplane, control plane, cluster datastore, and add-ons such as CNI, CSI, CoreDNS, Ingress/Gateway controllers, device plugins, and observability tools. Each layer has different release cycles, patch sources, deployment mechanisms, and compatibility risks.

Updating an application image does not patch the node kernel. Updating the container runtime does not automatically upgrade kubelet. Upgrading the Kubernetes control plane does not guarantee your active CNI, CSI, or Ingress controller is compatible with the new version. Therefore, patch management requires inventory tracking, risk assessment, upgrade ordering, maintenance planning, and post-change verification.

In container orchestration environments, patches address security vulnerabilities, stability bugs, data issues, or compatibility defects. A node may require a reboot to load a new kernel; kubelet may require a restart; a managed control plane may be upgraded on a provider schedule; an add-on may require a separate upgrade. These changes can disrupt Pods or alter scheduling, networking, and storage behavior.

The process aims to minimize the window during which nodes or services run vulnerable versions while preserving service availability and data integrity throughout updates.

## Distinguishing Patches, Minor Upgrades, and Configuration Changes

Common change types:

| Change Type | Scope | Example | Key Controls |
|---|---|---|---|
| OS/package patch | Node OS and system libraries | Patching OpenSSL, glibc, systemd, or kernel packages | Reboots, driver compatibility, node images, maintenance windows |
| Kernel update | Running kernel on nodes | Fixing kernel or network module bugs | Reboot or supported live patching; verify modules and kernel-dependent workloads |
| Container runtime update | containerd, CRI-O, or platform-supported runtime | Patching runtime/CRI flaws | CRI compatibility, runtime config, snapshotter, registries, restart duration |
| Kubernetes patch release | Control plane/kubelet patch version | Security or bug fixes within the same minor release | Release notes, control plane/node order, add-on compatibility |
| Kubernetes minor upgrade | Upgrading minor version | Moving cluster to the next minor version | Version skew, deprecated/removed APIs, admission, and add-ons |
| Add-on update | CNI, CSI, CoreDNS, ingress, metrics, or device plugins | Upgrading CNI daemon or CSI controller | Compatibility matrix, rollout strategy, traffic/storage impact |
| Application image patch | App image and bundled libraries | Rebuilding with patched base image | SBOM, digest, regression tests, workload rollout |
| Configuration change | Security/operational parameters | Enabling policies, changing ciphers, or tuning kubelet | Configuration drift, restart requirements, config rollback |

Patches typically fix defects within a release branch; minor upgrades can change APIs, behaviors, or compatibility requirements. Do not apply identical procedures to every change type. Before acting, verify the exact component, current version, target version, and vendor guidance.

## Building a Cluster Inventory

Operations teams cannot patch what they do not know exists. An inventory should record:

- Cluster, environment, region/zone, control plane type (managed vs. self-managed), and owner.
- Kubernetes versions of API server, controller manager, scheduler, kubelet, and kube-proxy if used.
- Operating system, kernel, CPU architecture, node image, container runtime, and runtime version.
- Node pools, instance types, accelerators, local storage, taints, labels, and autoscaling configs.
- CNI, CSI drivers, CoreDNS, Ingress/Gateway controllers, metrics server, admission controllers, policy engines, and device plugins.
- Stateful workloads, PDBs, topology spreads, anti-affinity, local PVs, `hostPath`, and specialized workloads.
- Application image sources, registries, digests, SBOMs, and vulnerability scan results.
- Last patched date, end-of-support dates, maintenance windows, exceptions, and remediation deadlines.

Example initial inspection commands:

```bash
# Client and server versions
kubectl version

# Node versions, OS images, and kernels
kubectl get nodes -o wide
kubectl describe node <node-name>

# System Pods and add-ons in common namespaces
kubectl get pods -n kube-system -o wide

# System DaemonSets and Deployments
kubectl get daemonsets,deployments -n kube-system

# Node labels, taints, and capacity
kubectl get nodes --show-labels
kubectl describe node <node-name>
```

These commands provide part of the inventory. Container runtime and kernel versions can be read from node details or node/OS management tools. Never treat `kubectl version` as a complete inventory of all cluster components.

## Evaluating Vulnerabilities and Prioritizing Patches

Not all CVEs carry equal urgency. Combine vulnerability severity with real-world exploitability in your environment.

Factors to evaluate:

1. **Severity and CVSS:** published technical impact level.
2. **Exploitability:** are public exploits or active in-the-wild exploitation reported?
3. **Exposure:** is the component reachable from the Internet, tenant networks, untrusted Pods, or only management nodes?
4. **Privilege:** does exploitation require local access, root privileges, Pod creation rights, API access, or no authentication?
5. **Blast radius:** does it affect one container, one node, the entire cluster, the control plane, or multiple tenants?
6. **Data sensitivity:** can the component access Secrets, persistent data, credentials, or metadata services?
7. **Mitigation:** can exposure be temporarily reduced via `NetworkPolicy`, firewalls, admission policies, or disabling affected features?
8. **Patch availability:** has the vendor released a fix, updated node image, or mitigation guidance?

A high-CVSS CVE affecting only a disabled feature may carry a different priority than an actively exploited flaw on Internet-facing nodes. Conversely, do not delay patching solely due to a lack of public exploits if the component holds high privileges and broad blast radius.

Organizations should define patching SLAs based on risk and compliance obligations. Internal policies may mandate faster remediation for actively exploited flaws than low-likelihood bugs. Exact deadlines must be set by the organization; no single timeline fits every cluster.

### Distinguishing Node Patches from Application Image Patches

Patching a node's kernel does not update OpenSSL inside an application container image. Container images carry their own user-space packages. Likewise, rebuilding an application image does not patch the host kernel.

Complete patching typically involves two streams:

- **Host/platform patching:** updating OS, kernel, runtime, kubelet, control plane, and add-ons.
- **Workload image patching:** rebuilding images from patched base images, scanning SBOMs/CVEs, signing images per workflow, and rolling out Pods.

If images run for long periods without rebuilds, vulnerable packages persist even on patched hosts. If hosts remain unpatched, fresh container images still cannot fix kernel or runtime vulnerabilities.

## Clarifying Responsibilities for Managed vs. Self-Managed Kubernetes

In managed Kubernetes, providers typically manage portions of the control plane, yet customers remain responsible for node pools, workload images, add-ons, and security configurations. Exact boundaries vary by service and tier.

| Component | Managed Kubernetes | Self-Managed Kubernetes |
|---|---|---|
| API server/control plane | Provider usually operates and patches per service policy; customers choose versions/schedules if supported | Platform team handles installation, patching, HA, backups, and testing |
| etcd/datastore | Usually provider-managed; understand backup/restore policies and data responsibilities | Platform team manages topology, snapshots, encryption, restores, and upgrades |
| Worker node OS/kernel | Customers often choose node images and trigger updates; some services offer node auto-upgrades | Platform team builds node images, patches packages, reboots, and replaces nodes |
| Kubelet/runtime | Tied to node image or provider upgrade workflows | Platform team manages versions, CRI, and upgrade ordering |
| CNI/CSI/CoreDNS | Partly provider-managed or customer-installed add-ons | Platform team manages compatibility, patches, and rollouts |
| Application images | Development/platform teams responsible | Development/platform teams responsible |
| Policies and workload config | Customer largely responsible | Platform and application teams share responsibility |

Do not assume "managed" means every component patches itself automatically. Check service documentation, upgrade schedules, notification channels, and version control options.

## Upgrade Ordering and Version Compatibility

Kubernetes enforces version skew policies across components. Kubelet, kube-proxy, kubectl, and control plane components cannot be upgraded in arbitrary order. Specific rules change across releases and cluster types; consult the official version skew matrix for your target version before every upgrade.

A common operational rule is upgrading the control plane first per platform instructions, followed by nodes/kubelet in batches. On self-managed clusters built with `kubeadm`, separate steps govern control planes and workers; follow the exact guide for your version. On managed clusters, providers may orchestrate the control plane and require customers to upgrade node pools afterward.

Checkpoints to verify:

- Kubelet must not be newer than the API server per version skew rules.
- Control plane instances in HA clusters must remain within supported version skew during upgrades.
- `kube-proxy` or equivalent dataplanes must be compatible with the API server and CNI.
- CNI, CSI, CoreDNS, ingress, metrics server, admission webhooks, and operators must support the target Kubernetes version.
- Deprecated/beta APIs may be removed in minor upgrades; update manifests and controllers beforehand.
- Runtimes must satisfy CRI and kubelet/platform requirements.

Do not pick a target version merely because it is the newest release. Choose a supported version backed by your cluster provider and compatible with all add-ons and workloads.

## Preparing Before Patching the Control Plane

The control plane governs the entire cluster. Errors during upgrades can disrupt scheduling, reconciliation, API access, and administration. On self-managed clusters, prepare thoroughly:

- Verify HA health across API server, scheduler, controller manager, and etcd.
- Verify etcd cluster health, quorum, and zero capacity/latency alarms.
- Take an etcd snapshot per version guidance and verify backup accessibility.
- Check certificate expirations, encryption-at-rest config, and backup access rights.
- Read release notes, known issues, API deprecations, and supported upgrade paths.
- Confirm add-ons and admission webhooks support the target API versions.
- Prepare console/SSH/break-glass access and a control plane recovery plan.
- Schedule a maintenance window, notify application teams, and freeze unrelated changes.

An etcd snapshot is not a backup of application databases or persistent volumes. Back up business data and storage separately. Restoring etcd reverts control plane state to the snapshot timestamp; understand the impact on resources modified afterward.

With managed control planes, providers usually handle internal HA and backups, though customers still need to understand recovery policies, export cluster configs, back up application data, and validate add-ons/workloads.

## Patching Nodes via Drain-and-Replace Strategies

Nodes host multiple Pods and may hold active connections, local caches, or volumes. Never reboot all nodes simultaneously in a cluster serving live traffic. Divide nodes into batches or node pools, move workloads cleanly, patch or replace nodes, and verify.

Basic workflow:

1. Select one node or a small batch within a node pool with sufficient spare capacity.
2. Inspect Pods, PDBs, local storage, topology, volumes, and special workloads on the node.
3. Cordon the node to prevent the scheduler from placing new Pods there.
4. Drain via the Eviction API so controller-managed Pods reschedule elsewhere; normal eviction respects PDBs.
5. Patch OS/kernel/runtime/kubelet via supported node images or package workflows.
6. Reboot if needed to activate a new kernel/runtime, or provision new nodes from patched images and decommission old ones.
7. Verify the node is `Ready`, versions and add-ons match, and workloads and traffic are stable.
8. Uncordon the node if retaining it; if using immutable node replacement, remove the old node per platform workflow.
9. Proceed to the next batch only after metrics and PDBs return to healthy states.

### How `cordon` and `drain` Differ

- `kubectl cordon` marks a node `Unschedulable`, blocking new Pod scheduling while leaving existing Pods running.
- `kubectl drain` marks a node unschedulable and requests eviction of eligible Pods so workload controllers can recreate replacements elsewhere if capacity permits.
- `kubectl uncordon` makes the node eligible for scheduling again.

Example maintenance window commands:

```bash
# Inspect nodes and Pods before maintenance
kubectl get nodes -o wide
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>

# Check PDBs in relevant namespaces
kubectl get pdb -A

# Prevent scheduler from placing new Pods on the node
kubectl cordon <node-name>

# Evict Pods respecting PDBs
kubectl drain <node-name> --ignore-daemonsets

# After patching/rebooting and confirming node Ready
kubectl get node <node-name>
kubectl uncordon <node-name>
```

`--ignore-daemonsets` skips Pods managed by DaemonSets because DaemonSet controllers are responsible for running those Pods on nodes. Standard drains cannot permanently remove DaemonSet Pods.

Before draining, inspect Pods using `emptyDir`, local PVs, `hostPath`, or unmanaged standalone Pods. Some Pods cannot be replaced automatically. `--delete-emptydir-data` allows deleting `emptyDir` data during drain; use it only after confirming that data is disposable. Never default to `--force` or `--disable-eviction` to bypass unmanaged Pods or PDBs, as this can cause unplanned outages.

### PodDisruptionBudgets Do Not Guarantee Every Node Can Drain

PDBs limit voluntary disruptions via the Eviction API. If `disruptionsAllowed` is 0, `drain` will wait because no more Pods may be evicted. This is usually a safeguard protecting availability, not an error to bypass with force.

Before maintenance, check:

- Do PDB `minAvailable` or `maxUnavailable` settings match replica counts and topology?
- Can replacement Pods schedule onto remaining nodes?
- Do remaining nodes have sufficient CPU/memory/GPU and volume topology?
- Do stateful workloads require graceful decommissioning or failover beforehand?
- Do DaemonSets, local storage, or standalone Pods need special handling?

PDBs do not protect against sudden node crashes or power loss. Nor do they understand database quorum; stateful applications require their own membership/decommission procedures.

## Preferring Immutable Node Images and Node Replacement

Rather than patching packages manually on live nodes, many platforms use pre-built, pre-tested node images. When patches arrive, build a new image containing compatible OS/kernel/runtime/kubelet versions, test in staging, scale up a new node pool, and scale down the old pool in batches.

Benefits:

- New nodes are reproducible with minimal configuration drift.
- Images, package versions, and hardening can be verified prior to production rollout.
- Node pool rollbacks are far clearer than undoing multiple manual package edits.
- Proving which image version nodes run becomes straightforward.
- Can combine with surge capacity so workloads reschedule without shrinking replica counts excessively.

Node replacement does not solve everything automatically. Local data is lost when nodes terminate; volumes have zone topology; Pods have affinity/taints; GPU drivers and device plugins take time to initialize. Verify storage and stateful workloads before terminating old nodes.

## Patching Container Runtimes and Kubelet

The container runtime creates, runs, and manages containers via CRI. Kubelet communicates with the runtime to reconcile Pod desired state. Upgrading the runtime or kubelet can disrupt containers and affect image pulls, storage snapshotters, logging, cgroups, network namespaces, and lifecycle hooks.

Before updating:

- Verify the runtime/version is supported by your Kubernetes release and node provider.
- Check CRI sockets, registry mirror configs, certificates, sandbox images, and snapshotters.
- Verify cgroup drivers and cgroup v1/v2 settings per platform requirements.
- Check plugins/agents dependent on the runtime, such as security agents, logging, or GPU runtimes.
- Drain nodes if the upgrade requires restarting kubelet/runtime or rebooting.
- Verify kubelet and runtime return healthy, Pod sandboxes create cleanly, and image pulls and volume mounts work.

Do not upgrade `containerd` or `CRI-O` via ad-hoc package installs if your node image or Kubernetes service expects a specific version. Use vendor-supported upgrade mechanisms and record actual runtime versions.

## Patching CNI, CSI, and Cluster Add-Ons

Add-ons can impact the entire cluster even when running inside a single system namespace. CNI controls Pod connectivity and often runs agents on every node; CSI manages volume attach/mount; CoreDNS handles DNS; Ingress/Gateway controllers handle inbound traffic; device plugins advertise specialized hardware.

| Component | Impact Scope | Pre/Post-Update Checks |
|---|---|---|
| CNI | Pod networking, IPAM, routing, NetworkPolicy | Pod-to-Pod, Pod-to-Service, egress, policy enforcement, and node agents |
| CSI driver | Volume attach/detach, mount, snapshot, and resize | PVC/PV, attach latency, mounts, I/O, and restore tests |
| CoreDNS | DNS discovery for Services and external names | DNS queries, latency, cache, forwarding, and NXDOMAIN/SERVFAIL errors |
| kube-proxy/dataplane | Service virtual IPs and load balancing | ClusterIP, NodePort if used, endpoint updates, and connection behavior |
| Ingress/Gateway | Cluster ingress traffic | Routes, TLS, certificates, health checks, and load balancer targets |
| Metrics server | Resource metrics for HPA and `kubectl top` | Metrics API, HPA conditions, and CPU/memory stats |
| Admission/policy engine | Admitting or rejecting resources | Webhook availability, latency, fail-open/fail-closed policies, and audits |
| Device plugin | GPU/FPGA/accelerator resource discovery | Node allocatable, Pod scheduling, device health, and runtime integration |

Read add-on compatibility matrices and release notes before upgrading Kubernetes minor versions. A newer CNI may need kernel features or new CRDs; CSI drivers may change volume behavior; unavailable admission webhooks can block Pod creation or time out API requests.

For DaemonSet-based add-ons, rollouts proceed per node. Review `maxUnavailable`, readiness probes, and coexistence of old/new versions. Do not upgrade all add-ons simultaneously without mapping dependencies and required ordering.

## Updating Workload Images to Remediate CVEs

When scanners flag vulnerabilities in base images or application libraries, follow this remediation workflow:

1. Identify affected images and packages via SBOM/scanners.
2. Verify whether the package exists in the runtime image or only in build stages.
3. Select a patched base image or dependency from a trusted source.
4. Rebuild the image from controlled source and lockfiles.
5. Run unit/integration/security tests and verify runtime compatibility.
6. Rescan the image, record the SBOM, and sign the artifact per workflow.
7. Push the new image with an immutable tag or digest.
8. Roll out to canary/staging, then production following deployment strategies.
9. Verify Pods run the new image digest and scanners no longer flag the vulnerability.

Never patch packages inside running containers. Those edits vanish upon Pod recreation and produce irreproducible artifacts. Rebuild the image and deploy the new version.

## Rolling Out Patches in Rings

Applying patches in batches surfaces issues early before affecting the whole cluster. A reference strategy:

1. **Lab/dev:** validate image/node patches and add-ons in non-production environments.
2. **Staging:** run representative workloads and verify CNI/CSI, rollouts, drains, reboots, and recovery.
3. **Canary node pool:** update one node or a small low-blast-radius production group.
4. **Production batches:** expand updated node counts gradually once prior batches stabilize.
5. **Completion:** verify all nodes, workloads, SLIs, versions, and inventory.

Canaries should represent critical node types and workloads. If your cluster has GPU pools, storage-optimized pools, and general-purpose pools, validate each type separately because drivers, device plugins, local storage, and scheduling constraints differ.

### Surge and Spare Capacity

Node replacement requires capacity to run new nodes alongside old nodes. Without sufficient cluster quotas or regional cloud capacity, new node pools may fail to provision. Draining old nodes without replacement capacity leaves Pods Pending and degrades availability.

Account beforehand for:

- Pod CPU/memory/GPU requests and remaining allocatable capacity.
- PDBs and minimum required replicas.
- Pod anti-affinity and topology spread constraints limiting placement.
- PVC/PV zone affinity and detach/attach durations.
- Cloud quotas, CNI IP limits, and subnet IP exhaustion.
- Node boot times, image pulls, and application warm-up.

Do not rely solely on aggregate cluster CPU/memory; the scheduler must find individual nodes satisfying all requests, taints, affinities, and volume constraints.

## Sample Node Maintenance Plan

A node pool with six workers runs stateless APIs and several background workers. The goal is updating the OS/kernel and container runtime node by node while keeping at least five API replicas available and losing zero messages.

| Phase | Action | Continuation Gate |
|---|---|---|
| Preflight | Check versions, PDBs, replicas, capacity, queue lag, and backups | No active incidents; other nodes hold sufficient capacity |
| Canary | Cordon/drain one node, patch or replace node | New node Ready; API endpoints and queue workers healthy |
| Observe | Monitor SLIs, restarts, CNI/CSI, runtime, and app errors | Metrics stable over the defined observation window |
| Batch 2 | Update one additional node | PDB permits; Pods rescheduled and Ready |
| Remaining nodes | Continue per node or small batch | Every batch satisfies the canary gates |
| Verify | Check versions, node health, workloads, and inventory | Zero vulnerable nodes remaining within patch scope |

For stateful workloads, verify checkpoints/acks and data state before eviction. For databases, execute failover or member decommissioning per database documentation before draining nodes; PDBs do not replace that workflow.

## Post-Patch Verification

A successful package install or node image update does not prove the cluster works properly. Verify after each batch:

- Nodes are `Ready` with expected kubelet, OS image, and kernel versions running.
- Container runtime is healthy and Pod sandboxes create normally.
- CNI IP allocation, routing, and `NetworkPolicy` enforcement work.
- CSI attach/mount, volume read/write, and snapshots function.
- CoreDNS resolves Service and external names.
- Service endpoints and Ingress/Gateway routes operate properly.
- HPA, metrics server, scheduler, and admission webhooks report no errors.
- Workloads maintain Ready/Available replicas without abnormal restarts or prolonged Pending Pods.
- SLIs, error rates, latency, queue lag, database replication lag, and storage latency remain within thresholds.
- Scanners/inventory confirm patched versions and no remaining affected packages in scope.

Some kernel patches activate only after reboot. Verify the running kernel (`uname -r` on the node or equivalent telemetry) rather than checking installed package versions alone. For live kernel patching, confirm via tool and kernel support matrices that the exact CVE is patched; never assume every kernel update applies rebootlessly.

## Rollback and Recovery Plans

Rolling back node/platform patches differs from rolling back an application Deployment. With immutable node images, you can retain the old node pool and shift traffic/workloads back to a known-good image if supported by the platform. With in-place package updates, downgrading packages may be unsupported or unsafe; rebuilding nodes from a prior golden image is often safer.

Determine before patching:

- Can the old node pool be kept during the canary phase?
- Is the old node image still supported and free of critical vulnerabilities requiring immediate remediation?
- Are runtime/kubelet configurations version-controlled and reproducible?
- Are required data backups and etcd snapshots ready?
- Can nodes be restored or replaced without losing local data?
- If the control plane was upgraded, is downgrading allowed? Many Kubernetes upgrade paths do not support downgrades; check official policies.
- Can add-ons revert to an older version compatible with the current control plane?

Never assume control planes or etcd snapshots can be trivially downgraded after schema/state changes. Where downgrades are unsupported, prepare forward-fix or platform-guided restore procedures.

## Investigating Nodes or Workloads Failing to Recover After Patching

If a node fails to return `Ready`, isolate the failing layer before patching further nodes.

```bash
# Node conditions and overview
kubectl get nodes -o wide
kubectl describe node <node-name>

# Pods on the node and Pending Pods after drain
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pods -A --field-selector status.phase=Pending

# Recent cluster events
kubectl get events -A --sort-by=.metadata.creationTimestamp

# System DaemonSet status
kubectl get daemonsets -n kube-system
kubectl get pods -n kube-system -o wide

# PDBs and disruption allowance
kubectl get pdb -A
```

With node access, inspect kubelet, container runtime, systemd, kernel journal, CNI/CSI agent logs, and filesystem state. `kubectl describe node` often surfaces conditions like `MemoryPressure`, `DiskPressure`, `PIDPressure`, or `NetworkUnavailable`; events may reveal missing kubelet heartbeats, unresponsive runtimes, or resource exhaustion.

| Indicator | Likely Failing Layer | Next Checks |
|---|---|---|
| Node `NotReady` after reboot | kubelet, runtime, network, or OS boot | systemd/journal, CRI socket, kubelet config, and node conditions |
| Pod sandbox creation fails | container runtime or CNI | runtime logs, CNI daemon, IPAM, and CRI errors |
| Pod runs yet cannot reach Service | CNI, kube-proxy/dataplane, or `NetworkPolicy` | Pod IPs, routes, endpoints, policies, and node agents |
| PVC mount fails | CSI, topology, or attach limits | CSI controller/node plugins, PV events, and cloud volume state |
| DNS fails across multiple Pods | CoreDNS or network path | CoreDNS Pods/logs, Service endpoints, and DNS queries |
| Admission requests time out | webhook/policy engine | webhook endpoints, TLS certs, availability, and failure policy |
| GPU Pod Pending | device plugin, driver, or node pool | extended resource allocatable, plugin Pods, and driver logs |
| Pod cannot reschedule | capacity, PDB, affinity, or volume locality | scheduler events, node capacity, PDBs, and PV topology |

If errors occur during canary, halt subsequent batches. Preserve logs, events, image/package versions, and change timestamps; restore the node or add-on per runbook before proceeding.

## Protecting the Patch Supply Chain

Patches must come from trusted, verifiable sources. For both node images and application images:

- Use organization-approved package repositories/sources and registries.
- Verify signatures or provenance when supported by vendors.
- Pin versions or digests to prevent unexpected changes from mutable tags.
- Store SBOMs and scan results for deployed artifacts.
- Restrict build/publish rights and permissions to modify node images.
- Never embed secrets in image layers or build logs.
- Record artifact versions, node pools, clusters, rollout times, and approvers.
- Track end-of-life dates for OS, Kubernetes minors, runtimes, and add-ons.

Not every scanner alert requires bumping an upstream package version string. Distributions frequently backport security fixes without incrementing major/minor version strings; verify via distribution advisories and package metadata. Conversely, a newer package does not guarantee a CVE is fixed if build origins or patch sets are unclear.

## Managing Exceptions and Patch Deadlines

Occasionally, immediate patching is blocked because a vendor fix is unavailable, workloads are incompatible, or maintenance windows are not ready. Exceptions should record:

- Affected CVE/package/cluster/node pool.
- Technical reason and evidence of incompatibility.
- Current exposure and blast radius.
- Temporary compensating mitigations, such as network restrictions, disabling vulnerable APIs/features, or heightened monitoring.
- Accountable owner and approver.
- Exception expiration date and re-evaluation date.
- Plan to patch or replace components once fixes exist.

Exceptions must never become permanent states. Re-evaluate and close exceptions once patches arrive or conditions change.

## End-to-End Patch Management Process

1. **Inventory:** map clusters, nodes, OSes, kernels, runtimes, Kubernetes components, add-ons, and application images.
2. **Detect:** ingest vendor advisories, scanners, SBOMs, and security bulletins.
3. **Triage:** assess severity, exploitability, exposure, privileges, and blast radius.
4. **Plan:** select target versions, upgrade order, compatibility matrices, maintenance windows, capacity, and rollback/recovery.
5. **Prepare:** take required backups, verify PDBs, stateful workloads, node pools, quotas, images, and runbooks.
6. **Canary:** update a small group and monitor nodes, runtimes, add-ons, Pods, and SLIs.
7. **Roll forward in batches:** continue in batches as canaries pass gates; halt if errors exceed thresholds.
8. **Verify:** validate running versions, workload health, traffic, storage, networking, and scanner results.
9. **Record:** update inventory, patch status, exceptions, evidence, and completion dates.
10. **Review:** analyze incidents, improve automation, and update recurring patch schedules.

## Combined Scenario: Patching Kernel and Container Runtime for a Worker Pool

An eight-worker node pool runs APIs, background workers, and several Pods with PVCs. The OS vendor releases a kernel patch and container runtime patch addressing critical vulnerabilities. Nodes must reboot for the new kernel to take effect.

Rollout steps:

1. Identify the node pool, workloads, PDBs, local storage, volume topology, and remaining capacity.
2. Confirm the target runtime version is compatible with the running kubelet/Kubernetes release.
3. Verify CNI, CSI, security agents, and logging agents support the new node image.
4. Build the new node image and test in staging, including Pod networking, volume mounts, image pulls, and restarts.
5. Provision one canary node from the new image; wait until the node is `Ready` and device/network/storage agents are healthy.
6. Cordon and drain one old node; monitor Pod replacement, PDBs, request success, and queue lag.
7. Replace the old node with the patched node; verify both the running kernel and active runtime versions.
8. Once the canary is stable, continue node by node or in small batches. If Pods go Pending due to volume locality, resolve topology before draining the next node.
9. After replacing the entire pool, reconcile inventory and scanners to confirm the CVE is cleared in scope.
10. Record disruption duration, any errors, node image digests, and verification evidence.

If the new runtime prevents the CNI from creating sandboxes or breaks CSI mounts, halt the node pool rollout. Do not reboot remaining nodes. Keep the old node pool if safe and supported; otherwise, deploy a forward-fix following vendor compatibility guidance.

## Common Misconceptions

- **Patching nodes patches container images:** user-space packages inside images require separate rebuilds.
- **Managed clusters auto-patch everything:** node, add-on, and workload responsibilities vary by service.
- **Installing a kernel package means the new kernel is running:** many updates require reboots or live-patch verification.
- **`drain` safely moves every Pod automatically:** standalone Pods, local storage, PDBs, and volume topology can block or alter outcomes.
- **PDBs protect against node crashes:** PDBs primarily constrain voluntary evictions through the Eviction API.
- **Kubernetes can always be downgraded:** many upgrade paths do not support downgrades; check official upgrade paths.
- **CNI/CSI can upgrade independently without checks:** add-ons depend on Kubernetes version, kernel, CRDs, and runtimes.
- **Zero scanner alerts means the cluster is secure:** you must still inspect exposure, configurations, and flaws without signatures or scanner coverage.
- **A successful canary proves all node pools are safe:** GPU, storage, and network-specialized nodes carry distinct dependencies.

## Self-Check Questions

- How do OS patches, kernel updates, container runtime updates, and Kubernetes minor upgrades differ?
- Why must inventory cover CNI, CSI, CoreDNS, and device plugins as well?
- Beyond CVSS, how should exposure and exploitability inform CVE triage?
- How do control plane patching responsibilities differ between managed and self-managed Kubernetes?
- Why must version skew be checked before upgrading kubelet and the control plane?
- How do `cordon`, `drain`, and `uncordon` differ in effect?
- Which disruption types do PDBs protect against, and which do they not?
- Why do immutable node images reduce configuration drift?
- Which conditions must be verified before rebooting a node hosting PVCs/local storage?
- Why doesn't patching nodes replace rebuilding application images?
- If CNI or CSI fails after a canary update, what should happen before updating the next batch?
- What evidence confirms a patch took effect after a reboot?

Patch management for nodes, runtimes, and orchestration platforms is a continuous lifecycle of inventory, triage, preparation, batched rollouts, and verification. Cordon/drain keeps node maintenance controlled; immutable node images ensure reproducible configurations; compatibility matrices reduce version skew risk; and checking CNI, CSI, workloads, and SLIs confirms the cluster serves reliably after changes. Separating platform and application responsibilities allows each patch to ship with measurable impact and clear completion evidence.
