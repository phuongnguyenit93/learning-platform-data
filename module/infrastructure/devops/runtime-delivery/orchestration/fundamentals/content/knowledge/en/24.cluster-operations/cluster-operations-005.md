# Upgrading Platform, Runtime, and Add-on Components Using a Compatibility Matrix

## Why Is a Compatibility Matrix Needed Before Upgrading?

A Kubernetes cluster is not a single piece of software. A cluster consists of the control plane, kubelet on nodes, container runtime, network dataplane, storage drivers, and many add-ons such as CoreDNS, metrics server, Ingress/Gateway controllers, admission webhooks, policy engines, operators, and device plugins. These components communicate over the Kubernetes API, CRI, CNI, CSI, CRDs, webhooks, and dedicated protocols.

Consequently, upgrading one component can alter the requirements of other components. A new Kubernetes release may remove deprecated APIs; a new CNI may require kernel features or a minimum Kubernetes version; a CSI driver may need compatible snapshot CRDs; an operator may only support a specific range of Kubernetes versions; and a container runtime may need a CRI version or cgroup behavior compatible with kubelet.

A **compatibility matrix** documents version combinations supported by vendors or projects, upgrade prerequisites, and dependency ordering among components. The matrix helps answer three questions before making changes:

- Is the target version supported alongside the current versions of all related components?
- Does one component need to be upgraded before or after another to preserve compatibility during the transition?
- If a step fails, can that component be rolled back, or must it be forward-fixed because state/APIs/data have already changed?

Do not upgrade Kubernetes, runtimes, and add-ons simply because each individual version is newer. What matters is that their combination is supported across the entire upgrade path, including while the cluster temporarily runs mixed versions.

## Distinguishing Version Layers

Before building the matrix, identify the exact components and their version fields.

| Layer | Common Components | Versions to Record |
|---|---|---|
| Control plane | kube-apiserver, kube-controller-manager, kube-scheduler, etcd | Kubernetes minor/patch; etcd version per platform management |
| Node agent | kubelet, kube-proxy, or dataplane agent | Kubernetes version and corresponding component versions |
| Container runtime | containerd, CRI-O, or platform-supported runtime | Runtime version, CRI support, snapshotter, and cgroup config |
| Operating system | Linux distribution, node image, kernel | OS release, image ID, kernel version, architecture |
| Networking | CNI plugin, IPAM, eBPF dataplane, kube-proxy replacement | Plugin version, CRD/API version, kernel requirement, and Kubernetes support range |
| Storage | CSI controller/node plugin, external provisioner, snapshotter | Driver version, sidecar versions, CSI compatibility, and CRD version |
| Cluster add-ons | CoreDNS, metrics server, Ingress/Gateway, autoscaler | Chart/image version and Kubernetes compatibility range |
| Extensibility | CRDs, operators, admission/conversion webhooks, policy engines | CRD served/storage versions, controller version, and webhook API support |
| Workload | Application images, service mesh, monitoring/security agents | Image digest, SDK/agent version, API usage, and runtime requirements |

A single component may consist of multiple containers or sidecars with independent versions. For instance, a CSI driver typically pairs with `external-provisioner`, `external-attacher`, `external-resizer`, and a node registrar. Recording only the main driver version is insufficient if sidecars have their own compatibility ranges.

## Data Sources for the Compatibility Matrix

The matrix must rely on authoritative documentation for the exact versions and providers in use. Sources to cross-check typically include:

- Kubernetes release notes, version skew policy, and upgrade guides for the target version.
- Upgrade documentation from the managed Kubernetes provider or Kubernetes distribution.
- Compatibility matrices for CNI, CSI, runtime, Ingress/Gateway, service mesh, and operators.
- CRD/controller release notes, API deprecation guides, and schema migration docs.
- OS/node image release notes, kernel requirements, and lists of supported runtimes/drivers.
- Cloud provider docs for node pools, load balancers, volumes, accelerators, and quotas.
- Backup/restore guides for etcd, databases, persistent storage, and data systems.

Do not pull information from a roughly similar version's documentation and apply it to another version. Compatibility ranges can shift between patch/minor releases; an add-on may support Kubernetes `N` without yet supporting `N+1`, or require upgrading CRDs before the controller.

When documentation does not clearly state a version combination, mark it as "unverified" in the matrix and test it in a representative environment. Never infer that two versions are compatible merely because both start up successfully.

## Structure of a Compatibility Matrix

A useful matrix should record current versions, target versions, and status across each upgrade stage.

| Component | Current Version | Target Version | Compatibility Conditions | Ordering/Notes |
|---|---|---|---|---|
| Kubernetes control plane | `1.x` | `1.y` | Platform-supported upgrade path; deprecated APIs addressed | Upgrade per provider/kubeadm guide |
| kubelet | `1.x` | `1.y` | Complies with version skew relative to API server | Upgrade nodes afterward or per provider flow |
| kube-proxy | `1.x` | `1.y` | Compatible with control plane; or replaced by supported dataplane | Per node pool/add-on policy |
| container runtime | `vX` | `vY` | CRI, cgroup, snapshotter, and OS compatible | Usually tied to node image |
| CNI | `vA` | `vB` | Supports target Kubernetes, kernel, and matching CRDs | Follow CNI vendor ordering |
| CSI | `vC` | `vD` | Supports Kubernetes/CSI sidecars and storage backend | Verify volume operations and snapshots |
| CoreDNS | `vE` | `vF` | Deployment/config/plugins compatible | May be provider-managed |
| Metrics server | `vG` | `vH` | Supports target Kubernetes API/resource metrics | Verify HPA and `kubectl top` |
| Ingress/Gateway | `vI` | `vJ` | API versions, CRDs, webhooks, and controller compatible | May require migrating Ingress/Gateway API |
| Operator/CRD | `vK` | `vL` | Served/storage versions and conversion webhook compatible | Usually upgrade CRDs per release guide |

Versions `1.x`, `vA`, etc. are placeholders, not version recommendations. A real matrix should include columns for `source`, `verified date`, `owner`, `risk`, `test evidence`, `rollback path`, and `approval` so others can audit decisions.

### Version Matrix Alone Is Not Enough: You Need a Dependency Graph

The matrix indicates whether each combination is supported. The dependency graph dictates the execution order. For example:

```mermaid
flowchart TD
    A[Check deprecated APIs and CRDs] --> B[Backup and preflight]
    B --> C[Upgrade control plane along upgrade path]
    C --> D[Check CNI/CSI and admission compatibility]
    D --> E[Upgrade node image: OS, kernel, runtime, kubelet]
    E --> F[Upgrade node pools in batches]
    F --> G[Upgrade/finalize add-ons per vendor sequence]
    G --> H[Test workloads, network, storage, and autoscaling]
    H --> I[Close upgrade and update inventory]
```

This is a high-level flow to illustrate dependencies, not a mandatory sequence for every distribution. Some vendors require upgrading CNI or CRDs before the control plane; some managed services manage add-ons alongside the control plane; some runtime updates occur only when node pools are replaced. The actual order must come from your platform's compatibility matrix and upgrade guide.

## Kubernetes Version Skew and Upgrade Paths

Kubernetes permits certain components to run at skewed versions within published limits. This policy enables step-by-step cluster upgrades without switching every node's version simultaneously. However, version skew is not a license to ignore upgrade order.

Rules to verify in the target release's version skew documentation:

- Kubelet must not be newer than `kube-apiserver`; older kubelet versions are permitted only within the supported minor version skew window.
- `kube-proxy` must comply with its corresponding skew limits; if `kube-proxy` is not used, check the replacement dataplane.
- `kubectl` is supported within a specific minor skew window relative to the API server; pipelines and operational tools need matching versions too.
- Control plane components have specific rules in HA clusters; do not arbitrarily upgrade individual instances in random order.
- Nodes should not be left on older versions too long, or they may fall outside the supported skew window.

Allowed minor version skew limits can change across releases. Before each upgrade, check the official policy for both the current and target versions, then document allowed version skew stages in the plan.

### Upgrade One Minor Version at a Time or Skip Multiple Minors?

Many platforms require upgrading sequentially one minor version at a time; some managed services offer dedicated supported upgrade paths. Do not assume you can jump straight from an old minor version to any newer minor version. Verify upgrade paths, mandatory intermediate versions, control plane prerequisites, and node version limits.

If multiple minor versions must be traversed, each hop needs its own preflight, API audit, add-on compatibility check, and verification. A cluster might be in a valid intermediate state after the first hop yet become incompatible with an add-on on the next hop if the plan does not account for it upfront.

## API Deprecations and CRDs Before Upgrading Kubernetes

A common reason a control plane upgrade succeeds while workloads/controllers fail is removed APIs. Kubernetes typically marks old APIs as deprecated before removing them in a later minor release. Manifests, Helm charts, operators, or webhooks still calling removed APIs may be rejected after the upgrade.

Before upgrading:

1. List API groups/versions currently served by the cluster.
2. Find manifests, Helm charts, Kustomize overlays, and controllers using deprecated APIs.
3. Check API server metrics/audits to see which clients still call old APIs.
4. Upgrade charts/operators/controllers to versions supporting the new APIs.
5. Migrate manifests to still-supported `apiVersion` values.
6. Verify webhooks and CRD conversions before upgrading the control plane.

Basic inspection commands:

```bash
# List served API resources and versions
kubectl api-resources -o wide

# List APIServices (API aggregation)
kubectl get apiservices

# View CRDs and declared versions
kubectl get crd
kubectl get crd <crd-name> -o yaml

# Check running controllers and webhooks
kubectl get deployments,daemonsets -A
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations
```

These commands do not automatically detect every client still calling deprecated APIs. Check the `apiserver_requested_deprecated_apis` metric and audit logs if auditing is enabled. Some manifest analysis tools can scan files pre-deployment; cross-check their findings against the target Kubernetes version.

### CRDs and Conversion Webhooks

A Custom Resource Definition can declare multiple versions, with one version marked `storage: true` and one or more versions `served: true`. When upgrading an operator, the new controller may require a new CRD schema or a conversion webhook to convert objects between versions.

Wrong ordering can prevent the API server from reading/writing custom resources or prevent the new controller from understanding old data. Before upgrading:

- Identify which CRDs are managed by operators/add-ons.
- Read the operator's CRD and conversion webhook upgrade instructions.
- Back up necessary custom resources and verify restore capability.
- Ensure webhook services, certificates, and endpoints stay operational during transitions.
- Check `served`, `storage`, and `status.storedVersions` per the project's guide.
- Perform storage version migration if needed; changing `storage: true` does not automatically convert all stored objects to the new version.
- Remove old versions from `served`/schema only after objects are migrated and old clients no longer use them.

Do not delete CRDs to "clean up" an upgrade without verifying impact. Deleting a CRD can wipe out all custom resources of that CRD and cause operator state loss.

## Compatibility Matrix for Container Runtime and Node Images

Kubelet communicates with the container runtime via the Container Runtime Interface (CRI). The runtime also depends on the OS, kernel, cgroups, filesystems, snapshotters, registry authentication, and network/storage configuration.

When building the runtime matrix, record:

- Kubernetes/kubelet version and required CRI API.
- Runtime name/version and CRI plugin/socket.
- OS distribution, kernel version, and cgroup mode/driver.
- Snapshotter, filesystem, and registry mirror/auth configuration.
- CNI, CSI node plugin, security agents, logging agents, and GPU runtimes depending on the runtime.
- Requirements to restart the runtime/kubelet or reboot the node.
- Node image version and rollback/node replacement approach.

Example conditions to verify:

| Condition | Compatibility Question |
|---|---|
| CRI | Does the runtime implement the CRI version required by the target kubelet? |
| Cgroup | Do kubelet and the runtime use a cgroup driver/mode compatible with the OS? |
| Kernel | Do CNI/eBPF, overlay filesystems, seccomp, and workloads require specific kernel features? |
| Snapshotter | Do image pulls, unpacking, and container filesystems work with the new snapshotter? |
| Registry | Are credential providers, mirrors, certificates, and image formats compatible? |
| Device runtime | Does NVIDIA Container Toolkit or runtime hook support the new runtime? |
| Node agent | Are security/logging/monitoring agents compatible with the new kernel and runtime? |

Do not upgrade the runtime independently by manually installing packages on production nodes if the platform manages node images. Use node images or supported upgrade workflows to keep the runtime, kubelet, and OS in a verified combination.

## Compatibility Matrix for CNI and Network Dataplane

CNI assigns IPs and provides connectivity for Pods; some solutions also replace `kube-proxy` with eBPF or provide NetworkPolicy, encryption, cross-cluster routing, and observability. Compatibility depends on the Kubernetes API, kernel, iptables/nftables, eBPF features, routing mode, and cloud configuration.

Before upgrading CNI, verify:

- Supported Kubernetes versions and upgrade paths from the current CNI.
- Kernel version/config and required modules or BPF features.
- IPAM mode, Pod CIDR, routing mode, MTU, and IP/subnet limits.
- Compatibility with `kube-proxy` or `kube-proxy` replacement mode.
- CRD and operator/controller versions.
- NetworkPolicy semantics, encryption, service mesh, and observability integration.
- Upgrade order across control plane, CRDs, operator, and node agents per vendor guide.
- Rollback feasibility when some nodes run the new agent and others run the old agent.

For DaemonSet-based CNI, a rollout updates the agent per node. During transition, know whether two versions can coexist and whether the new agent is compatible with dataplane state created by the old agent. Do not assume default `RollingUpdate` is always safe for every CNI.

After upgrading, test Pod-to-Pod, Pod-to-Service, egress, DNS, NetworkPolicy, IP allocation, node-to-node routing, and packet loss. A `Running` Pod does not prove the network dataplane is functioning.

## Compatibility Matrix for CSI and Storage Add-ons

A CSI driver typically includes a controller plugin and node plugin, plus sidecars such as `external-provisioner`, `external-attacher`, `external-resizer`, and snapshotter. Sidecars have their own compatibility matrices against Kubernetes/CSI specs and drivers.

Before upgrading CSI, verify:

- Driver version and supported Kubernetes versions.
- CSI spec version, sidecar versions, and snapshot CRDs if using `VolumeSnapshot`.
- StorageClass parameters, topology, attach limits, and mount options.
- Volume expansion, snapshots, cloning, online resize, and encryption support.
- OS/kernel and node plugin compatibility.
- Upgrade procedure while volumes are attached and Pods are writing data.
- Backup, snapshot consistency, and restore capability.

Do not upgrade the CSI controller and node plugin in an arbitrary order if driver documentation dictates a specific sequence. Some drivers permit rolling updates; others require upgrading the controller first, then the node plugin, or require no active operations in flight. Test the volume lifecycle on staging: provision, attach, mount, read/write, detach, snapshot, restore, and resize.

If CSI fails after an upgrade, Pods may stay Pending or get stuck in `ContainerCreating` due to attach/mount errors. Do not delete PVCs/PVs or force-detach volumes without confirming backend volume state; doing so can cause data loss or filesystem corruption.

## Matrix for CoreDNS, Metrics, Ingress, and Operators

These add-ons often receive less attention yet can break cluster operability when incompatible.

| Add-on | Dependencies to Record in Matrix | Post-Upgrade Tests |
|---|---|---|
| CoreDNS | Kubernetes service discovery, Corefile plugins, upstream DNS, and provider config | Resolve Service FQDNs, external names, latency, and cache |
| Metrics Server | Metrics API, kubelet auth/TLS, and API aggregation | `kubectl top`, HPA resource metrics, and APIService conditions |
| Ingress/Gateway | Kubernetes API, Ingress/Gateway API versions, CRDs, webhooks, load balancers | Routes, TLS, health checks, traffic shifts, and status conditions |
| cert-manager | CRDs, webhooks, controller, and API versions | Certificate issuance/renewal, webhook conversion, and CA bundles |
| Autoscaler | Node group/provider API, scheduler behavior, and Kubernetes version | Scale up/down, node provisioning, taints/labels, and draining |
| Service mesh | CRDs, admission webhooks, sidecar/ambient proxies, CNI, and dataplane | Injection, mTLS, traffic policies, telemetry, and mixed-version upgrades |
| Policy engine | Admission API, CRDs, CEL/webhooks, and policy schemas | Allow/deny cases, webhook latency, and failure policies |
| Monitoring agent | Kernel/runtime, kubelet metrics, CRI log paths, and APIs | Metrics/logs/traces coverage and resource overhead |
| Device plugin | Kernel driver, runtime integration, extended resource APIs | Node allocatable, scheduling, device health, and workload access |

For operators, verify both controller and CRD versions. A new controller may be incompatible with custom resources created under an old schema; upgrading the controller before CRDs or vice versa can fail depending on the product.

## Planning Upgrades in Phases

An upgrade plan should reflect version combinations across every phase, not just the starting and ending states.

### Phase 1: Inventory and Preflight

1. Collect versions of the control plane, nodes, runtime, OS, CNI, CSI, and add-ons.
2. Identify the cluster provider, supported upgrade paths, and mandatory intermediate versions.
3. List deprecated/removed APIs and CRD conversions.
4. Cross-check the compatibility matrix for current, intermediate, and target states.
5. Distinguish provider-managed components from platform-team-managed components.
6. Check backups, capacity, PDBs, maintenance windows, and stateful workloads.

### Phase 2: Testing in a Representative Environment

- Use the same node images and add-on versions as production.
- Upgrade in the exact planned order and keep evidence for each step.
- Test manifests, Helm charts, operators, webhooks, and custom resources.
- Test creating Pods, calling Services, attaching volumes, running HPA, draining nodes, and restoring sample data.
- Test the mixed-version period: are old/new nodes, old/new agents, and old/new controllers compatible simultaneously?
- Measure upgrade duration, Pod rescheduling time, and SLI impact.

### Phase 3: Upgrade the Control Plane

For self-managed clusters, upgrade per the distribution's guide (e.g., kubeadm) and verify etcd/control plane health after each step. For managed clusters, use the provider's upgrade workflow and follow pre-/post-upgrade requirements. Do not manually modify provider-managed control plane components.

After each hop, verify the API server, scheduler, controller manager, API discovery, admission webhooks, CRDs, and core controllers before continuing.

### Phase 4: Upgrade Node Pools and Runtime

Upgrade nodes by pool or batch. You can use rolling node upgrades, surge, or blue-green node pools depending on the platform. Ensure new nodes have OS/kernel/runtime/kubelet versions within the compatibility matrix and required add-ons are ready.

Do not drain the next node while Pods from the previous node have not rescheduled/become Ready or while PDBs disallow disruption. For stateful workloads, perform failover/decommissioning per database guides before eviction.

### Phase 5: Finalize Add-ons and Workloads

Upgrade CNI/CSI/CoreDNS/metrics/ingress/operators according to the dependency graph and vendor documentation. Then upgrade workload charts/images to drop deprecated APIs and adopt newer APIs. Verify HPA, DNS, networking, storage, ingress, admission, and telemetry.

### Phase 6: Close the Upgrade

- Verify actual running versions of every node and add-on.
- Verify deprecated APIs are no longer called within the tested scope.
- Check SLIs, Pod readiness, restarts, scheduling, networking, and storage.
- Update the inventory/compatibility matrix with new versions and verification dates.
- Save release notes, evidence, exceptions, and plans for the next upgrade cycle.

## Upgrading Nodes via Rolling, Surge, or Blue-Green

Platforms may support one or more strategies:

| Strategy | How It Works | Pros | Risks/Conditions |
|---|---|---|---|
| In-place rolling | Cordon/drain, update node, reboot, then uncordon; repeat in batches | Minimal temporary capacity needed | Node might not recover; package rollback is hard; local state dependencies |
| Surge | Provision extra new nodes before removing old ones | Replacement capacity ready and shorter node-shortage window | Needs temporary quota/IP/compute and budget |
| Blue-green node pool | Create new pool with target image/runtime, migrate workloads, remove old pool | Easy to test new pool and keep old pool during canary | Double capacity needed; must handle affinity, taints, volume topology, and autoscaler |

With immutable node images, surge or blue-green is usually easier to reproduce than patching packages directly. However, zone-bound volumes, local PVs, GPUs, SR-IOV, and Pod anti-affinity can complicate workload migration. Test on the corresponding node pool type.

Example checks before draining a node:

```bash
# Confirm cluster and nodes
kubectl config current-context
kubectl get nodes -o wide

# View Pods running on the node and PDBs
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A

# Cordon and drain within maintenance window
kubectl cordon <node-name>
kubectl drain <node-name> --ignore-daemonsets

# After new node image/runtime/kubelet is verified
kubectl get node <node-name> -o wide
kubectl uncordon <node-name>
```

These commands illustrate manual draining. With managed node pools, prefer the provider's upgrade mechanism since it can manage cordoning, draining, surging, replacement, and health checks. Do not use `--force` or skip eviction to bypass PDBs in standard procedures.

## Capacity and Maintenance Conditions

Upgrades can temporarily increase node or Pod counts. Account beforehand for:

- CPU, memory, GPU, and instance quotas per zone.
- Subnet/CNI IP capacity when creating new nodes.
- Pod requests, topology spread, anti-affinity, and taints/tolerations.
- PDBs, minimum replicas, and application restart times.
- PVC/PV topology, attach limits, and detach/attach durations.
- Image pulls, model warm-up, caches, and readiness times.
- Whether the node autoscaler supports the target pool/version.

PDBs limit voluntary eviction via the Eviction API but do not protect against node crashes. Nor do they guarantee new nodes have enough capacity. If a PDB allows 0 disruptions, drain may wait; determine whether that is an accurate availability constraint or an inappropriate configuration.

Do not upgrade multiple nodes simultaneously based solely on total node count. Check every failure domain and workload type so you do not lose quorum, zone redundancy, or volume mount capability.

## Verifying After Each Upgrade Step

After each component, run appropriate checks before advancing to the next step.

```bash
# Control plane and client versions
kubectl version

# Node, OS, kernel, and runtime versions
kubectl get nodes -o wide
kubectl get nodes -o custom-columns=NAME:.metadata.name,KUBELET:.status.nodeInfo.kubeletVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.osImage,KERNEL:.status.nodeInfo.kernelVersion

# System Pods and add-ons
kubectl get pods -n kube-system -o wide
kubectl get deployments,daemonsets -n kube-system

# CRDs, APIServices, and webhooks
kubectl get crd
kubectl get apiservices
kubectl get validatingwebhookconfigurations,mutatingwebhookconfigurations

# Workloads and PDBs
kubectl get deployments,statefulsets,daemonsets -A
kubectl get pdb -A

# Latest events
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

These commands provide initial evidence, not a substitute for functional tests. Run smoke tests for DNS, Service routing, NetworkPolicy, PVCs, snapshot/restore, Ingress/TLS, HPA, admission, and stateful workloads.

## Rollback, Forward-Fix, and Downgrade Limits

Not every upgrade can be rolled back by downgrading versions. For application Deployments, rolling back an image can be simple if schemas remain compatible. For the Kubernetes control plane, etcd schema, CRD storage versions, or storage/network dataplanes, downgrading may be unsupported and can break state reads/writes.

Before upgrading, document the strategy per component:

- **Node image:** retain the old node pool during canary or rebuild from a known-good image if supported by the platform.
- **Container runtime:** verify whether the old runtime version is still supported with the current kubelet/control plane; do not downgrade packages arbitrarily.
- **CNI/CSI:** verify vendor mixed-version and downgrade paths; certain CRDs/state may already have changed.
- **CRD/operator:** check conversion/storage versions and custom resource data; rolling back a controller does not necessarily roll back schemas.
- **Control plane:** check provider/distribution policy; many upgrade paths do not support downgrades. Prepare forward-fix or restore procedures per official guides.
- **etcd:** snapshots should only be used via tested restore procedures; restoring loses control plane changes made after the snapshot.

Forward-fix is often the better option when schemas or APIs have changed irreversibly. For example, if a new add-on writes CRD state that the old controller cannot parse, deploy a compatible controller version or run CRD migration per instructions instead of arbitrarily downgrading the control plane.

## Diagnosing Compatibility Errors Post-Upgrade

| Symptom | Cause Category | Evidence to Collect |
|---|---|---|
| API requests rejected after control plane upgrade | API version removed or schema validation changed | API server responses, audit logs, manifests, and controller versions |
| Operator fails to reconcile custom resources | CRD schema/storage version or conversion webhook error | CRD `served/storage/storedVersions`, webhook endpoints/logs, and controller logs |
| Pods lack IPs or lose connectivity | Incompatible CNI/agent/kernel/IPAM | CNI DaemonSet, node logs, IPAM state, routes, and network tests |
| Pods Pending after node upgrade | Kubelet/runtime, taints, capacity, affinity, or volume topology | Scheduler events, node conditions, runtime status, and PVC events |
| PVC attach/mount failures | Incompatible CSI driver/sidecar/CRD or storage backend | CSI controller/node logs, VolumeAttachments, and provider events |
| DNS failures across multiple namespaces | CoreDNS config/plugins or network path | CoreDNS logs, Service endpoints, and DNS query tests |
| HPA missing metrics | Metrics server/APIService or resource metrics issue | `kubectl top`, APIService conditions, HPA events |
| Ingress/Gateway routing errors | Controller/CRD/API version or webhook | Controller logs, route status, certificates, and load balancer targets |
| Admission blocks all requests | Webhook unavailable or unsuitable `failurePolicy` | Webhook services/endpoints, TLS, timeouts, and API server logs |
| Runtime cannot create Pod sandboxes | CRI socket/version, cgroups, snapshotter, or CNI | Kubelet/runtime logs, CRI status, and node image config |

When errors occur, halt subsequent batches and pinpoint which component is incompatible. Do not upgrade multiple add-ons simultaneously before identifying the cause, as that destroys your ability to isolate issues.

## Comprehensive Scenario: Upgrading Kubernetes Minor and CNI/CSI

A cluster currently runs Kubernetes minor `N`, CNI version `C1`, CSI version `S1`, container runtime `R1`, and node image `I1`. The goal is to upgrade to Kubernetes `N+1`, CNI `C2`, CSI `S2`, runtime `R2`, and node image `I2`.

The process does not begin by swapping every version at once. The platform team builds a matrix and discovers:

- CNI `C2` requires a minimum kernel available in node image `I2`.
- CSI `S2` requires a new snapshot CRD version and compatible `external-provisioner`.
- The operator managing snapshots requires upgrading CRDs before the controller.
- Runtime `R2` is supported with Kubernetes `N+1`'s kubelet, but not with overly old kubelets during a mixed-version node phase.
- Upgrading the control plane from `N` to `N+1` is supported by the provider in one step, while node pools must be upgraded afterward.

From these constraints, the dependency graph defines specific steps matching provider docs: prepare CRDs/operators and add-ons as required; upgrade the control plane; upgrade node images/runtime/kubelet in batches; finalize the CNI/CSI rollout; and run smoke tests for networking and volumes. If a vendor requires the new CNI before the control plane, adjust the order accordingly.

At every step, record running versions and verified versions. Do not advance to the next node batch while CNI/CSI are unhealthy or Pods have not rescheduled. If CNI `C2` fails on the canary, keep remaining nodes in a stable state, collect logs, and apply the vendor-supported rollback/forward-fix.

## Standard Workflow for Building and Using a Compatibility Matrix

1. **Inventory:** record versions and owners of the control plane, nodes, runtime, OS, CNI, CSI, and add-ons.
2. **Select targets:** determine target Kubernetes/runtime/node image/add-on versions based on support windows and operational needs.
3. **Read compatibility sources:** cross-check release notes, version skew, provider upgrade paths, and vendor matrices.
4. **Identify API/CRD changes:** find deprecated/removed APIs, CRD `served`/`storage` versions, conversion webhooks, and operator requirements.
5. **Build dependency graph:** establish upgrade order, allowed mixed-version states, and irreversible steps.
6. **Prepare:** backups, capacity, PDBs, node pools, maintenance windows, observability, and rollback/forward-fix plans.
7. **Test:** run the exact upgrade path in staging; test networking, storage, admission, autoscaling, and workloads.
8. **Canary:** upgrade a small group or representative node pool; verify versions and behavior.
9. **Expand in batches:** proceed only when the previous batch meets criteria; halt on compatibility errors.
10. **Close upgrade:** verify all versions, API usage, and workload health; update the matrix and archive evidence.

## Common Misconceptions

- **Every individual version being supported means the combination is supported:** compatibility must be verified in pairs/groups and across intermediate states.
- **Finishing the control plane upgrade means the cluster is upgraded:** nodes, kubelet, runtime, and add-ons may still be on older versions.
- **You can skip any number of minor releases:** upgrade paths depend on the distribution/provider and may require step-by-step hops.
- **New CRDs only need YAML updates:** stored objects may require conversion or storage version migration.
- **CNI/CSI are standalone add-ons:** they depend on Kubernetes APIs, kernels, runtimes, CRDs, and sidecar versions.
- **A `Ready` node proves runtime/network/storage compatibility:** you must test Pod sandboxes, routing, volume operations, and real workloads.
- **PDBs protect every upgrade:** PDBs only limit voluntary evictions via the Eviction API and do not create capacity.
- **You can always downgrade if an upgrade fails:** control plane, etcd, and CRD state may not support downgrading.
- **One successful staging run guarantees production:** production has different topologies, load, quotas, and workloads; canarying and batch observation are required.

## Self-Check Questions

- How does a compatibility matrix differ from a version inventory?
- Why is it necessary to record current, target, and intermediate-state versions?
- How does the version skew policy affect kubelet, kube-proxy, and kubectl?
- Why must deprecated APIs be checked before upgrading a Kubernetes minor version?
- What do `served`, `storage`, and `status.storedVersions` on a CRD mean?
- Why does upgrading CSI require checking sidecars and `VolumeSnapshot` CRDs?
- Which kernel/runtime conditions can affect CNI/eBPF?
- Why should node images, kubelet, and container runtimes be upgraded as a verified combination?
- When should you use rolling, surge, or blue-green node pools?
- Why is downgrading the control plane not always a viable rollback option?
- After upgrading, which flows need testing beyond checking that nodes are `Ready`?

Safely upgrading a Kubernetes platform requires a verified compatibility matrix and a dependency graph that reflects each vendor's exact ordering. By checking current versions, target versions, and mixed-version stages; addressing APIs/CRDs first; coordinating the control plane, nodes, runtime, CNI, CSI, and add-ons; and verifying via smoke tests and SLIs, platform teams can upgrade incrementally while preserving orchestration, networking, storage, and workload operations.
