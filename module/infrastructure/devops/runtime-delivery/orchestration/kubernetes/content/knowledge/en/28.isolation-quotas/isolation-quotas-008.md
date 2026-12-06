# Setting Limits for Preview, Sandbox, and Unbounded Workloads in Kubernetes

## Learning Objectives

Pull-request **preview** environments, practice **sandboxes**, and unverified workloads tend to be short-lived yet highly volatile. One team can spawn dozens of Pods during a load test; a failing Job can retry endlessly; a PVC can stay uncleaned; or a LoadBalancer Service can generate unexpected cloud charges. Simply creating a Namespace and assuming it is isolated still leaves temporary environments able to compete for CPU, memory, storage, IPs, and budgets against critical applications.

This lesson belongs to the **Isolation and Quotas** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The knowledge sits within Pod, Deployment, Service, networking, storage, scheduling, RBAC, and autoscaling orchestration, following the principles of **desired state, observability, and safe operations**.

The core focus is **designing multi-layered limits**: aggregate namespace quotas, per-container defaults/bounds, security and network reachability, resource creation/deletion rights, infrastructure cost ceilings, and owner-backed cleanup workflows. No single quota can accomplish all of these goals.

After this lesson, you will be able to:

1. Distinguish **Namespace, ResourceQuota, LimitRange, requests/limits, PriorityClass, NetworkPolicy, RBAC, and Pod Security Admission** in terms of real isolation capability.
2. Design CPU, memory, ephemeral-storage, PVC, and **API object-count** budgets for previews/sandboxes, including max Pods, Services, Jobs, and PVCs.
3. Understand how ResourceQuota tracks `used`/`hard`, why requests are rejected, and why quota does not guarantee Pods will schedule.
4. Apply `LimitRange` to set `defaultRequest`, `default`, and `min`/`max` per container and PVC, avoiding containers without clear budgets.
5. Enforce network, privilege, and identity boundaries; recognize bypasses like `hostNetwork`, ClusterRoleBindings, NodePort/LoadBalancer Services, or cluster-scoped resources.
6. Govern HPA, Jobs/CronJobs, PVCs, namespace TTLs, cleanup, and **unbounded workload** risks.
7. Practice safely with a dedicated namespace, small quotas, a 2-replica Deployment, negative tests via server-side dry-run, and a replica scale-up **expected to be blocked by quota**.
8. Build a runbook distinguishing `exceeded quota`, `LimitRange`, RBAC/PSA `Forbidden`, `FailedScheduling`, `OOMKilled`, CPU throttling, and network policy errors.

## 1. Isolation Requires Multiple Boundaries, Not Just a Namespace

### 1.1. Three Temporary Environments Carry Different Risks

| Environment | Purpose | Typical Risks | Priority Controls |
| --- | --- | --- | --- |
| **Preview** | Deploy an app version per PR/branch for review | Spawning many namespaces/releases, forgotten cleanup, creating LBs/PVCs, unstable images | Per-preview quota, expiration, PR owner, internal-only routing, cleanup including cloud resources. |
| **Sandbox** | Testing YAML, writing Jobs, practicing Kubernetes, integration tests | Editing `securityContext`, resource-creation loops, Pods without limits, attempting node access | Minimal RBAC, PSA Restricted/Baseline, ResourceQuota/LimitRange, NetworkPolicy, expiry. |
| **Unbounded workload** | Failing Jobs, runaway replica controllers, untrusted code, misconfigured autoscalers | Node saturation, storage/egress burn, noisy neighbors, API request floods | Hard budgets, concurrency caps, watchdogs/alerts, admission policies, separate nodes or clusters by risk. |

**Do not assume a preview is trustworthy just because the code comes from an internal pull request.** Forked or unreviewed code can run inside containers and probe Secrets, ServiceAccount tokens, or internal endpoints. For truly untrusted code, a namespace is an **API administrative boundary**, not a hard security boundary equivalent to an isolated VM or cluster.

### 1.2. Distinct Boundaries

~~~mermaid
flowchart LR
    User["User / preview CI"]
    RBAC["RBAC / ServiceAccount<br/>who can do what"]
    NS["Namespace<br/>resource grouping"]
    RQ["ResourceQuota<br/>aggregate budget"]
    LR["LimitRange<br/>container/PVC bounds"]
    PSA["Pod Security Admission<br/>restrict privileges"]
    NP["NetworkPolicy<br/>Pod network flows"]
    Node["Scheduler + kubelet<br/>actual node resources"]
    Cloud["Node pool / cloud quota<br/>infrastructure budget"]
    User --> RBAC --> NS
    NS --> RQ --> LR --> PSA --> Node
    NS --> NP
    Node --> Cloud
~~~

This diagram shows **complementary control layers**, not strict admission order. Specifically:

- **Namespace:** naming scope for namespaced resources; does not block network traffic or cap CPU on its own.
- **ResourceQuota:** caps **aggregate** requested resources or object counts inside one Namespace. Quota enforcement runs when eligible API requests are received.
- **LimitRange:** validates `min`, `max`, and supplies defaults on Pod/PVC creation; it is not an aggregate namespace budget.
- **CPU/memory requests:** used by the scheduler to decide whether a node has enough declared capacity to place a Pod; CPU HPA utilization normally divides by requests.
- **CPU/memory limits:** enforced per container by kubelet/container runtime: CPU can be throttled, and exceeding memory can trigger `OOMKilled`.
- **NetworkPolicy:** governs Pod ingress/egress where supported by the CNI; does not create a deny policy automatically without rules selecting Pods.
- **RBAC/PSA:** blocks unauthorized API actions or Pod specs with disallowed privileges.
- **Node pool/cloud limits:** cap nodes/VMs, storage, or cloud accounts; namespace ResourceQuotas do not set monetary ceilings.

### 1.3. “Do Not Break Neighbors” Is Multi-Dimensional

| Resource to Protect | Primary Control | Not Guaranteed |
| --- | --- | --- |
| Declared CPU/memory | ResourceQuota `requests.*` and `limits.*`, LimitRange | Whether real nodes have capacity; CPU latency under throttling. |
| Actual container memory | `resources.limits.memory`, cgroups/kubelet | Cannot prevent all evictions/OOMs; many small Pods can still cause I/O pressure. |
| Ephemeral disk | Ephemeral-storage requests/limits, quotas, kubelet eviction | Local storage tracking depends on node/filesystem; does not cap egress or log backends. |
| Persistent storage | PVC count and `requests.storage` quota; StorageClass/policy | Storage pricing, IOPS, snapshots/backups, and data surviving cleanup. |
| Kubernetes object counts | Object-count quotas and admission policies | Every CRD/subresource or external cloud resources provisioned outside the cluster. |
| Networking | NetworkPolicy, Service exposure policy, egress gateway | Unenforcing CNIs or traffic outside policy scope; data transfer bills. |
| Privileges / API access | RBAC, PSA, ServiceAccount/token controls | Zero-day runtime escapes, image supply chain, or leaked credentials outside Pods. |
| Total cost | Namespace quota + node limits + cloud budgets + TTL | Exact billing is not a simple linear function of Pod count. |

**Acceptance criteria:** limits sit at the right layers, legitimate workloads still run, over-budget workloads are cleanly rejected with clear errors, and automated cleanup reclaims resources/infrastructure when previews expire.

## 2. ResourceQuota: Cumulative Namespace Budget

### 2.1. What Are `hard` and `used`?

`ResourceQuota` is a **namespaced** resource. `spec.hard` defines total permitted caps; `status.hard`/`status.used` report figures tracked by the quota controller.

~~~text
Namespace preview-a
  ResourceQuota:
    requests.cpu <= 600m
    requests.memory <= 768Mi
    pods <= 3

  Pod 1: requests.cpu=100m, requests.memory=64Mi
  Pod 2: requests.cpu=100m, requests.memory=64Mi

  used (illustrative):
    requests.cpu=200m
    requests.memory=128Mi
    pods=2
~~~

Attempting to create a third Pod with `requests.cpu: 500m` pushes total CPU requests to 700m, exceeding the 600m cap, so Pod creation can be **rejected at admission** even though Pod count still has room. Quotas enforce **simultaneous AND limits**, not OR conditions.

### 2.2. What Does ResourceQuota Manage?

| Resource Quota Key | Meaning | Note |
| --- | --- | --- |
| `requests.cpu` | Total declared CPU requests for Pods counted under compute quota | Not equal to live CPU usage. |
| `limits.cpu` | Total declared CPU limits | Does not guarantee a Pod runs smoothly if its limit is too low. |
| `requests.memory` | Total memory requests | Participates in scheduling and quota accounting. |
| `limits.memory` | Total memory limits | Per-container memory limits can still trigger OOMs. |
| `requests.ephemeral-storage` | Total ephemeral-storage requests for quota-tracked Pods | Requires declaration on applicable containers. |
| `limits.ephemeral-storage` | Total declared ephemeral-storage limits | Kubelet eviction can occur when local usage exceeds limits. |
| `pods` | Count of **non-terminal** Pods typically tracked (e.g., Pending/Running) | Distinct from `count/pods`, which counts Pod objects. |
| `services` | Number of Service objects | Not requests/s or network bytes. |
| `services.loadbalancers` | Number of LoadBalancer Services | Set to `0` to block this Service type in the namespace; does not block every external LB/cloud path. |
| `services.nodeports` | Number of NodePort Services | Useful for sandboxes, yet still block other exposure paths. |
| `configmaps`, `secrets` | Object counts per resource | Does not cap individual key sizes or read permissions. |
| `persistentvolumeclaims` | Number of PVCs | Does not cap capacity without `requests.storage`. |
| `requests.storage` | Total PVC storage requests | Does not block snapshots, volume lifecycles, or cloud bills. |
| `count/deployments.apps` | Number of Deployment objects | Supported `count/` keys depend on API version/cluster. |
| `count/jobs.batch` | Number of Job objects | Completed Jobs persist until deleted/TTL'd and keep consuming object count. |

Quotas can apply to additional categories such as ephemeral storage, PriorityClass scopes, StorageClass scopes, and certain CRD object counts depending on Kubernetes version and controllers. **Do not copy a list off the Internet assuming every quota key works everywhere**; verify via server dry-run on your target cluster and inspect Events/status.

### 2.3. Sample Quota for a Small Preview

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: preview-budget
  namespace: preview-quota-lab
spec:
  hard:
    pods: "3"
    requests.cpu: "600m"
    requests.memory: "768Mi"
    limits.cpu: "1500m"
    limits.memory: "1536Mi"
    requests.ephemeral-storage: "768Mi"
    limits.ephemeral-storage: "1536Mi"
    services: "2"
    services.loadbalancers: "0"
    services.nodeports: "0"
    configmaps: "10"
    secrets: "10"
    persistentvolumeclaims: "1"
    requests.storage: "1Gi"
    count/deployments.apps: "2"
    count/jobs.batch: "2"
~~~

This quota is **designed for the lab namespace**, not standard sizing for every app. Limits are chosen so quota-exceedance events appear with very few Pods:

- `pods: "3"` lets us observe what happens when a Deployment scales from 2 to 4.
- `requests.cpu` and `limits.cpu` keep both **total requests** and **total container limits** bounded.
- `services.loadbalancers: "0"` and `services.nodeports: "0"` block two public Service types that commonly incur cost or exposure.
- `count/jobs.batch` prevents accumulating Job objects; TTL/CronJob cleanup is still needed.
- `requests.storage` and `persistentvolumeclaims` prevent unchecked PVC creation, though **no PVCs are created** in the lab.

**Never apply this manifest to a namespace hosting other workloads.** Tight caps can stop their controllers from replacing Pods after rollouts, scale-outs, or node failures.

### 2.4. Quotas Apply at Object Creation/Update Time

ResourceQuota does not continuously terminate running Pods or scale down replicas if you lower `hard` below `used`. Subsequent creation/update requests can be blocked until usage falls below the cap. Gather baseline `used`/`hard` and coordinate rollouts with owners.

When a Deployment with `spec.replicas=5` is admitted by the API, its **ReplicaSet** may fail to create all 5 Pods due to quota. Result:

~~~text
Deployment desired replicas: 5
ResourceQuota hard pods: 3
Running/Pending Pods: max 3 under quota
ReplicaSet Events: FailedCreate / exceeded quota
Deployment availableReplicas: may remain below desired
~~~

This shows the **guardrail working as intended**, yet also signals an availability issue to address; never equate a working quota with “the app scaled fine.”

### 2.5. One Namespace Can Have Multiple ResourceQuotas

All quotas in a namespace are evaluated on matching requests; **every matching quota** must permit the request. Another quota with a lower cap can block Pod creation even while `preview-budget` has headroom.

Therefore, runbooks must inspect **all quotas**:

~~~bash
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get resourcequota -o yaml
~~~

Do not read only the `ResourceQuota` created by your Helm chart. Additional quotas may be injected by platform/GitOps policy templates or namespace provisioning controllers.

### 2.6. Quotas Differ From Real Node Capacity

Suppose quota allows `requests.cpu=600m`, while the node pool is temporarily out of allocatable CPU:

- The API server can accept the Pod request because **quota has room**.
- The scheduler leaves the Pod `Pending` with Event `Insufficient cpu`.
- The node autoscaler can add a node **if installed, within cloud quotas, and allowed by node group config**.

Conversely, the node pool may have abundant free CPU while `requests.cpu` quota is exhausted: admission rejects the Pod **before the scheduler ever sees it**. Never fix quota rejections by adding nodes, and never fix scheduling shortages by loosening quotas when `hard` hasn't been reached.

## 3. LimitRange: Defaults and Bounds per Container/PVC

### 3.1. ResourceQuota Sums the Aggregate; LimitRange Controls the Unit

With only a `ResourceQuota` `limits.cpu=1500m`, a single container claiming a 1000m CPU limit can consume most of the namespace budget. Conversely, with a LimitRange capping each container at 500m and no ResourceQuota, a user can create **many** 500m containers with a huge aggregate footprint.

**Both mechanisms belong together:**

~~~text
ResourceQuota:
  Total Pods, total CPU/memory requests/limits,
  storage requests, object counts

LimitRange:
  What are min/max bounds per Container/Pod/PVC?
  If resources are omitted, what defaults apply?
~~~

### 3.2. Sample LimitRange for the Lab Namespace

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: preview-container-policy
  namespace: preview-quota-lab
spec:
  limits:
    - type: Container
      min:
        cpu: 25m
        memory: 32Mi
      max:
        cpu: 500m
        memory: 512Mi
      defaultRequest:
        cpu: 100m
        memory: 64Mi
      default:
        cpu: 250m
        memory: 128Mi
    - type: PersistentVolumeClaim
      min:
        storage: 128Mi
      max:
        storage: 1Gi
~~~

Explanation:

- `min` and `max` apply per `type` to reject containers/PVCs requesting less or more than permitted.
- `defaultRequest` fills omitted CPU/memory requests; `default` fills omitted CPU/memory limits during applicable admission.
- These are **admission-time defaults** and do not modify pre-existing Pods.
- `PersistentVolumeClaim` min/max caps **requested PVC size**, not actual filesystem writes.
- Never rely on defaults to hide missing resource profiles on images or sidecars; production workloads should declare explicit requests/limits.

When a container omits resource fields, fields may be defaulted by LimitRange or API limit-to-request semantics. Inspect the **post-admission Pod object** via `kubectl get pod -o yaml`; never assume every field from the source manifest.

### 3.3. Why Defaults Can Cause Unexpected Errors

Suppose a LimitRange sets `default` cpu=250m and `defaultRequest` cpu=100m, while ResourceQuota has only 200m of `limits.cpu` left. Creating a new Pod without CPU fields injects a 250m limit → exceeds quota and **is rejected**.

With sidecars or init containers, aggregate resource budgets follow Kubernetes semantics:

- For regular app containers, requests normally **sum across concurrently running containers**.
- For run-to-completion init containers, effective request typically takes the **maximum between the regular container sum and the largest init container** (with nuances for restartable init/sidecars and Pod overhead by version).
- Pod overhead, if RuntimeClass defines it, adds to resource accounting.
- Compute quotas and the scheduler evaluate **effective Pod resources**, not simply Pod count times the first container's limit.

**Never** set excessively high LimitRange defaults for every container expecting namespace quota to retain plenty of room.

### 3.4. QoS and Runtime Behavior When Limits Are Hit

| State | Meaning | Do Not Confuse With |
| --- | --- | --- |
| `Guaranteed` | Every container has CPU and memory `request=limit` (per QoS semantics) | Does not guarantee latency or protect from node failure. |
| `Burstable` | Has requests/limits without meeting Guaranteed | Does not allow bypassing namespace quotas. |
| `BestEffort` | No CPU/memory requests/limits | Not inherently good for sandboxes; easily evicted under node pressure. |
| CPU limit | Runtime can throttle container when reaching limit | Not an API admission denial. |
| Memory limit | Container can be `OOMKilled` when exceeding | Not ResourceQuota “killing Pods for live usage.” |
| Ephemeral-storage limit | Kubelet can evict Pod when usage exceeds limit | Not PVC quota, and does not purge external logs. |

ResourceQuota evaluates **declarations**; kubelet/runtime enforces **live usage**. When CPU limits are too tight, adding Pods or raising limits within quota may require budget updates—only after measuring throughput, latency, and node capacity.

## 4. Configuring Limits by Environment Type

### 4.1. Base Budgets on Needs Rather Than Copying One Profile

| Profile | Pods | CPU/Memory Requests | Persistent Storage | Main Risk |
| --- | --- | --- | --- | --- |
| **PR Preview** | Small, per release | Enough for smoke tests, not stress tests | Prefer ephemeral; PVC only if needed | Orphaned Namespaces/Services/Ingresses lingering after merge. |
| **Learning sandbox** | Few and capped | Low requests, strict per-container max | Restricted storage; no premium cloud tier by default | Users accidentally looping creations or attempting root/host access. |
| **Integration test** | Sized to test suite | Must suffice to run tests accurately | May need test PVCs, snapshots with cleanup | False-negative test failures if quota is tighter than real profile. |
| **Untrusted batch** | Bounded parallelism/concurrency | Capped per Job/Pod with timeouts | Scratch + output quotas | Retries, batch data growth, CPU runaways, and network abuse. |
| **Approved performance test** | Load-planned with separate quota | Headroom with hard ceiling | Synthetic data with lifecycle | Can create noisy neighbors even within valid requests. |

An overly starved preview causing constant CPU throttling can **misrepresent application behavior during review**. Thus budgets should not simply be “as cheap as possible”—they must support the agreed test purpose.

### 4.2. Calculate Projected Totals Before Choosing Quotas

Suppose a preview runs 2 app Pods, each with:

~~~text
requests: CPU 100m, memory 64Mi
limits:   CPU 250m, memory 128Mi
~~~

With both Pods running:

\[
\text{CPU requests} = 2 \times 100m = 200m
\]

\[
\text{Memory requests} = 2 \times 64Mi = 128Mi
\]

With example quota `600m requests.cpu`, 400m CPU requests remain for other Pods; yet `pods: 3` allows at most **one additional non-terminal Pod** if no others exist. Scaling the Deployment to 4 hits the Pod-count cap before CPU/memory.

**Rollout note:** Deployments using `maxSurge` can spawn new Pods while old Pods still exist, so a zero-disruption rollout of 2 replicas may need capacity for **more than 2 Pods**. Overly tight quotas can stall `RollingUpdate`, especially with `maxUnavailable=0`. This is a core trade-off between cost and safe updatability.

### 4.3. Budgets Need Both Request and Limit Dimensions

- **Requests quota** caps the capacity the scheduler treats as committed to the namespace.
- **Limits quota** caps aggregate nominal container limits, though actual total CPU usage also depends on Pod activity and node resources.
- **Pod count** limits prevent hundreds of tiny Pods from imposing control-plane and scheduling overhead.
- **Object-count** limits stop runaway creation of ConfigMaps, Secrets, Jobs, PVCs, and Services.
- **Cloud budgets/TTLs** cover costs that bypass quotas or persist regardless of Pod counts.

Do not cap `requests.cpu` alone while leaving `limits.cpu` unbounded; a Pod with tiny requests and high CPU limits can cause node contention during bursts.

## 5. Network Isolation and Resource Access

### 5.1. Namespaces Do Not Automatically Isolate Networking

In many clusters, a Pod in Namespace A can reach Pods/Services in Namespace B by IP or DNS unless blocked by network policies. Namespaces organize API objects; **they are not firewalls**.

For previews and sandboxes:

- By default, **disallow ingress from other workloads** unless required.
- By default, **disallow arbitrary egress** to the Internet, metadata endpoints, or production databases.
- Open only DNS, API/service endpoints, and upstreams required for testing.
- Do not expose public Services/Ingresses/Gateways by default; if review URLs are needed, use authenticated ingress/routes with TTLs.
- Never allow sandboxes to access production Secrets, credentials, or cloud IAM roles.

### 5.2. Default-Deny NetworkPolicy

Example manifest—**apply only to an isolated lab namespace if the CNI enforces NetworkPolicy**:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: deny-all-ingress-egress
  namespace: preview-quota-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Meaning:

1. `podSelector: {}` selects **all Pods in the namespace**.
2. Including `policyTypes` with no `ingress`/`egress` rules isolates Pods and allows no normal ingress/egress under NetworkPolicy semantics.
3. If the app needs DNS, a test database, or an internal service, add explicit **allow policies**.
4. Multiple NetworkPolicies selecting the same Pod combine via the **union of allow rules**; a default-deny never overrides an overly broad allow policy created elsewhere.

**Limitation:** policies only take effect when enforced by the CNI/network policy engine. Storing a NetworkPolicy object **does not prove** packets are dropped. Node interactions, host networking, plugin quirks, and special paths must be verified per CNI.

### 5.3. Allowing DNS Requires Verifying Actual Cluster Labels

If a Pod needs DNS resolution, an egress allow rule toward CoreDNS/`kube-dns` on TCP/UDP 53 may be needed, yet DNS Pod labels **vary across clusters**. Conceptual example:

~~~yaml
# Egress excerpt; use only if actual DNS Pod labels match.
egress:
  - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
        podSelector:
          matchLabels:
            k8s-app: kube-dns
    ports:
      - protocol: UDP
        port: 53
      - protocol: TCP
        port: 53
~~~

This is **not a complete NetworkPolicy**, and `k8s-app: kube-dns` is illustrative only; many clusters use different labels, node-local DNS, or custom dataplanes. Never open `0.0.0.0/0` egress just because DNS failed; verify exact endpoints and your policy engine.

### 5.4. Blocking Public Exposure Requires Multiple Layers

The sample ResourceQuota sets:

~~~yaml
hard:
  services.loadbalancers: "0"
  services.nodeports: "0"
~~~

This blocks creating LoadBalancer/NodePort Services **inside the namespace** where quota enforces. Still add:

- RBAC restricting Ingress/Gateway/HTTPRoute creation to approved controllers/CI.
- Admission policies validating hostnames, annotations, `loadBalancerClass`, or infrastructure-specific exposure fields.
- DNS and certificate automation issuing hostnames only with ownership and TTLs.
- NetworkPolicies restricting actual Pod endpoints.
- Cloud budgets tracking LBs, public IPs, network egress, and storage.

**Do not** treat a Service quota as a promise that “previews cannot reach the Internet.” Pods with open egress can still send data outbound, and external resources can route to internal Services if platform configuration allows.

## 6. RBAC, Pod Security, and Sandbox Trust Boundaries

### 6.1. Reduce Identity Privileges Before Granting Quotas

Quotas govern **resources inside a namespace**. If a sandbox ServiceAccount holds a `cluster-admin` ClusterRoleBinding or rights to create namespaces/ClusterRoles/Nodes, it can create resources elsewhere and bypass quota scope.

Principles:

- Preview CI should create/update/delete only required **namespaced resources** in its preview namespace.
- Creating/deleting Namespaces, ResourceQuotas, LimitRanges, and editing security policies belong to owner-controlled platform provisioning workflows.
- Never grant `update namespaces` to sandbox Pods/CI if that lets them change Pod Security Admission labels or protective metadata.
- Avoid broad ClusterRoleBindings, `bind`/`escalate`/`impersonate`, or broad `system:serviceaccounts` grants when namespace-only actions suffice.
- Disable `automountServiceAccountToken` on Pods that do not call the Kubernetes API.
- For previews running untrusted PR code, **never inject deploy credentials into Pods**, never mount cloud admin tokens, and restrict egress.

### 6.2. An Observer Role Is Smaller Than an Admin Role

Example namespaced Role for viewing preview state:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: preview-observer
  namespace: preview-quota-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "events"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets"]
    verbs: ["get", "list", "watch"]
~~~

This is a **read-only example; do not apply it in the lab**, since creating Roles/RoleBindings is not required for the quota steps. Note that `pods/log` can expose sensitive data if apps log tokens or PII; control who is bound to the Role.

### 6.3. Pod Security Admission for Previews

A sandbox namespace should generally target **PSS Restricted** when images support it:

~~~bash
# Only on a LAB namespace you own; never apply to shared namespaces.
kubectl label namespace preview-quota-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
~~~

For Linux Pods, Restricted commonly requires:

- `runAsNonRoot: true` and non-zero UID.
- `seccompProfile.type: RuntimeDefault` or another valid profile.
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]` on containers.
- No `privileged`, `hostPath`, `hostNetwork`, or PSS-prohibited host namespaces.

**Never** enforce Restricted on a production namespace without testing images, init containers, sidecars, Jobs, and volumes first. Existing Pods keep running, yet new Pods get rejected after rollouts or HPA scale-outs.

### 6.4. A Namespace Is Not a Hard Security Boundary for Untrusted Code

When executing code from external fork PRs or untrusted users:

- You may need a **dedicated node pool**, a RuntimeClass with a sandboxed container runtime if platform-supported, or a **dedicated cluster/virtual cluster** per threat model.
- Do not co-locate workloads needing kernel/host privileges near production data or sensitive workloads relying solely on Namespaces.
- Restrict privileged Pods, host mounts, Kube API tokens, and cloud metadata access.
- Pair CPU/memory/disk quotas with network-layer egress bandwidth and destination controls.
- Consider supply-chain checks, image signing, scanning, and dependency provenance.

Kubernetes RBAC and ResourceQuota are key tools for **soft multi-tenancy**, yet do not protect against every container escape, kernel/node DoS, or CNI-bypassing traffic.

### 6.5. Who May Edit ResourceQuota and LimitRange?

If a workload can self-`patch resourcequotas` or `update limitranges` inside its namespace, it can weaken guardrails unless blocked by another admission policy. Therefore:

- Platform owns budget/guardrail objects or reconciles them via a trusted GitOps controller.
- App teams adjust Deployments/Jobs within budget, **never** raising quotas themselves.
- Detect drift and audit changes to quota hard caps, PSA labels, and NetworkPolicies.
- Budget increases require a request, owner, expiration, and projected cost; never raise ceilings indefinitely just to silence `exceeded quota`.

## 7. Controlling Jobs, HPA, and Controllers That Can Spawn Resources Continuously

### 7.1. Pod-Count Quota Is an Emergency Brake, Not a Retry Strategy

Suppose a Job fails with a non-zero exit code. If configured with excessive retries, its controller repeatedly creates Pods; `pods` quota caps simultaneous non-terminal Pods, yet **does not replace**:

- `backoffLimit` and `activeDeadlineSeconds` to cap retries and runtime.
- `parallelism` and `completions` to bound concurrency and total work.
- `ttlSecondsAfterFinished` to clean up finished Job objects after a delay.
- Tracking pod failures, retry counts, and business idempotency.
- Bounding log size, outputs, external requests, and processed messages.

A Job creating a new Pod once the prior Pod becomes terminal can keep retrying within the Pod-count budget. Setting `pods: 3` does not mean “the Job runs at most three times.”

### 7.2. Sample Job With Bounded Time and Concurrency

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: sandbox-batch-example
  namespace: preview-quota-lab
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 1
  activeDeadlineSeconds: 180
  ttlSecondsAfterFinished: 600
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: task
          image: busybox:1.36
          command: ["sh", "-c", "echo sandbox-task; sleep 5"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
              ephemeral-storage: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
              ephemeral-storage: 64Mi
~~~

This is a **reference example**, not required in the Section 10 lab because a Pod quota of 3 alongside a 2-replica Deployment leaves little capacity margin. `activeDeadlineSeconds` bounds Job execution time; it does not abort an external request already sent or guarantee business-level rollback.

`ttlSecondsAfterFinished` applies only to Jobs managed by the TTL controller—**not** to entire namespaces or PVCs. For CronJobs, manage `concurrencyPolicy`, `startingDeadlineSeconds`, and history limits independently, without mistaking `Forbid`/`Replace` for “exactly-once execution.”

### 7.3. HPA Scale-Out Can Hit Quota

~~~mermaid
flowchart LR
    Load["Load rises"]
    HPA["HPA raises desiredReplicas"]
    Deploy["Deployment raises replicas"]
    RS["ReplicaSet creates Pod"]
    Quota{"ResourceQuota has room?"}
    Ready["Pod created and enters scheduling"]
    Deny["FailedCreate: exceeded quota"]
    Load --> HPA --> Deploy --> RS --> Quota
    Quota -->|"Yes"| Ready
    Quota -->|"No"| Deny
~~~

HPA **does not raise** ResourceQuota. Setting `maxReplicas` above the namespace Pod/CPU budget lets HPA ask for more replicas without actual backend capacity, worsening latency and error rates under load.

Capacity headroom math should include:

~~~text
quota pod count >= baseline replicas
                 + rollout surge allowance
                 + batch/debug Pod allowance
                 + operational reserve
~~~

This is not a fixed formula for every workload: StatefulSets, DaemonSets, Jobs, and sidecars behave differently. Choose ceilings after testing **rollouts under load, scale-out, and recovery after node failures**.

### 7.4. PriorityClass Is Not a License to Break Quotas

PriorityClass/preemption affects scheduling when node resources run short; it does not bypass namespace ResourceQuotas. A sandbox must never pick high PriorityClasses reserved for production or critical system components.

In advanced multi-tenant designs, ResourceQuotas using `scopeSelector` for `PriorityClass` can be added, provided the platform restricts **who can create/use PriorityClasses** via admission and evaluates scheduling/preemption side effects.

Never assign an ultra-high PriorityClass to a preview just to clear `Pending`; doing so can preempt lower-priority Pods and breach other tenants' SLOs.

### 7.5. API Object Count vs. Controller “Churn”

Object-count quotas cap **simultaneously existing** objects, yet a buggy controller can rapidly create and delete objects, generating **API server churn** without exceeding concurrent counts.

Additional defenses:

- Controller and Job backoff/retry budgets.
- Cluster-level API Priority and Fairness (platform-operated) to shield the API server from overloaded clients.
- Concurrency/worker caps in CI or preview provisioners.
- Object quotas, timeouts, namespace lifetimes, and alerts on create/delete rates.
- Admission policies targeting specific resource kinds/operations to block known abuse patterns.

Never tune cluster-scoped API Priority and Fairness just to work around a misbehaving sandbox Job. Stop/fix the workload and throttle at the request source first.

## 8. Preview Lifecycle: Create With a Budget, Delete on Time

### 8.1. Every Environment Needs an Identity and Expiration Timestamp

A CI-provisioned preview needs metadata showing accountability:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: preview-pr-142-example
  labels:
    environment: preview
    managed-by: preview-provisioner
    team: payments
  annotations:
    preview.example.com/pull-request: "142"
    preview.example.com/owner: "payments-team"
    preview.example.com/expires-at: "2026-12-02T18:00:00Z"
~~~

This is an **illustrative manifest—do not use it to create a live namespace**. An expiration annotation **does not activate any built-in Kubernetes TTL controller**. A dedicated platform cleanup controller or CI workflow must read it and perform cleanup within granted permissions.

Essential metadata:

- **Owner/team** for pre-expiry warnings and renewal approvals.
- **Creation source** such as PR/commit/release ID to avoid accidentally deleting long-lived namespaces.
- **Expiration timestamp** in explicit UTC/timezone rather than inferring lifespan from branch names.
- **Policy tier** or budget profile tied to the preview/test type.
- **Managed-by** and source-of-truth tracking who may edit or delete.

If untrusted PR authors can alter labels/annotations, never rely on those labels alone to drive deletion or expand quotas. The platform provisioning controller must verify ownership via a trusted upstream system.

### 8.2. Standard Lifecycle Workflow

~~~mermaid
flowchart LR
    Request["PR / sandbox request"]
    Validate["Verify owner\nbudget + approvals"]
    Create["Create namespace\nguardrails before app"]
    Deploy["Deploy bounded workload"]
    Monitor["Track quota + cost\nexpiry warnings"]
    Grace["Disable access / drain\nif needed"]
    Cleanup["Delete scoped objects\nand cloud resources"]
    Verify["Verify zero lingering\nresources or spend"]
    Request --> Validate --> Create --> Deploy --> Monitor --> Grace --> Cleanup --> Verify
~~~

The creation phase must **bootstrap guardrails** (ResourceQuota, LimitRange, PSA labels, RBAC, NetworkPolicy) before granting app CI permission to deploy workloads. Granting deploy permissions before applying quotas leaves a race window where pipelines can create unbounded resources.

### 8.3. Different Kinds of “TTL”

| Mechanism | Applies To | Does Not Apply To |
| --- | --- | --- |
| `Job.spec.ttlSecondsAfterFinished` | Complete/Failed Jobs when TTL controller supports | Namespaces, PVCs, Services, Deployments, CronJobs. |
| CronJob history limits | Retained succeeded/failed Jobs per schedule and controller | Automatically deleting exported data, outputs, or PVCs. |
| OwnerReferences / garbage collection | Resources with valid owner links | Cleaning up external cloud resources or cluster-scoped objects unless owned properly. |
| Namespace deletion | Namespaced resources deleted with namespace lifecycle | External buckets, cloud DBs, retained PVs, DNS/CI artifacts; finalizers can hold namespace Terminating. |
| Preview expiry controller/CI | Platform-built automation deleting expired namespaces/releases | **Not a built-in TTL** on Namespaces. |

A cleanup CronJob holding permission to delete Namespaces is a **cluster-wide sensitive task**—never expose its token inside sandboxes. Use a platform-managed controller with owner validation, target-list dry-runs, approvals/limits, and audit logs.

### 8.4. Keeping Cleanup Safe

A sound cleanup workflow:

1. Verify the namespace matches **`managed-by`**, owner, PR ID, expiry, and is not on a protected list.
2. Inspect current state to confirm no workloads/PVCs/data must be preserved per policy.
3. Send warnings prior to TTL or offer an approved renewal path.
4. Halt deployment pipelines first to avoid races between deploy and delete.
5. Delete within verified owner/scope; check finalizers and controller-managed cloud resources.
6. Confirm the Namespace disappears and external resources are freed.
7. Log an audit event recording who deleted and why, without logging Secrets or tokens.

**Never** run scripts like `kubectl delete namespace --all` or match broad prefixes on production clusters. And never manually strip finalizers just to “speed up deletion” without understanding the consequences; doing so can strand billed LoadBalancers, volumes, or cloud resources.

### 8.5. PVCs and Storage Need Dedicated Policies

A PVC in a preview can:

- Use an expensive StorageClass with added IOPS/throughput charges.
- Create a PV with `persistentVolumeReclaimPolicy: Retain`, leaving the backend disk alive after PVC/Namespace deletion.
- Generate snapshots/backups that survive Namespace deletion.
- Store user data or production copies if test workflows copy real data.

Thus, `requests.storage=1Gi` caps only **declared storage requests** in the Namespace, not total financial exposure. Preview designs should prefer **synthetic data**, economical storage tiers, lifecycle-managed snapshots, explicit cleanup, and sensitive-data governance.

### 8.6. Cost Ceilings Must Also Be Enforced Outside Namespaces

One team creating 100 preview namespaces with 3 Pods each **can reach 300 Pods** without a single namespace exceeding its quota. Therefore, platforms also need:

- Maximum concurrent previews **per team, per repository, and per environment**.
- Aggregate node-pool, cloud account/project budgets, and billing alerts.
- Node autoscaler min/max, scheduling placement, and capacity reserved for production.
- Quotas across cloud APIs, external databases, object storage, monitoring/logging, and network egress.
- Preview expiration and automatic teardown on PR merge/close/expiry.
- Rate limits on Kubernetes API requests and CI runners.

This is a **multi-tier quota problem**. Namespace ResourceQuotas protect a single namespace from draining the cluster, yet cannot sum budgets across all Namespaces owned by one organization.

## 9. Limits Linked to Cost and Reliability

### 9.1. Quotas Do Not Directly Compute Cloud Invoices

Simplified model:

\[
C_{\text{total}} =
C_{\text{nodes}} + C_{\text{volumes}} + C_{\text{network}} +
C_{\text{LB}} + C_{\text{logs}} + C_{\text{managed services}}
\]

Where:

\[
C_{\text{nodes}} =
\sum_{i=1}^{n} \text{node-hours}_i \times \text{unit-price}_i
\]

Pod CPU limits do not map directly to dollars owed. If a node pool already has idle capacity, adding one Pod may not change node-hours immediately; yet large requests or rigid topology constraints can force provisioning an expensive new node.

### 9.2. Right-Size Requests to Avoid Both Waste and Contention

Suppose a sandbox app uses only 50m CPU at test peak yet declares `requests.cpu: 1000m`. Each Pod blocks as much scheduler budget as many smaller Pods, causing:

- Artificially low HPA CPU utilization due to the huge request denominator.
- Nodes appearing full by requests even when live CPU usage is low.
- Cluster Autoscaler launching extra nodes for unschedulable Pods.
- ResourceQuota hitting request caps prematurely.

Conversely, setting requests too low packs Pods densely, causing CPU contention and memory pressure. Base numbers on **observed metrics, p95/p99 usage, and test SLOs**, rather than minimizing requests solely to squeeze under quota.

### 9.3. Overly Tight Limits Can Break Self-Healing

A UI-review preview may work fine with 1 Pod, yet an integration test verifying rolling updates or failover may need at least 2 replicas plus `maxSurge` headroom.

With `pods: 3` quota:

- A 2-replica Deployment + 1 surge Pod can roll out depending on update settings.
- A 3-replica Deployment + 1 surge Pod can be blocked creating the new Pod.
- An active Job can compete for a rollout Pod slot.
- HPA trying to scale up hits quota and fails to add SLO capacity.

**Tailor quotas to test objectives** rather than forcing one cheapest profile onto every workflow. The goal is bounding risk without crippling functional verification.

### 9.4. Metrics Proving Environments Are Under Control

| Area | Metric / Observation | Goal |
| --- | --- | --- |
| Quota | `used/hard` for CPU/memory/PVCs/object counts | Spot budget pressure before hitting walls. |
| Scheduling | Pending Pods/`FailedScheduling` and node allocatable | Separate quota limits from node capacity shortages. |
| Runtime | CPU throttling, `OOMKilled`, ephemeral-disk evictions | Catch per-unit limits set too low. |
| Controller | Desired/Ready replicas, ReplicaSet `FailedCreate`, Job retries | Detect quotas blocking required operations. |
| Security | PSA denials, RBAC Forbidden, NetworkPolicy connectivity tests | Verify multi-layer isolation. |
| Cost | Node-hours, LBs, PVCs/PVs, egress, logs | Track real spend beyond Pod count. |
| Lifecycle | Preview age, `expires-at`, cleanup failures, `Terminating` namespaces | Prevent orphaned resources. |

Alert based on **quota usage percentage + growth rate** as well as rejection events. Thresholds like 80% or 90% are operational suggestions, not Kubernetes defaults; calibrate them to workload volatility and team response times.

## 10. Safe Practice: Quota and LimitRange Blocking Over-Budget Workloads

### 10.1. Context and Stop Conditions

This lab deploys **strictly inside a dedicated `preview-quota-lab` namespace created by the learner** on an approved practice cluster. Create no NodePorts, LoadBalancers, PVCs, or cluster-scoped configs; run no load generators; never touch production.

Goals to verify:

1. Namespace has **ResourceQuota** and **LimitRange** before any app creates Pods.
2. A 2-replica Deployment with small, Restricted-compatible containers creates Pods cleanly.
3. A request whose CPU limit exceeds `LimitRange.max` is rejected in **server-side dry-run**.
4. A request whose CPU request exceeds namespace quota is rejected in **server-side dry-run**.
5. Scaling the Deployment from 2 to 4 replicas: `pods: 3` quota allows the 3rd Pod yet blocks the 4th. Observe `ReplicaSet FailedCreate` and **immediately restore 2 replicas**.
6. Test a LoadBalancer Service via **server-side dry-run** without provisioning a real LB.
7. Clean up once results are recorded, only if the namespace is exclusively lab-owned.

**Do not run on a shared cluster unless the platform team approved quota/scaling tests**, because even small demo Pods consume cluster resources and touch the scheduler/registry.

### 10.2. Prerequisites

- `kubectl` connected to a lab cluster with verified kubeconfig context.
- Permission to create a namespace, label it, and create ResourceQuota, LimitRange, Deployment/Pods (plus NetworkPolicy if testing the optional network step).
- Capacity to schedule **2–3 small Pods** running `busybox:1.36`.
- Pod Security Admission in the namespace accepts the illustrative Restricted Linux configuration, or platform provides an equivalent tier.
- No extra default policies/quotas skewing the examples; if present, record them and interpret against live policy.
- Install no custom controllers, escalate no RBAC, expose no external ports, and use no sensitive data.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only when context points to an **approved sandbox cluster**:

~~~bash
kubectl create namespace preview-quota-lab
kubectl auth can-i create resourcequotas -n preview-quota-lab
kubectl auth can-i create limitranges -n preview-quota-lab
kubectl auth can-i create deployments.apps -n preview-quota-lab
kubectl auth can-i create pods -n preview-quota-lab
kubectl auth can-i update namespaces
kubectl -n preview-quota-lab get quota,limitrange
~~~

If the namespace already exists or holds others' resources, **do not reuse or delete it**. If you lack permissions to create guardrails, stop and ask the platform team for a pre-configured namespace with equivalent quota/LimitRange instead of asking for `cluster-admin`.

### Step 2 — Apply Pod Security Restricted to Your Dedicated Namespace

Only when permitted to edit the lab namespace **you just created**:

~~~bash
kubectl label namespace preview-quota-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite

kubectl get namespace preview-quota-lab --show-labels
~~~

In production, inspect and consider pinning `enforce-version` to a reviewed Kubernetes minor version; the lab uses cluster default to avoid assuming a fixed version. If the platform enforces other admission policies, results still reflect those controls.

### Step 3 — Install LimitRange First, Then ResourceQuota

Save `limitrange.yaml` by **copying the manifest from Section 3.2 verbatim**; save `quota.yaml` by **copying the manifest from Section 2.3 verbatim**. Both already specify `namespace: preview-quota-lab`.

~~~bash
kubectl apply --dry-run=server -f limitrange.yaml
kubectl apply --dry-run=server -f quota.yaml

kubectl apply -f limitrange.yaml
kubectl apply -f quota.yaml

kubectl -n preview-quota-lab get limitrange,resourcequota
kubectl -n preview-quota-lab describe limitrange
kubectl -n preview-quota-lab describe resourcequota
~~~

**Why before the Deployment?** Deploying workloads before guardrails allows Pods through with improper requests/limits. On shared clusters, platforms should bootstrap policies before granting deploy access to sandbox users.

Confirm active quotas:

~~~text
ResourceQuota preview-budget:
  pods=3
  requests.cpu=600m
  limits.cpu=1500m
  requests.memory=768Mi
  limits.memory=1536Mi
  requests.ephemeral-storage=768Mi
  limits.ephemeral-storage=1536Mi
  ...

LimitRange preview-container-policy:
  container min CPU 25m / memory 32Mi
  container max CPU 500m / memory 512Mi
  defaultRequest CPU 100m / memory 64Mi
  default CPU 250m / memory 128Mi
~~~

This is an **expected summary**, not verbatim output from `kubectl describe`. Platform-added quotas/LimitRanges may also apply; read all of them, not only the two lab names.

### Step 4 — Small Non-Root Deployment With Explicit Resource Fields

Save `deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: preview-sleeper
  namespace: preview-quota-lab
  labels:
    app: preview-sleeper
spec:
  replicas: 2
  selector:
    matchLabels:
      app: preview-sleeper
  template:
    metadata:
      labels:
        app: preview-sleeper
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: sleeper
          image: busybox:1.36
          command: ["sh", "-c", "echo preview-pod-started; exec sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
              ephemeral-storage: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
              ephemeral-storage: 128Mi
~~~

Safety highlights of this manifest:

- `replicas: 2` against `pods=3` hard cap; never spawns hundreds of Pods.
- Exposes no Service or ingress and calls no external endpoints.
- `automountServiceAccountToken: false` since the app needs no Kubernetes API access.
- Linux non-root, seccomp `RuntimeDefault`, drops `ALL` capabilities, and blocks privilege escalation, aligning with core Restricted checks.
- Explicit CPU, memory, and ephemeral-storage requests/limits for predictable quota accounting.
- Creates no PVCs, `hostPath`, or writable volumes; prints once to stdout and sleeps with a finite command.

In the lab:

~~~bash
kubectl apply --dry-run=server -f deployment.yaml
kubectl apply -f deployment.yaml
kubectl -n preview-quota-lab rollout status \
  deployment/preview-sleeper --timeout=120s
kubectl -n preview-quota-lab get deployment,pods -o wide
kubectl -n preview-quota-lab describe quota preview-budget
kubectl -n preview-quota-lab logs deployment/preview-sleeper -c sleeper
~~~

Expected **if image/runtime and node capacity allow**: two Pods Running/Ready. Total CPU requests ~`200m`, memory requests `128Mi`, ephemeral requests `128Mi`; CPU limits ~`500m`, memory limits `256Mi`. Verify actual `used` rather than merely multiplying, since Pod overhead/mutations can alter accounting.

### Step 5 — Negative Test: Container Exceeding LimitRange Max

Save `too-large-limit.yaml` (dry-run only):

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: too-large-limit
  namespace: preview-quota-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo dry-run"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 750m
          memory: 128Mi
          ephemeral-storage: 128Mi
~~~

`LimitRange.max.cpu` is `500m` per container, while the manifest asks for a `750m` limit:

~~~bash
kubectl apply --dry-run=server -f too-large-limit.yaml
~~~

**Expected:** API rejects citing `LimitRange` and CPU exceeding max, or another admission error if the cluster enforces additional policies. Do not create a real Pod; this tests the guardrail rather than being a bug to “fix” by loosening LimitRange in the sandbox.

### Step 6 — Negative Test: Request Exceeding Aggregate ResourceQuota

Save `exceeds-quota.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: exceeds-namespace-cpu
  namespace: preview-quota-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo dry-run"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 500m
          memory: 64Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 500m
          memory: 128Mi
          ephemeral-storage: 128Mi
~~~

The new Pod **stays within per-container CPU max** since its 500m limit equals LimitRange's max. However, with the two initial Pods active:

~~~text
Prior used CPU requests:           2 × 100m = 200m
Test Pod CPU request:                         500m
Projected total if admitted:                  700m
ResourceQuota hard requests.cpu:              600m
Expected outcome: rejected for exceeding by 100m
~~~

Test without creating a Pod:

~~~bash
kubectl -n preview-quota-lab describe quota preview-budget
kubectl apply --dry-run=server -f exceeds-quota.yaml
kubectl -n preview-quota-lab get pod exceeds-namespace-cpu
~~~

`kubectl get pod` normally returns `NotFound` after dry-run since no Pod was persisted to the API. Policy engines/clusters may word validation errors differently; read your actual namespace's **reason and quota `hard/used`** rather than guessing from sample output.

**Important precondition:** both initial Pods must already exist and count toward compute quota. If the Deployment remained Pending without Pod objects or was deleted, `used` will differ; check baseline before the negative test.

### Step 7 — Controlled Scale-Out to Observe Controller Blocked by Quota

Proceed only inside your own lab namespace when 2 Pods are Running, quota `pods: 3`, and no other workloads exist:

~~~bash
kubectl -n preview-quota-lab get deployment preview-sleeper
kubectl -n preview-quota-lab describe quota preview-budget

# Controlled scale-out: quota caps non-terminal Pods at 3.
kubectl -n preview-quota-lab scale \
  deployment/preview-sleeper --replicas=4

kubectl -n preview-quota-lab get deployment,replicasets,pods
kubectl -n preview-quota-lab get events --sort-by=.lastTimestamp
kubectl -n preview-quota-lab describe replicaset \
  -l app=preview-sleeper
~~~

**Expected outcome:** Deployment desires 4 replicas; ReplicaSet creates a 3rd Pod yet is rejected creating the 4th due to `pods: 3`. Events may show `FailedCreate`, `exceeded quota`, and `requested`/`used`/`limited` per Kubernetes version.

Observe briefly, then **restore the configuration**:

~~~bash
kubectl -n preview-quota-lab scale \
  deployment/preview-sleeper --replicas=2
kubectl -n preview-quota-lab rollout status \
  deployment/preview-sleeper --timeout=120s
kubectl -n preview-quota-lab get deployment,pods
kubectl -n preview-quota-lab describe quota preview-budget
~~~

If an existing Pod hit startup/Node failures, outcomes may differ; the goal is recognizing the **quota error category** rather than insisting on 3 Ready Pods. Never scale to dozens of replicas “just to be sure,” and never delete someone else's Pods to make quota headroom.

**Lesson:** controllers continue reconciling `spec.replicas=4`, while ResourceQuota admission blocks Pod creation. This is a **cost-safety condition that can slow rollouts/scaling**, so design it alongside capacity and SLOs.

### Step 8 — Test Public Service Blocking via Server Dry-Run Only

Save `forbidden-loadbalancer.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: preview-public-test
  namespace: preview-quota-lab
spec:
  type: LoadBalancer
  selector:
    app: preview-sleeper
  ports:
    - name: http
      port: 80
      targetPort: 8080
      protocol: TCP
~~~

**DO NOT apply a real Service**; run only:

~~~bash
kubectl apply --dry-run=server -f forbidden-loadbalancer.yaml
kubectl -n preview-quota-lab get services
~~~

Because `services.loadbalancers: "0"`, the new LoadBalancer Service request **is expected to be rejected**. This tests API admission without asking any cloud provider to create a real LB thanks to server dry-run.

Do not conclude “all public exposure paths are blocked”—Ingress, Gateway, HTTPRoute, and external controllers follow separate policies requiring their own RBAC, admission, and network controls.

### Step 9 — Optional: Default-Deny NetworkPolicy

Only if your CNI supports NetworkPolicy and you have permission to create policies in your dedicated lab namespace:

~~~bash
kubectl auth can-i create networkpolicies.networking.k8s.io \
  -n preview-quota-lab
~~~

Save the manifest from Section 5.2 as `deny-network.yaml`, then run:

~~~bash
kubectl apply --dry-run=server -f deny-network.yaml
kubectl apply -f deny-network.yaml
kubectl -n preview-quota-lab get networkpolicy
kubectl -n preview-quota-lab describe networkpolicy \
  deny-all-ingress-egress
~~~

The lab Deployment only sleeps and logs, **needing no** Pod-to-Pod traffic, so default-deny does not break the demo. Still, claiming network isolation works requires testing connectivity with an authorized client and live CNI; the object's existence alone is insufficient. Never open Internet egress just to work around blocked DNS or test clients.

If the CNI lacks support or you lack permissions, **skip this step and note the gap**. ResourceQuota and LimitRange can still be learned independently.

### Step 10 — Record Evidence and Clean Up

Results log table:

| Test | Expected Status | Evidence to Save |
| --- | --- | --- |
| LimitRange/ResourceQuota created | `get/describe` shows hard caps and defaults | YAML or sanitized output. |
| 2-replica Deployment | Two Pods exist and reach Ready if infra is healthy | `get deployment/pods`, quota `used`. |
| 750m CPU limit Pod | **Server dry-run Denied** due to 500m max | API error and relevant resource field. |
| 500m CPU request Pod against 200m baseline | **Server dry-run Denied** because 700m > 600m `requests.cpu` | Quota `used/hard` and API error. |
| Scale Deployment to 4 | Desired=4, Pod count capped at quota=3 | ReplicaSet `FailedCreate` Events and Pod count. |
| Restore replicas to 2 | Desired/Ready recover | Rollout status and quota `used`. |
| LoadBalancer Service dry-run | **Denied** per `services.loadbalancers=0` | API error; no new LB created. |
| Optional NetworkPolicy | Policy object exists; enforcement requires separate test | CNI/version/policy output. |

Before deleting:

~~~bash
kubectl config current-context
kubectl -n preview-quota-lab get deployment,replicaset,pod
kubectl -n preview-quota-lab get resourcequota,limitrange,networkpolicy
kubectl -n preview-quota-lab get service,pvc,job
~~~

**Only when you created `preview-quota-lab` exclusively and it contains no one else's data:**

~~~bash
kubectl delete namespace preview-quota-lab
~~~

If the namespace was platform-provisioned for shared use, **do not delete the Namespace**; remove only the lab's resources with owner approval and leave shared quotas/LimitRanges untouched. Wait for deletion to complete and verify external resources if controllers manage any.

**Never create anything on a real cluster just to run these commands**: the lab is designed for an isolated environment, never direct execution in production clusters.

## 11. Observing Quotas and Alerting Before Pods Get Blocked

### 11.1. Basic Observation Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get limitrange
kubectl -n TEN_NAMESPACE describe limitrange

kubectl -n TEN_NAMESPACE get deployment,replicaset,pod,job,cronjob
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

If Metrics Server and RBAC are available:

~~~bash
kubectl -n TEN_NAMESPACE top pods
~~~

**Do not confuse `kubectl top` with quota accounting.** `top` measures near-real-time CPU/memory usage; `ResourceQuota.status.used` reports requested/counted budget. A Pod using 20m CPU while requesting 300m still consumes 300m of `requests.cpu` quota.

### 11.2. Reading Near-Exhausted Quotas

Illustrative example:

~~~text
ResourceQuota preview-budget
Resource                    Used     Hard
pods                        3        3
requests.cpu                300m     600m
requests.memory             192Mi    768Mi
limits.cpu                  750m     1500m
limits.memory               384Mi    1536Mi
~~~

**The first bottleneck is Pod count**, even though half the CPU request quota remains. Raising `requests.cpu` will not allow a fourth Pod; either reduce Pod counts or adjust the Pod cap via change control if the test genuinely needs it.

Conversely:

~~~text
pods                        2        3
requests.cpu                590m     600m
~~~

Pod count has a slot left, yet only 10m CPU request budget remains; a new Pod requesting 100m will be rejected absent another matching quota arrangement.

### 11.3. Risk-Based Alerts

| Alert | Meaning | Owner to Act |
| --- | --- | --- |
| CPU/memory requests quota near hard | Soon unable to admit Pods with typical requests | Tenant owner/platform reviews sizing. |
| Pod quota hard limit hit | Deployments/Jobs/HPA may hit `FailedCreate` | App owner reviews desired/ready and job concurrency. |
| PVC/storage quota elevated long-term | Preview data was never cleaned up | Storage/platform and preview owner. |
| Jobs/ConfigMaps/Secrets counts rising monotonically | Controllers/CI leaking objects or broken cleanup | CI/workload owner. |
| Node CPU pressure / OOM / throttling | Runtime contention, distinct from quota | App + platform via metrics/Events. |
| Expired preview still holds resources | Broken TTL/provisioner/namespace deletion | Preview platform owner. |
| Node-hours/egress/LB spend climbing | Spend outside Pod quotas or across namespaces | FinOps/platform. |
| Quota/LimitRange edited outside GitOps | Weakened guardrails or config drift | Security/platform audit. |

Never alert solely on one static percentage for volatile workloads without measuring. Base thresholds on headroom needed for rollouts/recovery and realistic team response times.

## 12. Runbook: Distinguishing Quota, Scheduling, Runtime, and Security

### 12.1. Start From the Point of Failure

~~~mermaid
flowchart TD
    A["Workload fails to serve"]
    B{"Was the Pod object created?"}
    C["Inspect API error or<br/>ReplicaSet/Job FailedCreate"]
    D{"Is Pod Pending?"}
    E["Inspect FailedScheduling<br/>nodes/resources/taints"]
    F{"Are containers Running and Ready?"}
    G["Image/mount/permissions,<br/>OOM/throttling, probes"]
    H["Inspect Service/NetworkPolicy,<br/>SLOs and downstream"]
    Q{"Admission reason?"}
    R["exceeded quota:<br/>ResourceQuota used/hard"]
    L["LimitRange max/min/default:<br/>requests and limits"]
    S["RBAC / PSA / admission:<br/>permissions and Pod security"]
    A --> B
    B -->|"No"| C --> Q
    Q -->|"Quota"| R
    Q -->|"LimitRange"| L
    Q -->|"Other"| S
    B -->|"Yes"| D
    D -->|"Yes"| E
    D -->|"No"| F
    F -->|"No"| G
    F -->|"Yes"| H
~~~

If the Pod **does not exist** because the API rejected creation, `kubectl logs TEN_POD` cannot diagnose it. Read the **request error** or **ReplicaSet/Job Events**. Only if the Pod exists and stays Pending should you focus on scheduler/node capacity.

### 12.2. Error and Action Table

| Symptom | Typical Cause | Verification Step |
| --- | --- | --- |
| `exceeded quota: preview-budget` | `used + requested` exceeds `hard` for a resource | `describe quota`, identify full resource, check replica/Pod budget. |
| `must specify requests.cpu/limits.memory` | Namespace quota requires declared resources; LimitRange didn't default or manifest omitted | Check quota hard, LimitRange defaults, and post-admission PodSpec. |
| `maximum cpu usage per Container is ...` | CPU limit/request exceeds `LimitRange.max` | `describe limitrange` and pinpoint offending container. |
| `minimum memory usage per Container is ...` | Request/limit below `min` | Inspect requests/limits; do not lower `min` arbitrarily. |
| Deployment apply succeeds yet Pods missing | ReplicaSet `FailedCreate` via quota/PSA/admission | `describe replicaset`, Events, and `quota used/hard`. |
| `FailedScheduling: Insufficient cpu` | Node allocatable/constraints lack capacity | `describe pod`, scheduler Events, requests, and node pool. |
| Pod Pending due to PVC | PVC Unbound, StorageClass/zone/accessMode | `describe pvc/pod`, StorageClass, storage quota, and provisioner. |
| `OOMKilled` | Container exceeded memory limit or app memory profile | Pod `lastState`/metrics and app logs; do not confuse with quota admission. |
| CPU throttling / high latency | Low CPU limit or contention | CPU throttling metrics, `requests/limits`, and workload load. |
| Ephemeral-storage eviction | Logs/`emptyDir`/writable layer used too much | Kubelet Events, ephemeral usage, image/log retention. |
| `Forbidden: cannot create pods` | RBAC/authorization | User/SA identity, verbs, namespace RoleBinding. |
| `violates PodSecurity restricted` | PSA blocked privileged Pod or missing `securityContext` | Namespace labels/version, containers/init/ephemeral specs. |
| LoadBalancer Service rejected | `services.loadbalancers: 0` or cloud exposure policy | `describe quota`; do not drop guardrails to grab a public IP. |
| NetworkPolicy exists yet traffic flows | CNI doesn't enforce, another allow rule, host/node path, wrong selector | Inventory networkpolicies and run controlled connectivity tests. |
| App cannot reach DNS/API | Default-deny egress, missing allow rule, or cloud firewall | Actual DNS endpoints, CNI policy, ServiceAccount/API reachability. |
| HPA wants 6 Pods, only 3 Running | Pod/CPU quota or scheduling | `get hpa`, `describe replicaset`, quota, and node Events. |
| Jobs finish yet new Jobs aren't created | Job object-count quota full | `get jobs`, `count/jobs.batch`, TTL/history policies. |
| Namespace stuck `Terminating` | Finalizers, APIService, storage/controller cleanup | `describe namespace` and finalizer owner; never strip blindly. |
| PVC deleted yet cloud bill continues | PV reclaim `Retain`, snapshots/external volumes | PV/backend inventory and storage ownership. |
| Quota `used` doesn't drop right away | Pod still Terminating, controller hasn't reconciled status, lingering objects | Check Pod phase, finalizers, quota status, and wait for reconciliation. |

### 12.3. When a Pod Is Rejected by ResourceQuota

Read inside the right namespace:

~~~bash
kubectl -n TEN_NAMESPACE get resourcequota
kubectl -n TEN_NAMESPACE describe resourcequota
kubectl -n TEN_NAMESPACE get limitrange
kubectl -n TEN_NAMESPACE describe limitrange
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Determine:

1. **Which ResourceQuota** blocked it? A namespace can hold multiple quotas.
2. Which resource exhausted its budget? `pods`, `requests.cpu`, `limits.memory`, `requests.storage`, `count/jobs.batch`...?
3. Which Pods/objects consume `used`? Are stale workloads waiting for cleanup?
4. Did a LimitRange inject default requests/limits making the Pod larger than its source manifest?
5. Are Terminating/Completed Pods or Jobs still occupying object-count quotas?
6. If expanding the budget is necessary, does the owner approve the cost and understand scale-out/rollout impact?

**Preferred actions:** clean up unneeded resources; tune concurrency/replicas sensibly; right-size requests with telemetry; raise quotas **only with approval** when the cluster truly has capacity. Never delete others' workloads or assign high PriorityClasses to bypass budgets.

### 12.4. When ResourceQuota Has Room Yet Pods Stay Pending

Inspect:

~~~bash
kubectl -n TEN_NAMESPACE get pod TEN_POD -o wide
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

For example, `FailedScheduling` citing `Insufficient memory` or node affinity:

- The scheduler evaluates **requests and constraints**, not average live CPU usage.
- Inspect node allocatable, taints/tolerations, affinity, topology spread, PVC topology, and PriorityClass.
- If a node autoscaler is present, check node pool limits, cloud quotas, and provisioning times with platform.
- Never raise ResourceQuota when quota is not the cause.

### 12.5. When an App Is Created Yet Fails at Runtime

Inspect:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

**Failures distinct from quota admission:**

- `OOMKilled` from hitting memory limits.
- CPU throttling from overly low CPU limits.
- `Permission denied` when a non-root container writes to a PVC.
- `Read-only file system` when an app writes to a path lacking a writable volume.
- `ImagePullBackOff` from registry/credentials/node-networking issues.
- Failed startup/readiness probes.

Base request/limit edits on app metrics and storage semantics; never strip PSA Restricted or grant host privileges just to fix file permissions.

### 12.6. When Pod Quota Blocks a Rolling Update

Suppose a 3-replica Deployment has `pods: 3` quota and RollingUpdate uses `maxSurge: 1` and `maxUnavailable: 0`:

~~~text
Old ReplicaSet: 3 Pods (quota full)
Controller tries creating 1 new Pod before terminating old Pods
ResourceQuota: rejects new Pod
maxUnavailable=0: cannot terminate old Pods first
Result: rollout can stall
~~~

Controlled resolutions:

- Budget quota headroom for **surge + batch Pods** upfront.
- If budget cannot grow, revisit `maxSurge`/`maxUnavailable` against SLOs/HA and actual deployment behavior.
- Temporarily scale down replicas only if the owner approves the availability impact.
- Check aggregate CPU/memory quotas during surge too, not just Pod count.
- Never randomly force-delete production Pods to free quota; the Deployment will simply recreate old Pods.

### 12.7. When NetworkPolicy Breaks Testing

A default-deny egress policy can block access to DNS, message brokers, or test API endpoints. To verify:

1. Check which Pod labels/namespaces the policy selects.
2. Inventory **every** NetworkPolicy targeting the Pod; allow rules are unioned.
3. Verify whether the CNI enforces network policies and check node/host path nuances.
4. Add narrow allow rules strictly for required DNS/upstreams via matching namespace/`podSelector`/`IPBlock`.
5. Test connectivity from a time-bounded, credential-free authorized sandbox client.
6. Never open `0.0.0.0/0` as a “quick fix” when the goal is restricting egress.

If no NetworkPolicy engine exists or the CNI lacks support, record **no network enforcement** rather than citing `kubectl get networkpolicy` as security proof.

### 12.8. When a Namespace Cannot Be Deleted

Namespace deletion is asynchronous and can stall on finalizers/resources:

~~~bash
kubectl get namespace TEN_NAMESPACE
kubectl describe namespace TEN_NAMESPACE
~~~

Only platform owners should investigate deep APIs/finalizers. Steps include identifying lingering resources/owning controllers, checking APIServices/storage provisioners and dependent cloud assets, and retrying reconciliation per guidance. **Never manually remove `spec.finalizers`** before confirming safe cleanup, as doing so can leave billed PVs, LoadBalancers, or data stranded.

## 13. Design and Decision Scenarios

### 13.1. Scenario A — Every PR Creates a Namespace and Never Cleans Up

A repository spawns a preview namespace per pull request averaging 2 Pods and 1 PVC. Dozens of PRs open and close weekly, yet CI cleanup only runs on merge. Closed-unmerged PRs leave Namespaces and PVCs running forever.

**Problem:** every individual namespace stays within its quota, yet **total preview count** grows unchecked. Node-hours, log volume, retained PVs, DNS, and cloud bills climb even though no namespace ever hits `exceeded quota`.

**Better design:**

1. Enforce per-preview budgets with ResourceQuota/LimitRange.
2. Cap **maximum concurrent previews** per repo/team outside namespaces.
3. Stamp owner, PR ID, `createdAt`, and `expiresAt` from a trusted CI system.
4. Clean up on PR close/merge/cancel plus run scheduled reconciliation for missed webhooks/CI failures.
5. Verify PV/LB/snapshot/DNS records clean up across storage/cloud lifecycles.
6. Alert on aged previews and audit actual node/storage bills.

Conclusion: **lifecycle management matters just as much as quotas** when namespace counts can grow.

### 13.2. Scenario B — Quota Allows 3 Pods Yet Deployment Requests 4

Deployment `replicas: 4`, quota `pods: 3`. The API server accepts the Deployment object, yet the ReplicaSet cannot create the 4th Pod.

**Do not** raise PriorityClass or scale NodePools before understanding the failure. Check:

- Does `kubectl describe replicaset` show `exceeded quota`?
- Does `pods` quota cover 4 replicas plus `maxSurge` and other Jobs?
- Does real load need 4 replicas, or is an autoscaler target set too low?
- If another Pod is truly needed, is CPU/memory/node budget approved for it?
- Are SLOs degraded from missing backend capacity?

Adjust quota if justified and infrastructure has capacity; for a simple UI preview, lowering replicas may be better than expanding budgets.

### 13.3. Scenario C — Per-Pod CPU Limits Are Fine Yet the Whole Cluster Overloads

100 sandbox Namespaces each have a 1-core total CPU limit, and every Pod throttles per policy. Even so, aggregate requests/limits and traffic can outstrip node pool capacity without a global cap.

Solutions:

- **Per-namespace** quotas form the first layer.
- **Per-team/account** preview counts in the platform provisioning service form the second layer.
- Node pool sizing/max nodes, cluster capacity reservations, and cloud budgets form the third layer.
- API Priority and Fairness, image registry rate limits, and network egress controls form additional layers.
- If running untrusted code, separate node pools or clusters per threat model.

**Never** expect per-namespace CPU limits alone to replace cluster-wide capacity planning.

### 13.4. Scenario D — Pods Fail to Create Due to LimitRange Defaults

An application Pod has 2 containers without resource fields. The platform sets default `cpu limit=500m` per container while quota sets `limits.cpu=800m`. Two defaulted containers need 1000m total limits → exceeds quota and fails.

Remediation:

1. Inspect the defaulted PodSpec or admission failure message.
2. Declare explicit requests/limits **matched to actual usage** for each container.
3. Calculate Pod/namespace budgets including sidecars, init containers, and overhead.
4. Re-evaluate defaultLimit vs. Quota by environment profile if the policy itself is inconsistent.
5. Never delete LimitRange as a “quick fix,” which strips per-container guardrails from new workloads.

Key point: **protective defaults** and **aggregate quotas** must be designed together, never in isolation.

### 13.5. Scenario E — Preview Needs No Internet Yet Holds Cloud Credentials

An unreviewed PR runs builds/tests in a Namespace using a ServiceAccount with a Kubernetes API token and a production cloud secret. ResourceQuota caps Pods at 3 yet does nothing to stop reading credentials or exfiltrating data outbound.

**The security risk does not live in CPU quotas.**

Solutions:

- Disable API tokens when Pods need no Kubernetes API: `automountServiceAccountToken: false`.
- Never inject production credentials into preview runtimes via CI.
- Keep RBAC namespaced and use isolated non-production secrets holding no real data.
- Enforce default-deny egress NetworkPolicies + platform-verified egress gateways/firewalls.
- Enforce PSA Restricted, image/source provenance, and proper node/runtime sandboxing.
- If PR code is untrusted, consider isolated clusters or dedicated node pools.

### 13.6. Scenario F — PVC Quota Fits Yet Cloud Bill Stays High

A preview creates a 1Gi PVC; the test Pod is deleted, and even the Namespace is deleted. Yet the PV had `reclaimPolicy: Retain` and external snapshots exist, so backend disks and snapshots keep billing.

Distinguish:

- `persistentvolumeclaims: 1` caps PVC object count inside the Namespace.
- `requests.storage: 1Gi` caps **requested** PVC size.
- `StorageClass` and PV reclaim policies govern backend storage lifecycles.
- Snapshot/backup retention and storage class pricing extend beyond quota scope.

Coordinate with the storage owner to inventory PVs/snapshots and purge per retention policy. Never randomly alter PV reclaim policies or delete unbacked disks just to trim a bill.

### 13.7. Scenario G — Failing CronJob Spawns Job Objects Continuously

A CronJob runs every minute, creating Jobs whose images fail to pull. Several Failed/Completed or pending Jobs/Pods remain; `count/jobs.batch` hits its ceiling so new schedules stop spawning Jobs.

**Resolution path:**

1. Inspect `kubectl get cronjob,job,pod` and controller Events.
2. Fix the image-pull or app failure rather than merely deleting Jobs to clear quota.
3. Set `concurrencyPolicy`, sensible schedules, history limits, and Job `ttlSecondsAfterFinished` aligned with retention.
4. Use `activeDeadlineSeconds` and `backoffLimit` to prevent endless retries.
5. Monitor lag/failure rates and clean up resources per policy.

Before deleting Failed Jobs, confirm outputs, logs, and business states have been captured; never wildcard-delete in production.

### 13.8. Scenario H — Default-Deny NetworkPolicy Causes Tests to Fail

A sandbox enables default-deny egress while the app must call a mocked payment service and DNS for name resolution. Integration tests time out even though CPU/memory are healthy and Pods are Ready.

Path forward:

1. Identify allowed DNS, Services, and mocked endpoints.
2. Inspect Pod/namespace labels and active NetworkPolicies.
3. Add **narrow allow rules to DNS and the payment mock** per CNI rather than opening the entire Internet.
4. Test connectivity from an authorized sandbox client.
5. Keep production egress and cloud metadata endpoints blocked per policy.

Conclusion: security guardrails require **accurate business allowlists**—never enable default-deny and then blame every traffic failure on application bugs.

## 14. Safe Preview/Sandbox Implementation Checklist

### 14.1. Identity and Scope

- [ ] Owner, team, repository, PR ID, and expiry metadata set from a trusted system.
- [ ] Previews land in an approved cluster/node pool matched to trust level.
- [ ] Dedicated namespace covers only a single preview or managed group.
- [ ] App CI cannot self-expand ResourceQuota, LimitRange, or alter policy labels.
- [ ] Workload ServiceAccounts hold minimal RBAC with tokens disabled unless needed.
- [ ] No overly broad ClusterRoleBindings or production cloud credentials inside sandboxes.
- [ ] Untrusted workloads isolated on dedicated node pools/clusters or sandboxed runtimes per threat model.

### 14.2. Resource Budgets

- [ ] ResourceQuota covers `pods` plus CPU/memory `requests` and `limits`.
- [ ] Object-count quotas cover fast-growing types: Jobs, ConfigMaps, Secrets, Services.
- [ ] PVC count and `requests.storage` quotas enforced where persistent storage is allowed.
- [ ] Ephemeral storage bounded via requests/limits and monitored.
- [ ] LimitRange sets sensible defaults and min/max for containers and PVCs.
- [ ] Defaults are never treated as an excuse to skip profiling real resource needs.
- [ ] Accounted for init containers, sidecars, rollout surge, Pod overhead, and HPA capacity.
- [ ] Budgets include headroom suited to test goals and recovery.
- [ ] Namespace quotas are not relied upon to cap team-wide preview counts.

### 14.3. Networking and Security

- [ ] Ingress/egress NetworkPolicies configured and verified enforced by the CNI.
- [ ] DNS, Services, and upstreams opened narrowly instead of wide egress.
- [ ] ResourceQuota or policy blocks unapproved LoadBalancer/NodePort Services.
- [ ] Ingress/Gateway/HTTPRoute and DNS exposure have separate RBAC/admission controls.
- [ ] PSA Restricted/Baseline selected per image/volume/controller compatibility.
- [ ] Untrusted workloads blocked from `hostPath`, `privileged`, `hostNetwork`, or node APIs.
- [ ] No production data or sensitive Secrets placed in previews without dedicated protections.

### 14.4. Controllers and Lifecycle

- [ ] Jobs enforce retry/deadline/concurrency budgets; CronJobs define schedules and cleanup policies.
- [ ] HPA `maxReplicas` fits Pod/CPU/memory quotas and node capacity.
- [ ] Deployment rollout strategy tested near full quota.
- [ ] Previews have a **dedicated** TTL/expiry workflow, without mistaking Namespace for having built-in TTL.
- [ ] Cleanup covers Services, Ingresses, DNS, PVCs, PVs, snapshots, and external cloud resources.
- [ ] Finalizers are never stripped manually without understanding consequences and data.
- [ ] Alerts catch long-`Terminating` namespaces and expired previews.
- [ ] CI preview provisioners and API requests have rate limits and concurrency caps.

### 14.5. Testing and Operations

- [ ] Valid workloads create Pods/Deployments and reach Ready.
- [ ] Container exceeding LimitRange tested via server-side dry-run and verified denied.
- [ ] Request exceeding ResourceQuota tested via server-side dry-run and `hard/used` verified.
- [ ] HPA/Deployment scale-out tested in a controlled manner and desired state restored.
- [ ] Public Service exposure tested blocked by policy without provisioning real LBs.
- [ ] Team knows how to read `kubectl describe resourcequota/limitrange` and ReplicaSet Events.
- [ ] Errors clearly categorized across quota, scheduling, OOM/throttling, NetworkPolicy, and PSA/RBAC.
- [ ] Billing/cost dashboards complement `kubectl top` and object counts.
- [ ] Rollback and owner approval required before raising budgets or changing policies.
- [ ] Only test-owned namespaces/resources are cleaned up without impacting other tenants.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| “Creating a Namespace isolates CPU/memory.” | Namespaces only group resources; you need ResourceQuotas, requests/limits, and node controls. |
| “Namespaces automatically block Pod-to-Pod connections.” | Requires NetworkPolicy/CNI and connectivity verification. |
| “ResourceQuota sets per-container CPU limits.” | ResourceQuota caps aggregate totals; LimitRange sets per-object defaults/min/max. |
| “LimitRange alone caps total namespace resources.” | LimitRange governs individual units, not aggregate namespace quotas. |
| “A 600m CPU quota means apps never use over 600m live CPU.” | `requests.cpu`/`limits.cpu` quotas sum declared values; runtime enforcement happens per container/node. |
| “`requests.cpu` is the same as `kubectl top cpu`.” | Requests are scheduler/quota configs; `top` shows measured usage. |
| “A 100m CPU limit throws `exceeded quota` when a process uses 110m.” | CPU limits normally cause throttling, not usage-based admission denials. |
| “Hitting a memory limit makes ResourceQuota delete the Pod.” | The container can be `OOMKilled`; quota does not kill Pods for live usage. |
| “When quota is full yet nodes have space, Pods should still run.” | Admission quota rejects Pods prior to scheduling. |
| “When quota has room, Pods are guaranteed to schedule.” | Node allocatable, taints, affinity, and storage topology can still leave Pods Pending. |
| “`pods: 3` means a Job can retry at most 3 times.” | Pod quota caps concurrent non-terminal Pods; retries follow Job policies. |
| “`pods` and `count/pods` are always identical.” | `pods` compute quota normally counts non-terminal Pods; object-count quotas follow separate semantics. |
| “Setting quota below `used` deletes excess Pods.” | No; subsequent requests are blocked while existing Pods remain running. |
| “Deployment `apply` succeeding means all replicas exist.” | ReplicaSets can still be blocked from creating Pods by ResourceQuota. |
| “HPA automatically raises quotas when traffic spikes.” | HPA changes desired replicas; quota remains an independent guardrail. |
| “Setting a high `maxReplicas` forces the node autoscaler to add nodes.” | Pod quota may block first; node autoscaler relies on Pending Pods, node pools, and cloud caps. |
| “A 3-Pod quota always suffices to roll out a 3-replica Deployment.” | RollingUpdates may need surge Pods; hitting the ceiling stalls rollouts. |
| “LimitRange defaults do not affect quotas.” | Defaults populate Pod requests/limits and raise quota accounting. |
| “Sidecar/Init resources do not affect aggregate budgets.” | Effective Pod resource calculations include containers/overhead per Kubernetes semantics. |
| “`services.loadbalancers: 0` blocks all Internet exposure.” | Blocks only one Service type within scope; Ingress, Gateway, and egress still need separate policies. |
| “If a NetworkPolicy object exists, traffic is definitely blocked.” | Requires CNI support and verification on live traffic paths. |
| “Default-deny blocks all traffic including node-level traffic.” | NetworkPolicy covers specific scopes/components; node/host paths need separate review. |
| “Disabling Pod ServiceAccount tokens means RBAC isn't needed.” | API-free workloads should disable tokens; CI and operators still need least-privilege RBAC. |
| “ResourceQuota stops untrusted code from reading Secrets.” | Requires RBAC, credential isolation, PSA, NetworkPolicy, and runtime hardening. |
| “Restricted Pod Security Admission equals VM isolation.” | PSA limits Pod privileges; it does not replace node/cluster isolation for high-risk code. |
| “`ttlSecondsAfterFinished` deletes the entire preview Namespace.” | That TTL controller handles completed Jobs only, not Namespaces. |
| “Deleting a Namespace guarantees zero remaining cloud bills.” | `Retain` PVs, snapshots, external DBs, DNS, and cloud assets may survive. |
| “If every preview stays under quota, cluster spend stays in budget.” | Hundreds of small namespaces still sum into large bills; enforce per-team/account caps and TTLs. |
| “Removing finalizers is always the best way to unstick a Namespace.” | Can strand cloud assets/data; inspect the finalizer owner and controller first. |
| “On `exceeded quota`, just raise the quota.” | Check usage, lifecycles, requests, SLOs, node capacity, and budget approvals first. |

## 16. Self-Check Questions

1. Why does a separate Namespace not automatically isolate CPU, memory, and networking?
2. How do ResourceQuota and LimitRange differ in scope and purpose?
3. What do `requests.cpu` and `limits.cpu` quotas control? Do they directly throttle real-time CPU usage?
4. With two Pods each requesting 100m CPU under a `requests.cpu=600m` quota, will a new Pod requesting 500m pass quota? Why or why not?
5. Why can a container with a low request and high limit cause node contention?
6. Distinguish the `pods` quota from an object-count quota for Pods/Jobs.
7. Why should previews enforce Pod count, CPU/memory budgets, and object-count quotas together?
8. How do `LimitRange.defaultRequest` and `default` differ?
9. Does a LimitRange with max CPU 500m let a container with a 750m limit pass? Does that depend on total namespace CPU quota?
10. Why can defaults from LimitRange cause a Pod to be rejected by ResourceQuota?
11. When a Pod includes an init container and a sidecar, what nuance affects simplified effective Pod request calculations?
12. Does ResourceQuota automatically terminate running replicas if you lower `hard.pods` below `used.pods`?
13. Quota has room left yet a Pod stays Pending. Which scheduling/storage reasons should you check?
14. Can a Deployment with `spec.replicas=4` in a 3-Pod-quota namespace be accepted as a Deployment object? What happens during Pod creation?
15. Why must HPA `maxReplicas` align with ResourceQuota, node capacity, and downstream SLOs?
16. How many extra Pod slots does RollingUpdate `maxSurge=1` need when a 3-replica Deployment already has 3 running Pods?
17. Are `OOMKilled` and CPU throttling quota admission errors or runtime issues? What evidence should you check?
18. How do `requests.ephemeral-storage`, `limits.ephemeral-storage`, and `requests.storage` differ in storage type?
19. How can a PVC backed by a `Retain` StorageClass affect preview cleanup and billing?
20. Is `services.loadbalancers: 0` enough to block Internet egress or HTTPRoutes/Ingresses?
21. When applying a default-deny NetworkPolicy, why can DNS and a mocked service inside a sandbox stop working?
22. What must you verify to confirm the CNI actually enforces NetworkPolicies rather than merely storing objects?
23. Why should untrusted PR code never receive Kubernetes API tokens or production cloud credentials?
24. When should previews be isolated onto dedicated node pools or clusters instead of namespaces alone?
25. How can a CronJob spawning Jobs repeatedly hit `count/jobs.batch`, and what part do TTL/retention policies solve?
26. Does `ttlSecondsAfterFinished` automatically delete a Job's namespace or PVCs?
27. Which labels, annotations, owner, and expiry metadata does a preview need for safe cleanup?
28. Why do per-namespace quotas alone fail to cap a team's total preview footprint?
29. When the API reports `exceeded quota`, what information should you gather before requesting a `hard` increase?
30. Design a budget profile for a 2-replica preview with rolling updates, a short test Job, and a test PVC—covering Pod headroom, CPU/memory, TTL, and verification steps.

## 17. References and Version Notes

Official Kubernetes documentation to cross-check against your cluster version:

1. [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): compute/storage/object-count quotas, `hard`/`used`, scopes, and limits.
2. [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): defaults, min/max, validation, and namespace scoping.
3. [Kubernetes — Manage Memory, CPU and API Resources](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/quota-memory-cpu-namespace/): namespace quota examples.
4. [Kubernetes — Configure Default Memory Requests and Limits](https://kubernetes.io/docs/tasks/administer-cluster/manage-resources/memory-default-namespace/): LimitRange resource-field defaulting.
5. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests/limits, resource accounting, and runtime effects.
6. [Kubernetes — Local Ephemeral Storage](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/#local-ephemeral-storage): local storage limits/evictions and accounting caveats.
7. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): default-deny, namespace/`podSelector`s, policy union, and CNI enforcement.
8. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/warn/audit per namespace.
9. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): governing workload/Namespace/ResourceQuota creation and ServiceAccounts.
10. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): replicas, RollingUpdate/`maxSurge`, and controller reconciliation.
11. [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): interactions with replica scaling and resource requests.
12. [Kubernetes — TTL-after-finished](https://kubernetes.io/docs/concepts/workloads/controllers/ttlafterfinished/): TTL controller for Jobs, not Namespaces.
13. [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PV/PVC lifecycle and reclaim policies.
14. [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/): resource scoping and environment organization.
15. [Kubernetes — Pod Priority and Preemption](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-priority-preemption/): PriorityClass and scheduling, not quota bypass.
16. [Kubernetes — API Priority and Fairness](https://kubernetes.io/docs/concepts/cluster-administration/flow-control/): protecting the API server under multi-client load.

**Limitations:** certain quota keys (CRD object counts, PriorityClass/StorageClass scopes, ephemeral-storage accounting), defaults, and per-Pod resource features vary across **Kubernetes minor versions, admission configurations, API extensions, CNI/CSI plugins, and cloud providers**. Always run server-side dry-runs, inspect `kubectl describe`/Events, and check live cluster policies before production rollout. Manifests and commands in this lesson are **training scenarios for isolated sandbox namespaces**, not drop-in production configs. No separate specialized Content QA pass has been performed.

**Key takeaway:** controlling previews, sandboxes, and unbounded workloads requires **layered limits**: ResourceQuota for **aggregate namespace budgets**; LimitRange and container requests/limits for **per-unit bounds**; RBAC/Pod Security/NetworkPolicy for **permissions and connectivity**; node pool/cloud budgets for **aggregate capacity and spend**; and preview lifecycle/TTL workflows for **timely teardown**. Success is measured not merely by `exceeded quota` rejections, but by legitimate workloads rolling out and scaling cleanly, abusive workloads staying contained, and zero orphaned spend or data remaining after temporary environments end.
