# Reclaiming Lab Resources and Compiling Operational Evidence

A Kubernetes lab is not truly finished when an application returns HTTP 200 or a Deployment finishes rolling out. After experimenting with Pods, Services, Ingress/Gateway, PVCs, RBAC, and autoscaling, a cluster can still retain **billable resources, unneeded access permissions, IP/LB addresses, persistent data, Secrets, or custom resources**. Accidentally deleting shared components is even worse than leaving lab leftovers behind: the entire cluster can lose routing, storage, or orchestration capabilities.

Therefore, the final step of a lab is never simply `kubectl delete namespace ...`. Operators must **inventory resources, verify ownership, capture pre-deletion evidence, reclaim in dependency order, verify actual post-cleanup state, and produce an auditable report**. This exact discipline applies directly to production work: decommissioning applications, tearing down review environments, cleaning up post-release test artifacts, or closing incident drills.

This lab belongs to the **Hands-on Lab** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects Pods, Deployments, Services, networking, storage, scheduling, RBAC, autoscaling, and observability under **desired-state** and **safe-operations** principles.

> **Scope of this guide:** This is an instructional runbook, not output captured from a live cluster. Namespace, application, controller, and address names below are examples. Never execute deletion commands without confirming exact context, ownership, and environment data policies.

## 1. Objectives and Acceptance Criteria

After this lesson, you will be able to:

- Determine the resource scope of a lab using namespaces, manifests/GitOps, labels, UIDs, `ownerReferences`, and creation evidence.
- Distinguish **namespaced**, **cluster-scoped**, controller-generated, and **external (off-cluster)** resources.
- Collect pre-cleanup application evidence: Deployment, Pod, Service/EndpointSlice, Ingress or Gateway/HTTPRoute, autoscaling, storage, Events, and live requests.
- Establish a safe reclamation sequence across routes, workloads, dependencies, volumes, namespaces, and infrastructure resources.
- Identify **do-not-delete** conditions: unbacked-up PVC/PV data, shared CRDs, active managing controllers, nodes in maintenance, unresolved finalizers, or shared namespaces.
- Verify no lab resources, stray exposed endpoints, or unintended billing remain, while leaving shared resources unharmed.
- Write a post-cleanup report including timeline, verification commands, expected vs. actual outputs, changes, blockers, and post-check evidence.

**Lab PASS criteria:**

1. Pre-cleanup resource inventory with ownership evidence and deletion impact.
2. Evidence that the application was tested prior to cleanup (or clear explanation why testing was not possible).
3. In-scope resources removed accurately; retained resources preserved intact.
4. For PVCs, snapshots, LoadBalancers, or cloud services, **actual data and infrastructure states verified**—not merely `kubectl delete` output.
5. Post-cleanup report noting timestamps, context, evidence, and any open follow-ups assigned to responsible owners.

Never declare PASS merely because a namespace returns `NotFound` while a `Retain` PersistentVolume, cloud load balancer/IP, or database remains unaccounted for.

## 2. Practice Model and Ownership Boundaries

Suppose you previously deployed a web app inside a dedicated namespace `k8s-publish-lab`, containing:

- Deployment `web-echo` with two nginx Pods;
- Service `web` of type `ClusterIP`;
- **One of two options**: Ingress `web` or Gateway `web-gateway` plus HTTPRoute `web-route`;
- Secret `web-tls` if HTTPS was tested;
- Possibly ConfigMaps, ServiceAccounts, NetworkPolicies, HPA, PDBs, and other lab test objects;
- By default, this app has no PVC. If you extended the lab with a PVC, handle storage separately.

**This is an illustrative model**, not an assertion of what exists on your cluster. Always inspect the live cluster inventory before deleting. If an earlier lab used another namespace, replace **every** namespace reference in commands and verify ownership.

### 2.1. Resource Dependency Diagram

```mermaid
flowchart TD
    USER["Client / DNS"] --> EDGE["Ingress / Gateway data plane"]
    EDGE --> ROUTE["Ingress or HTTPRoute"]
    ROUTE --> SVC["Service web"]
    SVC --> EPS["EndpointSlice"]
    EPS --> POD["Pods of Deployment web-echo"]
    DEP["Deployment"] --> RS["ReplicaSet"] --> POD
    HPA["HPA (if any)"] -. "scales replicas" .-> DEP
    PDB["PDB (if any)"] -. "limits voluntary eviction" .-> POD
    POD --> PVC["PVC / PV (if any)"]
    ROUTE -. "handled by class/controller" .-> SHARED["Shared IngressClass / GatewayClass / controller"]
    EDGE --> CLOUD["External LoadBalancer / DNS / IP / firewall"]
```

Key distinction: **deleting a lab route** does not entitle you to delete shared controllers/classes. **Deleting a Deployment** triggers Kubernetes garbage collection on its owned ReplicaSets/Pods, yet Services, HPAs, PDBs, ConfigMaps, Secrets, PVCs, or external cloud resources can linger. Never mistake every line in the diagram for an `ownerReference` or automatic garbage collection.

### 2.2. Four Ownership Categories

| Category | Examples | Default decision |
| --- | --- | --- |
| **Lab-owned, namespaced** | Self-created Deployment `web-echo`, Service `web`, Ingress `web`, HTTPRoute `web-route`, Secret `web-tls`. | Reclaim using exact manifests/objects after confirming owner and retention. |
| **Lab-owned with persistent data/state** | Dedicated PVC, VolumeSnapshot, key-bearing Secrets, test databases. | **Stop** until keep/delete decision, backups if needed, and impact are confirmed. |
| **Shared or cluster-scoped** | IngressClass, GatewayClass, CRDs, StorageClasses, CSI drivers, Ingress/Gateway controllers, ClusterRoles, nodes. | **Do not delete** during lab namespace cleanup without explicit cluster-wide authorization and plan. |
| **External to Kubernetes** | Cloud LoadBalancers, public IPs, DNS records, firewall rules, buckets, managed databases. | Verify owner, billing, and provider APIs; deleting Kubernetes objects is not always sufficient. |

Labels like `app.kubernetes.io/part-of=k8s-learning-lab` help inventorying, yet **labels do not prove ownership by themselves**. Others may share namespaces or reuse labels; cross-check Git/IaC, manifests, creation timestamps, lab tickets, annotations, and platform team confirmation.

## 3. Safety Rules Before Any Mutating Command

### 3.1. Verify Context and Environment

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl auth can-i get namespaces
kubectl auth can-i delete deployments -n k8s-publish-lab
kubectl auth can-i delete services -n k8s-publish-lab
```

`can-i` answers about **API permissions**, not whether you are **organizationally authorized** to delete those objects. Confirm whether the cluster is lab/staging vs. production, verify maintenance windows, approvers, and confirm the namespace belongs strictly to your lab.

If managing multiple kubeconfigs/contexts, pass `--context VERIFIED_CONTEXT` on every command. Never combine `--all-namespaces` with delete commands; `-A` in this guide is strictly for **read-only inventory** where RBAC allows.

### 3.2. Verify Namespace and Labels

```bash
kubectl get namespace k8s-publish-lab --show-labels
kubectl get namespace k8s-publish-lab -o yaml
kubectl get resourcequota,limitrange -n k8s-publish-lab
```

Inspect `metadata.name`, `uid`, creation timestamp, labels/annotations, `status.phase`, and quota policies. **UID is valuable** to spot whether a namespace with the same name was deleted and recreated: identical names do not mean identical objects.

If the namespace does not exist, do not run `kubectl delete namespace` again and call it done. Verify whether it was cleaned up earlier, whether cluster-scoped/cloud leftovers exist, and capture proper historical evidence.

### 3.3. Actions Prohibited by Default in the Lab

- Never run `kubectl delete all --all -A`, delete all namespaces, or "wipe everything to start clean."
- Never delete `IngressClass`, `GatewayClass`, `CustomResourceDefinition`, `StorageClass`, system namespaces, controllers, CSI/CNI, or cluster-wide RBAC merely because you tested with them.
- Never run `kubectl delete node`, `drain`, `uncordon`, or strip node taints unless explicitly assigned that node and maintenance state is confirmed.
- Never delete PVCs/PVs/VolumeSnapshots before confirming retention, reclaim policy, and owner.
- Never force-delete Pods/namespaces with `--force --grace-period=0` or manually strip finalizers to push through stuck deletions.
- Never uninstall controllers/operators while CRs with finalizers, conversion webhooks, or protected data still exist.
- Never manually delete GitOps/Helm-managed resources while ignoring the **source of truth**: controllers will recreate or mis-prune them.

If any condition is unclear, the right status is **BLOCKED / NEEDS_REVIEW**, never forcing deletions to check off a list.

## 4. Collecting Evidence **Before** Cleanup

Order matters: key evidence disappears once Deployments/Pods/Ingresses are deleted. Capture operational state and live request results **first**, then proceed to deletion.

### 4.1. Establish Timestamps and Verification Session Identity

```bash
# Example command on shells supporting date -u
date -u +"%Y-%m-%dT%H:%M:%SZ"
kubectl config current-context
kubectl get namespace k8s-publish-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.metadata.creationTimestamp}{"\n"}'
```

Also record operator name or automation ID (per security policy), change/ticket ID, lab purpose, and authorized cluster identifier. Standardize timestamps in **UTC**, noting local timezone if used alongside.

### 4.2. Snapshot Workloads and Namespaced Objects

```bash
kubectl get deployment,replicaset,pod -n k8s-publish-lab -o wide
kubectl get service,endpointslice,ingress -n k8s-publish-lab -o wide
kubectl get configmap,secret,serviceaccount -n k8s-publish-lab
kubectl get networkpolicy,hpa,pdb -n k8s-publish-lab
kubectl get job,cronjob -n k8s-publish-lab
kubectl get pvc -n k8s-publish-lab -o wide
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

Some queries return `No resources found`, or `Forbidden` if lacking permissions. A `Forbidden` error **does not prove** resources are absent; document permission gaps in the report. Never export Secret contents or credential-bearing env vars into public reports.

If the cluster supports Gateway API:

```bash
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl get gateway,httproute -n k8s-publish-lab -o wide
```

If other extensions exist, identify CRDs and **query exact kinds**; never assume `kubectl get all` lists CRs. If `Gateway`/`HTTPRoute` do not exist on the API Server, note that the Gateway branch is absent/unused rather than installing CRDs just to make commands run.

### 4.3. Capture Deployment, Pod, and Service Status

```bash
kubectl get deployment web-echo -n k8s-publish-lab
kubectl describe deployment web-echo -n k8s-publish-lab
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get service web -n k8s-publish-lab -o yaml
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web -o yaml
```

For the 2-replica sample app, expect `READY 2/2`, Ready Pods, matching Service selector, and populated EndpointSlice backends. Record **actual observed values** in the report—never write "PASS" simply because `kubectl get` returned exit code 0.

To verify Service health where port-forward is allowed, in Terminal A:

```bash
kubectl port-forward -n k8s-publish-lab service/web 18080:80
```

In Terminal B:

```bash
curl -i --max-time 10 http://127.0.0.1:18080/
```

This tests the **Service/backend** via a debug tunnel. It does not prove Ingress/Gateway or public DNS works.

### 4.4. Capture Ingress or Gateway Evidence

If the lab used Ingress:

```bash
kubectl get ingress web -n k8s-publish-lab -o yaml
kubectl describe ingress web -n k8s-publish-lab
kubectl get ingressclass
```

If the lab used Gateway API:

```bash
kubectl get gateway web-gateway -n k8s-publish-lab -o yaml
kubectl get httproute web-route -n k8s-publish-lab -o yaml
kubectl get gatewayclass
```

For HTTPRoute, inspect `status.parents[].conditions` (such as `Accepted`, `ResolvedRefs`). For Gateway, inspect `Accepted`, `Programmed`, listener conditions, and `status.addresses` where populated. **Accepted conditions do not replace live request testing.**

Once `ENTRY_HOST_OR_IP` is verified as the real Ingress/Gateway data plane address and the lab endpoint serves HTTP:

```bash
curl -i --max-time 10 \
  -H 'Host: demo.example.test' \
  http://ENTRY_HOST_OR_IP/
```

For HTTPS, check the **SNI** hostname, certificate, CA, and DNS; overriding the HTTP `Host` header alone will not resolve certificate errors. Record status code, timestamp, hostname, route/backend, and a **summary** of the response with cookies/tokens/PII stripped. `ENTRY_HOST_OR_IP` is a placeholder; do not run literally.

### 4.5. Capture Rollout, Events, and Resource Usage Evidence

```bash
kubectl rollout status deployment/web-echo \
  -n k8s-publish-lab --timeout=120s
kubectl rollout history deployment/web-echo -n k8s-publish-lab
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

If Metrics Server is available:

```bash
kubectl top pod -n k8s-publish-lab --containers
```

`kubectl top` is a point-in-time snapshot, not proof of stability over the full lab lifecycle. Where dashboards exist, capture CPU/RAM trends, restarts, HTTP errors, latency, GC, or HPA events per lab scope. Kubernetes Events have a finite retention window and are not long-term audit logs; gather them before deleting objects.

## 5. Inventorying What `kubectl get all` Does Not Show You

`kubectl get all -n NAMESPACE` covers a narrow set of resource types and **is not a full resource inventory**. A namespace can look "empty" under `get all` while still holding Secrets, ConfigMaps, PVCs, NetworkPolicies, RoleBindings, custom resources, or finalizers.

### 5.1. Checklist of Specific Resource Categories

| Category | Examples | Why check before deleting? |
| --- | --- | --- |
| Workloads | Deployment, StatefulSet, DaemonSet, Job, CronJob, bare Pods | May keep spawning Pods/writing data; Jobs/CRs can have off-cluster effects. |
| Networking | Service, Ingress, Gateway, HTTPRoute, NetworkPolicy | May keep publishing LBs/DNS or network rules; shared controllers must stay intact. |
| Config / identity | ConfigMap, Secret, ServiceAccount, Role, RoleBinding | May hold credentials/certs or grant permissions no longer needed. |
| Availability / scaling | HPA, PDB | May keep scaling targets or blocking evictions while workloads exist. |
| Storage | PVC, PV, VolumeSnapshot, VolumeSnapshotContent | Holds data, reclaim/deletion policies, and storage costs not guaranteed to vanish with namespace deletion. |
| API extensions | CRD, CR, operators, admission/conversion webhooks | Deleting a CRD destroys every CR of that kind cluster-wide; finalizers can stall deletion. |
| Node / platform | Node cordons/taints, IngressClass, GatewayClass, StorageClass, ClusterRole | Usually shared across teams; outside lab app cleanup scope. |
| External / cloud | Load balancers, public IPs, DNS, object storage, databases, firewalls | Cannot confirm cleanup solely from Kubernetes API responses. |

### 5.2. Discovering Unlisted Resource Types

To see what namespaced or cluster-scoped resource types the cluster provides:

```bash
kubectl api-resources --namespaced=true --verbs=list -o name
kubectl api-resources --namespaced=false --verbs=list -o name
```

This is **API discovery**, not confirmation that instances exist or that you have permission to list all of them. Never write scripts blindly deleting every discovered kind; many APIs belong to operators/providers with special semantics. Use discovery for **targeted inventory checks**, paired with manifests/Helm/GitOps and controller ownership.

### 5.3. Ownership Evidence per Object

For any resource suspected to belong to the lab:

```bash
kubectl get deployment web-echo -n k8s-publish-lab \
  -o jsonpath='{.metadata.name}{"\t"}{.metadata.uid}{"\n"}'
kubectl get deployment web-echo -n k8s-publish-lab \
  --show-labels
kubectl describe deployment web-echo -n k8s-publish-lab
```

Check `metadata.ownerReferences`, labels/annotations, Git/Helm source, and accountable owner. For child Pods/ReplicaSets created by a Deployment, the **owner UID** distinguishes them from a recreated Deployment with the same name.

If ownership of a resource is unclear, mark it **REVIEW** rather than deleting it merely because its name includes `lab` or `demo`.

## 6. Classifying Data Before Reclaiming Storage

**This is a mandatory decision gate** whenever a lab involves PVCs, snapshots, or databases. Even test data may be required as evidence in reports or serve as input to a subsequent lab.

### 6.1. Inspect Reclaim and Retention Policies

```bash
kubectl get pvc -n k8s-publish-lab -o wide
kubectl get pv -o wide
kubectl get storageclass

# Replace PVC_NAME and PV_NAME with confirmed lab-owned objects
kubectl get pvc PVC_NAME -n k8s-publish-lab -o yaml
kubectl get pv PV_NAME -o yaml
```

Record:

- Which namespace owns the PVC? Is it managed by StatefulSet `volumeClaimTemplates` or an operator?
- Which PV is `Bound` to it? Is `persistentVolumeReclaimPolicy` `Delete` or `Retain`?
- Are there `VolumeSnapshots`, database backups, or WAL/PITR archives to keep?
- Which CSI volume backs it, and does it depend on zone/account/KMS or another controller?
- Do lab docs and the owner specify **destroy data**, **retain data**, or **undecided**?

With `Delete`, deleting the PVC and releasing the PV **can trigger deletion of the real backend volume** by the provisioner, possibly asynchronously. With `Retain`, the PV enters `Released` while backend data persists, requiring owner management/reclamation per runbook. **Never infer "data deleted" merely because the PVC object vanished.**

StatefulSets also support PVC retention policies governing scaling/deleting on newer versions; never assume deleting a StatefulSet always deletes PVCs or always keeps them.

### 6.2. Decisions Across Three Data States

| Data disposition | Operational decision | Verification criterion |
| --- | --- | --- |
| **Keep** for recovery or later labs | Do not delete PVC/PV/snapshots without an approved retention runbook. If migrating, use verified backup/migration. | Data/backups remain accessible; owner and retention window documented. |
| **Delete** per approved policy | Delete exact lab objects in controller/CSI order; verify backend resources afterward. | PVC/PV, snapshots, and cloud volumes handled properly; no unexpected billing remains. |
| **Unclear** or insufficient permissions to check | **BLOCKED: DATA_RETENTION_UNCONFIRMED**. | Accountable owner signs off on retention/backups before proceeding. |

Never run `kubectl delete pvc --all` or `kubectl delete pv --all` in a lab. Both risk destroying out-of-scope data.

### 6.3. Snapshots Do Not Replace Complete Backups

VolumeSnapshots protect only volume bytes per CSI/backend capabilities; they do not automatically guarantee app consistency or capture Secrets, Kubernetes manifests, object storage, or queues. Proving recoverability requires a **restore test** verifying both data and business functionality.

For operator-managed database custom resources, **deleting a CR** may cause the operator to delete PVCs or cloud databases. Deleting a **CRD** deletes every CR of that kind across the cluster. Never remove shared CRDs or operators in a lab just because one CR is no longer needed.

## 7. Planning Reclamation in Dependency Order

A cleanup plan should name an approver, data disposition, execution order, exact delete commands, and stop conditions. There is no need to delete an entire namespace if multiple teams share it.

```mermaid
flowchart TD
    A["Preflight: context + ownership"] --> B["Capture evidence: workload + route + requests"]
    B --> C{"Shared data or resources present?"}
    C -->|"Unverified"| STOP["BLOCKED: review retention / owner"]
    C -->|"Verified"| D["Pause GitOps/automation per runbook"]
    D --> E["Unpublish: lab-owned Ingress/HTTPRoute"]
    E --> F["Delete lab-owned Gateway if private; workload / Service"]
    F --> G["Clean exact namespaced config, HPA, PDB, RBAC"]
    G --> H{"Safe to delete PVC / snapshot / cloud resource?"}
    H -->|"No"| KEEP["Record retention + owner, preserve data"]
    H -->|"Yes"| I["Delete exact storage resource, verify backend"]
    I --> J["Check leftovers/finalizers/cloud billing"]
    KEEP --> J
    J --> K{"Namespace exclusively lab-owned?"}
    K -->|"Yes, no data to keep"| L["Delete namespace after confirmation"]
    K -->|"No"| M["Keep namespace; verify only lab resources gone"]
    L --> N["Post-cleanup report"]
    M --> N
```

**Practical ordering:** if a workload still processes transactions or writes to a database, stop inbound traffic and complete flushing/backups per app procedures before deleting Pods or PVCs. Deleting the route first cuts off new external requests, yet does not automatically finish in-flight connections, background jobs, or queue consumers. Ensure graceful shutdown and workload-specific checks.

### 7.1. Reclamation Decision Matrix

| Assumed object | Owner | Planned action | Preconditions | Verification |
| --- | --- | --- | --- | --- |
| Ingress `web` **or** HTTPRoute `web-route` | Lab | Delete first to stop serving lab route. | Request/status evidence saved; no other tenant shares the route. | Object absent; Host requests no longer hit lab app after controller sync. |
| Gateway `web-gateway` | Lab, if self-created | Delete after HTTPRoute. | No other HTTPRoute references this Gateway. | Gateway absent; private data-plane address released per controller. |
| IngressClass/GatewayClass/controller | Platform | **Keep.** | Not lab-owned. | Class/controller remains healthy for other apps. |
| Deployment `web-echo` | Lab | Delete once observations end. | No active requests/jobs; needed logs/Events saved. | Lab Deployment/ReplicaSet/Pods gone. |
| Service `web` | Lab | Delete after unpublishing. | No authorized consumers remain. | Service and managed EndpointSlices gone. |
| Secret `web-tls` | Lab, if self-created | Delete when unused and re-issuable. | Holds no other team's credentials; no Gateway/Ingress references it. | Lab Secret gone; no keys leaked in reports. |
| HPA/PDB/NetworkPolicy/ServiceAccount/RoleBinding | Lab if self-created | Reclaim by exact list. | Not shared across apps; evidence saved. | Lab objects gone. |
| PVC/PV/snapshot | Verify first | **Keep or delete separately per retention.** | Backups, reclaim/deletion policy, permissions, and approval. | Storage objects and backend bytes match decision. |
| Namespace `k8s-publish-lab` | Lab if dedicated and exclusive | Delete **last** when safe. | No remaining data/resources to keep and no other owners. | Namespace `NotFound`; no assigned external leftovers. |

## 8. Practicing **Selective** Reclamation of a Web Application

Commands in this section are **example patterns**. Apply them manually based on your verified inventory. Never run both Ingress and Gateway steps if you used only one. Never delete resources managed by GitOps/Helm without updating the managing source first.

### Step 1: Lock Scope and Announce End of Test Service

Record context, namespace, exact object names/UIDs, and user list. Announce lab completion and verify no critical requests/Jobs are running. Under GitOps, update the source config or pause sync/prune via organization-approved mechanisms so deleted objects are not recreated.

Capture **before-state evidence**: Pod Ready status, route status, Service EndpointSlice, and `curl` output. If a check failed, record "FAIL pre-cleanup" rather than deleting to erase tracks.

### Step 2: Remove the Route on Your Chosen Branch

If you used Ingress and verified `web` belongs to the lab:

```bash
kubectl delete ingress web -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get ingress web -n k8s-publish-lab --ignore-not-found
```

If you used Gateway API and both HTTPRoute/Gateway belong to the lab:

```bash
kubectl delete httproute web-route -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get httproute web-route -n k8s-publish-lab --ignore-not-found

# Delete Gateway ONLY if dedicated to the lab with no shared routes
kubectl delete gateway web-gateway -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl get gateway web-gateway -n k8s-publish-lab --ignore-not-found
```

**Note:** API deletion of an object does not prove the controller finished tearing down listeners, cloud LBs, public IPs, or DNS. Check controller/Gateway status as permitted, provider addresses, and sync times. For platform-managed shared Gateways, **delete only your lab HTTPRoute**, never the Gateway.

### Step 3: Delete Lab Workload and Service

Once confirmed no users or transactions remain:

```bash
kubectl delete deployment web-echo -n k8s-publish-lab \
  --wait=true --timeout=120s
kubectl delete service web -n k8s-publish-lab \
  --wait=true --timeout=120s

kubectl get deployment web-echo -n k8s-publish-lab --ignore-not-found
kubectl get service web -n k8s-publish-lab --ignore-not-found
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web
```

`--wait=true` waits for deletion of the targeted object, **not guaranteeing** all child/controller/cloud cleanups finished. If Pods stick in `Terminating`, inspect `finalizers`, grace periods, kubelet/node health, and controllers instead of forcing `--force`. Deployment garbage collection can take time; verify the ReplicaSet/Pods owned by that Deployment UID are gone.

`kubectl get ... --ignore-not-found` prints nothing when absent. Explicitly write **NotFound/absent** in your report rather than relying on blank output alone; cross-check object UIDs, Events, and relevant external systems.

### Step 4: Clean Up Secondary Objects Only If Verified Lab-Created

For instance, if the lab created Secret `web-tls` and you confirmed it is unshared:

```bash
kubectl get secret web-tls -n k8s-publish-lab --ignore-not-found
kubectl delete secret web-tls -n k8s-publish-lab \
  --ignore-not-found
```

Likewise, if the lab created ConfigMaps, HPAs, PDBs, ServiceAccounts, Roles, or NetworkPolicies, delete them by **exact kind/name** or reviewed source manifest. Never run `delete --all` in a shared namespace. Never delete the `default` ServiceAccount, controller RBAC, or platform-provisioned Secrets you do not own.

A leftover HPA will keep trying to scale a missing target; include HPAs alongside their targets in cleanup. A leftover PDB may reflect stale disruption counts; delete it once confirmed no other workload matches its selector.

### Step 5: Handle Storage and External Resources **Per Data Decision**

If inventory shows zero lab PVCs/snapshots/databases, record **N/A — not created** and run no storage deletions. If present:

1. Inspect PVC/PV/VolumeSnapshot and policies first; record UIDs, protected volume handles, and owners.
2. Verify backup consistency, snapshot retention, encryption/KMS, RPO/RTO requirements, and retention duration.
3. When retention requires **keep**, document owner and ongoing management; **do not delete the namespace** without a plan to preserve or migrate needed namespaced objects.
4. When retention approves **delete**, run storage/DB runbook commands targeting exact names, then verify backend volumes/snapshots/cloud IDs are gone or within retention policy.
5. If CSI/controllers fail or a PV turns `Released`, reconcile with the provider rather than editing finalizers/`reclaimPolicy` to mask issues.

**Safety stop:** This guide intentionally omits a default `kubectl delete pvc ...` example because deleting storage can destroy data irreversibly. Run destructive storage commands only after classifying data and obtaining approval.

### Step 6: Evaluate Namespace Last

If `k8s-publish-lab` was created exclusively for this lab, holds no data/resources to keep, and was checked for other objects, you may reclaim it:

```bash
# Additional inventory before deleting namespace
kubectl get all -n k8s-publish-lab
kubectl get configmap,secret,serviceaccount,role,rolebinding \
  -n k8s-publish-lab
kubectl get pvc,networkpolicy,hpa,pdb -n k8s-publish-lab

# ONLY after confirming exclusive lab ownership and all retention checks
kubectl delete namespace k8s-publish-lab \
  --wait=true --timeout=180s
kubectl get namespace k8s-publish-lab --ignore-not-found
```

The list above does not cover every CR: if operators, Gateway API, or custom resources exist, inspect via API discovery and corresponding manifests **before deleting the namespace**. Deleting a namespace affects every namespaced resource inside it—even ones hidden from your `list` permissions.

If another team owns or shares the namespace, **keep the namespace** and delete only verified lab objects. Never "rename" or recreate a namespace to bypass ownership boundaries.

## 9. Post-Check: Proving Cleanup Succeeded

### 9.1. Reconcile Kubernetes API State

If the namespace was retained:

```bash
kubectl get deployment web-echo -n k8s-publish-lab --ignore-not-found
kubectl get service web -n k8s-publish-lab --ignore-not-found
kubectl get pods -n k8s-publish-lab -l app=web-echo -o wide
kubectl get endpointslice -n k8s-publish-lab \
  -l kubernetes.io/service-name=web
```

Also inspect Ingress **or** Gateway/HTTPRoute matching your branch, plus lab Secrets/configs/HPAs/PDBs/RBAC. If the namespace was deleted, check:

```bash
kubectl get namespace k8s-publish-lab --ignore-not-found
```

**Do not keep listing resources inside an already-deleted namespace and treat `namespace not found` as independent proof each resource was verified.** Prove cleanup through your pre-deletion inventory, deletion records, infrastructure status, and end-to-end report.

### 9.2. Verify Endpoints and DNS/LB

After route deletion and controller sync:

- Requests with `Host: demo.example.test` to the old entry point must no longer reach the **lab application**.
- On shared entry points, the proxy/Gateway may return `404`, `421`, or a default route response; exact HTTP code is not fixed.
- If the entry point belonged exclusively to a lab Gateway/Ingress, the controller/cloud provider may need time to release the listener/LB/IP; check provider APIs or managed resource tables too.
- External DNS records or client DNS caches may persist outside Kubernetes; have infrastructure owners confirm cleanup.
- Never stop or delete shared controllers just to make lab requests fail—doing so disrupts other services.

If a lab TLS Secret was used, confirm certificates/keys were handled per policy with no dangling references. Never save private keys in evidence.

### 9.3. Verify Storage and Cost

For PVCs/PVs/snapshots/DBs/cloud resources listed in inventory:

| Post-check question | Required evidence |
| --- | --- |
| Did PVCs disappear as planned? | Kubernetes object and specific UID/claim absent, or custody transferred. |
| Was PV `Delete` or `Retain`? | Pre-deletion reclaim policy, post-deletion PV status, and real backend volume status. |
| Were VolumeSnapshots handled properly? | Snapshot/VolumeSnapshotContent and backend snapshot state per `deletionPolicy`/retention. |
| Are LoadBalancers/IPs still incurring cost? | Provider resource ID/status, owner/cost tags, billing, or post-wait inventory report. |
| Is retained data still recoverable? | Backup/restore drill, owner, location, KMS key, and retention schedule. |
| Were operator/cloud resources orphaned? | External IDs, audit/control-plane logs, backend inventory, and owner sign-off. |

Cloud post-checks can lag due to async API/billing updates. Mark **PENDING_VERIFICATION** with an owner and check deadline rather than declaring "zero cost left" without evidence.

### 9.4. Confirm Shared Infrastructure Remains Healthy

Good cleanup doesn't just delete the right items; it **leaves everything else unharmed**. Verify the health of Ingress/Gateway controllers, CSI/StorageClass, nodes, system namespaces, and adjacent services **within approved permissions and impact limits**. Never run heavy load tests or cluster-wide scans just "to be sure" if disallowed.

If the lab cordoned nodes, added taints, or altered NetworkPolicies/ClusterRoles, consult your **pre-change snapshot** to revert accurately. Never uncordon a node by guessing: someone else may have cordoned it for maintenance. Restoring unclear node state is a separate change.

## 10. When Cleanup Fails: Investigate Instead of Force-Deleting

### 10.1. Namespace Stuck in `Terminating`

**Symptom:** `kubectl delete namespace` hangs or times out.

**Possible causes:** CRs holding unhandled finalizers, broken API discovery due to extension/webhook, uncleaned PVC/VolumeAttachments, stopped controllers, or protected objects blocking deletion.

**Investigation:**

```bash
kubectl describe namespace k8s-publish-lab
kubectl get namespace k8s-publish-lab -o yaml
kubectl get events -n k8s-publish-lab \
  --sort-by=.metadata.creationTimestamp
```

Read `status.conditions` on the namespace, specifically discovery, remaining resources, and finalizer reasons. Locate lingering resource types using API discovery and controller logs.

**Never** directly strip `spec.finalizers` via the `/finalize` subresource just to make the Namespace disappear. Forcing finalization leaves orphaned cloud/backend resources, especially when CRDs/controllers are broken.

### 10.2. Pod Refuses to Disappear

**Symptom:** Deployment is deleted, yet a Pod stays in `Terminating`.

**Investigation:** check Pod `deletionTimestamp` and finalizers; check if kubelet/node is `Ready`; check runtime/storage detach; check long `terminationGracePeriodSeconds` or stuck processes; verify `ownerReferences`.

If a node lost connectivity, force-deleting the Pod in the API breaks visibility while the old process/volume on the node may still be running. For stateful workloads, premature replacement risks **split-brain dual writers**. Forceful steps belong in specific recovery runbooks, not routine cleanup.

### 10.3. Resources Recreated by GitOps or Helm

**Symptom:** Deleting a Service/Ingress makes it reappear moments later.

**Cause:** the source of truth still declares the object; GitOps reconcilers, Helm controllers, or operators enforce desired state.

**Action:** locate the owning app/release and manifest source; update or pause sync/prune per organizational workflow, using new UIDs to recognize recreated objects. Never loop `kubectl delete` endlessly or delete platform controllers.

### 10.4. CR Deletion Blocked by Finalizer

**Symptom:** CR shows `deletionTimestamp` and `finalizers` indefinitely.

**Cause:** the operator needs to clean up cloud resources, snapshots, or external databases, yet lacks permissions, hits backend errors, or was already uninstalled.

**Action:** review cleanup contracts, controller logs, backups, and retention; restore a compatible controller if appropriate to process the finalizer. Never strip finalizers blindly and orphan data or credentials.

### 10.5. PVC Deleted Yet Cloud Volume Remains

**Symptom:** PVC is `NotFound`, yet PV is `Released` or the provider still shows a disk.

**Cause:** `Retain` PV, slow/failing CSI provisioner, PV finalizer, orphaned resource, or cloud retention policy.

**Action:** match PV UID, storage handle, `reclaimPolicy`, CSI logs, and cloud owner. Delete backend disks/volumes only after confirming the exact resource and that data destruction is approved.

### 10.6. Ingress or Gateway Gone Yet LB/IP Remains

**Symptom:** Kubernetes route deleted, yet cloud console still lists a load balancer, public IP, or DNS record.

**Cause:** async controller/provisioner cleanup, retention config, finalizers, mismatched owner tags, or an LB provisioned independently outside Kubernetes.

**Action:** trace ownership via tags/annotations and resource IDs, inspect controller/provisioner health, and check whether the infra is shared vs. lab-only. Never delete an LB just because a hostname resembles the lab name; multiple routes/tenants may share it.

### 10.7. Insufficient Permissions to Inspect Remaining State

**Symptom:** `kubectl get pv` or reading ClusterRoles/CRDs returns `Forbidden`.

**Action:** document RBAC scope limits and escalate verification to cluster admins; never ask for `cluster-admin` or assume resources are clean. Accurate reports distinguish **verified evidence from unverified gaps**, rather than claiming absolute completion.

## 11. Operational Evidence Report Template

A strong lab report answers: **what was done, where, when, why, before/after state, and who owns remaining follow-ups?**

### 11.1. Short Report Template

```markdown
# Kubernetes Lab Reclamation Report

## Metadata
- Lab / change ID: <ID>
- Cluster / context: <VERIFIED_CONTEXT>
- Namespace / UID: <NAMESPACE> / <UID>
- Operator: <OWNER_OR_AUTOMATION>
- Start / end UTC time: <UTC_START> / <UTC_END>
- Objective: Reclaim lab resources; retain/delete data per policy

## Scope and Data Decisions
| Resource kind/name | Namespace | Owner | Keep/Delete | Reason | Evidence |
|---|---|---|---|---|---|
| Deployment/web-echo | k8s-publish-lab | Lab | Delete | Lab complete | <ref> |
| Service/web | k8s-publish-lab | Lab | Delete | No backends left | <ref> |
| Ingress/web OR HTTPRoute/web-route | k8s-publish-lab | Lab | Delete | Unpublish route | <ref> |
| IngressClass/GatewayClass | cluster | Platform | Keep | Shared | <ref> |
| PVC/volume (if any) | <scope> | <owner> | <decision> | <retention> | <ref> |

## Pre-Reclamation Evidence
- Deployment Ready / desired: <ACTUAL>
- Service / EndpointSlice: <BACKEND_COUNT_AND_STATUS>
- Ingress / Gateway conditions: <STATUS_OR_NA>
- HTTP / TLS smoke test: <TIME, HOST, STATUS, EXPECTED_BACKEND>
- HPA / PDB / Events / metrics: <SUMMARY_OR_NA>

## Action Timeline
| UTC Time | Action | Exact Target | Outcome | Log / evidence ref |
|---|---|---|---|---|
| <T1> | Delete lab route | <KIND/NAME> | <RESULT> | <REF> |
| <T2> | Delete workload/service | <KIND/NAME> | <RESULT> | <REF> |
| <T3> | Verify storage/cloud | <RESOURCE_IDS> | <RESULT> | <REF> |

## Post-Reclamation Evidence
- Lab resources in API: <ABSENT/RETAINED/BLOCKED>
- Namespace: <DELETED/RETAINED/TERMINATING>
- Lab endpoint: <NOT_ROUTED/UNVERIFIED>
- PV / PVC / snapshot / cloud cost: <CLEAN/RETAINED/PENDING>
- Shared controllers / nodes: <UNAFFECTED/UNVERIFIED>

## Conclusion
- STATUS: PASS / PARTIAL / BLOCKED
- Unverified conditions: <NONE_OR_LIST>
- Risks / open items: <RISK>
- Owner / due date: <WHO/WHEN>
- Redacted evidence links: <REFS>
```

**Note:** This Markdown block is strictly a *template*, not observed output. Never populate replica counts, HTTP status codes, or cloud statuses from expectation instead of evidence. All logs, screenshots, and command outputs need timestamps, cluster context, and reliable storage.

### 11.2. Example Before/After Summary Table (Hypothetical)

| Metric | Before cleanup (hypothetical) | After cleanup (target) | Evidence required |
| --- | --- | --- | --- |
| Deployment `web-echo` | 2/2 Ready | Does not exist | Cross-check API and UID. |
| Service `web` | ClusterIP + EndpointSlice 2 backends | Lab Service and backends gone | Do not confuse with other Services. |
| Ingress `web` **or** HTTPRoute `web-route` | Accepted / serving lab Host | Object gone; Host no longer reaches lab app | Test actual proxy/controller. |
| Lab namespace | Active | Deleted **if exclusive with no data to keep** | Never force-finalize; never affect other teams. |
| PVC / PV | None or holding test data | Handled per approved retention policy | Needs backend storage proof when applicable. |
| Cloud LB / IP | Created or shared | Matches ownership; no unintended billing | Provider reconciliation (may be async). |

Grading does not reward "deleting the most resources." It rewards accurately distinguishing what to keep vs. delete, clear evidence, safe execution, and clean handoff of open items.

## 12. Security and Reliability of Evidence

### 12.1. Do Not Expose Unnecessary Sensitive Information

`kubectl get secret -o yaml` displays base64-encoded values—**not real encryption**—and pasting it into tickets or chat leaks credentials. Likewise, CR, Deployment, or Pod outputs can contain plaintext tokens in env vars, internal endpoints, certificate paths, or customer data.

Collection rules:

- Save object names, namespaces, UIDs, `resourceVersion`, status, and timestamps where needed; limit sensitive `spec` dumps.
- Capture sufficient logs/Events while redacting access tokens, cookies, private keys, password-bearing DB URLs, and PII before sharing.
- When storing full outputs internally, enforce appropriate RBAC, encryption, retention, and audits.
- Keep heap dumps, database snapshots, Secrets, and private keys out of public report folders.
- Record tool versions and check procedures so peers can reproduce steps without using your credentials.

### 12.2. Evidence Must Distinguish "Does Not Exist" from "Unauthorized"

`NotFound` from the Kubernetes API, `Forbidden` from RBAC, API discovery errors, control-plane timeouts, and empty output from a wrong label selector are **completely different states**. Never lump them all into "resource deleted." When results are uncertain, record the observation conditions and verification limits.

### 12.3. Record Timelines and Causes of Change

A trustworthy report supports recovery if needed:

1. Who deleted the objects and using what tool?
2. Were resource UIDs and namespaces verified before deletion?
3. Which retention policy governed keeping vs. deleting data?
4. Did any controller/GitOps recreate objects after deletion?
5. Does anything need restoring from backup, and which verified backup applies?
6. Are any operational warnings or billing items still open?

Never alter event histories to "force a PASS." If cleanup accidentally broke another resource, document the incident, impact, and recovery or escalation steps clearly.

## 13. Assessment Exercises

### Exercise A: Namespace Holds Resources Hidden from `get all`

You run `kubectl get all -n k8s-publish-lab` and see `No resources found`. However, `kubectl get pvc` still returns a claim, `kubectl get secret` still shows a TLS Secret, and Gateway API still lists an HTTPRoute.

**Question:** May you delete the namespace immediately? What evidence must be recorded?

**Guidance:** Not yet. Verify PVC/data retention, Secret ownership, the HTTPRoute, and whether any other tenant/owner uses the namespace. `get all` is not a complete inventory. Delete the namespace only if exclusively lab-owned and all resources/CRs and retention checks are cleared; classify each object in the report.

### Exercise B: Route Disappeared Yet App Remains Reachable via IP

You delete Ingress `web`. Requests for the lab hostname no longer match a route, yet a `LoadBalancer` Service still appears in the cloud console.

**Question:** Can you mark cleanup PASS?

**Guidance:** Not yet. Determine whether that LoadBalancer is dedicated to the lab or shared/owned by a controller; trace resource ID/owner and provider policy. Delete only a lab-dedicated LB if authorized, then verify IP/billing release. Never delete a shared LB just to make an endpoint fail.

### Exercise C: PVC Uses Reclaim Policy `Delete` Yet Data Must Be Kept

A test StatefulSet uses a PVC holding important data for the next lab. The bound PV has `persistentVolumeReclaimPolicy: Delete`. An operator wants to run `kubectl delete pvc` to tidy up.

**Question:** What could happen, and what is the right decision?

**Guidance:** Deleting the PVC can trigger backend volume deletion and destroy data. Stop and verify retention, backups/restores, ownership, and handoff procedures. Never hack `reclaimPolicy` or delete on guesswork; follow storage runbooks and capture evidence data remains accessible.

### Exercise D: Cleanup Stalls on a Finalizer

A namespace is stuck in `Terminating`, holding a custom resource with a finalizer whose operator was already removed.

**Question:** Why are `--force` or stripping the namespace finalizer dangerous? What investigation steps apply?

**Guidance:** Forcing bypasses required cleanup, creates orphaned resources, and masks lingering cloud data/costs. Inspect namespace conditions, CR/finalizer/owner, controller logs/history, external IDs, and retention. Restore a compatible controller if appropriate, or execute approved manual cleanup.

### Exercise E: Scoping Ownership Across Teams

A namespace `team-shared` contains the lab's Deployment `web-echo` alongside another team's Service `payments`. Shared IngressClass and GatewayClass objects serve multiple namespaces. A learner proposes deleting the namespace and IngressClass.

**Question:** How should resources be reclaimed?

**Guidance:** Delete only lab-owned objects by exact kind/name or verified source manifest; preserve the shared namespace and shared classes/controllers. Then verify lab Deployment/Service, routes, Secrets, and any dedicated cloud resources are gone. Never widen scope for faster cleanup.

### Exercise F: Writing an Accountable Conclusion

After deleting all lab Kubernetes objects, the cloud provider still shows a `Released` disk awaiting owner verification. You lack billing permissions.

**Question:** Should you write `STATUS=PASS` or `PARTIAL`?

**Guidance:** Write **PARTIAL / PENDING_VERIFICATION**, noting the allowed disk ID/UID, cost/data risk, storage team owner, and verification due date. Never claim infrastructure is completely clean without permissions and evidence.

## 14. Final Checklist

- [ ] Confirmed right cluster/context, namespace/UID, approver, and owner.
- [ ] Separated lab-owned resources from shared or cluster-scoped resources.
- [ ] Recorded UTC timestamps, Deployment/Pod status, Service/EndpointSlice, routes, logs/Events, and live requests prior to deletion.
- [ ] Inventoried kinds omitted by `kubectl get all`, including Secrets, RBAC, NetworkPolicies, PVCs, and CRs if present.
- [ ] Confirmed GitOps/Helm/operators will not unexpectedly recreate deleted objects.
- [ ] Verified data retention, PV reclaim policy, snapshots/backups, and external resource ownership before destructive storage actions.
- [ ] Removed lab Ingress or HTTPRoute without deleting shared Gateways, controllers, or classes.
- [ ] Reclaimed lab Deployment, Service, and dependencies by exact kind/name.
- [ ] Checked Pods/EndpointSlices, finalizers, and remaining scoped resources instead of blindly deleting namespaces.
- [ ] If deleting the namespace, proved exclusive ownership, zero data to retain, and complete resource cleanup.
- [ ] Reconciled LB/IP/DNS, PVC/PV/snapshots/cloud storage, and any open billing items.
- [ ] Confirmed shared infrastructure, controllers, and nodes remain healthy.
- [ ] Produced before/after report, action timeline, evidence, conclusion, and owners for open items.
- [ ] Redacted credentials, PII, and sensitive logs, storing evidence per security policy.

## 15. References

- [Kubernetes — Namespace](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): object scoping and namespace limits.
- [Kubernetes — Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/): `ownerReferences`, dependent objects, and propagation policies.
- [Kubernetes — Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/): deletion deferral and cleanup hooks.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVCs, PVs, reclaim policies, and volume lifecycles.
- [Kubernetes — Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/): Ingress/IngressClass and controllers.
- [Kubernetes — Gateway API](https://kubernetes.io/docs/concepts/services-networking/gateway/): Gateway, HTTPRoute, and routing configuration.
- [Kubernetes — Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/): CRDs/CRs and controller responsibilities.

**Remember:** A Kubernetes lab truly concludes only when you have **verified the service, confirmed ownership boundaries, reclaimed the exact in-scope resources, protected data meant to survive, and saved auditable operational evidence**. The goal is not making every `kubectl get` output blank—it is keeping the cluster **safe, cost-controlled, free of unintended data loss, and fully explainable for every action taken**.
