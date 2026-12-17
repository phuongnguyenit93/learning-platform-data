# Dedicated Nodes, Taints, Tolerations, and the Limits of Scheduling

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Building a container security mindset across workload build, distribution, and runtime: image design, vulnerability scanning, SBOMs, registries, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Advanced Isolation.  
> **Topic:** Dedicating nodes or node pools to sensitive workloads; combining `taints`, `tolerations`, `nodeSelector`, and `nodeAffinity`; and fully understanding **the security limits of Kubernetes scheduling**.  
> **Illustrative Environment:** A Kubernetes cluster with multiple node pools, namespaces `team-a`, `team-b`, `security-lab`; node labels and registry `example.invalid` are examples only. Commands modifying node state, creating Pods/Namespaces, or scaling node pools are **for authorized lab clusters only**. Never apply taints to production nodes, control-plane nodes, or nodes running critical workloads for experimentation.

## 1. Opening Scenario: Tolerations Do Not Create a Security Zone

An organization runs two workload classes: general APIs and a financial data processor with access to sensitive data. The platform team dedicates a separate node pool for the processor and applies a taint:

```text
sensitive=true:NoSchedule
```

The finance Deployment includes the matching toleration. Operations concludes that "only finance Pods can enter the sensitive node pool."

That conclusion is incorrect. A developer from the general team, if granted broad Pod-creation rights without a blocking admission policy, can declare **the exact same toleration**. A toleration does not authenticate tenant identity or workload ownership; it merely tells the scheduler that the Pod is allowed to **tolerate** a taint. Furthermore, a toleration does not force the finance Pod to run on sensitive nodes: without a constraining `nodeAffinity` or `nodeSelector`, the Pod can still be placed on other nodes.

Possible incidents that can arise:

1. Sensitive-data Pods are permitted to schedule onto insufficiently controlled node pools.
2. Untrusted Pods learn the taint key/value and add the toleration to co-locate on the sensitive pool.
3. A cluster administrator or privileged kubelet influences node assignment.
4. A compromised node can observe or tamper with workloads of Pods on that node depending on compromise severity.
5. A `NoExecute` taint is added or removed without planning, triggering evictions and outages.
6. The autoscaler fails to provision the right node pool or lacks labels/taints, leaving Pods Pending.

**Core question:** Using dedicated nodes reduces risk, yet what layers beyond scheduling are required for genuine protection?

## 2. Learning Outcomes and Acceptance Criteria

After this lesson, learners will be able to:

- Distinguish node isolation, node pools, tenant isolation, security boundaries, and placement preferences.
- Explain filtering/scoring in the Kubernetes scheduler and the difference between placement and runtime enforcement.
- Distinguish the three taint effects: `NoSchedule`, `PreferNoSchedule`, and `NoExecute`.
- Write accurate `tolerations`; recognize wildcard/`Exists` and omitted effects.
- Combine `taints` to repel unsuitable Pods and `nodeAffinity` to attract authorized workloads onto approved nodes.
- Understand `nodeSelector`, required/preferred node affinity, `IgnoredDuringExecution`, and limitations when labels change.
- Identify risks when labels can be altered by untrusted kubelets/users; design trusted isolation labels.
- Analyze `spec.nodeName`, DaemonSets, static Pods, custom schedulers, and paths bypassing the default scheduler.
- Understand node-condition taints, `tolerationSeconds`, eviction, and node-failure impacts.
- Evaluate topology spread, pod anti-affinity, taints, and autoscalers against differing availability, compliance, and isolation goals.
- Author illustrative Pods/Deployments/Namespaces manifests dedicating nodes alongside protective admission rules.
- Design threat models for financial workloads, GPU workloads, ML inference, secret-bearing apps, and untrusted build jobs.
- Create a test matrix for positive/negative placement, bypass simulation, upgrades, DR, and node scale-out.
- Build runbooks for taint/label changes, incident response when a Pod lands on the wrong node, and verification checklists.

### 2.1. Scope: Do Not Overpromise

Dedicated nodes are an **infrastructure-sharing-reduction layer**. They do not prove an app is free of CVEs, do not replace image signing/provenance, do not constrain Linux capabilities, do not replace RBAC, do not encrypt data automatically, and do not replace a true sandbox/hypervisor boundary.

## 3. Threat Model: Who Are We Isolating Against?

Before choosing a node pool, identify adversaries and trust boundaries:

| Adversary/incident | Goal or attack path | What can scheduling help with? | What else is needed? |
|---|---|---|---|
| Compromised peer-tenant Pod via RCE | Exploit shared kernel/host | Reduces node-level co-location | Kernel patching, seccomp/LSM, sandboxes, runtime detection |
| Other-tenant developer | Create Pod declaring matching toleration and nodeSelector | Taints alone **do not prevent** | RBAC, admission policies, trusted identity |
| Compromised kubelet/node | Read memory/runtime/volumes, impact node workloads | Does not protect Pods from a compromised node | Node attestation/patching, key isolation, dedicated infrastructure |
| User with `patch nodes` permission | Alter labels/taints to attract Pods | Scheduling relies on metadata | Node authorizer/NodeRestriction, RBAC, auditing |
| System DaemonSet | Runs across nodes with host mounts | DaemonSets have special semantics | System component ownership, image trust, policies |
| Availability incident | Node failure leaves Pods Pending or evicted | Spread/affinity/autoscaling help | PDBs, capacity planning, DR |
| Supply-chain compromise | Push bad images or malicious containers | Scheduling does not inspect images | Signatures, SBOMs, admission, registry IAM |

### 3.1. Three Easily Confused Objectives

- **Placement isolation:** Pod A is normally not scheduled onto node pool B.
- **Privilege isolation:** Pod A cannot read host resources/secrets of Pod B.
- **Failure isolation:** A node failure in one group does not disrupt another group.

Taints, affinity, and topology primarily address **placement** and indirectly shape failure blast radius. Privilege isolation must come from other Kubernetes, Linux, node, IAM, storage, and network layers.

### 3.2. Questions to Answer Before Architecting

1. Does "dedicated node" mean one node per Pod, per service, per namespace, or per team?
2. Can Pods from another tenant declare tolerations/`nodeAffinity` themselves?
3. Who is allowed to manage node labels/taints, NodePools/NodeClasses, and machine autoscaling?
4. If kubelet or a cloud admin is compromised, to what extent are secrets on the node exposed?
5. Does the workload use `hostNetwork`, `hostPath`, runtime sockets, or node IAM roles?
6. Must resources/data reside on specific hardware or in specific regions?
7. If no eligible node remains, must the Pod stay Pending or may it run in another pool?
8. How will incident response revoke node access, rotate credentials, and rebuild?

## 4. How Does the Kubernetes Scheduler Decide Placement?

In the standard flow, a user/controller creates an unscheduled Pod. The scheduler inspects available nodes, filters out nodes failing mandatory constraints, and picks a fitting node via scoring/plugins. Kubelet on the assigned node then pulls images and starts containers.

```mermaid
flowchart LR
    Request["Pod API request"]
    Admit["Authentication / RBAC / admission"]
    Queue["Unscheduled Pod"]
    Filter["Scheduler filters: affinity, taints, resources, constraints"]
    Score["Score eligible nodes and select"]
    Bind["Bind Pod to node"]
    Kubelet["Kubelet + CRI start containers"]
    Observe["Observe actual node / runtime"]
    Request --> Admit --> Queue --> Filter --> Score --> Bind --> Kubelet --> Observe
```

### 4.1. Admission and the Scheduler Are Two Separate Boundaries

Admission decides whether a PodSpec is accepted given identity, context, and policies. The scheduler uses the accepted PodSpec and node metadata to pick placement. **A Pod accepted by the API is not guaranteed to schedule or start its runtime successfully.**

### 4.2. Filter vs. Score

- **Filter/required constraint:** a node that fails is excluded as a candidate.
- **Score/preference:** a node is preferred, yet another node may still be chosen if no hard constraint blocks it.
- **Preemption:** in certain scenarios the scheduler may resolve capacity shortages via priority/preemption; this does not bypass valid required constraints.
- **Bind:** assigns the Pod to a node; the scheduler does not execute application processes.

### 4.3. Post-Scheduling, Placement Is Not Continuously Re-Checked Against All Constraints

Many scheduling rules such as `IgnoredDuringExecution` required node affinity evaluate at Pod placement time; changing node labels after a Pod is running does not automatically evict the Pod. Never treat a placement rule as a runtime monitor or eviction policy.

## 5. Dedicating Nodes: Multiple Layers Must Coordinate

An architecture for sensitive workloads typically involves:

```mermaid
flowchart TD
    N["Dedicated node pool"]
    L["Trusted node labels"]
    T["Taint prevents ordinary pods"]
    A["Required node affinity attracts sensitive workload"]
    P["Admission limits who may use affinity/tolerations"]
    R["RBAC restricts Node/Namespace mutations"]
    H["Pod Security + node/runtime hardening"]
    M["Audit actual placement and node changes"]
    N --> L --> T
    L --> A
    T --> P
    A --> P
    P --> R --> H --> M
```

**Do not omit half of the pair:** Taints state who *may be repelled*; `nodeAffinity`/`nodeSelector` states which pool a workload *must land on*. And both require policy deciding **who is permitted to request** those fields.

### 5.1. Dedicated Node Pools Can Be Implemented in Several Ways

- Dedicated nodes per team or project.
- Dedicated nodes per security tier (sensitive vs. general).
- Dedicated nodes for untrusted CI builds.
- Dedicated nodes for GPU/hardware workloads.
- Dedicated nodes for platform agents holding host privileges.
- Dedicated nodes per zone/region or compliance boundary.

Note: GPU node pools may also hold private model weights or credentials; do not protect only the "production finance" group.

### 5.2. Dedicated Nodes Differ from Dedicated Clusters

A dedicated node pool may still share the Kubernetes API server, etcd, network infrastructure, admission controllers, cluster admins, cloud IAM, and container registries. If the threat model requires preventing cross-tenant control-plane/admin impact, **separate clusters/accounts/regions** or stronger hardware isolation may be required.

### 5.3. The Node Boundary Is Conditional

On the same node, Pods typically share the kernel/runtime and node identity. Isolating pools reduces the chance of a compromised other-tenant app sharing the node, yet still relies on kubelet, kernel, CNI, CSI, host security, and operator roles.

## 6. What Is a Taint? Key, Value, and Effect

A taint has the common syntax:

```text
<key>=<value>:<effect>
workload-class=sensitive:NoSchedule
maintenance=true:NoExecute
gpu=true:PreferNoSchedule
```

A node can carry multiple taints. The scheduler checks taints not matched by a Pod's tolerations; semantics differ by effect.

### 6.1. `NoSchedule`

A `NoSchedule` taint prevents the default scheduler from placing **new non-tolerating Pods** onto the node. It **does not** automatically evict Pods already running before the taint was added.

**Use when:** keeping ordinary Pods out of a reserved pool while retaining existing workloads for gradual migration.

### 6.2. `PreferNoSchedule`

This is a *soft rule*: the scheduler tries to avoid placing non-tolerating Pods on the node, yet may still place them there when needed based on other scoring constraints. Never use `PreferNoSchedule` as a security boundary.

**Use when:** preference/cost optimization, capacity shaping, or lower-risk migrations.

### 6.3. `NoExecute`

A `NoExecute` taint affects both scheduling new Pods and **eviction** of already-running non-tolerating Pods, subject to associated conditions. With a matching toleration, a Pod may remain; with `tolerationSeconds`, a Pod tolerates it only for a bounded duration.

**Use when:** an enforcement mechanism is needed to remove no-longer-permitted workloads from a node, though availability/PDB/node-condition impacts and concrete eviction behavior must be weighed carefully.

### 6.4. Effect Comparison Table

| Effect | New non-tolerating Pod | Running non-tolerating Pod | Nature |
|---|---|---|---|
| `NoSchedule` | Scheduler avoids/refuses placement | Not evicted automatically | Hard scheduling constraint |
| `PreferNoSchedule` | Scheduler tries to avoid | Not evicted automatically | Soft preference |
| `NoExecute` | Disallowed in normal scheduling | Subject to taint-based eviction | Scheduling + execution-time effect |

`NoSchedule`/`PreferNoSchedule` are not runtime enforcement policies. With `NoExecute`, cluster eviction behavior can involve the taint eviction controller, node lifecycle controller, and Kubernetes version settings; verify in practice.

## 7. What Is a Toleration? Permission to Tolerate a Taint, Not a Placement Command

A Pod eligible to be scheduled onto a node tainted `workload-class=sensitive:NoSchedule` can declare:

```yaml
tolerations:
  - key: "workload-class"
    operator: "Equal"
    value: "sensitive"
    effect: "NoSchedule"
```

That configuration merely **permits** the Pod not to be rejected by *the matching taint*. It does not instruct the scheduler to choose the sensitive node, does not prove the caller is authorized for the security tier, and does not waive other constraints such as resources, node affinity, or pod affinity.

### 7.1. What Does Matching a Taint Mean?

- `key`: taint key.
- `operator: Equal`: matches both key and value.
- `operator: Exists`: matches the key regardless of value; avoid using broadly unless needed.
- `effect`: if specified, matches only that effect; if omitted, can match all effects with the same key.
- `value`: used with `Equal` per syntax.

### 7.2. Having a Toleration Does Not Automatically Grant Authorization

The scheduler does not query an external IAM service to verify that `spec.tolerations` was written by the finance team. Anyone with permission to create Pods can submit any toleration field unless restricted by admission/authorization policy.

### 7.3. Multiple Taints, Multiple Tolerations

A Pod must tolerate **every untolerated taint** according to its effect to be placed. One toleration matching one taint does not waive other taints. Kubernetes evaluates by filtering out tolerated taints before applying the effects of remaining taints.

### 7.4. Accidentally Overly Broad Tolerations

```yaml
# DO NOT use on default application Pods: overly broad.
tolerations:
  - operator: "Exists"
```

With key and effect omitted, this expression tolerates a wide range of taints, nullifying pool separation and node-condition taints. Never copy this pattern from a Helm chart without reviewing it.

## 8. Matching Matrix: Exact Key/Value/Effect Matters

Suppose a node has:

```text
workload-class=sensitive:NoSchedule
capacity=reserved:PreferNoSchedule
maintenance=true:NoExecute
```

| Pod toleration | What does it match? | Notes |
|---|---|---|
| `Equal` key `workload-class` value `sensitive` effect `NoSchedule` | Sensitive taint | Does not match `maintenance` `NoExecute` |
| `Equal` key `workload-class` value `general` | Does not match sensitive | Not scheduled due to `NoSchedule` taint |
| `Exists` key `workload-class` effect `NoSchedule` | Any value for that key on `NoSchedule` | Broader than `Equal` |
| `Equal` key `workload-class` value `sensitive` empty effect | Any effect for that key | Could match future effects |
| `Exists` with empty key, empty effect | Broad wildcard | Never use on arbitrary apps |
| `Equal` `maintenance=true` effect `NoExecute`, `tolerationSeconds: 120` | Time-limited tolerance for `maintenance` `NoExecute` | Other taints still evaluated |

### 8.1. Valid `Exists` Does Not Mean Recommended

`Exists` is useful when multiple values are intentionally permitted, yet widens the acceptance surface and complicates auditing. For strict tenant isolation, prefer exact key/value/effect matching and admission allowlists.

### 8.2. Omitted Effect

Omitting `effect` in a toleration can match taints sharing the same key/value across different effects. That can inadvertently allow a Pod to tolerate `NoExecute` in the future. Review chart defaults and test negative cases.

## 9. `nodeSelector`, `nodeAffinity`, and Tolerations Complement Each Other

`nodeSelector` is a simple constraint using Node labels. `nodeAffinity` supports more expressive matching with required and preferred forms.

### 9.1. `nodeSelector`

```yaml
nodeSelector:
  nodepool.example.invalid/class: "sensitive"
```

The default scheduler picks only nodes with the matching label. However, if the label can be modified by untrusted actors, it is not node identity/attestation. And `nodeSelector` **does not** stop other Pods from picking this node.

### 9.2. Required `nodeAffinity`

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values: ["sensitive"]
```

Required affinity mandates a matching node **during normal scheduling**. `IgnoredDuringExecution` means that if the node label changes later, already-running Pods are not automatically evicted solely because node affinity no longer holds.

### 9.3. Preferred `nodeAffinity`

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 100
        preference:
          matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values: ["sensitive"]
```

This is a preference; it **does not** guarantee sensitive workloads always stay on the sensitive pool. To prohibit running on general nodes, use required affinity/selector and enforce via admission.

### 9.4. The "Repel + Attract" Pair

- **Repel:** Node taint `workload-class=sensitive:NoSchedule` keeps out Pods lacking the toleration.
- **Attract/Require:** Sensitive Pod uses required `nodeAffinity` targeting trusted label `nodepool.example.invalid/class=sensitive`.
- **Authorize:** Admission allows only approved service identities to declare both fields.
- **Verify:** Monitor actual `spec.nodeName` and node identity/labels, not merely expected YAML.

## 10. Sensitive Pod Manifest: Two Constraints Coexisting

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: finance-worker-lab
  namespace: security-lab
spec:
  serviceAccountName: finance-runtime
  tolerations:
    - key: "workload-class"
      operator: "Equal"
      value: "sensitive"
      effect: "NoSchedule"
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: nodepool.example.invalid/class
                operator: In
                values:
                  - sensitive
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.invalid/finance/worker@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Do not apply verbatim:** registry, image digest, ServiceAccount, and trusted label are placeholders; use only in an authorized lab node pool/namespace, replacing the image with a verified approved digest. Pods also need app settings, volumes, resources, secret/access controls, and `RuntimeClass` per threat model.

### 10.1. Two-Sided Analysis

A Pod setting **only** the toleration can land on general nodes because it lacks a node label requirement. A Pod setting **only** sensitive `nodeAffinity` can land on sensitive nodes if untainted; yet other Pods are not repelled. Proper design combines both alongside admission policy governing usage.

### 10.2. PSS Restricted Is Complementary Here

`runAsNonRoot`, seccomp, and dropping ALL reduce attack surface if the app is exploited; they **do not** verify the right node pool. Placement and runtime privilege are separate controls.

### 10.3. When the Cluster Has No Matching Node

The Pod stays Pending/Unschedulable instead of falling back to general nodes when required constraints and taint rules apply. This is good behavior for isolation, yet introduces availability risk: capacity, autoscalers, and DR plans for that pool are required.

## 11. Trusted Node Labels: Who Is Allowed to Label a Node "Sensitive"?

Required `nodeAffinity` is trustworthy only if the decision label is set by a trusted actor and cannot be spoofed by untrusted kubelets/tenants.

### 11.1. Why Ordinary Labels May Be Insufficient

Node labels are metadata. If a principal with `patch nodes` permission or a compromised kubelet can alter allowed labels, the scheduler may trust a Node labeled `sensitive` even though hardware/host hardening does not qualify. This is a **node impersonation or label spoofing** risk, not a bug in affinity matching.

### 11.2. Node Authorizer and NodeRestriction

Kubernetes provides the **Node authorizer** alongside the **NodeRestriction admission plugin** to limit which actions kubelets may perform, including protected node labels. A trusted-label pattern used in Kubernetes node isolation documentation looks like:

```text
example.com.node-restriction.kubernetes.io/sensitive=true
```

This is an **example label** with a qualified name/prefix protected under NodeRestriction; copying the string alone is insufficient. Verify Node authorizer and NodeRestriction are enabled, labels are applied by platform admins or trusted provisioning controllers, and kubelet identities cannot modify them arbitrarily.

### 11.3. Distinguishing Trusted Identity from a "Nice" Label Name

A `security-tier=restricted` label created by any tenant with node-patch rights fails trust-boundary requirements. Conversely, even using a protected prefix is insufficient if platform automation, the cloud operator, or cluster-admin is compromised.

### 11.4. Provisioning Requires Evidence

For sensitive nodes, the platform team should maintain an inventory: instance/VM identity, node pool, zone, OS/AMI image, bootstrap config, patch baseline, runtime config, attestation where available, taints, and trusted labels. Labels are applied after the provisioning pipeline validates the node, never as an arbitrary string requested by a workload.

## 12. Permissions to Modify Taints and Labels Are Security-Sensitive

Node taints and labels do not protect themselves from actors privileged enough to alter them. Audit:

| Object | Sensitive permissions | Risk |
|---|---|---|
| Node resources | `patch`, `update` nodes | Remove taints, apply labels to wrong nodes |
| Pod resources | `create`, `update` workload templates | Add tolerations/affinity to select protected pool |
| Binding resources | `create pods/binding` or equivalent mechanisms | Can alter node assignment outside normal scheduling |
| DaemonSets | `create/patch daemonsets` | Run node-wide workloads; DaemonSets have special tolerations |
| Namespaces | `patch` namespaces | Relax policies/limits on workloads if unprotected |
| Admission policies | `patch/update` webhook/policy bindings | Weaken authorization for node pools |
| Cloud node pool/IAM | Manage NodeGroup/NodePool, instance roles | Add nodes or alter IAM/taints/labels at the source |
| Node host | SSH/SSM, kubelet, CRI socket | Bypasses API scheduling scope |

### 12.1. RBAC Alone Does Not Authenticate Which Tenant Owns a Workload

RBAC can restrict `create pods` by namespace, yet does not natively restrict `spec.tolerations[]` fields by caller or business owner. Ensuring only approved workloads enter the sensitive pool requires admission policies/webhooks or deployment workflows confined to trusted actors.

### 12.2. Auditing Node Metadata Changes

Log identity, request timestamp, Node name/UID, old/new labels, old/new taints, change ticket, and downstream effects. A node losing a taint or receiving an errant trusted label can alter all future scheduling decisions.

### 12.3. Never Treat Labels/Tolerations as Secrets

Taint/label keys and values are not credentials. Anyone able to view node metadata or manifests can read `sensitive=true`; the design must remain safe **even when the attacker knows the values**. Trying to keep key/value names secret does not replace admission authorization.

## 13. Paths That Bypass Default Scheduler Expectations

Several deployment paths bypass the default node-selection flow and require dedicated threat modeling.

### 13.1. `spec.nodeName`: Direct Node Assignment

A Pod specifying `spec.nodeName` can bypass the default Kubernetes scheduler. When a Pod is directly assigned, `NoSchedule` and `PreferNoSchedule` taints are not evaluated by the default scheduler to block placement; `NoExecute` can still trigger eviction if untolerated.

```yaml
# DO NOT APPLY: illustrates risk of bypassing the default scheduler.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-direct-node-binding
  namespace: security-lab
spec:
  nodeName: sensitive-node-01
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

Restrict who may create Pods specifying `nodeName` and use validating admission to deny or require explicit authorization. Never assume "adding a taint ensures no unauthorized Pod can reach that node."

### 13.2. Static Pods

Kubelet can manage **static Pods** from manifests placed directly on the node per node-level mechanisms. They are not scheduled by the normal scheduler because they are already bound to a specific kubelet. Taints are not access control against anyone able to edit static Pod files. Protect the host filesystem, kubelet config, and node administration.

### 13.3. Custom Schedulers and Other API Permissions

Kubernetes supports `spec.schedulerName` and scheduler profiles/extensions. A custom scheduler or actor authorized to bind Pods must obey node-selection policies; never assume every extension runs the same plugins as the default scheduler. Audit authentication/RBAC, scheduler profiles, admission, and effective Node bindings.

### 13.4. Summary of Bypass Paths

**Taints are scheduling logic, not an independent kubelet host-admission control for every Pod.** Audit direct node assignment rights, static Pods, DaemonSets, scheduler extensions, and node administrators.

## 14. DaemonSets: Why Can System Pods Appear on Tainted Nodes?

DaemonSets run agents on nearly every eligible node, such as CNI, CSI, and log/metrics/telemetry collectors. The Kubernetes DaemonSet controller creates Pods under specific rules; certain tolerations are added automatically for node-condition taints, and some configurations include additional tolerations to keep agents operational.

### 14.1. Never Assume "Every DaemonSet Automatically Tolerates Every Custom Taint"

DaemonSet Pods **do not automatically tolerate arbitrary custom key/values**. For a custom taint like `workload-class=sensitive:NoSchedule`, check the specific DaemonSet manifest and tolerations, plus admission and scheduler behavior for your Kubernetes version.

### 14.2. DaemonSets Require Special Security Review

An agent with `hostPath`/`privileged` and strong capabilities can access secrets and resources of many Pods on the node. Even when residing in a platform namespace, it can bridge one pool to another if the DaemonSet spans the whole cluster.

### 14.3. Separate Agents by Trust Tiers When Needed

- Set `nodeSelector`/affinity on DaemonSets to target the right node pools.
- Grant least-privilege ServiceAccount RBAC.
- Pin image digests and verify signers/provenance.
- Review `hostPath` mounts, runtime sockets, `privileged`, and `hostNetwork`.
- Audit CNI/CSI/metrics endpoints and network egress.
- Restrict who can update DaemonSet templates.
- Audit actual DaemonSet placement and custom tolerations.

### 14.4. System Agents Can Justify Dedicated Nodes/Clusters

If the threat model deems a cluster-wide privileged DaemonSet untrusted on the sensitive pool, taints alone will not solve it; adjust DaemonSet scope or separate cluster/agent trust boundaries.

## 15. Node Conditions and Default Kubernetes Taints

Kubernetes can apply taints tied to node conditions such as `node.kubernetes.io/not-ready`, `node.kubernetes.io/unreachable`, `node.kubernetes.io/memory-pressure`, `node.kubernetes.io/disk-pressure`, `node.kubernetes.io/pid-pressure`, `node.kubernetes.io/network-unavailable`, or `node.kubernetes.io/unschedulable` depending on node state, controllers, version, and effect.

### 15.1. Do Not Use Custom Sensitive Taints in Place of Node Health

`NoSchedule` taints for security pools and condition taints serve different purposes. When a node becomes `NotReady`, a Pod tolerating `sensitive` does not automatically disable condition-taint eviction. Pods must tolerate the corresponding condition taints if special behavior is desired.

### 15.2. Default Tolerations for NotReady/Unreachable

On many Kubernetes clusters, ordinary Pods receive default `NoExecute` tolerations for `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` with `tolerationSeconds` around 300 seconds, unless explicit configuration/controller behavior changes it. This is a configurable default dependent on cluster setup; never treat "300 seconds" as an absolute guarantee across all installations.

### 15.3. Network Partitions and Eviction

When the control plane loses contact with a node, Node conditions and `NoExecute` taints may appear. A Pod may be marked for eviction in the control plane, while the disconnected node may not terminate the process immediately. This matters for split-brain scenarios, stateful workloads, and credential revocation; design fencing, leases, and health checks accordingly.

### 15.4. Check Node Health Before Touching Custom Taints

A Pending Pod may be caused by `MemoryPressure`/`DiskPressure`, not the sensitive taint. Removing a custom security taint to "fix Pending" can open the wrong node pool without resolving the underlying condition.

## 16. `NoExecute` and `tolerationSeconds`: Timeboxing Is Not a Permanent Grant

A toleration allowing a Pod to remain for a bounded period after a `NoExecute` taint appears:

```yaml
tolerations:
  - key: "maintenance"
    operator: "Equal"
    value: "true"
    effect: "NoExecute"
    tolerationSeconds: 120
```

If the taint persists after that duration, the system may evict the Pod per taint-based eviction semantics. If `tolerationSeconds` is omitted on a matching `NoExecute` toleration, the Pod may tolerate that taint indefinitely by design.

### 16.1. Do Not Mistake `tolerationSeconds` for a Pod TTL

It is the tolerance duration for **a matching `NoExecute` taint**; it does not automatically expire Pods or kill containers when no matching taint exists. Nor is it a security session TTL or ServiceAccount credential TTL.

### 16.2. When Is `NoExecute` an Operational Tool?

- Node maintenance requiring draining workloads as a group.
- Degraded node health requiring controllers to evict Pods.
- Moving workloads off a pool whose trust was revoked during an incident.
- Projected impact on running Pods must be weighed carefully.

### 16.3. Major Risk

Adding a `NoExecute` taint with the wrong key/value to a production pool can evict many Pods simultaneously. For StatefulSets, databases, critical controllers, and service backends, this can trigger outages, availability loss, and capacity-starved restarts. Test via dry-run policy simulators, canary nodes, or labs; never add it live "just to see."

## 17. Are Taints Retroactive? Distinguishing by Effect

Scenario: a node is running 8 Pods. An operator adds `workload-class=sensitive:NoSchedule`.

- Existing Pods **are not automatically evicted merely by `NoSchedule`**.
- New non-tolerating Pods are avoided on that node by the default scheduler.
- Already-running Pods can remain until rescheduled, restarted, or evicted for other reasons.

If `NoExecute` is used instead, non-tolerating Pods may undergo eviction; actual latency and handling depend on controllers, node state, and configuration.

### 17.1. Never Declare a Node "Clean" After Adding `NoSchedule`

A node tainted for sensitive workloads may still be hosting general Pods from earlier. Before admitting sensitive workloads, **inventory actual Pods, drain/recreate per plan**, and verify the node is empty or holds only approved co-residents. Never inspect Node spec taints alone.

### 17.2. `IgnoredDuringExecution` Shares the Same "Existing Pods" Issue

If a node's trusted label changes from `sensitive` to `general`, Pods with `IgnoredDuringExecution` required node affinity can keep running on that node. Reconcile placement and follow a migration/node-decommission runbook. Do not confuse it with `NoExecute`.

### 17.3. When Is Drain Needed?

`kubectl drain` supports managed eviction during maintenance/migrations; however, it interacts with PodDisruptionBudgets, DaemonSets, static Pods, or local data and is not a security eviction guarantee. Plan separately for StatefulSets, data replication, and filesystem integrity. Never run `drain` on production nodes just for lab practice.

## 18. PodDisruptionBudget (PDB) Does Not Guarantee Isolation or Zero Outages

A PDB specifies minimum availability or disruption limits for **certain voluntary eviction flows**; it does not replace node placement, admission authorization, or host security, and does not prevent every event such as node failures, pressure, or certain taint-driven evictions.

### 18.1. Using PDBs Properly

- Bounding voluntary Pod evictions during drains and planned maintenance.
- Coordinating with rolling updates, replica counts, and topology spread.
- Planning minimum replicas across multiple nodes/zones.

### 18.2. Cases Where PDBs Cannot Save You

If only one sensitive node exists and it dies, a PDB cannot create a new node. If an app has required affinity for the sensitive pool yet the pool is out of capacity, Pods stay Pending despite a PDB. If a `NoExecute` policy triggers evictions that do not honor PDBs in a specific workflow, disruptions can still occur.

### 18.3. Never Use `NoExecute` to "Force PDB Behavior"

For controlled maintenance, favor cordon/drain per runbook while verifying PDBs and controller/node behavior. Use `NoExecute` only when its impact is understood and replacement capacity exists.

## 19. Topology Spread and Pod Anti-Affinity: Availability Is Not Security Isolation

A system may need replicas distributed across nodes/zones to avoid single points of failure while staying strictly inside the sensitive node pool. These two goals must work together.

### 19.1. Topology Spread

`topologySpreadConstraints` bounds skew across topology domains such as `topology.kubernetes.io/zone` or `kubernetes.io/hostname`. Depending on `whenUnsatisfiable` (such as `DoNotSchedule` or `ScheduleAnyway`), this acts as a hard/soft scheduling rule. It does not verify tenant identity.

### 19.2. Pod Anti-Affinity

`podAntiAffinity` avoids co-locating Pods with matching labels on the same node/zone, reducing interference or failure correlation. However, it depends on Pod labels, evaluated namespaces, and plugin semantics; it does not replace Pod Security or node trust.

### 19.3. Combining with Required Node Affinity

Example: both replicas **must** land in the sensitive pool and **should** sit on two different nodes/zones. If the sensitive pool has only one node and hard anti-affinity forbids co-location, the second replica stays Pending. That may obey policy correctly while impacting availability; plan capacity accordingly.

### 19.4. Never Treat Topology Labels as Physical Attestation

Zone/region labels inform the scheduler of topology, yet do not prove data is encrypted, compliant, or kept within a region across backend storage/networking. Strict data residency requires cloud region constraints, storage policies, and independent evidence.

## 20. Dedicated Node Pools and Cloud IAM/Host Identity

A dedicated node pool still typically carries a node IAM role, instance metadata, kubelet credentials, registry pull identities, and CSI/CNI agents. Those privileges can affect every Pod on the node.

### 20.1. Node IAM Roles Are Typically Shared Authority

If a node role can read a bucket holding financial data and general Pods can still land on that node, evaluate whether workloads can reach metadata/credentials via network or host compromise. Never rely solely on taints to protect node credentials; enable workload identity, harden metadata endpoints, scope down node IAM, and harden the node OS.

### 20.2. Node Filesystems/Caches Hold Data

Container layers, runtime logs, image pull credentials, mounted volumes, and kubelet state can persist on the host. Dedicating nodes to one trust tier reduces co-location, yet disk encryption, local storage cleanup, kubelet/CRI sockets, and node decommissioning lifecycles must still be protected.

### 20.3. Privileged Agents Are a Cross-Tenant Path

A privileged DaemonSet running on both general and sensitive pools can touch both node groups if compromised. Taints can constrain *placement*, yet agent security posture and cloud IAM determine blast radius.

### 20.4. When Are Separate Clusters/Accounts Needed?

If shared cluster-admins, shared system agents, a shared control plane, or shared node IAM trust cannot be accepted, evaluate separate clusters/accounts, sandboxed runtimes, or dedicated hardware. Dedicated node pools **do not** promise separation from actors privileged to manage the cluster.

## 21. Cluster Autoscaler, Karpenter, and Node Pool Elasticity

A dedicated pool is unhelpful if no eligible node exists when the scheduler needs one. Kubernetes Cluster Autoscaler or node provisioning systems such as Karpenter can add capacity for Pending Pods, though each has version- and provider-specific logic.

### 21.1. Autoscalers Do Not Perform Magic

If a Pod requires `sensitive` nodeAffinity and tolerates the sensitive taint, yet the node pool template lacks the matching trusted label/taint, the autoscaler may fail to pick the right pool or spawn a node that does not match. Configure provisioning sources, node registration, and kubelet bootstrap together.

### 21.2. Conditions to Check

| Layer | Issue | Symptom |
|---|---|---|
| Node group template | Missing trusted labels/taints | Autoscaler doesn't recognize pool as a match |
| Cloud quota | Cannot launch instance | Prolonged Pending, provisioning errors |
| Instance capacity | Zone/instance type out of capacity | Scale-out failures |
| Bootstrap | New node lacks CNI/CSI/labels | Node NotReady or Pod Unschedulable |
| Admission | Pod fails Pod Security/ImagePolicy | Never reaches scheduler |
| Pod affinity | Overly tight required constraints | No eligible node |
| Tolerations | Missing or wrong effect | Untolerated taint |
| Resources | Missing GPU, CPU, memory, ephemeral storage | Insufficient resources |
| Topology spread | Insufficient zones/domains | `DoNotSchedule` Pending |
| Data locality | Conflicting PVC zone/node bindings | Volume node affinity conflict |

### 21.3. Test Real Scale-Out with Fresh Nodes

A Pod succeeding on an older node does not prove the node pool can scale out. Test with fresh nodes lacking warm image caches (in planned lab/staging tests), checking node labels/taints, registry credentials, security profiles, workload identities, and storage/network paths.

### 21.4. Never Lower Isolation When Capacity Runs Out

Switching required node affinity to preferred or stripping a taint just to "let it run" can push sensitive workloads onto the general pool. Under hard security requirements, **Pending** can be the fail-safe state; keep capacity buffers, standby zones, or DR pools **meeting the same controls** rather than falling back to untrusted pools.

## 22. Dedicated Pools and High-Availability Strategy

Dedicating a single node to sensitive workloads reduces co-location yet introduces a single point of failure if that lone node fails.

### 22.1. Three Problems to Balance

- **Confidentiality/isolation:** never run on the general pool.
- **Availability:** eligible nodes/zones remain available during failures.
- **Capacity/cost:** sufficient resources without excessive idle waste.

A sound design keeps multiple sensitive nodes provisioned with trusted labels and taints, spreads replicas within the pool, caps node resource consumption, and includes monitoring/scale-out.

### 22.2. Topology Spread Example Within a Sensitive Pool

```yaml
# Fragment inside Pod spec; pair with approved required nodeAffinity.
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: kubernetes.io/hostname
    whenUnsatisfiable: DoNotSchedule
    labelSelector:
      matchLabels:
        app: finance-worker
```

This enforces corresponding Kubernetes topology spread constraints and may leave Pods Pending if eligible domains are scarce. Pair with accurate Pod labels, pool capacity, and autoscaling; it **does not** keep Pods inside the right pool without required node affinity.

### 22.3. PDBs and Replica Scheduling

A 3-replica Deployment with PDBs and topology spread mitigates certain disruptions, yet accomplishes little if every sensitive node sits in one failure zone. Review real topology, storage replication, and data residency.

### 22.4. Phased Maintenance Changes

Never apply `NoExecute` across an entire pool or drain nodes en masse. Use canary nodes, preserve capacity, and check critical Pods and SLOs. In a sensitive pool, recovery nodes must also carry verified trusted labels and host hardening.

## 23. Runbook for Tainting and Onboarding a Node into a Sensitive Pool

### 23.1. Before Making Changes

1. Identify Node/NodePool ID, owner, cloud instance ID, and cluster context.
2. Verify signed/approved node image, kubelet/runtime versions, kernel patches, and security profiles.
3. Audit existing Pods, volumes, Secrets, and agents on the node.
4. Identify the source-of-truth for labels/taints in the provisioning controller.
5. Verify cluster RBAC, Node authorizer/NodeRestriction, and admission.
6. Select `NoSchedule` or `NoExecute` matching your goal.
7. Confirm required affinity and admission rules on workloads.
8. Check autoscaler/new-node behavior, quotas, and zone capacity.
9. Prepare backup capacity, PDB/drain workflows, and rollback.
10. Record the change ticket and actual placement verification method.

### 23.2. "Scrubbing" Co-Resident Pods Is Required

If the node already hosts general Pods, adding `NoSchedule` alone does not evict them. Moving a node into a sensitive pool requires a drain/recreate plan, confirming no unapproved workloads remain, scrubbing local data where needed, and checking host integrity before admitting sensitive Pods.

### 23.3. Illustrative Admin Commands in a Lab

```bash
# Run ONLY on an authorized, disposable lab node.
# Node name is illustrative; never target production nodes.
kubectl taint nodes lab-node-1 \
  workload-class=sensitive:NoSchedule

kubectl get node lab-node-1 \
  -o jsonpath='{.spec.taints}{"\n"}'

# Label the lab node only per platform workflow; do not treat this label as trusted automatically.
kubectl label node lab-node-1 \
  nodepool.example.invalid/class=sensitive --overwrite
```

These are **cluster-mutating commands**; run only with operator authorization and awareness of workload impact. `kubectl taint` with an existing key may report conflicts depending on syntax; use declarative NodePool configs/sources of truth in real operations.

### 23.4. Do Not Turn Manual Edits into Durable Policy

If the node provisioning controller recreates a node without the taint/label, manual settings vanish. Store labels/taints in reviewed templates and verify newly provisioned nodes.

### 23.5. Rollback Is Not Simply Removing the Taint

If sensitive Pods are already running, removing the taint lets general Pods enter the node later. When downgrading a pool, drain sensitive workloads under change control, clean up data/credentials, consider node image rebuilds, and only then reopen the pool. Never strip taints as a default fix for capacity shortages.

## 24. Combining Pod Security Standards and RuntimeClass to Reduce Host Risk

Node placement and Pod privileges are complementary layers. On a sensitive pool, placing a Pod in the right place is not enough; if the Pod runs privileged or mounts a runtime socket, it can still compromise the node.

### 24.1. Pod Fields to Review

- `securityContext.privileged`, `allowPrivilegeEscalation`, and Linux capabilities.
- `hostNetwork`, `hostPID`, `hostIPC`.
- `hostPath`, kubelet/containerd/Docker socket mounts.
- `runAsNonRoot`, `runAsUser`, seccomp, AppArmor/SELinux.
- ServiceAccount tokens, Kubernetes RBAC, and Secret volumes.
- `automountServiceAccountToken`, cloud metadata/network egress.
- Init containers, sidecars, ephemeral debug containers.
- Image registry, digest, signer, SBOM/scans, and provenance.

### 24.2. PSS Restricted Does Not Verify Node Placement

PodSecurityAdmission can enforce Restricted in a namespace, yet does not natively know a Pod belongs on `sensitive` nodes. Separate admission must validate tolerations/affinity and node selectors. Conversely, proper `nodeAffinity` does not make a Pod Restricted.

### 24.3. RuntimeClass Sandboxes Can Complement Placement

Sandbox runtimes (such as gVisor/Kata where cluster-supported) help isolate kernels or reduce host-sharing risk, yet do not replace image-source policies, Secrets RBAC, or node identity. `RuntimeClass` can also carry scheduling settings; test interactions with `nodeAffinity`/taints and quotas per version.

### 24.4. When the Threat Model Exceeds Node Pools

If untrusted tenants could exploit the shared control plane, system agents, or cluster-admin, consider separate clusters/accounts, sandboxed VM isolation, or dedicated hardware per risk assessment. Dedicated nodes are a risk-management mechanism, not a guarantee of absolute multi-tenant safety.

## 25. Admission Policy: Only Approved Workloads May Use the Sensitive Pool

A secure policy must anchor on **identity/namespace/service account** and PodSpec, never on "others won't guess the taint key."

### 25.1. Policy Intent

```yaml
# POLICY INTENT PSEUDOCODE — NOT a valid Kubernetes/Gatekeeper/Kyverno schema.
sensitive_pool_admission:
  allowed_sources:
    namespaces: ["finance-prod"]
    serviceAccounts: ["finance-runtime"]
    deploymentControllers: ["approved-gitops"]
  requires:
    toleration:
      key: workload-class
      value: sensitive
      effect: NoSchedule
    requiredNodeAffinity:
      key: example.com.node-restriction.kubernetes.io/sensitive
      value: "true"
    imageDigestPinned: true
    podSecurity: restricted
  deny:
    - unauthorized_toleration
    - unauthorized_sensitive_node_label_selector
    - nodeName_for_untrusted_workloads
    - unreviewed_schedulerName
    - privileged_host_mounts
  audit:
    - actor
    - namespace
    - pod_uid
    - selected_node
    - change_ticket
```

This is a **requirements description**; do not apply directly. When implementing via ValidatingAdmissionPolicy/webhook/Gatekeeper/Kyverno, use version-appropriate schemas and capabilities; test caller identity, ServiceAccount semantics, and controller mutations.

### 25.2. Protect Both Pods and Controller Templates

An actor can edit a Deployment, Job, StatefulSet, DaemonSet, or CronJob so the controller spawns Pods carrying new tolerations. If a policy checks only directly created Pods, understand controller identities, admission chains, and enforce allow/deny across both Pod creation and template updates to leave no bypass.

### 25.3. Protect `nodeName` and Custom Scheduler Paths

Add rules forbidding or restricting `spec.nodeName` for untrusted users/PodSpecs and check `schedulerName`, alongside RBAC on Pod bindings. Never let callers "route around the scheduler" to render admission checks moot.

### 25.4. Admission Alone Does Not Know Whether a Host Is Secure

Even when policy matches the right trusted label, node compliance with security baselines must come from a trusted node provisioning/hardening workflow verified at runtime. Admission must rely on trusted-source inventories/labels; never treat user-supplied labels as proof.

## 26. Comparing Controls in a Dedicated Node Architecture

| Control | Blocks others from entering pool? | Forces app into pool? | Protects after app starts? |
|---|---|---|---|
| Node taint `NoSchedule` | For non-tolerating Pods via scheduler | No | No |
| `Equal` toleration | No; only permits Pod to tolerate taint | No | No |
| Required `nodeAffinity` | Does not block other Pods | Yes at scheduling when node label matches | Does not auto-evict if label changes |
| Preferred `nodeAffinity` | No | Not guaranteed | No |
| `NoExecute` taint | Affects scheduling and evicts non-tolerating Pods | No | Bounded eviction mechanism; not host security |
| Admission restricting tolerations/affinity | Can block unauthorized workloads from requesting | Can mandate proper spec | Does not detect compromised nodes |
| Trusted labels + NodeRestriction | Protects node metadata from kubelet spoofing per config | Supports accurate node selection | Does not protect against cluster-admin/host compromise |
| PSS Restricted | Does not select nodes | No | Limits Pod runtime privileges |
| Node IAM/host hardening | Not direct placement | No | Reduces compromise blast radius |
| Runtime sandbox/VM isolation | Not direct placement | Depends on RuntimeClass/scheduling | Can strengthen isolation per implementation |
| NetworkPolicy/identity | Not placement | No | Restricts traffic/API access |
| Runtime telemetry | No | No | Detects behavioral/placement drift |

**No single row alone forms a "complete security boundary."** Choose layers per threat model and verify with tests.

## 27. Scheduler Constraints and Priorities: Avoid Confusing Operations with Security

Kubernetes has several scheduling fields that look similar yet produce different outcomes:

### 27.1. `priorityClassName`

Priority classes let the scheduler weigh priority/preemption per cluster config. They do not verify tenant identity and do not authorize a Pod for sensitive nodes. A high-priority Pod must still satisfy required `nodeAffinity` and taints through the default scheduler.

### 27.2. Resource Requests

`resources.requests.cpu/memory` influence scheduling capacity. Setting requests too low causes node overcommit and DoS; setting them too high leaves Pods Pending. Resource requests create zero security isolation from other Pods on the same node.

### 27.3. Pod Affinity/Anti-Affinity

Pod anti-affinity avoids co-locating Pods with matching labels. `preferred` gives no guarantee, while `required` can leave Pods Pending if no valid domain exists. It does not restrict users authorized to create other Pods without admission controls.

### 27.4. Taints Accumulate

A node carrying `workload-class=sensitive:NoSchedule` plus `node.kubernetes.io/memory-pressure:NoSchedule` will still be ineligible for a finance Pod if the Pod lacks a pressure toleration or sufficient resources. Never assume tolerating `sensitive` alone guarantees scheduling success.

## 28. Observing Actual Placement: Expected vs. Actual

Auditing must go beyond checking `spec.tolerations`. You need to know which node each Pod landed on, whether that node remains in the trusted pool, and whether unauthorized Pods share that node.

### 28.1. Fields to Observe

- Pod UID, namespace, `ownerReferences`, ServiceAccount, image digest.
- `spec.nodeName`, `spec.schedulerName`, and Pod conditions.
- `spec.tolerations`, required/preferred `nodeAffinity`, and `nodeSelector`.
- Node labels/taints, Node UID, cluster/zone/node pool identity.
- Node conditions `Ready`, `MemoryPressure`, `DiskPressure`.
- Controller/Helm/CI source commit, admission policy decision.
- `RuntimeClass`, `PodSecurity` context, and Secret/volume usage metadata.
- Timestamps of node/pod mutations, assignment/eviction, and replacement.

### 28.2. Read-Only Commands for Authorized Clusters

```bash
kubectl -n security-lab get pods -o wide
kubectl get nodes --show-labels
kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
kubectl -n security-lab get pod finance-worker-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

`kubectl get nodes --show-labels` can be verbose and contain infrastructure details; do not publish without redaction. Never run `kubectl get secret -o yaml` to inspect node isolation.

### 28.3. Reconciling Actual Placement

If a Pod uses required sensitive node affinity yet the node's label changes, the Pod can continue running due to `IgnoredDuringExecution`. Alert whenever the actual node no longer matches current trusted labels/identity or hosts unapproved co-residents, even if the Pod isn't Pending.

### 28.4. Auditing Node Patches and Pod Bindings

Correlate Kubernetes API audits for Nodes, Pods, bindings, Namespace/GitOps changes, and cloud node-pool events. A Pod shifting pools during an upgrade may be legitimate; use tickets/owners to distinguish planned drift from attacks.

## 29. Placement and Security Authorization Test Matrix

| Test | Input | Expected |
|---|---|---|
| 1 | General Pod, no toleration, sensitive node `NoSchedule` | Scheduler skips sensitive node |
| 2 | Finance Pod with sensitive toleration, no affinity | May land on general node → **fails strict placement** |
| 3 | Finance Pod with required sensitive affinity, no toleration | Sensitive node has taint → Pending |
| 4 | Finance Pod with both, capacity available | Lands on valid sensitive node |
| 5 | Tenant B adds sensitive toleration | Admission DENIES when unauthorized |
| 6 | Tenant B adds required sensitive affinity | Admission DENIES or lacks pool authorization |
| 7 | Untrusted Pod sets `spec.nodeName` to sensitive node | Admission DENIES; do not rely solely on scheduler |
| 8 | `NoSchedule` added while general Pod already runs | General Pod may stay on node → requires migration |
| 9 | `NoExecute` taint and non-tolerating Pod | Eviction behavior per configuration |
| 10 | Node affinity label changed after Pod starts | Pod may not auto-evict; detect drift |
| 11 | Platform agent DaemonSet with toleration/affinity | Approved nodes only, trusted RBAC/image |
| 12 | Sensitive pool out of capacity | Pod stays Pending, never runs on general pool |
| 13 | Autoscaler spawns new node | Node carries right trusted labels, taints, profiles, and IAM |
| 14 | Node `NotReady`/`Unreachable` | `tolerationSeconds`/eviction measured per policy |
| 15 | Pod image uncached | Auth, signatures, registry/mirror, and runtime all work |
| 16 | Node compromised | Runbook isolates/rebuilds/rotates; never rely on taint to recover host |

### 29.1. Negative Tests Must Distinguish Causes

If a Pod fails to run because an image tag is missing or the cluster is out of CPU, that does not prove the sensitive taint/admission rejected it. Security gate tests must log the exact policy/field/actor and corresponding evidence.

### 29.2. Do Not Test on Production Sensitive Nodes

A test creating privileged Pods, forcing `nodeName`, or adding `NoExecute` can disrupt live nodes. Use disposable node pools/namespaces, policy simulators, or offline manifest reviews. Never strip and re-apply `NoSchedule` without auditing Pods scheduled during the gap.

## 30. Troubleshooting: Pending Pods and Misplaced Scheduling

When a Pod stays Pending, multiple causes may coincide. Never fix it with a wildcard toleration.

| Symptom/event | Possible cause | Safe check |
|---|---|---|
| `untolerated taint` | Missing exact key/value/effect | Node taints and Pod tolerations |
| `node(s) didn't match Pod's node affinity/selector` | Labels mismatch or trusted nodes lacking | Node identity/labels; Pod required rules |
| `Insufficient cpu/memory` | Capacity exhausted | Requests and node allocatable |
| `node(s) were unschedulable` | Cordoned/node state | Node `spec.unschedulable` and maintenance |
| Volume node affinity conflict | PV zone/node constraints | PVC/PV/StorageClass topology |
| Pod topology spread constraints | Insufficient eligible domains | `topologyKey`, skew, label selectors |
| `NoExecute` eviction | Pod lacks toleration or `tolerationSeconds` expired | Taints/effects, audit eviction |
| Node `NotReady`/`Unreachable` | Kubelet/network issue | Node health/conditions |
| `ImagePullBackOff` after binding | Registry credential/transport issue | Pod events, CRI, registry IAM |
| PodSecurity `Forbidden` | API admission before scheduler | PSA/admission errors |
| Autoscaler creates no node | Node template/quota/capacity | Autoscaler/provisioner events |
| General Pod enters sensitive pool unexpectedly | Wildcard toleration, `nodeName`, or label drift | Audit PodSpec/admission/bind path |
| Finance Pod runs on general node | Has toleration yet lacks required affinity | Pod template and actual node |
| DaemonSet on sensitive node | Special tolerations/host agent scope | DaemonSet template/controller |

### 30.1. Reading Events

```bash
kubectl -n security-lab describe pod finance-worker-lab
kubectl -n security-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl get node lab-sensitive-1 \
  -o jsonpath='{.spec.taints}{"\n"}{.metadata.labels}{"\n"}'
```

These commands are read-only if permissions exist. `describe`/annotations can contain internal details; redact before pasting into public tickets.

### 30.2. Diagnostic Steps

1. Was the Pod accepted by the API or denied by RBAC/admission?
2. Does the Pod have `spec.nodeName` set, and was it via the scheduler or direct assignment?
3. Which labels do required `nodeAffinity`/`nodeSelector` use, and which nodes actually match?
4. Are any taints untolerated?
5. Do node conditions, unschedulable state, CPU/memory/GPU, and zone match?
6. Can the autoscaler/NodePool provision the right template?
7. Are PVC topology/anti-affinity/spread constraints blocking placement?
8. If already bound, is the error in image pull, runtime, or app rather than the scheduler?
9. After fixing, was isolation policy weakened? Re-check admission/RBAC.
10. Record the final Pod→Node mapping and regression test.

### 30.3. Fix the Real Error, Never Drop the Boundary

If a sensitive Pod is Pending because no sensitive nodes exist, provision/restore approved capacity. Never remove required affinity to let it run on general nodes. If a general Pod hits `NoSchedule`, never add the sensitive toleration just to get it running quickly; target the general pool instead.

## 31. Step-by-Step Process for Designing Layered Node Isolation

### 31.1. Step 1 — State a Clear Security Objective

Example: "Finance Pods handling customer secrets must run only on platform-provisioned nodes with disk encryption, hardened runtime profiles, approved CNI/CSI, and dedicated node IAM scopes." Avoid vague goals like "finance uses dedicated nodes to be safer."

### 31.2. Step 2 — Identify Trusted Actors

- Who can modify NodePool/NodeClass/templates, taints, and trusted labels?
- Who can deploy Pods/Deployments/DaemonSets and edit `schedulerName`/`nodeName`?
- Who can use admission exemptions, RoleBindings, and ServiceAccounts?
- Who can SSH/SSM into nodes, read CRI sockets, and access cloud node metadata?
- Who can modify CNI/CSI/monitoring agents and host images?
- Who issues, rotates, and revokes secrets stored on nodes?
- Who can alter the verification source of trusted labels?

If untrusted parties hold rights over those elements, taints and affinity cannot deliver expected isolation.

### 31.3. Step 3 — Define Policies

1. Provisioning applies trusted labels and records node identity evidence.
2. Node pool carries a `NoSchedule` taint for sensitive workloads.
3. Sensitive Pods use required `nodeAffinity` and **narrow** tolerations.
4. Admission rejects untrusted Pods requesting sensitive tolerations/affinity/`nodeName`.
5. PSS Restricted, image signatures/digests, secrets/workload identity, and NetworkPolicy remain enforced separately.
6. Node runtime/kernel/agents/metadata IAM are hardened.
7. Node mutations, bindings, actual Pod placement, and exceptions are audited.
8. Autoscalers and DR provision identically configured approved nodes.

### 31.4. Step 4 — Test Failures and Bypasses

Test missing tolerations, missing affinity, wrong-tenant tolerations, `nodeName`, custom schedulers, DaemonSets, `NoExecute` eviction, taint changes, trusted-label drift, autoscaler fresh nodes, and node compromise tabletops.

### 31.5. Step 5 — Decide Whether Pool Isolation Alone Suffices

If a shared control plane, platform admins, privileged agents, or shared cloud account is unacceptable, evaluate separate clusters/accounts, sandboxed VM isolation, or dedicated hardware per risk assessment. Never call taints absolute protection against node-level or control-plane actors.

## 32. Detecting and Responding When a Pod Lands on the Wrong Node

### 32.1. Detection Signals

- Sensitive Pod running on a Node lacking trusted labels or having the wrong node identity.
- Unallowlisted general Pod present inside the sensitive pool.
- Node taint or label modified/removed outside a change window.
- New Pod using wildcard tolerations, `nodeName`, or a custom scheduler.
- New privileged DaemonSet running on sensitive nodes.
- NodePool scale-out spawning nodes with mismatched IAM/profiles/labels.
- Node labels changed while existing Pods were not migrated.
- Registry/CSI/host agent logs indicating cross-tier data access.

### 32.2. Investigation

1. Record Pod UID, owner, ServiceAccount, image digest, and actual node.
2. Inspect node UID/instance ID, conditions, and current/prior labels and taints.
3. Read Pod tolerations, affinity, `nodeName`, `schedulerName`, and controller template.
4. Check API audits for Node patches, Pod create/bind, GitOps, and admission decisions.
5. Inspect DaemonSets, kubelet/static Pod manifests, and node administrator actions.
6. Identify exposed credentials, PVCs, secrets, network endpoints, and node caches.
7. Distinguish placement defects, capacity fallbacks, configuration drift, and compromise.

### 32.3. Containment and Recovery

If host compromise is suspected, isolate the node/credentials/network per incident procedure and preserve evidence before deletion; redeploy verified approved image digests onto nodes with verified trusted profiles, rotate exposed credentials, rebuild nodes if needed, audit co-residents, restore admission/NodePool sources of truth, and re-run negative placement tests.

**Never** merely add `NoSchedule` and declare the node clean: older Pods can remain. Never downgrade required affinity to preferred just to maintain replica counts when a security boundary is breached.

## 33. Case Study 1 — Toleration Present, Yet Workload Runs on General Nodes

**Context:** Finance Deployment declares toleration `workload-class=sensitive:NoSchedule` without required `nodeAffinity`. The general pool has spare CPU while the sensitive pool is busy.

### 33.1. Why Did It Happen?

A toleration only removes one reason to reject sensitive nodes; it does not compel the scheduler to pick them. Since general nodes satisfied constraints, the scheduler placed the finance Pod on a general node without error.

### 33.2. Risks

Pods handling sensitive data are exposed to general-node IAM/runtime/agents; node-pool compliance breaks. No admission denial occurs unless policy forbids that PodSpec.

### 33.3. Remediation

- Add required `nodeAffinity`/selector targeting the trusted label.
- Verify NodeRestriction/Node authorizer and label provenance.
- Migrate misplaced Pods; audit secrets and node data exposure.
- Enforce via admission that the finance service identity always declares the right affinity.
- Test when the sensitive pool is full: Pod stays **Pending** instead of landing on general nodes.
- Alert on actual Pod→Node mismatches, not just template configuration.

**Lesson:** A toleration does not mean "must run only in this pool."

## 34. Case Study 2 — Untrusted Tenant Adds the Toleration Themselves

**Context:** A developer authorized to create Pods in a shared namespace reads Node taints and copies the sensitive toleration and node selector into a workload they control.

### 34.1. Breaking Point

The scheduler does not verify an actor's finance role from `spec.tolerations`. Nor are taint keys/values secrets; an admitted Pod with valid constraints can target the sensitive pool.

### 34.2. Risks

- Other-tenant Pods co-locate with data-bearing workloads.
- Pods exploit Linux/kernel/runtime/shared GPUs or host agents.
- Network egress/metadata/IAM can cause cross-tier exposure.
- Excessive CPU/memory usage degrades availability.
- Node taints do not stop a host/runtime attacker once the Pod is running.

### 34.3. Mitigations

1. Admission allowlists identities/SAs/namespaces permitted to use sensitive tolerations.
2. Restrict Pod creation and controller patching permissions in sensitive namespaces.
3. Protect required node affinity, `nodeName`, and custom scheduler routes.
4. Use trusted labels and monitor actual placement.
5. Enforce PSS Restricted, scoped node IAM, egress controls, and runtime hardening.
6. Relocate misplaced Pods, investigate host/data access, and rotate credentials if needed.

**Lesson:** Without admission authorization, taints are orchestration hints rather than authenticated access boundaries.

## 35. Case Study 3 — `spec.nodeName` Bypasses the Scheduler

**Context:** An actor with Pod creation rights sets `spec.nodeName: sensitive-node-01`. The pool carries a `NoSchedule` taint, which the Pod does not tolerate.

### 35.1. Breaking Point

When a Pod is directly assigned to a node, the default scheduler does not run `NoSchedule`/`PreferNoSchedule` filtering for that Pod. A `NoExecute` taint may trigger eviction if untolerated, yet is not an admission control authenticating sensitive-pool access.

### 35.2. Actions

1. Admission forbids/restricts `spec.nodeName` for untrusted workloads.
2. Audit `pods/binding` permissions and custom scheduler identities.
3. Audit the Pod submitter, GitOps controller, Node ID, and request path.
4. Test policies via schema/offline simulators or sandboxes, never sending bypass Pods to production.
5. Protect node-level static Pod files and kubelet authorization.
6. Verify actual Pod placement rather than relying solely on scheduler events.

**Lesson:** Not every Pod flows through the default scheduler; node taints do not protect every node-control path automatically.

## 36. Case Study 4 — `NoExecute` Disrupts an Entire Node Pool

**Context:** An operator needs to maintain sensitive nodes, yet automation applies `maintenance=true:NoExecute` to the whole pool at once instead of node-by-node.

### 36.1. Impact

Pods lacking matching tolerations are evicted per cluster mechanics; StatefulSets can lose quorum, controllers lack replacement capacity, and the autoscaler cannot provision nodes fast enough. Pods with differing `tolerationSeconds` terminate at staggered intervals, making behavior unpredictable.

### 36.2. Prevention Program

- Use canary nodes and capacity buffers.
- Check PDBs, StatefulSet quorum, PV topology, and dependency ordering.
- Use `NoSchedule` when only blocking new Pods is required.
- Use cordon/drain per maintenance runbooks.
- Apply `NoExecute` only for tested, intentional purposes.
- Alert on bulk `NoExecute` changes, especially outside change windows.
- Keep node-by-node rollback plans aligned with service SLOs.

### 36.3. Recovery

Preserve audits/evidence, identify Pods that lost availability, restore approved nodes, verify data integrity, and check actual placement. **Merely removing the taint does not restore data, credentials, or quorum.**

## 37. Case Study 5 — Privileged DaemonSet Breaks Node Tier Separation

**Context:** A log-agent DaemonSet holding `hostPath`, node IAM, and runtime log access runs across both general and sensitive nodes. The agent's publisher image is compromised.

### 37.1. Why Dedicated Pools Were Not Enough

Taints kept general application Pods off sensitive nodes, yet the agent entered the host layer of both pools and could read files/logs/credentials per mount permissions. It acted as a host-layer trust bridge overlooked by a taint-only model.

### 37.2. Checks

- Who can patch the DaemonSet's image/SA/tolerations?
- Does the DaemonSet carry wildcard tolerations or auto-added node-condition tolerations?
- Do node selectors/affinity restrict the agent by tier?
- Does the agent truly require `hostPath`/`privileged`, or is a lower-privilege API available?
- Are image digests/signers/provenance verified and pinned?
- Do IAM/network destinations grant access to sensitive data across both tiers?
- Is there runtime telemetry on host files, sockets, and exfiltration?

### 37.3. Remediation

Separate agents by node trust tier where appropriate, scope node IAM, drop unnecessary host mounts, protect release pipelines, audit DaemonSet edits, and ensure incident recovery can isolate/reimage the sensitive pool.

**Lesson:** For privileged workloads, node-level rights and system agents can outweigh the taint itself.

## 38. Lab A — Inspecting Node Taints, Labels, and Actual Pod Placement (Read-Only)

> **Environment:** training cluster with read permissions on Nodes and namespace `security-lab`. Do not modify Nodes; do not print Secrets.

### 38.1. Objective

Distinguish nodes carrying a `sensitive` label, nodes carrying a `NoSchedule` taint, and which node the scheduler actually assigned to a Pod.

### 38.2. Inspection Commands

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NODE:.metadata.name,TAINTS:.spec.taints

kubectl get nodes \
  -L nodepool.example.invalid/class

kubectl -n security-lab get pods -o wide

kubectl -n security-lab get pod finance-worker-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

If the namespace/Pod does not exist, commands return `NotFound`; do not create resources outside granted permissions. Never trust a custom label without confirming NodeRestriction/platform provisioning.

### 38.3. Questions

1. Which nodes have the `NoSchedule` sensitive taint?
2. Which nodes have the sensitive label? Are those two sets identical?
3. Are any general Pods currently running on sensitive nodes?
4. Does the finance Pod have required affinity or only a toleration?
5. Are any other node-condition taints present?
6. Who is responsible for detecting Pods placed in the wrong tier?

### 38.4. Answers and PASS Criteria

Node labels describe attributes, taints restrict Pod placement, and `spec.nodeName` shows the assigned location. Valid conclusions cross-check all three plus trusted node identity. If node labels and taints diverge, report configuration drift rather than rushing to remove taints.

## 39. Lab B — Evaluating Taint and Toleration Matching via Table

> **Lab type:** offline analysis, no cluster connection.

### 39.1. Simulated Nodes

```text
Node S:
  workload-class=sensitive:NoSchedule
  maintenance=true:NoExecute
Node G:
  (no custom taints)
```

### 39.2. Pods

| Pod | Tolerations | Affinity/selector | Prediction |
|---|---|---|---|
| P1 | None | None | Ineligible on S due to `NoSchedule`/`NoExecute` |
| P2 | `Equal` `sensitive`/`NoSchedule` | None | Still fails to tolerate `maintenance` `NoExecute` |
| P3 | `Equal` `sensitive`/`NoSchedule`; `Equal` `maintenance`/`NoExecute` | None | Eligible on S, yet can also pick G |
| P4 | Same as P3 | Required label S | Eligible on S if other conditions hold |
| P5 | `Exists` key `sensitive`/`NoSchedule` | Required label S | Does not tolerate `maintenance` `NoExecute` unless added |
| P6 | `Exists` empty key/empty effect | None | Overly broad; can tolerate many taints |

### 39.3. Exercises

- Explain why P2 cannot run on S despite having the sensitive toleration.
- Explain why P3 may land on G.
- Explain why wildcard tolerations must not be granted to ordinary apps.
- If `memory-pressure:NoSchedule` is added to Node G, is P3 still eligible there?
- Choose the minimal config for P4 and evaluate whether tolerating `maintenance` is genuinely desired.

### 39.4. Answers

Taints are evaluated independently; missing a `NoExecute` toleration blocks placement. Tolerations do not narrow candidates to pool S — required affinity is needed. `Exists` is broad and blurs taint boundaries; for node health, maintain safe profile-specific behavior. Never add `maintenance` tolerations just to pass a test.

## 40. Lab C — Finding Flaws in Three PodSpec Fragments

> **Lab type:** static review; do not apply manifests.

### 40.1. Fragment 1: Toleration Without Affinity

```yaml
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
```

**Flaw:** Permits tolerating the sensitive taint, yet the Pod can still schedule onto general nodes.

### 40.2. Fragment 2: Required Affinity Missing Toleration

```yaml
spec:
  nodeSelector:
    nodepool.example.invalid/class: sensitive
```

**Flaw:** Requires nodes labeled sensitive, yet the sensitive `NoSchedule` taint still blocks the scheduler from placing the Pod.

### 40.3. Fragment 3: Both Present, Untrusted Label

```yaml
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: security-tier
                operator: In
                values: ["sensitive"]
```

**Potential flaw:** Label `security-tier` could be applied by untrusted actors; lacks Node authorizer/NodeRestriction/platform ownership verification.

### 40.4. Tasks

1. Fix Fragment 1 with required `nodeAffinity`.
2. Fix Fragment 2 with a narrow toleration.
3. Fix Fragment 3 using a verified trusted label source.
4. Add admission policy intent restricting who may use this taint/label.
5. Explain why PSS Restricted remains necessary yet does not replace scheduling.

### 40.5. Answers

Enforcing placement requires both repel and require paired with trusted node metadata; enforcing authorization requires admission checking caller/workload identity. A single YAML field is never enough.

## 41. Lab D — Checking a Sensitive Manifest via Server-Side Dry-Run

> **Environment:** authorized `security-lab` cluster only; Pod sample file uses a valid image digest and an existing approved SA; **never create production nodes/taints**.

### 41.1. Preparation

- Platform team prepared a lab node with taint `workload-class=sensitive:NoSchedule` and an appropriate trusted label.
- Lab namespace and ServiceAccount exist.
- Pod template pins an approved image digest.
- Admission permits the exact lab identity to use the sensitive pool.

### 41.2. Sample PodSpec

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: finance-sandbox
  namespace: security-lab
spec:
  serviceAccountName: finance-runtime
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  nodeSelector:
    nodepool.example.invalid/class: sensitive
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/finance/sandbox@sha256:<approved-digest>
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

`nodepool.example.invalid/class` here is a **lab** label, not a security certification label. In production replace it with the real trusted label. Replace the digest placeholder with a valid image digest.

### 41.3. Safe Checks

```bash
# Use the file created in your lab workspace; do not use production secrets.
kubectl apply --dry-run=server -f finance-sandbox.yaml

kubectl auth can-i create pods -n security-lab
kubectl -n security-lab get pods -o wide
```

Server-side dry-run validates relevant API schema/admission, **without performing actual scheduler binding or image pulls**. Verifying live placement requires creating the Pod after approval in a disposable lab and observing actual `spec.nodeName`.

### 41.4. Expected Results

- PodSpec satisfies schema/admission policies of the lab environment.
- Node selector and toleration are accepted if identity is approved.
- You cannot claim the Pod is guaranteed onto sensitive nodes merely because dry-run PASSED.
- Once actually created in the lab, the Pod enters the matching node with proper security context; if Pending, inspect scheduler events.

### 41.5. Cleanup Check

Delete the lab Pod under your granted ownership, keeping audits if needed for lab review. Never modify production nodes to perform this exercise.

## 42. Lab E — Negative Test: Unauthorized Tenant Attempts to Use the Sensitive Pool

> **Lab type:** policy-as-code analysis or admission test in a sandbox. Never send bypass requests to production nodes.

### 42.1. Scenario

Identity `team-b-deployer` has Pod-creation permissions in namespace `team-b`, yet is not authorized to use the sensitive node pool. The actor's Pod declares:

```yaml
# PSEUDOSPEC FOR NEGATIVE LAB: do not deploy to production.
spec:
  tolerations:
    - key: workload-class
      operator: Equal
      value: sensitive
      effect: NoSchedule
  nodeSelector:
    nodepool.example.invalid/class: sensitive
```

### 42.2. Tasks

1. Show why the scheduler does not authenticate tenant identity from tolerations.
2. Write policy intent: deny sensitive toleration/nodeSelector if namespace/SA is not in the allowlist.
3. Design template checks across Deployments, Jobs, and direct Pods.
4. Check whether `spec.nodeName`/`schedulerName` have guardrails.
5. Use only a mock admission evaluator or authorized sandbox.
6. Record auth actor, policy ID, Pod UID (if created), and deny reason.

### 42.3. Answers

The expected outcome is **admission DENY by tenant authorization**, not merely a Pod Pending due to resource shortages. If the request was rejected for malformed YAML, isolation policy is not proven. If a mock policy DENIES yet live admission does not enforce, production still has a gap to remediate.

### 42.4. Supplementary Negative Matrix

| Identity | Toleration/affinity | Expected |
|---|---|---|
| Approved Finance SA | Exact sensitive | ALLOW |
| Approved Finance SA | Required general pool | DENY or remediation |
| Untrusted Team B | Exact sensitive | DENY |
| Untrusted Team B | Wildcard `Exists` | DENY |
| Untrusted Team B | `nodeName` sensitive | DENY |
| Approved System DaemonSet | Reviewed exception | ALLOW + audit |

## 43. Lab F — Distinguishing `NoSchedule` and `NoExecute` on Running Pods

> **Lab type:** table/state-machine simulation. **Do not** add `NoExecute` to production nodes; altering real taints is not required.

### 43.1. Initial State

```text
Node lab-s1:
  trusted pool = sensitive
  currently hosts:
    P1 = finance pod, tolerates workload-class=sensitive:NoSchedule
    P2 = legacy general pod, no sensitive toleration
    P3 = maintenance helper, tolerates maintenance=true:NoExecute for 60s
Time T0: no custom taints
```

### 43.2. Exercise A: Add `workload-class=sensitive:NoSchedule`

- What happens to running P1, P2, and P3?
- Can a new non-tolerating general Pod enter the node?
- Does the taint automatically evict P2 from the node?
- When should the Node be drained before receiving sensitive data?

**Answer:** `NoSchedule` does not auto-evict existing Pods; new general Pods are excluded by the default scheduler; a plan to migrate P2 and verify actual co-residents is required.

### 43.3. Exercise B: Add `maintenance=true:NoExecute`

- How long can P3 tolerate this taint?
- Do P1/P2 have matching tolerations?
- If `NoExecute` remains after 60 seconds, what can happen to P3?
- Does the system guarantee a Pod marked "evicted" in the control plane has stopped running immediately when the node loses network connectivity?

**Answer:** P3 has `tolerationSeconds: 60` for the matching taint; duration is not an absolute Pod TTL. Non-tolerating Pods can be evicted under taint-based eviction; node partitions can introduce lag between control-plane views and running processes.

### 43.4. Report

Describe SLO impact, safe maintenance sequence, approved replacement capacity, and events/telemetry to inspect. Never test `NoExecute` on shared nodes "to see what happens."

## 44. Lab G — Bypass Review: `nodeName`, Static Pods, and Custom Schedulers

> **Lab type:** threat-modeling tabletop; do not execute bypasses.

### 44.1. Prompt

A team believes `sensitive=true:NoSchedule` keeps every Pod off finance nodes. An attacker can create Pods with `spec.nodeName`, or holds host-level access to edit static Pod manifests.

### 44.2. Tasks

1. Sketch the normal path: API → admission → scheduler filter → bind → kubelet.
2. Highlight the path bypassing the default scheduler when `nodeName` is set.
3. Describe why `NoExecute` does not replace an admission authorization policy.
4. List `pods/binding` permissions and custom schedulers needing review.
5. List necessary host/static Pod protections.
6. Propose an admission rule forbidding untrusted Pods with `nodeName`.
7. Identify audit events and Node/Pod actual placement checks for detection.
8. Explain why labels and taints must never store secrets.

### 44.3. Expected Outcome

`NoSchedule` must never be called a hard node isolation boundary. A strong answer covers API admission protections, Node authorizer/NodeRestriction, host access, runtime telemetry, node selectors, and monitoring.

### 44.4. Extension Question

Can a Pod with a different `schedulerName` bypass policies? **Answer:** depends on the scheduler implementation and API authorization; audit scheduler profiles/identities alongside admission. Never assume all custom schedulers are uniformly safe or uniformly bypass controls.

## 45. Lab H — Reviewing a Platform Agent DaemonSet on a Sensitive Node Pool

> **Lab type:** read a platform-supplied DaemonSet manifest or synthetic data; never patch production DaemonSets.

### 45.1. Evaluation Matrix

| Item | Question |
|---|---|
| Owner | Which platform team owns and approves it? |
| Image | Is the digest pinned with trusted signer/provenance? |
| Node scope | Which pool do required affinity/selectors target? |
| Tolerations | Are there overly broad wildcard/`Exists` or custom sensitive tolerations? |
| SecurityContext | `privileged`, `hostPID`, `hostNetwork`, capabilities, seccomp? |
| Host mounts | Limited strictly to needed paths, `readOnly` where possible? |
| Node/runtime socket | Does it hold container-runtime/host management access? |
| ServiceAccount | Are RBAC and secrets minimized? |
| Cloud IAM | Can the agent read another tenant's data? |
| Telemetry | Are there alerts for host file, runtime API, and egress access? |
| Updates | Who is allowed to patch images/Node selectors? |
| Exception | Scope/owner/expiry and risk acceptance? |

### 45.2. Example Read-Only Commands in a Lab Cluster

```bash
kubectl -n platform-lab get daemonsets
kubectl -n platform-lab describe daemonset log-agent
kubectl -n platform-lab get pods -o wide
```

Do not paste raw `describe` output if it contains sensitive annotations. If the namespace does not exist, conduct the review on the supplied sample manifest.

### 45.3. Exercises

- Identify 3 unnecessary privileges that can be dropped.
- Determine whether the system agent could pivot from the general pool to the sensitive pool.
- Propose separate nodes and namespaces for agents if the threat model demands it.
- Design an alert when a DaemonSet image or toleration changes.
- Write a test verifying general agents do not appear on sensitive nodes unless approved.

### 45.4. Answers

DaemonSet automatic tolerations apply only to specific condition taints, not as wildcards for every custom taint. Still, an agent permitted on sensitive nodes can hold dangerous host access; audit all permissions.

## 46. Lab I — Autoscaler and Pending Workloads When the Sensitive Pool Hits Capacity

> **Lab type:** planning simulation or approved staging test; never scale production pools.

### 46.1. Scenario Data

```text
Node pool sensitive:
  2 nodes, each 4 allocatable CPU
  trusted label = sensitive
  taint = workload-class=sensitive:NoSchedule
Pod finance-worker:
  requests.cpu = 2
  replicas desired = 6
  required affinity sensitive
  exact sensitive toleration
General pool:
  many free CPUs, but no sensitive labels
```

### 46.2. Tasks

1. Estimate how many replicas can run ignoring overhead/other Pods.
2. Why must spare capacity in the general pool not be used?
3. What NodePool template does the autoscaler need to scale sensitive nodes?
4. If cloud quotas/instance types block launching new nodes, what Pod status is appropriate?
5. How can adding `topologySpreadConstraints` `DoNotSchedule` trigger Pending?
6. Check node IAM, trusted labels, CNI/CSI, and image pull credentials on new nodes.
7. Propose a DR pool meeting identical compliance constraints without opening general fallback.

### 46.3. Answers

Two nodes hold 8 allocatable CPU total, allowing at most roughly 4 Pods requesting 2 CPU without other overhead/constraints; 6 desired replicas need at least 4 more allocatable CPU and valid topology. Actual runnable Pods may be fewer due to existing usage, topology, and system agents. When sensitive nodes run out and cannot scale, **Pending is the outcome that preserves placement requirements**.

### 46.4. Readiness Checklist

| Verification | Status |
|---|---|
| Autoscaler provisions right sensitive node pool | PASS / FAIL / UNKNOWN |
| Trusted labels and taints accurate when node is Ready | PASS / FAIL / UNKNOWN |
| Least-privilege Node IAM role | PASS / FAIL / UNKNOWN |
| Approved registry/image digest pull succeeds | PASS / FAIL / UNKNOWN |
| Required affinity enforced | PASS / FAIL / UNKNOWN |
| Replica spread/availability achieved | PASS / FAIL / UNKNOWN |
| General fallback does not occur | PASS / FAIL / UNKNOWN |

## 47. Lab J — Tabletop: Unauthorized Pod Detected on a Sensitive Node

> **Lab type:** incident drill using simulated events; never create bypass Pods or disrupt nodes.

### 47.1. Event

Audit logs show at 02:15 a Pod from Team B appeared on node `finance-s1`. The node taint `workload-class=sensitive:NoSchedule` remained intact. The Pod lacked the sensitive toleration yet had `spec.nodeName=finance-s1` and was created by a legacy service identity.

### 47.2. Team Tasks

1. Distinguish scheduler placement from direct assignment.
2. Check whether policy/admission rejected `nodeName`.
3. Identify the owner/automation behind the legacy service identity.
4. Inspect Pod UID, image digest, ServiceAccount, host mounts, and node/CRI access.
5. Check which secrets/volumes/network endpoints were exposed.
6. Preserve API audit/Node/Pod/registry/runtime evidence.
7. Isolate the Pod/node per severity without destroying forensic evidence.
8. Revoke the identity and fix RBAC/admission/scheduler bypasses.
9. Check whether Tenant B uses wildcard tolerations or custom schedulers.
10. Re-run placement negative tests and autoscaler/new-node tests.
11. Complete a postmortem with owners, deadlines, and long-term controls.

### 47.3. Avoid Misleading Conclusions

A Pod appearing on a `NoSchedule` node **does not prove taints are broken**; direct `nodeName` assignment bypasses scheduling filters. Nor should you assume raw secrets were definitely read; evaluate actual privileged access, networking, volumes, and logs.

### 47.4. Output

A solid incident report records actor, node/Pod identity, policy gap, scope of access, actual data at risk, containment actions, rotated credentials, repaired placement controls, and evidence-based validation — rather than simply writing "removed unauthorized Pod" and closing the incident.

## 48. Common Misconceptions About Node Isolation

| Misconception | Reality to verify |
|---|---|
| "A taint is an access credential protected like a password." | Keys/values are not secrets; Pods can declare tolerations unless admission blocks them. |
| "A sensitive toleration forces Pods onto sensitive nodes." | Tolerations only allow tolerating a taint; required node affinity/selector is needed. |
| "A sensitive nodeSelector keeps other Pods off the node." | It constrains only that Pod, not other workloads choosing the node. |
| "`PreferNoSchedule` guarantees Pods stay off the node." | It is a preference, not a hard constraint. |
| "`NoSchedule` kicks all old Pods off the node." | `NoSchedule` does not auto-evict existing Pods. |
| "`NoExecute` affects only newly created Pods." | `NoExecute` triggers taint-based eviction for running non-tolerating Pods. |
| "`tolerationSeconds` is the Pod's maximum lifetime." | It is the tolerance window for a matching `NoExecute` taint, not a Pod TTL. |
| "Omitting `effect` in a toleration is always safe." | It can match unintended effects, including `NoExecute`. |
| "`Exists` is identical to `Equal`." | `Exists` is broader and ignores values; wildcards match many taints. |
| "A Pod with the toleration is guaranteed to schedule." | It still needs sufficient CPU/memory, affinity, zone, storage, Ready node, and other taints. |
| "A sensitive node label proves trusted hardware." | Depends on who can edit labels, NodeRestriction, and provisioning evidence. |
| "All node labels are protected from kubelet modification." | NodeRestriction protects only specific labels/operations per policy; verify cluster config. |
| "NodeRestriction works without Node authorizer." | Node isolation relies on properly configured authorization and admission together. |
| "Taints stop Pods assigned directly via `nodeName`." | `nodeName` can bypass default scheduler and `NoSchedule`/`PreferNoSchedule` filtering. |
| "Taints control static Pods." | Static Pods are managed at node level by kubelet without the default scheduler. |
| "DaemonSets automatically tolerate every custom taint." | Only specific condition tolerations are auto-added; check custom taints explicitly. |
| "Required node affinity auto-evicts Pods when node labels change." | `IgnoredDuringExecution` does not evict purely on label changes. |
| "Pod anti-affinity is hard security isolation." | Depends on required/preferred, labels, and permissions; does not prevent host compromise. |
| "Topology spread guarantees compliance/data residency." | Places Pods by labels only; storage/region/IAM must be verified independently. |
| "Resource requests create tenant security isolation." | They aid scheduling/availability, not stopping kernel escapes/data theft. |
| "When the sensitive pool runs out of capacity, temporarily run on general." | Breaks trust boundaries; provision approved capacity or an equivalent DR pool. |
| "Autoscalers always spawn nodes with right taints/labels." | Depends on NodePool templates, discovery, cloud quotas, bootstrap, and providers. |
| "PDBs keep every Pod from ever being evicted." | PDBs do not protect against node failures, `NoExecute`, or outages. |
| "A tainted node is already free of general Pods." | Legacy Pods can still reside there; inventory and migrate. |
| "PodSecurity Restricted forces Pods onto sensitive nodes." | PSS checks privileges/Pod settings, not required node pools. |
| "Dedicated nodes protect against cluster-admin or compromised kubelets." | No; separate admin trust, host security, and sandboxes/clusters when required. |
| "Signed images are enough to secure a node." | Signatures/provenance differ from runtime privileges and secrets/host/data isolation. |
| "Removing and re-applying a taint carries no risk." | Other Pods can schedule onto the node in between and stay after re-tainting. |
| "`NoExecute` is a non-disruptive security test." | It can evict many Pods and break StatefulSet quorum. |
| "Inspecting only the Pod manifest suffices; checking actual nodes is optional." | Always verify `spec.nodeName`, trusted node identity, co-residents, and drift. |

## 49. Architecture, Configuration, and Verification Checklist

### Threat Model and Ownership

- [ ] Isolation goal clearly states tenants, data, cluster/pool, and adversaries.
- [ ] Distinguished placement, privilege, and failure isolation.
- [ ] Identified when node pools are insufficient and separate clusters/accounts/hardware are required.
- [ ] Assigned owners for Nodes, NodePool templates, trusted labels, taints, and admission.
- [ ] Cluster admins, kubelets, node IAM, and privileged agents evaluated as trusted actors.
- [ ] Criteria exist to verify node security baselines, OS/kernel/runtime profiles, and disk encryption.

### Trusted Node Metadata

- [ ] `NoSchedule` taints managed in the node provisioning source of truth.
- [ ] Trusted labels cannot be altered by untrusted kubelets/tenants.
- [ ] Node authorizer and NodeRestriction verified when using protected labels.
- [ ] Node IAM, node identities, and NodePool permissions follow least privilege.
- [ ] Node label/taint edits and node provisioning sources audited.
- [ ] Freshly scaled-out nodes inherit identical labels/taints/profiles/IAM.
- [ ] Labels or taint keys/values not treated as secrets.

### Workload Placement

- [ ] Sensitive Pods carry required `nodeAffinity`/`nodeSelector` targeting the trusted pool.
- [ ] Sensitive Pods carry narrow tolerations with exact key/value/effect.
- [ ] No unnecessary wildcard `Exists` tolerations.
- [ ] `PreferNoSchedule` never used as a hard security gate.
- [ ] General workloads barred from using sensitive tolerations/affinity.
- [ ] Admission/CI block unauthorized `nodeName` and scheduler bypasses.
- [ ] DaemonSets have proper node scope, tolerations, image trust, and host permissions.
- [ ] Init/sidecar/ephemeral/debug workloads reviewed on par with main apps.
- [ ] Topology spread and anti-affinity serve HA without being misrepresented as security auth.
- [ ] Namespace/workload identities and ServiceAccounts align with trust tier.

### Runtime and Data

- [ ] PSS Restricted or equivalent enforced for eligible app workloads.
- [ ] No unnecessary `privileged`, `hostPath`, `hostNetwork`, `hostPID`, or runtime sockets.
- [ ] Linux capabilities, seccomp, AppArmor/SELinux, and non-root verified.
- [ ] Node host OS/kernel/container runtime patched and audited.
- [ ] Secret mounts, PVC/CSI backends, local disks/caches, and metadata access reviewed.
- [ ] Workload identity and node IAM scoped strictly to needed resources.
- [ ] Image digests, signers, provenance, SBOMs, and vulnerability gates enforced separately.
- [ ] NetworkPolicy/egress and API/database authorization designed independently.
- [ ] Runtime telemetry detects unexpected co-location or node compromise.

### Availability and Operations

- [ ] Dedicated pool has sufficient nodes/zones/capacity buffer.
- [ ] Autoscaler/provider supports trusted taint/label topology.
- [ ] Scale-out, cold pulls, and node replacements tested.
- [ ] StatefulSets, PVC topology, PDBs, and rollbacks reviewed.
- [ ] `NoExecute` changes require approval and canary testing.
- [ ] `NoSchedule` never manually added/removed in production to cure Pending.
- [ ] Plan handles existing Pods when converting nodes to the sensitive tier.
- [ ] Sensitive workloads never auto-fall back to general pools when capacity runs out.
- [ ] DR pool matches security baseline with data in the right region.

### Testing and Response

- [ ] Tested missing toleration, missing affinity, wrong pool, wildcards, and wrong effects.
- [ ] Negative admission tests with untrusted SAs/namespaces executed in sandbox.
- [ ] `nodeName` bypass tested in policy simulator, never on production nodes.
- [ ] DaemonSet exemptions and custom scheduler governance tested.
- [ ] Node label mutation and `IgnoredDuringExecution` drift detection tested.
- [ ] Node `NotReady`/`Unreachable` and `tolerationSeconds` tested in lab environments.
- [ ] Real Pod UID → Node UID/instance ID verified post-rollout.
- [ ] Node patches, Pod bindings, and PodSpec updates audited with owners.
- [ ] Incident runbook covers preserving evidence, isolating, rotating credentials, and rebuilding nodes.
- [ ] Postmortems and continuous policy regression tests in place.

## 50. Node Isolation Review Record Template

```text
NODE-ISOLATION-REVIEW-ID:
Service and data classification:
Owner / approver:
Threat model and adversary:
Cluster / cloud account / region:
Tenant(s) allowed:
Dedicated node pool / NodePool template ID:
Node image / OS / kernel / container runtime:
Trusted label key/value:
Trusted label issuer and NodeRestriction proof:
Required node affinity / nodeSelector:
Taint key/value/effect:
Allowed exact toleration key/value/effect:
Forbidden wildcard/Exists tolerations:
Allowed namespaces / ServiceAccounts:
Admission policy ID/version:
nodeName / schedulerName / binding controls:
Node IAM and metadata protections:
PSS/PSA level and OS profile:
RuntimeClass / sandbox security:
CNI/CSI/DaemonSets and host mounts:
NetworkPolicy and workload identity:
Secrets/PVC/local disk/data residency assessment:
Approved image digest/signature/SBOM/scan:
Capacity per node/zone and autoscaler:
StatefulSet/PDB/topology spread plan:
Positive placement test:
Negative placement tests:
Direct-binding/bypass test (simulated):
Actual Pod UID / Node UID / NodePool identity:
Existing Pod co-resident inventory:
Node replacement / disaster recovery test:
Audit/logs and monitoring references:
Exception IDs with owner and expiry:
GO / HOLD / BLOCK / INCIDENT:
Rationale and follow-up:
```

### 50.1. Do Not Store Sensitive Data in the Record

Store metadata/references only — never copy Kubernetes Secret values, API tokens, cloud credentials, private keys, or full host memory/debug dumps. Keep sensitive findings in a dedicated repository with proper ACLs and retention.

### 50.2. GO/HOLD Criteria

- **GO:** trusted label/taint sources verified, Pod requirements enforced, admission deny paths pass testing, actual placement and cold-path/new-node readiness pass, no unreviewed critical co-residents.
- **HOLD:** missing node security baseline evidence, missing `nodeName`/DaemonSet tests, lingering wildcard tolerations, or flawed autoscaler templates.
- **BLOCK/INCIDENT:** unauthorized other-tenant Pod found on a sensitive node, suspected node identity compromise, or untrusted privileged agent; execute incident response rather than promoting deployment.

## 51. Self-Assessment Questions with Answers

**Q1.** Does `NoSchedule` evict already-running Pods?  
**Answer:** It does not auto-evict; it primarily blocks scheduling new non-tolerating Pods.

**Q2.** Is `PreferNoSchedule` hard security isolation?  
**Answer:** No. It is a preference that can be overridden by other scheduling factors.

**Q3.** How does `NoExecute` differ from `NoSchedule`?  
**Answer:** It also drives eviction of existing Pods lacking matching tolerations, in addition to blocking normal scheduling.

**Q4.** Does a sensitive toleration automatically force a Pod onto the sensitive pool?  
**Answer:** No; required node affinity or a `nodeSelector` is needed.

**Q5.** Does a `nodeSelector` stop other tenants' Pods from running on the same node?  
**Answer:** No; it constrains only the Pod declaring that selector.

**Q6.** What is dangerous about `Exists` compared to `Equal`?  
**Answer:** It can match any value of a key; broad key/effect wildcards collapse separation across multiple taints.

**Q7.** What happens when `effect` is omitted in a toleration?  
**Answer:** It can match every effect for that key/value, widening scope beyond initial intent.

**Q8.** Why isn't a `sensitive` label alone proof of a trusted node?  
**Answer:** You must verify who can edit node labels, node provisioning provenance, and NodeRestriction.

**Q9.** Why use Node authorizer/NodeRestriction?  
**Answer:** To restrict kubelets from altering protected node labels/operations in node isolation models.

**Q10.** Does `requiredDuringSchedulingIgnoredDuringExecution` evict a Pod if the node label changes?  
**Answer:** No, it does not auto-evict on label changes; monitor and remediate drift.

**Q11.** Does `spec.nodeName` bypass default scheduler taints?  
**Answer:** It can bypass `NoSchedule`/`PreferNoSchedule` filtering; `NoExecute` can still trigger eviction.

**Q12.** Do static Pods pass through the default scheduler?  
**Answer:** No; they are managed directly on the node by kubelet from node-level manifests.

**Q13.** Do DaemonSets automatically tolerate every custom taint?  
**Answer:** No; automatic tolerations apply to specific condition taints, while custom key/values depend on manifest and cluster behavior.

**Q14.** What should you do when a Pod stays Pending because required sensitive affinity has no remaining pool capacity?  
**Answer:** Provision approved sensitive capacity or an equivalent DR node; never strip required affinity to run on general nodes.

**Q15.** Do PDBs guarantee 100% outage immunity during `NoExecute`?  
**Answer:** No. PDBs do not govern every eviction, node failure, or capacity constraint.

**Q16.** Does `tolerationSeconds` mean the Pod lives only that many seconds?  
**Answer:** No; it bounds how long a matching `NoExecute` taint is tolerated, not general Pod TTL.

**Q17.** Does PSS Restricted automatically stop Pods from running on the wrong node pool?  
**Answer:** No; PSS governs Pod security settings, while placement needs dedicated affinity and admission rules.

**Q18.** Why must privileged DaemonSets on sensitive nodes be audited?  
**Answer:** They can hold host-level privileges and act as bridges between trust tiers.

**Q19.** What proves genuine placement isolation was achieved?  
**Answer:** Positive/negative admission tests, trusted Node identity/labels, accurate taints/affinity, actual Pod→Node mappings, absence of unapproved co-residents, and cold-path recovery tests.

**Q20.** When a node is compromised, are adding a taint and fixing the Pod enough?  
**Answer:** No; isolate, preserve evidence, rotate credentials, assess host data, and rebuild/reimage as needed.

## 52. Key Glossary

- **Node:** physical machine or VM running kubelet and workloads.
- **Node pool/node group:** set of nodes sharing provisioning workflows, configurations, or purpose.
- **Taint:** metadata on a Node repelling non-tolerating Pods from placement or triggering eviction depending on effect.
- **Toleration:** Pod condition accepting a taint; not a command assigning a node.
- **NoSchedule:** hard scheduling filter for new non-tolerating Pods.
- **PreferNoSchedule:** soft scheduling preference.
- **NoExecute:** taint that can evict existing non-tolerating Pods.
- **tolerationSeconds:** duration to tolerate a matching `NoExecute` taint.
- **nodeSelector:** constraint limiting a Pod to nodes with matching labels.
- **nodeAffinity:** constraint/scoring rule over node label expressions.
- **requiredDuringSchedulingIgnoredDuringExecution:** mandatory at scheduling time; does not auto-evict if labels change.
- **preferredDuringSchedulingIgnoredDuringExecution:** preference at scheduling time; not guaranteed.
- **Trusted node label:** label issued by a trusted actor/provisioning system and protected by policy.
- **Node authorizer:** Kubernetes authorization mechanism for Node/kubelet identities.
- **NodeRestriction:** admission plugin restricting certain kubelet operations/labels.
- **Admission policy:** checks PodSpec/actor requirements before accepting a resource.
- **nodeName:** Pod field assigning a node directly, bypassing default scheduler filtering.
- **schedulerName:** Pod field naming which scheduler handles unscheduled placement.
- **Static Pod:** Pod managed by kubelet from a node-local manifest.
- **DaemonSet:** controller running an agent across eligible nodes.
- **PodSecurity Standards:** standards for Pod privilege/hardening settings.
- **RuntimeClass:** configuration selecting a container runtime handler.
- **Pod anti-affinity:** rule avoiding or forbidding co-location based on Pod labels.
- **Topology spread:** distributing replicas across topology domains.
- **PodDisruptionBudget:** constraint aiding availability during certain voluntary evictions.
- **Cluster Autoscaler/Node provisioner:** automation adding/removing node capacity.
- **Cordon/Drain:** actions halting new scheduling and evicting Pods for maintenance.
- **CRI:** Container Runtime Interface.
- **Kubelet:** node agent managing Pods.
- **Node IAM:** node/instance permissions to call cloud/registry/storage services.
- **Blast radius:** scope of impact when a system or credential is compromised.
- **Placement drift:** divergence between actual Pod placement and expected policy/metadata.
- **Co-residency:** multiple workloads sharing the same node.
- **JIT/break-glass:** scoped, timeboxed emergency access procedure.
- **Defense in depth:** multiple independent security control layers.

## 53. Official Documentation and Technical References

Cross-reference documentation against your exact Kubernetes/CRI/cloud autoscaler versions:

- Kubernetes — Taints and Tolerations: https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/
- Kubernetes — Assigning Pods to Nodes: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Scheduling, Preemption and Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/
- Kubernetes — Pod Topology Spread Constraints: https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/
- Kubernetes — Assign Pods to Nodes using Node Affinity: https://kubernetes.io/docs/tasks/configure-pod-container/assign-pods-nodes-using-node-affinity/
- Kubernetes — Nodes: https://kubernetes.io/docs/concepts/architecture/nodes/
- Kubernetes — Node Status: https://kubernetes.io/docs/reference/node/node-status/
- Kubernetes — Node-pressure Eviction: https://kubernetes.io/docs/concepts/scheduling-eviction/node-pressure-eviction/
- Kubernetes — Node Authorization: https://kubernetes.io/docs/reference/access-authn-authz/node/
- Kubernetes — Admission Controllers / NodeRestriction: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Static Pods: https://kubernetes.io/docs/tasks/configure-pod-container/static-pod/
- Kubernetes — DaemonSet: https://kubernetes.io/docs/concepts/workloads/controllers/daemonset/
- Kubernetes — PodDisruptionBudget: https://kubernetes.io/docs/tasks/run-application/configure-pdb/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes Autoscaler project: https://github.com/kubernetes/autoscaler
- Karpenter documentation: https://karpenter.sh/docs/
- Kubernetes — NetworkPolicy: https://kubernetes.io/docs/concepts/services-networking/network-policies/

**Version warning:** Taints tied to node conditions, default `tolerationSeconds`, DaemonSet auto-tolerations, scheduler plugins, RuntimeClass scheduling, NodeRestriction protected label prefixes, and autoscaler/disruption behaviors can vary by cluster/version/provider. Before going to production, consult release-specific docs, admission configs, and node provisioning sources of truth, and test in a sandbox.

## 54. Summary: Dedicated Nodes Must Be Protected by Identity and Live Verification

Taints, tolerations, and node affinity form the foundation for placing workloads properly. Yet **the limits of scheduling** are among the most critical lessons for a DevSecOps operator: the scheduler primarily handles **Pod placement**, not protecting apps from malicious nodes, cluster admins, compromised DaemonSets, leaked Secrets, or direct node-binding API paths.

Eight principles to remember:

1. **Two halves of placement:** `NoSchedule` taints keep unsuitable Pods out; required affinity pulls sensitive Pods into the approved node pool.
2. **Tolerations do not authenticate tenants:** keys/values are not passwords; admission must decide who may use sensitive nodes.
3. **Trust only verified node metadata:** use trusted node labels protected by Node authorizer/NodeRestriction and verified provisioning workflows.
4. **Never confuse effects:** `PreferNoSchedule` is soft; `NoSchedule` does not evict existing Pods; `NoExecute` can disrupt running Pods.
5. **Close bypass paths:** `nodeName`, static Pods, custom schedulers, DaemonSets, RBAC/Pod binding, and node administrators require threat modeling.
6. **Maintain availability within boundaries:** autoscalers, approved DR pools, topology spread, capacity, and stateful recovery; never fall back to general when the sensitive pool lacks nodes.
7. **Enforce multiple layers:** PSS Restricted, runtime isolation, IAM, image signing/SBOMs, secrets, network/storage controls, and privileged agent governance.
8. **Measure actual placement:** audit Pod UID → Node UID/identity, co-residents, Node edits, admission decisions, and negative tests; handle drift via runbooks.

**Core message:** A dedicated node is not secure merely because it carries a taint. Security requires **authenticated nodes, authorized workloads, proper taints and affinity, controlled node-binding paths, hardened runtimes/nodes, and tested failure/recovery paths**. If an actor can add tolerations themselves, alter trusted labels, or bypass the scheduler, "isolation by scheduling" becomes merely an operational convention rather than a dependable trust boundary.
