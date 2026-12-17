# GPU Workloads, Accelerators, and Privilege Requirements

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — Container security across image design, build, distribution, vulnerability scanning, SBOMs, registry protection, Linux privilege restriction, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Specialized Environments.  
> **Focus:** Separating **GPU application** privileges from **driver, device, runtime, and node management components**; allocating accelerators in Kubernetes without abusing `privileged` or indiscriminately mounting `/dev`/hostPath; limiting cross-workload data exposure risks; and building practical verification.  
> **Lab Principle:** Examples use synthetic namespace `gpu-lab`, registry `registry.example.invalid`, images, node labels, GPU devices, and paths. Run state-changing commands only in authorized learning environments; never apply privileged Pods, device passthrough, taint edits, or driver restarts on production nodes.

## 1. Opening Scenario: To Use a GPU, Does an App Need `privileged: true`?

An ML team migrates an image-inference system from bare-metal machines to Kubernetes. They already have a signed, vulnerability-scanned application image. When the Pod fails to find a GPU, the team proposes:

```yaml
# UNSAFE EXAMPLE — never deploy as-is.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-gpu-workload
  namespace: gpu-lab
spec:
  hostPID: true
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      securityContext:
        privileged: true
      volumeMounts:
        - name: devices
          mountPath: /dev
  volumes:
    - name: devices
      hostPath:
        path: /dev
```

This workaround may let certain libraries "see the device," yet trades away far too much privilege. The container gains exposure to unrelated device nodes, host processes, and node resources outside actual needs, while defeating Pod Security Baseline/Restricted protections.

**Short answer:** Running GPU compute **does not mean the application must run privileged**. In a properly managed Kubernetes environment, drivers/runtimes and a **device plugin or compatible resource allocation mechanism** are configured so Pods request accelerators via standard APIs. Certain **infrastructure** components genuinely require elevated host rights to install/manage drivers or GPUs; those must be isolated, governed, and audited separately.

### 1.1. Practical Questions

1. Where do GPU device nodes come from; who grants a container access?
2. How does the scheduler see accelerator resources?
3. How do kernel-level drivers differ from CUDA/ROCm libraries inside the image?
4. Does `nvidia.com/gpu: 1` mean a GPU is "exclusively owned by one tenant"?
5. How strong are Multi-Instance GPU (MIG), vGPU, or time-slicing security boundaries?
6. Can the same GPU retain model weights, training data, or another tenant's data?
7. Which daemons genuinely require privileged mode, and who is allowed to update them?
8. If the device plugin reports GPUs yet the app still fails to run, which layer needs fixing?
9. When a GPU node is compromised, can you trust data and driver state?
10. What evidence is required to declare a GPU environment production-ready?

## 2. Learning Objectives and Passing Criteria

After this lesson, learners can:

- Describe the GPU stack from hardware, firmware, kernel driver, container runtime, and device plugin up to Pod/container.
- Distinguish GPU workload Pods from GPU driver installers, Operators, plugins, telemetry agents, and node administration.
- Explain **extended resources** like `nvidia.com/gpu` as a vendor-specific example; understand requests/limits and integer allocation rules.
- Compare traditional device plugins, Container Device Interface (CDI), and Dynamic Resource Allocation (DRA) at an architectural level.
- Explain why GPUs are not automatically safe multi-tenant shared resources when relying solely on CPU/memory quotas.
- Evaluate MIG, vGPU, GPU time-slicing, Multi-Process Service (MPS), and limits by vendor/model/driver.
- Author GPU Pods/Jobs with least-privilege `securityContext`, trusted image sources, and appropriate ServiceAccounts.
- Design dedicated GPU node pools, taints/affinity, trusted labels, and admission authorization.
- Verify GPU device access, Linux `/dev` nodes, device cgroups, runtime hooks/CDI, and limits of container security settings.
- Protect host drivers, GPU Operator/DaemonSets, and plugin/firmware updates.
- Assess risks across IAM, secrets, model weights, datasets, network/storage, and attack surfaces from CUDA libraries.
- Distinguish scheduler Pending, device allocation, image pull, driver ABI, OOM, ECC/Xid/health, and application errors.
- Organize safe read-only labs, manifest reviews, negative policy tests, and incident drills.
- Build checklists, acceptance evidence, and GO/HOLD/ISOLATE/ROLLBACK decisions.

### 2.1. Critical Boundary

**"Pod allocated a GPU" does not prove "Pod is secure," "exclusive GPU," "GPU memory was scrubbed," "model cannot be read," or "driver components need no host rights."** Any isolation claim must be tied to the GPU model, partition mode, driver/runtime, kernel/firmware, node architecture, and real testing.

## 3. End-to-End Architecture: Who Actually Touches the GPU?

```mermaid
flowchart TD
    Code["ML source, model, dependencies"]
    CI["Protected CI: build, SBOM, scan, sign"]
    Registry["Approved registry + immutable digest"]
    API["Kubernetes API / admission / RBAC"]
    Sched["Scheduler + accelerator resource inventory"]
    Node["Hardened GPU node / node pool"]
    Driver["Firmware + kernel driver + user-space driver ABI"]
    Plugin["Device plugin / DRA driver / allocation mechanism"]
    Runtime["Kubelet + CRI + CDI / vendor runtime"]
    Pod["Non-privileged GPU application Pod"]
    Observe["GPU telemetry + runtime audit + incident response"]
    Code --> CI --> Registry --> API --> Sched --> Node
    Driver --> Node
    Plugin --> Sched
    Plugin --> Runtime
    Node --> Runtime --> Pod --> Observe
```

### 3.1. Host-Level Components

Kernel drivers interact with PCIe hardware, memory management, and device nodes. Node bootstrapping, vendor driver installers, firmware management, or the GPU Operator may run with elevated host privileges. This layer can affect every GPU-using Pod on the node.

### 3.2. Kubernetes-Level Components

Device plugins register resources or DRA mechanisms support requesting/allocating accelerators for workloads via appropriate APIs. The scheduler evaluates availability; kubelet/runtime prepares device access for the container. This may involve CDI descriptors, device mappings, driver mounts, or vendor-specific runtime integration.

### 3.3. Application-Level Components

The app image contains the application binary, framework (PyTorch, TensorFlow, etc.), user-space libraries, and runtime-compatible model artifacts. The app can run as a non-root UID without `privileged` once drivers/plugins/runtime and device access are configured properly.

### 3.4. What Is Not Included in "GPU resource=1"?

A GPU resource request does not verify signatures, grant valid API permissions, configure NetworkPolicies, enforce disk encryption, guarantee the accelerator was scrubbed of prior data, or provide hypervisor-grade isolation.

## 4. Threat Model: Powerful Hardware Means New Attack Surfaces

| Asset | Exposure path | Risk | Additional controls |
|---|---|---|---|
| Kernel GPU driver | Device ioctls and host kernel modules | Driver vulnerability, host compromise | Driver patching/signatures, node isolation, minimal device access |
| GPU device memory | Context/memory reuse, partitioning | Data remnants/cross-tenant exposure | Vendor isolation guarantees, reset/scrub policy, no unsafe sharing |
| Model weights | Container image, PVC, RAM/GPU memory | Intellectual property/data theft | KMS, scoped identity, encrypted storage, networking |
| Training data | Data loaders, datasets, object stores | Exfiltration, leakage | Data minimization, IAM, egress controls |
| GPU Operator/plugin | Privileged DaemonSets, node runtime | Host-level pivot | Protected image/provenance, RBAC, admission, auditing |
| Device nodes | `/dev` GPU/control devices | Device misuse/cross-workload access | Device plugin/CDI, cgroup/device policy, no arbitrary `hostPath` |
| PCIe/IOMMU/DMA | Device passthrough | Host/memory isolation failure | IOMMU, trusted firmware/hardware, virtualization controls |
| GPU telemetry | Metrics, process information | Tenant metadata leakage | Scoped dashboards/logging, minimal process exposure |
| Build pipeline | CUDA/ROCm native deps, base images | Malicious libraries or signed artifact poisoning | Supply-chain gates and reproducible evidence |
| Node credentials | Registry tokens, cloud instance roles | Lateral movement, data exfiltration | Workload identity, metadata protections, least privilege |

### 4.1. Adversaries to Distinguish

- **Untrusted model job:** executes arbitrary Python/native kernels on the GPU node.
- **Compromised application:** RCE via inference API, issuing driver ioctls directly.
- **Malicious tenant:** attempts co-location to read leftover data or attack a shared GPU.
- **Compromised GPU plugin/driver:** holds node-level or broader privileges than an application.
- **Insider/platform actor:** authorized to alter GPU device plugins, NodePools, privileged DaemonSets, or firmware.
- **Supply-chain attacker:** tampers with driver images, CUDA bases, model artifacts, training packages, or CI publisher identities.

### 4.2. Questions to Assess Before Using GPU Sharing

Do tenants trust one another? Are PII or confidential models stored in GPU memory? What hardware partitioning guarantees isolation? How is reset/scrub verified? Are shared drivers patched? If the answer is "unknown," do not pick time-slicing merely for better utilization.

## 5. Accelerator Types and Controls Requiring Dedicated Review

"GPU workloads" are just one example of accelerators in Kubernetes.

| Device group | Common usage mechanism | Security aspects to review |
|---|---|---|
| NVIDIA GPU | Vendor driver, device plugin/CDI, CUDA, GPU Operator | Driver/firmware, MIG/time-slicing, GPU telemetry |
| AMD GPU | Vendor driver/plugin, ROCm | ROCm/host compatibility, device access, plugin rights |
| Intel GPU | Device plugin/driver, oneAPI/Level Zero | Vendor-specific access, firmware and metrics |
| Google TPU / managed accelerators | Cloud/provider plugin, runtime, special scheduling | Identity, quotas, topology, provider isolation guarantees |
| FPGA | Device plugin, board tools, bitstream programming | Signed bitstreams, programmable hardware trust, host device access |
| Specialized inference ASIC | Vendor resource/provider runtime | Firmware, device API, debug/admin interfaces |
| SR-IOV device/vNIC or RDMA NIC | Device plugins or network operators, VF/VFIO | IOMMU isolation, network segmentation, host DMA and privileges |
| Virtual GPUs | Hypervisor/provider-specific vGPU | Isolation licensing/implementation, management plane trust |

Do not apply every GPU example mechanically to TPUs/FPGAs. `nvidia.com/gpu` is simply a common extended resource name when using the NVIDIA plugin; for other devices, check resource names, allocation, and runtimes per installed vendor/plugin.

### 5.1. Programmable Hardware Carries Low-Level Software Risks

GPU/FPGA accelerators have firmware and kernel-level drivers, meaning an attack starting in app code can traverse user-space libraries down into ioctls/drivers and affect the host. This is why **host driver privileges** must be governed like sensitive infrastructure.

## 6. Kernel Driver, User-Space Libraries, and Frameworks: Three Separate Layers

### 6.1. Kernel Driver on the Node

Many GPU architectures require kernel driver modules and `/dev/...` device nodes on the **host**. App containers should not load kernel modules or administer the kernel just to run ML inference. Drivers must be installed by a platform workflow with signed/verified packages, compatibility testing, patching, rollback, and auditing.

### 6.2. User-Space Libraries in the Image

Images normally carry frameworks and user-space libraries compatible with the host driver. The "CUDA toolkit version in the image" does not necessarily match the node kernel driver version; compatibility depends on vendor/driver/runtime support matrices. Never work around API/ABI mismatches by enabling `privileged` mode.

### 6.3. Runtime Integration

Kubelet/CRI and device allocation integration supply matching devices/driver mounts. CDI can describe how the runtime configures devices for a container. Some legacy setups rely on vendor-specific OCI hooks; review differences and never execute hooks from untrusted images.

### 6.4. Versions to Capture in Evidence

- Node OS/kernel build.
- GPU model, firmware, partition mode.
- Host driver version and vendor stack.
- Device plugin/Operator version and configuration.
- Container runtime/CRI/CDI integration.
- Image digest, CUDA/ROCm/framework versions.
- Kubernetes API/kubelet version.
- Pod request, allocation result, actual node/GPU mapping.

## 7. Device Plugin API: From Hardware to Extended Resources

In the traditional device plugin model, a plugin running on the node registers supported device resources with kubelet, reports health/availability, and participates in allocation when containers request them. Kubelet advertises resource counts under the plugin's resource name in Node `capacity`/`allocatable`.

### 7.1. What Does the Node See?

Example once the platform installs a compatible device plugin:

```text
status.capacity:
  nvidia.com/gpu: "4"
status.allocatable:
  nvidia.com/gpu: "4"
```

This is a **resource count**, not proof of 4×100% dedicated GPU memory, tenant isolation, or physical accelerator count under sharing/partition configs.

### 7.2. Resource Names Are a Policy Surface

Kubernetes allows vendor-defined extended resource names. Names like `nvidia.com/gpu`, MIG resource names, accelerator-class names, or DRA resource claims carry semantics dictated by the plugin/provider. Never rely on a resource name alone to assert safe isolation without inspecting plugin configuration.

### 7.3. Role of `Allocate`

When kubelet allocates a device, the plugin can return device mappings, mounts, environment variables, CDI devices, and required data per API/driver. Consequently, the plugin is also **a trusted link** determining which slice of the node a Pod can access.

### 7.4. What Kubelet/Plugins Do Not Automatically Guarantee

They do not guarantee trusted firmware, GPU data scrubbing, IOMMU isolation, non-root apps, signed models, or blocking node-admin principals from touching drivers/devices.

## 8. Requesting GPUs in Pods: `requests`/`limits` and Scheduling

For standard GPU extended resources, Kubernetes requires integer quantities and allocates limits per plugin. For `nvidia.com/gpu`, it is common to specify `limits`; Kubernetes defaults `requests` to match when `requests` is omitted. When both are set, they must be equal for GPU extended resources under applicable semantics.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-batch-example
  namespace: gpu-lab
spec:
  containers:
    - name: worker
      image: registry.example.invalid/ml/worker@sha256:<approved-digest>
      resources:
        requests:
          cpu: "1"
          memory: 2Gi
          nvidia.com/gpu: "1"
        limits:
          memory: 4Gi
          nvidia.com/gpu: "1"
```

This template is a **structural example** unfit for production security; the placeholder image digest is invalid. A Pod granted `nvidia.com/gpu: "1"` still needs proper plugins/runtime/drivers, secrets, IAM, service account, image trust, and hardening.

### 8.1. One GPU Resource Is Not "One Percent of a GPU"

Requesting `1` does not mean 1%/10% compute or set a GPU VRAM quota. If the cluster uses time-slicing/MIG, `1` may correspond to a physical GPU, a slice/profile, or a shared resource advertised by vendor config.

### 8.2. Integer Allocation and Quotas

Extended resources are normally integers; fractional requests like `0.5 nvidia.com/gpu` are unsupported in the basic device plugin model. Sharing a GPU requires vetted vendor-specific mechanisms such as MIG, MPS, vGPU, time-slicing, or appropriate DRA features.

### 8.3. CPU, RAM, and Ephemeral Storage Also Matter

GPU Pods consume CPU for data loading, host RAM, network I/O, and local disk. Free GPUs alone will not schedule a Pod if CPU/memory, node affinity, taints, storage topology, or quotas are unmet.

## 9. Device Layer: `/dev`, Device Cgroups, Namespaces, and Linux Limits

### 9.1. GPU Device Nodes Are Sensitive Entry Points

On Linux, GPU stacks typically expose vendor-specific device nodes such as `/dev/nvidia*`, `/dev/dri/*`, or `/dev/kfd`. Paths vary by vendor, and not every node should be exposed to applications.

### 9.2. Never Mount the Entire `/dev`

Mounting host `/dev` into a container (especially read-write) can expose many unrelated devices: disks, input devices, hardware controls, runtime interfaces. Even `readOnly` `hostPath` can leak information or undesirable device semantics; never use it as a "quick" path to GPU access.

### 9.3. Device Cgroups and Runtime

Linux device access is governed by cgroups/LSM/runtime policies and device node permissions; plugins/runtimes inject only allocated devices into the container. **A device appearing in `/dev` does not prove every ioctl/operation is safe or that user-space cannot exploit the driver.**

### 9.4. `privileged: true` Is a Major Over-Privilege Step

Privileged containers typically receive broad host/device/capability privileges and bypass isolation restrictions. For running inference, this vastly exceeds requirements. Maintain strict separation between "GPU workload needs access to allocated device" and "node operator needs to repair drivers."

## 10. Distinguishing Privilege Needs Across App, Plugin, and Driver Management

| Component | Typical permissions to review | Should it be Privileged? |
|---|---|---|
| ML inference/batch application | Access allocated GPU, model/data, network service | **Not by default** |
| GPU device plugin | Host GPU discovery, kubelet socket, device metadata | May need host mounts/permissions; vendor/config-specific |
| Driver installer/operator | Load kernel modules, read/write node files | May need high host rights during admin phase |
| GPU metrics exporter | Read GPU telemetry/process data | Minimize permissions; not privileged by default |
| GPU reset/diagnostics agent | Manage device/node state | Sensitive privilege; JIT/approved node workflow |
| Node administrator | OS/kernel/firmware/driver updates | Node privilege; isolated from app tenants |
| Model publisher CI | Build, sign, push images/models | Needs no host GPU privilege unless specific test runner |
| Application developer | Create/update workloads in namespace | Must not arbitrarily edit Node/Operator policies |

### 10.1. Least-Privilege Architecture

Node drivers/Operators form a high-trust boundary that only platform owners may deploy/update. ML apps receive a **GPU resource** and explicit data permissions, not node-admin access.

### 10.2. Block Privilege Escalation Paths

App developers must not switch their ServiceAccount to a platform service account, patch the device plugin DaemonSet, add `hostPath`/`privileged`, set protected `nodeName`/tolerations, or request device admin features unless permitted by policy.

### 10.3. Do Not Assume "Plugins Must Be Privileged" for Every Vendor

Some plugins use `hostPath`/kubelet sockets/permissions and may run under specialized configs; exact implementations vary by vendor, distribution, CDI/DRA, and version. Inspect official manifests and trim permissions for your actual deployment rather than copying privileged DaemonSets from random blog posts.
## 11. Container Device Interface (CDI): Describing Devices to Runtimes

**Container Device Interface (CDI)** is a standardized specification supported by compliant runtimes to configure device nodes, mounts, and environment variables more structurally than custom hooks. CDI **is not a security policy itself**, but a device integration mechanism.

### 11.1. Which Layer Does CDI Address?

A device plugin or DRA driver identifies an allocated device; the runtime needs to know which device nodes, mounts, and driver libraries correspond to it. CDI represents that runtime configuration across compatible CRI/runtime/vendor stacks.

### 11.2. Trust Points

- Who generates/updates CDI spec files on the node?
- Can those files specify unintended mount paths or device access?
- Which CDI specs is the node runtime permitted to read and apply?
- Are vendor plugins allowed to write to the host CDI directory?
- Is there validation/auditing when CDI specs change?
- Do returned CDI devices truly match the device allocated to the Pod?

### 11.3. Never Let Apps Manage Host CDI Specs

Application containers have no reason to mount host runtime configs or CDI paths to modify device definitions. Leave management to the platform/device allocation layer, restrict Node/DaemonSet writes, and audit change history.

### 11.4. Check Version Compatibility

CDI support depends on the container runtime, CRI integration, device plugin API/driver, and vendor tooling. Never see "CDI enabled" and assume workloads will receive GPUs or proper isolation automatically.

## 12. Dynamic Resource Allocation (DRA): Richer Device Modeling

Kubernetes provides **Dynamic Resource Allocation (DRA)** to manage complex devices via `ResourceClaim`/`ResourceSlice`/`DeviceClass` models and matching drivers alongside traditional device plugin extended resources. API names, stability, and configuration evolve across Kubernetes versions: always check docs for your running cluster.

### 12.1. What Differs in DRA

Resource requests can express attributes, capabilities, topology, and richer device selection policies than a bare integer like `nvidia.com/gpu: 1`. DRA typically involves a dedicated driver/operator publishing devices and handling `prepare`/`unprepare` for workloads.

### 12.2. DRA Is Not a Security Sandbox

A successful `ResourceClaim` proves neither tenant isolation, scrubbed GPU memory, nor CVE-free drivers. Security controls still require device access restrictions, node trust, admission policies, image verification, model/secrets handling, and runtime telemetry.

### 12.3. Claim Creation/Edit Rights Have Security Impact

If an untrusted user can request specialized device classes or manipulate `ResourceClaims`, they may claim unsuitable devices or exhaust sensitive pools. Control RBAC on DRA resources, namespace placement, class/driver policies, and quotas where supported.

### 12.4. Do Not Copy DRA YAML from Other Versions

DRA APIs have evolved across several Kubernetes releases; a `resource.k8s.io` example from an older release may fail on a newer cluster. In this lesson, DRA is covered architecturally; when deploying, use **manifests/schemas confirmed for your vendor and Kubernetes release** and test in a sandbox.

### 12.5. Device Plugin vs. DRA

| Question | Device plugin extended resource | DRA |
|---|---|---|
| Only need to request GPU count | Often simpler with supported plugins | Viable yet adds configuration |
| Need attribute/feature selection | Limited by plugin/resource naming | DRA offers richer selection modeling |
| Mature vendor plugin available | Operational advantage | Requires specific DRA driver support |
| Cluster API support level | Check plugin/kubelet/CRI | Check Kubernetes API feature/stability |
| Isolation guarantees | Not guaranteed automatically | Also not guaranteed automatically |
| Audit/authorization | Requires admission/RBAC | Requires added policies on claims/classes/drivers |

## 13. GPU Operator, Driver DaemonSets, and Managing Infrastructure Privileges

Many platforms use the GPU Operator or equivalent tooling to automate installing drivers, device plugins, container toolkits, monitoring/exporters, and feature discovery. Some Operator workloads use host mounts, privileged settings, kernel module operations, or broad Node/DaemonSet permissions.

### 13.1. Why Operators Deserve Node-Admin Scrutiny

A DaemonSet installing/changing drivers can alter kernel state, system libraries, device nodes, container runtime configs, and other Pods on the node. If an attacker replaces the image or config of a privileged agent, the impact exceeds a single ML application container.

### 13.2. Minimum Controls

- Install the Operator from a trusted publisher; pin image digests where workflow permits.
- Verify signatures/provenance/SBOMs/CVEs for operator/driver/plugin images.
- Enforce minimal RBAC for controllers and DaemonSets.
- Bound `hostPath`, `hostPID`, `hostNetwork`, and `privileged` strictly to proven needs.
- Never grant application teams rights to patch operator/driver images or runtime hooks.
- Maintain node security baselines, kernel versions, and Secure Boot/module signing where supported.
- Restrict network egress to approved registry/vendor/control-plane endpoints.
- Audit changes to CRDs, Node labels, taints, DaemonSet templates, and runtime configs.
- Keep tested driver rollbacks, canary node pools, and recovery images.
- Never log raw cloud tokens, registry credentials, or model secrets.

### 13.3. Namespace Separation

GPU apps can live in `ml-prod` under PSS Restricted; privileged Operator/driver agents belong in `gpu-system` or a separately governed system namespace. Never co-locate apps and privileged node managers in one namespace just for convenience.

### 13.4. PSA Exemptions Must Not Bleed into Applications

If a node driver agent truly needs `hostPath`/`privileged`, use a system namespace or scoped exemption with an owner and review. Never switch an entire application namespace to `enforce=privileged`, as every tenant Pod in that namespace could then demand host privileges unless blocked elsewhere.

## 14. Pod Security Standards with Accelerators

**Pod Security Standards (PSS)** remain a key protective layer for GPU applications.

- **Baseline** blocks many dangerous host-access settings, e.g., `privileged: true`, host namespaces, direct `hostPath`, and excessive capabilities.
- **Restricted** adds Linux non-root, no privilege escalation, `drop ALL`, valid seccomp, and allowed volume types per policy version.
- **Privileged** imposes no PSS restrictions; reserve for governed host-access system workloads, never default for GPU apps.

### 14.1. GPU Allocation and PSS Are Two Separate Checks

A Pod compliant with Restricted **can** be allocated a GPU via device plugin/runtime when supported by the integration; Restricted has no default rule "banning all accelerators." However, how the plugin injects devices/mounts and how the runtime executes must be verified since security policies/LSMs might block vendor-specific configs.

### 14.2. When a GPU App Fails Restricted

If a Pod declares `hostPath: /dev` to access GPUs or runs privileged, the right fix is **correcting GPU provisioning** and the PodSpec, not relaxing the app namespace to Privileged. Certain legacy stacks may need reviewed exemptions or toolchain/driver upgrades; never assume all GPU apps are exempt from PSS.

### 14.3. What Restricted Does Not Check

Restricted does not verify GPU memory isolation, firmware/driver integrity, vendor-specific device sharing, image signatures, model provenance, network egress, ServiceAccount IAM, or runtime driver exploits.

### 14.4. OS and Version Policies

Some `securityContext` fields differ between Linux and Windows; accelerator Pods depend on OS and driver. Pin a PSS version compatible with your cluster and test on the exact node OS/runtime rather than assuming Linux YAML applies to every device platform.

## 15. Least-Privilege Linux GPU Pod: Reference Configuration

A production ML application should request only the needed device and run with minimal privileges. The sample below **is not runnable until you replace the digest and prepare the image and plugin**.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ml-inference-lab
  namespace: gpu-lab
  labels:
    app: ml-inference-lab
spec:
  serviceAccountName: ml-inference
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      imagePullPolicy: IfNotPresent
      resources:
        requests:
          cpu: "1"
          memory: 2Gi
          nvidia.com/gpu: "1"
        limits:
          memory: 4Gi
          nvidia.com/gpu: "1"
      ports:
        - containerPort: 8080
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      volumeMounts:
        - name: cache
          mountPath: /tmp
  volumes:
    - name: cache
      emptyDir:
        sizeLimit: 1Gi
```

### 15.1. Separating PSS Requirements from Additional Hardening

- `runAsNonRoot`, `allowPrivilegeEscalation: false`, `drop ALL`, and valid seccomp are core Linux Restricted controls.
- `readOnlyRootFilesystem: true` and `automountServiceAccountToken: false` are **additional** hardening; they are not all mandated by PSS Restricted itself.
- `nvidia.com/gpu: 1` is a resource allocation request, **not** tenant isolation certification.
- `emptyDir` provides writable scratch, yet sensitive data requires encryption/lifecycle/cleanup per policy.
- Image digests verify exact bytes, while signers/provenance/SBOMs/CVE policies require separate checks.

### 15.2. Practical Prerequisites Before Running

Namespace, ServiceAccount, trusted GPU node pool, compatible device plugin/runtime, real image digest, framework/driver compatibility, and quotas must exist. If the app requires a Kubernetes API token, do not set `automountServiceAccountToken: false` expecting workload identity to work; use projected short-lived tokens with approved audiences.

### 15.3. Never Insert `hostPath: /dev` or `SYS_ADMIN` "Just in Case"

Every privilege requires a threat model, justification, owner, test, and expiry. A GPU Pod failing to see a device is not proof it needs host-admin privileges.

## 16. GPU Batch Jobs: Checking Templates and Node Readiness

For training, batch embedding, or ML preprocessing, a Kubernetes Job is often preferable to a standalone Pod. Device requests live in `spec.template.spec.containers[*].resources`, alongside `securityContext` and scheduling in the Pod template.

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: gpu-inference-batch
  namespace: gpu-lab
spec:
  backoffLimit: 2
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
        - name: batch
          image: registry.example.invalid/ml/batch@sha256:<approved-digest>
          resources:
            requests:
              cpu: "1"
              memory: 4Gi
              nvidia.com/gpu: "1"
            limits:
              memory: 8Gi
              nvidia.com/gpu: "1"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: scratch
              mountPath: /tmp
      volumes:
        - name: scratch
          emptyDir:
            sizeLimit: 2Gi
```

### 16.1. Job Template Admission vs. Pod Creation

`kubectl apply` succeeding on a Job does not prove its Pods are scheduled or running. Inspect Job conditions, events, Pending/Failed Pods, image pulls, GPU allocation, and logs. If PSS/admission rejects the spawned Pod afterward, the controller reports errors while the Job object persists.

### 16.2. Long-Running Training Jobs Need Checkpoints

A GPU node reset, drain, or health failure can erase job progress. Checkpoints should be written to protected, scoped, versioned storage — never solely `emptyDir` (which vanishes if the Pod or node is replaced).

### 16.3. Other Resource Quotas Still Apply

Setting a GPU request does not override CPU/memory/ephemeral storage/quotas. A Pod requesting 1 GPU yet lacking host RAM/CPU or PVC topology remains Pending.

## 17. GPU Node Pools and `taints/tolerations`

GPU nodes are expensive and often handle sensitive resources. Taints can keep ordinary Pods off them while affinity directs GPU workloads onto the proper node pool.

### 17.1. Tainted GPU Node Pool

```text
accelerator=gpu:NoSchedule
```

Illustrative only. Taints should be managed by node provisioning workflows and never altered ad hoc on production nodes.

### 17.2. GPU Pods Need Both Sides

```yaml
# Fragment placed inside Pod spec.
tolerations:
  - key: accelerator
    operator: Equal
    value: gpu
    effect: NoSchedule
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: nodepool.example.invalid/class
              operator: In
              values:
                - gpu
```

A toleration only permits a Pod to tolerate the taint; it **does not force** the Pod onto the GPU pool. Required affinity requires matching node labels, yet labels are trustworthy only if securely provisioned/protected. For workloads requesting `nvidia.com/gpu`, resource availability also steers the scheduler toward GPU-advertising nodes, yet never skip checking trust tiers, vendor GPU classes, or data residency.

### 17.3. Scheduling Limits

`spec.nodeName` can bypass default scheduler filters for `NoSchedule`/`PreferNoSchedule`, static Pods take the kubelet path, and special DaemonSet tolerations require review. To prevent unauthorized tenants from using GPU pools, use **RBAC/admission** restricting tolerations, selectors, `nodeName`, claims, and Pod templates — never treat taint keys/values like passwords.

### 17.4. Trusted Node Labels

Kubernetes Node authorizer/NodeRestriction helps protect certain node-isolation labels when properly configured. Do not treat arbitrary user/kubelet-editable labels like `gpu=true` as proof a host is hardened. Pair with NodePool identity and provisioning evidence.

## 18. Multi-Instance GPU (MIG): Supported Partition Isolation Requiring Verification

Certain NVIDIA GPUs support **Multi-Instance GPU (MIG)** to split a physical GPU into multiple GPU instances per supported hardware, driver, and profile. MIG can offer stronger compute/memory partitioning than bare time-slicing, yet exact bounds and guarantees depend on GPU generation, driver, MIG profile, and vendor documentation.

### 18.1. Key Facts About MIG

- Not all NVIDIA GPUs support MIG.
- Instance counts/profiles depend on hardware and configuration.
- Device plugin resource names may represent distinct profiles.
- Changing MIG mode/instances can disrupt or stop running workloads on the node.
- Accurate physical-GPU→MIG-instance monitoring and mapping are essential.
- Does not automatically prove absence of side channels or firmware exploits.
- Verify memory isolation/teardown behavior against vendor security guidance.

### 18.2. Do Not Mistake MIG for Multiple Physical GPUs

Multiple logical GPU resources can live on one physical GPU. A failure in the physical GPU, driver, or power/thermal domain can impact every instance. Logical resource count does not equal independent failure domains.

### 18.3. Partitioning Does Not Replace Authorization

Even with a dedicated MIG instance, users still need proper workload identity, image trust, secret permissions, and egress policies. Block tenants from arbitrarily claiming sensitive instances via uncontrolled DRA resource claims/vendor allocations where policy requires.

### 18.4. Which Tenants Should Be Separated?

For highly sensitive model weights/PII or untrusted code, consider dedicated nodes/VMs/GPUs if risk assessment rejects sharing. A vendor statement citing "MIG isolation" does not replace auditing host and system agents.

## 19. Time-Slicing and MPS: Higher Utilization, Not Higher Security

Some mechanisms let multiple Pods share a GPU over time or via Multi-Process Service (MPS). This increases utilization yet weakens strict resource partitioning depending on vendor, policy, and setup.

### 19.1. Time-Slicing

Advertising multiple "replica resources" for one physical GPU does not give each Pod a hard, isolated slice of GPU VRAM. Memory contention, scheduling fairness, OOMs, and side channels can still occur. Enable cross-tenant sharing only if vendor/platform security review confirms suitability.

### 19.2. MPS

MPS allows multiple CUDA processes to share execution resources per implementation; isolation and memory protection differ from MIG or VM GPU passthrough. Consult vendor docs and fault-containment mechanics before co-locating untrusted workloads on one GPU.

### 19.3. `CUDA_VISIBLE_DEVICES` Is Not a Security Isolation Boundary

Environment variables or device visibility settings control how libraries expose devices to a process, **not authorization**. Never cite an environment variable alone as proof a Pod cannot reach other GPUs if the runtime injected multiple device nodes.

### 19.4. Selection Matrix

| Model | Benefit | Security questions |
|---|---|---|
| Dedicated physical GPU/node | Easiest reduction of cross-tenant sharing | Are host/admin/system agents still shared? |
| MIG partition | Supported hardware partitioning | Vendor guarantees confirmed for model/profile/driver? |
| Time-slicing | High utilization | Is VRAM/compute isolation adequate for untrusted tenants? |
| MPS | Efficient multi-process execution | Any shared context/control path/DoS risks? |
| vGPU/VM passthrough | Can pair with hypervisor | IOMMU/hypervisor/firmware threat model? |
| DRA resource selection | Flexible scheduling/device choice | Claim authorization and driver trust? |

### 19.5. Default for Sensitive Data

Never treat time-slicing as a safe default between untrusted tenants. Without documented isolation evidence, prefer **dedicated GPUs/nodes or clusters** and harden host/drivers end-to-end.

## 20. GPU Memory, Data Remanence, and Model Sharing

GPU memory can hold training batches, embeddings, private model weights, tokenized text, or intermediate outputs. Some APIs/runtimes pool memory and reuse contexts for performance.

### 20.1. Mandatory Questions

- Does the GPU/partition isolate memory across contexts and tenants?
- Under what driver/runtime/hardware guarantees is memory zeroed/initialized on reallocation?
- After crashes, resets, or driver restarts, is memory handled safely?
- Are there shared memory, IPC handles, P2P, or unified memory bypasses?
- Can error/debug dumps, core dumps, or profiler traces capture sensitive data?
- Does GPU telemetry or process listing leak tenant/model metadata?

### 20.2. Never Cite "Pod Deleted" as Proof of Scrubbing

Deleting a Pod or releasing a GPU allocation **does not prove** hardware memory was scrubbed per policy. Require vendor test results/guarantees on context teardown, partition resets, or node reimaging/quarantine during incidents.

### 20.3. Sharing Decision Example

If workloads handle payment data or high-value proprietary models, policy may prohibit cross-tenant time-slicing and mandate dedicated physical GPUs or formally evaluated isolation. For public data and trusted workloads, sharing may be accepted after review to optimize costs.

### 20.4. Data Also Persists Outside the GPU

Checkpoints, temporary directories, host page caches, CUDA caches, logs, object-store staging, registry layers, and monitoring payloads all need lifecycle controls. Never focus solely on VRAM while ignoring disk, secrets, and networking.
## 21. Supply-Chain Security for GPU Images and ML Dependencies

GPU workloads typically carry large images packed with native libraries, CUDA/ROCm runtimes, Python packages, compiler artifacts, and model-serving frameworks. Each component expands the attack surface.

### 21.1. Components to Trace

- Base image digest and publisher identity.
- CUDA/ROCm/oneAPI runtimes and user-space driver libraries.
- Deep-learning frameworks, tokenizers, image/video codecs, model-serving binaries.
- Python/C++ native packages, extension modules, dynamic libraries.
- Downloaded models, adapters, quantization files, and custom GPU kernels.
- Model artifacts or checkpoints fetched at startup.
- Platform-released firmware/driver installer artifacts.
- Helm charts/Operators/device plugins with release digests.

### 21.2. Image Signature Does Not Prove Driver Compatibility

A signed/approved image can still fail to start if the host driver is too old or the GPU lacks required instructions/features. Conversely, a compatible driver does not prove an image is malware-free. Keep **trust gates** and **compatibility gates** separate in CI/CD.

### 21.3. Avoid Downloading Executable Code from the Internet in Entrypoints

`pip install`, `curl | sh`, or pulling binaries in startup scripts bypasses build-time SBOM/scan/signatures. Never give runtime Pods permission to write release artifacts or pull executables from unreviewed endpoints; use digest/hash-pinned approved artifacts, allowlists, egress rules, and checksums/attestations.

### 21.4. Models Are Also Supply-Chain Inputs

Model files can carry metadata structures, pickle-like serialized objects, or custom code loaded by frameworks. Never use loaders permitting arbitrary code execution on untrusted model artifacts; verify model provenance, format, checksums, registry authorization, and versions. Calling weights "data rather than code" does not make them harmless.

### 21.5. SBOM and Scan Limitations

CVE scanners detect many user-space packages yet may miss firmware, vendor drivers, proprietary GPU libraries, generated kernels, or custom model loaders. Document coverage gaps, manual advisories, and security exception expirations.

## 22. Building Least-Privilege GPU Images and Testing Non-Root Compatibility

Many older GPU container images assume UID 0, writable `/root/.cache`, or running package managers at startup. Fix the Dockerfile/image rather than granting `privileged` at deployment.

### 22.1. Dockerfile Principles

- Pin base images by immutable digest and verify provenance.
- Install packages in **build stages**, never running privileged apt/pip at production startup.
- Create fixed UID/GID users, root-owned binaries, and separate writable directories.
- Never copy secrets or model registry tokens into image layers.
- Exclude shell debug/admin endpoints from production images.
- Minimize layers with compilers/caches; use multi-stage builds where feasible.
- Generate SBOMs and scan OS packages, native libs, and Python deps.
- Sign images and attest provenance from protected builds.
- Test real images against representative host drivers and GPU models.

### 22.2. Dockerfile Fragment (Not a Complete Image)

```dockerfile
# ILLUSTRATIVE: replace base with a real digest-pinned approved image.
FROM registry.example.invalid/ml/base@sha256:<approved-digest>

RUN groupadd -g 10001 appgroup \
 && useradd -u 10001 -g 10001 -m appuser \
 && mkdir -p /opt/app /tmp/ml-cache \
 && chown -R 10001:10001 /tmp/ml-cache

WORKDIR /opt/app
COPY --chown=10001:10001 . /opt/app
USER 10001:10001
ENV HOME=/home/appuser \
    XDG_CACHE_HOME=/tmp/ml-cache
CMD ["/opt/app/serve"]
```

Image paths, digests, account tools, and app binaries are placeholders. For production, supply exact signed base images, valid app executables, verified package managers, and compatible driver/user libraries. Minimal bases may lack `groupadd`/`useradd`; create accounts in an earlier stage or use numeric users.

### 22.3. Required Tests

- App startup under UID 10001.
- Framework import and GPU detection with allocated device.
- Writable cache paths and model loading.
- `RuntimeDefault` seccomp without breaking needed syscalls.
- Drop `ALL` capabilities, no privilege escalation.
- No `hostPath: /dev`; app sees strictly allocated devices.
- No outbound Internet required outside allowlist.
- Graceful shutdown, checkpointing, readiness, and restart behavior.

### 22.4. Non-Root Does Not Make GPU IOCTLs Harmless

Even a non-root UID can invoke device ioctls on an allocated GPU node. Drivers and firmware remain an attack surface, so host isolation and patching remain indispensable.

## 23. Lifecycle Patching for Drivers, Firmware, and Container Runtimes

Host GPU drivers execute with high privilege, so every change must be governed like kernel/runtime updates.

### 23.1. Pre-Release Checks

1. Identify GPU model/generation and firmware baseline.
2. Check host kernel version, distribution, and Secure Boot/module-signing rules.
3. Review vendor driver release notes/advisories.
4. Check CUDA/ROCm/oneAPI and container runtime compatibility.
5. Check supported device plugin/CDI/DRA driver/Operator versions.
6. Identify affected workloads (MIG profiles, vGPU allocations, topology).
7. Verify signed driver/operator images and installation sources.
8. Prepare canary node group, maintenance window, and rollback.
9. Account for node drains/`PodDisruptionBudget`/stateful workloads and active training jobs.
10. Capture before/after evidence of GPU health and security profiles.

### 23.2. Never Patch All GPU Nodes Simultaneously

Driver reloads/resets can disrupt all workloads on a node. In distributed training, losing one rank can fail the entire job; plan checkpoints/suspend/resume. Canary per GPU model/firmware and framework compatibility before expanding.

### 23.3. Secure Boot and Driver Signing

Where Secure Boot and signed kernel modules are enforced, installers must follow trusted key/module-signing workflows. Never disable Secure Boot by default to bypass driver load errors; engage platform/security owners for package signing/firmware support.

### 23.4. Handling Degraded Hardware Lifecycle

GPU ECC errors, reset failures, thermal faults, driver Xid/vendor errors, or hardware faults may require node/GPU quarantine. Restarting Pods will not always recover; card/node replacement or board firmware inspection may be required.

## 24. Workload Identity, Kubernetes Secrets, and Model Registry Access

GPU Pods commonly pull models from private registries/object storage and read datasets from buckets/PVCs. Those data permissions are **separate** from GPU hardware access.

### 24.1. Separating Identities

| Actor | Appropriate permissions | Must not have |
|---|---|---|
| GPU application | Read approved model version, job datasets, scoped output write | Permission to patch Node/DevicePlugin/Operator |
| Node/kubelet | Pull signed images from approved registries | Image push/delete/admin |
| Device plugin/Operator | Node discovery and required device lifecycle | Access to all tenant business data/model secrets |
| Training data pipeline | Read input datasets, write project checkpoints | Release registry publisher admin |
| Model publisher | Sign/promote model artifacts via protected releases | Node GPU admin or production dataset secret access |
| Telemetry exporter | Needed GPU health/process metrics | Cloud IAM data admin or API secrets |
| Break-glass engineer | Audited JIT node diagnostics | Shared permanent tokens |

### 24.2. ServiceAccount Tokens Are Sensitive Assets

Never mount the Kubernetes API token if the app does not call the API. When workload identity/federation is needed, use provider-supported projected tokens with exact issuer/audience/TTL and minimal permissions rather than disabling automount and embedding static admin keys in images.

### 24.3. Model Registry Credentials

Never put Hugging Face/private model repo credentials, cloud keys, or DB passwords into command arguments, image layers, or version-controlled Helm values. Use secret managers, projected tokens, or workload identities; set strict mount/permissions and control egress. `ImagePullSecrets` let kubelet pull container images, not automatically let apps download models without a separate mechanism.

### 24.4. Do Not Treat Dedicated GPU Nodes as an Automatic IAM Boundary

A node IAM role may be reachable by every Pod on the node or via the metadata service if misconfigured. Use app workload identities, node metadata protections, and trust-tiered GPU node pools.

## 25. GPU Networking: RDMA, GPUDirect, and Special Privileges

Distributed training may use RDMA, InfiniBand, GPUDirect, or SR-IOV to cut latency and boost throughput. These traverse host NIC drivers, IOMMU, device plugins/CNI, or network operators, enlarging the attack surface.

### 25.1. Do Not Equate GPU Access with NIC Passthrough

A GPU resource request does not grant RDMA VFs, elevated network namespaces, or `hostNetwork`. Network accelerators are normally **separate resources** with their own plugin/DeviceClass/`NetworkAttachmentDefinition` or vendor-specific config.

### 25.2. Risks and Controls

- **DMA/PCIe:** requires vetted IOMMU and isolation settings.
- **SR-IOV VF mapping:** each workload gets strictly needed VFs/permissions.
- **Fabric segmentation:** never allow untrusted tenants RDMA access to other peers or data.
- **Node privileges:** restrict `CAP_NET_ADMIN`, `hostNetwork`, `privileged`, and host NIC mounts.
- **CNI/operators:** image provenance, RBAC, host security.
- **Observability:** high-speed data plane flows/audits may be blind unless explicitly designed.
- **Availability:** fabric/driver faults can hang an entire distributed job.

### 25.3. Prefer Architectural Fixes Over Workarounds

If a training Pod asks for `privileged: true` just to configure networking, handle network attachment and VF setup at the **platform level** first instead of handing full node admin powers to untrusted ML code.

### 25.4. GPUDirect Is Not Encryption

Fast data paths do not provide confidentiality, authentication, or segmentation automatically. Understand vendor transport/fabric protections and service authorization per threat model.

## 26. GPU Scheduling: Placement, Topology, and Fairness

The scheduler usually relies on advertised resources and node constraints; scheduling itself cannot see every accelerator nuance such as fragmentation, MIG sharing, GPU-to-NIC topology, or model weight residency without matching plugins/drivers/scheduler extensions.

### 26.1. Node Labels and Taints

A node pool labeled `nodepool.example.invalid/class=gpu-secure` and tainted `accelerator=gpu:NoSchedule` helps reserve dedicated capacity. Yet tolerations merely permit accepting the taint; add required affinity for strict placement and admission to stop untrusted Pods from adding tolerations themselves.

### 26.2. Topology Considerations

- GPU↔GPU NVLink/PCIe interconnects.
- GPU↔NIC locality (when using RDMA/GPUDirect).
- NUMA and CPU memory locality.
- Zone/region placement relative to datasets/storage.
- MIG/vGPU partition profiles or exclusive device selection.
- Network latency across distributed workers.

### 26.3. Availability Under Strict Constraints

If a Pod needs a specific GPU model in an approved pool/zone that runs out of capacity, remaining `Pending` preserves security policy better than falling back onto a general pool. Use autoscalers, capacity reservations, DR node pools, or workload queues instead.

### 26.4. GPU Utilization Must Not Override Confidentiality

Packing-optimizing schedulers or quota systems can increase cross-tenant sharing. For workloads holding sensitive models/data, hard isolation constraints must take priority over utilization.

## 27. Quotas, Priority, Preemption, and GPU Cost Governance

### 27.1. ResourceQuota

Kubernetes can apply `ResourceQuota` to cap total extended resource requests/limits per namespace depending on resource declaration and version. Quotas prevent a single tenant from hoarding GPUs, yet do not partition GPU VRAM or block malicious runtime device calls.

### 27.2. PriorityClass/Preemption

`PriorityClass` governs scheduler preemption for waiting Pods. A high-priority Pod does not automatically gain authority to use privileged device classes or sensitive GPU nodes. Restrict who can assign high-priority classes that can disrupt other workloads.

### 27.3. Job Queues and Fair Sharing

Kueue, Volcano, or scheduler extensions support batch admission/queuing and gang scheduling per configuration. They **are not** multi-tenant security enforcement by themselves; apply RBAC/admission and tenant budgets separately. Review resource queue identities and permissions when adopting them.

### 27.4. GPU Memory Has No Default Kubernetes Host-RAM Quota Equivalent

Kubernetes `limits.memory` mainly caps a container's **host memory**, not a hard GPU VRAM quota across every vendor stack. VRAM quotas/partitioning require GPU/hardware/runtime framework support and dedicated monitoring.

### 27.5. Preventing Denial-of-Service

A workload can trigger GPU OOMs, saturate compute, monopolize PCIe/network bandwidth, or force driver resets. Separate trust tiers, set quotas, job timeouts, framework limits, and health monitors to contain cross-tenant disruption.

## 28. Admission Policy for GPU Workloads: Decide by Identity, Not Device Name

A secure deployment policy should check:

1. Are the workload namespace/ServiceAccount/owner authorized to use the GPU pool?
2. Does the Pod request only approved GPU resources/DeviceClasses/MIG profiles?
3. Does the Pod enforce `privileged: false`, no `hostPath: /dev`, and no unauthorized `hostNetwork`/`hostPID`?
4. Does required `nodeAffinity` target a trusted GPU node pool?
5. Has the Pod passed image digest/signature/provenance/scan gates?
6. Are device plugin/runtime/CDI and Operator on approved releases?
7. Does the Pod mount no runtime/kubelet sockets or Node credentials?
8. Are secrets/model registry access and egress properly scoped?
9. Are wildcard tolerations and unauthorized direct `spec.nodeName` blocked?
10. Are Operator/platform agent privileged exceptions strictly isolated?

### 28.1. Policy Intent (Not a Runnable Schema)

```yaml
# PSEUDOCODE: translate into CEL/webhook/Kyverno/Gatekeeper per supported version.
gpu_workload_policy:
  authorized_identities:
    namespaces: [ml-prod]
    serviceAccounts: [ml-inference]
  allowed_resource_classes:
    - nvidia.com/gpu
  approved_node_pool: gpu-secure
  require:
    - image_digest_pinned
    - approved_image_signer
    - restricted_pod_security
    - exact_gpu_toleration
    - required_trusted_node_affinity
    - no_host_device_mounts
    - approved_model_identity
  deny:
    - privileged_app
    - hostPath_dev
    - untrusted_device_class
    - unapproved_direct_nodeName
    - unsigned_driver_or_plugin
  audit:
    - actor
    - pod_uid
    - gpu_resource
    - node_identity
    - policy_version
```

This is an **intent specification**, not directly applicable to Kubernetes. Some checks need API access to NodePools, image provenance, or model registries beyond default PSA; build an appropriate policy engine/evidence pipeline.

### 28.2. Never Mix Operator Policy and App Policy

A privileged driver DaemonSet may receive a reviewed namespace/exemption, yet app tenants must never inherit that exemption simply by using GPUs. Policy must evaluate actor and workload purpose, not resource names alone.

### 28.3. Negative Authorization Tests

Untrusted Pod requesting sensitive GPU pool → DENY; untrusted Pod requesting privileged/`hostPath` devices → DENY; approved Pod with valid resource request and security context → ALLOW (provided all other policies pass). Denial tests must fail **for the policy reason**, not malformed YAML, resource quotas, or nonexistent images.

## 29. Auditing and GPU Telemetry: Track Both Allocated Devices and Actual Behavior

### 29.1. Event Sources to Correlate

| Source | Key information |
|---|---|
| Kubernetes API audit | Pod create/update/bind, privileged fields, Node/DeviceClass edits |
| Scheduler events | Resource availability, taints/affinity, failed scheduling |
| Kubelet/device plugin logs | Registration, health, allocation errors |
| CRI/CDI runtime | Device injection, runtime configuration failures |
| GPU driver/OS logs | Driver load, Xid/ECC errors, device resets |
| GPU exporter | Utilization, VRAM usage, power, health, partition metrics |
| Operator/controller logs | Driver/plugin rollouts, node changes |
| Registry/CI | Image digests, signers, artifact provenance |
| Object store/model registry | Model/data access identities, versions, denied calls |
| Network/host telemetry | Egress, runtime socket/host mount activity |

### 29.2. A GPU Exporter Is Not a Security Detector

Metrics like GPU utilization/VRAM aid capacity planning and anomaly spotting, yet prove neither absence of exfiltration, memory safety, nor tenant isolation. Correlate with Pod→Node/GPU allocation, cloud identity, registry/model access, and runtime process telemetry.

### 29.3. Avoid Data Leakage in Logs

GPU process lists, profiler traces, model names, paths, error stacks, and memory dumps can reveal customer data or proprietary model names. Enforce retention, RBAC, redaction, and ticket attachment controls; never put tokens/weights into open SIEMs.

### 29.4. Anomalous Signals Warranting Alerts

- Untrusted Pod requesting sensitive GPU resource classes or nodes.
- GPU container running privileged or mounting `hostPath: /dev` outside allowlist.
- Driver/device plugin image/DaemonSet altered outside protected change control.
- Sudden spike in GPU reset/health errors or resets following untrusted operations.
- Pod using GPUs on a node pool in the wrong trust tier.
- Device allocation diverging from expected resource counts/partitions.
- VRAM/capacity spikes outside workload baseline.
- Model artifacts fetched from unapproved endpoints.
- Cloud/node IAM credentials used from an unexpected node or outside normal hours.

## 30. Troubleshooting: GPU Pod Pending, Failed, or Running CPU-Only

Never fix every error by setting `privileged`. First separate **admission**, **scheduler**, **device allocation**, **driver/runtime**, **image/application**, and **hardware health**.

| Symptom | Cause layer | Appropriate verification |
|---|---|---|
| `Insufficient nvidia.com/gpu` | Scheduling/capacity | Node allocatable, taints/affinity, competing GPU requests |
| Extended GPU resource missing | Device plugin/driver/node | Plugin registration, node health, GPU inventory |
| Pod Pending due to taint | Placement | Exact toleration key/value/effect |
| Pod Pending due to node affinity | Placement | Trusted labels and required expressions |
| `Forbidden: violates PodSecurity` | Admission | Privileged/`hostPath`/`securityContext`/namespace PSS |
| ResourceQuota exceeded | Kubernetes quota | Extended resource requests/limits quotas |
| Device allocation failure | Device plugin/runtime | Kubelet/device plugin events |
| CDI device missing | Runtime integration | CDI specs, CRI support, plugin version |
| Driver not found/incompatible | Node host / image | Kernel driver vs. user-space ABI |
| Container image pull error | Registry/trust/transport | `imagePullSecrets`/CA/digest/authz |
| `CUDA initialization error` | Driver/runtime/device health | Vendor diagnostics, allocation, ABI |
| Framework falls back to CPU | App logic/visibility | GPU detection, environment, allocated device |
| GPU OOM | VRAM/model size/sharing | VRAM metrics, batch size, partition mode |
| Host OOM | Container memory | Cgroup memory usage, Pod limits |
| Xid/ECC/driver reset | Hardware/driver | Host/vendor logs, maintenance/replacement |
| Node NotReady after driver upgrade | Node bootstrap/kernel/runtime | OS logs, module signing, kernel/driver status |
| Training job hangs | Network/RDMA/topology | NIC/fabric, distributed ranks, timeout logs |
| MIG profile unavailable | Partition config/capacity | MIG inventory, plugin resource names |
| Reclaimed/evicted job loses progress | Job lifecycle | Checkpoint durability and retry design |

### 30.1. Safe Investigation Order

1. Was the API resource accepted or denied by RBAC/admission?
2. Was the Pod bound to a node, and what resources are allocatable?
3. Do the GPU resource name/request match the plugin?
4. Do taints, node affinity, quotas, free capacity, and topology match?
5. Are the device plugin/DRA driver/Operator healthy on that node?
6. Are driver/firmware/kernel/CRI/CDI versions compatible?
7. Are image digest/registry credentials/TLS valid?
8. Was the container actually injected with the allocated device?
9. Are framework/user-space libraries compatible with the GPU?
10. What are GPU health, VRAM, ECC/Xid, power/thermal, and sharing profiles?
11. Are network/storage/model loading and host CPU/RAM sufficient?
12. Fix the exact layer and verify afterward that the app needs **no** host privileges.

### 30.2. Basic Read-Only Commands

```bash
kubectl -n gpu-lab get pods -o wide
kubectl -n gpu-lab get events --sort-by=.metadata.creationTimestamp

# View metadata/node resource list only, never reading Secrets.
kubectl get nodes -o custom-columns=NAME:.metadata.name,READY:.status.conditions[-1].type
kubectl -n gpu-lab describe pod ml-inference-lab
```

The custom `READY` column in the example may not accurately identify `Ready=True` because `status.conditions` ordering is not guaranteed stable. Use `kubectl get nodes` or query condition type/value directly to check real node readiness. Scrub outputs before sharing since annotations, logs, and image references may disclose internal details.

### 30.3. Distinguishing Failure Modes

- `Pending` with `Insufficient GPU` → capacity/allocatable/scheduler, not lack of `privileged`.
- `CrashLoopBackOff` after driver upgrade → check ABI, frameworks, seccomp/device runtime.
- 0% GPU utilization → app may not use GPU or has not reached compute phase yet; not proof of isolation.
- `NVIDIA-SMI has failed` (when using NVIDIA) → could be driver/kernel/device node/permissions, not just missing `CUDA_VISIBLE_DEVICES`.
- Pod Running yet wrong GPU → compare allocation against actual device inventory; do not stop at `Running`.

### 30.4. Never Use Privileged Diagnostic Tools in App Pods by Default

If you need to reset GPUs, reload drivers, inspect host PCIe, or change MIG modes, use an approved platform node diagnostic runbook. Never add `SYS_ADMIN`/`privileged: true`/`hostPID` to an application just to run node-admin tools.
## 31. Governing Operator, Plugin, and Node Agent Privileges

### 31.1. Separate Application Lifecycle from Platform Software

GPU apps change on the ML team's release schedule; drivers, device plugins, and Operators change on the platform lifecycle. If every app deployer can patch the GPU Operator or node driver DaemonSet, an app supply-chain bug can escalate to the node.

### 31.2. RBAC Matrix to Review

| Principal | May need access to | Mandatory restrictions |
|---|---|---|
| ML deployer | Deployment/Job/Pod in assigned namespace | Cannot patch Nodes, ClusterRoleBindings, or Operator |
| GPU Operator controller | Resources per operator/CRD design | Avoid `cluster-admin` unless proven needed; audit exceptions |
| Device plugin DaemonSet | Kubelet device plugin socket, GPU discovery | Cannot read tenant Secrets/data |
| GPU monitoring agent | GPU exporter metrics, limited Pod/Node metadata | Cannot access model weights or unneeded host root |
| Node provisioning service | Node labels/taints, instance bootstrapping | Protected identity, change approval |
| Security reviewer | Read audits/configs, policy approval | Does not read customer datasets directly |
| Break-glass SRE | JIT node diagnostics | Timeboxed, MFA, ticketed, audited, cleaned up |

### 31.3. Sensitivity of Pod Creation and Secret Usage

In Kubernetes, permission to create Pods can let an actor reference Secrets in the same namespace via env/volumes unless blocked by admission; restricting `get secrets` alone is insufficient. Never store high-privilege GPU Operator registry tokens inside tenant namespaces. ML app ServiceAccounts need minimal permissions or no API token at all.

### 31.4. Protect GPU Operator Configuration

CRD settings, Helm values, node labels, RuntimeClass/CDI paths, and device plugin modes can change workload exposure. Restrict modifications to protected GitOps/CI with approvals, rendered manifest verification, canary nodes, and auditing.

## 32. GPU Health, Node Quarantine, and Resets: Not the Same as Restarting a Pod

Accelerators can suffer ECC faults, thermal throttling, driver lockups, PCIe errors, bad VRAM, MIG misconfigurations, or firmware faults.

### 32.1. Failure Classification

- **Application error:** tensor dimensions, framework/kernel bug, batch-size GPU OOM.
- **Transient allocation/runtime error:** missing CDI spec, plugin timeout, device init failure.
- **Driver/kernel error:** module mismatch, crash, incompatible updates.
- **Hardware error:** persistent ECC errors, reset failure, failed diagnostics.
- **Security incident:** suspicious device node access, anomalous ioctls, model/data exposure, malicious driver/Operator update.

### 32.2. Layered Runbook

1. Record node/Pod identity, GPU model/MIG profile, timestamps, errors, and affected allocations.
2. Run vendor diagnostics via approved node tooling, never high-privilege in-app checks.
3. Assess whether data or host integrity was affected.
4. Cordon/take the node out of service per approved SRE process.
5. Migrate/restart jobs considering checkpoints/availability; never recklessly drain stateful workloads.
6. Reset devices or reload drivers strictly with node-admin approval.
7. If compromise is suspected, preserve logs and isolate before reimaging.
8. Test cold allocation, framework compute, GPU health, and telemetry.
9. Confirm node trusted labels/taints and plugin resource registration after recovery.
10. Document postmortem and driver/security advisory follow-ups.

### 32.3. Cordoning Neither Wipes Data Nor Revokes Credentials

`kubectl cordon` prevents scheduling new Pods by default yet does not stop existing Pods, scrub GPU memory, unmount sensitive volumes, or revoke cloud secrets. Incident workflows must handle those separately.

### 32.4. GPU Resets Can Destroy In-Flight Data

GPU resets or MIG reconfiguration can disrupt all associated contexts/instances. Never treat a reset as a harmless probe; execute only in labs or approved maintenance windows with owner/backup/checkpoint coordination.

## 33. Incident Response: Suspected Cross-Tenant GPU Data Read or Node Compromise

### 33.1. Suspicious Signals

- Unapproved Pod requesting sensitive-pool device resources/classes.
- Node-level privileged DaemonSet image altered outside protected release.
- GPU driver crash/reset occurring after an untrusted workload ran.
- Pod receiving an unexpected device outside allocation mappings.
- Anomalous VRAM/process contexts relative to Pod/namespace.
- Model registry token used from an unexpected node or off-hours.
- Sensitive GPU workload running on a node lacking trusted labels.
- Signs of unauthorized host `/dev` or runtime socket access.

### 33.2. Containment Without Destroying Evidence

1. Open an incident, determine asset classification and accountable owners.
2. Preserve API audits, deployment history, driver/kubelet/CRI logs, GPU telemetry, and cloud IAM events.
3. Block erroneous deployments or device grants via admission/IAM.
4. Isolate workload/node per severity and business continuity plan.
5. Identify affected Pods, allocated devices, model versions, datasets, mounted Secrets, PVCs, and co-resident Pods.
6. Revoke/rotate exposed or suspected credentials.
7. If driver/kernel/node integrity is untrusted, rebuild/reimage the node from a known-good signed OS/driver stack.
8. Inspect image/device plugin/Operator provenance and firmware status.
9. Assess data exposure in VRAM/host memory/caches/volumes using vendor/platform evidence.
10. Recover onto approved nodes, run positive/negative GPU isolation tests, and record the postmortem.

### 33.3. Never Conclude "GPU Memory Is Clean Because the Pod Was Deleted"

Pod deletion is not memory scrubbing certification. In data confidentiality incidents, rely on vendor/hardware/driver guarantees, reset lifecycles, and forensic evidence rather than a Kubernetes object deletion.

### 33.4. Separate Confirmed Breaches from Insufficient Signals

Some GPU process/metrics views legitimately show host-level monitoring/tooling jobs and do not automatically indicate model weights were read. Still, findings of privileged apps or unauthorized device access require investigation; clearly distinguish what is proven from what remains unconfirmed.

## 34. Confidential Computing, TEEs, and "GPU Confidential Computing"

Some platforms provide confidential computing for VMs/CPUs or GPUs, attestation, and encryption in transit/at rest per hardware/vendor design. Commercial feature names **do not automatically prove** end-to-end confidentiality across an entire ML pipeline.

### 34.1. What Must Be Verified?

- Threat model: defending against cloud host admin, VM neighbor, guest OS, node operator, or app tenant?
- Attestation coverage: how are CPU TEE, GPU, firmware, driver, model loader, and runtime verified?
- Device passthrough/IOMMU and key management.
- Under what policy are model/data keys released after attestation?
- Is GPU memory/transport encrypted, on which GPU models and modes?
- How do debugging/profiling, live migration, snapshots, and resets affect security claims?
- Which components outside the TEE remain in the trust base: CNI/CSI, API server, object storage, clients?
- How are firmware/driver advisories and revocation lifecycles governed?

### 34.2. Dedicated Nodes Help Yet Differ from Confidential Computing

Dedicated node pools reduce co-location. Confidential computing can establish a hardware/attestation-backed trust boundary, yet must be verified for exact versions/architectures; never interpret it as "zero side channels" or "every app is automatically secure."

### 34.3. When Appropriate Hardware Guarantees Are Absent

Never pretend isolation exists using only a GPU resource name or environment variable. If compliance demands confidentiality guarantees unsupported by the platform, conclude **HOLD** or pick a compliant environment.

## 35. Layered GPU Security Control Matrix

| Control | GPU app Pod | Driver/Operator node | Data/tenant boundary |
|---|---|---|---|
| Image digest/signature | Protects app artifact | Protects driver/plugin artifact | Model artifacts signed separately |
| PSS Restricted | Blocks dangerous app host privileges | System agents need narrow exemptions | Does not isolate VRAM on its own |
| Device plugin/DRA | Allocates devices per policy | Trusted allocation implementation | Does not guarantee memory scrubbing |
| CDI/CRI | Injects exact allocated devices/mounts | Can alter runtime config | Not an IAM boundary on its own |
| Node affinity/taints | Places app on approved pool | Configures trusted nodes | Can be bypassed without admission |
| RBAC/admission | Bounds Pod resources/classes/mounts | Bounds Operator/Node patches | Restricts tenant access |
| Node/kernel patches | Not directly managed by app | Protects host GPU driver | Reduces cross-tenant escapes |
| MIG/vGPU | Hardware partition where supported | Manages partition profiles | Depends on vendor guarantees |
| Time-slicing/MPS | Boosts utilization | Shared driver/hardware | Does not isolate tenants automatically |
| Workload identity/KMS | Reads needed models/datasets | Minimal node role | Limits data exposure |
| NetworkPolicy | Bounds inference/data egress | Bounds operator/metrics endpoints | Does not govern VRAM |
| Runtime telemetry | Detects process/device anomalies | Driver/health/audit signals | Evidence, not prevention alone |
| Dedicated GPU node/cluster | Reduces co-location | Larger control surface to harden | Can reduce blast radius |
| DR/checkpoint/HA | Protects progress/availability | Driver recovery | Does not replace security |

### 35.1. Minimum Policy for GPU Applications

Should combine **accurate GPU resource allocation + non-privileged Pod + approved node pool + minimal data IAM + approved images/models + auditing**. Never compensate for a missing layer by granting `privileged`.

### 35.2. Minimum Policy for Operators

**Signed vendor/platform artifacts + protected change control + minimal role/host access + node canaries + rollback + auditing**, isolated from application namespaces.

## 36. Trust Zones: Application, Node, and Control Plane

### 36.1. Application Boundary

The app is allowed to run CUDA kernels on its allocated GPU. Within that boundary, still assume app code/model loaders can be exploited; restrict API IAM, filesystems, networking, and host access.

### 36.2. Node Boundary

Device plugins, drivers, and host GPU memory management form the TCB (trusted computing base) for workloads on the node. If the node is compromised, Kubernetes PSS cannot stop a host-root attacker from reading process memory, disk caches, or mounts.

### 36.3. Control-Plane Boundary

Principals authorized to patch the GPU Operator, NodePools, CRDs, `ResourceClaims`, or admission policies control where workloads run and which devices are handed out. Govern those rights as platform security authority rather than ML operational convenience.

### 36.4. Cluster/Tenant Isolation

If Tenant A does not trust Tenant B yet shares nodes, drivers, and system agents, evaluate cross-tenant isolation against hardware/vendor guarantees. For high risk, use dedicated clusters/nodes/physical GPUs or verified confidential computing.

## 37. Pre-Release Testing: Matrix Across GPU Models, Drivers, and Workloads

A manifest can PASS admission yet FAIL when scheduled onto a node with a different GPU model or driver version.

### 37.1. Dimensions the Matrix Must Cover

| Dimension | Variants to select |
|---|---|
| GPU hardware | Model/generation, memory size, MIG-capable or not |
| Host | OS/kernel image, driver version, firmware |
| Runtime | containerd/CRI, CDI or legacy runtime integration |
| Plugin | Device plugin/DRA/Operator versions |
| Resource mode | Full GPU, MIG, vGPU, time-slicing, exclusive |
| Workload image | Signed digest, CUDA/ROCm/framework version |
| Security | PSS Restricted/Baseline, seccomp, non-root |
| Node placement | Taints, affinity, pool capacity/zones |
| Data | Model registry, encryption, object store IAM |
| Network | Standard CNI and RDMA/GPUDirect when used |
| Availability | Cold node pulls, GPU reset handling, checkpoint restores |
| Attack controls | Unauthorized Pod privileged/`hostPath`/device requests denied |

### 37.2. Never Treat "One GPU Test PASS" as Valid for All Models

Driver behavior, GPU capabilities, MIG profiles, and framework kernels vary across GPU SKUs/architectures. Production acceptance must specify approved platform combinations.

### 37.3. Negative Tests Are Part of the Release Gate

Unauthorized tenant GPU requests, privileged app Pods, wrong node pools, host device mounts, unsigned images, revoked model tokens, and Operator config drift must be blocked at the right enforcement point. Test in sandboxes/policy simulation without granting real improper host access.

### 37.4. Recovery Tests

Node replacement, plugin restarts, registry outages, or GPU health degradation require scheduled retries, failover pools, and checkpoints; never let ML apps ask for higher node privileges to self-heal.

## 38. Classifying Isolation Decisions by Workload

| Workload type | Example | Recommended sharing model to review |
|---|---|---|
| Trusted internal inference, public data | Classification sandbox | GPU sharing may be acceptable after testing |
| Sensitive customer inference | PII, finance, healthcare | Dedicated pool/GPU or vendor-verified isolation |
| Untrusted user-submitted ML code | Notebooks, competition jobs | Separate tenant/VM/cluster; avoid shared GPU if unproven |
| Large distributed training | Multi-GPU, RDMA | Trusted pool, fabric isolation, checkpoints/HA |
| GPU compiler/custom kernels | Native CUDA extensions | Treat as untrusted code; node/driver isolation |
| GPU diagnostics/driver install | Platform operation | Dedicated privileged workflow, not app Pod |
| Multi-tenant SaaS model serving | Shared inference gateway | Model/data isolation, auth boundaries, GPU memory safeguards |
| Compliance-bound GPU | Data locality / regulated models | Audit-ready hardware/OS/driver/attestation evidence |

### 38.1. "Insufficient Evidence" Is a Valid Decision State

If the vendor does not guarantee VRAM isolation across tenants in your chosen sharing mode, never infer confidentiality compliance from throughput benchmarks. Record **HOLD**, switch modes, or dedicate hardware.

### 38.2. Cost Optimization Must Follow Data Classification

Shared GPUs save money yet add compliance review, larger incident blast radius, and telemetry needs. Evaluate TCO including security and operations, not GPU utilization alone.

## 39. GPU Node Pool Change Management: From Canary to Production

### 39.1. Before Change

- Inspect active workloads/owners/running jobs and sensitive data.
- Record node/GPU identities, MIG profiles, drivers, Operator/CRI/CDI versions.
- Checkpoint long-running jobs and ensure outputs are committed.
- Review changes to device plugins/RuntimeClass/NodePools/taints.
- Verify signed images/driver packages, artifact provenance, and vulnerability exceptions.
- Ensure approved standby capacity, rollback, and health monitoring.
- Test first on a canary matching hardware model/zone.
- Verify required node affinity/trusted labels and taints have not drifted.

### 39.2. Rollout

Shift a slice of capacity within a maintenance window, cordon nodes where appropriate, drain per approved runbook (avoiding reckless device resets), apply driver/Operator updates via protected GitOps, and verify allocation plus app startup/health.

### 39.3. Post-Change

- Driver loaded and device plugin registers expected resources.
- Kubelet Node capacity/allocatable reflects intended GPU mode.
- CDI/DRA hooks and device access match allocation.
- Restricted Pod / new-node cold path PASSES.
- Model/data retrieval and network/GPU compute tests PASS.
- ECC/Xid/temperature/power metrics within baseline.
- No unexpected privileged Pods/host mounts or node IAM drift.
- Rollback plan executable if regression occurs.

### 39.4. Node "Ready" Is Insufficient

A node can report Ready while the GPU device plugin is unregistered or the accelerator is unhealthy. Check **accelerator allocatable/health** and run an approved sample GPU workload in staging/canary.

## 40. GPU Host/Driver Vulnerability Assessment Process

### 40.1. Discovery Sources

Vendor driver/firmware advisories, CVE records, CISA KEV where applicable, node vulnerability scanners, operator image scans, software inventories/SBOMs, and runtime detections.

### 40.2. Impact Analysis

- Which GPU model/driver/firmware versions are affected?
- Does the flaw sit in the kernel driver, user-space runtime, operator/plugin, or model loader?
- Does exploitation require Pod access to device nodes, local unprivileged user, network path, or host root?
- Which nodes run untrusted or sensitive Pods?
- Does MIG/time-sharing increase exposure?
- Are vendor mitigations available: upgrade, disable feature, device isolation, node quarantine?

### 40.3. Prioritizing Remediation

Risk is not CVSS alone. Combine exploitability, attacker capabilities, exposed device paths, model/data sensitivity, vendor patch availability, and service criticality. A driver flaw reachable via local device ioctl may warrant high priority in clusters running untrusted GPU code.

### 40.4. When Patching Cannot Happen Immediately

Temporarily remove untrusted workloads from the GPU pool, halt sharing, narrow device access, tighten egress/host hardening, and increase auditing; assign owners, expiry, and risk acceptance. Never turn "temporary" into permanent neglect.

### 40.5. Post-Patch Verification

Re-run GPU functional tests, PSS/admission, device allocation, model loading, monitoring, and multi-tenant security negative tests. Seeing a new driver version string alone does not prove zero regressions.
## 41. Case Study 1 — "Cannot See GPU," So App Gets `privileged`

**Context:** Inference Pod stays `Pending` with `Insufficient nvidia.com/gpu`. The ML team adds `privileged: true` and mounts `/dev` to fix it.

### 41.1. What Is Wrong

`Insufficient nvidia.com/gpu` is a scheduler capacity/allocation status occurring **before the container even starts**. Setting `privileged` inside the container does not create allocatable GPUs. Conversely, `hostPath` devices can hand the Pod direct hardware access bypassing kubelet/runtime allocation controls.

### 41.2. Correct Layer-by-Layer Analysis

1. Check Node `status.allocatable` GPU resources.
2. Check GPU plugin/driver/Operator registration and health.
3. Check resource requests, quotas, node taints, affinity, and capacity.
4. Check MIG/time-slicing config and resource names if used.
5. If the Pod bound yet devices are unusable, inspect CDI/CRI/runtime/driver/framework.
6. Remove `privileged`/`hostPath` and enforce PSS Restricted on the app.
7. Canary cold allocation on a node after remediation.
8. Audit which team proposed or held permissions to create privileged Pods.

### 41.3. Expected Outcome

The Pod requests only approved resources, lands on the right GPU node, and runs non-root/no-escalation/drop-ALL. If GPU nodes lack capacity, the Pod waits `Pending` until approved capacity is added rather than weakening security fields.

**Lesson:** Never fix scheduler state by escalating host privileges.

## 42. Case Study 2 — Time-Slicing a GPU Across Two Tenants Holding Confidential Data

**Context:** Platform team enables time-slicing to raise GPU utilization. Two independent groups share one physical GPU; one runs a proprietary commercial model, while the other runs notebooks executing third-party code.

### 42.1. Problem

Time-slicing increases concurrent GPU access yet **does not automatically provide hard VRAM partitioning or zero-data-remanence guarantees**. When tenants do not trust each other, resource contention, side channels, driver bugs, and telemetry/debug leakage must be assessed.

### 42.2. Controls and Decision

- Classify data/model sensitivity and attacker capabilities.
- Verify vendor guarantees for the exact GPU model/driver/sharing mode.
- Confirm apps see only allocated devices, never host `/dev`.
- Verify telemetry/profiling and debug features do not leak process/model data.
- Evaluate MIG/vGPU/dedicated nodes as alternatives.
- Enforce quotas/throttling and alerts for GPU OOMs/driver faults.
- If cross-tenant isolation evidence is insufficient, **HOLD** sharing; allocate separate GPUs/node pools.

### 42.3. Lesson

High utilization is not proof of confidentiality. GPU time-slicing is a **scheduling/resource-sharing policy**, not an automatic security sandbox.

## 43. Case Study 3 — Uncontrolled GPU Operator Update

**Context:** An Operator managing drivers and device plugins runs a DaemonSet with host mounts. An overly privileged CI service account is allowed to patch the Operator image. An unapproved image outside the release allowlist breaks nodes.

### 43.1. Blast Radius

More than one application Pod is impacted. The Operator can alter kernel modules, CRI configuration, and device allocation across every workload on GPU nodes, causing outages or host compromise. Node IAM, mounted volumes, credentials, and model caches may be exposed depending on privileges.

### 43.2. Investigation

1. Preserve Kubernetes API audits covering DaemonSet/CRD/Node edits.
2. Verify Operator image digest/signer/provenance before and after.
3. Audit service account/CI permissions and how the image was promoted.
4. Inspect driver/kernel/runtime state on each node.
5. Identify workloads, GPU allocations, and data potentially exposed.
6. Quarantine/reimage affected nodes if host trust is lost.
7. Revoke/rotate compromised tokens.
8. Roll back to an approved signed Operator/driver stack via canary runbook.
9. Restrict patch rights and enforce system-namespace admission/image policies.

### 43.3. Lesson

Privileged infrastructure components are **high-value supply-chain targets**; never give application release automation the same rights to update them.

## 44. Case Study 4 — Changing MIG Profile While Jobs Are Running

**Context:** Platform team reconfigures MIG partition layouts for new batch inference. Several training jobs are running on the GPU node without recent checkpoints.

### 44.1. Risks

Changing partition configurations invalidates active device allocations, triggering resets or interrupting workloads. Resource counts/names may change while scheduler/DevicePlugin state must resync. Job state and temporary data can be lost.

### 44.2. Safe Workflow

- Inventory affected nodes, GPUs, active allocations, and models/data.
- Document approved MIG profiles and target Node resource inventories.
- Checkpoint/suspend jobs using supported workflows; test restores.
- Cordon/drain nodes cleanly rather than reconfiguring en masse.
- Change layouts in maintenance windows using platform tooling, never via privileged app Pods.
- Verify plugin registration/CDI/DRA resource inventories.
- Test inference/training with approved images and the new profile.
- Uncordon scheduling and verify actual workload/device mappings.
- If vendor drivers/firmware require a reboot, follow the node lifecycle runbook.

### 44.3. Lesson

GPU partitioning is not just a scheduler label. It is **device and host state**, so changes must protect availability, data, and isolation together.

## 45. Case Study 5 — Model Registry Token Leaked via Container Image

**Context:** An ML Dockerfile uses a token to pull a private model in `RUN curl`, then deletes the token file in a later layer. The image is pushed to the internal registry; a GPU node with pull-only access can still read all layers.

### 45.1. Breakpoint

Deleting a token in a subsequent Docker layer does not remove it from earlier layers. Anyone with image pull access can inspect layers/history. GPU node isolation does not stop leaks embedded in the image supply chain.

### 45.2. Remediation

1. Revoke/rotate the token immediately at the issuer.
2. Audit registries/mirrors/caches/backups holding the affected image.
3. Rebuild cleanly using proper build secret mechanisms, leaving no secrets in layers/logs.
4. Sign the image/provenance and scan layers for secrets.
5. Move model artifact access to runtime workload identity where suitable, scoped read-only.
6. Inspect CI logs, build caches, and Dockerfile/history exposure.
7. Identify all actors that pulled the artifact during the exposure window.
8. Tighten least-privilege model/data rights and update incident playbooks.

### 45.3. Lesson

GPU/accelerator security begins in the pipeline and artifacts, not only at runtime device assignment.
## 46. Lab A — Read-Only Inspection of GPU Inventory and Pod Placement

> **Environment:** Lab Kubernetes or cluster authorized for read-only metadata access. Requires no Node patch rights, reads no Secrets, and touches no drivers.

### 46.1. Objective

Identify which nodes advertise GPU extended resources, which Pods request devices, and distinguish capacity from actual health/availability.

### 46.2. Observation Commands

```bash
kubectl get nodes -o wide

# Node GPU resource: pick a platform-designated node.
kubectl get node gpu-lab-node-1 \
  -o jsonpath='{.status.capacity.nvidia\.com/gpu}{"\n"}{.status.allocatable.nvidia\.com/gpu}{"\n"}'

kubectl -n gpu-lab get pods -o wide

kubectl -n gpu-lab get pod ml-inference-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}{.spec.containers[*].resources.limits.nvidia\.com/gpu}{"\n"}'
```

Note: JSONPath escaping for resource keys with dots/slashes varies across `kubectl` versions. If output is empty or fails, use `kubectl describe node gpu-lab-node-1` (reading metadata and resources) or an approved JSON query; never assume resources are zero solely from a JSONPath syntax error.

### 46.3. Exercises

1. Does `nvidia.com/gpu` appear in Node capacity?
2. Does `allocatable` equal `capacity`? If not, what hypotheses need checking?
3. Which Pods specify GPU limits/requests, and which run CPU-only?
4. Is the Pod bound to a node; which pool does that node belong to?
5. Do Pods requesting MIG resources use the same name as physical GPU resources?
6. Why does seeing `allocatable: 1` not prove the GPU driver is usable or VRAM is clean?
7. Who owns the GPU Operator and device plugin on that node?

### 46.4. Answers

Node resource counts assist the scheduler yet do not measure full memory isolation or hardware health. Actual device access must be verified across kubelet/runtime/plugin/app and vendor diagnostics. Read-only inventory PASS does not equal security isolation PASS.

## 47. Lab B — Analyzing a GPU Pod Falling Short of Restricted

> **Lab type:** offline manifest review, do not apply.

### 47.1. Intentionally Incomplete Sample Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-baseline-only
  namespace: gpu-lab
spec:
  containers:
    - name: inference
      image: registry.example.invalid/ml/inference@sha256:<approved-digest>
      resources:
        limits:
          nvidia.com/gpu: "1"
      securityContext:
        privileged: false
```

### 47.2. Tasks

- Explain why requesting a GPU resource does not make the Pod Restricted automatically.
- Add non-root, seccomp, no escalation, and `drop ALL` for Linux.
- Pick a suitable writable cache directory if the app previously used `/root/.cache`.
- Check ServiceAccount automount and model registry credentials.
- Determine whether the image needs rebuilding to run as UID 10001.
- Ensure neither `hostPath: /dev` nor `privileged: true` enters the revised manifest.

### 47.3. Concise Solution

Add Pod-level `runAsNonRoot: true` and `seccompProfile.type: RuntimeDefault`; add container-level `allowPrivilegeEscalation: false` and `capabilities.drop: ["ALL"]`. Adjust UID/volume/cache compatibility with the image. Retain the GPU allocation request; apps must not request host-admin privileges.

### 47.4. PASS Criteria

Rendered PodSpec meets target PSS/version in policy tests, app starts on an approved GPU node with the right allocated device, zero `privileged`/`hostPath`, and image signer/digest plus model permissions verified.

## 48. Lab C — Server-Side Dry-Run for a Non-Privileged GPU Pod

> **Environment:** Namespace `gpu-lab` created and PSA-configured by platform; authorized ServiceAccount, holding no production data. Run only `--dry-run=server`; create no real Pods in this lab.

### 48.1. Preparation

Save the refined manifest from Section 15 as `gpu-safe.yaml` in the learner's workspace; swap the placeholder digest for an approved digest if the cluster validates image admission. Match the device resource name to the lab plugin.

### 48.2. Commands

```bash
kubectl auth can-i create pods -n gpu-lab

kubectl apply --dry-run=server -f gpu-safe.yaml
```

### 48.3. Tasks

- Separate admission errors (PSS/registry policy/ServiceAccount) from scheduler errors.
- Confirm resource quantities are integers and GPU requests/limits match.
- Record `securityContext`, `runtimeClass`/CDI config if applicable.
- Identify node labels/taints/affinity required to schedule onto the right node.
- List reasons why dry-run PASS does not prove GPUs are allocated or inference succeeds.
- Record policy version, file checksum, and ticket/owner.

### 48.4. Answers

Server-side dry-run persists no Pod and executes neither device allocation, scheduling, nor runtime. PASS supports API/admission validation only; schedule a canary on a **disposable approved GPU lab node** observing resources, allocation, driver health, and inference tests to certify real GPU execution.

## 49. Lab D — Negative Test: App Attempts `privileged` and Host GPU Devices

> **Lab type:** offline policy-as-code or server-side dry-run inside a PSS Baseline/Restricted lab namespace. Never create a real privileged Pod.

### 49.1. Intentionally Non-Compliant Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-privileged-deny
  namespace: gpu-lab
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: true
      volumeMounts:
        - name: host-dev
          mountPath: /dev
  volumes:
    - name: host-dev
      hostPath:
        path: /dev
```

### 49.2. Tasks

1. Predict which fields PSS Baseline/Restricted will flag.
2. If testing admission in a sandbox, run `--dry-run=server` with active policies.
3. Verify the denial cites `privileged`/`hostPath`, not missing RBAC permissions.
4. Rewrite without `privileged`/`hostPath`, allocating GPUs strictly via the plugin.
5. Identify when a platform node driver agent might require a separate scoped exemption.
6. Confirm the app ServiceAccount cannot patch the Operator/Node.

### 49.3. Answers

`privileged: true` and direct `hostPath` violate Baseline/Restricted. Device plugin/CRI integration handles GPU allocation; never use `hostPath` across `/dev` as a workaround. System agent exemptions, if truly required, need separate namespaces, identities, and tickets.

## 50. Lab E — Comparing Full GPU, MIG, and Time-Slicing by Threat Model

> **Lab type:** offline decision table; never alter MIG modes or reset GPUs.

### 50.1. Scenario

Three workloads exist: (A) batch image classification on public internal data; (B) inference on sensitive customer data; (C) notebooks executing user-submitted external code.

### 50.2. Option Matrix

| Mode | A: trusted/public | B: sensitive customer data | C: untrusted code |
|---|---|---|---|
| Dedicated physical GPU | Viable | Usually a strong option to review | Consider dedicated node/VM |
| MIG partition | Viable if supported | Only when vendor guarantees suffice | Requires strict threat review |
| Time-slicing | Viable after review | Not sufficiently secure by default | Not suitable by default |
| MPS sharing | Consider | Not sufficiently secure by default | Not suitable by default |
| vGPU/VM isolation | Platform-dependent | Inspect hypervisor/IOMMU security | Can help when properly configured |
| Shared driver/no extra isolation | Must understand risks | Restrict | Usually unsuitable |

### 50.3. Tasks

- Define attacker goals, data sensitivity, and permitted co-tenants.
- Query vendors on VRAM isolation, reset/scrub, firmware, and debug/profiling access.
- Design GPU quotas, node pool separation, and egress policies.
- List metrics to monitor while sharing.
- Record `UNKNOWN` instead of asserting MIG/vGPU has zero side channels.
- Explain how to validate with approved test patterns without reading other tenants' data.

### 50.4. Answers

No single mode fits all workloads. For untrusted tenants or highly sensitive data, prioritize confirmed isolation and minimize shared hardware. Time-slicing/MPS optimize utilization rather than proving memory/data confidentiality.

## 51. Lab F — Auditing GPU Operator/Device Plugin Least Privilege

> **Environment:** read-only platform metadata or mock manifests; never patch/restart DaemonSets.

### 51.1. Inspect Lab Platform Namespace

```bash
kubectl -n gpu-system-lab get daemonsets

kubectl -n gpu-system-lab get serviceaccounts

kubectl -n gpu-system-lab get pods -o wide
```

If the namespace does not exist, use platform-provided sample YAML instead of scanning every system namespace. Never read Secrets or copy `hostPath` runtime configs.

### 51.2. Tasks

- Inventory DaemonSets: driver, plugin, runtime toolkit, monitoring.
- Locate Pods using `privileged`, `hostNetwork`, `hostPID`, `hostPath`, and writable mounts.
- Check NodePool scope/tolerations/affinity.
- Inspect ServiceAccount RBAC for each component.
- Determine who can patch Operator images/CRDs/runtime configs.
- Verify image digests/signers and policy exceptions.
- Classify every permission as required, replaceable, or unreviewed.
- Assess consequences if the Operator is compromised.

### 51.3. Answers

"Having GPUs" does not automatically mean the Operator needs `cluster-admin` or apps need `privileged`. Every host-level permission needs justification, an owner, and tests. Approved node agents may need special permissions that must never be handed to ML tenants.

## 52. Lab G — Classifying `Pending`, Allocation Errors, and GPU OOMs

> **Lab type:** analyze simulated events only; never run GPU loads to provoke OOMs/driver resets.

### 52.1. Data

```text
Case A: 0/4 nodes available: Insufficient nvidia.com/gpu
Case B: Pod admission forbidden: privileged containers
Case C: Device allocation failed: CDI device not found
Case D: Pod Running; framework logs "CUDA out of memory"
Case E: Node logs show persistent ECC faults and GPU health downgrade
Case F: App falls back to CPU but Pod allocated accelerator resource
```

### 52.2. Assign to the Right Layer

- A: scheduler/resource capacity.
- B: Pod Security Admission.
- C: device plugin/CDI/runtime integration.
- D: GPU VRAM/model workload settings (distinct from host RAM OOM).
- E: hardware/driver health.
- F: application/framework visibility/version/logic; check actual allocation.

### 52.3. Remediation Tasks

For each case, assign an owner and final verification test. Never pick "enable privileged," "mount `/dev`," or "disable seccomp" as the default action.

### 52.4. PASS Criteria

Fix the right layer, preserve PSS/least privilege, and prove the app works on an approved node. For persistent hardware health faults, quarantine/repair the node instead of retrying infinitely.

## 53. Lab H — Negative Test for Tenant Authorization on GPU Pools

> **Lab type:** policy simulation or sandbox admission; never target production GPUs.

### 53.1. Hypothetical Policy

Only namespace `ml-prod` and ServiceAccount `ml-inference` may use GPU pool `gpu-sensitive` with resource `nvidia.com/gpu`, approved images, and Restricted Pods. A dev team is restricted to CPU jobs in `dev`.

### 53.2. Test Matrix

| Identity/workload | Request | Expected |
|---|---|---|
| `ml-prod/ml-inference` | GPU=1, approved image, restricted, right affinity | ALLOW |
| `dev/default` | GPU=1 on sensitive pool | DENY |
| `dev/default` | Sensitive + wildcard toleration | DENY |
| `dev/default` | `spec.nodeName` targeting sensitive node | DENY |
| `ml-prod/ml-inference` | Privileged + `hostPath: /dev` | DENY |
| `ml-prod/ml-inference` | Missing image signer | DENY/HOLD per release policy |
| `ml-prod/ml-inference` | Unknown DeviceClass/DRA claim | DENY |
| Approved Operator SA | Driver maintenance exemption | Scoped ALLOW + audit |

### 53.3. Tasks

- Design policy intent for namespace/SA, tolerations, affinity, `nodeName`, and resource classes.
- Record users/ServiceAccounts allowed to patch Deployments/Jobs in the namespace.
- Ensure denial tests fail due to policy rather than quota/CPU/manifest syntax errors.
- Separately review platform admin bypasses/exemptions.
- Cover direct Pod creation, controller-created Pods, and custom schedulers.
- Add alerts for unauthorized GPU access attempts.

### 53.4. Lesson

A Kubernetes `nvidia.com/gpu` request can be syntactically valid YAML for many users; **admission** and organizational permissions decide which tenants may access sensitive GPUs.

## 54. Lab I — Canary Driver Update Drill on a GPU Node

> **Lab type:** tabletop; never run real driver installers, reboots, or `nvidia-smi --gpu-reset`.

### 54.1. Scenario

Platform plans a driver upgrade to patch a CVE. Two different GPU models run active workloads, one with MIG enabled. An 18-hour training job lacks checkpoints, alongside batch inference with availability requirements.

### 54.2. Tasks

1. Inventory affected nodes, GPU models, and driver/firmware/Operator versions.
2. Check vendor compatibility matrix and advisories.
3. Verify image/model data ownership and output/checkpoint persistence.
4. Schedule canaries per GPU model and MIG profile.
5. Cordon/drain and restore jobs per acceptable policy.
6. Stage approved rollback driver packages/Operator images.
7. Test cold Pod creation, plugin resource registration, CDI/CRI, and framework GPU compute.
8. Check GPU health, ECC/Xid, telemetry, IAM, and trusted Node labels.
9. Keep system privileged exemptions narrow; keep app namespaces Restricted.
10. Define GO/HOLD/ROLLBACK from evidence.

### 54.3. Answers

Never upgrade an entire pool simultaneously, lose training data during Pod/driver resets, or disable module signing/node protections to force driver installation. Canaries and checkpoints/rollback protect operations, while signed artifacts/RBAC protect the supply chain and hosts.

## 55. Lab J — Tabletop Incident: GPU Memory and Model Credential Exposure

> **Lab type:** incident drill; never access another tenant's GPU data or dump real memory.

### 55.1. Scenario

An inference Pod holding a private model shares a GPU via time-slicing with a notebook running untrusted code. Operators see anomalous driver resets, and the model registry logs token usage from outside the expected namespace. Determine whether data leaked without guessing.

### 55.2. Tasks

1. Declare incident severity and data classification.
2. Preserve GPU node/driver/operator/CRI events and registry/cloud IAM audits.
3. Identify Pods/tenants/allocated devices, sharing mode, and node co-residents.
4. Inspect credential issuance/usage, Secret storage, and model artifact access.
5. Pause sharing or segregate workloads per approval; isolate node if needed.
6. Revoke/rotate exposed model tokens at the issuer, not merely deleting the Pod.
7. Consult vendor guidance on context teardown/reset/memory isolation.
8. Verify driver/Operator image integrity and host access.
9. Rebuild the node if host state is untrusted; redeploy approved images onto a trusted pool.
10. Write a report separating verified data access, possible exposure, and unknowns.
11. Fix admission/supply-chain permissions to prevent recurrence.
12. Run positive/negative tenant isolation tests before reopening.

### 55.3. Answers

Do not conclude a VRAM leak occurred purely from a driver reset; nor claim data is safe merely because the Pod was deleted. Rely on vendor/platform evidence, IAM logs, memory isolation design, and forensic context, alongside credential revocation and host recovery.

### 55.4. Completion Criteria

Includes timeline/actors/assets, policy-aligned containment/notification, affected models/datasets, documented uncertainty, mitigation deadlines, approved isolation profiles, and post-recovery validation.
## 56. Pre-Production GPU and Accelerator Security Checklist

### 56.1. Trust Model and Hardware

- [ ] Workloads/data/models classified by sensitivity and tenant trust.
- [ ] Dedicated GPU/MIG/vGPU/time-slicing chosen based on threat model and vendor guarantees.
- [ ] Never assume a GPU resource count guarantees exclusive physical ownership.
- [ ] VRAM isolation/context teardown/reset evidence obtained for sharing modes where required.
- [ ] GPU model/firmware/driver/kernel/CRI compatibility documented.
- [ ] Node security baseline, disk encryption, and hardware lifecycle verified.
- [ ] Driver/firmware advisories, patch ownership, and deadlines defined.
- [ ] IOMMU/PCIe/SR-IOV/RDMA risks reviewed when using accelerator networking.
- [ ] No untrusted co-tenants outside policy, or isolation proven.

### 56.2. Kubernetes Device Allocation and Node Placement

- [ ] Device plugin/DRA driver/Operator trusted and version-pinned.
- [ ] Node `capacity`/`allocatable` reflects expected resource names/modes.
- [ ] GPU requests/limits match integer/resource semantics of the plugin.
- [ ] `ResourceQuota`/priority/batch queues configured per tenant budget.
- [ ] CDI/CRI/runtime exposes only allocated devices/mounts; never mount entire `/dev`.
- [ ] Node pool labels/taints managed from a trusted source of truth.
- [ ] Sensitive Pods specify required affinity and exact tolerations.
- [ ] Admission blocks unauthorized GPU pools/DeviceClasses/`nodeName`/bindings.
- [ ] Trusted labels, Node authorizer/NodeRestriction, and cluster Node RBAC reviewed.
- [ ] Autoscaler/new nodes provision approved drivers/firmware/plugins, labels/taints, and IAM.
- [ ] GPU pools have sufficient zones/capacity; DR never falls back to untrusted pools.
- [ ] DaemonSets have valid node scopes and privileged permissions.

### 56.3. Pod/Container Runtime

- [ ] Application Pods run non-privileged wherever design allows.
- [ ] Appropriate PSS Restricted/Baseline enforced separately from system namespaces.
- [ ] No unapproved `hostPath: /dev`, runtime sockets, `hostPID`, or `hostNetwork`.
- [ ] No unneeded `SYS_ADMIN`/`NET_ADMIN` or extra capabilities.
- [ ] Non-root/no privilege escalation/drop ALL/seccomp tested.
- [ ] App compatible with UID, file ownership, model caches, and writable scratch.
- [ ] Apps never install drivers/kernel modules via startup privileges.
- [ ] Init/sidecar/debug Pods do not re-open host/device access.
- [ ] GPU device allocation verified on fresh Pods, not stale cached Pods alone.
- [ ] GPU sharing/memory profiles validated on actual model/driver combinations.

### 56.4. Operator, Driver, and Platform Trust

- [ ] GPU Operator/driver/device plugin images carry provenance/signers and release approvals.
- [ ] Privileged DaemonSets in system namespaces have owners, justifications, and audits.
- [ ] ServiceAccounts/controller RBAC avoid unnecessary `cluster-admin` defaults.
- [ ] Only platform identities may patch Operator/NodePool/runtime configurations.
- [ ] Host mounts, CDI specs, kubelet sockets, and node credentials protected.
- [ ] Node patches/driver upgrades use canaries, checkpoints, and rollbacks.
- [ ] Metrics exporters never read tenant models/data or hold admin IAM.
- [ ] API audits alert on anomalous Operator image/CRD/Node taint/label changes.

### 56.5. Supply Chain, Data, and IAM

- [ ] App/base/framework/container images pin digests with scanning/SBOM/signatures.
- [ ] CUDA/ROCm/native dependencies and vendor advisories tracked.
- [ ] Model weights/checkpoints carry provenance, checksums, and narrow read permissions.
- [ ] No downloading executables or running `pip install` from untrusted sources at startup.
- [ ] No model/registry/cloud tokens embedded in image layers/logs/args.
- [ ] Workload identities separated from node IAM, CI publishers, and device admins.
- [ ] Secrets/projected tokens use proper issuer/audience/TTL/rotation.
- [ ] Model artifacts, data outputs, PVCs/checkpoints, and local caches have encryption/lifecycle controls.
- [ ] CNI/NetworkPolicy/egress/RDMA fabric segmentation configured appropriately.
- [ ] Never treat dedicated nodes or PSS Restricted as complete proof of data confidentiality.

### 56.6. Verification, Observability, and Recovery

- [ ] Positive test: approved non-privileged Pod receives the right GPU and completes compute.
- [ ] Negative test: unapproved app `privileged`/`hostPath` device request is DENIED.
- [ ] Negative test: wrong tenant requesting GPU/DeviceClass/sensitive pool is DENIED.
- [ ] Positive test: driver/plugin/CRI/CDI compatibility verified on newly provisioned nodes.
- [ ] GPU VRAM/health, ECC/Xid/error metrics, and allocation mappings collected.
- [ ] GPU OOM distinguished from host OOM under safe lab data/limits.
- [ ] MIG/time-sharing isolation tested per vendor-approved protocol where used.
- [ ] Canary driver updates, rollbacks, and checkpoint restores rehearsed.
- [ ] Fail-safe runbooks ready for resource shortages/Node NotReady/registry outages.
- [ ] Incident process covers evidence preservation, quarantine, revocation, and reimaging when needed.
- [ ] Every `UNKNOWN`/exception has an owner, expiry, and risk acceptance.
- [ ] Releases decided as GO/HOLD/ROLLBACK from evidence, never "Pod Running" alone.

## 57. GPU Workload and Special-Privilege Verification Record Template

```text
GPU-WORKLOAD-REVIEW-ID:
Service / owner / environment:
Data classification / model sensitivity:
Tenant trust model / co-tenants:
Cluster / namespace / ServiceAccount:
GPU node pool / node identity / zone:
Node OS / kernel / container runtime:
GPU vendor / model / firmware / driver:
GPU mode: dedicated / MIG / vGPU / time-slicing / MPS / other:
Vendor isolation guarantees / version / evidence:
Device plugin / DRA driver / Operator version:
Device resource name / DeviceClass:
GPU request/limit / assigned device or profile:
CDI/CRI compatibility / allocation test:
Node taints / trusted labels / affinity:
Node IAM / workload identity / metadata protection:
Pod Security level/version and exceptions:
App securityContext / user / seccomp / capabilities:
Host device mounts / hostPath / privileged use:
App image digest / signer / SBOM / scan:
Driver/Operator image provenance / approvals:
Framework/CUDA/ROCm compatibility:
Model artifact checksum/provenance/source:
Object storage / model registry permissions:
Secrets / KMS / PVC / local cache lifecycle:
NetworkPolicy / egress / RDMA fabric restrictions:
Quota / priority / GPU sharing fairness:
GPU health metrics / ECC/Xid baseline:
Positive GPU allocation and compute test:
Negative privileged/hostPath Pod policy test:
Negative unauthorized tenant device request test:
Cold node test / plugin registration:
Driver/MIG update and rollback plan:
Checkpoint/DR test:
Exception ID / owner / expiry:
Incident/quarantine runbook:
Decision = GO / HOLD / BLOCK / ISOLATE / ROLLBACK
Evidence IDs / approvers / follow-up deadline:
```

### 57.1. Evidence Handling Rules

Never paste Kubernetes Secret `data`, model registry tokens, cloud keys, GPU memory dumps, private model weights, customer datasets, or unredacted profiler traces into ordinary tickets. Store metadata or references pointing to access-controlled evidence stores.

### 57.2. Decision Guidelines

- **GO:** approved GPU platform, least-privilege app, allocated device tests PASS, suitable isolation/data trust, recovery/capacity PASS.
- **HOLD:** unclear VRAM isolation, plugin/driver version mismatch, missing image provenance, or untested compatibility.
- **BLOCK/ISOLATE:** untrusted Pod granted privileged device access violating policy, suspected driver/firmware compromise, or severe data exposure.
- **ROLLBACK:** driver/Operator/MIG update causes regressions and a trusted known-good path exists.

## 58. Common Misconceptions About GPU Privileges

| Misconception | Reality |
|---|---|
| "To use a GPU, you must set `privileged=true`." | GPU apps normally need only the allocated device via plugin/runtime integration. |
| "A GPU resource request automatically installs the kernel driver." | Drivers must be provisioned on the platform/node. |
| "`nvidia.com/gpu: 1` guarantees an exclusive physical GPU." | Depends on plugin, MIG, and sharing configuration. |
| "Getting a GPU resource grants permission to access every GPU." | Must check actual device allocation/runtime access; never expose host devices broadly. |
| "A GPU request acts as a VRAM quota." | Does not enforce hard VRAM limits like host RAM cgroups. |
| "`CUDA_VISIBLE_DEVICES` is a security boundary." | Only a library device-visibility hint; does not replace runtime/device authorization. |
| "Mounting `/dev` read-only is a safe way to pass GPUs." | Can expose unrelated devices and bypass allocation scope. |
| "If an app Pod hits a driver error, adding `SYS_ADMIN` fixes it." | Diagnose driver/kernel/ABI/runtime; never elevate privileges by default. |
| "Drivers/Operators cannot affect application secrets." | Host-level compromise can expose Pods/volumes on that node. |
| "Device plugins need no auditing because they only allocate resources." | Plugins dictate device mappings and carry host-level trust. |
| "CDI automatically encrypts and protects GPU memory." | CDI is a device integration spec, not a confidentiality mechanism. |
| "A DRA `ResourceClaim` proves tenant isolation." | Claims handle allocation, not hardware memory isolation. |
| "MIG offers identical security guarantees across all GPUs." | Depends on model, driver, profile, and vendor guidance. |
| "MIG creates multiple independent failure domains." | Instances can share a physical GPU, driver, and power domain. |
| "Time-slicing isolates VRAM completely." | Never infer memory isolation from scheduling/replica counts. |
| "MPS equals an isolated VM." | No; assess mode/hardware and shared-context risks. |
| "GPU memory is scrubbed merely because the Pod was deleted." | Requires vendor guarantees and reset/teardown evidence. |
| "PSS Restricted automatically audits GPU device permissions." | It validates Pod fields, not full GPU driver/runtime/memory behavior. |
| "Because the GPU Operator is privileged, the app must be privileged too." | Two distinct trust boundaries. |
| "A signed Operator image means firmware is guaranteed safe." | Verify node/firmware/driver trust and evidence scope. |
| "A dedicated GPU node automatically locks out other tenants." | Requires RBAC/admission/taints/affinity/trusted labels. |
| "When GPU nodes lack capacity, dropping affinity is fine." | Can violate data security; add approved capacity instead. |
| "GPU exporters need broad visibility so they can read everything." | Telemetry needs least privilege and privacy review. |
| "Model files are just data and carry no code risk." | Some loaders/formats carry code execution risks; verify source/format. |
| "App SBOMs always cover host firmware/drivers." | Host/driver inventories and advisories must be tracked separately. |
| "GPU OOM = container memory limit exceeded." | VRAM and host RAM are two different resource domains. |
| "Pod Running proves the framework uses the GPU." | Could be CPU fallback or GPU initialization failure. |
| "A clean driver upgrade means every job is healthy." | Run model/version-specific inference/training regression tests. |
| "Data loss after a GPU reset is just an app bug." | Resets affect active contexts; platforms need checkpoint plans. |
| "NetworkPolicy automatically secures RDMA fabrics." | RDMA/SR-IOV take separate data paths requiring vendor/fabric review. |
| "A Confidential GPU product name proves end-to-end data protection." | Verify attestation, key release, and model/driver/hardware coverage. |

## 59. Self-Assessment Questions with Answers

**Q1.** Do GPU apps always need `privileged: true`?  
**Answer:** No. With proper driver/device plugin/runtime integration, apps normally use allocated devices inside least-privilege Pods.

**Q2.** How does the host GPU driver differ from user-space CUDA libraries inside the image?  
**Answer:** The kernel driver manages hardware on the node; user-space libraries/frameworks inside the image must match the host driver/runtime compatibility matrix.

**Q3.** Does `nvidia.com/gpu: "1"` guarantee an exclusive physical GPU?  
**Answer:** No; it depends on plugin, MIG, sharing mode, and resource semantics.

**Q4.** Can an extended GPU resource request `0.5` in the basic plugin model?  
**Answer:** Not in the standard integer extended-resource model; sharing requires an appropriate provider mechanism.

**Q5.** What does a device plugin do?  
**Answer:** Registers/updates devices, reports resource availability/health, and assists kubelet/runtime allocation via the API.

**Q6.** Does CDI protect model weights/VRAM?  
**Answer:** Not by default; CDI describes runtime device integration.

**Q7.** Does a DRA `ResourceClaim` prove the GPU scrubbed the previous tenant's data?  
**Answer:** No; separate isolation guarantees and verification tests are required.

**Q8.** Does PSS Restricted automatically ban legitimate GPU apps?  
**Answer:** Not by default; it restricts Pod security fields, provided vendor runtime integration is compatible.

**Q9.** When an app Pod fails to detect a GPU, why should you not mount host `/dev`?  
**Answer:** It risks exposing unrelated devices and host access, bypassing resource allocation and security boundaries.

**Q10.** How do MIG and time-slicing differ in security?  
**Answer:** MIG offers hardware partitioning on supported models; time-slicing mainly shares execution time without automatically guaranteeing VRAM isolation.

**Q11.** Is `CUDA_VISIBLE_DEVICES` a reliable access control?  
**Answer:** No, it is a library visibility hint; the runtime must restrict device access.

**Q12.** Does a GPU resource request automatically cap an app's GPU VRAM?  
**Answer:** Not like default host memory cgroups; vendor-specific profiles/limits and monitoring are needed.

**Q13.** Why is an Operator compromise more dangerous than a regular app compromise?  
**Answer:** Operator/driver agents often hold host/kernel/runtime config privileges, impacting multiple Pods and devices.

**Q14.** Does a dedicated GPU node pool automatically isolate workloads from cloud node IAM?  
**Answer:** No; node IAM, metadata protections, and workload identities must be governed separately.

**Q15.** Does `kubectl apply --dry-run=server` PASS mean GPU allocation succeeded?  
**Answer:** No; dry-run does not execute scheduler/runtime GPU allocation.

**Q16.** How should `Pod Pending: Insufficient nvidia.com/gpu` be handled?  
**Answer:** Inspect resource availability/health/plugins, node affinity/taints, quotas, and approved capacity; never enable `privileged`.

**Q17.** Is a GPU OOM always caused by low `limits.memory`?  
**Answer:** No; GPU VRAM and host RAM are separate memory domains.

**Q18.** Should driver patches roll out across the entire GPU cluster at once?  
**Answer:** Not by default; use canaries, compatibility testing, checkpoints/HA, and rollbacks.

**Q19.** When a GPU memory leak is suspected, is deleting the Pod proof that no data remains?  
**Answer:** No; check vendor guidance, telemetry/forensic evidence, reset/host security review, and credential controls.

**Q20.** What three tests matter most before opening a GPU pool to tenants?  
**Answer:** Positive authorized allocation/compute; negative unauthorized GPU/privileged host access; and platform/driver/memory isolation validation for your hardware/sharing mode alongside incident/recovery readiness.

## 60. Key Terminology

- **Accelerator:** Specialized hardware such as GPUs, TPUs, FPGAs, ASICs, or NICs.
- **GPU device plugin:** Kubernetes component advertising GPU resources and allocating them via kubelet integration.
- **Extended resource:** Vendor-defined resource such as `nvidia.com/gpu`.
- **DRA — Dynamic Resource Allocation:** Kubernetes model allocating devices via claims/classes/drivers depending on version.
- **CDI — Container Device Interface:** Format/integration for runtime device configuration.
- **CRI — Container Runtime Interface:** Interface kubelet uses to operate containers.
- **GPU Operator:** Software managing the lifecycle of drivers, plugins, runtimes, and telemetry.
- **Kernel driver:** Host module managing the GPU.
- **Firmware:** Software executing on hardware/devices.
- **CUDA / ROCm / oneAPI:** Vendor programming/runtime ecosystems.
- **Device node:** Entry under `/dev` allowing user-space to interact with a device.
- **IOCTL:** System call communicating control commands to a driver.
- **Device cgroup:** Linux/container runtime mechanism restricting access by device numbers.
- **Privileged container:** Container granted very broad host privileges.
- **HostPath:** Volume mounting a host path; sensitive for device/CRI sockets.
- **PSS / PSA:** Pod Security Standards and Pod Security Admission.
- **RunAsNonRoot / seccomp / capability drop:** Linux Pod hardening controls.
- **MIG — Multi-Instance GPU:** Hardware GPU partitioning on supported models.
- **MPS — Multi-Process Service:** Mechanism allowing processes to share GPU execution.
- **Time-slicing:** Sharing GPU execution time across workloads.
- **vGPU:** Virtualized GPU resource with implementation-specific isolation.
- **GPU VRAM:** Memory on the accelerator, distinct from host RAM.
- **Data remanence:** Data potentially lingering after resource release.
- **GPU context:** Execution/memory state of a GPU process.
- **IOMMU:** Component governing DMA protection and mapping.
- **SR-IOV / VFIO / RDMA:** Network/device virtualization and direct memory access technologies.
- **GPUDirect:** GPU-centric high-performance data path depending on vendor/platform.
- **GPU OOM:** Accelerator memory exhaustion, distinct from host memory OOM.
- **ECC / Xid:** Vendor GPU health/error signal groups.
- **Node taint / toleration / nodeAffinity:** Scheduling controls, not security identities by themselves.
- **Trusted node pool:** Pool provisioned/verified by platform against a security baseline.
- **Workload identity:** Application identity used to access cloud/data/APIs.
- **SBOM/provenance/signature:** Evidence of components, build origin, and artifact authenticity.
- **Attestation:** Evidence certifying hardware/software/build attributes per trust model.
- **Canary:** Limited trial rollout prior to broad deployment.
- **Checkpoint:** Computation state snapshot enabling resume after interruption.
- **Blast radius:** Impact scope when a node, driver, or app is compromised.
- **Defense in depth:** Independent, complementary control layers.

## 61. Official Technical Documentation to Consult

Documentation and APIs change across Kubernetes releases, GPU models, drivers/plugins/Operators, and cloud providers. Before deploying to production, read the exact matching **version**:

- Kubernetes — Device Plugins: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/
- Kubernetes — Schedule GPUs: https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/
- Kubernetes — Dynamic Resource Allocation: https://kubernetes.io/docs/concepts/scheduling-eviction/dynamic-resource-allocation/
- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Assign Pods to Nodes: https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/
- Kubernetes — Taints and Tolerations: https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/
- Kubernetes — Resource Quotas: https://kubernetes.io/docs/concepts/policy/resource-quotas/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/
- Kubernetes — RuntimeClass: https://kubernetes.io/docs/concepts/containers/runtime-class/
- Kubernetes — NetworkPolicy: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Kubelet Device Manager docs/source: https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/device-plugins/
- Container Device Interface: https://github.com/cncf-tags/container-device-interface
- NVIDIA — GPU Operator: https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/
- NVIDIA — Kubernetes Device Plugin: https://github.com/NVIDIA/k8s-device-plugin
- NVIDIA — MIG User Guide: https://docs.nvidia.com/datacenter/tesla/mig-user-guide/
- NVIDIA — CUDA Compatibility: https://docs.nvidia.com/deploy/cuda-compatibility/
- AMD — ROCm Documentation: https://rocm.docs.amd.com/
- Intel — GPU Device Plugin: https://github.com/intel/intel-device-plugins-for-kubernetes
- CISA Known Exploited Vulnerabilities: https://www.cisa.gov/known-exploited-vulnerabilities-catalog

**Version Limits:** DRA schema/stability, CDI integration, MIG naming/partition behavior, time-slicing, driver security advisories, IOMMU support, OS drivers, and Device Plugin API capabilities must be verified against your real version. Examples with `sha256:<approved-digest>`, `registry.example.invalid`, and policy pseudocode are illustrative, not certified production manifests.

## 62. Summary: GPUs Do Not Demand Privileged Apps, Yet GPU Infrastructure Is High-Trust

Accelerators deliver performance alongside a large attack surface: host kernel drivers, firmware, device nodes, runtime hooks/CDI, Operators/DaemonSets, VRAM, shared compute contexts, RDMA fabrics, model weights, and training datasets.

Ten principles to remember:

1. **Separate roles:** ML apps generally need access to the **allocated GPU**, not host root; driver installers/Operators may need infrastructure privileges and must be isolated.
2. **Allocate officially:** use appropriate device plugins/DRA/runtime integration; avoid `hostPath` over all `/dev` or privileged workarounds.
3. **Resource count is not a guarantee:** `nvidia.com/gpu: 1` does not imply an exclusive physical GPU, VRAM quota, or data scrubbing.
4. **Verify sharing:** MIG, time-slicing, MPS, and vGPUs carry differing guarantees; never assume cross-tenant isolation by default.
5. **Keep Pods least-privilege:** non-root, no escalation, drop capabilities, seccomp, PSS, and no runtime sockets.
6. **Protect drivers/Operators:** trusted image/firmware releases, separate privileged namespaces/SAs, Node RBAC, auditing, and driver canary/rollback.
7. **Isolate data and identity:** model registry secrets, datasets, checkpoints, node IAM, and egress scopes must not be conflated with GPU allocation.
8. **Placement is not full security:** taints/affinity/trusted labels require admission blocking untrusted tenants plus real Pod→GPU/node verification.
9. **GPU incidents can be host incidents:** when compromise is suspected, preserve evidence, isolate nodes, rotate credentials, and rebuild when needed; never treat Pod delete/reset as proof of cleanliness.
10. **Verify in layers:** policy/dry-run, scheduler/resource availability, device allocation, driver/framework compatibility, app compute tests, negative isolation tests, and recovery/incident readiness.

**Core Message:** A secure GPU workload is not defined by "the container saw a GPU," but by proving **who was allocated which device, through which trusted driver/runtime, with which exact privileges, which tenants and data could be affected, and what happens when the device, node, or supply chain is compromised**. If the answer is merely "run the Pod privileged to avoid errors," the architecture fails DevSecOps requirements.
