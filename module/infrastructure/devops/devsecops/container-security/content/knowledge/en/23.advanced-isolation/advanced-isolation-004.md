# RuntimeClass and Selecting Runtimes for Workloads

> **Chapter:** Advanced Isolation  
> **Lesson:** RuntimeClass and Selecting Runtimes for Workloads  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — securing containers from build, image/CVE/SBOM checks, and registries to Linux privilege restrictions, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson asks: **which workloads should use the default runtime, which need a sandbox with an additional isolation boundary, and how do you prove that choice is actually enforced?**

## 1. Scenario: Two Workloads Without Equal Trust

A Kubernetes cluster runs both `orders-api` (application code built internally by the organization, code-reviewed, with signed images) and `code-runner` (which executes code submitted by external users). If both run under a standard OCI runtime based on Linux namespaces/cgroups and share the same host kernel, the blast radius of a kernel/runtime flaw can exceed what the security team accepts for `code-runner`.

The infrastructure team considers gVisor or Kata Containers to add an **additional isolation boundary** for Pods running untrusted code. They create a Kubernetes object named `RuntimeClass` and assume from that moment onward every Pod referencing that name is protected. That is a dangerous assumption: **RuntimeClass is a mechanism for selecting a runtime handler; it does not install the runtime, patch the node, or replace Pod Security/RBAC.**

Genuine protection requires an unbroken chain:

1. The CRI implementation on the **target nodes** is configured with a handler corresponding to the sandbox runtime.
2. The `RuntimeClass` in the API specifies the right `handler`, paired with scheduling constraints targeting nodes that have the handler.
3. The actual PodSpec contains the required `runtimeClassName`; admission prevents sensitive workloads from bypassing it.
4. Kubelet creates the Pod sandbox using the declared handler, and the live runtime is healthy and compatible with the workload.
5. The Pod still enforces least privilege, network isolation, Secret controls, image trust, and runtime monitoring.

**First takeaway:** "The RuntimeClass object exists" is API configuration evidence, **not proof** that the workload is running inside a VM sandbox or user-space-kernel sandbox.

### Learning Objectives

After this lesson, learners will be able to:

- Distinguish Kubernetes RuntimeClass, CRI runtime handlers, OCI runtimes, containerd/CRI-O, kubelet, and the Linux kernel.
- Compare standard runtimes (such as `runc`), user-space-kernel sandboxes (gVisor/`runsc`), and VM-backed sandboxes (Kata Containers) by isolation boundary and operational cost.
- Explain how `spec.runtimeClassName` selects a runtime at the **Pod** level, not per container.
- Read and design `handler`, `scheduling.nodeSelector`, `tolerations`, and `overhead.podFixed` fields.
- Distinguish configuring a RuntimeClass from installing/verifying the runtime on individual nodes.
- Design policies requiring high-risk workload groups to use appropriate runtimes, blocking bypasses and unintended runtime fallbacks.
- Practice inventorying RuntimeClasses/nodes, creating a secure default Pod, and verifying Kubernetes behavior with positive/negative tests.
- Prepare an **optional** sandbox test on a lab cluster that already has an approved runtime, without installing runtimes or editing node configs during the lesson.
- Account for Pod overhead impacts and test filesystem, network, CNI, CSI, eBPF, monitoring, and debugging compatibility.
- Build rollout, canary, incident response, and rollback procedures for when a sandbox breaks or lacks the expected isolation layer.

**Prerequisites:** familiarity with Kubernetes Pods, namespaces, ServiceAccounts, `securityContext`, containers, and Linux namespaces concepts. Access to `kubectl` and a **test** cluster; the default lab does not require installing gVisor/Kata. Observing CRI/nodes or running alternate runtimes is restricted to approved operators.

## 2. What Is a Runtime and How Many Layers Exist?

The word "runtime" often refers to several distinct components. The diagram below shows the decision flow when Kubernetes creates a Pod:

```mermaid
flowchart TD
    M["Pod manifest: runtimeClassName"] --> A["kube-apiserver: authn/authz/admission"]
    RC["Cluster-scoped RuntimeClass: handler + scheduling + overhead"] --> A
    A --> S["kube-scheduler: pick node supporting handler"]
    S --> K["kubelet on selected node"]
    K -->|"CRI RuntimeHandler"| C["CRI implementation: containerd or CRI-O"]
    C --> H{"Runtime handler configured?"}
    H -->|"Standard Linux runtime"| O["OCI runtime such as runc"]
    H -->|"User-space kernel sandbox"| G["gVisor/runsc + Sentry"]
    H -->|"VM-backed sandbox"| V["Kata + VMM + guest kernel"]
    O --> N["Process uses host kernel"]
    G --> N
    V --> B["Process uses guest kernel; host protects VM"]
```

**Terminology:**

| Layer | Function | Is it `runtimeClassName`? |
| --- | --- | --- |
| Kubernetes API `RuntimeClass` | Name and metadata of a selectable runtime configuration | **No**; RuntimeClass is an object |
| Pod field `spec.runtimeClassName` | Reference to a RuntimeClass | **Yes**; a Pod field |
| Runtime handler | Name of the runtime configuration passed by kubelet over CRI | No; located in `RuntimeClass.handler` |
| CRI | Kubelet's interface with the node's container runtime | No; e.g., containerd CRI/CRI-O |
| OCI runtime | Tool executing container lifecycles per OCI spec | No; e.g., runc/runsc/Kata runtime integration |
| Sandbox implementation | Namespaces, user-space kernel, or VM | No; the actual isolation boundary |
| Kubelet/node OS | Manages Pods on the node and calls CRI | No; high-privilege component |
| CNI/CSI | Network/storage integration | No; must still be compatible with chosen runtime |

**A Pod may contain multiple containers, yet all share a single `runtimeClassName` choice.** If different isolation runtimes are needed for components with different trust levels, consider separating them into distinct Pods/services with independent networking and identity policies.

## 3. What RuntimeClass Can and Cannot Do

RuntimeClass is a **cluster-scoped** API resource under `node.k8s.io/v1`, not namespaced.

It provides three main groups of information:

1. `handler`: name of the runtime configuration supported by CRI on nodes.
2. `scheduling`: optional `nodeSelector` and `tolerations` so the scheduler places Pods onto appropriate nodes.
3. `overhead`: optional fixed resource overhead accounted for the Pod's execution environment.

### 3.1. What RuntimeClass Does **Not** Do Automatically

- Does not install `runsc`, Kata runtime, VMMs, guest kernels, or configure containerd/CRI-O.
- Does not enable hardware virtualization or provision VM sandbox node pools.
- Does not force every Pod to use a sandbox runtime; Pods omitting `runtimeClassName` normally use the default runtime handler.
- Does not replace RBAC, Pod Security Admission, seccomp, Linux capabilities, Secret/reference policies, or NetworkPolicy.
- Does not guarantee the selected runtime is compatible with images, syscalls, storage/network drivers, or sidecars.
- Does not prove the right handler was used on the node merely because the API accepted `runtimeClassName`.
- Does not guarantee the sandbox is bug-free, prevents credential leaks, or blocks all side-channel attacks.

RuntimeClass handles **runtime selection**, whereas security policy must decide **who can pick which class, where it runs, and which configurations are allowed into production**.

## 4. Minimal RuntimeClass Syntax

Example definition **for reading only**; do not apply to a cluster without the handler installed:

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-lab
handler: sandbox-runtime
```

Where:

- `metadata.name: sandbox-lab` is the name Pods reference in `spec.runtimeClassName`.
- `handler: sandbox-runtime` is the runtime handler name **configured in CRI on the node**.
- The RuntimeClass name and handler **do not have to match**, though naming them clearly avoids confusion.
- `handler` is a configuration name, not a registry address and not a Pod/namespace name.
- Anyone creating/editing/deleting RuntimeClasses needs cluster administrative privileges and change control.

From the Pod side:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-sandbox
  namespace: isolated-workloads
spec:
  runtimeClassName: sandbox-lab
  containers:
    - name: app
      image: registry.example.invalid/team/app@sha256:REPLACE_DIGEST
```

This Pod snippet is incomplete for deployment: the namespace/image must exist, and hardening/resource settings are missing. **Do not apply directly** if the class lacks an actually installed handler. RuntimeClass does not conjure a sandbox runtime out of YAML alone.

## 5. RuntimeClass and Common Runtimes

Three approaches to distinguish:

| Approach | Examples | Primary boundary | Tradeoffs |
| --- | --- | --- | --- |
| **Host-kernel containers** | `runc` via containerd/CRI-O | Linux namespaces, cgroups, capabilities, seccomp, LSMs; containers share host kernel | Fast, broad compatibility, small footprint; relies on kernel isolation |
| **User-space-kernel sandbox** | gVisor with `runsc`/Sentry | Most syscall/app-kernel interactions handled by an application kernel in userspace; host boundary reduces direct syscall exposure | Can incur syscall/proc/sys incompatibilities and I/O/network overhead |
| **VM-backed sandbox** | Kata Containers | KVM/hypervisor/VMM and guest kernel separate workload from host kernel | Guest/VM overhead, startup/resource cost, networking/storage/VMM complexity |

**There is no single best runtime for every workload.** For audited internal code with ultra-low latency needs, well-hardened `runc` may fit. For externally supplied code and untrusted multi-tenancy, additional sandboxing can make sense. For software requiring host devices, eBPF, FUSE, kernel extensions, or GPUs, verify compatibility carefully before switching to gVisor/Kata.

### 5.1. Distinguishing containerd/CRI-O from runc/runsc

containerd or CRI-O is the CRI implementation/lifecycle manager interacting with kubelet. `runc`/`runsc`/Kata are runtime implementations invoked or integrated through appropriate runtime handlers.

Do not say "switch Kubernetes from containerd to Kata" as if Kata necessarily replaces the entire CRI: a node can still run containerd while supporting additional Kata or gVisor handlers. Handler lists and installation methods depend on **CRI version, distribution, and runtime version**.

## 6. Standard Host-Kernel Runtimes: Strengths and Limits

In the default model using `runc`, container processes run on the host Linux kernel, constrained by namespaces, cgroups, capabilities, seccomp/LSMs, and mount/network permissions.

**Benefits:**

- Typically low startup latency and overhead.
- Broad syscall and Linux tooling compatibility.
- Easy integration with logging, CNI/CSI, monitoring, debugging, and network services.
- Works out of the box with most distribution-supported workloads.

**Key risks:**

- Containers share the host kernel; kernel/runtime bugs or misconfigured host permissions can impact other workloads.
- Privileged containers, hostPath, hostPID/hostNetwork, runtime sockets, and dangerous capabilities weaken boundaries.
- Running as UID 0 inside a container is not automatically host root, yet remains a sensitive privilege in threat models.
- If node root or CRI credentials are compromised, an app's runtime class cannot protect secrets stored on that node.

**Sensible baseline:** non-root, `allowPrivilegeEscalation: false`, drop ALL capabilities, `RuntimeDefault` seccomp, LSMs, read-only rootfs where feasible, narrow Secret access and egress policies, and trusted image digests.

## 7. gVisor: User-Space Application Kernel

gVisor uses its **Sentry** component to implement many Linux kernel/API mechanisms in userspace, limiting direct application control over the host kernel. gVisor also includes supporting components such as Gofer to mediate filesystem access in certain setups. gVisor is **not** a full hypervisor VM merely because it is called a sandbox runtime.

What to evaluate:

- Support for syscalls, `/proc`, `/sys`, ptrace, networking features, and filesystem semantics actually needed by the app.
- Performance under syscall-heavy, filesystem I/O, and networking workloads.
- Integration with containerd/CRI-O handlers and image/runtime platforms.
- Logging, tracing, memory accounting, metrics, and debuggability with supported tools.
- Impact on workloads needing eBPF, specialized kernel features, FUSE, or device access.

**A runtime lacking a syscall does not make it "insecure";** it may be an incompatibility requiring an architectural choice. Do not disable the sandbox just to bypass `ENOSYS`/`EPERM` without a risk assessment.

### 7.1. Boundaries Are Not Absolute

- gVisor itself is software and can contain security vulnerabilities.
- Host runtime, containerd/CRI, kubelet, and the node control plane remain trust dependencies.
- Exposed host mounts/devices/networks can open paths to data that should not be granted.
- Sandboxes do not stop malicious code **holding valid credentials** from calling external APIs over the network.
- gVisor has varying modes/platforms/configs; never infer from a RuntimeClass name that every sandbox instance has identical protections.

**Do not treat `runsc` as a substitute for user code validation, resource limits, network egress controls, and scoped credential issuance.**

## 8. Kata Containers: Lightweight-VM-Based Sandbox

Kata Containers typically uses a hypervisor/VMM and a **guest Linux kernel** to run workloads inside a Pod-level VM sandbox when integrated via Kubernetes. It adds a layer of protection between guest processes and the host kernel alongside Linux controls.

```mermaid
flowchart LR
    K["kubelet"] --> C["containerd / CRI-O"]
    C --> S["Kata shim / runtime handler"]
    S --> V["VMM / lightweight VM"]
    V --> G["Guest Linux kernel"]
    G --> P["App + sidecars inside Pod sandbox"]
    C -. "Host resources/control" .-> H["Host kernel / node"]
    V --> H
```

Kata can support multiple VMM/hypervisor/guest modes depending on version/deployment; a generic class name does not reveal which hypervisor is running. Kata itself must be maintained, patched, and configured across guest images, VMM, shim, agent, memory, vCPUs, and device/network integrations.

### 8.1. Trust Level of VM-Backed Sandboxes

A VM boundary can suit untrusted workloads or kernel-separation mandates. However, it **does not mean confidential computing** or absolute security:

- VM isolation does not automatically encrypt data in memory against a host admin.
- Remote attestation/confidential computing is absent unless specifically provided and configured by the platform.
- Host hypervisors/VMMs, guest agents, images/firmware, virtio devices, and CI/K8s control planes remain inside the trust model.
- If an app can read a Secret mounted into the guest, that Secret can still be exfiltrated.
- Host mounts or passthrough devices can weaken the isolation model.

**Conclusion:** Kata is a strong option for separating guest/host kernels, never an excuse to omit Pod `securityContext`, image signing, network/Secret policies, or node hardening.

## 9. Choose Runtimes by Threat Model, Not "Security Labels"

Start from assets and attack capabilities:

1. Who supplies the image/code? Dev team, vendor, customer, community, dynamic CI?
2. If the process suffers RCE, which Secrets/data/network endpoints become reachable?
3. Do tenants trust one another, or is separate kernel or node/cluster isolation needed?
4. Are cluster/node administrators inside the accepted trust boundary?
5. Which syscalls, GPUs, privileged drivers, FUSE/eBPF, or network/storage features does the workload require?
6. What limits exist on startup latency, CPU/memory overhead, throughput, and density?
7. When the runtime fails, is falling back to a less-isolated runtime allowed?
8. Can the runtime be audited, monitored, patched, and rolled back?

### 9.1. Illustrative Runtime Selection Matrix

| Workload | Primary risk | Reasonable starting point | Must verify |
| --- | --- | --- | --- |
| Internal API, signed image, reviewed code | App bugs, credential leaks | Hardened default runtime | PSS Restricted, RBAC/egress, image trust |
| Running customer/untrusted code | RCE, kernel attack surface, noisy neighbors | gVisor or Kata; consider dedicated nodes/clusters | Sandbox compatibility, no fallback, quotas, and network egress |
| Job decrypting sensitive data | Exfiltration, shared nodes, key management | Sandbox VM/dedicated cluster per risk | Key issuance, guest/host trust, storage encryption |
| Building/testing third-party plugins | Untrusted dependencies, build scripts | Sandbox + builder isolation | Network/registry scopes, cache isolation, file mounts |
| Node observability agent | Host privileges, kernel instrumentation | Reviewed runtime/node plugin; usually unsuitable for general-purpose sandboxes | Very narrow admission exception, dedicated node pool |
| Database needing special storage/kernel features | Latency, I/O, filesystem semantics | Hardened compatible runtime | CSI/PV, syscall support, benchmarks, disaster recovery |
| GPU/accelerator worker | Device passthrough, drivers/kernel | Runtime + VMM supporting exact hardware | Guest drivers, IOMMU, security tradeoffs |
| Latency-sensitive transactions | Startup/tail latency and throughput | Benchmark runc/gVisor/Kata on real workloads | SLOs, scale, overhead, isolation requirements |

**This is a decision framework, not an immutable security ranking.** An outdated VM config can be riskier than a well-patched, well-hardened Linux runtime; class selection is always tied to version, config, and operations.

## 10. Comparing the Three Protection Boundaries

| Criterion | Host kernel (runc) | gVisor (runsc) | Kata (VM-backed) |
| --- | --- | --- | --- |
| Kernel handling app syscalls | Host Linux kernel | Sentry application kernel; mediated host interactions | Guest Linux kernel |
| Isolation from host kernel | Namespaces/LSMs/seccomp and kernel mechanisms | Reduces direct host syscall surface | VM/hypervisor boundary |
| Separate guest kernel | No | Not a traditional Linux guest VM | Yes |
| Hardware virtualization required | No | Not necessarily | Usually required per hypervisor/VMM |
| Startup/memory cost | Usually low | Depends on workload/platform | Can be higher due to VM/guest |
| Syscall compatibility | Broadest on host | Requires testing; application kernel doesn't implement everything | Requires testing guest/device/network/storage |
| Pod/CRI integration | Universal | Depends on handler/plugin | Depends on handler/VMM/guest config |
| Prevents reading mounted Secrets | **No** | **No** | **No** |
| Replaces RBAC/PSS | No | No | No |
| Patch management needed | Host kernel + runtime | Host + gVisor + CRI | Host/VMM + guest kernel + Kata + CRI |

**Evaluate concrete attack paths** rather than interpreting "sandbox = impossible to escape container."

## 11. On Which Nodes Is the Handler Installed?

The `RuntimeClass` resource lives in the Kubernetes API, yet runtime handlers are usually **configured individually on each node**:

- On containerd, runtime configurations are declared per the actual containerd version/config layout.
- On CRI-O, corresponding runtime handlers reside in CRI-O configuration.
- gVisor typically needs `runsc`/shim or its corresponding integration.
- Kata needs runtime/shim components, VMM, kernel/guest images, and proper hardware setup.

**Do not copy a containerd 1.x tutorial config snippet to overwrite a containerd 2.x node.** Plugin/config schemas and runtime packaging change across versions and distributions. This belongs to the node/platform operator and requires maintenance/rollback procedures.

### 11.1. Design-Level Setup Workflow

1. Check CRI version, kernel, architecture, virtualization support, and node pool policies.
2. Install the runtime/handler on a **dedicated test node** following exact version documentation.
3. Verify runtime binaries/shims, CRI config, permissions, service health, and sandbox creation.
4. Label the node **using an administrative account**, never letting tenants/kubelets arbitrarily alter trusted labels.
5. Only after the handler works, create the RuntimeClass pointing to that handler.
6. Launch a canary Pod and correlate API state, CRI sandbox, node identity, and runtime process/guest evidence.
7. Canary network/storage/Secret/security/performance workloads; keep a rollback ready.
8. Enable policies forcing sensitive workloads to use only verified handlers.

This lesson does not install runtimes on nodes or alter system config files; labs only read state and use RuntimeClasses **when already validly installed**.

## 12. RuntimeClass Scheduling: Ensuring Pods Land on the Right Nodes

When a cluster has heterogeneous node pools, you cannot assume every node has the same runtime handler. RuntimeClass supports:

- `scheduling.nodeSelector`: requires nodes to carry labels indicating support for the class.
- `scheduling.tolerations`: permits Pods to tolerate matching taints; **a toleration does not force a Pod onto those nodes**.
- RuntimeClass scheduling constraints merge with Pod constraints per admission/scheduler mechanics.

Operator-only example:

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-vm
handler: sandbox-vm
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
  tolerations:
    - key: sandbox-runtime
      operator: Equal
      value: sandbox-vm
      effect: NoSchedule
```

**Meaning:** Pods referencing `runtimeClassName: sandbox-vm` can only be scheduled onto nodes matching the required label; the toleration makes the Pod eligible for node pools carrying the `sandbox-runtime=sandbox-vm:NoSchedule` taint.

**Important security points:**

- A node label does not prove the handler exists or was properly installed.
- Anyone authorized to edit labels can cause spoofing/misplacement; manage label trust via node registration/NodeRestriction policies.
- A toleration only expands the set of eligible nodes; it does not ensure a node actually supports sandboxes without the right selector.
- Setting `spec.nodeName` directly on a Pod can bypass the normal scheduler; admission policies should restrict critical bypass paths in multi-tenant environments.
- If a Pod's nodeSelector conflicts with the RuntimeClass nodeSelector, admission may reject it; do not assume every Pending Pod indicates a broken handler.
- `NoSchedule` taints do not evict already-running Pods; placement control must consider full lifecycle.

### 12.1. Designing Sensitive Node Pools

For untrusted workloads, build dedicated sandbox node pools, restrict installed runtime handlers, taint nodes, and apply admin-controlled labels. Never co-locate workers holding ultra-sensitive credentials beside untrusted workloads solely because each Pod uses a different RuntimeClass.

**Protecting the node remains essential**: kubelet, CRI sockets, the host filesystem, kernel, hypervisor, and image caches carry higher trust than Pod processes.

## 13. Pod Overhead: Accounting for Sandbox Resources

A sandbox incurs costs beyond container requests: VMMs, guest kernels, shim/sandbox processes, or Pod metadata. Kubernetes can use:

```yaml
overhead:
  podFixed:
    cpu: "150m"
    memory: "128Mi"
```

These are **illustrative figures**, not default overhead or benchmarks for Kata/gVisor. Set values based on measurements for your runtime, version, workload, and node pool.

### 13.1. Simple Formula

For a Pod with only two concurrently running app containers:

- Container A requests: 100m CPU, 64Mi memory.
- Container B requests: 100m CPU, 64Mi memory.
- RuntimeClass `podFixed` overhead: 150m CPU, 128Mi memory.

The scheduler calculates an effective total:

```text
CPU request for placement = 100m + 100m + 150m = 350m
Memory request for placement = 64Mi + 64Mi + 128Mi = 256Mi
```

For init containers, resource accounting **is not** a simple sum of every request; Kubernetes applies dedicated resource-sharing and effective-request rules. Do not apply this two-app-container formula blindly to every Pod shape.

### 13.2. What Does Overhead Affect?

- Scheduling capacity: Pods need enough resources for application requests **plus** overhead.
- ResourceQuota: quotas can include overhead per Kubernetes accounting mechanisms.
- Pod cgroup/eviction accounting: kubelet factors overhead into corresponding calculations.
- Bin packing and Pods per node: underestimating overhead causes memory pressure/OOM/evictions; overestimating wastes capacity.
- Scaling and SLOs: VM startup memory/CPU, cold starts, jitter, and resource pressure must be measured.

**Overhead is not a hard security boundary** and does not provision physical resources. Configuring a larger or smaller value does not force the VMM to consume that exact amount; it is accounting metadata that must be measured and reviewed.

## 14. Full Illustrative RuntimeClass: Use Only Once Operator Prepares Runtime

```yaml
# REVIEW ONLY. DO NOT kubectl apply unless CRI handler is ready.
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: sandbox-vm
  labels:
    security.example.com/isolation-tier: sandbox
handler: sandbox-vm
overhead:
  podFixed:
    cpu: "150m"
    memory: "128Mi"
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
  tolerations:
    - key: sandbox-runtime
      operator: Equal
      value: sandbox-vm
      effect: NoSchedule
```

**Operator pre-deployment checks:**

- Does the exact handler name exist in CRI configs across all targeted nodes?
- Is the overhead figure grounded in measurements?
- Who assigns and edits node labels, and are they protected by NodeRestriction/policy?
- Does the toleration inadvertently allow running on other nodes?
- Which namespaces/ServiceAccounts are permitted to use this RuntimeClass under admission rules?
- Is a policy blocking changes of `runtimeClassName` back to default in Deployments?
- Are sidecars, PVC/CSI, CNI, logging, and runtime monitoring compatible with the sandbox?
- Is there a canary and rollback plan that does not lower the untrusted workload's security tier?

## 15. Pods Using RuntimeClass and Pod Hardening Must Go Together

A **structurally valid** Pod template that only runs once the class, namespace, image, and nodes are prepared:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-demo
  namespace: runtimeclass-lab
  labels:
    app: sandbox-demo
spec:
  runtimeClassName: sandbox-vm
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'sandbox demo started'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Do not set `spec.overhead` directly in this Pod manifest** when RuntimeClass admission manages overhead; Kubernetes populates overhead automatically from RuntimeClass and may reject Pods whose submitters specify the field inconsistently.

Hardening fields remain vital because VM/gVisor sandboxes **do not stop an app from reading credentials owned by the workload itself**, do not restrict ServiceAccount RBAC, do not restrict egress, and do not guarantee CVE-free images.

## 16. Protecting Runtime Selection with Admission Policies

A major risk: sandbox classes are installed, yet a developer removes `runtimeClassName` and accidentally or intentionally runs untrusted code on the default runtime.

The solution is not "asking everyone to remember the class," but **enforcing policy** on sensitive workloads/namespaces:

- Namespace `untrusted-code` mandates an approved set of RuntimeClasses.
- Every Pod created by Deployments, Jobs, CronJobs, ReplicaSets, and automation must pass the rule at Pod admission.
- Only platform admins can modify RuntimeClasses, handler mappings, node pool labels, and policy exceptions.
- Do not grant permissions to alter namespace labels, webhook bindings, or admission policies to CI/regular users.
- Block bypasses via direct Pods, Pod-creating controllers, privileged debug, hostPath/runtime sockets, and `nodeName` when required by the threat model.
- Use deny/fail-closed behavior aligned with HA and recovery plans; monitor runtime class mismatches.
- Review workloads incompatible with sandboxing and isolate them on separate clusters/nodes instead of auto-falling back.

### 16.1. Conceptual Policy Example

```yaml
# CONCEPTUAL ONLY, not a directly deployable Kubernetes API object.
scope:
  namespace: untrusted-code
  podLabels:
    security.example.com/trust-tier: untrusted
allowRuntimeClasses:
  - sandbox-vm
  - sandbox-userspace
deny:
  - runtimeClassNameMissing: true
  - runtimeClassNameNotApproved: true
  - hostPID: true
  - hostNetwork: true
  - privileged: true
  - runtimeSocketMount: true
exception:
  approvers: ["platform-security"]
  requiresTicket: true
  expires: true
```

Relying solely on **a label that the tenant themselves can set or remove** is weak: a Pod creator could strip `trust-tier=untrusted`. Anchor policies to governed namespace/ServiceAccount/owner trust, and verify across multiple containers and mutations.

### 16.2. Pod Security Admission Does Not Choose Runtimes for You

PSS Baseline/Restricted restrict container privileges. PSS **does not** force Pods to use gVisor or Kata. A separate admission mechanism (such as ValidatingAdmissionPolicy/CEL, Kyverno, Gatekeeper, or a webhook) is required when runtime selection is a security mandate.

**Do not treat a RuntimeClass label as a security certificate.** Verify actual handlers, runtime versions, and policy bindings.

## 17. RuntimeClass Is a Pod-Level Choice, Not Per-Container

In a Pod containing an app, initContainers, sidecars, and ephemeral debug containers, the entire Pod shares a single sandbox runtime selection. This has two consequences:

1. A sidecar with special kernel/syscall requirements can prevent the entire Pod from running on the new runtime.
2. If the app is untrusted while a sidecar holds extensive credentials, co-locating them in one Pod weakens data boundaries, even if the runtime protects the host better.

**Split along trust boundaries:** if one component must access Secrets while another handles untrusted code, separate Pods and enforce network/mTLS/identity authorization. A VM sandbox does not partition filesystem access between containers if you mount shared volumes.

### 17.1. Init/Ephemeral/Sidecar Lifecycles

When testing compatibility:

- Init containers must complete successfully before the app.
- Native sidecars (expressed via `initContainers` with appropriate `restartPolicy` in supporting versions) must be tested.
- Ephemeral debug containers may conflict with how the sandbox handles namespaces/process visibility.
- Service mesh sidecars need testing for iptables, eBPF/TPROXY, traffic redirection, and mTLS handshakes on the new runtime.
- Logging/tracing agents inside the Pod or on the node may alter what is observable across the sandbox boundary.

Do not assume every `kubectl exec`/`debug` command behaves identically to `runc`; document supported capabilities and limitations of the runtime.

## 18. Compatibility Checklist Before Migrating Workloads

| Item | Minimum test | Risk if skipped |
| --- | --- | --- |
| Syscalls/ABI | Startup, real execution, negative syscall tests if applicable | App fails with ENOSYS/EPERM |
| CPU/memory | Startup, steady state, peak, OOM, p95/p99 latency | Underestimated capacity, SLO failures |
| DNS/network | ClusterIP, egress, mTLS, NetworkPolicy, IPv4/IPv6 | Timeouts, DNS failures, or policy bypass |
| CNI/service mesh | Sidecar init, redirects, proxy health, traffic policies | Broken interception/egress |
| Storage | emptyDir, Secret/ConfigMap projection, CSI/PVC mounts, fsync | Data loss, permission errors, poor throughput |
| SecurityContext | non-root, drop ALL, APE=false, seccomp/LSM | Runtime fails to enforce as expected |
| Secrets/workload identity | SA token projection, KMS/CSI, credential TTL | Credential leaks or auth failures |
| Logs/metrics/tracing | stdout, events, metrics, debug/tracing | Blind spots during incidents |
| Graceful termination | SIGTERM, preStop, drain, restarts | Data corruption, dropped requests |
| Node failure | Node reboot, CRI restart, sandbox teardown | Stuck/orphaned Pods or failed recovery |
| Image formats | Registry pulls, multi-arch layers, image digests | Pull/execution mismatches |
| Host devices | GPU, FUSE, PCI, eBPF, ptrace, sysfs, /dev | Incompatibility or weakened isolation |
| Backup/restore | PVC consistency, app restarts, disaster recovery | Unrecoverable data |
| Audit/forensics | Runtime handler evidence, logs, events | Inability to prove real boundaries |

A `Ready` Pod proves only application-level readiness probes/conditions; it **does not** prove all security or performance guarantees.

## 19. Lab A — Cluster Runtime Inventory: Read-Only

**Objective:** distinguish RuntimeClass objects from node runtime reality, identify existing classes, and inspect declared scheduling/overhead fields.

**Prerequisites:** use a lab cluster or granted read-only permissions. No need to create/modify RuntimeClasses or nodes. Some commands require `get/list runtimeclasses` or `get nodes` permissions; if denied, record `NOT_RUN: insufficient read permissions` and never request cluster-admin merely for the lab.

### Step 1 — Check Context and Existing RuntimeClasses

```bash
kubectl config current-context
kubectl cluster-info

kubectl get runtimeclasses

kubectl get runtimeclasses \
  -o custom-columns=NAME:.metadata.name,HANDLER:.handler,CPU:.overhead.podFixed.cpu,MEMORY:.overhead.podFixed.memory
```

**Expected:** the command may return an empty list. That **does not mean** the cluster runs no containers — Pods without `runtimeClassName` use the default runtime handler. Listing a `sandbox-*` class also does not prove the handler is installed on every node.

### Step 2 — Inspect Metadata of an Existing Class

Run only when permitted by the operator to view the class, replacing `EXISTING_CLASS` with a real name from the prior output:

```bash
kubectl get runtimeclass EXISTING_CLASS -o yaml
```

Inspect:

- Declared `handler`.
- `scheduling.nodeSelector` and `tolerations` (if present).
- `overhead.podFixed` and resource units.
- Who edited/updated the object via audit or GitOps metadata (if present).

**Do not** print Secrets or run node commands to obtain this output.

### Step 3 — Observe Node Status

```bash
kubectl get nodes -o wide

kubectl get nodes \
  -o custom-columns=NODE:.metadata.name,RUNTIME:.status.nodeInfo.containerRuntimeVersion,OS:.status.nodeInfo.operatingSystem,ARCH:.status.nodeInfo.architecture
```

**Limitation:** `containerRuntimeVersion` usually reports the containerd/CRI-O version; it **does not list all handlers** and does not confirm a Pod ran under `runsc`/Kata. Node labels may suggest a pool, yet do not prove installation.

### Step 4 — Build an Evidence Table

| Question | API evidence | Level of conclusion |
| --- | --- | --- |
| Does RuntimeClass exist? | `kubectl get runtimeclass` | Present/absent in control plane |
| What is the handler name? | `handler` field | Config requests this CRI handler |
| Is the Pod restricted to nodes? | `scheduling.nodeSelector` | Scheduler expected to filter nodes |
| Is overhead declared? | `overhead.podFixed` | Scheduler expected to add overhead |
| Is handler installed on nodes? | **Requires operator CRI/node check** | Cannot conclude from RuntimeClass alone |
| Which runtime actually runs the Pod? | PodSpec + node/CRI/sandbox evidence | Cannot conclude from class name alone |

This concludes the read-only lab. Without node/CRI access, record **UNKNOWN** rather than guessing.

## 20. Lab B — Secure Default Pod and Observing Unset RuntimeClass

**Objective:** run **a Pod omitting `runtimeClassName`** in a Restricted namespace, verifying default behavior and hardening. This lab requires no alternative runtime.

**Safety limits:** create resources only on a lab cluster in a namespace you own. Do not edit others' namespaces, create privileged Pods, or mount runtime sockets or hostPath. The BusyBox image is demo-only; production needs pinned digests and image trust.

### Step 1 — Create a Dedicated Namespace

```bash
kubectl create namespace runtimeclass-lab

kubectl label namespace runtimeclass-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted

kubectl auth can-i create pods -n runtimeclass-lab
kubectl get namespace runtimeclass-lab --show-labels
```

**Expected:** user has permission to create Pods in their own namespace. If not, stop the Pod creation test; RBAC `Forbidden` is not evidence of sandbox policy. If the namespace already exists or belongs to another team, do not apply labels; choose a new name and update references consistently.

### Step 2 — Create a Pod Manifest Omitting `runtimeClassName`

Save `default-runtime-pod.yaml` on your lab workstation:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-runtime-demo
  namespace: runtimeclass-lab
  labels:
    app: default-runtime-demo
spec:
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'default runtime demo'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Without `runtimeClassName`, Kubernetes uses the default RuntimeHandler per node/CRI config, **which is not guaranteed to be strictly `runc` on every distribution**.

### Step 3 — Server-Side Dry-Run Then Apply on Lab Cluster

```bash
kubectl apply --dry-run=server -f default-runtime-pod.yaml
kubectl apply -f default-runtime-pod.yaml

kubectl -n runtimeclass-lab wait \
  --for=condition=Ready pod/default-runtime-demo --timeout=120s

kubectl -n runtimeclass-lab get pod default-runtime-demo -o wide
```

If the Pod is not Ready, check scheduling, image pulls, admission, node/CRI health, and other namespace policies. Never enable privileged mode or disable seccomp to force it to run.

### Step 4 — Read Final PodSpec and Process State

```bash
kubectl -n runtimeclass-lab get pod default-runtime-demo \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}{.spec.overhead}{"\n"}'

kubectl -n runtimeclass-lab exec default-runtime-demo -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
'
```

**Expected:** empty `runtimeClassName` (unless a mutating policy auto-assigns a class), populated node name, `NoNewPrivs: 1`, and effective capabilities matching `drop ALL`. If `runtimeClassName` is non-empty, the cluster may have injected/selected a class via admission; review active policies.

**Do not conclude "the Pod uses runc" solely because the field is empty.** Determining the exact runtime requires checking node/CRI evidence; different distributions configure different default runtimes.

### Step 5 — Independent Negative Test: Restricted Still Blocks Privileged

Create `bad-privileged-dry-run.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: blocked-privileged
  namespace: runtimeclass-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["sleep", "600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Dry-run only; never create an actual privileged Pod:**

```bash
kubectl apply --dry-run=server -f bad-privileged-dry-run.yaml
```

**Expected:** if Pod Security Admission `enforce=restricted` is active, the server rejects due to `privileged: true`. If it fails merely due to missing Pod-creation permission, invalid YAML, or webhook timeouts, the result is **INCONCLUSIVE**, not policy PASS.

**Lesson:** RuntimeClass selection and Pod Security Admission are **complementary**, not interchangeable controls.

### Step 6 — Clean Up the Lab Pod After Inspection

```bash
kubectl -n runtimeclass-lab delete pod default-runtime-demo \
  --ignore-not-found

# Do not delete the namespace if you will also run the optional sandbox lab.
# Delete the namespace only if you created it yourself and no other resources remain:
# kubectl delete namespace runtimeclass-lab
```

Never delete others' Pods/Namespaces or run `kubectl delete pods --all`.

## 21. Lab C — Existing Sandbox RuntimeClass (Optional, Operator-Approved)

**Objective:** compare the default Pod against a Pod using a sandbox RuntimeClass **already installed and verified by the operator**. If the cluster lacks a supported sandbox runtime, mark **SKIPPED: handler not available**; **do not create a fake RuntimeClass and run Pods against it**.

### 21.1. Mandatory Prerequisites

- Platform operator has installed the handler on a node pool and verified the guest/runtime stack and CRI health.
- A RuntimeClass named `sandbox-vm` in the example **must actually exist**; if your cluster uses a different name, replace it consistently across manifests.
- Node labels/scheduling/taints are verified so the Pod can schedule onto the right nodes.
- RuntimeClass overhead is declared/measured per pool.
- You have permissions in the lab namespace, appropriate network policies, and a rollback plan.
- Confirmed that the BusyBox image, seccomp, logging, and Restricted namespace are compatible with that sandbox.

### Step 1 — Inspect Class and Scheduling

```bash
kubectl get runtimeclass sandbox-vm -o yaml

kubectl get nodes \
  -l security.example.com/runtime-handler=sandbox-vm -o wide
```

**Do not run subsequent commands** if the class does not exist or the node selector matches zero verified nodes. Names/labels here are **illustrative conventions**, not standard Kubernetes names.

### Step 2 — Create Sandbox Manifest Based on the Hardened Pod

Use `sandbox-pod.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sandbox-runtime-demo
  namespace: runtimeclass-lab
  labels:
    app: sandbox-runtime-demo
spec:
  runtimeClassName: sandbox-vm
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "echo 'sandbox runtime demo'; sleep 3600"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Only when all prerequisites are satisfied:

```bash
kubectl apply --dry-run=server -f sandbox-pod.yaml
kubectl apply -f sandbox-pod.yaml

kubectl -n runtimeclass-lab wait \
  --for=condition=Ready pod/sandbox-runtime-demo --timeout=180s

kubectl -n runtimeclass-lab get pod sandbox-runtime-demo -o wide
```

Sandbox Pods may exhibit different startup times than the default; this is a test timeout, not an SLA or performance metric inferred from a tutorial.

### Step 3 — Verify API State

```bash
kubectl -n runtimeclass-lab get pod sandbox-runtime-demo \
  -o jsonpath='{.spec.runtimeClassName}{"\n"}{.spec.nodeName}{"\n"}{.spec.overhead}{"\n"}'

kubectl -n runtimeclass-lab describe pod sandbox-runtime-demo
```

**Expected:** `runtimeClassName` matches the selected class; node belongs to the supporting pool; overhead matches RuntimeClass if declared; Pod is Ready. Yet these signals **are insufficient to prove** a VMM/guest or gVisor Sentry actually launched.

### Step 4 — Node/CRI Verification by Operator (Optional for Learners)

The operator uses an **approved node-administration channel**, never arbitrary `kubectl debug node --privileged`:

```bash
# READ-ONLY REFERENCE COMMANDS ON LAB NODE, OPERATOR-ONLY.
sudo crictl info
sudo crictl pods
# After identifying the exact sandbox ID from Pod UID/name/namespace:
sudo crictl inspectp SANDBOX_ID
```

Inspect the selected CRI handler/runtime per CRI schema/version and permitted runtime shim/VMM/Sentry/guest metadata/logs. Depending on implementation, `crictl inspectp` alone may **not expose sufficient** detail to prove every boundary; combine node config info, process/service metrics, and runtime-specific observability.

**Never use `crictl rm/rmp/stopp` or edit containerd configs while testing production.**

### Step 5 — Check In-Pod Behavior

```bash
kubectl -n runtimeclass-lab exec sandbox-runtime-demo -c app -- sh -c '
  id
  grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status
  printf "sandbox workload process reachable\n"
'

kubectl -n runtimeclass-lab logs sandbox-runtime-demo -c app --tail=10
```

Expect the app process to run with UID 10001, output containing no Secrets, functional logs, and debug APIs within approved scope. Presence of `NoNewPrivs`/CapEff reflects guest/sandbox semantics depending on runtime; interpret per the runtime rather than assuming host Linux behavior.

### Step 6 — Clean Up the Right Pod

```bash
kubectl -n runtimeclass-lab delete pod sandbox-runtime-demo \
  --ignore-not-found
```

Do not delete RuntimeClasses or node labels: they are owned by the platform team. Clean up only the Pod you created.

## 22. Lab D — Distinguishing Selector Conflicts from Runtime Handler Errors

**Objective:** learn to classify admission/scheduler/runtime errors rather than attributing every `Pending` or `FailedCreatePodSandBox` error to the same security issue.

### 22.1. Conflicting `nodeSelector` Test (Only When Class Exists)

If RuntimeClass `sandbox-vm` defines:

```yaml
scheduling:
  nodeSelector:
    security.example.com/runtime-handler: sandbox-vm
```

test a Pod similar to `sandbox-pod.yaml` with a conflicting `nodeSelector`:

```yaml
spec:
  runtimeClassName: sandbox-vm
  nodeSelector:
    security.example.com/runtime-handler: nonexistent
```

**This is only a snippet**, not a complete manifest. Copy `sandbox-pod.yaml` in your lab directory, add the `nodeSelector` above, and submit only:

```bash
kubectl apply --dry-run=server -f sandbox-selector-conflict.yaml
```

Expected when RuntimeClass admission is properly configured: the server rejects due to the conflict between RuntimeClass `nodeSelector` and Pod `nodeSelector`. If the class is missing or lacks a selector, results may differ; **never treat an arbitrary error as PASS**.

### 22.2. Unknown RuntimeClass Name: Do Not Assume Rejection Occurs at the Same Layer

A Pod whose `runtimeClassName` references a non-existent class or uninstalled handler may be rejected at admission or fail during sandbox creation, depending on API/runtime config and request path. In typical Kubernetes setups, missing runtime handler errors surface in Pod phase/events when kubelet fails to create the sandbox.

**No need to actually create this Pod.** Review the expected cases:

| Status | Likely cause | Where to inspect |
| --- | --- | --- |
| Admission `Forbidden/NotFound` | Invalid RuntimeClass reference, policy, or RBAC | API response + policy/audit |
| Pod `Pending`, no node selected | Node selector, taints, quota, or insufficient resources | Scheduler events, RuntimeClass scheduling |
| Pod `Pending` with sandbox creation errors | Missing handler on node, shim/runtime crash, KVM/guest issue | Kubelet events, operator-only CRI logs |
| Pod `Running` yet app errors | Syscall/ABI, network, filesystem, Secret projection | App logs, runtime metrics, compatibility tests |
| Runtime `Ready` yet no VM evidence | Wrong handler mapping or insufficient verification | Node CRI/VMM process/guest evidence |

Saying "`runtimeClassName` was set correctly" is insufficient to distinguish those four failure modes.

### 22.3. Safe Event Inspection

```bash
kubectl -n runtimeclass-lab describe pod sandbox-runtime-demo

kubectl -n runtimeclass-lab get events \
  --sort-by=.lastTimestamp
```

Read events only in the lab namespace; do not edit nodes or paste sensitive production outputs.

## 23. Lab E — Comparing Runtime Selection in Docker (Optional)

Docker has its own runtime selection mechanism and does not use Kubernetes `RuntimeClass` objects.

On a lab Docker host:

```bash
docker info --format '{{json .Runtimes}}'
docker info --format '{{.DefaultRuntime}}'
```

**Expected:** returns the list of runtimes registered with the Docker daemon and the default runtime. This is not the Kubernetes node CRI handler list unless the environment is configured symmetrically; never assume the two lists are identical.

If the **lab Docker daemon genuinely has `runsc` registered** and operator approval is granted:

```bash
docker run --rm \
  --runtime=runsc \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges=true \
  --read-only \
  alpine:3.21 sh -c '
    id
    echo "sandbox application started"
  '
```

If `runsc` is absent, **skip** the test; do not install runtimes on a shared host. For Kata or other runtimes, the Docker runtime name may differ and must follow the registered list.

**Never treat Docker `--runtime` as proof that Kubernetes Pods have switched runtimes.** Docker CLI flags, OCI runtime names, and Kubernetes CRI handlers configure runtime selection at distinct integration points.

## 24. Positive, Negative, and Inconclusive Test Matrix

A runtime-selection test suite needs clear oracles:

| ID | Scenario | Expectation and evidence |
| --- | --- | --- |
| RC-P-01 | Pod omitting class in normal lab namespace | Pod can run on default handler; do not infer `runc` without verification |
| RC-P-02 | Pod with verified sandbox class, scheduler selects valid node | Pod Ready; operator confirms real sandbox handler/VMM/Sentry |
| RC-P-03 | Sandboxed Pod complies with PSS Restricted | App process non-root, dropped caps, `NoNewPrivs` per implementation |
| RC-P-04 | Overhead declared; post-admission PodSpec reflects overhead | Scheduling/quota accounting reflects class value |
| RC-N-01 | Privileged Pod in Restricted namespace | Properly DENIED by PSA via server-side dry-run |
| RC-N-02 | Pod selector conflicts with RuntimeClass selector | Admission properly DENIES field conflict when class defines selector |
| RC-N-03 | Untrusted workload omits `runtimeClassName` | DENIED when **enterprise policy** mandates the class |
| RC-N-04 | Workload requests uninstalled handler | Must not silently fall back; alert error and investigate |
| RC-N-05 | Valid RuntimeClass name yet node lacks handler | Pod must not run as sandbox; must fail/remediate |
| RC-B-01 | App needs syscall unsupported by runtime | Classify as compatibility failure; do not drop isolation arbitrarily |
| RC-B-02 | Namespace label/policy altered | Detect drift, block unauthorized edits |
| RC-F-01 | KVM/VMM/CRI runtime unavailable | Fail per policy; never switch to a weaker runtime for availability |
| RC-F-02 | Lacking `get nodes` or `get runtimeclasses` permission | INCONCLUSIVE/NOT_RUN; do not demand admin needlessly |
| RC-F-03 | Pod accepted by API yet not Ready | Runtime operation unproven; inspect scheduler/kubelet/CRI |
| RC-F-04 | `crictl inspect` does not expose handler | UNKNOWN for boundary evidence; use runtime-specific verification |
| RC-F-05 | Lab lacks installed sandbox class | Optional SKIPPED; do not create a dummy handler |

**PASS standard:** not merely exit code `0`; requires evidence at the **right layer** plus fallback/bypass tests. For untrusted workloads, isolation is a security requirement, not a scheduler "hint."

## 25. Sandbox Security Limitations You Must Understand

Switching `RuntimeClass` does not automatically prevent:

- A workload from reading a validly mounted Secret volume.
- Misuse of a ServiceAccount token/Workload Identity via overly broad RBAC.
- Application-level RCE reading data the app is authorized to process.
- Egress to malicious endpoints if CNI/NetworkPolicy allows it.
- Tampered registry images or malware-laden base images without signature/provenance checks.
- Node root/CRI admin control of host runtimes or compromised cluster-admin privileges.
- Side-channel attacks and hypervisor/VMM/guest vulnerabilities.
- Weakened boundaries from misgranted hostPath, privileged devices, mounts, or sockets.
- App bugs from flawed parsing, authentication, or unsafe deserialization.
- Storage/data exposure via unauthorized shared CSI/PVCs.

**Defense in depth:** sandboxes reduce one attack-surface layer yet still require independent controls across API, networking, storage, identity, and supply chain.

## 26. RuntimeClass and Isolating Untrusted Users

A platform executing customer-submitted code can enforce:

1. Tenant workloads run **one Pod/sandbox** or group Pods along clear trust boundaries.
2. Default-deny egress, opening only required endpoints; no default access to metadata/cloud credentials.
3. Auto-mounted ServiceAccount tokens disabled if API access is unneeded.
4. Secret references restricted by Pod/tenant identity; never mount production credentials into untrusted runners.
5. Real CNI NetworkPolicy enforcement, CPU/memory/PIDs/ephemeral-storage quotas, and Job deadlines.
6. Dedicated node pools or dedicated clusters when cross-tenant/host risk must be reduced.
7. RuntimeClass enforced via admission; zero fallback to host-kernel runtimes.
8. Sandboxes/guests/kernels/CRI/images patched and updated on schedule.
9. Anomaly monitoring: egress, CPU pressure, process/syscall failures, sandbox restarts, and VM escapes.
10. Incident response capable of isolating nodes and revoking exposed credentials.

**Never rely on a sandbox to excuse placing a Kubernetes API admin token inside an untrusted Pod.** If that credential is mounted, the sandbox will let the process use it.

## 27. Safe Rollout: Canary, Rollout, and Rollback

### 27.1. Step-by-Step Rollout Process

1. Define the threat model and resource/SLO baselines.
2. Pick the candidate runtime and isolated node pool; verify the support matrix.
3. Benchmark real apps in a lab cluster across happy paths and failure/scale cases.
4. Install the handler via reviewed automation on canary nodes, never manual ad-hoc edits.
5. Create the RuntimeClass with verified scheduling and overhead.
6. Deploy a canary Pod/job, verifying end-to-end from PodSpec to CRI sandbox and guest/Sentry/VMM.
7. Test DNS, mTLS, CNI, CSI, Secret projections, container logs, termination, and startup.
8. Enable admission policies mandating `runtimeClassName` in target namespaces before broad rollout.
9. Roll out in batches, monitoring latency/cost/evictions/compatibility and canary rollbacks.
10. Govern exemptions/rollbacks **without accidentally lowering security tiers**.

### 27.2. Changing the Class on a Deployment Requires Rolling Out New Pods

Runtime selection lives in the PodSpec. You cannot rely on editing the `RuntimeClass` object to "hot-swap the runtime" of already-running processes. For a Deployment, updating `spec.template.spec.runtimeClassName` alters the template and normally triggers a rollout of new Pods.

Evaluate:

- PDBs, `maxUnavailable`/`maxSurge`, and capacity when each sandbox carries different overhead.
- Pod scheduling impacts from `nodeSelector`/taints.
- Image caching, registry auth, startup times, and readiness.
- Backward compatibility and data migration for stateful workloads.
- Whether the old node pool must be retained for approved rollbacks.

**Do not roll back untrusted workloads to the default runtime merely to recover SLOs quickly** if the threat model mandates a VM/user-space sandbox. Safe rollbacks include reverting to a prior sandbox runtime version, throttling traffic, or pausing jobs.

## 28. Debugging: Resolving Each Error at the Right Layer

| Symptom | Likely cause | Safe verification |
| --- | --- | --- |
| `kubectl get runtimeclass` lacks desired class | Class not created or read permission restricted | Check with admin/platform team |
| Pod `Forbidden` on create | RBAC, PSA, runtime-selection admission policy | Read error reason and policy ID |
| Pod `Pending` due to node selector | No matching node or insufficient capacity | RuntimeClass scheduling, node labels, events |
| Pod `Pending` due to taint | Missing toleration, taint/label mismatch | Inspect taints/tolerations with read permissions |
| `FailedCreatePodSandBox` | Missing handler, shim crash, guest image/KVM, CRI failure | Kubelet events, node-operator CRI logs |
| Container starts then exits | App syscall/ABI/filesystem/network incompatibility | Container logs, runtime-specific debugging |
| Pod Ready yet wrong sandbox | Misconfigured handler mapping or insufficient verification | Node/CRI/VMM/Sentry evidence |
| PVC mount fails | Incompatible CSI/guest/virtiofs/permissions | CSI events, safe storage tests |
| Mesh sidecar fails | Network redirects, iptables/syscall assumptions | Proxy logs, CNI, mTLS handshakes |
| Latency increases | Startup overhead, guest memory, storage proxy/network stack | p95/p99 benchmarks, profiling |
| Overhead missing | Class omits overhead or different admission config | RuntimeClass object, post-admission PodSpec |
| OOM/evictions rise | Understated overhead, memory pressure, guest overhead | Node metrics, quotas/cgroups |
| `kubectl exec` fails | RBAC, sandbox debug limits, or distroless image lacks shell | `can-i`, events; never run privileged |
| Runtime handler breaks after node upgrade | CRI/runtime version incompatibility | Canary upgrades, operator rollback |
| Class deleted while Pods still run | Cluster config drift, future Pod failures | Inventory and RuntimeClass lifecycle protection |
| Policy enforces class yet controller fails | Wrong scope/mutation order/namespace | Admission audits, PolicyBindings, rendered Pods |

**Never default to fixing issues with `privileged: true`, `hostNetwork: true`, `hostPath`, or disabling seccomp.** Such changes severely diminish the value of the sandbox layer.

## 29. Monitoring and Evidence to Prove Runtime Selection Is Effective

### 29.1. Three Layers of Evidence

- **Intent/Git:** Which RuntimeClass, image digest, and policies do Deployment/Pod templates intend to use?
- **API/scheduler:** Does the post-admission PodSpec contain `runtimeClassName`/`overhead`/nodeName, and does RuntimeClass specify handler/scheduling?
- **Node/CRI/runtime:** Which handler did CRI actually instantiate, which VMM/Sentry/guest version is running, and is the runtime process healthy?

Collect evidence across multiple layers; checking an annotation/label like `security.example.com/sandbox=true` alone is insufficient.

### 29.2. Useful Alerts

- Untrusted workload omits or uses the wrong `runtimeClassName`.
- RuntimeClass `handler` modified or object deleted.
- Node stripped of sandbox label yet still accepts sensitive workloads.
- Sandboxed Pod scheduled onto an operator-unverified node.
- Spike in missing handler/`FailedCreatePodSandBox` errors.
- KVM/guest/VMM/runtime shim crashes or abnormal sandbox startup times.
- Workload requesting privileged/hostPath/hostNetwork in sandbox pools.
- Rising overhead/quota mismatches and memory pressure.
- Pods falling back to default runtime in violation of policy.
- CI/CD applying Deployment templates inconsistent with runtime policy.
- Delayed node/CRI/runtime patches or unaddressed new security advisories.

Audit logs/API events and runtime-specific metrics must be access-controlled, retained properly, and avoid logging Secret values. Monitoring agents often hold high node privileges; they too require supply-chain and runtime isolation reviews.

## 30. Storage, Secret, and Networking Safety When Choosing Sandboxes

### 30.1. Storage

Sandbox runtimes can add filesystem proxies, virtiofs, guest mounts, or other paths. Check:

- PVC/CSI support under actual volume modes, filesystems, and permissions.
- `fsGroup`, mount ownership, `readOnly` flags, `subPath`, and Secret rotation.
- Sync/durability/`fsync` for stateful workloads, not merely successful file creation.
- Backup/restore across sandbox restarts or node reboots.
- HostPath, Unix sockets, and device mounts: never accidentally breach sandbox boundaries.
- Ephemeral storage/`emptyDir` accounting and cleanup upon sandbox teardown.

### 30.2. Networking

CNI and sandbox networking integrations must preserve:

- DNS service discovery, ClusterIP, TCP/UDP, and network egress.
- Actual dataplane NetworkPolicy enforcement, not just API object existence.
- Service mesh sidecar startup, iptables redirects, mTLS peer identities, and health probes.
- IPv6/dual-stack, MTU, connection tracking, and network performance.
- Metadata endpoint/cloud credential isolation and egress controls.

A gVisor netstack or VM virtual NIC can behave differently from the host-kernel stack; run real connectivity tests.

### 30.3. Identity and Secrets

- RuntimeClass does not authenticate applications to databases or cloud providers.
- Workload Identity/ServiceAccount tokens need dedicated scopes, audiences, TTLs, and RBAC.
- Never give tenant workloads permission to create Pods referencing arbitrary production Secrets in the same namespace.
- Even when a VM isolates the host well, user code inside the VM can read any Secret granted to it.
- Keys/KMS, backups, logs, and credential rotation remain part of the threat model.

## 31. Responding to Sandbox Runtime Incidents or Suspected Escapes

If a sandbox is suspected of misconfiguration or compromised isolation:

1. **Identify scope:** RuntimeClass, handler, node pools, runtime versions, image digests, running workloads/tenants.
2. **Stop the source of risk:** pause scheduling/promotions for sensitive workloads per policy; never fall back to default.
3. **Preserve evidence:** Kubernetes API/audits, events, node CRI/sandbox metadata, guest/VMM/Sentry logs, and handler/config change timelines.
4. **Check tenant credential exposure:** Secret mounts, projected SA tokens, cloud metadata credentials, and external APIs.
5. **Isolate nodes if needed:** cordon/drain/reprovision per IR runbook; prioritize forensic preservation before deletion.
6. **Patch and remediate configs:** runtime shim/VMM/guest kernel/host kernel/containerd along with admission bindings and NodeRestriction/labels.
7. **Rotate credentials:** whenever tokens/private keys may have been read, revoke at the issuer/provider rather than merely deleting Pods.
8. **Restore at the right tier:** canary a verified sandbox version with runtime-specific evidence and positive/negative tests.
9. **Notify and postmortem:** risk assessment, owner/tenant impact, rollback, and remediation decisions.
10. **Add regressions:** tests catching class mismatches, missing handlers, policy bypasses, or overhead-induced outages.

**Never declare an incident resolved merely because Pods return to Ready.** Prove the class and handler actually ran, defenses hold, and privileges/credentials are properly restored.

## 32. Production RuntimeClass Implementation Checklist

### Design and Threat Model

- [ ] Workloads classified by code origin, trust level, Secret/network access, and multi-tenant risk.
- [ ] Rationale documented for choosing runc/gVisor/Kata or dedicated nodes/clusters, not marketing names.
- [ ] Trust model covers kubelet, CRI, host kernel, guest/VMM/Sentry, CNI/CSI, operators, and cloud credentials.
- [ ] Patching and SBOM/provenance/signature plans exist for runtime components and images.

### RuntimeClass, Nodes, and Scheduling

- [ ] Actual handler installed/verified on every node eligible to receive Pods under the RuntimeClass.
- [ ] RuntimeClass object managed exclusively by platform admins; tenants cannot alter handlers.
- [ ] Node labels attesting runtime support managed by a trusted party; node selectors align.
- [ ] Taints/tolerations applied accurately without mistaking tolerations for placement guarantees.
- [ ] Direct `spec.nodeName`/custom scheduler bypasses controlled if relevant to the threat model.
- [ ] `podFixed` overhead measured, updated, and factored into quotas/capacity/scheduling.
- [ ] Zero silent fallback to the default handler on runtime failure.

### Pods and Supply Chain

- [ ] PodSpec `runtimeClassName` mandated for untrusted workloads via admission policy.
- [ ] PSS Restricted/Baseline, non-root, drop ALL, APE=false, and seccomp/LSMs still enforced.
- [ ] Init/sidecar/ephemeral containers and Secret mounts reviewed within the same Pod sandbox.
- [ ] Registry/image digest/signature/SBOM/provenance/CVE checks enforced independently of runtime.
- [ ] ServiceAccounts, projected tokens, network egress, and Secret reference policies minimized.
- [ ] No runtime sockets/sensitive hostPaths mounted just to work around sandbox limitations.

### Compatibility and Operations

- [ ] Canary tests cover syscalls, filesystems, CSI/PVCs, CNI/networking, DNS, meshes, logs, monitoring, and termination.
- [ ] Performance baselines measured for p95/p99 latency, startup, memory, CPU, density, and resource overhead.
- [ ] Runtime failure events, guest/VMM/Sentry/shim health, and policy drift monitored.
- [ ] Node upgrades and rollbacks rehearsed with adequate spare capacity.
- [ ] Operators know how to collect API vs. node/CRI evidence and handle INCONCLUSIVE cases.
- [ ] Runbooks exist for sandbox/guest/node incidents, credential exposure, and isolation downgrades.

## 33. Self-Check Questions

1. How do `RuntimeClass` and `spec.runtimeClassName` differ?
2. Which component does `handler` in RuntimeClass reference?
3. Does creating a RuntimeClass object automatically install gVisor/Kata on nodes?
4. Does a Pod omitting `runtimeClassName` always run under `runc`?
5. Does gVisor protect via a user-space application kernel or a traditional Linux guest VM?
6. True or false: Kata protects via a sandbox VM with a guest kernel?
7. Why can't `kubectl get runtimeclass` alone prove the handler is installed on all nodes?
8. How do `scheduling.nodeSelector` and `tolerations` differ in effect?
9. What usually happens when RuntimeClass's node selector conflicts with the Pod's selector?
10. Why are `tolerations` insufficient to force a Pod onto the sandbox node pool?
11. What is a 150m/128Mi Pod overhead used for? Does it allocate physical memory?
12. Two containers each request 100m CPU and 64Mi; overhead is 150m/128Mi. What is the simple total scheduling request?
13. True or false: RuntimeClass protects mounted Secrets from the process using them?
14. Why are `runAsNonRoot`, `allowPrivilegeEscalation: false`, and dropping ALL still needed on gVisor/Kata?
15. Which mechanism can block a Deployment omitting `runtimeClassName` in an untrusted namespace?
16. When a node lacks the runtime handler, should an untrusted code job fall back to default?
17. Does a `Ready` Pod with `runtimeClassName=sandbox-vm` suffice to prove VM/Kata execution?
18. Which CI tests can detect dropped `runtimeClassName` fields?
19. When sandboxing breaks CSI/PVC compatibility, what is safer than making the Pod `privileged`?
20. Does updating the class on a Deployment immediately move already-running containers to the new runtime?

**Hints:** (1) cluster-scoped object vs. Pod reference field; (2) CRI runtime configuration on the node; (3) no; (4) no, default handler depends on CRI; (5) user-space application kernel; (6) true in the VM-backed model; (7) API metadata does not prove node installation; (8) filtering nodes vs. permitting taint tolerance; (9) likely rejected by admission; (10) tolerations do not force node placement; (11) scheduling/quota/cgroup accounting, does not provision hardware resources; (12) 350m CPU / 256Mi; (13) false; (14) defense in depth, apps still hold privileges inside guests/sandboxes; (15) ValidatingAdmissionPolicy/webhook or policy engine; (16) no, when isolation is a requirement; (17) no, requires node/CRI/VMM/Sentry evidence; (18) manifest unit + positive/negative admission tests; (19) review storage integration/runtime support or segregate the workload; (20) no, requires rolling out new Pods.

## 34. References and Standard Resources

Consult documentation for your exact **Kubernetes/CRI/runtime version** before applying to production:

- [Kubernetes: RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/) — API, handlers, scheduling, and runtime selection.
- [Kubernetes: RuntimeClass API Reference](https://kubernetes.io/docs/reference/kubernetes-api/node/runtime-class-v1/) — schema for `handler`, `overhead`, and `scheduling`.
- [Kubernetes: Pod Overhead](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-overhead/) — CPU/memory accounting and admission.
- [Kubernetes: Container Runtimes](https://kubernetes.io/docs/setup/production-environment/container-runtimes/) — kubelet/CRI/node runtime requirements.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — `securityContext` hardening still required.
- [Kubernetes: Scheduling and Node Assignment](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, node labels, and placement.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — policy-based Pod validation/mutation.
- [gVisor: Introduction to Security](https://gvisor.dev/docs/architecture_guide/intro/) — Sentry and host kernel boundary.
- [gVisor: Containerd Quick Start](https://gvisor.dev/docs/user_guide/containerd/quick_start/) — principles of configuring handlers with containerd by version.
- [gVisor: Compatibility](https://gvisor.dev/docs/compatibility/) — checking Linux ABI/features and limitations.
- [Kata Containers: Virtualization Design](https://kata-containers.github.io/kata-containers/design/virtualization/) — guest VM/VMM and CRI integration.
- [Kata Containers: Installation/RuntimeClass documentation](https://github.com/kata-containers/kata-containers/tree/main/docs) — matching runtime handler names, VMMs, versions, and prerequisites.
- [OCI Runtime Specification](https://github.com/opencontainers/runtime-spec) — OCI runtime model and process isolation.

**Note:** RuntimeClass names like `sandbox-vm` and overhead numbers like 150m/128Mi in this lesson are **illustrative**, not built-in Kubernetes defaults or performance guarantees for gVisor/Kata.

## 35. Key Takeaways

**RuntimeClass is a switch for selecting a Pod's runtime configuration, not magic that installs a sandbox or certifies security.** Select runtimes by threat model, compatibility, and cost: `runc` relies on Linux kernel isolation, gVisor moves much of the Linux API into a userspace application kernel, and Kata typically adds a VM guest kernel. Proper sandboxing requires preparing handlers on nodes, configuring RuntimeClass scheduling/overhead, enforcing `runtimeClassName` on sensitive workloads, and verifying **from PodSpec through CRI down to the live sandbox runtime**. At the same time, Pod Security, image trust, Secret/RBAC limits, network policies, monitoring, canarying, rollbacks, and never falling back to a weaker isolation tier when security requirements are breached remain mandatory.
