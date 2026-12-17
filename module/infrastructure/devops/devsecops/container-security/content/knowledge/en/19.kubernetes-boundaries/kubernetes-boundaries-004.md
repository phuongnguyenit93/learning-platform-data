# Selecting Node Pools by Workload Trust Level

> **Chapter:** Kubernetes Boundaries  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** Even an image designed minimally, scanned for CVEs, accompanied by an SBOM, signed, and pinned by digest still needs a trustworthy runtime environment. On Kubernetes, Pods on the **same node typically share the kernel and many system components**. Therefore, deciding which node pool a workload is placed on is part of container security: reducing blast radius if a Pod is compromised, separating workloads of different trust levels, and controlling where sensitive data is processed.

## Learning Objectives

After this lesson, learners will be able to:

1. Build a classification of **workload trust** and **node assurance levels**, avoiding equating `prod` environment with trust level or using resource cost as the sole criterion.
2. Explain the limits of **node pools**, Linux namespaces/cgroups, Kubernetes Namespaces, and NetworkPolicy; identify when a **dedicated node or dedicated cluster** is needed instead of sharing nodes.
3. Configure **nodeSelector**, `nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution`, `taints`, and `tolerations` in their proper roles; distinguish **hard constraints** from soft preferences.
4. Protect labels used for trust-tier decisions via **Node authorizer + NodeRestriction admission**, RBAC, and admission policies; recognize that labels self-applied by workloads/operators are not inherently trustworthy.
5. Combine **node hardening, workload securityContext, Pod Security Admission, IAM, secrets, storage, network segmentation**, image signatures, and runtime monitoring into defense in depth.
6. Practice read-only scheduling audits, spin up a temporary `kind` cluster with two worker pools, and observe both **scheduled** and **scheduling-rejected** outcomes in a sandbox.
7. Operate node pools through autoscaling, upgrades, capacity constraints, node compromise, and incident response without automatically lowering isolation levels just to keep Pods Running.

**Safety scope:** Commands modifying nodes/taints/labels in the exercises are strictly for a `kind` cluster created by the learner. On enterprise clusters, use **read-only** commands only unless approved; never run `kubectl taint`/`label` on production nodes, `drain`, delete pools, or change admission rules “to test.”

## 1. Why Is the Node an Important Boundary in Container Security?

A Pod is not a completely independent virtual machine. Containers on a standard Linux Kubernetes node use the node OS kernel. Linux namespaces, cgroups, seccomp, AppArmor/SELinux, and user namespaces (when available and properly configured) limit what processes can see or do, yet the kernel, container runtime, CNI, and CSI software still form a **shared attack surface**.

If the same node hosts:

- Workloads processing signing keys, payment data, or PII;
- Public-facing workloads exposed to attack from the Internet;
- Pods from untrusted tenants or executing user-uploaded code;

then compromise of one workload can increase risk for other workloads, especially in the presence of kernel/runtime bugs, privileged permissions, hostPath, hostPID/hostNetwork, host devices, or access to kubelet.

~~~mermaid
flowchart TB
    U["Public traffic / untrusted code"] --> L["Node pool SHARED / LOW TRUST"]
    H["Payment, signing, PII services"] --> T["Node pool RESTRICTED / HIGH ASSURANCE"]
    subgraph N1["Shared pool nodes"]
      W["Front/test jobs"]
      K1["Kernel + runtime + kubelet"]
    end
    subgraph N2["Restricted pool nodes"]
      S["Sensitive-data workloads"]
      K2["Kernel + runtime + kubelet"]
    end
    L --> N1
    T --> N2
    W -. "not on same node" .-> S
    K1 -. "separate host surface" .-> K2
~~~

**Primary benefit of trust-tier node pools:** eliminates **co-residency** between workload classes that should not share a kernel, reduces the blast radius of certain node flaws, and establishes a basis for dedicated hardening, monitoring, network permissions, and storage controls.

**Do not overclaim:** Node pools can still reside in the same cluster and share the same control plane; compromise of strong RBAC, kubelet credentials, storage backends, CNI, CI/CD systems, or cloud IAM can still cross pool boundaries. For actively adversarial tenants or high separation requirements, evaluate **dedicated clusters, separate accounts/projects, or sandbox/microVM runtimes**, rather than treating a pool as an absolute security boundary.

## 2. Threat Model: What Can Go Wrong When a Pod Lands on the Wrong Node?

| Threat | Risk-Amplifying Condition | Consequence | Required Safeguard |
| --- | --- | --- | --- |
| Public-facing Pod on same node as secrets processing | Shared kernel/runtime, potential escape exploit | Lateral attack against sensitive workload | Dedicated node pool, least privilege, node hardening |
| Job running untrusted PR code on release node | Runner has build privileges, cache/credentials, or signing tokens | Supply-chain compromise | Separate pool for untrusted CI, separate signing identity |
| Pod self-declares `trust=high` | Pod/Node labels or tolerations unchecked by policy | Scheduled onto sensitive pool | Trusted labels, admission/RBAC, required nodeAffinity |
| Pod specifies `nodeName` directly | Bypasses standard scheduler | Scheduler constraints like `NoSchedule` are not evaluated as expected | Admission blocking `nodeName` by unauthorized actors, restrict create Pod |
| Kubelet/node compromised | Node credentials, container runtime, network/storage | Access to multiple Pods on node, risk of cluster impact | Minimal node IAM, runtime audit, rotate and rebuild node |
| Autoscaler out of restricted nodes | Team removes hard constraints so Pod can run | Sensitive workload falls onto shared pool | Fail closed, capacity/reservations, alerts |
| Privileged/hostPath Pod on trusted node | Shared host resources | Compromise of one Pod threatens multiple workloads | Pod Security Restricted for apps, narrow exceptions |
| `tier=high` label self-set by kubelet | Malicious node claims high trust | Sensitive workload scheduled onto unsuitable node | Node authorizer/NodeRestriction and node attestation |
| Separate node pools sharing cloud IAM permissions | Node instance role reads excessive secrets/storage | Boundary crossed via cloud API | Workload identity and minimal node role |
| Scheduler uses `preferred` instead of `required` | High-trust nodes exhausted | Pod automatically spills to lower pool | Hard affinity and post-scheduling verification |

**Key threat-modeling question:** Who are we protecting the **sensitive workload** from? If the adversary controls a regular Pod on the same node, separating nodes helps. If the adversary controls cluster-admin or the cloud account, separating node pools within the same cluster is usually **not enough**.

## 3. Classifying Workloads and Node Pool Assurance Levels

A reference grouping, **not a mandatory Kubernetes standard**:

| Tier | Example Workloads | Impact if Compromised | Placement Recommendation |
| --- | --- | --- | --- |
| **Sandbox/untrusted** | PR previews, runners executing unreviewed code, fuzzing, user-supplied jobs | Potentially actively malicious | Isolated pool/cluster; sandboxed runtime where appropriate |
| **Shared service** | Web frontends, standard APIs, workers without special secrets | Typical public-facing or lateral movement risk | Shared pool with baseline hardening, NetworkPolicy |
| **Restricted data** | PII, finance, compliance-regulated data | Severe data exposure or transaction tampering | Dedicated pool with scheduling and IAM controls |
| **Critical/privileged** | Signing services, secrets brokers, control-plane helpers, security tooling | Control over release pipeline or infrastructure privileges | Dedicated pool/cluster or system, evaluate stronger isolation |

**Workload** trust level and **node** assurance level are not the same property:

- Untrusted workloads may need a node pool with **fewer cloud permissions** yet **stronger isolation**, not poorly secured nodes.
- Critical workloads require nodes with stricter patching/hardening/attestation, monitoring, disk encryption, metadata/storage restrictions, and governance.
- A validly signed image **does not** make a workload trustworthy if the runtime executes untrusted code or holds powerful credentials.
- Sharing the `prod` attribute does not capture the difference between a public frontend and a sensitive signer or database.

### 3.1. Verifiable Placement Matrix

| Workload | Required Trust Tier | Allowed Pools | Disallowed Pools | Evidence |
| --- | --- | --- | --- | --- |
| Public API | `shared` | `shared` | `restricted` unless permitted | Node selector/affinity + absence of toleration |
| Financial API | `restricted` | `restricted` | `shared` | Hard affinity + taint/toleration + admission |
| PR runner | `untrusted` | `untrusted` | `shared/restricted` | Dedicated nodes/cluster, restricted IAM |
| Signing workload | `critical` | Approved critical pool/cluster | All other pools | Cluster/pool identity, KMS IAM, audit |

Do not design trust tiers solely by pool name. **Each tier must have a set of operational invariants**: owner, OS/container runtime, admission, metadata/IAM, network egress, CSI, and anomaly detection capability.

## 4. Controlling Pod Placement: nodeSelector, Affinity, and Scheduling Profiles

### 4.1. `nodeSelector`: Simple Hard Constraint

~~~yaml
spec:
  nodeSelector:
    workload.example.com/trust-tier: restricted
~~~

This is a **PodSpec snippet**, not a manifest that can be applied standalone. The scheduler only considers nodes whose labels match every key/value pair in `nodeSelector` (barring bypasses or special configurations). This field **does not prove the label is trustworthy**, nor does it stop other Pods from requesting the same node.

### 4.2. Required Node Affinity: Mandatory Constraint

~~~yaml
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: workload.example.com/trust-tier
                operator: In
                values:
                  - restricted
~~~

Different `nodeSelectorTerms` are combined with **OR**; `matchExpressions` within the **same** term are combined with **AND**. Therefore, do not add a “fallback shared” term if the goal is to run exclusively on restricted nodes. If `nodeSelector` and `required nodeAffinity` are both used, both must be satisfied.

### 4.3. Preferred Node Affinity: Soft Hint, Insufficient for a Trust Boundary

~~~yaml
spec:
  affinity:
    nodeAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          preference:
            matchExpressions:
              - key: workload.example.com/trust-tier
                operator: In
                values: [restricted]
~~~

`preferred` only boosts the score of matching nodes; when no restricted node is available, the scheduler may pick another node that satisfies remaining constraints. **Never use preferred as the sole security control.**

### 4.4. What Does “IgnoredDuringExecution” Mean?

The scheduler checks requirements at scheduling time. If **later** node labels change or the node no longer satisfies nodeAffinity, running Pods are **not automatically evicted merely because affinity became invalid**, per `IgnoredDuringExecution` semantics. Continuous assurance requires:

- Auditing node labels/trust state and checking `Pod → Node` periodically.
- An approved cordon/drain/recreate workflow when a pool loses trust.
- Admission, node lifecycle, and workload controllers handling downgraded nodes.

Taints and certain node conditions can trigger eviction via separate mechanisms; do not equate arbitrary label changes with `NoExecute`.

## 5. Taints and Tolerations: Protecting Pools from Unauthorized Pods

### 5.1. Role

A **taint** lives on a Node: e.g., `dedicated=restricted:NoSchedule`. It tells the scheduler that Pods **without a matching toleration** will not be newly scheduled onto that node. A **toleration** lives on a Pod: it allows the Pod to tolerate the corresponding taint, **without forcing** it to run on the tainted node.

~~~mermaid
flowchart LR
    P["Sensitive Pod"] --> AF{"Node affinity<br/>restricted?"}
    AF -->|No| D["Do not select node"]
    AF -->|Yes| T{"Tolerates<br/>dedicated=restricted?"}
    T -->|No| D
    T -->|Yes| R["Eligible restricted nodes<br/>+ check resources / constraints"]
~~~

**Two complementary locks:**

- **Hard affinity/selector**: *Sensitive Pods only go to the right pool.*
- **`NoSchedule` taint**: *Regular Pods do not accidentally land on the sensitive pool.*

A toleration alone is **eligibility for consideration**, not an identity authorized by Kubernetes. If a user can create a Pod and add a toleration themselves, they can ask the scheduler to consider the restricted pool unless RBAC/admission blocks it.

### 5.2. Three Common Effects

| Effect | Meaning | Note |
| --- | --- | --- |
| `NoSchedule` | Scheduler will not place **new** Pods without a matching toleration | Does not evict already-running Pods |
| `PreferNoSchedule` | Scheduler tries to avoid, but may still schedule | Unsuitable as a hard trust boundary |
| `NoExecute` | Blocks new scheduling and can **evict running Pods** lacking toleration | Toleration `tolerationSeconds` affects grace duration; disruption risk |

Running `kubectl taint` on production nodes can leave many Pods pending or evicted. The lab below taints only nodes in a freshly created `kind` cluster.

### 5.3. Example of Two-Sided Hard Placement

~~~yaml
spec:
  nodeSelector:
    workload.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
~~~

When both selector and toleration are present, the workload **does not automatically spill onto shared nodes** if the restricted pool runs out of capacity. That is the desired **fail-closed** behavior for sensitive data; handle node shortages by scaling the approved pool or using an equivalent DR solution rather than removing `nodeSelector` to let the Pod run temporarily.

### 5.4. Bypasses and Misconceptions to Include in the Threat Model

- **`spec.nodeName`** sets a node name directly and can bypass the standard scheduler. `NoSchedule` is a scheduler constraint, not a kubelet authentication layer. Tenant admission should restrict setting `nodeName`.
- **Custom schedulers** or privileged actors may implement different scheduling behavior; evaluate Pod `binding` permissions to Nodes and related policies.
- **Self-declared tolerations** do not prove a Pod is authorized for a pool; admission governance is required.
- **System DaemonSets** and cluster/platform agents may appear across every pool due to broad tolerations; include these base components in the threat model.
- **`NoExecute`** can evict Pods lacking a toleration, but it does not replace admission, host policies, or node compromise response.

## 6. Protecting Node Labels Used for Trust Decisions

### 6.1. Ordinary Labels vs. Protected Labels

If the scheduler trusts `workload.example.com/trust-tier=restricted` yet kubelet on a lower-trust node can self-apply that label, a compromised node could **masquerade as a restricted node**.

Kubernetes supports the **Node authorizer** combined with the **NodeRestriction admission plugin** to prevent kubelets from modifying labels under protected prefixes, for example:

~~~yaml
spec:
  nodeSelector:
    example.com.node-restriction.kubernetes.io/trust-tier: restricted
~~~

This is an example of a **qualified label key** using the `node-restriction.kubernetes.io/` segment per Kubernetes documentation. When NodeRestriction and the Node authorizer are enabled and configured properly, kubelet cannot set or modify labels within the protected scope; labels are assigned by an authorized management component after verifying the node.

**Limitations:**

- You must verify the actual control-plane configuration and labeling policy, rather than assuming any key containing “node-restriction” is automatically safe.
- Cluster-admins or principals permitted to modify Node labels by policy can still change them; these must be audited and restricted.
- Protected labels only authenticate **the source of the label within admission limits**; they do not prove firmware, OS, kernel, and container runtime have not been compromised.
- Provider-managed node pools may supply pool/instance-class labels; do not automatically assume every provider label falls under NodeRestriction protection.

### 6.2. Trusted Labeling Workflow

1. Verify the node was provisioned from a standardized OS image in the right node pool/account/subnet, patched, with proper kubelet/runtime configuration and IAM.
2. Only an approved pipeline, control plane, or administrator assigns the protected trust-tier label.
3. Monitor node label creation/modification/deletion, node registration, certificate rotation, and Kubelet API anomalies.
4. When a node is no longer trusted, cordon/evict/replace per incident playbook and **review Pods previously scheduled onto it**.

### 6.3. Production Design Example (Not an Apply Command)

~~~text
Trusted node label:
  example.com.node-restriction.kubernetes.io/trust-tier=restricted

Trusted node taint:
  dedicated=restricted:NoSchedule

Sensitive Pod requirements:
  required nodeAffinity -> protected trust-tier=restricted
  toleration            -> dedicated=restricted:NoSchedule
  admission             -> deny unauthorized toleration/affinity/nodeName
  runtime               -> non-root, no privilege escalation, no hostPath

Independent verification:
  Pod.status/spec.nodeName -> Node labels/taints -> node inventory
~~~

In the **kind lab**, we use `lab.example.com/trust-tier` to learn scheduling. That label is **not a NodeRestriction-protected label**; do not copy this name into production and report “trusted enforcement.”

## 7. Admission, RBAC, and Placement Verification Policies

### 7.1. Taints/Labels Are Scheduling Signals, Not a Complete Authorization Policy

A developer authorized to create Pods in their namespace can usually populate `nodeSelector`, `affinity`, and `tolerations` themselves. If untrusted tenant workloads are allowed to request high-trust labels and add tolerations, **the scheduler does not know why that tenant should not be permitted**.

A complete boundary requires combining:

- **RBAC:** who may create/modify Pods, controller templates, Jobs, DaemonSets, Nodes, labels, taints, Pod bindings, runtime classes, and policies?
- **Admission:** which workloads are permitted to select restricted nodes, hold the `dedicated=restricted` toleration, and specify `nodeName`? Does the policy evaluate service account, namespace, owner, artifact, and approval path?
- **Node inventory:** labels/node attestation are issued by a trusted administrative source, never self-asserted.
- **Runtime:** node OS/kernel, kubelet, plugins, and Pod privileges are locked down appropriately.
- **Cloud IAM:** node identity, workload identity, and access to storage/secrets are separated by trust zone.

### 7.2. Policy for Restricted Workloads

The following pseudo-policy states the objective; **it is not CEL/Kyverno/Gatekeeper YAML to apply verbatim**:

~~~text
IF workload is classified "restricted":
  REQUIRE trusted protected node-affinity tier = restricted
  REQUIRE exact toleration dedicated=restricted:NoSchedule
  REQUIRE image pinned by digest and verified by release policy
  REQUIRE runAsNonRoot, seccomp RuntimeDefault, no privilege escalation
  DENY privileged, hostPID, hostIPC, hostNetwork, unapproved hostPath
  DENY direct nodeName and unapproved schedulerName

IF workload is not explicitly approved for restricted tier:
  DENY protected node-affinity tier = restricted
  DENY dedicated=restricted tolerations
  DENY nodeName targeting restricted nodes

IF policy cannot evaluate critical trust constraints:
  REJECT production admission (fail closed)
~~~

If the organization uses Pod Security Admission, Kubernetes's Restricted/Baseline policies **do not automatically check** business-specific trust tiers, nodeAffinity, tolerations, or NodeRestriction labels. Separate admission rules are needed to enforce those constraints. Restrict permissions to edit Deployment/Job/CronJob templates as well as creating Pods directly to avoid uninspected paths.

### 7.3. Which Permissions Can Break the Boundary?

| Principal | Permissions to Restrict | Risk if Overly Broad |
| --- | --- | --- |
| App developer | `create pods`, editing Pod templates, tolerations, and `nodeName` | Place Pods directly into the restricted pool |
| Node operator | `patch/update nodes`, modifying labels/taints | Alter node trust classification |
| Platform controller | Pod `binding`, schedulerName, DaemonSet | Bypass standard scheduler assumptions |
| Admission admin | Modify/disable policies, exclusions | Open a path for unqualified Pods |
| Cluster admin | Cluster-wide permissions | Can cross any trust pool within the same control plane |
| Cloud/CSI admin | Instance profiles, disks/snapshots, KMS keys, storage mounts | Access data across pool boundaries |

For high-privilege admins, apply approvals, break-glass procedures, MFA, and independent auditing. **Cluster separation** may be necessary if the threat model cannot tolerate the same admin group or control plane managing two trust domains.

### 7.4. Admission Does Not Replace Runtime Auditing

Admission inspects objects when created or modified via the API within the policy engine's capabilities. Node labels or attestation status can change after a Pod is placed; already-running Pods are not automatically evicted by `nodeAffinity`. Therefore, periodically audit **the mapping of Pods → assigned nodes → node labels/status** and maintain a playbook for handling non-compliant nodes.

## 8. Hardening Layers That Determine Whether a Node Pool Is Actually Trustworthy

A pool named `restricted` running an outdated host OS, an overly open kubelet, or an unvetted privileged DaemonSet **does not deliver the intended assurance**.

### 8.1. Protecting the Node and Container Runtime

- Manage standardized **node OS images**, update kernels and container runtimes, and patch CVEs based on exposure; replace nodes from trusted images rather than making long-lived manual edits.
- Enable secure boot/measured boot/attestation where supported by infrastructure and required by the threat model. Assign `trusted` labels only with valid evidence, never trusting self-declared labels.
- Restrict SSH/interactive admin access to nodes; enable centralized logging, runtime detection/EDR, and immutable/ephemeral node lifecycles where appropriate.
- Protect the kubelet API and credentials; do not grant node tokens or cloud instance roles broader than needed.
- Inspect CNI, CSI, container runtime sockets, kube-proxy/eBPF agents, and daemons holding host privileges.
- Enable appropriate kernel mechanisms: `RuntimeDefault` seccomp for Pods, AppArmor/SELinux if supported, cgroups, and user namespaces where appropriate; evaluate performance and compatibility impact.

### 8.2. Reducing Pod Privileges on the Restricted Pool

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  seccompProfile:
    type: RuntimeDefault
containers:
  - name: api
    securityContext:
      readOnlyRootFilesystem: true
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
~~~

This **illustrates field placement in a PodSpec**, not a complete manifest. Check init containers, sidecars, and ephemeral containers. Do not use host network, host PID/IPC, privileged mode, or hostPath for normal applications. If an agent truly requires broad permissions, consider a dedicated infrastructure pool or tightly scoped namespaces/permissions rather than granting host-privileged DaemonSets across all tiers.

### 8.3. Secrets and Cloud Metadata

Choosing a restricted pool does not automatically restrict cloud APIs:

- **Node instance profiles/managed identities** should only have permissions required for bootstrap/kubelet and actual node resources; avoid node roles with read access to all secrets or data buckets.
- Use **workload identity** (service accounts mapped to IAM roles scoped by namespace/identity) when supported; do not share a single static cloud credential across an entire pool.
- Restrict access to the cloud metadata endpoint using provider mechanisms (e.g., IMDSv2/hop-limit); do not assume a standard NetworkPolicy blocks every host-local route.
- Secrets/projected tokens, encryption at rest, key rotation, KMS, registry credentials, and CSI mounts must align with the same trust domain.

### 8.4. Storage, Network, and Investigation

- **PVC/CSI:** ensure restricted data volumes can only be attached/mounted by approved workloads, with encryption and backup/restore controls. A node pool label does not protect data if the storage backend has shared permissions.
- **NetworkPolicy:** isolate ingress and egress for namespaces/Pods; prevent unnecessary lateral movement while understanding `hostNetwork`/node traffic and NAT/CNI limitations.
- **Signing/SBOM:** images for restricted workloads require digests, signatures/attestations, and scan gates; a signature proves the artifact was verified, not that the target node is safe.
- **Runtime monitoring:** observe process/network/file activity, kubelet, CNI/CSI, and API audit logs; when a node is compromised, assume every co-resident Pod is potentially affected.

### 8.5. When to Use a Sandboxed Runtime or Dedicated Cluster

Solutions like **gVisor** or **Kata Containers** (when supported by infrastructure and version) can add a boundary between the workload and the host kernel via different sandboxing mechanisms. They still require evaluating attack surface, syscall/I/O compatibility, performance, and Kubernetes `RuntimeClass` integration; it is not “just add `runtimeClass` and all risk disappears.”

For **adversarial tenants**, workloads executing untrusted code, or compliance requiring admin/control-plane separation, a separate cluster/account/project may be more appropriate than a dedicated pool inside the same cluster. Justify the choice through a threat model, not operational cost alone.

## 9. Operational Pool Selection: Capacity, Availability, and Upgrades

### 9.1. When the Restricted Pool Runs Out of Resources

If a workload declares hard node affinity and the restricted pool has no remaining capacity, Pods can enter `Pending` with `FailedScheduling` events (e.g., taint not tolerated, selector mismatch, insufficient CPU/memory, or topology constraints).

**Do not** fix this by:

- Switching from `required` to `preferred`;
- Removing `nodeSelector`, deleting the restricted taint, or adding a shared fallback;
- Adding an unbounded `operator: Exists` toleration just so scheduling succeeds.

**Proper handling:** inspect scheduler events, resource requests/limits, capacity, and node state; scale out the restricted pool **at the same assurance level**, check autoscaler/provider quotas, or execute an approved load-shedding/DR plan. Keeping a Pod `Pending` rather than downgrading its trust tier is **fail-closed** behavior, though it requires appropriate SLOs and recovery planning.

### 9.2. Autoscaling and Pool Provenance

Node pool autoscaling is not just adding node count. Every new node must receive the **exact**:

1. Approved OS image, node configuration, and hardening;
2. Appropriate cloud IAM, network subnet/security group, disk encryption, and CSI/CNI;
3. Trust labels applied by a trusted controller and taints protecting the pool;
4. Kubelet/bootstrap credentials, auditing, and monitoring;
5. Enforcement preventing untrusted workloads from co-residing under admission policy.

With Cluster Autoscaler, Karpenter, or managed node pool services, provisioner templates/NodePools must align with Pod constraints; **provisioner mechanics differ**, so verify documentation and running versions. If a node bootstraps without its taint, a race window can allow inappropriate Pods to schedule; verify taints/labels are applied before the node becomes Ready for workloads.

### 9.3. Upgrades, Evictions, and Availability

- Maintain appropriate minimum node counts for replicas, failure domains, and assurance needs; avoid a single-node critical pool while assuming HA.
- Use `PodDisruptionBudget`, readiness probes, and topology spread/anti-affinity for **availability**, without confusing them for trust boundaries.
- Only drain/replace restricted nodes under a change or incident plan; account for daemon workloads and local storage.
- Re-verify taint labels, admission, runtime, and node permissions when upgrading Kubernetes/container runtime/CNI/CSI.
- Remember workloads using `requiredDuringSchedulingIgnoredDuringExecution` will not automatically leave a node whose label changed; orchestrate remediations explicitly.

### 9.4. What Role Does Topology Spread Play?

Spreading replicas across nodes/zones reduces the impact of losing a single node. However, `topologySpreadConstraints` **does not replace** trust-tier `nodeAffinity`. `whenUnsatisfiable: ScheduleAnyway` is only a soft hint, while `DoNotSchedule` is an availability constraint; both must be paired with hard pool placement. If the restricted pool spans only one zone, overly strict spread rules can leave Pods `Pending`.

## 10. Example Deployment for a Restricted Workload

The following sample illustrates **policy intent** and cannot be deployed verbatim without replacing the image digest, namespace, resource sizing, labels, and environment-specific settings:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: finance
  labels:
    app: billing-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      automountServiceAccountToken: false
      nodeSelector:
        example.com.node-restriction.kubernetes.io/trust-tier: restricted
      tolerations:
        - key: dedicated
          operator: Equal
          value: restricted
          effect: NoSchedule
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/finance/billing-api@sha256:<APPROVED_DIGEST>
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            readOnlyRootFilesystem: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
          volumeMounts:
            - name: work
              mountPath: /tmp
      volumes:
        - name: work
          emptyDir:
            medium: Memory
            sizeLimit: 32Mi
~~~

**Meaning of each layer:**

- **Placement:** protected label forces the restricted pool; toleration permits the scheduler to clear the restricted taint.
- **SecurityContext:** lowers Linux privileges, read-only rootfs; writable `/tmp` is a bounded memory-backed volume.
- **Artifact:** pinned by digest, must be scanned, signed, and verified before deployment; if multi-platform, verify index/leaf digests accordingly.
- **Credentials:** disables automatic service account token mounting because the demo workload does not need the Kubernetes API; in real systems, grant accounts/identities only when required.

**Omitted here but mandatory to evaluate in production:** NetworkPolicy, Pod Security Admission/exceptions, KMS/IAM, TLS, workload identity, readiness/liveness probes, PDB, topology spread, logging, and runtime detection. Do not copy `namespace: finance` or placeholder digests onto real clusters.

### 10.1. Should nodeSelector and Taint/Toleration Be Used Together?

**Yes, for trust-tier separation:** `nodeSelector`/required affinity forces *sensitive workloads to the right place*; taints prevent *unqualified workloads from entering that place*. Admission controls **who can declare these fields**. This is not redundant duplication; it is two-sided enforcement.

### 10.2. Why Not Just Label the Namespace?

A namespace named `finance` does not tell the scheduler to choose restricted nodes. Namespace labels are useful for admission and RBAC, but actual placement still requires `nodeSelector`/affinity or an equivalent enforced scheduler/provisioner mechanism with evidence. Kubernetes NetworkPolicy also primarily governs traffic, not Node scheduling.

## 11. Lab A — Read-Only Node Pool Audit

**Objective:** distinguish the claim “the Pod is in the restricted pool” from evidence showing **which node the Pod is assigned to, what labels/taints that node carries, and whether the workload uses hard scheduling or only preferred**. This lab does not modify nodes or Pods.

**Prerequisites:** `kubectl` permitted to read Pods/Nodes in an **authorized** namespace/cluster. If lacking cluster-scope permission to read Nodes, request an exported report from the platform team; do not request admin privileges just for the lesson.

### Step 1. Check Cluster Context Before Any Operation

~~~bash
kubectl config current-context
kubectl auth can-i list nodes
kubectl auth can-i list pods --all-namespaces
~~~

Proceed only on an authorized cluster. With limited permissions, replace `-A` with `-n` for your assigned namespace and document unobserved scope to avoid overstating conclusions.

### Step 2. Inventory Node Labels and Taints

~~~bash
kubectl get nodes --show-labels
kubectl get nodes -o wide

# Print fields relevant to placement checks; does not modify Nodes.
kubectl get nodes -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.providerID // "-"),
      (.metadata.labels["workload.example.com/trust-tier"] // "-"),
      (.metadata.labels["example.com.node-restriction.kubernetes.io/trust-tier"] // "-"),
      ([.spec.taints[]? | (.key + "=" + (.value // "") + ":" + .effect)] | join(",")),
      ([.status.conditions[]? | select(.type == "Ready") | .status] | first // "-")
    ] | @tsv
  '
~~~

**How to read:** this table shows **self-reported** Node state. Do not conclude a protected label is truly enforced by NodeRestriction without checking control-plane configuration and the label's issuer. Avoid publicly sharing `providerID`/node identities/internal labels if sensitive.

### Step 3. Cross-Check Pods, nodeName, and Placement Constraints

~~~bash
NS="security-sandbox"

kubectl get pods -n "$NS" -o wide

kubectl get pods -n "$NS" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.spec.nodeName // "UNSCHEDULED"),
      (.metadata.labels.app // "-"),
      ((.spec.nodeSelector // {}) | tostring),
      ((.spec.affinity.nodeAffinity.requiredDuringSchedulingIgnoredDuringExecution // {}) | tostring),
      ([.spec.tolerations[]? | (.key // "") + ":" + (.effect // "")] | join(","))
    ] | @tsv
  '
~~~

**Expected:** for sensitive Pods in `Running` state, verify `spec.nodeName` and that the corresponding Node has the required hard labels/toleration; if lacking permission to read Nodes, conclude **node tier unverified**. If a Pod is `Pending`, inspect `FailedScheduling` events before modifying policy.

### Step 4. Inspect a Specific Pod and Scheduling Events

~~~bash
NS="security-sandbox"
POD="example-sensitive-pod"

# Replace POD with an actual name you are authorized to view:
kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

NODE="$(kubectl get pod -n "$NS" "$POD" \
  -o jsonpath='{.spec.nodeName}')"
if [ -n "$NODE" ]; then
  kubectl get node "$NODE" --show-labels
  kubectl describe node "$NODE"
else
  echo "Pod not yet scheduled; check Events"
fi
~~~

**Verification success criteria:** you can trace *node name → platform-issued trusted labels → taint → Pod hard constraints → reason the Pod qualifies*. If only `preferred` or a toleration is present, **do not** count that as proof of restricted placement.

## 12. Lab B — Building Two Node Pools on a Temporary `kind` Cluster

**Objective:** learn scheduler semantics **without modifying real cluster Nodes**:

- Worker 1 is labeled `restricted` and tainted `dedicated=restricted:NoSchedule`.
- Worker 2 is labeled `shared` with no dedicated taint.
- Pod `sensitive` requires restricted **and holds** the toleration, so the scheduler places it on worker 1.
- Pod `web` requires shared, so it lands on worker 2.
- Pod `unauthorized` requires restricted **without** the toleration, so it must remain `Pending`.

**Prerequisites:** Docker or a container engine supported by `kind`, `kind`, `kubectl`, Bash/WSL/Linux/macOS shell, and ability to pull Kubernetes node images and `busybox:1.36`. Local machine needs resources for one control-plane node and two worker containers. This only simulates **pools via labels/taints**, not independent infrastructure node groups, and does not provide NodeRestriction-protected trust.

### Step 1. Create a Three-Node Cluster Configuration

~~~bash
set -euo pipefail
LAB_NAME="trust-pools-lab"
CTX="kind-$LAB_NAME"

# Never overwrite a cluster with the same name even if it is someone else's test cluster.
if kind get clusters | grep -Fxq "$LAB_NAME"; then
  echo "STOP: cluster $LAB_NAME already exists; use a different name" >&2
  exit 1
fi

mkdir -p "$HOME/node-trust-lab"
cd "$HOME/node-trust-lab"

cat > kind.yaml <<'YAML'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
  - role: control-plane
  - role: worker
  - role: worker
YAML

kind create cluster --name "$LAB_NAME" --config kind.yaml
kubectl --context "$CTX" get nodes -o wide
~~~

**Expected:** the test cluster has Nodes `trust-pools-lab-control-plane`, `trust-pools-lab-worker`, and `trust-pools-lab-worker2`. If Node names differ by version/runtime, **check the list** before running label/taint commands; never copy production node names.

**Safety:** `kind create cluster` may change your kubeconfig current context. All following Kubernetes commands explicitly use **`--context "$CTX"`** to avoid touching another cluster by mistake. Do not run these operations if `kubectl --context "$CTX" get nodes` does not show the exact cluster you just created.

### Step 2. Label and Taint **Only the kind Workers**

~~~bash
CTX="kind-trust-pools-lab"
HIGH_NODE="trust-pools-lab-worker"
SHARED_NODE="trust-pools-lab-worker2"

# Verify both nodes belong to the exact local cluster.
kubectl --context "$CTX" get node "$HIGH_NODE" "$SHARED_NODE"

# Label lab.example.com/trust-tier is NOT a protected security label.
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier=restricted

kubectl --context "$CTX" label node "$SHARED_NODE" \
  lab.example.com/trust-tier=shared

kubectl --context "$CTX" taint node "$HIGH_NODE" \
  dedicated=restricted:NoSchedule

kubectl --context "$CTX" get nodes -L lab.example.com/trust-tier
kubectl --context "$CTX" describe node "$HIGH_NODE"
~~~

**Expected:** the restricted node has label `trust-tier=restricted` and taint `dedicated=restricted:NoSchedule`. The shared node has label `trust-tier=shared`. We do not place the restricted label on the control plane.

**This is not a production security policy:** the learner is using an admin account in a temporary cluster to modify labels/taints. Production requires **Node authorizer/NodeRestriction, protected labels, admission**, and independent label-source verification.

### Step 3. Create the Lab Namespace and Three Simple Pods

~~~bash
cat > workloads.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: trust-lab
  labels:
    owner: trust-pools-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: sensitive
  namespace: trust-lab
  labels:
    app: sensitive
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: web
  namespace: trust-lab
  labels:
    app: web
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: shared
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: unauthorized
  namespace: trust-lab
  labels:
    app: unauthorized
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  # INTENTIONALLY omits toleration dedicated=restricted:NoSchedule.
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

CTX="kind-trust-pools-lab"
kubectl --context "$CTX" apply --dry-run=client -f workloads.yaml
kubectl --context "$CTX" apply -f workloads.yaml

kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/sensitive --timeout=180s
kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/web --timeout=180s
~~~

**Expected:** `sensitive` and `web` Pods become Ready; `unauthorized` remains Pending. The Pending Pod here is the **intended result**, not a bug to fix by adding a toleration. If `sensitive` is not Ready due to image pull/network/capacity issues, read Events before concluding the policy took effect.

### Step 4. Verify Placement Results and Rejection Reason

~~~bash
CTX="kind-trust-pools-lab"
kubectl --context "$CTX" -n trust-lab get pods -o wide

kubectl --context "$CTX" -n trust-lab get pods -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.status.phase // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      ((.spec.nodeSelector // {}) | tostring),
      ([.spec.tolerations[]? |
        (.key // "") + ":" + (.effect // "")] | join(","))
    ] | @tsv
  '

kubectl --context "$CTX" -n trust-lab describe pod unauthorized
~~~

**Explanation:**

- `sensitive` requires the restricted node label **and** tolerates the taint, so it lands on the restricted worker.
- `web` requires the shared label; it needs no restricted toleration, so it lands on the shared worker.
- `unauthorized` **has `nodeSelector: restricted` but lacks the toleration**, so the scheduler cannot pick the restricted worker. Events typically show `FailedScheduling` due to an untolerated taint.

If all three Pods remain Pending because nodes are NotReady or images fail to pull, the lab **has not proven** taint or affinity behavior. Verify both the passing paths and the matching failure reason. If `unauthorized` gets scheduled, check whether another restricted Node lacks the taint, check label configuration, `schedulerName`, or bypass mechanisms.

### Step 5. Negative Test Under the Exact Blocking Condition

~~~bash
CTX="kind-trust-pools-lab"

# Read-only status check, not a command forcing Pending.
UNAUTH_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod unauthorized -o jsonpath='{.spec.nodeName}')"

if [ -n "$UNAUTH_NODE" ]; then
  echo "FAIL: unauthorized was scheduled onto $UNAUTH_NODE" >&2
  exit 1
fi

echo "PASS: unauthorized is not bound to any node"

SENSITIVE_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod sensitive -o jsonpath='{.spec.nodeName}')"
WEB_NODE="$(kubectl --context "$CTX" -n trust-lab \
  get pod web -o jsonpath='{.spec.nodeName}')"

test "$SENSITIVE_NODE" = "trust-pools-lab-worker" || {
  echo "FAIL: sensitive is not on the restricted worker" >&2
  exit 1
}
test "$WEB_NODE" = "trust-pools-lab-worker2" || {
  echo "FAIL: web is not on the shared worker" >&2
  exit 1
}

echo "PASS: sensitive restricted; web shared; unauthorized Pending"
~~~

**Do not equate Pending with a security PASS if Events show image pull errors, insufficient CPU, or Pod admission rejection:** cross-check `describe pod unauthorized` and the state of the other two Pods. **Do not** use `nodeName` to “force” the unauthorized Pod onto the restricted node, as that intentionally bypasses the scheduler and defeats the lab.

### Step 6. Clean Up the Lab Cluster Only

~~~bash
# Only delete the kind cluster created in Step 1.
# Never delete any other cluster or Node.
kind delete cluster --name trust-pools-lab
~~~

If you want to run Lab C, **do not run Step 6 yet**. Proceed to the next section, then delete the cluster after finishing. Do not use `kubectl delete nodes` to clean up this exercise: kind Nodes are removed together with the cluster via `kind delete cluster`.

## 13. Lab C — Observing Label Changes After Scheduling

**Objective:** prove firsthand that `requiredDuringSchedulingIgnoredDuringExecution` and hard placement constraints are evaluated only at scheduling time: **a running Pod does not automatically leave a node simply because its placement label is removed**. Then prove that new Pods can no longer schedule when no matching node exists.

**Requirements:** Lab B's `kind` cluster is still running, `sensitive`/`web` Pods are Ready, and `unauthorized` is Pending; the learner only modifies **a Node label inside kind**. Never run these commands against cloud or production nodes.

### Step 1. Confirm the Exact Cluster and Initial State

~~~bash
CTX="kind-trust-pools-lab"
HIGH_NODE="trust-pools-lab-worker"

kubectl --context "$CTX" get node "$HIGH_NODE" \
  -L lab.example.com/trust-tier
kubectl --context "$CTX" -n trust-lab get pods -o wide
~~~

If the context does not exist or the node name differs, **stop** and do not test on another node. Ensure `sensitive` is already on the restricted worker before removing the label.

### Step 2. Remove the Restricted Label from **Only the Local kind Node**

~~~bash
# REMOVE LABEL ONLY ON THE LOCAL kind NODE.
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier-

kubectl --context "$CTX" get node "$HIGH_NODE" \
  -L lab.example.com/trust-tier
kubectl --context "$CTX" -n trust-lab get pod sensitive -o wide
~~~

**Expected:** the `sensitive` Pod stays on its previous worker and continues Running, because changing the label **does not automatically evict already-running Pods** under `IgnoredDuringExecution` semantics. This is a risk if one assumes changing a label is enough to move sensitive workloads off an untrusted node.

### Step 3. Create a New Pod Requiring the Restricted Tier

~~~bash
cat > new-sensitive.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: sensitive-new
  namespace: trust-lab
spec:
  automountServiceAccountToken: false
  nodeSelector:
    lab.example.com/trust-tier: restricted
  tolerations:
    - key: dedicated
      operator: Equal
      value: restricted
      effect: NoSchedule
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
YAML

kubectl --context "$CTX" apply -f new-sensitive.yaml
kubectl --context "$CTX" -n trust-lab get pod sensitive-new -o wide
kubectl --context "$CTX" -n trust-lab describe pod sensitive-new
~~~

**Expected:** `sensitive-new` remains Pending because **no node still carries the restricted label**, even though the Pod holds the matching toleration. This illustrates why “a toleration does not pull Pods onto a tainted node by itself.”

### Step 4. Restore the kind Label So New Pods Can Schedule Again

~~~bash
kubectl --context "$CTX" label node "$HIGH_NODE" \
  lab.example.com/trust-tier=restricted

kubectl --context "$CTX" -n trust-lab wait \
  --for=condition=Ready pod/sensitive-new --timeout=180s

kubectl --context "$CTX" -n trust-lab get pods -o wide
~~~

**Expected:** `sensitive-new` is subsequently scheduled onto the restricted worker. If image pull or resource errors occur, inspect Events; do not open placement to shared just to make the test pass.

**Security note:** on a real production node found to be untrustworthy, **never** restore a trusted label just to keep Pods running. The kind scenario solely demonstrates scheduler semantics. A real incident requires verifying/quarantining/rebuilding the node per playbook.

### Step 5. Clean Up the Entire Exercise

~~~bash
# ONLY operate on the kind cluster you created yourself.
kind delete cluster --name trust-pools-lab
~~~

To verify cleanup afterward, you can run `kind get clusters`; do not delete other clusters. The `kind.yaml`/`workloads.yaml`/`new-sensitive.yaml` files in the lab directory contain only dummy data and can be kept for study or removed after verifying the path.

### Summary of the Three Labs

| Lab | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| **A: read-only audit** | Which node a Pod is assigned to and what the node/policy declare | Whether the node label was truly assigned by a trusted source |
| **B: taint + selector** | Qualifying Pods schedule; missing toleration stays Pending | That a node pool is a boundary against cluster-admin/node compromise |
| **C: post-scheduling label change** | Running Pods do not auto-evict; new Pods are blocked without the label | That production can remediate compromised nodes with labels alone |

## 14. Architectural Decisions to Lock Down Before Using Node Pools as Boundaries

### 14.1. Separate Pool or Separate Cluster?

| Criterion | Shared Pool, Same Cluster | Dedicated Pool, Same Cluster | Separate Cluster / Account |
| --- | --- | --- | --- |
| Node co-residency | Multiple Pod types on same host | Can avoid co-residency across tiers | No shared nodes/cluster by design |
| Kubernetes control plane | Shared | Shared | Control plane and admin scope can be separated |
| Tenant authorization | Requires very strict RBAC/admission | Still requires RBAC/admission and protected labels | Still needs IAM/RBAC, but blast radius can be smaller |
| CNI/CSI and base services | Likely shared | May still share DaemonSets/backends | Can be isolated, though external infra may still be shared |
| Cost/complexity | Often lower | Moderate | Often higher with increased operations |
| Suitable scenario | Apps within same trust domain | Different data/privilege sensitivity within an acceptable shared admin domain | Adversarial tenants or explicit trust/control-plane separation |

Choose the design based on **the adversary and protection goals**, not budget alone. If an untrusted tenant can run Pods with hostPath/privileged, or reach cluster-admin or kubelet credentials, node pool labels alone cannot guarantee strong isolation.

### 14.2. How Sandboxed Runtimes Differ

In some environments, **RuntimeClass** can select a sandboxed runtime on supported nodes to shrink the shared-kernel surface. However, RuntimeClass does not automatically replace:

- Node pool/cluster provenance and admin permissions;
- Secrets/workload identity/egress controls;
- Admission controlling which workloads may select which runtime;
- Verification of syscall, device, network, and volume compatibility;
- Runtime patching and host compromise response.

Example:

~~~yaml
spec:
  runtimeClassName: sandboxed
  nodeSelector:
    workload.example.com/trust-tier: untrusted
~~~

This is only a PodSpec snippet: `sandboxed` must be a real RuntimeClass with a configured handler, node placement, and compatible runtime. An arbitrary RuntimeClass name does not deploy a sandbox or microVM by itself.

### 14.3. Sensible Strategy for CI Runners

CI builds executing unreviewed code should generally be treated as **untrusted input**. Do not place these runners on the same nodes as release-signing pipelines, registry admins, or secret-management services.

A better model:

1. **Untrusted build pool/cluster:** short-lived workers, no production signing rights, restricted token scopes, and tightly scoped egress.
2. **Trusted release pool/cluster:** accepts built/scanned artifact digests, verifies provenance and approvals; uses a separate signing identity.
3. **Node/registry isolation:** isolate poisonable caches, Docker sockets, volumes, and identities; do not share writable build caches across trust tiers without an integrity policy.

Node pools only contribute to separation. Release security still depends on image digests/signatures, CI identities, IAM, and artifact promotion gates.

### 14.4. Management Paths and Cross-Pool DaemonSets

Inventory privileged components present on both shared and restricted nodes:

- CNI node agents, CSI node plugins, kube-proxy/eBPF agents;
- Logging, monitoring, and security agents;
- Node-local DNS, host-networked services, and cloud metadata access;
- Automation holding `kubectl exec`/`attach`, Pod/Node patch, or Secret read permissions.

If a DaemonSet with host mounts and powerful service account/daemon credentials runs on every node, compromise of that agent or its image can cross workload partitions. Evaluate image signing/scanning, RBAC, admission exceptions, node access, token rotation, and logging for these daemons as critical infrastructure.

## 15. Continuous Verification After Workloads Are Running

### 15.1. Comparing Manifests with nodeSelector Is Not Enough

A manifest with a clean hard `nodeAffinity` does not prove proper runtime placement. Verify:

1. Does the active Deployment/Job/Pod template use **required** nodeSelector/affinity rather than `preferred`?
2. Which `spec.nodeName` is the running Pod on, and does that Node carry the platform-issued protected label?
3. Is the Node still compliant with OS/runtime/patch/attestation and pool lifecycle standards?
4. Are taints applied, and are there wildcard tolerations or policies widening eligibility?
5. Could scheduler events or `nodeName`/`schedulerName` overrides violate assumptions?
6. After node recycling/autoscaling, is the Pod on a new node that still meets all requirements?

### 15.2. Commands to Verify a Sensitive Workload (Read-Only)

~~~bash
NS="finance"
APP="billing-api"

kubectl get deployment -n "$NS" "$APP" -o yaml
kubectl get pods -n "$NS" -l app="$APP" -o wide

# Inspect each Pod's node; do not trust node names blindly.
kubectl get pods -n "$NS" -l app="$APP" -o json |
  jq -r '
    .items[] |
    [
      .metadata.name,
      (.status.phase // "-"),
      (.spec.nodeName // "UNSCHEDULED"),
      ((.spec.nodeSelector // {}) | tostring)
    ] | @tsv
  '

# Only for a confirmed Node name within your authorized scope:
NODE="APPROVED_NODE_NAME"
kubectl get node "$NODE" -o json |
  jq -r '
    {
      name: .metadata.name,
      protectedTier:
        (.metadata.labels[
          "example.com.node-restriction.kubernetes.io/trust-tier"
        ] // "MISSING"),
      taints: (.spec.taints // []),
      ready: ([.status.conditions[]?
        | select(.type=="Ready") | .status] | first // "-")
    }
  '
~~~

**Valid conclusion:** if the Node label matches but NodeRestriction, label issuer, and provisioning policy have not been verified, report **“placement observed compliant by labels; trust provenance unverified.”** Do not treat `kubectl get node` alone as sufficient certification of isolation.

### 15.3. Watching for Drift Over Time

| Signal | Possible Meaning | Response |
| --- | --- | --- |
| Restricted Pod has `nodeName` on a shared node | Scheduler bypassed, labels changed, policy broken | Investigate immediately; preserve evidence; limit blast radius |
| Pod has wildcard toleration `operator: Exists` | Can enter multiple tainted pools | Review admission and approved workload allowlist |
| Node loses protected label while Pod runs | Trust state changed without evicting Pod | Quarantine/replace per playbook, check Pod co-residency |
| Rising Pending/FailedScheduling | Pool out of capacity, taint/selector conflict | Autoscale within same tier, adjust policy under control |
| New node lacks taint during bootstrap | Scheduling window into wrong domain | Check provisioner template, block premature Node Ready |
| Cloud IAM/node credentials change suddenly | Potential cross-pool escalation via API | Audit IAM, rotate credentials, inspect privileges |
| Privileged DaemonSet appears on restricted node | Host attack surface increased | Verify owner, image signature, scope, exceptions |
| Unexpected network traffic across tiers | Lateral movement or incomplete NetworkPolicy | Check CNI logs, app auth, incident triage |

### 15.4. SLOs and Policy Exceptions

Measure the **percentage of sensitive Pods running on verified nodes**, node patch/replacement lead time, count of Pods Pending due to capacity, percentage of nodes passing bootstrap policy, and number and expiry of exceptions. If a placement exception must be approved during an incident, document the owner, reason, scope, expiration, compensating controls, and plan to return to the original trust tier.

Avoid “permanent exceptions” such as dropping hard constraints because an autoscaler was slow once. That turns a trust pool into a performance preference rather than a security control.

## 16. Incident Response When a Node Pool or Node Is Suspected Untrustworthy

**Scenario A:** anomalous kubelet/node credentials are detected on a worker in the restricted pool.

1. **Triage:** identify the Node, pool, currently and previously co-resident Pods, image digests, service accounts, host mounts, secrets, PV/CSI mounts, and suspected compromise timeframe.
2. **Preserve evidence:** API audit logs, kubelet/container runtime/CNI/CSI logs, node telemetry, events, and origin of Node labels/taints; follow forensics requirements and avoid deleting evidence prematurely.
3. **Prevent new Pods:** `cordon` or isolate the node per SRE/Security playbook after assessing impact; this is a **disruptive production action**, never run casually like a lab.
4. **Assess co-residency and lateral movement:** review service account tokens, cloud IAM, credentials, registry access, storage attachments, network flows, and privileged node agents.
5. **Contain compromised access:** rotate/revoke kubelet/node/cloud credentials and affected workload secrets, restrict egress, and detach storage backends if needed.
6. **Recover:** prefer **reprovisioning the node from a trusted OS image/pool template**, verifying attestation/hardening, then rescheduling workloads from scanned/signed digests; never simply re-apply `trust-tier=restricted` onto a suspected compromised node.
7. **Verify:** confirm admission blocks unauthorized workloads, protected labels, taints, IAM, CNI/CSI, PodSecurity, and positive/negative placement tests pass.
8. **Close incident:** document scope, data/key disposition, root cause, provisioning/monitoring fixes, and operational lessons.

**Scenario B:** during an upgrade, a restricted node's label changes and an old Pod keeps running there. That is not the scheduler “misbehaving”: `IgnoredDuringExecution` does not auto-evict. You need trust-drift monitoring and safe relocation/replacement mechanisms rather than assuming label updates suffice.

**Scenario C:** the cluster lacks restricted nodes and a team adds a shared fallback under SLA pressure. Lowering isolation must be treated as a **security exception/incident**, not a minor `values.yaml` tweak. Choose among delaying the workload, failing over to an equivalent DR pool, or an approved service-level trade-off—never silently relax isolation.

## 17. Pre-Approval Checklist for Trust-Tier Node Pools

| Area | Verification Question | Passing Evidence |
| --- | --- | --- |
| Threat model | Which co-residency/adversary risks does the pool prevent? | Risk analysis and owner |
| Placement | Do sensitive workloads enforce `nodeSelector`/`required nodeAffinity`? | YAML templates and runtime Pod→Node |
| Taints | Does the restricted pool enforce `NoSchedule` or equivalent policy? | Node taints and negative scheduling test |
| Tolerations | Who can set the restricted toleration? Are wildcards allowed? | Admission/RBAC and audit |
| Protected labels | Are Node authorizer/NodeRestriction configured and verified? | Control-plane config + label provenance |
| Scheduler bypass | Are `nodeName`/`schedulerName`/Pod binding restricted? | Admission tests/role review |
| Hard vs. soft | Is there any shared fallback or `preferred` used as sole control? | Negative manifests and policy review |
| Workload hardening | Non-root, no privilege escalation, seccomp, capabilities, host limits? | Pod Security/admission and runtime checks |
| Node assurance | OS image, kernel/runtime patching, bootstrap, attestation as required? | Node lifecycle/verification records |
| Node IAM | Are cloud instance roles, metadata, and workload identity separated by tier? | IAM policy, audit, negative access tests |
| Network | Are ingress/egress NetworkPolicies enforced and cross-tier paths tested? | CNI flow tests, network matrix |
| Storage | Are CSI/PVC, host mounts, secrets, and keys permission-isolated? | Storage/IAM review, mount inventory |
| DaemonSets | Do privileged agents run across every pool? | DaemonSet inventory, signed images |
| Supply chain | Are image digests scanned, with SBOM and signatures? | Release attestation + admission evidence |
| Capacity | Does the autoscaler provision matching trust-profile nodes without fallback? | Node bootstrap tests, Pending alerts |
| Availability | Are PDBs, per-zone/node capacity, and upgrade plans in place? | SLO/HA tests, maintenance plan |
| Monitoring | Are node label drift and misplaced Pods alerted? | SIEM/dashboard/owner, drills |
| Incident | Are quarantine, rotation, rebuild, and co-residency playbooks ready? | Tabletop/drill records and owners |

**Lesson completion criteria:** able to distinguish node pools, clusters, and runtime sandboxes; configure hard placement + appropriate taints; prove an unauthorized workload stays unscheduled; explain NodeRestriction labels and `IgnoredDuringExecution`; and verify Pod→Node, IAM, and node provenance before declaring a workload isolated.

## 18. Self-Assessment Questions

**Q1.** Why can two Pods in different Kubernetes namespaces on the same node still pose a co-residency risk?

**Q2.** A Pod only specifies the toleration `dedicated=restricted:NoSchedule`. Is it forced to run on a restricted node?

**Q3.** If only a restricted `nodeSelector` exists without a taint on the pool, can Pods from another tenant request the same pool?

**Q4.** When restricted nodes are exhausted, does `preferredDuringSchedulingIgnoredDuringExecution` prevent a workload from landing on a shared pool?

**Q5.** Does `requiredDuringSchedulingIgnoredDuringExecution` automatically evict a Pod if the node's label changes after scheduling?

**Q6.** A Pod declares `spec.nodeName` directly. Why is a `NoSchedule` taint alone insufficient?

**Q7.** What do NodeRestriction and the Node authorizer protect? Does a protected label prove the OS is uncompromised?

**Q8.** A node pool is named `restricted`, yet its instance profile can read every secret in the account. What risk remains?

**Q9.** Can Pod Security Admission `restricted` serve as the sole policy governing pool selection?

**Q10.** Why inspect actual Pod↔Node runtime state rather than reading Deployment manifests alone?

**Q11.** For CI running unreviewed PR code, should it share a node pool with release-signing jobs?

**Q12.** The `unauthorized` Pod in Lab B is Pending. What conditions must be confirmed before calling this a security PASS?

**Q13.** When the autoscaler lacks capacity in the restricted pool, what action preserves fail-closed behavior?

**Q14.** Why might separating node pools still be insufficient against adversarial tenants or cluster-admin compromise?

**Q15.** Do gVisor/Kata sandbox runtimes automatically replace node IAM, Secrets, and network policies?

**Q16.** When a node is suspected compromised, is re-applying the `trust-tier=restricted` label enough to restore trust?

### Suggested Answers

1. Because Pods on the same node can share the kernel, runtime, kubelet/CNI/CSI, and host attack surface; a Kubernetes Namespace is not a hypervisor.
2. **No.** A toleration only permits clearing a taint; it does not force node placement—hard affinity/selector is required.
3. **Yes, possibly.** If an actor can set the selector and the pool has no admission/taint barrier, they can target it; taint + admission/RBAC are needed.
4. **No.** Preferred is a soft preference; the workload can schedule onto other nodes meeting remaining requirements.
5. **No.** `IgnoredDuringExecution` does not auto-evict when a node label stops matching.
6. Because `nodeName` can bypass the scheduler; `NoSchedule` mainly applies during scheduling, so admission must block unauthorized bypasses.
7. They prevent kubelet from modifying labels under protected prefixes when properly configured; they **do not** prove the node OS/runtime is trustworthy.
8. An attacker on the node may gain access to cloud APIs/credentials across pool boundaries; minimal node IAM, workload identity, and metadata protection are needed.
9. **No.** Pod Security enforces Pod hardening attributes, not trust-tier `nodeAffinity`/taint authorization.
10. Because labels, node capacity, custom schedulers, `nodeName`, and post-scheduling state can diverge; verify the actual node and trust provenance.
11. **No.** Separate untrusted build pools/clusters from release signing authority, avoiding shared kernels, caches, and secrets.
12. Confirm other cluster Pods are Ready, Events show taint-related `FailedScheduling`, Node labels/taints are accurate, and the cause is not image pull, networking, or Pod crash.
13. Keep hard placement, expand verified restricted pool capacity or fail over to an approved DR equivalent; accept controlled Pending state.
14. Because pools may still share the control plane, admin RBAC, IAM, CSI/CNI, and cluster-level agents; high-privilege adversaries can cross them.
15. **No.** Sandboxing is an extra layer; IAM, secrets, networking, patching, and admission are still essential.
16. **No.** Quarantine, investigate, revoke/rotate credentials, and rebuild/reprovision the node from a trusted source and re-verify.

## 19. References

- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): `nodeSelector`, node affinity, hard/soft scheduling, and `IgnoredDuringExecution` semantics.
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/): `NoSchedule`, `PreferNoSchedule`, `NoExecute`, tolerations, and eviction.
- [Kubernetes — Node authorization](https://kubernetes.io/docs/reference/access-authn-authz/node/): Node authorizer, NodeRestriction, and protected node labels.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Restricted/Baseline, host namespaces, capabilities, and privilege.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn per namespace.
- [Kubernetes — Multi-tenancy](https://kubernetes.io/docs/concepts/security/multi-tenancy/): tenant isolation, node/cluster trust, and limits of sharing a control plane.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): selecting a container runtime and compatible scheduling configuration.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): availability and replica distribution.
- [Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): restricting permissions on Pods, Nodes, and policy resources.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): network segmentation between Pods/namespaces.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): storage impact and data access permissions.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): creating and deleting temporary Kubernetes clusters for practice.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): PodDisruptionBudget and availability during node maintenance.

**Core takeaway:** A trust-tier node pool is a **workload placement decision to reduce co-residency and blast radius**, not an absolute security wall. For sensitive workloads, combine **hard node affinity/selector on protected labels + matching taint/toleration + admission/RBAC**, then verify **which node each Pod is actually on and what evidence establishes that node's trust**. Pair this with node hardening, IAM, networking, storage, secrets, image signing, and runtime monitoring; when a pool cannot satisfy requirements, **fail closed and restore capacity in the proper tier** rather than dropping workloads onto a lower tier.
