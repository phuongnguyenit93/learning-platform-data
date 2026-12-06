# Setting Quotas, Default Limits, and Resource Usage Rules

In a Kubernetes cluster shared by multiple development teams, each team typically deploys many different applications, Jobs, and environments. If every team can create Pods and request unlimited resources, a workload spike can consume all CPU, memory, storage, or object capacity in the cluster. Other teams will struggle to deploy, Pods may stay `Pending`, and critical services can be degraded.

Kubernetes provides **ResourceQuota** to limit total resources and object counts in a namespace, along with **LimitRange** to set defaults and bounds for each container, Pod, or PersistentVolumeClaim. The two mechanisms complement each other: quotas set the aggregate namespace budget; LimitRange shapes each individual workload's consumption when objects are created.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to know how to design resource budgets per team, configure default requests/limits, cap Pod and PVC counts, control extended resources like GPUs, and operate quotas while preserving capacity for critical workloads.

## 1. Why Does a Multi-Team Cluster Need Quotas?

A cluster often serves multiple teams and workloads with different characteristics:

- API teams deploy Deployments requiring steady CPU/memory to meet latency targets.
- Data teams run large Jobs that may spin up many Pods simultaneously for batch processing.
- The platform team operates monitoring, logging, ingress, and system components.
- ML teams may request GPUs, high memory, or large storage volumes.
- Experimental teams frequently create short-lived Pods, PVCs, and Services.

Without limits, a team can accidentally or intentionally over-consume resources. For example, a misconfigured CronJob could overlap runs and spawn 20 Pods each time; or a user could create hundreds of PVCs and exhaust storage capacity. Other workloads could then be rejected on creation or find no eligible nodes during scheduling.

Quotas establish a resource usage contract between the platform and teams:

- Teams know the limits allocated to their namespace.
- The platform can forecast total demand and detect teams exceeding budgets.
- Admission control rejects new objects once quota is exhausted.
- Teams must proactively set requests/limits and manage workload counts.
- The platform team has a basis to allocate capacity, monitor usage, and adjust budgets.

Quota is a governance and admission control layer. It does not guarantee each team dedicated physical CPU or memory, nor does it replace scheduling, node capacity, or priority mechanisms.

## 2. Distinguishing ResourceQuota and LimitRange

These two resources differ in scope and purpose:

| Criterion | ResourceQuota | LimitRange |
|---|---|---|
| Scope | Aggregate usage across a namespace | Individual container, Pod, or PVC created in the namespace |
| Goal | Limit total budget and object counts | Set defaults, min/max bounds, and limit/request ratios |
| Example | Namespace team-a can use at most 20 CPU requests and 40Gi memory requests | Each container defaults to 250m CPU request and cannot exceed 4 CPUs |
| Enforcement time | Admission checks total usage when creating/updating relevant objects | Admission populates defaults and validates new objects |
| What it does not do | Does not reserve CPU on nodes | Does not cap total resources across the namespace |

Visualize the flow as follows:

~~~mermaid
flowchart TD
    A["Team submits Pod / Job / PVC"] --> B["LimitRange"]
    B --> C["Populate default request/limit and check min/max"]
    C --> D["ResourceQuota"]
    D --> E{"Namespace has remaining quota?"}
    E -->|"No"| F["Admission rejects object"]
    E -->|"Yes"| G["Object persisted"]
    G --> H["Scheduler searches for eligible node"]
    H --> I{"Node capacity and policies match?"}
    I -->|"No"| J["Pod Pending"]
    I -->|"Yes"| K["Pod scheduled onto node"]
~~~

A Pod can pass LimitRange yet still be rejected by ResourceQuota if the namespace total has reached its threshold. Conversely, a namespace may have remaining quota, but if one container requests more CPU than the LimitRange maximum, the object is still rejected.

## 3. Requests and Limits as the Basis for Budgeting

Kubernetes uses requests and limits to describe container resource needs and upper bounds.

- **CPU request:** amount of CPU the scheduler uses to evaluate Pod placement; also determines relative weight during node CPU contention.
- **CPU limit:** maximum CPU a container can consume under cgroup/quota enforcement; exceeding it can cause throttling.
- **Memory request:** amount of memory the scheduler uses to evaluate Pod placement.
- **Memory limit:** container memory cap; exceeding it can trigger an OOMKill.
- **Ephemeral storage request/limit:** declares demand and bounds for writable layers, logs, and emptyDir on the node filesystem, depending on kubelet configuration.

Example container configuration:

~~~yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
~~~

The container requests 0.5 CPU and 512Mi memory for scheduling calculations. At runtime, it can burst up to 1 CPU core under quota enforcement; exceeding 1Gi memory can result in an OOMKill.

Requests and limits do not equal actual consumption. A Pod requesting 1 CPU might routinely use only 200m; a Pod with a 2 CPU limit might use only 500m. Quotas generally account against declared requests/limits rather than waiting for Pods to actually consume the resources.

### 3.1. Quotas on Requests and Limits

ResourceQuota can cap total CPU/memory requests and limits for Pods in a namespace:

- requests.cpu
- requests.memory
- limits.cpu
- limits.memory

If a quota sets requests.cpu, new Pods must have a resolved CPU request so admission can compute total usage. If a quota sets limits.cpu, new Pods must have a CPU limit. LimitRange can supply defaultRequest and default so users do not have to declare every value manually.

Clearly define your policy decisions:

- Must every container declare requests?
- Are limits mandatory?
- Is CPU or memory overcommit accepted at the namespace level?
- What is the maximum limit-to-request ratio?
- Which workloads are allowed to omit limits due to latency or performance requirements?

Do not assume CPU limits should always be set to a low value. Overly tight CPU limits can cause throttling and increase latency. Memory limits must be chosen carefully because exceeding the limit can cause container OOMKills.

## 4. ResourceQuota Caps Aggregate Resources in a Namespace

ResourceQuota is a namespaced object. It tracks total usage of resources declared in the hard field. When a create or update request pushes usage past the hard limit, admission control rejects the request.

Example budget for the orders team:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: orders-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    services: "20"
    secrets: "80"
    configmaps: "100"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
    count/jobs.batch: "30"
    count/cronjobs.batch: "10"
~~~

This quota caps aggregate CPU/memory requests and limits, Pods, Services, Secrets, ConfigMaps, PVCs, requested storage capacity, and Jobs/CronJobs. Values are illustrative; size them based on actual capacity, criticality, and projected workload counts.

### 4.1. Admission Rejects When Quota Is Exhausted

Suppose a namespace has a hard requests.cpu limit of 20 CPUs and currently uses 19 CPUs. A new Pod requesting 2 CPUs would bring total usage to 21 CPUs, so the API server rejects Pod creation for exceeding quota.

Error messages typically indicate which quota was exceeded along with current usage versus hard limit. Operators can:

- Reduce workload requests if declared requests exceed actual needs.
- Scale down or delete unused workloads.
- Wait for Jobs/Pods to finish and clean up objects if the quota counts those objects.
- Request a quota adjustment through the capacity allocation workflow.
- Choose another namespace or node pool if policy permits.

Do not delete production Pods or slash requests just to bypass a quota without assessing SLO impact. Quota adjustments should be decided jointly by the owning team and the platform team.

### 4.2. Lowering Quota Does Not Delete Running Workloads

Lowering a hard limit below current usage does not cause Kubernetes to automatically delete Pods or reduce resources of running containers. Usage may temporarily exceed the hard limit; new objects that would increase usage are rejected until usage drops or the quota is raised.

Therefore, reducing a quota is an admission policy change, not an immediate resource reclamation command. If load must be reduced immediately, scale down, pause, or stop workloads according to a dedicated runbook.

### 4.3. Multiple ResourceQuotas in One Namespace

A namespace can contain multiple ResourceQuotas—for instance, a general quota plus scoped quotas by PriorityClass. An object must satisfy all applicable quotas. Adding a new quota can therefore cause workloads that previously created Pods successfully to be rejected.

Manage quotas via templates or controlled infrastructure workflows to avoid overlapping quotas without understanding combined usage.

## 5. Limiting Object Counts

API resources also require quotas. If a team creates too many objects, the control plane, scheduler, controllers, or storage provisioners can experience extra load.

ResourceQuota supports counting several object types:

| Resource quota key | Counted object |
|---|---|
| pods | Pod |
| services | Service |
| secrets | Secret |
| configmaps | ConfigMap |
| persistentvolumeclaims | PVC |
| replicationcontrollers | ReplicationController |
| count/deployments.apps | Deployment |
| count/statefulsets.apps | StatefulSet |
| count/jobs.batch | Job |
| count/cronjobs.batch | CronJob |
| count/ingresses.networking.k8s.io | Ingress |

Resources in named API groups follow the format count/resource.group. Use exact resource names supported by the cluster's API server.

For example, suppose a namespace has a pods quota of 60. If 60 Pods already exist, a new Deployment can still be created, but its ReplicaSet cannot create additional Pods until quota frees up. This state can be misleading because the Deployment object exists while actual replicas never reach the desired count.

Object limits help prevent runaway loops creating Jobs, CronJobs, or Pods. Distinguish Job count quotas from Pod count quotas: a single Job can create multiple retry or parallel Pods, so cap both when needed.

## 6. Quotas for Storage and PersistentVolumeClaims

Storage quotas limit the PVC capacity a namespace can request. Two common keys are:

- requests.storage: total storage capacity requested across PVCs.
- persistentvolumeclaims: number of PVCs.

Example:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: storage-budget
  namespace: team-data
spec:
  hard:
    requests.storage: 2Ti
    persistentvolumeclaims: "30"
~~~

Once total PVC capacity reaches 2Ti, new PVCs or expansion requests that exceed the quota can be rejected. Once 30 PVCs exist, new PVC requests are also rejected even if total capacity has not been reached.

Storage quotas measure requested PVC capacity, not necessarily actual bytes written. They also do not replace quotas or limits in the storage backend. A volume might fit within Kubernetes quota while backend storage is full, or backend capacity may remain while the namespace quota is exhausted.

### 6.1. LimitRange for PVCs

LimitRange can set minimum/maximum sizes per PVC:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-policy
  namespace: team-data
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

This policy rejects PVCs smaller than 1Gi or larger than 200Gi. ResourceQuota still governs total storage and PVC counts in the namespace. Consider StorageClasses, volume expansion, topology, and backend costs when setting bounds.

## 7. Quotas for GPUs and Extended Resources

Some workloads require extended resources such as GPUs, FPGAs, or specialized devices. Kubernetes can manage extended resources advertised by nodes and registered by device plugins.

Example GPU quota:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: ml-gpu-budget
  namespace: team-ml
spec:
  hard:
    requests.nvidia.com/gpu: "4"
    pods: "20"
~~~

Namespace team-ml can request at most four GPUs in total under the resource name advertised by the cluster. The exact resource key depends on the device plugin; the example assumes nodes advertise nvidia.com/gpu.

Extended resources are typically requested in integer quantities and do not support overcommit the way CPU does. Quota limits only total requested quantity; the scheduler still needs nodes with suitable GPUs, healthy drivers/device plugins, and satisfied node/taint/affinity constraints.

Do not set GPU quotas higher than node pool capacity if the goal is ensuring teams can run workloads immediately. Conversely, if the quota is only an admission ceiling and waiting for node provisioning is acceptable, communicate that clearly to using teams.

## 8. LimitRange Sets Defaults and Bounds per Workload

ResourceQuota controls namespace totals, but does not stop a single container from requesting excessive CPU or memory while aggregate quota remains. LimitRange addresses that layer.

LimitRange supports these types:

- Container: default, defaultRequest, min, max, and maxLimitRequestRatio for containers.
- Pod: min/max aggregate resources across a Pod.
- PersistentVolumeClaim: min/max storage per PVC.

Example default policy for an API team:

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: team-defaults
  namespace: team-orders-prod
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
    - type: Pod
      max:
        cpu: "8"
        memory: 16Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

Meaning of this illustrative policy:

- Containers omitting a limit receive default.
- Containers omitting a request receive defaultRequest.
- Requests/limits must stay between min and max.
- Limits cannot exceed requests by more than maxLimitRequestRatio.
- Total Pod requests/limits cannot exceed Pod max.
- PVCs must fall within the allowed storage range.

Actual values should reflect application profiles and workload types. A namespace may need distinct LimitRanges—or separate namespaces—for APIs, batch jobs, or ML rather than sharing overly wide defaults across disparate teams.

### 8.1. Difference Between default and defaultRequest

- default is the default limit applied to a container if no limit is declared.
- defaultRequest is the default request applied if no request is declared.

Declare both to prevent requests and limits from being inferred unexpectedly. If a namespace has a requests.cpu quota while a Pod omits requests and LimitRange provides no defaultRequest, admission may reject the Pod if no other defaulting rule supplies a request. When a limit is declared and request is omitted, Kubernetes may copy the limit as the request under defaulting rules; verify final Pod values and declare defaultRequest explicitly when you want request budgets lower than limits.

Similarly, if a quota tracks limits.memory and a container omits memory limits, either the Pod must specify a limit or LimitRange must supply an appropriate default.

### 8.2. LimitRange Does Not Alter Running Pods

LimitRange applies when objects are created or updated through admission. Updating defaults or max bounds does not automatically modify existing Pods. New Pods receive the updated policy; old Pods must be replaced or rolled out in a controlled manner to adopt the new configuration.

If max is lowered below current resource settings, existing Pods continue running while creating replacement Pods may be rejected. Check active workloads before tightening policies.

### 8.3. Avoiding Conflicting Defaults Across Multiple LimitRanges

If a namespace has multiple LimitRanges setting defaults for the same resource type, do not rely on processing order to predict which values apply. Maintain one clear default set per namespace and review changes centrally. A policy engine or template can generate consistent LimitRanges.

## 9. Combining ResourceQuota and LimitRange per Team

A common pattern is provisioning a dedicated namespace per team or environment and applying a ResourceQuota and LimitRange pair.

Example orders team with two namespaces:

| Namespace | Purpose | Illustrative Quota |
|---|---|---|
| team-orders-dev | Development and testing | 4 CPU requests, 8Gi memory requests, max 20 Pods |
| team-orders-prod | Production services | 20 CPU requests, 40Gi memory requests, max 60 Pods |

Dev namespaces carry smaller budgets and can use lower PriorityClasses. Production namespaces have larger budgets and require headroom capacity. Do not share dev/prod namespaces when permissions, Secrets, quotas, and operational policies must be separated.

A production namespace policy pair may include:

1. ResourceQuota setting total CPU/memory/storage/objects.
2. LimitRange setting default requests/limits and min/max bounds.
3. RBAC restricting who can create workloads and modify quotas.
4. Preventing teams from modifying their own ResourceQuota budgets.
5. Monitoring alerts as usage approaches hard limits.
6. A quota increase request workflow with owner, justification, and expiration.

Namespaces are convenient administrative units, not absolute security boundaries. RBAC, NetworkPolicy, Pod Security Admission, Secret policies, and node isolation remain necessary according to your threat model.

## 10. Scoped Quotas and PriorityClass

A namespace may need separate budgets for Pods in different priority tiers. ResourceQuota supports scopes and scopeSelector to apply quotas only to matching Pods.

Example quota counting only Pods with PriorityClass production-critical:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: critical-workload-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "8"
    requests.memory: 16Gi
    pods: "20"
  scopeSelector:
    matchExpressions:
      - scopeName: PriorityClass
        operator: In
        values:
          - production-critical
~~~

This quota applies only to Pods whose priorityClassName matches production-critical. Pods in other PriorityClasses do not consume this scoped quota, though they may still be constrained by an unscoped ResourceQuota.

Common scopes include:

- BestEffort: Pods with no declared requests/limits.
- NotBestEffort: Pods outside the BestEffort QoS class.
- Terminating: Pods with activeDeadlineSeconds set.
- NotTerminating: Pods without activeDeadlineSeconds.
- PriorityClass: Pods matching the specified PriorityClass.

ScopeSelector supports operators like In, NotIn, Exists, or DoesNotExist depending on the scope. Not every quota key can be arbitrarily combined with every scope; check your API server and Kubernetes version documentation.

PriorityClass does not create quotas or reserve CPU/memory on its own. It affects scheduling order and preemption; a scoped ResourceQuota simply limits allowed usage for Pods carrying that priority.

## 11. Quotas Are Not Reservations or Capacity Guarantees

This is a vital point in multi-team operations: ResourceQuota caps total resource requests/limits in a namespace, but does not reserve dedicated physical CPU or memory for that namespace.

Three layers must be distinguished:

| Layer | Question | Mechanism |
|---|---|---|
| Admission budget | Is the team allowed to create more workloads under its budget? | ResourceQuota and LimitRange |
| Scheduling capacity | Can the Pod be placed on a node with sufficient allocatable resources? | Scheduler, requests, affinity, taints/tolerations |
| Runtime isolation | Do workloads contend for resources with other workloads? | cgroups, limits, QoS, node pools, and policies |

For instance, a namespace may have a 20 CPU requests.cpu quota while the cluster has no nodes with sufficient remaining capacity. Pods remain Pending even though namespace quota remains. Conversely, the cluster may have idle CPU while the namespace quota is exhausted; admission still rejects new Pods.

### 11.1. Total Quotas Can Exceed Physical Capacity

An organization can grant aggregate namespace quotas exceeding total cluster capacity if it accepts overcommit and understands not all teams will max out budgets simultaneously. However, if all workloads hit their requests concurrently, the scheduler cannot place every Pod.

For critical services, account for peak scenarios and failure domains:

- How much CPU/memory must be reserved for system workloads?
- How much node allocatable capacity remains after subtracting DaemonSets and platform components?
- If a node or zone is lost, do production workloads still have enough capacity?
- Can HPA maxReplicas and Deployment maxSurge exceed budgets?
- Can batch jobs be delayed or preempted when production needs capacity?

Quotas are upper bounds, not resource guarantees. If reservations or strong isolation are required, combine node pools, node affinity, taints/tolerations, capacity planning, and cloud node provisioning.

### 11.2. Requests, Limits, and QoS

Kubernetes classifies Pods as Guaranteed, Burstable, or BestEffort based on container CPU and memory requests/limits under QoS rules. QoS influences how kubelet selects Pods during node memory pressure; it does not replace quotas and does not guarantee Guaranteed Pods remain running if a node fails.

- Guaranteed: every container specifies CPU and memory requests and limits, with request equal to limit for each respective resource.
- BestEffort: no container specifies CPU or memory requests or limits.
- Burstable: all remaining cases that specify at least one request or limit.

A namespace enforcing ResourceQuota for requests.cpu/memory typically forces workloads to declare requests, thereby avoiding uncontrolled BestEffort Pods. Still, configure quotas and LimitRanges carefully so you do not inadvertently force overly low limits onto every container.

## 12. Allocating Quotas by Team and Environment

Built-in Kubernetes ResourceQuotas apply per namespace; they do not sum usage across multiple namespaces into an org-wide budget. If you need an aggregate limit across multiple namespaces for a team or across the cluster, the platform team needs additional policy/controllers, admission webhooks, or platform-level governance to aggregate and enforce that budget. Do not assume separate ResourceQuotas automatically share a common hard limit.

An allocation process can start from total allocatable capacity and service priorities:

1. Subtract capacity for the OS, kubelet, runtime, DaemonSets, and platform services.
2. Reserve headroom for rollouts, HPA bursts, and node failures.
3. Allocate budgets for production workloads with SLOs.
4. Allocate budgets for staging/dev and batch workloads based on criticality.
5. Set limits on storage, PVCs, Jobs, and object counts.
6. Set alerting thresholds before usage hits hard limits.
7. Periodically review quotas based on actual usage and growth plans.

Illustrative allocation table:

| Team | CPU Request Quota | Memory Request Quota | Pods | PVC Storage |
|---|---:|---:|---:|---:|
| Platform | 12 CPU | 24Gi | 40 | 200Gi |
| Orders production | 20 CPU | 40Gi | 60 | 500Gi |
| Orders development | 4 CPU | 8Gi | 20 | 100Gi |
| Data batch | 10 CPU | 32Gi | 50 | 1Ti |
| ML | 8 GPU requests* | 64Gi | 30 | 500Gi |

*GPU quotas use the extended resource key matching the device plugin, not CPU quota. These numbers are illustrative; reconcile against actual cluster capacity and load before applying.

Do not divide quotas equally across all teams. Production services may require larger headroom; batch teams may be allowed to consume idle capacity while throttling down when online workloads need resources. Budgets should reflect SLOs, historical usage, criticality, and scaling needs.

### 12.1. Who Can Modify Quotas?

Typically, the platform team or cluster administrators own ResourceQuotas and LimitRanges. Application teams may create Deployments, Jobs, and PVCs within their budgets, but must not raise quotas or relax LimitRanges to bypass policy.

RBAC must restrict update/patch permissions on ResourceQuotas and LimitRanges. If every developer can edit namespace quotas, budgets cease to be an effective control.

GitOps can manage quotas/LimitRanges as reviewed manifests. Change requests should record owner, justification, namespace scope, duration, and impact on other teams.

## 13. Observing Usage and Alerting Before Quota Exhaustion

ResourceQuota exposes hard and used values in status. Inspect them with:

~~~bash
kubectl get resourcequota -n team-orders-prod
kubectl describe resourcequota orders-budget -n team-orders-prod
kubectl get limitrange -n team-orders-prod
kubectl describe limitrange team-defaults -n team-orders-prod
~~~

Monitor these key metrics:

- Used/hard ratio for requests.cpu and requests.memory.
- Pod, Job, CronJob, Service, and PVC counts relative to quota.
- Storage requested and pending PVCs.
- Admission rejections caused by exceeded quota.
- Pending Pods due to insufficient node capacity despite remaining quota.
- HPA desired/current replicas and unschedulable Pods.
- Quota usage over time to detect abnormal growth.

Set alerts at thresholds such as 70%, 85%, and 95% depending on criticality so teams have time to adjust before rejections occur. These thresholds are only suggestions; adjust for usage growth rate and quota approval lead times.

### 13.1. Distinguishing Quota Exhaustion from Node Capacity Shortages

The two situations show different symptoms:

- Admission rejects Pod creation due to quota: the Pod object may not be created at all; events/errors report quota exceeded.
- Pod created but Pending due to node shortage: the object exists; the scheduler reports FailedScheduling due to Insufficient cpu/memory, taints, affinity, or topology constraints.

Do not increase quotas to fix node shortages if the cluster lacks capacity or the node pool cannot scale. Conversely, adding nodes will not unblock a namespace whose quota is exhausted.

## 14. Procedure When Workloads Are Rejected Due to Quota

When developers report they cannot scale a Deployment or create a Job, inspect in order:

### Step 1: Identify the Rejected Object

Read the message from the API server or CI/CD. Find the ResourceQuota name, resource key, and reported used/hard values. Identify whether the object is a Pod, PVC, Job, Service, or something else.

### Step 2: Check Quota and LimitRange

~~~bash
kubectl describe resourcequota -n team-orders-prod
kubectl describe limitrange -n team-orders-prod
~~~

Inspect hard, used, and which resource reached its limit. Check whether LimitRange defaults or min/max bounds caused the rejection.

### Step 3: Check Workload Requests/Limits

~~~bash
kubectl get deployment orders-api -n team-orders-prod -o yaml
kubectl get jobs -n team-orders-prod
kubectl get pods -n team-orders-prod -o wide
~~~

Check whether every container has accurate requests/limits, whether sidecars are accounted for, and whether replicas or parallelism spiked unexpectedly.

### Step 4: Check Old Objects and Unused Workloads

See which Pods, Jobs, CronJobs, or PVCs still exist. Completed objects not yet cleaned up continue occupying object-count quotas. Do not delete PVCs or Secrets merely because they consume quota without verifying data and owners.

### Step 5: Decide Between Optimization and Budget Increase

If declared requests are inflated, adjust them based on measurements. If batch jobs overlap, cap concurrency. If legitimate demand grew, request a quota increase from the platform team after checking cluster capacity.

### Step 6: Verify After Changes

Recreate the workload or scale to the agreed level. Verify quota used, Pod scheduling, HPA, and SLOs. If Pods pass admission yet stay Pending, investigate the scheduler and node capacity next.

## 15. Complete Example Policy for a Team

An orders team has a production namespace requiring APIs, background workers, and PVCs. You can deploy an aggregate ResourceQuota and a default LimitRange:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: team-orders-prod
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    count/deployments.apps: "20"
    count/jobs.batch: "30"
    count/cronjobs.batch: "10"
    services: "20"
    secrets: "80"
    configmaps: "100"
    persistentvolumeclaims: "20"
    requests.storage: 500Gi
---
apiVersion: v1
kind: LimitRange
metadata:
  name: team-defaults
  namespace: team-orders-prod
spec:
  limits:
    - type: Container
      default:
        cpu: "1"
        memory: 1Gi
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      min:
        cpu: 100m
        memory: 128Mi
      max:
        cpu: "4"
        memory: 8Gi
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
    - type: Pod
      max:
        cpu: "8"
        memory: 16Gi
    - type: PersistentVolumeClaim
      min:
        storage: 1Gi
      max:
        storage: 200Gi
~~~

Review this manifest against actual workloads. For example, APIs may need higher CPU requests than the default; batch workers may need more memory; sidecars also consume quota. A Pod LimitRange max of 8 CPU applies to the sum of requests/limits across the Pod, so check the total across application containers and sidecars.

If a team runs very different workload types, consider splitting namespaces or using distinct policies rather than creating an overly wide LimitRange. Splitting namespaces separates quotas and governance permissions, at the cost of managing more policy objects.

## 16. Common Quota Design Mistakes

- **Setting ResourceQuota without LimitRange:** workloads may omit requests/limits inconsistently; request quotas can cause admission to reject Pods missing requests.
- **Setting LimitRange without ResourceQuota:** individual Pods are bounded, yet total Pod count can still grow unchecked.
- **Setting quotas equal to nominal total capacity:** forgetting to subtract system workloads, DaemonSets, and headroom.
- **Treating quotas as reservations:** namespace quota remains available while the scheduler still cannot find eligible nodes.
- **Setting CPU limits too low:** workloads suffer throttling and increased latency even with spare quota.
- **Unrealistic memory requests/limits:** requests set too low cause dense scheduling; limits set too low trigger OOMs.
- **Forgetting object counts:** Jobs, Secrets, ConfigMaps, or PVCs grow unchecked.
- **Forgetting storage quotas:** teams can create numerous PVCs or request huge volumes.
- **Leaving GPUs uncapped:** one team can request all extended resources even on small GPU node pools.
- **Multiple LimitRanges setting different defaults:** admission behavior becomes hard to predict.
- **Allowing teams to edit their own quotas:** loses budget control and predictability.
- **Raising quotas to fix Pending Pods:** if the cause is missing nodes, taints, or affinity, raising quotas will not help.
- **Lowering quotas without reviewing active workloads:** existing Pods keep running while new rollouts or scale-ups get blocked.
- **Not monitoring quota usage:** teams discover budget exhaustion only when deploys or scaling fail.

## 17. Multi-Team Policy Implementation Checklist

- [ ] Every team/environment has a clear namespace and owner.
- [ ] ResourceQuota caps CPU/memory requests and limits within budget.
- [ ] Quotas exist for Pods, Jobs, CronJobs, PVCs, storage, and controlled objects.
- [ ] Extended resources like GPUs have dedicated quotas.
- [ ] LimitRange sets suitable defaultRequest/default values for containers.
- [ ] LimitRange min/max and maxLimitRequestRatio reflect workload profiles.
- [ ] Teams lack permission to self-increase quotas without authorization.
- [ ] Aggregate quotas are reconciled against node allocatable capacity and headroom.
- [ ] Usage alerts fire before hitting hard limits.
- [ ] A quota increase request workflow and periodic review process exist.
- [ ] HPA, rollout maxSurge, and Job parallelism fit within the budget.
- [ ] Object count quotas prevent API clutter.
- [ ] PVC/storage backend limits and volume topologies are verified.
- [ ] Both quota admission rejections and scheduler Pending states have been tested.
- [ ] A quota exceeded runbook and accountable owners exist.

## 18. Self-Check Questions

1. How do ResourceQuota and LimitRange differ in scope and enforcement timing?
2. Why does a ResourceQuota requests.cpu value not mean the team has reserved physical CPUs?
3. When a quota specifies requests.cpu and a Pod omits requests, what can happen?
4. How do default and defaultRequest in LimitRange differ?
5. Does ResourceQuota automatically delete running Pods when usage exceeds hard after a quota reduction?
6. Why should both Job counts and Pod counts be capped in a namespace?
7. Which two aspects of storage do requests.storage and persistentvolumeclaims control?
8. Which resource name does a GPU quota rely on, and what else does the scheduler require?
9. How does scopeSelector with PriorityClass separate workload budgets?
10. Why can the sum of namespace quotas exceed cluster capacity yet still carry risk?
11. How do you distinguish admission rejection for quota exhaustion from a Pod Pending due to node shortage?
12. Why should application teams not have permission to edit ResourceQuotas and LimitRanges?

Setting quotas and default limits across multiple teams turns cluster capacity into manageable budgets. ResourceQuota controls aggregate requests, limits, storage, and object counts in a namespace; LimitRange sets defaults and bounds per workload. Both mechanisms are effective only alongside sound requests/limits, RBAC, capacity planning, node scheduling, and usage alerting. When every team understands its budget, change permissions, and process for requesting extra capacity, the cluster can serve more workloads while keeping contention and cross-team disruption under control.
