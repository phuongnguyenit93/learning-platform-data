# Choosing an Operator or Managed Data Service When Requirements Exceed StatefulSet

## 1. Context: What Does StatefulSet Solve and What Does It Leave Unsolved?

A development team wants to run an application database on Kubernetes. They create a StatefulSet with three replicas, each provisioned with a PersistentVolumeClaim (PVC) and a stable DNS name. When a Pod is deleted, Kubernetes recreates a Pod with the same ordinal and reattaches the matching PVC. This is useful, yet **does not prove** data is replicated across replicas, leaders are elected safely, backups are restorable, or the system survives losing an infrastructure zone (*availability zone*).

When operational requirements grow from "Pods with stable identity and volumes" to "an always-available data service that upgrades safely and recovers from incidents," there are three main paths:

1. **Self-operating the data application on StatefulSet:** the team implements and orchestrates replication, failover, backup, upgrade, monitoring, and recovery logic itself.
2. **Using a suitable Kubernetes Operator:** a specialized controller that understands the data application, manages Custom Resources (CRs), reconciles desired state, and automates parts of operational workflows.
3. **Using a managed data service (*managed service*):** a provider operates the underlying infrastructure and the capabilities defined in the service contract; applications on Kubernetes connect to that service's endpoints.

This lesson belongs to the **StatefulSet** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**: understanding orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, autoscaling, and operating workloads by desired-state principles.

After studying this lesson, you will be able to:

- Point out the boundary between **Kubernetes resource lifecycles** and the **data consistency semantics** of a database management system or queuing platform.
- Analyze real requirements using SLOs, RPO, RTO, data criticality, cost, staffing capability, and security policies.
- Compare raw StatefulSet, Operator-managed StatefulSet, and managed services across verifiable capabilities.
- Explain how an Operator uses CRDs/controllers to reconcile and why using an Operator does not automatically guarantee HA or proper backups.
- Build a verification checklist covering replication, leader/failover, backup/restore, upgrades, storage, monitoring, and exit paths.
- Practice observing StatefulSet Pod ordinals, DNS, and PVCs on a lab cluster, then distinguish those results from data-service guarantees.

**Solution-selection goal:** Choose the model capable of meeting **confirmed data requirements and operational responsibilities**. Never assume an Operator is always better than raw StatefulSet or that a managed service satisfies every constraint.

## 2. What Does StatefulSet Actually Promise?

StatefulSet is a Kubernetes workload API for a set of Pods with **stable identity**. It uses a Pod template, typically a headless Service for predictable network names, and optionally `volumeClaimTemplates` so each ordinal gets its own claim.

Example with StatefulSet `orders-db`, `replicas: 3`, and headless Service `orders-db`:

| Pod ordinal | Pod Name | DNS Name in namespace `data` | PVC from template `data` |
| --- | --- | --- | --- |
| 0 | `orders-db-0` | `orders-db-0.orders-db.data.svc.cluster.local` | `data-orders-db-0` |
| 1 | `orders-db-1` | `orders-db-1.orders-db.data.svc.cluster.local` | `data-orders-db-1` |
| 2 | `orders-db-2` | `orders-db-2.orders-db.data.svc.cluster.local` | `data-orders-db-2` |

This is a typical naming convention, not a guarantee that DNS resolves at every moment. Endpoint publication also depends on Services, readiness, and DNS.

### 2.1. Four Core Capabilities of StatefulSet

| Capability | What StatefulSet/Kubernetes performs | What the data application must still solve itself |
| --- | --- | --- |
| **Pod identity** | Preserves ordinal-bound names; recreated Pods keep expected name with a **new UID** | Which node is leader; which replica is safe to accept writes |
| **Stable storage association** | `volumeClaimTemplates` creates per-ordinal PVCs with retention rules | Data replication, consistency, snapshots/PITR, off-site backups |
| **Ordered lifecycle** | Default `OrderedReady` orchestrates ordered Pod creation/deletion | Real dependencies across cluster members, quorum, split-brain recovery |
| **Rolling update** | Updates Pods per Pod template and update strategy | Compatible schema/binary upgrades, leader/follower ordering, integrity checks, data rollback |

Under default `podManagementPolicy: OrderedReady`, StatefulSet creates Pods in ascending ordinal order waiting on appropriate readiness conditions; when reducing replicas, it proceeds in reverse order. `Parallel` allows executing multiple Pod management operations concurrently within supported bounds, **without** changing application data semantics.

With `updateStrategy: RollingUpdate`, the controller updates following StatefulSet rules. `partition` can restrict which ordinals get updated. These mechanisms **do not replace** database-level upgrade sequencing, especially when schema or replication protocol changes occur.

### 2.2. What StatefulSet Does Not Automatically Provide

A StatefulSet with three Pods **does not mean**:

- Three identical copies of data exist. Each PVC can hold an independent dataset.
- Safe quorum or consensus exists to stop two leaders from writing simultaneously.
- Automatic failover occurs when the primary fails; default Service selectors do not know which replica is primary.
- Off-cluster backups, point-in-time recovery (PITR), or restore checks exist.
- Automatic database engine upgrades, schema changes, reindexing, or compatibility handling.
- Sharded/partitioned data scaling merely by running `kubectl scale`.
- Proven SLAs or SLOs validated through fault-injection testing.

**Key separation:** Kubernetes aims to match Pod and PVC counts to declared state; a database requires invariants on **data correctness**. If a Pod disappears, the controller recreating that Pod cannot verify which transactions committed or which replica is fresh enough to become primary.

## 3. Signs That Requirements Exceed Raw StatefulSet

Requirements can be split into **Kubernetes platform capabilities** and **specialized data-service capabilities**.

| Requirement | Raw StatefulSet | Additional production requirements |
| --- | --- | --- |
| Each member has its own name and volume | Directly supported | Compatible CSI, StorageClass, and volume topology |
| Ensure data has at least two logical copies | Does not implement replication | Database replication/consensus with lag monitoring |
| Automatically elect a new primary | Unaware of primary/secondary | Failover controller, engine-specific fencing/quorum |
| Periodic backups and PITR | No data-consistent workflow provided | Backup agents/APIs, log archiving, object storage, restore tests |
| Automatic replication verification/recovery | Unaware of replication protocols | Engine-aware Operator or automation |
| Compatibility-safe upgrades | Only swaps Pod image/template | Version/schema sequencing, health gates, rehearsed rollback |
| Data scaling | Can add Pods | Replication join, rebalancing/sharding, capacity, compatible data |
| Recovery after full cluster/region loss | Not solved automatically | Off-cluster backups, DR topology, credentials, runbooks |
| Compliance and auditing | Provides RBAC/admission baseline | Encryption, KMS, audit trails, residency, retention, recovery workflows |
| Data latency/availability SLOs | Not guaranteed | Service design, telemetry, on-call readiness, incident drills |

Specifically, **Pod availability** is not **database availability**. A Pod can report `Ready=True` while replication lag climbs or client connections to the primary are rejected. Readiness probes must reflect the replica's true role and client path, not merely whether a process is alive.

### 3.1. RPO, RTO, and SLO Must Be Defined Up Front

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time. For example, a 5-minute RPO means recovery procedures must be capable of restoring data to a point no older than 5 minutes before an incident within assumed boundaries. Backups every 24 hours are generally **insufficient** without log archiving or other mechanisms.
- **RTO (Recovery Time Objective):** maximum tolerable duration to restore service after an outage. Must include fault detection, failover decisions, database recovery, endpoint updates, application reconnection, and consistency verification.
- **SLO (Service Level Objective):** measurable target for availability, latency, errors, and data durability over a time window. For example, a 99.9% availability SLO is not merely 99.9% Pod uptime.

RPO/RTO/SLO are **targets**, not features that appear automatically when setting `replicas: 3`. They must be proven via design, failover/restore tests, and telemetry.

### 3.2. HA, Replication, and Backup Are Three Distinct Concerns

| Concept | What does it solve? | What does it not replace? |
| --- | --- | --- |
| **Replication** | Copies data across members; subject to lag in sync/async modes | Does not prevent accidental deletes or bad data from replicating to replicas |
| **High availability (HA)** | Fails traffic over to healthy members to minimize downtime | Does not recover historical data that was deleted or mis-encrypted |
| **Backup/restore** | Creates independent recovery points after data loss or corruption | Does not provide fast failover or low RTO on its own |
| **Disaster recovery (DR)** | Recovers when an entire cluster, zone, region, or supporting system fails | Must prove independence of data, infrastructure, and access paths |

A design with cross-Pod replication where all volumes sit in the same infrastructure zone can still lose everything when that zone fails. Snapshots on the same storage backend may likewise fail to protect against provider outages, account compromises, or high-privilege accidental deletions.

## 4. How Does an Operator Change Operations?

A **Kubernetes Operator** is a controller packaging domain-specific operational knowledge into reconciliation logic. Typically, an Operator ships with **CustomResourceDefinitions (CRDs)** letting users declare intent at the data-service level rather than manually assembling StatefulSets, Secrets, and Services.

For example, with a *hypothetical* PostgreSQL Operator, a user might describe:

```yaml
apiVersion: databases.example.invalid/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-primary
  namespace: data
spec:
  replicas: 3
  storage:
    size: 20Gi
  backup:
    enabled: true
    destination: object-storage
```

> This is a **conceptual illustration, not a real CRD**. Do not run `kubectl apply` on this snippet. Exact field names, backups, replication, and failure policies depend on the chosen Operator and CRD version. Read the schema and version docs of your selected Operator before creating real Custom Resources.

### 4.1. Operator Reconciliation Loop

```mermaid
flowchart TD
    Team["Operations team: desired Custom Resource"] --> API["Kubernetes API / CRD"]
    API --> Reconcile["Operator controller: reconcile"]
    Reconcile --> Workload["StatefulSet / Pod / PVC / Service / Config"]
    Reconcile --> Logic["Replication, membership, failover, backup jobs"]
    Workload --> Obs["Pod, volume, and metrics state"]
    Logic --> Obs
    Obs --> Reconcile
    Reconcile --> Status["CR status.conditions, observedGeneration, events"]
    Status --> Team
```

A mature Operator can:

1. Create and manage StatefulSets, Services, Secrets/ConfigMaps, and PVCs from a Custom Resource.
2. Monitor health using database semantics, such as primary state, replication lag, and quorum.
3. Orchestrate new replica creation, cluster rejoin, primary switchover, or fencing if supported by the engine.
4. Run/schedule backups, restore from snapshots/WAL/binlogs, and manage retention if supported by its design.
5. Perform upgrades across supported versions, monitoring rolling updates and safety gates.
6. Publish `status`/`conditions`/events showing reconciliation progress.

**The word "can" matters:** there is no standard guaranteeing every Operator provides all of the above. Read feature documentation, release notes, compatibility matrices, bug history, and test thoroughly. Operators themselves can have bugs, stall reconciliation, or suffer misconfigurations impacting multiple clusters.

### 4.2. Desired-State Principle Extended to the Service Level

StatefulSet only knows "I want three Pods matching this template." A Custom Resource can express "I want a three-member database cluster with an active primary, hourly backups, and 20 GiB storage per member" if supported by the Operator.

Conceptual controller logic example:

```text
Watch DatabaseCluster and related resources.
On each reconcile:
  Read the latest Custom Resource and actual state.
  Validate config/version and safety preconditions.
  Ensure required underlying resources exist.
  Adjust members per engine replication/quorum rules.
  Execute safe actions (backup, upgrade, failover) when preconditions hold.
  Update status.conditions and observedGeneration.
  Retry with bounded backoff on conflicts or dependency failures.
```

Reconciliation must be **idempotent** and handle race conditions. If an Operator merely edits StatefulSet `replicas` without understanding primary/replica roles, do not credit it with data-consistency guarantees.

### 4.3. The Operator Itself Is a Workload You Must Operate

Introducing an Operator into a cluster adds a new operational dependency:

- **CRDs and lifecycle:** installing/upgrading CRDs, controllers, webhooks, and API conversions across versions; some CRD upgrades require dedicated procedures.
- **RBAC:** Operators may request permissions to create/modify Pods, PVCs, and Secrets with broad namespace or cluster scope. Audit ServiceAccounts, Roles/ClusterRoles, and privilege-escalation paths.
- **Security:** verify images, versions, supply-chain signatures/provenance, backup credentials, secret rotation, and NetworkPolicies.
- **Observability:** monitor the controller itself—reconcile errors/retries, queue depth, status conditions, logs, and processing latency.
- **Operator HA:** if the Operator stops running, existing database Pods may keep serving, yet automated self-healing, upgrades, or Operator-orchestrated backups can halt. Verify exact behavior.
- **Exit strategy:** understand which resources the Operator owns, whether backups remain restorable without the Operator, and whether upgrading or migrating off the Operator is feasible.

**Never edit Operator-managed StatefulSets directly** without understanding its mechanics: the Operator may reconcile and overwrite your changes, or data-management invariants may break. Changes normally go through the Custom Resource and Operator runbooks.

## 5. Managed Service: Offloading Work, Not Offloading All Risk

A managed data service typically provides an endpoint for applications while the provider operates part of the infrastructure and database lifecycle: instance provisioning, patches, backups, replicas/failover, and infrastructure monitoring **according to specific configuration, service tier, and contract**.

Architecture example:

```mermaid
flowchart LR
    subgraph K8S["Kubernetes: application workloads"]
      A["API Deployment"]
      B["Worker Pods"]
      C["ServiceAccount + Secret reference"]
    end
    subgraph NET["Controlled connectivity"]
      P["Private endpoint / network policy / TLS"]
    end
    subgraph M["Managed data service"]
      E["Database endpoint"]
      R["Replication / backup / failover per tier"]
    end
    A --> P
    B --> P
    C -. "Credential identity" .-> A
    P --> E
    E --> R
```

### 5.1. What Responsibilities Can the Provider Take On?

| Task | What the managed service may handle | What the customer still owns |
| --- | --- | --- |
| Database infra provisioning | Creates instances, storage, base networking | Sizing, regions, proper configuration, and cost |
| Patching / upgrades | Provides maintenance windows, automation, or upgrade options | App/schema compatibility testing, timing selection, restore/rollback testing |
| Replication / failover | HA within contracted tier and chosen topology | Choosing HA mode, verifying endpoint/client behavior and failover duration |
| Backup / PITR | Schedules, retention, snapshots, and PITR if tier supports | Choosing RPO, protecting backups, independent restore testing, retention compliance |
| Encryption & access control | KMS/TLS, IAM, firewalls, private links per platform | Least privilege, credential rotation, DB grants, network segmentation |
| Monitoring | Platform metrics, alerts, and logs depending on service | App SLOs, slow queries, connection pooling, on-call, incident coordination |
| Multi-region DR | Cross-region replication/failover on eligible tiers | Setting DR targets, running drills, proving apps function in the backup region |
| Compliance | Product-level certifications/capabilities | Evaluating contract scope, data classification, residency, internal processes |

**Shared responsibility model:** the provider manages what is contractually committed; you still own **data quality, schemas, queries, user permissions, application security, configuration, load limits, and business-level recovery**. Never assume "managed" equals zero-ops.

### 5.2. What Constraints Come in Exchange for Convenience?

- **Cost:** instance, storage, IOPS, backup retention, egress/cross-zone traffic, HA, and support fees; raw spend may exceed bare VMs while reducing on-call engineering load.
- **Versions / features:** plugins, extensions, database versions, superuser privileges, or kernel tuning may be restricted.
- **Connectivity:** Kubernetes apps require private endpoints/VPN/VPC peering, DNS, TLS, firewall/NetworkPolicy rules, secret rotation, and connection limits.
- **Data residency & compliance:** verify where data, backups, and logs are stored and how the provider handles them.
- **Portability:** export/import capabilities, logical backups, migration tools, schema portability, and proprietary feature lock-in risks.
- **Large-scale outages:** some HA tiers only protect against instance/zone faults; whole-region or cloud-account outages may require separate DR.

A managed service is **not automatically** lower-latency if Kubernetes apps run in another region or traverse public networks. Measure actual latency, throughput, egress, and TLS overhead.

## 6. Comparing the Three Operational Paths by Responsibility

| Criterion | Raw StatefulSet + custom automation | Specialized Operator | Managed service |
| --- | --- | --- | --- |
| Data automation level | Written/operated by your team | Per Operator/engine features | Per provider features and SLA |
| Kubernetes Pods/PVCs/networking | Managed by your team | Usually managed by Operator | Mostly no DB Pods to manage in-cluster |
| Replication / leader / quorum | Configured and monitored by team | Operator can orchestrate | Provider delivers per HA config |
| Backup / PITR / restore | Designed end-to-end by team | May offer CR/Job/backup integrations | May offer built-in backup/PITR policies |
| Engine / schema upgrades | Self-managed runbooks | Operator may partially assist | Provider coordinates platform; customer tests app |
| Low-level customizability | High, at high complexity cost | Depends on Operator and engine | Typically more constrained |
| Infrastructure privileges | Needs node/storage/cluster rights | Needs Operator/CRD/Secrets rights | Uses IAM / DB accounts / provider APIs |
| On-call burden | High | Medium to high, depending on Operator quality | Usually lowers infra load; still needs app/data on-call |
| Vendor / stack coupling | Coupled to CSI/cloud and custom tooling | Coupled to specific Operator and CRDs | Coupled to provider, APIs, features, data format |
| Ability to meet SLOs | Depends on team design/verification | Depends on Operator, engine, and admin team | Depends on HA/DR tier and customer integration |

**Do not convert this table into an absolute ranking.** Managed PostgreSQL can fit common transactional apps unless a required extension is unsupported; a vetted Operator can fit when special engine control or hybrid/on-prem deployment is needed; raw StatefulSet fits labs, reconstructible data, or teams with mature bespoke automation.

### 6.1. Total Cost of Ownership (TCO), Not Just VM Price

A comparison should include at least:

```text
Monthly TCO =
  compute + storage + network/egress + backup/DR
  + licensing/support + monitoring/security
  + operations/incident-response engineering hours
  + upgrade/migration costs
  + expected risk loss estimated by probability and impact
```

This is an **evaluation model**, not an official Kubernetes formula. Staffing and risk costs are hard to measure precisely; document assumptions and sensitivity ranges instead of presenting a false single figure.

Never compare the price of a multi-zone managed database with backups and support against a single-Pod, single-disk StatefulSet with no backups. Those are two completely different service levels.

## 7. Decision Framework for Each Data Workload

Ask questions in the following order first.

### 7.1. Data Characteristics and Business Needs

1. Is the data **reconstructible** from another source, or is it an irreplaceable source of truth?
2. Current size, growth rate, access patterns, throughput/latency needs, and connection counts?
3. Approved RPO, RTO, SLO, retention, regulatory, and residency requirements?
4. Are specific engines/extensions/versions or special configurations required?
5. Can the system tolerate a brief read-only window during failover, or does it require continuous writes?
6. Are on-prem, air-gapped, hybrid, or multi-cloud deployments required?

### 7.2. Team Operational Capability

1. Does the team understand replication, consensus, backups, and recovery for that engine?
2. Is there an on-call rotation, backup coverage, and skill to investigate data divergence or quorum issues?
3. Have restores been tested into an **isolated environment** with measured RPO/RTO?
4. Is there automation testing recoverability and alerting on replication lag, disk fullness, and backup failures?
5. Who owns version upgrades, CVE patching, credential rotation, certificate renewal, and replacing failed nodes/zones?
6. Do cluster capacity, StorageClass/CSI, topology, and networking support hitting the SLOs?

### 7.3. Recommendation Matrix (Verify, Not Hard Rules)

| Context | First option to evaluate | Rationale and conditions |
| --- | --- | --- |
| Labs or reconstructible cache data | Raw StatefulSet | Needs stable names/PVCs; downtime/data loss acceptable within lab scope |
| Production DB with suitable managed option and few DBAs | Managed service | Reduces infra burden, yet still verify HA, backup/PITR, quotas, residency |
| Critical data requiring on-prem or air-gapped execution | Mature Operator or self-managed DB platform | Must own infra and DR; verify Operator, CSI, off-site backups, on-call |
| Specialized engine with mature Operator needing config control | Operator | Leverages reconcile/failover/upgrades, though requires controller upgrade tests |
| Engine lacking reliable Operator and managed lacks required features | StatefulSet + dedicated automation, or reconsider technology | Self-manage only if team has full lifecycle ownership capacity |
| Data requiring near-zero RPO, very low RTO, and multi-region | Evaluate specialized DB/managed architectures first | Neither StatefulSet nor one Operator guarantees this alone; needs consensus & DR drills |

### 7.4. Conditional Decision Examples

**Case A — PostgreSQL for a transactional app:** Data is the source of truth, high SLO, PITR backups mandatory, team has few dedicated DBAs. If a managed PostgreSQL in an allowed region meets version, extension, residency, and budget needs, prioritize evaluating it. If managed lacks a needed extension, evaluate a mature PostgreSQL Operator with proven failover/backup/restore evidence and on-call readiness.

**Case B — Queuing system with short log retention:** Understand message-loss tolerance, partitioning, ordering, and replay. Managed brokers can work if protocol and quotas fit; on Kubernetes, an Operator orchestrating topology/rebalancing may beat raw StatefulSet. Never confuse Pod replica counts with message replication factors.

**Case C — Reconstructible cache:** Data can be rebuilt from upstream sources and brief downtime is acceptable. StatefulSet or simpler workloads can suffice for learning, though production still requires measuring failure modes, client timeouts, memory pressure, and cache warm-up.

Examples only identify **where to investigate first**. Final conclusions must rest on SLOs, costs, risks, and repeatable tests—not product names alone.

## 8. Designing and Testing Before Declaring a Data System "Highly Available"

### 8.1. Failover Must Protect Consistency

A leader/primary database must prevent **two primaries accepting writes concurrently** (*split-brain*). When communication breaks between nodes, the controller must know when promoting a replica is permitted and how to isolate the old primary if it could still receive traffic.

Mechanisms like quorum, fencing, leases, and consensus depend on the engine/Operator. Never build failover rules like "if the primary Pod is NotReady, immediately make the next Pod primary" without data guarantees.

Verification should include:

- Abruptly stopping the primary while actively writing.
- Lagging or network-partitioned replicas.
- An unreachable node/zone whose volume and old process may not have stopped cleanly.
- The old primary rejoining after a new primary was elected.
- Client connection pools and DNS/service endpoints shifting to the write-eligible member.

### 8.2. Only Restorable Backups Have Value

An adequate backup process must answer:

1. Are backups **application-consistent** rather than just block-level snapshots?
2. Are backups stored outside the cluster/account/region matched to failure scenarios?
3. Is PITR supported, are WAL/binlogs archived continuously, and for how long are they retained?
4. Are backups encrypted, access-controlled, protected against accidental deletion, and integrity-checked?
5. How long does restoring from an **independent copy** take, and what credentials/infra does it need?
6. Are data/transactions verified post-restore rather than just checking that Pods are `Running`?

**Example:** A 15-minute RPO with snapshots only every 6 hours fails if there is no continuous change-log archive. Even with 15-minute snapshots, you must still prove snapshots restore within RTO.

### 8.3. Storage, Scheduling, and Topology

When deploying StatefulSet on Kubernetes, check:

- Whether StorageClass and CSI driver support dynamic provisioning, snapshots/resizing, and desired topology.
- `ReadWriteOnce` restricts mounts by **node**, not strictly one Pod by default; if single-Pod restriction is needed, check `ReadWriteOncePod` and CSI support.
- Local PVs or zone-bound disks can leave replacement Pods unschedulable in another node/zone even after the controller creates them.
- `WaitForFirstConsumer` binds volume provisioning to scheduling decisions on supporting StorageClasses.
- Pod anti-affinity or topology spread distributes replicas, yet does not create extra nodes/zones or guarantee placement if capacity is tight.
- PodDisruptionBudgets govern voluntary evictions via the Eviction API; they do not prevent node failures, zone outages, or all Pod deletions.
- Block-storage replication and DB replication solve different problems; understand each layer's consistency limits.

### 8.4. Pre-Production Test Scenarios

| Scenario | What to measure | Failure indicators |
| --- | --- | --- |
| Primary Pod killed while controller runs | Write outage duration, consistency, endpoint switchover | Dual primaries or transaction loss exceeding RPO |
| Replica node drained intentionally | Quorum retention, PVC reattach, recovery duration | Quorum loss or data volume fails to remount |
| One AZ loses connectivity | Replica spread and old-primary handling | All replicas/PVCs co-located in the failed AZ |
| Backup restore in a fresh cluster | Actual RPO, actual RTO, integrity, runbook accuracy | Restore fails independently or data is invalid |
| Engine / Operator upgrade | Version compatibility, pre-upgrade backup, disruption duration | Controller or DB gets stuck with no rollback path |
| Disk full and network partition | Alerts, stop-write behavior, recovery | Corrupted data or broken consensus |
| Operator controller stops running | Does DB keep serving? Which automation halts? | Missing alerts or silent backup failures |

**Test results must record timestamps, environment, engine/Operator/CSI versions, and pass/fail criteria.** One successful failover on a single-node lab does not prove AZ fault tolerance.

## 9. Lab: Proving StatefulSet Identity and Persistent PVCs

This lab verifies only **Kubernetes preserving Pod ordinals and ordinal-bound PVCs**. It **does not create a database, replication, or backups**. Run only on an authorized dev/lab cluster, never in a namespace holding critical data.

### 9.1. Prerequisites and Environment Check

You need:

- `kubectl` access to a lab Kubernetes cluster with permissions to create Namespaces, Services, StatefulSets, and PVCs.
- Ability to pull container image `busybox:1.36`.
- A default StorageClass or explicit StorageClass able to dynamically provision 1Gi PVCs, with functioning CSI and volume topology.
- Resources for two small Pods.

Examples assume context `kind-lab-k8s`. If your learning cluster uses another name, replace that context in **all** commands.

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get storageclass
```

In the StorageClass output, identify the default class (often marked `(default)`), available provisioners, and authorized storage pools. If **no default StorageClass exists**, explicitly set `storageClassName` to a valid StorageClass in `volumeClaimTemplates` or prepare PVs per cluster procedures; **never blindly apply** the manifest leaving PVCs Pending indefinitely.

Create a namespace dedicated to the lab:

```bash
kubectl --context=kind-lab-k8s create namespace stateful-decision-lab
```

If the namespace already exists, verify ownership and contents before reusing it.

### 9.2. Manifest: Headless Service and StatefulSet

Save file `stateful-identity-lab.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: identity-demo
  namespace: stateful-decision-lab
spec:
  clusterIP: None
  selector:
    app: identity-demo
  ports:
    - name: peer
      port: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: identity-demo
  namespace: stateful-decision-lab
spec:
  serviceName: identity-demo
  replicas: 2
  podManagementPolicy: OrderedReady
  selector:
    matchLabels:
      app: identity-demo
  template:
    metadata:
      labels:
        app: identity-demo
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: node
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /data/first-identity ]; then
                hostname > /data/first-identity
              fi
              exec sleep 360000
          volumeMounts:
            - name: data
              mountPath: /data
          resources:
            requests:
              cpu: "10m"
              memory: "16Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
  volumeClaimTemplates:
    - metadata:
        name: data
        labels:
          app: identity-demo
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

**Note on Service:** Port 8080 merely gives the Service a declared port in the example; **no server listens on that port**. This lab checks DNS/Pod identity, not HTTP endpoints or database behavior.

**Manifest breakdown:**

- `clusterIP: None` creates a headless Service commonly used by StatefulSet for stable network identity.
- `serviceName: identity-demo` associates the StatefulSet with the Service governing network names.
- Ordinals 0 and 1 create Pods `identity-demo-0` and `identity-demo-1`.
- `volumeClaimTemplates.metadata.name: data` creates PVCs `data-identity-demo-0` and `data-identity-demo-1`.
- Each Pod writes its hostname into `/data/first-identity` **only if the file does not exist yet**, then sleeps. When a Pod is replaced, the old file remains if the PVC is retained and remounts cleanly.
- `OrderedReady` coordinates Pod creation order by readiness, without checking any quorum or replication.

Once the namespace exists and a StorageClass is ready:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f stateful-identity-lab.yaml
kubectl --context=kind-lab-k8s apply -f stateful-identity-lab.yaml
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  rollout status statefulset/identity-demo --timeout=180s
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get statefulset,pods,pvc -o wide
```

With some provisioners, PVCs and Pods need extra time; check `kubectl describe pvc` and Events if rollout times out. `--dry-run=server` validates API/admission, not whether backend storage has space or attaches successfully.

### 9.3. Inspect Ordinals, DNS, and PVCs

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pods -l app=identity-demo -o wide
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pvc -l app=identity-demo
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- hostname
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- nslookup identity-demo-1.identity-demo.stateful-decision-lab.svc.cluster.local
```

Expected:

- Two Pods with stable names `identity-demo-0` and `identity-demo-1`.
- Two separate PVCs in `Bound` state when storage works.
- File `first-identity` inside Pod 0 contains the Pod name written on initial creation.
- DNS resolves Pod 1's name via the headless Service once endpoints are published.

If DNS fails to resolve, inspect `Service.spec.selector`, Pod Ready state, EndpointSlices, and CoreDNS. Do not blame StatefulSet for DNS issues when `kube-system` or networking is unready.

### 9.4. Replace Pod While Preserving StatefulSet Identity and PVC Data

Before testing, record `identity-demo-0`'s UID:

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pod identity-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- sh -c 'echo pvc-proof-42 > /data/marker'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/marker
```

The value `pvc-proof-42` is written **directly onto the PVC** while the first Pod runs. This marker distinguishes preserved data from a file regenerated by the entrypoint on a new Pod. Inside the **verified lab namespace**, delete Pod 0 (not the PVC):

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  delete pod identity-demo-0
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  rollout status statefulset/identity-demo --timeout=180s
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pod identity-demo-0 -o jsonpath='{.metadata.uid}{"\n"}'
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/first-identity
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  exec identity-demo-0 -- cat /data/marker
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pvc data-identity-demo-0
```

You will typically observe:

- The new Pod **keeps the name** `identity-demo-0` yet has a **different UID**; StatefulSet recreated a new Pod object.
- PVC `data-identity-demo-0` remains bound to ordinal 0; `first-identity` and `pvc-proof-42` persist on the volume as long as the PVC/PV and backend storage remain intact.
- This **does not prove** data was replicated to `identity-demo-1`. Pod 1 has its own PVC and files.

If a volume fails to remount due to zone/node affinity, the replacement Pod stays `Pending`/`ContainerCreating`. That is a storage topology and scheduling issue to investigate; never delete PVCs to "retry" when data must be kept.

### 9.5. Scale-Down Does Not Mean PVC Deletion

In the lab only, to verify retention:

```bash
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  scale statefulset/identity-demo --replicas=1
kubectl --context=kind-lab-k8s -n stateful-decision-lab \
  get pods,pvc
```

Normally, ordinal 1's PVC remains after StatefulSet scales down under the **default PVC retention policy**. However, Kubernetes supports `persistentVolumeClaimRetentionPolicy` with options like `Retain` or `Delete` depending on StatefulSet config and cluster version; **inspect the actual policy** before concluding. Deleting a claim can trigger PV/backend data deletion depending on reclaim policy.

Never run `kubectl scale statefulset --replicas=3` as a test against a real database: StatefulSet may create a new Pod and an empty PVC, **without joining the new replica to the replication protocol**.

### 9.6. Data-Conscious Cleanup

Read-only checks:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n stateful-decision-lab get statefulset,service,pvc
kubectl --context=kind-lab-k8s -n stateful-decision-lab get pvc -o wide
```

If the namespace belongs strictly to the lab and you **confirmed test data does not need to be kept**, you can delete it:

```bash
kubectl --context=kind-lab-k8s delete namespace stateful-decision-lab
```

**Operational warning:** Deleting the namespace deletes namespaced PVCs; for PVs with reclaim policy `Delete`, backend volumes may be deleted too. Never run this on a namespace holding data to keep, and never assume backups exist. If keeping data for continued study, leave the PVC/namespace intact and clearly label ownership rather than running cleanup automatically.

## 10. Checklist for Evaluating an Operator or Managed Service

Before selecting a product for production, build an evidence table rather than deciding from marketing claims.

| Category | Verification question | Required evidence |
| --- | --- | --- |
| **Compatibility** | Supports required Kubernetes/CSI, engine, extensions, and versions? | Compatibility matrix and test upgrades in staging |
| **Replication / HA** | Does failover work on primary/node/zone loss? Split-brain protected? | Failover tests, lag checks, transaction consistency, logs |
| **Backup / PITR** | Restores to a target timestamp? Are backups independent? | Restore test with sample data and measured duration |
| **RPO / RTO / SLO** | Meets targets across identified failure modes? | Drill reports and outage metrics |
| **Scaling** | Does scaling compute/storage/replicas disrupt or require rebalancing? | Load tests, benchmarks under load, capacity plans |
| **Security** | Operator/DB privileges, encryption, certificates, IAM, secret rotation? | RBAC review, policies, threat model, audit trail |
| **Observability** | Exposes metrics for replication lag, quorum, disk, backups, connections? | Dashboards, alerts, alert-response drills |
| **Upgrades** | Are engine/Operator/CRD and schema upgrades safe? | Upgrade rehearsals, compatibility/rollback plans |
| **DR / Exit** | Can data recover outside cluster/provider or migrate platforms? | Export/restore/migration tests and measured duration |
| **Support / TCO** | Who is on-call, what are response times and full costs? | Support SLA, cost model, responsibility matrix |

### 10.1. Specific Questions for an Operator

- Are the CRDs and controller actively maintained with clear patching and support lifecycles?
- Are ClusterRole/ServiceAccount scopes overly broad for namespace needs?
- Do Custom Resource `status.conditions` clearly explain reconciliation, backups, and failovers?
- What happens if the controller stops for an hour, or if a webhook fails?
- How does the Operator manage StatefulSets/Services/Secrets, and can out-of-band changes break it?
- Have backup/restores been tested **outside** a running Operator cluster?
- Are CRD/Operator/engine upgrade schedules documented, along with reversibility after schema changes?

### 10.2. Specific Questions for a Managed Service

- Which **HA tier, region, and configuration** does the SLA cover?
- Are backup retention and PITR billed separately, and can you restore to another project/account/region?
- During failover, how do endpoints/DNS/connection pools and in-flight transactions behave?
- What limits apply to connection counts, IOPS, storage autoscaling, extensions, and superuser access?
- Can Kubernetes connect via private endpoints, CA-verified TLS, and automated secret rotation?
- Where are data/backups/logs stored, and what is the data-deletion policy after service termination?
- If an account is locked or a region fails, is there an independent recovery path?
- To leave the provider, what export methods, downtime windows, and egress costs apply?

## 11. Operational Ownership and Runbooks After Choosing a Solution

A technical choice only holds value when **who does what during an incident** is documented. A simple RACI for the three approaches can look like this:

| Task | Self-managed StatefulSet | In-cluster Operator | Managed service |
| --- | --- | --- | --- |
| App schemas / queries / data integrity | App/DBA team | App/DBA team | App/DBA team |
| Node / volume / CNI health | Platform team | Platform team | Provider for DB; platform team still manages app Kubernetes |
| Reconciliation, failover, membership | Self-managed DB team | Operator + DB/platform monitoring | Provider per contract + app team verifies |
| Backup policy / restore drills | DB team | DB team with Operator | Customer configures, provider supplies features; customer tests |
| Engine upgrades & compatibility | DB/app team | DB team + Operator owner | Provider coordinates platform; customer tests app |
| Secrets / IAM / RBAC management | Platform/security team | Platform/security + Operator owner | Platform/security + provider settings |
| Full-service DR & recovery | App/DB/platform teams | App/DB/platform teams | App team coordinates with provider; owns final plan |

Assign a **primary owner**, backup owner, documentation, required permissions, and alerting channels for each row. Never assume a provider is responsible for fixing slow application queries or bad schema changes.

### 11.1. Minimal Runbook for Data Incidents

1. **Triage:** unable to connect, query failures, replication lag, full disk, quorum loss, or cluster-wide outage? Record scope and timestamps.
2. **Protect correctness:** assess dual-primary write risk, corruption, or accidental deletion. Avoid mass restarts/scaling before understanding consensus.
3. **Observe:** DB status via native APIs, Operator/managed console, Pod/PVC/CSI, logs, events, replication, and client errors.
4. **Select remediation:** failover, single-replica rebuild, storage expansion, PITR restore, or rollback following rehearsed procedures.
5. **Verify:** read/write connectivity, data reconciliation, app transactions, replication lag, fresh backups, and restored SLOs.
6. **Document:** root cause, data loss (if any), actual RPO/RTO vs. targets, and preventive actions.

If a managed service has an outage, open a support ticket per contract while still checking in-cluster app state, DNS, credentials, NetworkPolicies, and connection pools; the same symptom ("cannot connect to database") can originate from either side.

### 11.2. Kubernetes Observability Must Pair with Database Observability

Typical read-only commands for StatefulSet/Operator clusters:

```bash
kubectl -n data get statefulsets,pods,pvc -o wide
kubectl -n data describe statefulset orders-db
kubectl -n data get events --sort-by=.metadata.creationTimestamp
kubectl -n data get pods -o wide
```

These show **illustrative syntax** for namespace `data` and StatefulSet `orders-db`; replace with actual names. With an Operator, also inspect the CRD's Custom Resources and controller logs/status per official documentation. If lacking RBAC rights, request appropriate read access; never use `cluster-admin` solely to view status.

States such as `Pod Ready`, `PVC Bound`, and `StatefulSet readyReplicas=3` only prove **the Kubernetes layer converged**, not that replication is synchronized, backups succeeded, or transactions are safely committed.

## 12. Applied Exercises and Architecture Decisions

### Exercise 1 — Is StatefulSet Enough?

A team deploys a PostgreSQL StatefulSet with `replicas: 3`, three PVCs, and a headless Service. All three Pods are `Running/Ready`. They declare they now have HA and backups. Identify at least five unproven assumptions, required verification tests, and who owns them.

**Hint:** Running a PostgreSQL instance per Pod does not form a replicated cluster. You must verify primary/replica roles, replication mode, failover, fencing, backups, and restores.

### Exercise 2 — Service-Level RPO/RTO

A payments system requires a 5-minute RPO and 15-minute RTO. A provider offers hourly snapshots without PITR on the chosen tier. An internal Operator can archive WALs and back up to object storage, yet restores have never been tested. Can either option be declared compliant? Which measurements or extra features do you need?

### Exercise 3 — Select Deployment Approach

For these three workloads, recommend raw StatefulSet, an Operator, or a managed service and explain why:

- Internal cache; data rebuilds in two minutes and brief downtime is acceptable.
- Production transactional database requiring multi-zone HA and PITR backups; team lacks 24/7 DBAs.
- Specialized database requiring extensions unsupported by managed providers, mandated to run on-prem with an experienced DBA team.

For each choice, list at least one **residual risk** and one pre-production validation test.

### Exercise 4 — Check PVC Misconceptions

StatefulSet `db` has Pod `db-0` on node A; node A fails. The replacement Pod sits `Pending` because the PVC can only attach in node A's zone. Does StatefulSet still keep the stable name? Why don't stable names/PVCs guarantee availability? What storage/topology changes should be evaluated?

### Exercise 5 — Draft an Architecture Decision Record (ADR)

Write a brief ADR following this structure:

```text
Decision: choose self-managed StatefulSet / Operator X / Managed Y
Context: data type, engine version, topology, and compliance constraints
Targets: SLO, RPO, RTO, workload, storage, and budget
Options: at least two choices with comparative evidence
Trade-offs: control, on-call load, cost, lock-in
Validation: failover, backup restore, upgrades, load tests
Operations: owners, runbooks, alerts, audits, rollback/migration
Exit criteria: conditions triggering a change of platform
```

**Pass criterion:** You do not cite Pod counts or PVC counts as sole evidence of HA, backups, or RPO/RTO compliance.

## 13. Key Takeaways

- **StatefulSet provides stable Pod and PVC identities** with ordered lifecycles; it does not automatically deliver replication, quorum, failover, PITR, or backups.
- **Operators bring data-operations knowledge into the reconcile loop**, yet features and reliability depend on the Operator, version, configuration, and administering team's skill.
- **Managed services offload part of infrastructure operations** per contract; schemas, queries, security, configuration, business-level recovery, and SLO verification remain customer responsibilities.
- **HA, replication, backups, and DR are distinct capabilities.** Always define failure modes, RPO/RTO, and test restores/failovers.
- **StorageClass, CSI, volume topology, networking, RBAC, and scheduling** all affect StatefulSet/Operator recoverability.
- **Choose based on evidence and clear ownership**, factoring in TCO, on-call burden, upgradability, support, and exit paths.
- Once requirements go beyond Pod lifecycles, **never simply increase StatefulSet replicas** and assume data is safe.

### References

- [Kubernetes — StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Operators](https://kubernetes.io/docs/concepts/extend-kubernetes/operator/)
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/)
- [Kubernetes — Pod Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
