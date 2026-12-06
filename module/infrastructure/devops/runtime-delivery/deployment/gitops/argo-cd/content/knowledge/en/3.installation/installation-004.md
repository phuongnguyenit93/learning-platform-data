# Distinguishing Standard and High-Availability Installation Models

## Lesson Objectives

After this lesson, you will be able to compare non-HA and HA Argo CD installations, explain why replica counts alone do not prove high availability, identify dependencies and failure domains, and define the evidence needed before considering an installation fit for operational goals.

This lesson belongs to the **Installation** chapter of the `DEVOPS_ARGO_CD` module. Both models serve GitOps: reading desired configuration, reconciling against Kubernetes, and delivering applications. The difference lies in maintaining or recovering functionality when components fail and in the required operational investment.

## 1. Non-HA and HA Differ in Fault-Tolerance Goals

**Non-HA** is the standard setup for learning, evaluation, or testing without full redundancy arrangements for required components. When a single component stops working, functionality depending on it may have to wait for Kubernetes to restart it or schedule a replacement Pod.

**High Availability — HA** aims to preserve functionality or reduce downtime when part of the system fails. Argo CD provides HA manifests with components tuned for availability and multiple replicas where supported. Documentation recommends HA for production and non-HA for evaluation, demos, and testing. [Argo CD Installation Types](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

| Aspect | Standard Non-HA Installation | HA Installation |
| --- | --- | --- |
| Initial goal | Simple, convenient for learning and evaluation | Reduce disruption within designed failure scope |
| Replica counts | Lower, with single-instance components | Increased redundancy for supported components |
| Pod placement | May cluster on few nodes | Requires distribution across failure domains |
| Cache and dependencies | Simpler configuration | Requires appropriate failover model and dependencies |
| Resources | Usually lower | Requires additional resources and spare capacity |
| Verification | Installs and performs functions | Must also verify behavior under failure |

HA always has a scope: surviving the loss of one Pod, one node, or one zone are different requirements. The phrase "HA installed" should be tied to a tested set of scenarios rather than just a manifest filename.

## 2. Do Not Collapse Multiple Installation Choices into One

Argo CD has several independent decision axes:

| Decision Axis | Question |
| --- | --- |
| Non-HA vs. HA | What is the redundancy and fault-tolerance level of the CD layer? |
| Multi-tenant vs. Core | Are full API/UI and related features required? |
| Cluster-scoped vs. namespace-scoped | How are instance permissions organized inside the install cluster? |
| YAML, Kustomize, or Helm | Which tool packages and manages the installation config? |
| Single instance vs. multi-instance | How is management scope split across teams, environments, or regions? |

Choosing Helm does not automatically make the system HA. Picking a separate namespace does not create redundancy either. Core is a reduced-component installation excluding the full API server/UI model; it is not a synonym for a standard non-HA installation. [Installation](https://argo-cd.readthedocs.io/en/stable/operator-manual/installation/).

Within an Argo CD release, bundle paths are commonly distinguished as:

```text
manifests/install.yaml               → standard non-HA bundle
manifests/ha/install.yaml            → corresponding HA bundle
manifests/namespace-install.yaml     → namespace-scoped permissions
manifests/ha/namespace-install.yaml  → HA variant with that scope
```

You must inspect the bundle at the exact release and your customizations to know the actual components, permissions, and replica counts. Paths identify bundle types, not a recommendation to install every bundle together.

## 3. Which Functions Need to Remain Available?

Argo CD is more than a web UI. At least the following functional flows must be evaluated:

1. Users or automation access the API, authenticate, and send actions.
2. The system fetches sources and renders desired manifests.
3. The controller observes clusters, diffs, and handles syncs.
4. ApplicationSet continues generating or updating Applications on changes.
5. The system stores and reads required configuration.

```mermaid
flowchart LR
    U[Users and automation] --> IN[API access path]
    IN --> S[API server: supported replicas]
    S --> K[Management cluster Kubernetes API]
    C[Application controller per configured topology] --> K
    C --> R[Repo-server: supported replicas]
    R --> G[Git, charts, and dependencies]
    C --> T[Destination cluster Kubernetes APIs]
    S --> CACHE[Redis/cache and failover model]
    C --> CACHE
    R --> CACHE
```

This diagram illustrates dependency layers, not default replica counts for all installs. An accessible UI does not prove repo-server is generating manifests or controller is reconciling normally. Conversely, an API/UI outage does not necessarily mean all controllers have stopped operating.

To evaluate HA, measure real flows such as reading Applications, rendering a change, and deploying a test workload while observing recovery times after faults.

## 4. Each Component Scales and Tolerates Faults Differently

### API Server

The API server serves the UI/CLI/API and management actions. Multiple replicas can keep the endpoint available when one Pod is unready, provided the Service, ingress/load balancer, readiness checks, and upgrade settings are configured properly.

Adding replicas while traffic still routes through a single point of failure means external usability can still be interrupted.

### Repository Server

Repo-server accesses sources and generates manifests. Multiple replicas serve rendering demand and reduce reliance on one Pod. However, if all depend on a single failing Git server, adding replicas will not fix the source outage.

Local caches may need warming when a new Pod appears. Measure rendering time and Git load after failures, not just time until the Pod turns Ready.

### Application Controller

The application controller manages the reconciliation loop. Increasing replicas typically involves **sharding**: partitioning clusters or work across supported configurations. Do not assume every replica acts as a hot standby concurrently processing the exact same resource set.

With documented static sharding, replica counts and related configs must stay consistent. When one shard becomes unavailable, clusters assigned to it may be delayed until the corresponding recovery completes. [Scaling Argo CD Components](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Some versions also offer dynamic cluster distribution with specific feature statuses and activation criteria. Check documentation for your exact version; do not assume changing replica counts automatically activates all distribution and failover mechanisms. [Dynamic Cluster Distribution](https://argo-cd.readthedocs.io/en/stable/operator-manual/dynamic-cluster-distribution/).

### Identity and Additional Controllers

Do not blindly apply `replicas: 3` to every Deployment. Components with in-memory state or specific coordination requirements may not fit that pattern. For instance, HA docs note limits on scaling Dex replicas due to its in-memory database. [Component Notes](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

If scaling the ApplicationSet controller or other add-on components, use the coordination mechanism supported by that version and verify behavior functionally rather than counting Pods.

## 5. Redis Is a Cache—Where Does Management Data Live?

Argo CD stores configurations as Kubernetes objects such as Application, AppProject, Secret, and ConfigMap. These objects are persisted via the Kubernetes API and the cluster's backing store. Redis serves as a rebuildable cache; it does not replace configuration sources and Kubernetes data. [State and Cache in Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

| Data Category | Implication for Recovery Design |
| --- | --- |
| Manifests/configs in Git | Recreates stored, version-controlled desired state |
| Application, AppProject, Argo CD configs | Must be managed and restored via proper workflows |
| Required credentials/trust | Needs secure management, reissue, or restoration mechanism |
| Redis/cache | Rebuildable, though cache warming may increase load and latency |
| Application data | Requires its own protection strategy outside Argo CD recovery |

Installing Redis HA reduces certain cache-layer risks per its configured topology. It does not protect against losing management cluster etcd data or accidentally deleting an Application with workload impact.

Similarly, intact Git repositories do not guarantee immediate restoration of an instance if credentials, auth configs, or required inputs were not managed. Review dedicated backup/restore requirements. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

## 6. Failure Domains: Three Pods Can Fail Together

A failure domain is a scope subject to a shared fault, such as a node, physical host, rack, or zone.

```text
Three replicas on one node:
  lose node → may lose all three replicas

Replicas across multiple nodes on the same physical host:
  lose host → may lose all virtualized nodes

Replicas spread across appropriate zones:
  chance to keep serving when one zone fails,
  if dependencies and remaining capacity also suffice
```

Kubernetes provides mechanisms such as pod anti-affinity and topology spread constraints to influence Pod placement. Configuration also depends on topology labels, selectors, and node resources. [Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/).

Standard Argo CD HA manifests require at least three distinct nodes due to anti-affinity rules. Verify against your release/bundle. If a single-node lab applies that config verbatim, Pending Pods may be the intended outcome of scheduling constraints. [HA Topology Requirements](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

Relaxing required anti-affinity to preferred allows Pods to run in resource-constrained labs, while changing the protection level. Seeing all Pods Running does not mean that lab survives node loss like the original topology.

Three kind nodes running on one laptop are great for learning scheduler Pod placement, but do not provide three independent physical failure domains when the laptop powers off.

## 7. PDBs, Readiness, and Upgrades Do Not Replace Each Other

Several mechanisms commonly appear together in HA designs but serve different roles:

| Mechanism | Role |
| --- | --- |
| Readiness probe | Indicates whether a Pod is ready for traffic or work per defined checks |
| Replicas | Provides multiple running instances for supported components |
| Anti-affinity/spread | Distributes instances across topology |
| PodDisruptionBudget | Limits certain voluntary disruptions via the Eviction API |
| Rollout strategy | Controls Pod replacement when updating Argo CD's own workloads |
| Resource requests and spare capacity | Enables scheduling and preserves serving capacity under partial resource loss |

PDBs do not prevent hardware failures or every form of Pod deletion. Deployment/StatefulSet rolling updates also follow their own settings, not just PDBs. [Disruptions in Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

For example, setting `minAvailable` higher than real scheduling capacity can block node drains. Conversely, a generous PDB cannot fix a weak readiness check that marks an unready Pod as ready.

During Argo CD upgrades, verify versions, API/CRD changes, customizations, and ordering. Multiple replicas can reduce some disruption during Pod updates, but do not guarantee the new config or release is bug-free.

## 8. HA, Scalability, and Disaster Recovery Are Three Goals

| Goal | Assessment Question |
| --- | --- |
| High Availability | When part of the system fails, do functions continue or how fast do they recover? |
| Scalability | How many more Applications, clusters, and render requests can the system handle? |
| Disaster Recovery | After a major outage or state loss, how can the system and data be recreated? |

A controller given more CPU may handle higher load yet remain a single Pod. Two repo-servers may survive a Pod fault yet fail under load if both lack resources. A strong backup set can restore the system after an outage without keeping endpoints live during the outage.

When setting goals, explicitly state:

- Which functions must stay up: API, reconciliation, sync, or the entire delivery pipeline?
- Which failure scenarios are in scope: Pod, node, zone, or full cluster?
- What duration of interruption is acceptable?
- Which state may be lost and where is it restored from?

RTO is the recovery time objective; RPO relates to acceptable data loss over time. These are targets to be designed and tested in a concrete environment, not automatic guarantees from selecting an HA bundle.

## 9. Observing the Actual Installation

The commands below inspect a post-install setup, assuming namespace `argocd` and `kubectl` pointing to the management cluster:

```bash
kubectl -n argocd get deployments,statefulsets
kubectl -n argocd get pods -o wide
kubectl -n argocd get poddisruptionbudgets
kubectl get nodes -L topology.kubernetes.io/zone
kubectl -n argocd get events --sort-by=.lastTimestamp
```

Do not just count desired replicas; check Ready/Available counts and where Pods are scheduled. If a Pod is Pending, inspect scheduler conditions to distinguish resource exhaustion from anti-affinity, taints, or topology constraints.

Inspect key workloads using your installation's actual names:

```bash
kubectl -n argocd get deployment argocd-server -o yaml
kubectl -n argocd get deployment argocd-repo-server -o yaml
kubectl -n argocd get statefulset argocd-application-controller -o yaml
```

Workload names and kinds may vary by release, chart, and enabled features. These examples guide inspection and do not replace checking `get deployments,statefulsets` on the real system.

Cross-check three layers:

```text
Configuration managed in Git/chart/overlay
                    ↓
Actual workloads and policies in Kubernetes
                    ↓
Observed behavior under normal and failure conditions
```

If replicas are edited directly while Argo CD's installation is GitOps-managed, changes may be reverted to the declared source. HA adjustments must live in the proper long-term source of truth.

## 10. Verifying HA with Targeted Scenarios

In a sandbox or prepared test environment, design one verification test per scenario. You do not need to start with a broad fault injection.

| Scenario | What to Observe |
| --- | --- |
| One API server replica unavailable | Can external endpoints still read Applications and handle requests? |
| One repo-server replica lost | Do new renders proceed and how does latency change? |
| One controller shard disrupted | When do Applications/clusters on that shard resume reconciliation? |
| One node becomes unavailable | Are remaining Pods spread out with sufficient resources? |
| Cache failover/transition | Are API, reconciliation, and cache warming load within targets? |
| Git or identity provider disruption | Which functions are impacted and what is the recovery workflow? |

Each test needs a baseline state, blast radius, success criteria, and cleanup procedure. Record fault start time, functional recovery time, and signals such as API errors, render duration, or reconciliation queue depth.

A check using port-forward to a single Pod does not fully represent the load balancer path production users hit. Nor does Kubernetes recreating a deleted Pod alone prove HA; measure functional availability during the interval between deletion and readiness.

## 11. Choosing and Migrating from Non-HA to HA

When learning Applications, diffs, syncs, drift, and Git layout, non-HA keeps the lab easy to inspect. When evaluating fault tolerance or preparing production operations, switch to a topology with enough nodes and proper dependencies to validate HA.

A transition path may include:

1. Keep the same release and clarify the installation management method.
2. Preserve existing customizations: permissions, SSO, ingress, repos/plugins, and parameters.
3. Compare target manifests or chart values, including Redis and controller workloads.
4. Prepare topology, resources, scheduling policies, and access paths.
5. Plan changes, rollbacks, and required backups.
6. Deploy to a test environment and verify both normal functions and failure scenarios.
7. Commit final configuration to the managed source for reproducibility and review.

Avoid upgrading to a new release, changing install methods, and altering the entire topology simultaneously if the goal is solely to evaluate an HA change; splitting changes makes root-cause analysis clearer. This is a workflow design recommendation for observability, not an Argo CD limitation.

## 12. Common Misconceptions

| Claim | Needed Correction |
| --- | --- |
| Three replicas means surviving node loss | Also depends on Pod placement and other components |
| API reachable means CD is fully operational | Must verify rendering, reconciliation, and sync |
| Argo CD HA makes applications automatically HA | Workloads need their own topology, replicas, and dependencies |
| Redis HA is an Argo CD config backup | Cache and persistent state play different roles |
| Scaling all controller replicas identically suffices | Each component requires its coordination/sharding model |
| HA bundle protects against accidental Git deletion | Authorized Git changes will still be synced |
| GitOps replaces disaster recovery | Must still manage state, credentials, and off-Git data |

## 13. Analysis Exercise

A team deploys three API server replicas and two repo-servers onto a single node; the controller still has one Pod; Redis uses a standalone config; Git runs on the same host machine. The team calls this "Argo CD HA."

Analyze:

1. Which Pod failures can have reduced impact?
2. When the node or host fails, do those replicas still provide redundancy?
3. If Git goes down, does adding repo-servers solve it?
4. When the controller stops, does a live UI guarantee syncs continue?
5. What evidence must be gathered before claiming tolerance for a single-node loss?

Hint: examine each function and dependency; replicas in the same failure domain can be lost together; controller and API are separate functional paths; verification requires real topology, spare capacity, and recovery times of CD flows.

Choose a model based on **fault-tolerance goals, topology, dependencies, and test evidence**. This turns an installation choice into an operational design that can be explained and verified.
