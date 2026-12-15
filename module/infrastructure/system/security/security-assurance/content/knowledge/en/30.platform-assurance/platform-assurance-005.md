# Runtime Isolation: Isolating Workloads at Execution Time and Verifying with Evidence

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **runtime isolation** is, which trust boundaries must be protected while an application runs, and why isolation is part of **platform assurance**.
2. Distinguish isolation via processes, Linux namespaces, cgroups, capabilities, seccomp, Mandatory Access Control (MAC), containers, sandboxes, and virtual machines.
3. Design isolation policies matched to a workload's threat model, particularly on multi-team or multi-tenant Kubernetes platforms.
4. Construct verification checks, including denied-behavior tests, to prove the intended configuration is genuinely enforced.
5. Connect **security claim → control → test → evidence → owner → validity period** into an assurance record suitable for review and audit.

## 1. Runtime Isolation in Security Assurance

**Runtime isolation** is the set of boundaries and control mechanisms that limit what an executing workload can **see, access, modify, and consume**, even when the workload has bugs or is compromised. A workload may be a process, container, Pod, virtual machine, serverless function, or user-supplied code.

The central question is not merely “does the application run in a container?”, but rather:

> If an attacker takes control of this process, how far can they go, what data can they reach, which workloads can they impact, and does the platform hold evidence proving those limits are enforced?

Within the **SECURITY_SECURITY_ASSURANCE** module, runtime isolation connects security objectives and risk analysis to security controls, testing, auditing, and finding remediation. A statement like “workload A is isolated from workload B” holds assurance value only when **boundaries**, **protected objects**, **enforcement mechanisms**, **tests**, and **timestamped evidence** are specified.

### 1.1. Properties to Protect

| Property | Runtime Isolation Goal | Failure Example |
|---|---|---|
| **Confidentiality** | Processes read only authorized data, secrets, and system info. | Container A reads tenant B's token or volume. |
| **Integrity** | Workloads cannot unlawfully alter code, config, memory, or resources of other workloads or the host. | Compromised Pod writes to node filesystem via `hostPath`. |
| **Availability** | Faults or overload from one workload do not exhaust shared resources beyond acceptable limits. | A process spawns excessive child processes, starving the node of PIDs. |
| **Accountability** | Behavior, config changes, and exceptions have owners and are logged sufficiently for investigation. | Workload runs privileged with no approval history or change events. |

No single mechanism guarantees all properties simultaneously. For example, **cgroups** primarily allocate/limit resources; cgroups alone do not create a data confidentiality boundary. **NetworkPolicy** restricts supported network traffic but does not protect shared mounted files.

### 1.2. Assurance Scope

Distinguish three types of questions:

- **Design:** Which resources does the architecture permit a workload to access? Do boundaries match the trust level of the code and data?
- **Configuration:** Do deployments, images, runtimes, kernels, network policies, permissions, and admission policies realize the design?
- **Effective operation:** In a running workload, are unauthorized actions actually blocked? Does the platform detect drift and preserve limits across changes or failures?

A “correct” YAML file is **configuration evidence**, not complete proof of **isolation effectiveness**.

## 2. Starting from Trust Boundaries and Threat Models

Before choosing containers or VMs, answer:

1. **Protected assets:** customer data, secrets, host OS, control plane, neighboring workloads, CPU/RAM/I/O capacity, or internal networks?
2. **Potential threat actors:** third-party code, end users, partners, operations staff, other tenants, or a compromised application process?
3. **Shared intersections:** same process, same Pod, same kernel, same node, same cluster, same cloud account, or same network?
4. **Capabilities to block:** reading files, calling control-plane APIs, opening network connections, invoking dangerous syscalls, escalating privileges, exhausting resources, or escaping the execution environment?
5. **Trust assumptions:** which kernel, hypervisor, and management components are still trusted? Who can modify those limiting configurations?

For example, a data-analytics service executing user-uploaded Python code requires stronger isolation than an internal API running only signed, tested code. For untrusted code, sharing a kernel across tenants is a risky architectural decision even if each tenant runs in a separate container.

### 2.1. Boundary Example

~~~mermaid
flowchart LR
    Client["Users"] --> Gateway["API Gateway"]
    Gateway --> App["Application workload"]
    App --> Data["Authorized data store"]
    Other["Other workloads"] --> Policy["Network and identity policies"]
    Policy --> App
    App --> Runtime["Container runtime / Kernel"]
    Runtime --> Host["Node / Physical resources"]
    Control["Control plane"] --> Policy
~~~

Every arrow in the diagram represents a relationship requiring access evaluation, not an implicit allowance. Clearly define boundaries between **workload and workload**, **workload and host**, **data plane and control plane**, and **tenant and tenant**.

### 2.2. Describing an “Isolation Contract”

An isolation contract should follow a structured form:

- **Subject:** which workload, service identity, namespace/tenant.
- **Resources:** file paths, volumes, APIs, endpoints, nodes, CPU/RAM/PIDs, or secrets to protect.
- **Permitted rights:** only essential operations under the principle of least privilege.
- **Forbidden rights:** specific rights translated into negative tests.
- **Assumptions and exceptions:** e.g., runtime shares node kernel, CNI enforces NetworkPolicy, DNS service required, temporary writable directory needed.
- **Ownership and evidence:** who owns the policy, who tests it, which logs are collected, and when retesting is required.

Vague claims like “the workload is secure” cannot be verified. Specific statements can be verified: “the invoice-processing service container has no host privileges, receives no unnecessary service-account token, and cannot connect directly to another tenant's database within the test scenario scope.”

## 3. Isolation Layers and Real-World Limits

### 3.1. Mechanisms on Linux

| Mechanism | Primary Control | Limits to Remember |
|---|---|---|
| **Process isolation, UID/GID, and file permissions** | Separates process address spaces and enforces user/group access rights. | Misconfigured permissions or privileged processes can bypass expectations. |
| **Namespaces** (PID, mount, network, IPC, UTS, user, cgroup, time) | Provides separate system views for PIDs, mounts, networking, users, etc. | Still shares the kernel; some namespaces are shared by design; namespaces do not replace authorization. |
| **cgroups** | Limits and allocates CPU, memory, PIDs, I/O depending on config/platform. | Primarily protects resource availability; does not block secret reads or syscalls. |
| **Linux capabilities** | Splits traditional root privileges into granular units. | Keeping unneeded capabilities increases compromise impact; dropping capabilities does not eliminate every attack path. |
| **seccomp** | Filters process syscalls using kernel policy. | Blocks only syscalls covered by the policy; defaults depend on the container runtime. |
| **SELinux/AppArmor** (MAC) | Enforces mandatory policies on objects/actions even when UID/GID permits them. | Effectiveness depends on kernel, profile, enforcement mode, and node configuration. |
| **User namespaces/rootless** | Maps UID/GIDs to reduce process privileges relative to the host. | Not equivalent to a hypervisor; does not by itself protect all network resources or secrets. |
| **Read-only root filesystem and mount policy** | Restricts writes to root filesystem and limits mounted storage. | Mounted volumes may still be writable; mounts and secrets must be evaluated separately. |
| **Network namespace, firewall, NetworkPolicy** | Constrains network communication and interface/flow visibility. | Depends on network config, CNI, system traffic, and exceptions; does not replace IAM. |

**Standard containers** combine several of these mechanisms yet still **share the host kernel**. A process may be root inside a container without automatically being root on the host, yet risk depends on user namespaces, capabilities, mounts, and the actual runtime. Therefore, running in a container must not be treated as sufficient isolation proof for untrusted code.

### 3.2. Containers, Sandboxes, and VMs

| Execution Form | Primary Boundary | Suitable Use Cases | What to Evaluate in Assurance |
|---|---|---|---|
| **Kernel-sharing container** | Namespaces, permissions, LSM, seccomp, and runtime policies on one kernel. | Internal apps with controlled code, standard service partitioning. | Privileged settings, host mounts, syscalls, kernel patching, trust level of co-located workloads. |
| **Sandboxed container with intermediary layer** | An added syscall-interception or isolation layer per runtime, e.g., gVisor. | High-risk workloads needing an extra boundary. | Scope of mediated syscalls, app compatibility, performance, actual config, and trust assumptions. |
| **VM/microVM** | Guest kernel isolated by a hypervisor. | Untrusted code, stronger tenant boundaries, reducing host kernel sharing. | Hypervisor isolation, virtual devices, admin paths, patching, network/storage rights; escape risks still exist. |
| **Dedicated node/cluster** | Architectural separation of infrastructure and control plane. | High risk or operational partitioning requirements. | Whether control plane, IAM, networking, secrets, storage locations, and admin rights are truly separated. |

Design conclusions must rest on **whether code is trusted, data sensitivity, and consequences if a boundary is breached**. Sandboxes/VMs typically raise isolation strength but do not exempt vulnerability management, IAM, or monitoring.

### 3.3. Pod Boundaries in Kubernetes

In Kubernetes, containers in the **same Pod** typically share a **network namespace**, IP address, and network ports; they may also share volumes configured on the Pod. Do not use two containers inside the same Pod as an independent tenant boundary.

Pods on the same node normally share the node kernel under standard container runtimes. Separating via Kubernetes namespaces is a mechanism for resource grouping and RBAC/policy scoping; **Kubernetes namespaces alone do not create VM-grade security boundaries**.

Even a well-configured container can be compromised by:

- A privileged container on the same node, sensitive `hostPath`, or container runtime socket mounted into another workload.
- An overly broad ServiceAccount, e.g., reading secrets across namespaces or creating privileged Pods.
- Network policies lacking egress restrictions or enforced differently than assumed by the CNI.
- Vulnerabilities in the kernel/container runtime/hypervisor, node accounts, logging systems, and administrative paths.

## 4. Common Paths That Break Isolation

| Risk Path | Example | Controls to Assess | Signals / Evidence |
|---|---|---|---|
| **Privilege expansion to host** | Container runs privileged, keeps broad capabilities, sets `hostPID`, or mounts system dirs. | Block privileged and host namespaces, drop extra capabilities, restrict `hostPath`, admission policy. | Current PodSpec, admission results, runtime metadata, mount/namespace checks. |
| **Lateral movement across workloads** | Compromised app calls unnecessary internal endpoints directly. | NetworkPolicy/segmentation, target service identity and authorization. | Active policies, allowed/denied connection tests, service access audits. |
| **Secret leakage** | Unneeded service-account token or secret mounted inside container. | Disable auto-mount, least-privilege grants, secret lifecycle governance. | Manifests, service-account RBAC, mount checks, and access audits. |
| **Unauthorized system state modification** | Workload writes to root filesystem, `hostPath`, or another tenant's volume. | Read-only rootfs, mount allowlists, file permissions, MAC. | Mount state, controlled unauthorized-write tests, volume records. |
| **Resource exhaustion** | Fork bomb, memory spike, excessive temporary writes. | CPU/memory/PID/I/O limits where supported, quotas, and monitoring. | Runtime resource limits, metrics, OOM/eviction events, load tests. |
| **Kernel/runtime boundary bypass** | System component flaw enabling container escape. | Kernel/runtime patching, syscall reduction, sandbox/VM for low-trust workloads, behavioral detection. | Version inventory, patch schedules, vulnerability assessments, runtime alerts. |
| **Drift between intent and runtime** | Manifest was hardened yet running workload comes from an older template. | Policy-as-code, admission enforcement, drift detection, runtime evidence collection. | Desired-state commit and observed-state snapshot with deployment identifiers. |

For every row, the assurance team must define **verifiable failure modes**, rather than merely checking off a control as “enabled.”

## 5. Designing a Least-Privilege Configuration

Consider internal service **risk-api** in namespace **platform-prod**: the application only needs to receive HTTP on port 8080 from a gateway in the same namespace, resolve DNS, and write temporary files under **/tmp**. It needs no Kubernetes API access, no root privileges, and no host interaction.

An illustrative Deployment:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: risk-api
  namespace: platform-prod
spec:
  replicas: 2
  selector:
    matchLabels:
      app: risk-api
  template:
    metadata:
      labels:
        app: risk-api
    spec:
      automountServiceAccountToken: false
      hostNetwork: false
      hostPID: false
      hostIPC: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/risk-api:1.4.2
          ports:
            - containerPort: 8080
          securityContext:
            runAsUser: 10001
            runAsGroup: 10001
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
              ephemeral-storage: "256Mi"
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 64Mi
~~~

These attributes express **configuration intent**:

- **runAsNonRoot** and UID/GID constrain process identity; compatibility must align with image and volume permissions.
- **allowPrivilegeEscalation: false** restricts processes from gaining new privileges via paths governed by `no_new_privs`; it is not a guarantee that every escalation vulnerability is impossible.
- **capabilities.drop: ["ALL"]** strips default Linux capabilities in the container; if a workload needs a capability, justification and exception scope are required.
- **seccompProfile: RuntimeDefault** requests the runtime's default seccomp profile. Profile contents vary by runtime and version; verify on the node.
- **readOnlyRootFilesystem** blocks writes to the container root filesystem; **/tmp** is an intentional exception still requiring permission and usage controls.
- **automountServiceAccountToken: false** reduces automatic token exposure; a token could still appear if an application or component explicitly mounts/provides one.
- **resources.limits** help bound resource consumption, though CPU/memory/ephemeral-storage limits are not an absolute security boundary against all DoS forms.

Images, versions, configs, secret read rights, other volumes, ingress, and node versions must be governed separately. In real deployments, **pin images by verified digest** to prevent content changes under the same tag; registry/image names in this example are synthetic.

### 5.1. Network Policy for the Workload

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: risk-api-isolation
  namespace: platform-prod
spec:
  podSelector:
    matchLabels:
      app: risk-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: edge-gateway
      ports:
        - protocol: TCP
          port: 8080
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

This NetworkPolicy selects Pods labeled **app: risk-api**. It allows ingress from gateway Pods in the same namespace to TCP 8080 and DNS egress using illustrative labels. Because both **Ingress** and **Egress** are selected, other connections within policy enforcement scope are denied unless **another NetworkPolicy also permits** them: Kubernetes policies combine **additively for allow permissions**.

Mandatory checks before applying this example to a real system:

1. **The CNI must support and enforce NetworkPolicy**; merely creating a NetworkPolicy object in the API does not ensure traffic filtering.
2. Verify exact DNS Pod labels, DNS service location, and node-local DNS setup; the example labels are not universal.
3. Add endpoints the application truly requires (e.g., database) with minimal destinations/ports; the example assumes only DNS and gateway.
4. Confirm behavior for special traffic types (`hostNetwork`, node traffic, CNI/plugin paths) per cluster documentation and testing.
5. Keep authorization in the application and target services; network reachability alone does not imply permission to read data.

If other workloads in the namespace need protection, apply a default baseline blocking ingress/egress for relevant Pods and add allow policies as needed. Do not infer the entire namespace is “default deny” from a policy selecting only **app: risk-api**.

### 5.2. Mechanisms That Must Be Governed at the Platform Level

Beyond application manifests, the platform team must verify:

- **Pod Security Admission** or a policy engine configured in **enforce** mode at the appropriate level (typically Restricted for standard workloads); `audit`/`warn` modes emit signals without blocking requests.
- RBAC prevents inappropriate principals from creating/modifying privileged workloads, altering policies, reading secrets, or impersonating service accounts.
- `RuntimeClass`, node pools, kernels, container runtimes, and sandboxes match the workload's trust level.
- `hostPath`, host devices, runtime sockets, Linux capabilities, host namespaces, sysctls, and exceptions are centrally governed.
- Resource allocation policies, quotas, node isolation, and monitoring align with CPU/RAM/PID/I/O abuse risks.
- Admin accounts, node access paths, the control plane, secret stores, audit logs, and observability agents do not become bypass paths around workload boundaries.

In multi-tenant environments or when running untrusted code, consider **sandboxes/VMs or dedicated nodes/clusters** and document each layer's trust assumptions. Never treat an admission policy as a shield against kernel flaws or host-level administrative rights.

## 6. Turning Controls into Assurance Evidence

The proper approach establishes a traceability chain:

~~~mermaid
flowchart LR
    Threat["Threat / Risk"] --> Claim["Security claim"]
    Claim --> Control["Applied control"]
    Control --> Test["Test / Observation"]
    Test --> Evidence["Timestamped evidence"]
    Evidence --> Review["Conclusion and exceptions"]
    Review --> Recheck["Monitor changes / Retest"]
    Recheck --> Claim
~~~

Each **security claim** should be specific, bounded in scope, and backed by clear acceptance criteria.

| Verification Claim | Primary Controls | Tests and Acceptance Criteria | Evidence to Retain |
|---|---|---|---|
| **C1 — No host privileges** | Admission enforce, ban privileged/host namespaces, restrict capabilities, `hostPath`. | No in-scope Pod carries banned privileged fields; creating a violating Pod is denied by admission. | Policy text and version, admission test results, running PodSpec snapshot. |
| **C2 — Constrained process actions** | Non-root UID/GID, seccomp, LSM, read-only rootfs. | Writes to system paths outside permitted areas fail; runtime state shows active profiles. | Runtime configs and metadata, test logs, image/node/runtime versions. |
| **C3 — No network access outside allowlist** | CNI-enforced NetworkPolicy, target-service authorization. | Connections from allowed sources succeed; out-of-policy sources/destinations fail within defined timeout. | Applied policies, Pod/namespace labels, flow test results, and relevant flow logs. |
| **C4 — No redundant token exposure** | Disable auto-mounted tokens, least-privilege RBAC. | Workload has no unnecessary mounted tokens; service identity fails forbidden API calls. | Manifest/mount snapshots, role bindings, API authorization test results. |
| **C5 — Bounded resource impact** | Requests/limits/quotas, node/runtime PID/I/O policies per platform capability. | Controlled load tests do not push co-located workloads past SLO thresholds; resource alerts fire. | Limit configs, metrics dashboards, load test results, and OOM/eviction events. |
| **C6 — Detect isolation-weakening changes** | Policy-as-code, admission, drift monitoring, auditing. | Violating changes are blocked or detected within defined SLA; exceptions have owners/expiries. | CI reports, audit events, desired/observed state snapshots, exception records. |

A claim can **pass within test scope** while retaining **residual risk**. For example, a failed network connection test does not prove the kernel is bug-free; a passing command check does not guarantee the policy survives the next deployment.

### 6.1. Three-Layer Verification Workflow

**Layer A — Pre-Deployment Configuration Checks**

- Inspect rendered manifests/Helm/Kustomize along with namespace-applicable policies.
- Inspect all regular, init, and ephemeral containers against relevant policies.
- Check `securityContext`, service accounts, RBAC, host namespaces, volumes, capabilities, seccomp, `RuntimeClass`, network policies, and resources.
- Submit a violating manifest in a test environment to confirm **admission enforce** actually denies it; an audit-only policy does not satisfy a blocking claim.
- Record commit, image digest, rule/policy version, result, and timestamp.

**Layer B — Deployed-State Checks**

- Snapshot running Pods and compare against desired manifests; distinguish Deployment templates from actual running PodSpecs.
- Inspect node/runtime, kernel version, sandbox setup, seccomp/LSM enforcement, and valid exceptions.
- Inspect actual service accounts, volumes, Pod/namespace labels, NetworkPolicies, and CNI.
- Remember running workloads may predate an admission policy change; Pod-creation enforcement does not automatically retrofit older Pods.

Example observation commands in an authorized cluster:

~~~bash
kubectl -n platform-prod get deploy risk-api -o yaml
kubectl -n platform-prod get pods -l app=risk-api -o wide
kubectl -n platform-prod get networkpolicy risk-api-isolation -o yaml
kubectl get namespace platform-prod --show-labels
kubectl -n platform-prod describe pod <actual-pod-name>
~~~

If the image includes a shell and necessary utilities, you can inspect further:

~~~bash
kubectl -n platform-prod exec <actual-pod-name> -c api -- id
kubectl -n platform-prod exec <actual-pod-name> -c api -- cat /proc/self/status
~~~

The **Seccomp** field in **/proc/self/status** can show whether seccomp filtering is active (value `2`); combine with policies/profiles and runtime metadata to know which syscalls are actually restricted. **CapEff** indicates effective capabilities at observation time. Distroless container images may omit a shell, `id`, or `cat`; in that case use appropriate node/runtime inspection tools or a test workload configured with the same profile. Never add debug tools to production images just to run this example.

**Layer C — Behavioral Testing**

Test only within authorized environments, accounts, and workloads; for load-inducing or service-impacting tests, use isolated environments with clear stop thresholds.

| Test | Expected Result | Why Positive Tests Are Also Needed |
|---|---|---|
| Send HTTP from an authorized gateway to port 8080 of `risk-api`. | **Allowed** with valid application response. | Prevents marking “secure” simply because a policy blocks all traffic by mistake. |
| Connect from an unauthorized Pod in the same namespace to `risk-api`. | **Blocked** at the network boundary per policy. | Proves ingress rules take effect. |
| Connect from `risk-api` to an arbitrary endpoint outside the allowlist. | **Blocked** per egress policy in a CNI-enforced environment. | Distinguishes real packet filtering from mere policy objects. |
| Query DNS against the valid DNS service. | **Allowed**. | Confirms DNS exceptions still support application functionality. |
| From the application process, attempt writing to a system path outside allowed locations. | **Fails**; writes to `/tmp` succeed if needed by the app. | Distinguishes read-only rootfs from authorized writable volumes. |
| Inspect tokens and call forbidden Kubernetes APIs using workload identity if present. | No redundant token; ungranted API calls **denied**. | Proves IAM and mount policies work rather than checking config flags alone. |
| Create a test Pod violating admission policy using a developer-representative account. | API rejects with specific policy reason. | Proves governance boundaries cannot be bypassed via normal deploy flows. |

When a negative test fails to connect, distinguish **genuinely blocked** from DNS failures, downed services, transient network errors, or test-tool errors. Record source, destination, route, timestamp, timeout, error code, and relevant flow logs to prevent false conclusions.

### 6.2. Evidence Must Be Reproducible

A sample evidence bundle per release might look like:

~~~text
assurance/runtime-isolation/
  release-id.txt                 # workload, namespace, commit, image digest
  isolation-contract.md          # boundaries, resources, rights, and assumptions
  risk-assessment.md             # threats, risk levels, risk acceptance
  desired-manifests.yaml         # rendered configuration
  observed-pod-spec.yaml         # runtime state at inspection time
  policy-admission-result.json   # policy name, mode, decision, timestamp
  network-test-results.json      # source, destination, allow/deny outcomes
  runtime-check-results.json     # UID, capabilities, seccomp, rootfs, mounts
  cluster-versions.txt           # CNI, Kubernetes, runtime, kernel
  exceptions.csv                 # exceptions, rationale, owner, expiration
  review-decision.md             # decision, approver, residual risk
~~~

This is an **illustrative structure**, not a mandatory format. Store only necessary data; exclude tokens, secret keys, or sensitive information from test reports. Use storage with access control, retention periods, and edit audit trails.

A verification record must let another assessor answer: **which workload was checked, on which cluster/node/runtime, under which policy version, what was tested, what was observed, and until when the conclusion applies**.

## 7. Maintaining Isolation as Runtime Changes

Runtime isolation is not a one-time setup. Boundaries weaken when:

- A team enables `privileged` to troubleshoot an incident and forgets to remove the exception.
- Kubernetes, container runtime, CNI, or kernel upgrades change enforcement behavior.
- A Deployment changes labels so a NetworkPolicy no longer selects the right Pods.
- Swapping a service account or adding a volume grants the workload new rights.
- Adding a sidecar, an ephemeral debug container, or changing `RuntimeClass`.
- A workload migrates to a new node pool with different seccomp/LSM settings.
- Another NetworkPolicy grants additional ingress/egress flows beyond the original allowlist.

### 7.1. Continuous Control Loop

1. **Define:** lock down the isolation contract, risk tier, and owner for each workload class.
2. **Prevent:** enforce policies in pipelines, admission, RBAC, and node/runtime configs.
3. **Verify:** combine checks on desired state, observed state, and behavioral tests at critical boundaries.
4. **Detect:** monitor policy drift, privileged containers, mount settings, syscall anomalies, network behavior, and resource usage.
5. **Respond:** quarantine workloads, preserve evidence, fix root causes, and assess impact on co-located workloads sharing the trust boundary.
6. **Reassess:** re-run tests after changes to policies, runtime versions, architecture, data classification, or new findings.

Assign roles clearly: **platform team** owns runtime/node/CNI baselines, **application team** owns workload permissions and connectivity needs, **security/assurance team** owns criteria and verification methods, and **risk owner** approves residual risk. Roles can overlap in practice, provided no responsibility goes unowned.

### 7.2. Exception Management

An exception—such as an application needing to write to a temporary path or retain a capability—must specify:

- Affected workload and environment; exact special privilege.
- Business/technical justification and evaluated alternatives.
- Threat and affected resources; compensating controls.
- Requester, approver, owner, expiration date, and reassessment triggers.
- Verification tests confirming the exception does not expand beyond approved scope.

Never use “the app works fine this way” as the sole justification for keeping privileges.

## 8. Analytical Scenario: Running Customer Code

A platform lets customers submit data-analysis jobs; each job runs in a container processing that customer's own data. An engineer proposes “one Kubernetes namespace per tenant with default-deny ingress” and declares runtime isolation achieved.

**Assessment:**

- **Assets/risks:** user code is untrusted; cross-tenant data leakage, host access, kernel exploits, secret theft, resource exhaustion, and egress abuse are all significant risks.
- **Architectural gaps:** Kubernetes namespaces and NetworkPolicies do not isolate the kernel or node access; default-deny ingress does not constrain egress, secrets, volumes, or resources.
- **Stronger design:** consider sandboxes/VMs or isolated node pools matching risk level; minimal service accounts; network/volume/syscall restrictions; timeouts and resource quotas; controlled inputs/outputs; appropriately separated control plane and IAM.
- **Evidence to collect:** enforced policies, runtime/VM configs, cross-tenant read tests, egress/ingress tests, API permission tests, controlled resource-abuse tests, kernel/runtime patch tracking, logs, and exceptions.
- **Decision:** an isolation boundary can be declared assured only once corresponding tests and assumptions pass. Until sandboxing or node isolation is verified, document residual risk rather than marking “fully isolated.”

Practice question: if an attacker controls all user code inside a job, what layer stops them from reading another tenant's secrets? What layer stops them from reading the host filesystem? What layer bounds DoS impact? For each layer, name **one configuration evidence item** and **one behavioral test outcome**.

## 9. Common Misconceptions

1. **“Containers are an absolute security boundary.”** Containers normally share the kernel; boundary strength depends on multiple mechanisms and runtime/host patching.
2. **“Putting workloads in separate Kubernetes namespaces is enough.”** Namespaces organize resources and scope policies; they do not replace kernel separation, IAM, or control-plane protection.
3. **“Having cgroups means data is isolated.”** cgroups primarily constrain resources; data confidentiality requires permissions, mounts, networking, and identity controls.
4. **“A NetworkPolicy exists so it is definitely enforced.”** CNI enforcement, selectors, additive policies, DNS, and node exceptions must be tested in practice.
5. **“A read-only root filesystem means nothing can be written anywhere.”** Mounted volumes remain writable, and host mounts must be assessed separately.
6. **“seccomp `RuntimeDefault` is identical on every cluster.”** Profiles depend on runtime and version; record the test environment.
7. **“Passing config checks eliminates the need for behavioral tests.”** Admission policies may be audit-only; running Pods may differ from templates or predate policy updates.
8. **“Passing once remains valid forever.”** Risk shifts with images, policies, runtimes, nodes, CNIs, and principal permissions.

## 10. Checklist Before Concluding Assurance

- [ ] Workloads, tenants, resources, trust boundaries, assumptions, and failure impact are clearly defined.
- [ ] Isolation level matches code trustworthiness and data sensitivity.
- [ ] Baselines cover privileges, host namespaces, capabilities, seccomp/MAC, file permissions, and mounts.
- [ ] Service accounts, RBAC, secrets, admin rights, and policy-edit rights are controlled.
- [ ] Network limits, including egress, are verified enforced by the actual network infrastructure.
- [ ] Resource limits and monitoring are appropriate, with unprotected cases documented.
- [ ] Desired config, running state, and allow/deny behavior are all tested.
- [ ] Collected evidence records timestamps, versions, scope, acceptance criteria, and assessor.
- [ ] Exceptions, residual risk, and re-verification dates are recorded.

**Core takeaway:** runtime isolation is a set of conditional boundaries, not a technology label. In platform assurance, the strength of an isolation claim is determined by the clarity of the threat model, the appropriateness of the controls, and **evidence that out-of-bounds actions are genuinely blocked in the operating environment**.
