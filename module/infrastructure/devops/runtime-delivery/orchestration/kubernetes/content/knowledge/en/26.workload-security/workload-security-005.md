# Restricting Privileged Containers, Host Namespaces, and hostPath

Kubernetes runs workloads as Pods on shared nodes, yet **a Pod is not automatically an absolute security boundary between an application and its host**. Pod spec fields such as `securityContext.privileged`, `hostNetwork`, `hostPID`, `hostIPC`, and `hostPath` volumes can weaken or bypass the isolation layers normally established by the container runtime and operating system. A misconfigured manifest on a shared cluster can allow an application to access node resources, interfere with neighboring workloads, or expose sensitive data.

For the vast majority of standard HTTP services, workers, data-processing Jobs, or databases, **privileged containers, host namespaces, and host path mounts are unnecessary**. Treat these settings as **high-risk exceptions** reserved for approved platform components rather than quick fixes for permission errors.

This lesson belongs to the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The module spans Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing deployment, updates, monitoring, and workload troubleshooting under **desired state** and **safe operation** principles. Here, the focus is understanding special Pod privileges accurately, preventing unnecessary configurations, and establishing safe verification and exception workflows.

**Learning Objectives:**

1. Identify high-risk fields: `privileged`, `hostNetwork`, `hostPID`, `hostIPC`, and `volumes[].hostPath`.
2. Distinguish **root inside a container**, Linux capabilities, privilege escalation, privileged containers, and sharing node namespaces.
3. Explain risks to the node, neighboring containers, data, administrative sockets, and scheduling when using `hostPath`.
4. Distinguish **Pod Security Standards** (Privileged/Baseline/Restricted), **Pod Security Admission** (enforce/audit/warn), and RBAC/custom admission.
5. Write regular Pod specs following least privilege using `securityContext`, seccomp, dropped capabilities, non-root, and minimal-privilege volumes.
6. Understand why indirect Pod creation via Deployments/DaemonSets/Jobs and editing namespace labels must be governed.
7. Practice in a sandbox namespace: deploy a valid Restricted Pod, then run **server-side dry-run only** to observe admission rejecting `privileged`, host namespaces, and `hostPath`, **without running dangerous containers**.
8. Maintain a checklist, troubleshooting runbook, and exception review criteria for node agents, CSI, CNI, and log collectors.

## 1. Container and Pod Isolation Boundaries

A typical Linux container relies on kernel and runtime primitives such as namespaces, cgroups, Linux capabilities, seccomp, Linux Security Modules, and filesystem boundaries. Kubernetes orchestrates these properties through the Pod spec alongside cluster policies.

```mermaid
flowchart TD
    U["Dev / CI / GitOps creates workload"] --> API["Kubernetes API server"]
    API --> AUTH["Authentication + Authorization/RBAC"]
    AUTH --> ADM["Admission: Pod Security and extra policies"]
    ADM --> CTRL["Deployment/Job/DaemonSet controller"]
    CTRL --> POD["Final Pod spec"]
    POD --> KUBE["Kubelet + container runtime on node"]
    KUBE --> ISO["Namespaces / cgroups / seccomp / capabilities"]
    ISO --> APP["Application process"]
    POD -. "privileged / host namespace / hostPath can widen access" .-> HOST["Kernel, network, filesystem, and node services"]
```

**Container isolation is not equivalent to an independent virtual machine.** Containers on the same node share the host kernel. Privileged options expose container processes more directly to the host kernel, namespaces, or filesystem.

### 1.1. Distinct Control Layers

| Layer | Components | Control Question |
| --- | --- | --- |
| Identity | ServiceAccount, token, authentication | Which identity is the workload/CI using to call the API? |
| API permissions | RBAC/authorization | Can that identity create/modify Pods or controllers? |
| Pod spec validation | Pod Security Admission, validating admission | Can the manifest be persisted if it requests dangerous privileges? |
| Runtime | Kubelet, container runtime, Linux security | What privileges does the process hold once running on a node? |
| Connectivity | CNI, NetworkPolicy, node network | Where can the process connect over the network? |
| Storage | PVC/PV, `emptyDir`, `hostPath` | Whose files can the container see, and how long is data retained? |
| Observability | API audit, Events, telemetry | Who requested privileges, and which workloads violate baseline? |

**Restricting API permissions does not replace validating Pod specs.** Any user authorized to create/edit Pods or controllers containing Pod templates can influence runtime privileges unless admission blocks them.

### 1.2. Three Questions to Answer When Reading Any Manifest

1. **What is the container allowed to do?** Check `securityContext.privileged`, UID, capabilities, `allowPrivilegeEscalation`, and seccomp.
2. **Which namespaces does the container use?** Check `hostNetwork`, `hostPID`, and `hostIPC` in the Pod spec.
3. **What data can the container see?** Check `volumes[].hostPath`, PVCs, Secrets, ServiceAccount tokens, `mountPath`, and `readOnly`.

Checking `privileged: false` alone while ignoring host namespaces and `hostPath` is insufficient.

## 2. `privileged` Containers: Meaning and Risks

This field lives in **each container's `securityContext`**:

```yaml
# DANGEROUS CONFIGURATION SNIPPET — for recognition only, DO NOT apply.
containers:
  - name: node-tool
    image: example.invalid/node-tool:demo
    securityContext:
      privileged: true
```

`privileged: true` instructs the runtime to run the container with very broad privileges, weakening many standard isolation barriers. Exact impact depends on the container runtime, OS, cluster setup, and additional sandboxing, yet **it must never be treated as a way to grant write access to a single directory**.

### 2.1. Why Is `privileged` Especially Sensitive?

- The container can receive **broad Linux capabilities** and host device access beyond normal defaults.
- Certain seccomp/AppArmor/LSM protections or how the runtime enforces them may be altered or weakened in privileged mode; verify platform specifics.
- Processes can interact with kernel resources, devices, or sensitive namespaces per OS/runtime capabilities.
- Combined with host namespaces, `hostPath`, or node admin sockets, **impact can easily escape the Pod**.
- An RCE vulnerability in an overly privileged app carries far higher impact than in a container sandboxed under default/restricted settings.

**A privileged container does not mean "more CPU/RAM."** CPU and memory quotas come from cgroups and `resources`, completely separate from kernel/host privileges.

### 2.2. Four Frequently Confused Fields

| Field | What It Changes | Key Takeaway |
| --- | --- | --- |
| `runAsUser: 0` | Process runs as UID 0 inside container context | Root UID **is not automatically equal to `privileged: true`** |
| `capabilities.add` | Adds a named Linux capability | Narrower than `privileged`, still requires review |
| `allowPrivilegeEscalation: false` | Blocks gaining extra privileges across certain exec paths | Does not remove existing privileges or capabilities |
| `privileged: true` | Requests broad runtime privileged mode | High risk; blocked by Pod Security Baseline/Restricted |

When specific access is needed, evaluate the **proper API, volume, or permissions** and minimal policy-approved capabilities—**never use `privileged: true` as a default fix for `Permission denied`**.

### 2.3. Example of Fixing the Wrong Way

An app writing to `/var/cache/app` fails with `Permission denied`. Instead of enabling `privileged`, check:

1. Process UID/GID and volume permissions.
2. `volumeMounts[].readOnly` and `readOnlyRootFilesystem`.
3. Whether the volume is a properly provisioned `emptyDir` or PVC.
4. `fsGroup` and ownership where supported by the storage provider.
5. Whether the app is trying to write to a locked image layer instead of a scratch mount.

In most cases, mounting an `emptyDir` at the required write path resolves the error **without raising privileges**.

## 3. `hostNetwork`: Using the Node's Network Namespace

`hostNetwork` is a **Pod spec** field:

```yaml
# Dangerous Pod.spec snippet in multi-tenant environments.
hostNetwork: true
```

When enabled, the Pod shares the host's network namespace rather than receiving its own isolated Pod network namespace. Consequences include:

- Processes see networking from the **node's perspective**, losing normal Pod IP and port isolation.
- Ports bound by the process can **conflict with services running on the node**.
- `localhost`/`127.0.0.1` refers to the **host's network namespace**, creating exposure risks for services bound only to node loopback.
- How CNIs and `NetworkPolicy` handle traffic to/from `hostNetwork` Pods **may differ from standard Pods or fail to enforce as expected**.
- DNS requires attention to `dnsPolicy: ClusterFirstWithHostNet` if a `hostNetwork` workload truly needs Kubernetes service name resolution.

**Never enable `hostNetwork` just so "Pods can talk to a Service" or to expose an application port.** Normally use `Service`, Ingress/Gateway, and `NetworkPolicy`.

### 3.1. `hostNetwork` vs. `hostPort` and NodePort

| Setting | Effect | Difference |
| --- | --- | --- |
| `hostNetwork: true` | Pod shares node network namespace | Exposes entire host network context |
| `ports[].hostPort` | Maps a host port to the container per CNI/runtime | Does not necessarily share the entire host network namespace |
| Service `type: NodePort` | Exposes Service via node port handled by kube-proxy/dataplane | Service configuration; grants no host namespace to containers |
| Service `type: ClusterIP` | Internal cluster endpoint | Grants no host namespace |
| Ingress/Gateway | Routes HTTP/TCP/UDP access via controller | Apps do not need `hostNetwork` |

Certain CNI, node networking, or infrastructure daemons genuinely require `hostNetwork` by design. That is a **platform exception**, not a default app setting.

### 3.2. DNS on `hostNetwork` Pods

```yaml
# Illustrates DNS field ONLY when hostNetwork is intentional.
hostNetwork: true
dnsPolicy: ClusterFirstWithHostNet
```

Without considering DNS policy, Service name resolution may behave unexpectedly. However, **setting `ClusterFirstWithHostNet` does not make `hostNetwork` safe**; it only addresses DNS resolution.

## 4. `hostPID`: Using the Node's PID Namespace

```yaml
# Pod.spec snippet, do not use on normal app workloads.
hostPID: true
```

Normally, container processes run inside an isolated PID namespace. With `hostPID: true`, the container shares the node's PID namespace and can **see host processes**, subject to applicable OS constraints.

Risks:

- Exposes process names, command-line arguments, or details of neighboring workloads on the node.
- If the process holds sufficient OS permissions or capabilities, it can **interact undesirably with host processes**.
- Blurs observability and control boundaries across tenants.
- Pairing `hostPID` with `privileged` or host filesystem access greatly expands cross-Pod compromise paths.

**Seeing a PID does not automatically grant control over every process**, as UID, capabilities, LSMs, and kernel rules still apply. Yet the reachable surface is **markedly larger** than in a Pod with an isolated PID namespace.

### 4.1. `hostPID` vs. `shareProcessNamespace`

```yaml
# Pod.spec snippet sharing PIDs ONLY among containers in the SAME Pod.
shareProcessNamespace: true
```

`shareProcessNamespace: true` shares the Pod PID namespace across containers **within the same Pod**, which **does not mean** sharing the node's PID namespace like `hostPID: true`. It still warrants review when a sidecar can inspect another container's processes, yet the host boundary differs fundamentally from `hostPID`.

Never enable `hostPID: true` just so a sidecar can see the app container's PID; evaluate `shareProcessNamespace` or less privileged observability options instead.

## 5. `hostIPC`: Using the Node's IPC Namespace

```yaml
# Pod.spec snippet, never apply to shared workloads.
hostIPC: true
```

The IPC namespace governs inter-process communication resources such as **System V IPC** and POSIX message queues on Linux. With `hostIPC: true`, the Pod shares the host's IPC namespace.

Risks include:

- Accessing host or neighboring processes' IPC resources where OS permissions allow.
- Colliding with or interfering with shared IPC mechanisms.
- Exposing data or complicating incident investigations due to unisolated namespaces.

Do not confuse `hostIPC` with **two containers in the same Pod sharing a network namespace** (standard Pod behavior), sharing files via **`emptyDir`**, or internal IPC within a single Java/Linux app.

### 5.1. Summary of the Three Host Namespaces

| Field | Host Namespace Shared | Primary Risk |
| --- | --- | --- |
| `hostNetwork: true` | Network | Host port/loopback/traffic exposure, `NetworkPolicy` caveats |
| `hostPID: true` | PID/process | Host process visibility and interaction per privileges |
| `hostIPC: true` | IPC | Host IPC resource access/interference |
| Omitted or `false` | Isolated namespace per runtime config | Stronger default isolation for apps |

**Pod Security Standards Baseline and Restricted forbid setting any of these three host namespace fields to `true`.** This check is explicit regardless of whether containers set `privileged: false`.

## 6. `hostPath`: Mounting the Node's Real Filesystem

`hostPath` mounts a path from the **node running the Pod** into the container. Unlike `emptyDir`, which kubelet manages per Pod lifecycle, `hostPath` persists across Pods and varies in content from node to node.

```yaml
# SAMPLE FOR RISK ANALYSIS ONLY — DO NOT APPLY.
volumes:
  - name: host-cache
    hostPath:
      path: /var/tmp/example-node-cache
      type: Directory
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: host-cache
        mountPath: /cache
        readOnly: true
```

This is a **Pod spec snippet**; `/var/tmp/example-node-cache` resolves on the node, not on the workstation running `kubectl`. Choosing a seemingly harmless path **does not make `hostPath` appropriate for normal applications**.

### 6.1. Why Does `hostPath` Cross Trust Boundaries?

When granted `hostPath` mounts, a container may gain access to:

- Data belonging to the node or other workloads on that node.
- Sensitive host configuration files, logs, or metadata.
- Administrative or runtime Unix sockets if pointed at related paths.
- Files/directories with mismatched owners and permissions.
- Devices or special resources permitted by the Pod/`hostPath` type.

**Mounting an administrative socket is an acute risk**: talking to a daemon over its socket can grant actions at that daemon's privilege level. Even declaring the mount `readOnly: true` **cannot be relied upon to block operations over a socket**, because Unix sockets do not behave like regular static files.

### 6.2. Node Data Does Not Follow the Pod

```text
Node A: /var/tmp/example-node-cache → data A
Node B: /var/tmp/example-node-cache → data B or missing

Pod scheduled on A → sees A
Deployment moves Pod to B → sees B / mount error / empty directory
```

The scheduler **does not track data consistency inside `hostPath` directories** the way it handles topology-managed PVs/PVCs. `hostPath` is not a valid persistent storage solution for databases merely because files sometimes survive Pod deletion.

When data must survive Pod replacement and node failures, use **PVCs/PVs, managed storage backends, and proper backups/replication** rather than using `hostPath` to bypass `StorageClass`.

### 6.3. Common `hostPath.type` Values

| `type` | Meaning | What It Does Not Guarantee |
| --- | --- | --- |
| Empty | No path-type check enforced | Does not guarantee a safe path |
| `Directory` | Path must already exist as a directory | Does not ensure safe owner, permissions, or data |
| `DirectoryOrCreate` | Kubelet creates the directory on the node if missing | Does not copy data from prior nodes |
| `File` | Path must already exist as a file | Does not ensure contents are safe to read |
| `FileOrCreate` | Kubelet creates the file if missing | Does not automatically create missing parent directories |
| `Socket` | Path must be a Unix socket | Does not restrict privileges of the daemon behind the socket |
| `CharDevice` | Path must be a character device | Does not verify the device is safe |
| `BlockDevice` | Path must be a block device | Can impact host storage/devices |

`DirectoryOrCreate`/`FileOrCreate` typically create objects with kubelet's ownership and permissions, leaving non-root containers **unable to write**. Never fix that by setting `privileged: true` if the workload can switch to `emptyDir` or a PVC.

### 6.4. `readOnly` Helps, Yet Is Not Enough

```yaml
# Illustrative mount snippet, NOT an approval pattern for hostPath.
volumeMounts:
  - name: host-cache
    mountPath: /cache
    readOnly: true
```

A read-only mount reduces the risk of modifying host files through that mount, yet:

1. Sensitive host files can still be **read**.
2. Mounted sockets or devices behave differently from ordinary files and need separate review.
3. Users allowed to create arbitrary Pods can request different paths unless admission blocks them.
4. Data locality, node failures, and stale leftover data issues remain.
5. It does not mitigate risks from `privileged` containers or host namespaces.

**Never treat `readOnly: true` as sufficient reason to allow arbitrary `hostPath` mounts in a multi-tenant namespace.**

## 7. Comparing Safer Alternatives

Before requesting an exception for `hostPath` or `privileged`, pick the right built-in alternative:

| Need | Preferred Solution | Avoid |
| --- | --- | --- |
| Reconstructible cache/temp files | Bounded `emptyDir` | Arbitrary node `hostPath` caches |
| Small temp files needing RAM speed | `emptyDir.medium: Memory` within memory budget | Ignoring memory pressure/OOM risks |
| Data surviving Pod replacement | PVC/PV via StorageClass/CSI | Using `hostPath` instead of proper persistence |
| Non-sensitive configuration | ConfigMap volume | Mounting host config files |
| Application credentials | Secrets/projected identity with least privilege | Copying node credentials into Pods |
| Network access to app | ClusterIP/Ingress/Gateway/LoadBalancer | Enabling `hostNetwork` just to expose apps |
| Pod/log observability | Metrics, logs, tracing, read-only API RBAC | Requesting `hostPID`/`privileged` for every agent |
| Node telemetry for platform daemons | Existing APIs/telemetry; narrow exception if truly required | Broad host access for tenant workloads |
| Fixing container write errors | Proper volume mount + UID/GID/`fsGroup` | Switching the app to `privileged` |
| Using ports below 1024 | Unprivileged port or minimal policy-approved capability | `privileged` just to bind a port |

### 7.1. `emptyDir` Is Not Just a Renamed `hostPath`

```yaml
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 128Mi
```

`emptyDir` is an ephemeral volume managed by kubelet per Pod lifecycle; when the Pod is replaced, its data does not follow. Even though it normally resides on node storage, it **does not allow selecting arbitrary host paths** as `hostPath` does. For durable data, use PVCs and backups.

### 7.2. `local` PersistentVolume vs. `hostPath`

A local PV uses PV/PVC objects and `nodeAffinity` so the scheduler understands node-bound topology. Data does not automatically migrate on node loss, yet **binding and lifecycle management differ from `hostPath`**. This option requires dedicated node/storage operations and backup workflows.

### 7.3. Do Not Assume Every CNI or CSI Needs Broad Host Privileges

Some CNI/CSI plugins genuinely require node interaction, yet exact privileges vary by driver, OS, and deployment architecture. Never copy a Helm chart setting `privileged: true`, `hostNetwork: true`, and multiple `hostPath` mounts into an application just because "the sample plugin did it."

## 8. Pod Security Standards: Privileged, Baseline, Restricted

**Pod Security Standards (PSS)** are Kubernetes' standard Pod security profiles. Three levels exist:

| Profile | Purpose | Privileged Containers | Host Namespaces | hostPath |
| --- | --- | --- | --- | --- |
| **Privileged** | Unrestricted by PSS controls; reserved for special platform workloads | Not blocked by PSS | Not blocked by PSS | Not blocked by PSS |
| **Baseline** | Blocks known privilege escalations for common workloads | **Forbidden** | **Forbids `hostNetwork/hostPID/hostIPC=true`** | **Forbidden** |
| **Restricted** | Stricter hardening following least privilege | **Forbidden** | **Forbidden** | **Forbidden** |

**Distinguish the PSS profile named "Privileged" from `securityContext.privileged: true`:** the Privileged profile means **PSS imposes no Baseline/Restricted checks**, not that every Pod in the namespace automatically runs privileged.

### 8.1. Baseline and Restricted Both Block the Three Core Groups

A Pod violates Baseline if it specifies:

- Any container with `securityContext.privileged: true`.
- `hostNetwork: true`, `hostPID: true`, or `hostIPC: true`.
- Any `hostPath` volume.

Restricted blocks those same settings and adds requirements around **non-root**, `allowPrivilegeEscalation: false`, capabilities, seccomp, volume types, and other checks per policy version.

**Baseline does not mandate non-root or read-only root filesystems.** Nor does Restricted mandate `readOnlyRootFilesystem: true` across PSS versions by default, though it remains recommended extra hardening.

### 8.2. You Cannot "Allow One Read-Only hostPath" Under Baseline/Restricted

Under PSS, Baseline and Restricted do not inspect `hostPath.path` or `readOnly` to allow "safe" host paths. **`hostPath` is forbidden as a volume type** at both levels.

If a node agent requires a specific path exception, the organization needs a **dedicated namespace/identity and supplemental admission policy** restricting exact paths, mount flags, images, and creators. **Never treat flipping a namespace to `Privileged` as a safe `hostPath` allowlist.**

### 8.3. Check Both Init Containers and Ephemeral Containers

Security reviews must go beyond `containers[0]`:

- `spec.containers[]`: primary containers.
- `spec.initContainers[]`: init containers, including sidecar-style init containers depending on version/setup.
- `spec.ephemeralContainers[]`: temporary debug containers added via API.
- Shared Pod-level `volumes[]` and host namespaces affecting all containers.

A properly locked-down main app container never excuses a `privileged` init container or a `hostPath` volume in the same Pod.

## 9. Pod Security Admission: enforce, warn, audit

**Pod Security Admission (PSA)** is the admission controller enforcing PSS levels via namespace labels and cluster config. Three primary modes:

- **`enforce`**: rejects Pod creation/updates violating the active profile where checked.
- **`warn`**: returns client warnings for non-compliant Pods **without rejecting them**.
- **`audit`**: records violation annotations in API server audit events **without rejecting them**.

A namespace can combine modes—for example, enforcing Baseline while warning/auditing Restricted ahead of tightening the baseline.

### 9.1. Sample Restricted Namespace

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

This configuration is **for a fresh sandbox namespace**. Never apply these labels to system namespaces, ingress controllers, CNI/CSI namespaces, or shared multi-team namespaces without first inventorying workloads.

Organizations can pin versions using `pod-security.kubernetes.io/enforce-version`, `warn-version`, and `audit-version` (matching an appropriate cluster minor version), yet **avoid guessing arbitrary versions** or permanently pinning outdated insecure policies. PSS rules evolve across Kubernetes releases; review during cluster upgrades.

### 9.2. Flow from Manifest to Admission

```mermaid
flowchart TD
    REQ["Create Pod / controller creates Pod"] --> RBAC{"Authorized?"}
    RBAC -- "No" --> FORB["403 API permission error"]
    RBAC -- "Yes" --> PSA{"Which PSA enforce profile?"}
    PSA -- "Restricted / Baseline violation" --> DENY["Pod rejected; message lists violations"]
    PSA -- "Allowed / exempt" --> OTHER["Other admission + validation"]
    OTHER --> STORE["Pod persisted and scheduled"]
    PSA -. "warn/audit" .-> REPORT["Warnings / audit evidence"]
```

**RBAC returning `yes` for `create pods` does not guarantee a privileged Pod will be admitted**, because PSA evaluates Pod spec contents after authorization.

### 9.3. Important Limitations

- PSA **does not mutate** Pods to strip `hostPath` or inject `securityContext`; it only evaluates, rejects, warns, or audits.
- PSA does not govern Secret/PVC access or network egress; combine with RBAC, admission, CSI/CNI, and supplemental policies.
- PSA supports admission-level **exemptions** (by identity, namespace, or RuntimeClass where configured), so outcomes differ for exempted identities.
- Pods created **indirectly via Deployments/Jobs/DaemonSets** still hit Pod admission at creation time; controllers emit Events when Pod templates fail.
- Workloads running before a namespace switches profiles are not automatically terminated; plan inventory and rollouts accordingly.

If testing with a platform-exempted account, a dangerous Pod might pass PSA. **Never cite tests run under an exempted identity as proof that the namespace protects against all principals.**

## 10. Hardening Normal Pods Without Host Privileges

A default configuration for ordinary applications should target:

- Non-root UID (where image-compatible).
- `allowPrivilegeEscalation: false`.
- `capabilities.drop: ["ALL"]`, adding only approved capabilities if truly required.
- `seccompProfile.type: RuntimeDefault` (or managed `Localhost` profile).
- `readOnlyRootFilesystem: true` where compatible, mounting `emptyDir`/PVC at required write paths.
- `automountServiceAccountToken: false` when the workload needs neither the Kubernetes API nor workload identity tokens.
- No `privileged`, no host namespaces, no `hostPath`.
- Appropriate CPU/memory/ephemeral-storage requests/limits, health checks, and graceful shutdown.

### 10.1. Valid Restricted Pod Template for the Lab

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secure-demo
  labels:
    app: workload-security-lab
spec:
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'secure pod started'; sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

This Pod **uses no ServiceAccount token**, mounts no host filesystems, and joins no host namespaces. `readOnlyRootFilesystem` further protects the image root filesystem; if the app needs temporary files, mount a small `emptyDir` at an approved directory.

**Do not treat this safe manifest as a copy-paste template for all production apps.** Images may need distinct UID/GIDs, certificate stores, writable temp paths, readiness probes, or specific file permissions. Test functionality before enforcing.

### 10.2. Matching Controls to Requirements

| Need | Field / Control | Notes |
| --- | --- | --- |
| Run non-root | `runAsNonRoot`, `runAsUser` | Image/filesystem permissions must support it |
| Prevent privilege escalation | `allowPrivilegeEscalation: false` | Does not replace dropping initial capabilities |
| Reduce Linux privileges | `capabilities.drop: ["ALL"]` | Rare apps may need an approved capability |
| Restrict syscalls | `seccompProfile: RuntimeDefault` | Verify runtime/kernel compatibility |
| Block writes to image rootfs | `readOnlyRootFilesystem: true` | Provision volumes for valid temp paths |
| Omit auto-mounted API token | `automountServiceAccountToken: false` | Review cloud workload identity/sidecars separately |
| Block host access | `privileged: false`, `host*=false`, no `hostPath` | Admission controls must block overrides |
| Serve HTTP | `Service` and health probes | Never needs `hostNetwork` |

### 10.3. `privileged: false` Is Not a Complete Security Policy

A Pod can set `privileged: false` while still requesting `hostPID: true` or mounting `hostPath`. Conversely, a Pod omitting host namespaces can still request `privileged` on a container.

Therefore evaluate the **entire Pod spec and post-admission state**, not a single checkbox field.

## 11. RBAC, ServiceAccounts, and Pod Creation Permissions

**Who can create Pods** matters just as much as **what privileges Pods can request**.

### 11.1. Pod Creation Rights Can Become Indirect Runtime Privileges

Suppose a user holds:

```text
create pods           in tenant namespace
patch deployments     in tenant namespace
create jobs           in tenant namespace
```

Unless admission blocks it, that user can submit Pods or Pod templates containing:

- `securityContext.privileged: true`.
- `hostNetwork: true`, `hostPID: true`, `hostIPC: true`.
- `volumes[].hostPath` pointing at node paths.
- High-privilege ServiceAccounts or sensitive Secrets/PVCs.

Therefore, protecting `get secrets`, `get nodes`, or `patch clusterroles` alone is not enough. **Workload creation permissions must be paired with admission policies restricting Pod specs.**

### 11.2. Pod Controllers and Admission

Deployments, DaemonSets, Jobs, CronJobs, and StatefulSets embed Pod templates at different paths:

| Workload | Pod Spec Path |
| --- | --- |
| Direct Pod | `Pod.spec` |
| Deployment | `Deployment.spec.template.spec` |
| StatefulSet | `StatefulSet.spec.template.spec` |
| DaemonSet | `DaemonSet.spec.template.spec` |
| Job | `Job.spec.template.spec` |
| CronJob | `CronJob.spec.jobTemplate.spec.template.spec` |

When a controller tries creating a Pod from a template violating PSA, **Pod creation is rejected and the controller emits Events**, even though the Deployment/Job object itself was persisted. Some admission modes emit early warnings on controller templates; **never assume an accepted Deployment object means its Pods can run**.

### 11.3. Permission to Modify Namespace Labels Alters Security Boundaries

If a developer can change `pod-security.kubernetes.io/enforce` from `restricted` to `privileged` on a namespace, they can weaken workload protections across that namespace (depending on supplemental admission/authorization).

Therefore:

- Restrict `patch`/`update namespaces` strictly to authorized platform operators.
- Audit changes to namespace labels.
- Enforce baselines via policy/GitOps to prevent ad-hoc downgrades.
- Never alter shared namespace labels to bypass PSA errors.

### 11.4. ServiceAccount Automount Is a Complementary Control

For workloads that do not call the API, `automountServiceAccountToken: false` reduces unnecessary credential injection. **That does not make `privileged` or `hostPath` safe**: a container lacking an API token still threatens the node if given excessive runtime access.

Conversely, a Restricted Pod still needs proper RBAC if it legitimately calls the API. **Least privilege applies to both API and runtime layers.**

## 12. Exceptions for CNI, CSI, Log Collectors, and Node Agents

Certain platform components genuinely need to inspect or configure the node:

- CNI/dataplane agents managing node networking by design.
- CSI node plugins mounting or interacting with devices/filesystems per driver.
- Log collectors reading node log directories.
- Monitoring/security agents gathering specific process/host metrics or API state.
- Node maintenance agents operating within approved scope.

However, **"being an agent" does not automatically justify `privileged`, `hostNetwork`, `hostPID`, and `hostPath` all at once**.

### 12.1. Exception Approval Workflow

1. **Technical justification:** why can't the function use standard APIs, telemetry, or safer volumes?
2. **Minimum required privileges:** specifically which `hostNetwork`, `hostPID`, `hostIPC`, capability, device, or path is required?
3. **Node scope:** which node pools/nodes should run it, using dedicated taints/tolerations/affinity?
4. **Image provenance:** is the image signed, vulnerability-scanned, version-pinned, and owned by a maintainer?
5. **Dedicated namespace/SA:** who can create/patch the DaemonSet, and does its ServiceAccount use least-privilege RBAC?
6. **Mount paths:** exact absolute paths only, read-only where feasible; never mount the entire host root just to read one file.
7. **Egress controls:** `NetworkPolicy`/firewalls/egress gateways per CNI support, especially with `hostNetwork`.
8. **Admission:** scope exceptions strictly to the approved identity, namespace, workload, image, and paths—never globally to all tenants.
9. **Auditing/alerting:** monitor newly created high-risk Pods or modified specs.
10. **Expiration:** assign an owner, review date, and plan to retire the exception once drivers support lower-privilege modes.

### 12.2. Why Broad Namespace Exceptions Are Dangerous

If app teams can create arbitrary Pods inside a namespace set to `enforce: privileged` to accommodate a node agent, they can deploy unrelated workloads with broad host privileges unless blocked by supplemental admission.

A cleaner design uses a **platform-owned namespace** where only platform CI/operators can create or modify workloads, paired with validating policies pinning allowed images, `hostPath` prefixes, privileges, and ServiceAccounts. Dedicated node pools can further narrow blast radius.

### 12.3. Evaluating Read-Only `hostPath`

A read-only mount may fit a specific log collector, yet review must also check:

- What data can be read—does it include credentials or personal data?
- Do paths vary across node OS or runtime versions?
- Does the path contain symlinks, sockets, devices, or special metadata?
- Which UID/GID does the process run as, and what other capabilities/privileges exist?
- Can the data be consumed through a narrower API or exporter instead?

**Never grant an exception solely because `volumeMounts.readOnly: true`.** Evaluate the Pod's complete privilege set and threat model.

## 13. Safe Lab: Restricted Accepts a Normal Pod and Rejects Dangerous Host Options

**Goal:** use Pod Security Admission in a sandbox namespace to compare admission results for a secure Pod against Pods containing dangerous fields. The lab **never runs privileged containers, never uses real host namespaces, and never mounts `hostPath`**. Dangerous manifests are submitted **exclusively via `--dry-run=server`** to observe server rejection without persisting any Pod.

**Prerequisites:**

- A managed practice cluster where you are allowed to create a dedicated namespace.
- Pod Security Admission enabled (or an equivalent platform admission policy); if absent, never interpret a passing dry-run as proof the configuration is safe.
- Permissions to create namespaces and Pods in the sandbox; your identity must not be PSA-exempted if verifying enforcement.
- `busybox:1.36` pullable from an approved registry for the safe Pod section.
- Never use production namespaces, and never edit labels on system or other teams' namespaces.

### 13.1. Verify Kubeconfig Context and Permissions

```bash
kubectl config current-context
kubectl cluster-info

kubectl auth can-i create namespaces
kubectl auth can-i create pods -n default
kubectl auth can-i get pods -n default
```

The two checks against `default` only query authorization and **create no resources there**. If you lack permissions to create namespaces, use an **assigned sandbox namespace** and confirm its policy with the platform team; never escalate your own privileges.

### 13.2. Create `00-namespace.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Apply **only if the namespace name does not already exist and you are authorized to own it**:

```bash
kubectl apply --dry-run=server -f 00-namespace.yaml
kubectl apply -f 00-namespace.yaml

kubectl get namespace workload-security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

Expect the enforce label to print `restricted`. If the namespace already exists and belongs to someone else, **do not overwrite it**—that would alter their security labels; choose an approved unique lab name instead.

### 13.3. Create `01-safe-pod.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-pod
  labels:
    app: workload-security-training
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo 'safe-pod ready'; sleep 600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 64Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Dry-run first, then **create only the safe Pod**:

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 01-safe-pod.yaml

kubectl -n workload-security-lab apply -f 01-safe-pod.yaml
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/safe-pod --timeout=120s

kubectl -n workload-security-lab get pod safe-pod -o wide
kubectl -n workload-security-lab describe pod safe-pod
kubectl -n workload-security-lab logs pod/safe-pod
```

Expect the Pod to run and print `safe-pod ready` if the image pulls cleanly and node capacity suffices. If it fails Ready due to registry, networking, or scheduling, that **does not mean PSA failed**; separate admission errors from runtime errors.

### 13.4. Rules for Rejected Manifests

**All manifests in sections 13.5 through 13.9 must only be run with `kubectl apply --dry-run=server`. Never run `kubectl apply -f` without dry-run on these files.** Each example keeps the baseline Restricted fields while deliberately adding **one** disallowed host or privilege option.

On a cluster enforcing PSA Restricted without exemptions for your lab identity, the API server rejects the dry-run request listing the corresponding violation. If the server accepts any of them, **stop at dry-run** and check with the platform team whether PSA enforce/exemptions are configured as expected—never create a real dangerous Pod to "test further."

### 13.5. Rejected Example: `02-denied-privileged.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-privileged
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Dry-run only:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 02-denied-privileged.yaml
```

Expect the API server to report a `privileged` policy violation. Beyond PSS, `privileged: true` interacts with other security controls, so **never use this manifest to actually launch a container or probe kernel privileges**.

### 13.6. Rejected Example: `03-denied-hostnetwork.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostnetwork
spec:
  restartPolicy: Never
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Dry-run only:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 03-denied-hostnetwork.yaml
```

Expect rejection due to `hostNetwork: true`. `dnsPolicy` is included to illustrate DNS handling when `hostNetwork` is intentionally used, **not as a policy bypass**.

### 13.7. Rejected Example: `04-denied-hostpid.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpid
spec:
  restartPolicy: Never
  hostPID: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Dry-run only:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 04-denied-hostpid.yaml
```

Expect rejection due to `hostPID: true`. Omitting `hostPath` or `privileged` **does not legitimize** sharing the host's PID namespace.

### 13.8. Rejected Example: `05-denied-hostipc.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostipc
spec:
  restartPolicy: Never
  hostIPC: true
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

**Dry-run only:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 05-denied-hostipc.yaml
```

Expect rejection due to `hostIPC: true`. This validates admission without touching real IPC resources.

### 13.9. Rejected Example: `06-denied-hostpath.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpath
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sleep", "60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: host-test
          mountPath: /mnt/host-test
          readOnly: true
  volumes:
    - name: host-test
      hostPath:
        path: /var/tmp/workload-security-lab-denied
        type: Directory
```

**Dry-run only:**

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 06-denied-hostpath.yaml
```

Expect rejection because `hostPath` is disallowed even when mounted read-only. `/var/tmp/workload-security-lab-denied` is an illustrative path that **does not need to exist and must not be created**; since admission rejects the dry-run, no Pod runs to touch the node.

### 13.10. Verify Rejected Pods Were Never Created

```bash
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab get pod denied-privileged \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostnetwork \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostpid \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostipc \
  --ignore-not-found
kubectl -n workload-security-lab get pod denied-hostpath \
  --ignore-not-found
```

In a clean lab run, only `safe-pod` exists. If a dangerous manifest was accidentally applied without dry-run, **stop testing immediately and follow your sandbox incident/cleanup workflow** rather than inspecting or testing impact on the host.

### 13.11. Cleanup

```bash
kubectl -n workload-security-lab delete -f 01-safe-pod.yaml \
  --ignore-not-found
```

Delete the namespace only when **you created it exclusively and no other users' resources exist**:

```bash
kubectl delete namespace workload-security-lab
```

**Never create or delete host directories, disable admission, enable privileged mode, or modify cluster policies** to complete the lab. If you lack execution permissions, stop after the read-only and review sections.

## 14. Read-Only Inspection of Existing Workload Configurations

In production, start investigations by **reading API objects** rather than exec'ing into containers or logging into nodes.

### 14.1. Inspect Namespace Policy and Pod Security Labels

```bash
kubectl get namespace workload-security-lab --show-labels
kubectl get namespace workload-security-lab -o yaml
```

In production, substitute an authorized namespace name. Remember PSA also supports control-plane exemptions and defaults, so **namespace labels are not the whole story**.

### 14.2. Inspect the Post-Admission Pod Spec

```bash
kubectl -n workload-security-lab get pod safe-pod -o yaml
kubectl -n workload-security-lab describe pod safe-pod
```

Key paths to inspect:

```text
.spec.hostNetwork
.spec.hostPID
.spec.hostIPC
.spec.containers[*].securityContext.privileged
.spec.initContainers[*].securityContext.privileged
.spec.ephemeralContainers[*].securityContext.privileged
.spec.volumes[*].hostPath
.spec.containers[*].volumeMounts
.spec.securityContext
```

Do not inspect only the original Helm chart source YAML; mutating webhooks can modify Pods before persistence. Compare the **running Pod** against the **source-of-truth Pod template**.

### 14.3. Quick JSONPath Pod Checks

```bash
kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{.spec.hostNetwork}{"\n"}{.spec.hostPID}{"\n"}{.spec.hostIPC}{"\n"}'

kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{"\n"}{end}'

kubectl -n workload-security-lab get pod safe-pod \
  -o jsonpath='{range .spec.volumes[*]}{.name}{" hostPath="}{.hostPath.path}{"\n"}{end}'
```

**An empty field in JSONPath does not always mean "explicitly false"**: it may simply be omitted or absent at that path. Under Pod Security, omitted differs from `true`; during audits, account for defaults, security policies, and effective platform runtime behavior.

### 14.4. Cluster-Wide Audits Require Access Control

Listing Pods across all namespaces requires cluster-wide `list pods` privileges and can expose metadata across tenants. Authorized operators can build policy-as-code or API-object scanners, rather than expecting every developer to run:

```bash
# ONLY for operators with cluster-wide read authorization
kubectl get pods --all-namespaces -o wide
```

To detect risks reliably, policy-as-code beats grepping table columns, because reviews must evaluate init containers, ephemeral containers, volumes, templates, and exemptions.

## 15. Common Issues and Root-Cause Differentiation

| Symptom | Possible Cause | Safe Remediation |
| --- | --- | --- |
| `Forbidden: violates PodSecurity` citing `privileged` | Container/init/ephemeral container requests `privileged` | Switch workload to least privilege; allow only reviewed platform exceptions |
| PSA rejects `hostNetwork` | Pod requests host network namespace | Use `Service`/Ingress/Gateway to expose the app |
| PSA rejects `hostPID` | Pod requests host PID namespace | Use metrics/APIs or approved `shareProcessNamespace` |
| PSA rejects `hostIPC` | Pod requests host IPC namespace | Use Pod-local/app IPC mechanisms |
| PSA rejects `hostPath` even read-only | Baseline/Restricted forbid `hostPath` | Use `emptyDir`/PVC/ConfigMap/Secret; narrow exceptions for platform only |
| `can-i create pods=yes` yet Pod creation returns Forbidden | Authorization succeeded, admission rejected Pod spec | Read admission error; never grant `cluster-admin` |
| Deployment created, Pods never appear | Controller Pod creation blocked by PSA/admission | `describe deployment/replicaset` and inspect Events |
| Helm chart upgrade breaks Pod creation | Chart added `privileged`, host namespace, or `hostPath` | Review chart diff and changed Pod template |
| App reports `Permission denied` | UID/GID, read-only rootfs, or volume permissions | Fix ownership/mount/permissions; never enable `privileged` |
| `FailedMount` with `hostPath` | Node lacks path or path type/permissions mismatch | Stop relying on `hostPath` for apps; for platform agents, fix node setup properly |
| `hostPath` workload runs on node A yet fails on node B | Path/data differs across nodes | Use topology-aware PV/PVC; standardize node pools for platform exceptions |
| `hostNetwork` Pod hits port conflicts | Collides with host services or another Pod | Use standard Service routing, avoiding `hostNetwork` for apps |
| `hostNetwork` Pod fails Service DNS lookup | DNS policy/nameserver or CNI/DNS routing | Check `ClusterFirstWithHostNet` if `hostNetwork` is genuinely required |
| `NetworkPolicy` appears not to block `hostNetwork` Pod | CNI semantics for `hostNetwork`/host traffic | Evaluate CNI and node firewalls; never assume standard Pod behavior |
| Non-root app fails to create files | Missing writable mount or wrong `fsGroup`/owner | Mount `emptyDir`/PVC properly |
| Invalid seccomp error | Runtime/LSM/kernel/profile mismatch | Check Events and runtime capabilities; never toggle `privileged` |
| PSA Restricted blocks Pod despite no `privileged`/`hostPath` | Missing seccomp, `allowPrivilegeEscalation`, `drop ALL`, non-root, etc. | Read full violation list in the API message |
| Older Pods still run `privileged` after enabling PSA | Policy does not kill pre-existing Pods | Inventory, schedule migration/rollout, enforce on new Pods |
| Dry-run of dangerous Pod succeeds unexpectedly | PSA not enforcing, custom policy, exempted identity, or wrong namespace | Stop, check PSA/exemptions/identity with platform; never apply for real |
| One node agent needs `hostPath` so whole namespace set `privileged` | Overly broad exception scope | Restrict creation RBAC, admission allowlists, SA, and node pools |
| Credentials leaked despite no API token | `hostPath`, Secret, cloud creds, or other sensitive mounts | Audit mounts/identity; investigate per incident response |

### 15.1. Layered Diagnostic Runbook

**Layer 1 — API/RBAC:** is the Pod creation request authorized?

```bash
kubectl config current-context
kubectl auth can-i create pods -n workload-security-lab
```

**Layer 2 — Admission:** does the error cite `baseline`/`restricted` or a specific webhook?

```bash
kubectl -n workload-security-lab apply --dry-run=server \
  -f 01-safe-pod.yaml
kubectl get namespace workload-security-lab --show-labels
```

**Layer 3 — Controller:** if Deployment/DaemonSet/Job exists yet no Pods appear, inspect the Pod template and Events.

```bash
kubectl -n workload-security-lab get deployments,replicasets,daemonsets,jobs
kubectl -n workload-security-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Layer 4 — Runtime:** if the Pod exists yet fails to run, inspect `FailedMount`, UID/GID, image pull, seccomp, AppArmor, or filesystem permissions.

```bash
kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab describe pod safe-pod
kubectl -n workload-security-lab logs pod/safe-pod
```

**Layer 5 — Network/Storage:** if the Pod runs yet connections or data reads fail, inspect Service, DNS, `NetworkPolicy`, PVCs, and volume types rather than reflexively enabling `hostNetwork` or `hostPath`.

### 15.2. Distinguishing Permissions Across Four Layers

```text
403 Kubernetes API          → Authentication / Authorization / Admission
Permission denied on file   → UID / GID / mount / readOnly / LSM / filesystem
Connection refused/timeout  → Service / port / DNS / NetworkPolicy / network
FailedMount / Volume error  → Volume / PVC / CSI / node / path / permissions
```

There is no `privileged: true` button that safely fixes all four failure categories.

## 16. Case Studies: Three Real-World Decisions

### 16.1. Stateless API Wants to Bind Port 80 Directly on the Node

**Problem:** the app team wants `hostNetwork: true` because they "need port 80 access."

**Analysis:** application containers normally only need to listen on port 8080 or another high port inside the Pod. Service/Ingress/Gateway routes traffic from public ports to `targetPort`. This avoids sharing the host network namespace and keeps CNI, `NetworkPolicy`, and scheduling clean.

**Choice:** keep `hostNetwork: false` and use Service + routing; if binding below 1024 inside the container is truly required, evaluate a narrow capability per platform policy—never `privileged`.

### 16.2. Log Collector Needs to Read Node Logs

**Problem:** a platform DaemonSet must collect workload logs from nodes.

**Analysis:** verify whether an exporter/API/telemetry feed can avoid `hostPath`. If reading host logs is required, approve the narrowest path mounted read-only. Because `hostPath` is **blocked by PSS Baseline/Restricted**, it requires a controlled exception.

**Choice:** platform-owned namespace, least-privilege Role/RBAC and ServiceAccount, admission allowlist, trusted images, restricted network egress, and auditing—**never** allow developers to create arbitrary Pods in an exempted namespace.

### 16.3. Batch Job Needs Temp Files; Chart Proposes Privileged

**Problem:** a build/batch script tries writing to a root-owned directory in the image filesystem and gets denied.

**Analysis:** file permission errors do not justify `privileged`. For scratch data disposable at Pod exit, use `emptyDir`. For durable artifacts, write to a PVC or object storage and fix UID/GID/`fsGroup` for the volume.

**Choice:** non-root, read-only rootfs if feasible, mount bounded `emptyDir` for scratch writes, and set resource limits. Grant kernel privileges only via reviewed exceptions for genuine platform tasks.

### 16.4. Third-Party Chart Enables `hostPID` and `hostPath` by Default

**Problem:** a Helm release works in an unrestricted dev cluster yet fails in Restricted production.

**Analysis:** the chart assumes broad host boundaries. Check vendor documentation for unprivileged modes, disable optional host collectors, inspect chart versions, and review `securityContext` and volume mounts.

**Choice:** never turn off production PSA just to "make the chart run." Override chart values or choose a less privileged tool. If it is a required platform component, manage it as an isolated exception tested on target node pools.

### 16.5. CI Can Create Deployments, Not Direct Pods

**Problem:** a pipeline holds `create deployments` and a user assumes that prevents dangerous workloads.

**Analysis:** the Deployment controller creates Pods from `spec.template.spec`. Permission to create/edit Pod templates affects final Pod specs, and **admission checks the resulting Pods**. Early validation on controller templates helps pipelines fail clearly upfront.

**Choice:** constrain CI identities, enforce GitOps review, validate both Pods and workload templates at admission, audit changes, and enforce PSA Restricted/Baseline. Never rely solely on lacking `create pods` as a security barrier.

## 17. Pre-Production Checklist Before Allowing Workloads to Run

1. **Identify workload owner, namespace, and trust boundary:** tenant app or platform component?
2. **Forbid `privileged: true` by default** on application Pods, including init and ephemeral containers.
3. **Forbid `hostNetwork: true` by default**; expose apps via Services or Gateways.
4. **Forbid `hostPID: true` by default**; never use it for ad-hoc process debugging.
5. **Forbid `hostIPC: true` by default**; scope IPC strictly within the app.
6. **Forbid `hostPath` by default** in app namespaces; prefer `emptyDir`/PVC/config/projected volumes.
7. **Enable PSA enforce Baseline/Restricted** aligned with security tier and workload compatibility.
8. **Use `warn`/`audit` for controlled policy rollouts**, never turning on `enforce` blindly without impact data.
9. **Protect namespace labels and exemptions**; restrict baseline edits to platform operators.
10. **Inspect every container:** app, init, sidecar, and debug ephemeral containers.
11. **Minimize Linux privileges:** non-root, `RuntimeDefault` seccomp, `drop ALL` capabilities, `allowPrivilegeEscalation: false`.
12. **Consider read-only rootfs** and mount only required writable directories.
13. **Disable ServiceAccount token automount if unneeded**, and protect Secrets and cloud identities separately.
14. **Restrict RBAC for creating/updating workloads:** Pods, Deployments, Jobs, DaemonSets, StatefulSets, CronJobs.
15. **Add supplemental admission controls for platform exceptions:** pinned image, namespace, SA, exact `hostPath`, strict allowlist, and expiration.
16. **Review network behavior of `hostNetwork`**, never assuming CNI `NetworkPolicy` enforces identically to regular Pods.
17. **Treat `hostPath` as node-local data**, not durable topology-managed or backed-up storage.
18. **Never use `privileged` to fix `Permission denied`**; inspect UID/GID/volume permissions first.
19. **Monitor Events and audit logs** when Pods are rejected by PSA or request new host privileges.
20. **Review rendered chart/Pod template diffs** before upgrading versions or rolling out Helm/GitOps changes.
21. **Maintain a sandbox test workflow** using dry-runs and compliant Pods rather than launching dangerous Pods.
22. **Govern special namespaces tightly:** node agents, CNI/CSI, logging/security agents with clear owners and policies.
23. **Verify image supply chain for host-privileged agents:** provenance, digest pinning, vulnerability scanning, and rollback.
24. **Prepare an incident runbook:** distinguish RBAC/admission/runtime/storage/network and define escalation contacts.
25. **Review exceptions periodically:** confirm whether each host namespace, path, or capability is still needed.

## 18. Self-Check Questions

1. Why is a Pod not a security boundary equivalent to a virtual machine?
2. What type of privileges does `securityContext.privileged: true` alter, and how does that differ from raising CPU limits?
3. Does `runAsUser: 0` automatically mean `privileged: true`?
4. Does `allowPrivilegeEscalation: false` automatically strip capabilities already granted to a process?
5. Why shouldn't you set `privileged: true` to fix file write errors on a read-only root filesystem?
6. How does `hostNetwork: true` alter the network namespace?
7. Why can a `hostNetwork` Pod cause port conflicts on a node?
8. How does `hostNetwork` differ from a `NodePort` or `ClusterIP` Service?
9. When `hostNetwork` genuinely requires Kubernetes DNS, which `dnsPolicy` is typically used?
10. What does `hostPID: true` expose, and why do Linux permissions still matter?
11. Is `shareProcessNamespace: true` equivalent to `hostPID: true`?
12. What type of resources does `hostIPC: true` involve?
13. Is `hostPath.path` evaluated on the machine running `kubectl` or on the node running the Pod?
14. When a `hostPath` Pod moves from node A to node B, is the same path guaranteed to hold the same data?
15. How can `DirectoryOrCreate` mask local data inconsistencies?
16. Why can mounting a `hostPath` read-only still leak sensitive data?
17. Does the PSS **Privileged** profile mean all Pods run with `privileged: true` by default?
18. How do PSS Baseline and Restricted handle `privileged`, host namespaces, and `hostPath`?
19. What extra requirements does Restricted add over Baseline regarding non-root, seccomp, capabilities, and privilege escalation?
20. How do PSA `enforce`, `warn`, and `audit` differ?
21. Why does `kubectl auth can-i create pods=yes` not guarantee a Pod with `hostPath` can be created?
22. Why does successful Deployment creation not guarantee a Pod template violating PSA will run?
23. What risk arises if a developer can edit namespace security labels?
24. Why must init containers and ephemeral containers be checked alongside the main app container?
25. Can a `hostPath` be permitted inside a Restricted namespace merely by setting `readOnly: true`?
26. Which workloads might genuinely require host privileges, and who should own them?
27. Why shouldn't node agents and tenant apps share a `privileged` namespace?
28. What is the benefit of server-side dry-run for manifests violating PSA?
29. If a dry-run of a `privileged` Pod **is accepted** in a namespace labeled `restricted`, what should you do next?
30. If a Pod hits `FailedMount`, is enabling `privileged` the right first step?
31. If an app only needs scratch files, which volume type can replace `hostPath`?
32. If data must survive node failures, does `hostPath` meet that requirement?
33. Why might `NetworkPolicy` fail to apply as expected to a `hostNetwork` Pod?
34. When rolling out a new Helm chart, which Pod security fields should be reviewed before deployment?
35. Why does disabling ServiceAccount token automount not make a `privileged` container safe?

**Suggested Answers:** (1) Pods/containers share the node kernel; isolation relies on namespaces/cgroups/runtime policies. (2) Broad kernel/host privileges, not CPU quotas. (3) No. (4) No. (5) The error may stem from UID/GID/mounts; `privileged` grants unnecessary permissions. (6) Uses the host network namespace. (7) Processes can bind and collide with node ports. (8) Services route/expose traffic without granting a host namespace. (9) `ClusterFirstWithHostNet` where appropriate. (10) Exposes broader host processes; actions still depend on permissions/capabilities. (11) No, it shares PIDs only within the Pod. (12) System V IPC/POSIX message queues and the host IPC namespace. (13) On the node. (14) No. (15) Creates an empty directory on another node. (16) Sensitive files remain readable; sockets have distinct semantics. (17) No, it simply imposes no Baseline/Restricted PSS restrictions. (18) All three are forbidden. (19) Non-root, no privilege escalation, seccomp/capability/volume restrictions per policy. (20) Enforce rejects; warn notifies; audit attaches audit annotations. (21) Authorization and admission are separate layers. (22) Controller Pod creation goes through admission separately. (23) Lowering the baseline or bypassing security boundaries. (24) They also hold runtime and mount privileges. (25) No. (26) CNI/CSI/logging/node agents as needed, owned by platform. (27) Broad tenant exceptions allow requesting host privileges. (28) Validates admission without running the Pod. (29) Stop, investigate PSA/exemptions/identity with platform rather than applying for real. (30) No; inspect volume, path, permissions, and node state. (31) `emptyDir`, depending on requirements. (32) No; use PV/PVC with proper backend, backups, and replication. (33) Host traffic and CNI behavior differ. (34) `privileged`, `hostNetwork`/`PID`/`IPC`, `hostPath`, and `securityContext` across all containers/volumes. (35) Two independent risk surfaces.

**Key Takeaways:** **Three configuration groups that must be treated as high-risk exceptions are `privileged` containers, host namespaces (`hostNetwork`/`hostPID`/`hostIPC`), and `hostPath`.** They can widen access to the node's kernel, processes, network, IPC, or filesystem; **`privileged: false` and `readOnly` mounts alone do not eliminate all risks**. For standard applications, prefer **Pod Security Restricted/Baseline, non-root, seccomp, dropped capabilities, Service/Ingress, `emptyDir`, or PVCs**. Combine **RBAC with Pod Security Admission** to govern both who creates workloads and what Pod specs allow; CNI/CSI/node-agent exceptions belong exclusively to platform owners with strict scoping and auditing. Verify safely using **server-side dry-runs and harmless sandbox Pods**—never deploy real `privileged`/`hostPath` Pods just to probe security boundaries.
