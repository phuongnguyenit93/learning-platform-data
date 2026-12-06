# Pod Security Standards: Privileged, Baseline, and Restricted Levels

## Learning Objectives

The fact that a Pod runs does not mean it is **safe enough to run in a shared cluster**. Containers can request root privileges, expanded Linux capabilities, access to the node's filesystem, or host namespaces. While these configurations are sometimes necessary for infrastructure components, they are rarely needed for ordinary APIs, workers, or batch jobs.

Kubernetes defines **Pod Security Standards (PSS)** with three primary levels: **Privileged**, **Baseline**, and **Restricted**. These are tiered policy profiles designed to reduce Pod risk; **Pod Security Admission (PSA)** applies these standards to inspect Pods upon creation or updates via the Kubernetes API.

This lesson belongs to the **Workload Security** chapter of the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. Covering Pods, Deployments, and Services through networking, volumes, scheduling, RBAC, and autoscaling, the goal is deploying, monitoring, and troubleshooting workloads according to desired state **without granting unwarranted privileges**.

After completing this lesson, you will be able to:

1. Distinguish the **PSS standard** from the **PSA admission mechanism**, RBAC, runtime sandboxes, and NetworkPolicy.
2. Explain the trade-offs of **Privileged**, **Baseline**, and **Restricted** and select policies per workload type.
3. Read key controls: `privileged`, `hostNetwork`/`hostPID`/`hostIPC`, `hostPath`, `capabilities`, `allowPrivilegeEscalation`, `runAsNonRoot`, `seccompProfile`, `procMount`, SELinux/AppArmor, and volume types.
4. Configure namespace labels `pod-security.kubernetes.io/enforce`, `audit`, `warn`, and their `*-version` counterparts.
5. Distinguish a **rejected request**, a **client warning**, and an **audit annotation**.
6. Author Pods/Deployments compliant with common Restricted rules while understanding limits when migrating legacy images or system workloads.
7. Practice safely: use a lab namespace, server-side dry-run, and intentionally non-compliant manifests to inspect errors **without altering cluster-wide admission policies**.
8. Plan a migration following **warn/audit → remediate → enforce**, including inventory, rollback, and checking controller-spawned Pods.

## 1. What Is PSS and What Risks Does It Control?

### 1.1. Three Standardized Levels by Intended Use

| PSS Level | Philosophy | Typical Workloads | Expectations |
|---|---|---|---|
| **Privileged** | Places no Pod restrictions at the **PSS** layer | System administration tasks needing host privileges, tightly governed node agents | Never treat as "secure by default"; other controls still apply. |
| **Baseline** | Blocks **known privilege escalations** while preserving compatibility for many apps | Ordinary workloads not yet ready for full Restricted compliance | Reduces dangerous privileges, yet **does not mandate non-root or dropping all capabilities**. |
| **Restricted** | Builds on Baseline with stricter hardening best practices | Least-privilege APIs, workers, and batch jobs | Stricter rules on non-root, privilege escalation, seccomp, and Linux capabilities. |

The three levels are **cumulative**: Restricted includes all Baseline restrictions plus additional controls. Privileged imposes no PSS restrictions, which **does not** grant Kubernetes cluster-admin privileges or unrestricted runtime execution.

### 1.2. PSS Defines the Standard; PSA Performs the Check

~~~mermaid
flowchart LR
    User["Developer / controller<br/>submits Pod via API"]
    Auth["Authentication + Authorization<br/>RBAC and authorizers"]
    PSA["Pod Security Admission<br/>reads namespace labels"]
    Rules["Pod Security Standards<br/>Privileged / Baseline / Restricted"]
    Admit["Other validation/admission steps"]
    Store["API object and controllers"]
    Node["Scheduler / kubelet / runtime"]
    User --> Auth --> PSA
    Rules --> PSA
    PSA --> Admit --> Store --> Node
~~~

This diagram is conceptual; exact ordering in the admission, validation, and webhook chain depends on API server configuration. Remember: **PSS does not run a background daemon scanning Pods**; PSA is an **admission controller** evaluating those standards on eligible requests.

Examples:

- PSS Baseline states containers should not run with `securityContext.privileged: true`.
- PSA in `enforce=baseline` mode can **reject Pod creation** for a privileged container.
- If a namespace sets only `warn=baseline`, the API request **may succeed** while returning a warning to the client.
- External systems (Kyverno, Gatekeeper, or organizational policy engines) may reference the same standards with their own enforcement, exceptions, and reporting.

### 1.3. Do Not Confuse PSS with PSP

**PodSecurityPolicy (PSP)** was deprecated and removed from Kubernetes in v1.25. **Pod Security Admission** is the built-in replacement enforcing PSS levels via namespace policies, though it is **not a feature-for-feature clone of PSP**.

PSA does not provide arbitrary conditional policy logic such as "allow only image registry X," "allow only host path Y," "inject default resource limits," "forbid a specific label," or verify image signatures. Those requirements need supplemental admission policies or tools.

### 1.4. PSS Is One Layer of Defense in Depth

A Restricted Pod can still suffer application exploitability, leak Secrets, or exfiltrate data over the network if other layers are missing.

| Layer | Protects | Does Not Replace |
|---|---|---|
| **RBAC** | Which identities can call the Kubernetes API | Container process privileges and syscalls. |
| **PSS/PSA** | Permitted Pod configuration at admission | Runtime monitoring, image vulnerability checks, network policies. |
| **SecurityContext** | User, capabilities, seccomp, privileges, container filesystem | Settings unsupported by admission or runtime. |
| **NetworkPolicy / egress control** | Network flows between Pods and endpoints via CNI | Filesystem/capabilities or API credential security. |
| **Image provenance/scanning** | Supply chain and image vulnerabilities | Runtime privilege boundaries. |
| **Secrets/workload identity** | Credential lifecycle and external system access | Root/host mount blocks and lateral movement limits. |
| **Node hardening/runtime sandbox** | Kernel, kubelet, runtime, host isolation | API permissions and application security. |

**Principle:** pick the PSS level matching your risk profile, then combine least-privilege RBAC, trusted images, NetworkPolicy, Secret hygiene, auditing, and runtime monitoring.

## 2. Detailed Comparison of the Three Levels

### 2.1. Quick Decision Matrix

| Capability / Requirement | Privileged | Baseline | Restricted |
|---|---|---|---|
| Allows `privileged: true` container per PSS | Yes | **No** | **No** |
| Allows `hostNetwork`, `hostPID`, `hostIPC` | Yes | **No** | **No** |
| Allows `hostPath` mounts | Yes | **No** | **No** |
| Can process run as UID 0? | Yes | Possible | **Must run non-root** per policy |
| `allowPrivilegeEscalation: true` on Linux | Yes | Allowed in some setups | **No** |
| `seccompProfile.type: Unconfined` on Linux | Yes | **No** | **No** |
| Can omit seccomp on Linux | Yes | Usually yes | **Requires `RuntimeDefault` or `Localhost`** |
| High-privilege Linux capabilities | Allowed by PSS | Limited to Baseline allowlist | **Drop `ALL`**; exception only for `NET_BIND_SERVICE` |
| Arbitrary `hostPort` | Yes | **PSA Baseline** forbids non-zero `hostPort`; custom engines may have allowlists | Inherits Baseline |
| Node filesystem `hostPath` volume | Yes | **No** | **No** |
| `emptyDir`, PVC, ConfigMap/Secret volumes | Yes | Allowed | Allowed within permitted volume types |

**Version note:** this table summarizes core requirements. PSS also governs Windows host process, AppArmor, SELinux, `procMount`, unsafe sysctls, and fields added in newer releases. Always check the **standard for the Kubernetes minor version** pinned on the namespace; never treat this table as a full policy engine.

### 2.2. Privileged Level: Unrestricted by PSS, Not a Recommendation

At `privileged`, Pod Security Standards **impose no Pod restrictions**. The intent is supporting infrastructure workloads requiring host access or special kernel features within a tightly governed boundary.

Valid candidates to evaluate:

- CNI/CSI agents needing node network or storage access.
- Approved node-level observability/debug agents requiring `hostPID` or host mounts.
- Cluster-level infrastructure components documented by vendors as incompatible with Baseline/Restricted.

What must **never** be inferred:

- Not every DaemonSet needs full privileges.
- Running in `kube-system` does not automatically make a Pod secure.
- `enforce=privileged` does not make Pods automatically run as root or gain capabilities; it only means **PSS does not block them**.
- Privileged PSS does not bypass RBAC, other admission webhooks, runtime security, node policies, or cloud IAM.

When a workload genuinely needs host privileges, **isolate the namespace and node pool if appropriate, govern its ServiceAccount and image, and audit closely**. Never switch a regular app namespace to `privileged` as a shortcut around errors.

### 2.3. Baseline Level: Reducing Sandbox Escape Risk

Baseline blocks known high-privilege escalation vectors while preserving compatibility with many legacy images:

- Forbids `privileged: true` across regular, ephemeral, and init containers.
- Forbids enabling `hostNetwork`/`hostPID`/`hostIPC`.
- Forbids `hostPath` node filesystem mounts.
- Restricts `hostPort`, Windows `hostProcess`, and Linux capabilities outside the safe allowlist.
- Blocks `seccompProfile.type: Unconfined` and AppArmor `Unconfined` under applicable OS/version rules.
- Restricts non-`Default` `procMount`, disallowed SELinux options, and **unsafe sysctls**.

What **Baseline does not guarantee**:

- Containers can still run as UID 0 (container root) if other layers permit.
- Containers may retain default capabilities that Restricted requires dropping.
- A Pod spec may omit an explicit seccomp profile.
- Baseline does not require `readOnlyRootFilesystem: true` or egress policies.

Thus Baseline works well as an **initial risk-reduction step** for workloads not yet adapted for non-root, not as the final security target for ordinary apps.

### 2.4. Restricted Level: Minimizing Container Privileges

Restricted inherits Baseline and adds key controls, particularly on Linux:

1. **Non-root execution:** `runAsNonRoot: true` at valid Pod/container scope; forbids `runAsUser: 0`.
2. **No privilege escalation:** `allowPrivilegeEscalation: false` on each applicable container.
3. **Drop Linux capabilities:** `capabilities.drop: ["ALL"]`; if needed, only `NET_BIND_SERVICE` may be added back per standard.
4. **Mandatory seccomp:** `seccompProfile.type` must be `RuntimeDefault` or `Localhost` (at valid Pod or container scope).
5. **Restricted volume types:** allows listed ephemeral and persistent types such as `configMap`, `secret`, `projected`, `downwardAPI`, `emptyDir`, `persistentVolumeClaim`, `csi`, and `ephemeral`; forbids `hostPath` and unlisted volume sources.
6. All Baseline rules for host namespaces, `privileged`, unsafe sysctls, AppArmor/SELinux, and host ports still apply.

**No default PSS Restricted requirement mandates `readOnlyRootFilesystem: true`.** It is strong extra hardening when supported by the app, yet **is not part of PSS Restricted's built-in checks**. Likewise, PSS does not mandate specific CPU/memory requests/limits or image scanning.

### 2.5. Checks Vary by Operating System

PSS includes rules tailored to **Linux**. In Kubernetes versions supporting `spec.os.name` and corresponding rules, checks like capabilities, seccomp, and privilege escalation behave differently for Windows Pods.

Never apply a Linux manifest (`runAsUser`, `seccompProfile`, Linux capabilities) verbatim to a Windows Pod expecting valid enforcement. For Windows workloads, check PSS rules for your **Kubernetes minor version**, `spec.os.name: windows`, and Windows HostProcess/runtime semantics.

### 2.6. A Security Level Is Not a "Score"

A non-root Pod mounting `hostPath: /` poses a fundamentally different risk from a root Pod in an isolated filesystem. Baseline and Restricted are **all-or-nothing rule sets**, not "pass 8 out of 10 checks and you're close enough."

For example, a Pod setting `runAsNonRoot: true` and `seccompProfile: RuntimeDefault` while leaving `privileged: true` **still violates both Baseline and Restricted**. Admission evaluates all required rules and can return multiple violations at once.

## 3. Pod Security Admission: enforce, audit, and warn

### 3.1. Three Modes Serve Distinct Purposes

PSA configures **each mode independently** via namespace labels:

| Mode | Primary Effect | Who Sees It? | Blocks the Pod? |
|---|---|---|---|
| `enforce` | Rejects Pod operations violating the configured PSS level when rules apply | Requesting client receives an API error / Forbidden | **Yes** |
| `audit` | Attaches audit violation annotations to API server audit events | Security dashboards / users authorized to read audit logs | **Does not block** |
| `warn` | Returns HTTP warning headers displayed by clients like `kubectl` | User or CI running create/update commands | **Does not block** |

A namespace can set `enforce=baseline` to block major hazards while setting `warn=restricted` and `audit=restricted` to measure how many workloads still need remediation before enforcing Restricted.

**Crucial detail:** the same Pod can be allowed by `enforce=baseline` while still emitting Restricted warnings. That is **not a contradiction**; the two modes evaluate different standards for different purposes.

### 3.2. The Namespace Label Set

Labels recognized by PSA:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: workload-security-lab
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

Label names belong to the Kubernetes PSA API; level values may be `privileged`, `baseline`, or `restricted`.

`latest` evaluates against the newest PSS version supported by the running API server—handy for labs, though it can **shift behavior across cluster upgrades**. For production and reproducible GitOps, consider **pinning an approved cluster-supported minor version** (e.g., `v1.35` **only if** your cluster supports it), upgrading versions after staging tests.

**Never pick an arbitrary version just because an article mentions it.** Check your Kubernetes server version, versioned PSS docs, and compatibility before setting labels.

### 3.3. Namespace Scope and Side Effects

Built-in PSA determines policy from **labels on the Pod's target namespace**. It cannot use a Pod label like `app=web` to apply different levels to separate Deployments in the same namespace.

Therefore:

- Mixing normal apps and a privileged node agent in one namespace makes enforcing Restricted difficult without breaking one of them. **Separate namespaces** by security posture.
- If per-ServiceAccount, per-label, or per-image exceptions are needed, namespace labels alone are insufficient; use separate namespace boundaries or an appropriate policy engine.
- Sensitive namespaces must not allow app teams to arbitrarily alter PSA labels. Flipping `enforce=restricted` to `enforce=privileged` disables a critical control.
- Namespace labels should be protected by organizational RBAC/admission; never let app teams weaken policies to bypass errors.

### 3.4. Changing `enforce` on a Namespace with Running Pods

Switching `enforce` from Baseline to Restricted **does not automatically evict already-running Pods** just because they fail the new standard. However, **subsequent** Pod creation requests (rollouts, rescheduling, HPA scale-outs, node drains creating replacement Pods) will be rejected.

Operational impact:

~~~mermaid
sequenceDiagram
    participant Admin as Platform admin
    participant NS as Namespace
    participant DC as Deployment controller
    participant API as API server + PSA
    participant Pods as Existing Pods
    Admin->>NS: Raise enforce to Restricted
    Note over Pods: Existing Pods may stay Running
    DC->>API: Create new Pod on rollout/scale-out
    API-->>DC: Rejected if Pod template violates policy
    Note over DC,Pods: Deployment fails to reach desired replicas
~~~

Never tighten `enforce` on a production namespace before inventorying **every workload that might recreate Pods**, including Jobs/CronJobs, DaemonSets, StatefulSets, init/sidecar/ephemeral containers, and Pod-spawning Operators.

### 3.5. Controller Workloads vs. Pod Admission

`kubectl apply -f deployment.yaml` succeeding **does not prove** the ReplicaSet can create Pods. PSA can emit warnings when evaluating Pod templates on workload controllers, yet **actual Pod creation** is where `enforce` rejects non-compliant Pods.

Example:

~~~text
kubectl apply -f deployment.yaml
  deployment.apps/api configured

kubectl rollout status deployment/api
  stuck below desired replicas / timeout

kubectl describe replicaset ...
  Warning FailedCreate: pods ... violates PodSecurity "restricted:latest"
~~~

This illustrates the pattern, not mandatory verbatim error text across all clusters. When debugging, inspect **ReplicaSet/DaemonSet/Job Events** and desired/ready counts, not just the `apply` exit code.

### 3.6. PSA Exemptions Are Not Easy Toggle Labels

Pod Security Admission supports **exemptions** for specific namespaces, `runtimeClass` names, or user identities configured at the API server level. These are **cluster-wide admission settings**, not `metadata.labels` an app team attaches to a Pod.

Exemptions allow matching Pods to bypass PSA checks. Administrators must inventory, approve, audit, and narrowly scope them; if a namespace is broadly exempted, a Restricted label on it no longer proves every Pod was checked by PSA.

Never propose editing API server admission configs or exemptions just to fix one Deployment. Prefer **fixing the Pod spec**, adopting non-root images, or isolating genuinely privileged system workloads.

## 4. Key PodSpec Fields Under PSS

### 4.1. Container Scopes: App, Init, and Ephemeral Containers

PSA checks all relevant container slots:

- `spec.containers[]`: application containers.
- `spec.initContainers[]`: init containers, including sidecar-style init containers per Kubernetes version.
- `spec.ephemeralContainers[]`: debug containers attached via the supported API.

A Pod whose main container meets Restricted still fails Baseline/Restricted if an **init container runs `privileged`**. Ephemeral debug containers are not exempt from PSS merely because they are "temporary."

### 4.2. Privileged Containers

~~~yaml
# DO NOT APPLY: illustrates dangerous configuration
securityContext:
  privileged: true
~~~

`privileged: true` expands container privileges dramatically and bypasses kernel/runtime confinement in many setups. Both Baseline and Restricted forbid enabling it.

**Never** move a workload into an `enforce=privileged` namespace just because an image wants to write logs to `/var/log`. Redirect log output, mount properly permissioned volumes, run non-root, or switch to a supported image.

### 4.3. Host Namespaces and Host Networking

~~~yaml
# DO NOT APPLY in Baseline/Restricted namespaces
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

These settings expose node namespaces directly to the container. Ordinary applications work cleanly using **Pod networking and Services**.

If an agent genuinely requires host PID or host networking (e.g., a node profiler), classify it as specialized infrastructure, manage it in an appropriate namespace/node pool, and minimize each privilege.

### 4.4. HostPath Volumes

~~~yaml
# DO NOT APPLY: mounts the node filesystem
volumes:
  - name: host-root
    hostPath:
      path: /
      type: Directory
~~~

`hostPath` exposes the node's filesystem at the chosen path, governed by mount permissions and container privileges. PSS Baseline and Restricted prohibit this volume type.

When applications need storage:

- Use PVCs/StorageClasses for durable data.
- Use `emptyDir` for scratch data scoped to the Pod's lifetime.
- Use ConfigMaps/Secrets/projected volumes appropriately.
- Never replace `hostPath` with another privileged mechanism to keep reaching the node root filesystem.

### 4.5. Linux Capabilities

Linux splits root powers into **capabilities**. Runtimes/images may grant a default subset; Restricted mandates dropping all capabilities, allowing only `NET_BIND_SERVICE` to be added back per standard.

~~~yaml
securityContext:
  capabilities:
    drop: ["ALL"]
    # Only if genuinely required to bind a privileged port on Linux:
    # add: ["NET_BIND_SERVICE"]
~~~

Legacy apps relying on `NET_ADMIN` or `SYS_ADMIN` fail Baseline/Restricted. Determine actual requirements, redesign the execution path, or isolate as a governed infrastructure workload—**never grant wildcard capabilities**.

When an app listens on HTTP port 8080 inside the container, it typically **does not need `NET_BIND_SERVICE`**. A Service can expose port 80/443 and forward to `targetPort: 8080` without low-port privileges in the container.

### 4.6. Privilege Escalation and Non-Root

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
  containers:
    - name: app
      image: busybox:1.36
      securityContext:
        allowPrivilegeEscalation: false
~~~

`runAsNonRoot: true` enforces non-root execution; `runAsUser: 10001` picks an explicit UID if supported by the image/runtime. `allowPrivilegeEscalation: false` blocks privilege gain (via Linux `no_new_privileges` where supported).

**Do not confuse these fields:**

- A Pod setting `runAsNonRoot: true` with a container setting `runAsUser: 0` still violates Restricted.
- Setting `allowPrivilegeEscalation: false` alone **does not make the process non-root**.
- Baseline permits root Pods; Restricted requires non-root.
- Some images run an entrypoint needing root to `chown` or write image paths: fix the image/permissions rather than disabling security controls if targeting Restricted.

### 4.7. Seccomp Profiles

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

On Linux, `RuntimeDefault` applies the container runtime's default profile to trim allowed syscalls. `Localhost` references a node-installed profile where supported, requiring proper distribution across all eligible nodes.

Distinguish clearly:

- Baseline forbids explicit `Unconfined`, yet may not require declaring seccomp in the Pod spec.
- Restricted requires `RuntimeDefault` or `Localhost` at valid scope.
- Kubelet/runtime may apply **seccomp defaulting**; however, if the manifest omits the field required by PSS Restricted, never assume runtime defaulting makes the API manifest pass Restricted.

A syscall blocked by seccomp causes runtime failures **after** admission accepts the Pod. Passing PSS does not prove app compatibility with the profile; run integration tests.

### 4.8. AppArmor, SELinux, procMount, and Sysctls

Beyond the headline fields, PSS also checks:

| Group | Protection Goal | Common Failures |
|---|---|---|
| **AppArmor** | Enforces confinement profiles on AppArmor nodes; forbids `Unconfined` where restricted | Node/runtime missing profile, or annotation/field incompatible with Kubernetes version. |
| **SELinux** | Restricts process/file labels and types | Volume file labels mismatch, or spec declares forbidden SELinux types. |
| **`procMount`** | Prevents exposing masked `/proc` entries revealing host/runtime info | Requesting `Unmasked` against policy. |
| **Sysctls** | Allows only approved `safe sysctls` per policy/version | App/DaemonSet sets an unsafe kernel parameter. |
| **HostPort** | Prevents claiming host ports and complicating routing | App binds `hostPort: 80` instead of using Service/Ingress. |
| **Windows HostProcess** | Restricts host-level workloads on Windows | Violates Baseline/Restricted where disallowed. |

Never extrapolate the full list of allowed sysctls or SELinux types from a brief example. They change across **versioned PSS policies**, so verify against the Kubernetes docs for your cluster version.

## 5. Writing a Restricted-Compatible Pod

### 5.1. An Explicit Reference Manifest

The example below illustrates a non-root Linux Pod using `emptyDir`, needing no Kubernetes API token, and satisfying common Restricted requirements:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-worker
  namespace: workload-security-lab
  labels:
    app: restricted-worker
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          id
          echo "ready" > /work/state.txt
          cat /work/state.txt
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: work
          mountPath: /work
  volumes:
    - name: work
      emptyDir:
        sizeLimit: 32Mi
~~~

Key details to read closely:

- **No** `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, `hostPort`, or `privileged` containers.
- `runAsNonRoot: true` and `runAsUser: 10001` avoid UID 0.
- Pod-level `seccompProfile.type: RuntimeDefault` applies unless overridden by a container.
- `allowPrivilegeEscalation: false` and `capabilities.drop: ["ALL"]` sit at container level.
- `readOnlyRootFilesystem: true` is **additional hardening**, not a mandatory PSS Restricted requirement.
- `emptyDir` is permitted by Restricted; `fsGroup` helps make directories writable per filesystem/kubelet support.
- `automountServiceAccountToken: false` prevents exposing API credentials when unneeded; this is also **additional hardening**.
- CPU/memory requests/limits aid scheduling and stability; PSS Restricted **does not** mandate specific resource values.

**Admission result ≠ runtime result:** a manifest can pass Restricted while the image fails under a non-root UID, volumes reject writes, or the node/runtime lacks an expected profile. Always test startup, file permissions, readiness, and real workloads.

### 5.2. Why Not Put Every `securityContext` Field at the Pod Level?

Certain fields exist only on containers:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
  readOnlyRootFilesystem: true
~~~

Meanwhile, fields like `runAsNonRoot`, `runAsUser`, and `seccompProfile` can sit at Pod level with container override support. `fsGroup` is **Pod-level**, governing volume group permissions.

In multi-container Pods, configuring the main app correctly is insufficient if a **sidecar, init, or ephemeral container** omits mandatory Restricted fields. Use shared chart helpers for container `securityContext`, and inspect rendered YAML rather than assuming Pod-level fields cover everything.

### 5.3. Deployment Equivalent

A Deployment using the same template:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: restricted-api
  namespace: workload-security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: restricted-api
  template:
    metadata:
      labels:
        app: restricted-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.36
          command: ["sh", "-c", "echo started; sleep 3600"]
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

This is an **illustrative Pod template** lacking an HTTP server or readiness probe; never deploy it to production just because it satisfies Restricted. Add startup/readiness/liveness probes, Services, observability, and security testing for real applications.

**Critical behavior during scaling/rollouts:** HPA or Deployment controllers create new Pods from this template. If the template violates PSS in an `enforce=restricted` namespace, new Pods are rejected even though the Deployment and HPA objects remain in place.

### 5.4. Optional Controls Worth Including

| Control | Benefit | Required by PSS Restricted? |
|---|---|---|
| `readOnlyRootFilesystem: true` | Blocks writes to the image's root filesystem | **No** |
| `automountServiceAccountToken: false` when API unneeded | Reduces Kubernetes credential exposure | **No** |
| Image digest pinning | Improves supply-chain reproducibility | **No** |
| Image signing/attestation policies | Permits only trusted images | **No** |
| CPU/memory requests and limits | Prevents capacity exhaustion and abuse | **No** |
| Ingress/egress NetworkPolicy | Restricts network flows where CNI supports it | **No** |
| ResourceQuota / LimitRange | Governs namespace resource totals | **No** |
| Least-privilege ServiceAccount RBAC | Restricts Kubernetes API access | **No** |
| Logging/tracing Pod annotations | Improves observability | **No** |
| Runtime detection/auditing | Detects post-admission anomalies | **No** |

Meeting PSS Restricted is a meaningful step, not comprehensive security certification or full compliance.

### 5.5. Example Allowed by Baseline Yet Rejected by Restricted

~~~yaml
# USE SERVER DRY-RUN ONLY in the lab; do not create a live Pod.
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-demo
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo baseline-only"]
      securityContext:
        runAsUser: 0
~~~

This Pod declares no `privileged`, `hostPath`, host namespaces, or `Unconfined` seccomp. Under **standard Baseline**, it can be admitted; yet it **violates Restricted** because of `runAsUser: 0`, missing non-root checks, and missing Restricted container/seccomp settings.

It serves solely for **policy comparison**. Never use it in production when Restricted is your target.

### 5.6. Example Violating Even Baseline

~~~yaml
# FOR ILLUSTRATION ONLY — DO NOT apply; never include in app Pods.
apiVersion: v1
kind: Pod
metadata:
  name: host-access-anti-pattern
  namespace: workload-security-lab
spec:
  hostNetwork: true
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
~~~

Both `hostNetwork: true` and `privileged: true` violate Baseline and Restricted. **Never create this manifest in any cluster**, including lab namespaces unless specifically justified, as this lesson explores policy behavior safely.

### 5.7. Add Low-Port Privileges Only When Genuinely Required

A non-root container listening on `8080` is reachable via Service `port: 80`, `targetPort: 8080` without low-port binding capabilities inside the container.

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

If an application must bind a port below 1024 under Linux/kernel rules and policy, Restricted allows adding `NET_BIND_SERVICE` as an exception—verify the genuine need and runtime behavior first. Never add `NET_RAW` or `SYS_ADMIN` just because a port bind failed.

## 6. Common Hurdles Migrating Real Applications to Restricted

### 6.1. Images/Entrypoints Requiring Root

An image with `USER root` and an entrypoint running:

~~~text
chown -R app:app /var/lib/app
su app -c "start-server"
~~~

will fail right at `chown` if forced directly onto a non-root UID, even though the server itself ultimately runs non-root.

Remediation:

1. Use images designed for non-root execution with clear writable paths.
2. Pre-create directories/files with the target UID/GID during image build if PVC chowning isn't needed.
3. For PVCs holding real data, standardize ownership, `fsGroup`, or storage-server ACLs via a dedicated data runbook; never run `chmod -R 777`.
4. Mount `emptyDir` for temporary writable paths on a locked root filesystem.
5. Test images under the actual UID in staging before rolling out.

If a database or operator tightly couples data directories to a specific UID, adding `runAsNonRoot` and `fsGroup` does not guarantee compatibility. Plan migrations with backups and data rollback.

### 6.2. Application Writes to the Root Filesystem

Enabling `readOnlyRootFilesystem: true` can trigger `Read-only file system` when apps write to:

- `/tmp`, `/var/cache`, `/var/run`, or PID/socket directories.
- Default web server log or cache paths.
- Image-built directories updated at runtime.

Reconfigure paths and mount dedicated `emptyDir`/PVC volumes where writes are needed. Never strip `readOnlyRootFilesystem` just because path usage wasn't audited.

**Reminder:** read-only rootfs **is not mandatory in Restricted**, yet remains strong hardening; test it independently to separate PSS admission failures from app runtime errors.

### 6.3. Init Containers or Sidecars Breaking Compliance

~~~yaml
# ANTI-PATTERN — a single init container fails Restricted for the whole Pod
initContainers:
  - name: permissions
    image: busybox:1.36
    securityContext:
      runAsUser: 0
      allowPrivilegeEscalation: true
~~~

Do not fix this by moving the app into a `Privileged` namespace. Instead:

- Have the storage provisioner initialize proper permissions.
- Set permissions on bundled files during image build/CI.
- Configure `fsGroup`, SELinux/ACL/CSI policies per backend and app.
- Run separate platform-managed migration tasks with backups rather than elevating privileges inside the serving Pod.

Service mesh sidecars, log collectors, certificate refreshers, and debuggers count toward Pod compliance too. If a vendor sidecar demands forbidden capabilities, check newer versions, alternatives, or architecture changes rather than exempting the entire namespace.

### 6.4. What Passes Restricted Yet Remains Dangerous

A Pod can satisfy PSA Restricted while still:

- Running vulnerable images or untrusted code.
- Auto-mounting a ServiceAccount token holding `cluster-admin` due to misconfigured RBAC.
- Reading overly broad Secrets or leaking credentials over unrestricted network egress.
- Mounting PVCs with sensitive data under loose ACLs.
- Omitting CPU/memory limits and exhausting node capacity.
- Executing malicious code within non-root limits.
- Suffering HTTP, authentication, or business-logic exploits.

Therefore, **Restricted shrinks the Pod's OS/host attack surface**, without replacing threat modeling, supply-chain security, API authorization, or application security.

## 7. Safe Lab: Baseline + Restricted Warnings → Enforce Restricted

### 7.1. Scope and Practice Principles

Lab steps:

1. Create a **dedicated** namespace with `enforce=baseline`, `warn=restricted`, and `audit=restricted`.
2. Run `kubectl apply --dry-run=server` on a **Baseline-compatible yet Restricted-violating** Pod; inspect warnings **without creating the Pod**.
3. Switch the lab namespace to `enforce=restricted`.
4. Re-run **server dry-run** on the same manifest to observe API rejection.
5. Deploy a Restricted-compatible Pod, confirm it is `Running`, and inspect its actual `securityContext`.
6. Clean up the lab namespace only after confirming you own it.

**Never create `privileged` or `hostPath` Pods**, and never edit labels on shared namespaces. This lab requires no PVCs, Node debug sessions, ClusterRoleBindings, cloud IAM, or API server config edits.

Prerequisites:

- A practice cluster (`kind`/minikube/approved staging) with the right kubeconfig context.
- Permissions to create a namespace, label that namespace, create Pods, and read Events.
- Pod Security Admission active without exemptions that nullify the test.
- Pull access to `busybox:1.36`, permitted by PSA and other admission policies.
- Sufficient CPU/memory capacity without unexpected restrictive `LimitRange`/`NetworkPolicy` rules.

If you lack permission to manage a dedicated namespace, **never run on production namespaces**. Read the YAML, run approved offline validations, or ask platform admins for an isolated lab namespace.

### Step 1 — Verify Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

Only on an approved test cluster with verified permissions:

~~~bash
kubectl create namespace workload-security-lab
kubectl auth can-i update namespaces
kubectl auth can-i create pods -n workload-security-lab
kubectl get namespace workload-security-lab --show-labels
~~~

If you lack `update namespaces`, do not ask for `cluster-admin` just for this lab; request a pre-labeled namespace from platform admins. Note `kubectl auth can-i` checks authorization only and **does not prove admission will permit changing labels** (webhooks or policies may restrict edits).

### Step 2 — Set Baseline Enforce with Restricted Warn and Audit

Modify labels only on the `workload-security-lab` namespace you just created:

~~~bash
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/enforce-version=latest \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/warn-version=latest \
  pod-security.kubernetes.io/audit=restricted \
  pod-security.kubernetes.io/audit-version=latest \
  --overwrite

kubectl get namespace workload-security-lab --show-labels
~~~

`--overwrite` updates existing labels. Inside a **dedicated lab namespace**, this is fine for learning. In production, never run `--overwrite` to change policy levels without workload inventory and approval.

Current state:

~~~text
enforce = baseline
warn    = restricted
audit   = restricted

Baseline Pods are allowed by PSA enforce.
Restricted-violating Pods emit warnings/audit records.
Baseline-violating Pods are rejected.
~~~

### Step 3 — Inspect a Baseline-Only Manifest

Save as `baseline-only.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only-demo
  namespace: workload-security-lab
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "echo baseline-only"]
      securityContext:
        runAsUser: 0
~~~

**Test using server dry-run ONLY; do not create a real Pod:**

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

When PSA is active as expected with no blocking external policies:

- `enforce=baseline` **permits it** because UID 0 alone is not forbidden by Baseline.
- `warn=restricted` highlights missing Restricted settings: non-root, `allowPrivilegeEscalation`, dropped capabilities, and seccomp profile.
- `audit=restricted` attaches audit annotations/events if API server auditing is configured (learners normally lack read access to cluster audit logs).

Different outcomes may reflect PSA exemptions, supplemental webhooks, Kubernetes version, client warning suppression, or custom cluster defaults. Record the **exact warning output** rather than drawing conclusions from exit code 0 alone.

### Step 4 — Raise `enforce` in the **Lab** Namespace

Only on the namespace you created:

~~~bash
kubectl label namespace workload-security-lab \
  pod-security.kubernetes.io/enforce=restricted \
  --overwrite

kubectl get namespace workload-security-lab --show-labels
~~~

The namespace retains `warn=restricted` and `audit=restricted`. From this point on, enforced Pod operations must satisfy the pinned Restricted version.

Retry **server dry-run only**:

~~~bash
kubectl apply --dry-run=server -f baseline-only.yaml
~~~

**Expected outcome:** the API rejects the Pod, reporting `restricted:latest` violations (exact phrasing varies by version). Illustrative message structure:

~~~text
pods "baseline-only-demo" is forbidden:
violates PodSecurity "restricted:latest":
runAsNonRoot != true; runAsUser=0;
allowPrivilegeEscalation not false;
capabilities missing drop=ALL;
seccompProfile not configured
~~~

This is an **illustrative example**, not guaranteed verbatim text. Different versions list fields slightly differently; read your cluster's actual API server output.

**Note:** `--dry-run=client` skips API server admission entirely and **does not prove** PSA permits or rejects the Pod. Always use `--dry-run=server` when testing admission policies.

### Step 5 — Declare a Restricted-Compatible Pod

Save as `restricted.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-worker
  namespace: workload-security-lab
  labels:
    app: restricted-worker
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          set -eu
          id
          echo "restricted pod running" > /work/check.txt
          cat /work/check.txt
          sleep 3600
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
      volumeMounts:
        - name: scratch
          mountPath: /work
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
~~~

This test Pod needs no ServiceAccount API token, no NetworkPolicy/Service, no host mounts, and holds no real data. The container writes only a dummy file into a Pod-local `emptyDir`.

### Step 6 — Dry-Run, Create the Pod, and Read Status

~~~bash
kubectl apply --dry-run=server -f restricted.yaml
kubectl apply -f restricted.yaml

kubectl -n workload-security-lab get pods -o wide
kubectl -n workload-security-lab wait \
  --for=condition=Ready pod/restricted-worker --timeout=120s

kubectl -n workload-security-lab describe pod restricted-worker
kubectl -n workload-security-lab logs pod/restricted-worker
~~~

**Expected:** the Pod is admitted and runs cleanly when image pulls, mount permissions, and runtime profiles are supported. Logs confirm the non-root UID and successful dummy file creation.

If it still fails to run:

- `ImagePullBackOff`: check registry, image name, or network.
- `CreateContainerConfigError`: incompatible `securityContext`, image, or runtime.
- `Permission denied` writing `/work`: filesystem permissions or `fsGroup`/runtime issue—not a PSA admission error.
- `FailedScheduling`: insufficient CPU/memory, taints/affinity, or quota.
- `FailedCreatePodSandBox` / seccomp errors: check node/runtime profiles and controller logs.

**Never remove Restricted fields just to force a Pod to run in production.** Capture diagnostics and fix the image/runtime or request platform guidance within the lab.

### Step 7 — Inspect Live PodSpec and Test Read/Write

~~~bash
kubectl -n workload-security-lab get pod restricted-worker -o yaml

kubectl -n workload-security-lab exec restricted-worker -c worker -- id

kubectl -n workload-security-lab exec restricted-worker -c worker -- \
  cat /work/check.txt
~~~

Confirm:

- `spec.securityContext.runAsNonRoot` is `true`.
- `spec.securityContext.seccompProfile.type` is `RuntimeDefault`.
- `containers[].securityContext.allowPrivilegeEscalation` is `false`.
- `containers[].securityContext.capabilities.drop` contains `ALL`.
- The Pod uses no `hostPath`, host namespaces, or `privileged`.
- Actual UID is non-zero and dummy data was written.

`kubectl get pod -o yaml` confirms persisted spec fields; `id` and logs reveal **partial** runtime state. Real workloads require fuller runtime and security validation.

### Step 8 — Distinguish Policy Lab Checks from Production App Security

Passing criteria for the demo Pod:

| Check | Expected Observation |
|---|---|
| Baseline enforce + Restricted warn | `baseline-only-demo` **server dry-run emits warnings**, not created. |
| Restricted enforce | Same Pod is **rejected by server dry-run**. |
| Restricted-compatible Pod | Server dry-run passes; Pod runs where infrastructure supports it. |
| Actual non-root | `id -u`/logs reflect non-zero UID. |
| No privilege escalation | `allowPrivilegeEscalation=false` present on container. |
| No extra Linux caps | `capabilities.drop=["ALL"]`. |
| Seccomp | `RuntimeDefault` present in PodSpec. |
| Scratch volume | App writes dummy file to `emptyDir` without mounting host filesystem. |

**Do not infer** the Pod is production-ready: image provenance, network isolation, RBAC, Secret scoping, app authentication, liveness/readiness probes, and DDoS protections must all be verified independently.

### Step 9 — Precise Cleanup

~~~bash
kubectl config current-context
kubectl -n workload-security-lab get pod
kubectl get namespace workload-security-lab --show-labels
~~~

Only if `workload-security-lab` **was created solely by you** and holds no other users' resources or data:

~~~bash
kubectl delete namespace workload-security-lab
~~~

If using a shared lab namespace assigned by your organization, delete only your own `restricted-worker` Pod per procedure; **never delete the shared namespace or alter team policy labels**.

Never delete PSA webhooks, modify API server admission configs, or delete SecurityContextConstraints or organizational policy engines during lab cleanup.

## 8. Migration Plan for Existing Workloads to Baseline or Restricted

### 8.1. Do Not "Flip Restricted Cluster-Wide" in One Step

A running cluster often contains:

- Application namespaces whose Pod templates omit seccomp or non-root.
- Init containers running as root to `chown` PVCs.
- Node agents and CSI/CNI components requiring host mounts and privileges.
- CRDs/Operators spawning Pods with specs different from user-facing manifests.
- Infrequent CronJobs that only fail PSA on their next scheduled run.
- HPAs scaling up replicas under load, only for new Pods to fail admission.
- Debug workflows spawning ephemeral containers with non-compliant `securityContext`.

Simply slapping `enforce=restricted` onto a namespace without an inventory can leave the system looking healthy for hours while **existing Pods keep running**, only to fail during a rollout, node outage, or scale-out.

### 8.2. A Six-Phase Rollout Plan

~~~mermaid
flowchart LR
    A["1. Inventory<br/>Pod templates and owners"]
    B["2. Observe<br/>warn/audit"]
    C["3. Remediate<br/>images/volumes/securityContext"]
    D["4. Canary<br/>namespace + controller rollout"]
    E["5. Enforce<br/>pin policy version"]
    F["6. Monitor<br/>admission + SLOs"]
    A --> B --> C --> D --> E --> F
~~~

| Phase | Activities | Exit Gate |
|---|---|---|
| **Inventory** | Catalog Pod workloads, owners, active policies, and exceptions | Every namespace and Pod template owner is identified. |
| **Warn/audit** | Keep current `enforce` level; enable `warn/audit=restricted` | Violation inventory collected per template; audit pipeline verified. |
| **Remediate** | Migrate images to non-root, drop `hostPath`/privileged, standardize seccomp/capabilities | Staging Pods start cleanly and pass functional/security tests. |
| **Canary** | Enforce Restricted in a pilot namespace/tenant; test rollouts, restarts, Jobs, HPA | Zero `FailedCreate` errors; SLOs/availability stay stable. |
| **Enforce** | Raise `enforce` during change window; pin PSS minor version | Rollback and on-call ready; no known unresolved violations. |
| **Monitor** | Track failures, audits, version upgrades, runtime behavior | No recurring admission blocks or permission regressions; periodic reviews. |

Never rely on a single `kubectl get pods --all-namespaces` for inventory: it **misses deleted Pods**, upcoming CronJob runs, and Deployment/StatefulSet templates that haven't spun up new Pods recently.

### 8.3. Inventory Controllers Properly

Read-only commands when authorized:

~~~bash
kubectl get namespaces --show-labels

# Only within authorized namespaces:
kubectl -n TEN_NAMESPACE get pod,deploy,statefulset,daemonset,job,cronjob
kubectl -n TEN_NAMESPACE get deployment TEN_DEPLOYMENT -o yaml
kubectl -n TEN_NAMESPACE get cronjob TEN_CRONJOB -o yaml
~~~

Notes:

- Deployment/StatefulSet/DaemonSet embed Pod templates at `spec.template.spec`.
- CronJobs nest Pod templates deeper at `spec.jobTemplate.spec.template.spec`.
- Operators, Helm, and GitOps can dynamically render extra init/sidecar containers or Pod templates.
- Mutating webhooks may **inject sidecars** before PSA evaluates the Pod; test actual staging cluster behavior.
- HPA and the scheduler do not set `securityContext`, yet recreating/scaling Pods exposes violations right at peak traffic.

If you lack permissions across namespaces, ask each team owner to export their scoped inventory rather than escalating RBAC to scan the whole cluster.

### 8.4. Building a Violation Remediation Matrix

| Violation | Dependent Layer | Preferred Remediation |
|---|---|---|
| `privileged: true` | App/sidecar/infrastructure | Validate need; remove, swap image/driver; if genuine, isolate in reviewed infra namespace. |
| `hostNetwork`/`hostPID`/`hostIPC` | PodSpec, app networking/node agent | Use Pod networking/Services; separate real node agents from ordinary apps. |
| `hostPath` | Local storage/host integration | Switch to PVC, ConfigMap, Secret, `emptyDir`, or suitable CSI volume. |
| `runAsUser: 0` | Image/entrypoint, file owners | Migrate image to non-root; standardize UID/GID/PVC ownership before rollout. |
| Missing `runAsNonRoot` | Pod/container `securityContext` | Set `true` once image supports it; check overrides. |
| Missing `capabilities.drop: ALL` | Container `securityContext` | Drop `ALL`; add `NET_BIND_SERVICE` only if needed and permitted. |
| `allowPrivilegeEscalation: true`/unset | Container `securityContext` | Set `false` once confirmed app needs no setuid/capability escalation. |
| Missing `seccompProfile` | Pod/container `securityContext` | Set `RuntimeDefault`; test actual syscalls. |
| Using `Unconfined` | Runtime/app requirements | Evaluate cause; switch to `RuntimeDefault` or approved `Localhost` profile. |
| Root `initContainer` chowning PVC | Storage image/driver | Pre-provision permissions, `fsGroup`/ACLs; run backed-up migration. |
| One container in Pod violates | Helm template/webhook/sidecar | Inspect **every** container slot, not just the main app container. |
| Namespace mixes normal apps + privileged agent | Security domain separation | Split namespaces and policies by owner and trust boundary. |

### 8.5. Pin Policy Versions to Prevent Surprises on Kubernetes Upgrades

A practical strategy:

~~~text
Cluster currently supports PSS v1.X

Staging:
  warn-version: latest
  audit-version: latest
  enforce-version: v1.X (approved version)

Production:
  enforce-version: v1.X
  warn-version: latest (surfaces upcoming rule changes)
  audit-version: latest

After testing the new version:
  bump enforce-version under change control
~~~

`v1.X` is a **placeholder** to replace with an actual minor version supported by your server. Never paste it literally into production YAML. Pinning ensures reviews align with a known PSS release; it **does not freeze** external admission webhooks, authorization, or runtime behavior.

### 8.6. Rollback Still Requires Security Guardrails

When a rollout starts hitting `FailedCreate` due to Restricted:

1. **Halt further changes**; inspect the live Pod template and violation details.
2. Try fixing the manifest/image and restoring desired replicas first.
3. Consider temporarily lowering `enforce` within an approved scope only during an emergency availability incident with security-owner risk acceptance.
4. Never reflexively drop a multi-workload namespace from Restricted straight to Privileged.
5. Record the incident, exception expiration, and plan to restore Restricted.

Rolling back an `enforce` label **does not always automatically revive** already-rejected Pods immediately. Controllers continue reconciling, yet check ReplicaSet/Job/Deployment health—a `Failed` Job may require manual re-triggering per retry policy.

### 8.7. When Should Namespaces Be Split?

Splitting namespaces works well when:

- Certain Pods genuinely require host-level access as node agents.
- App teams have distinct compliance or control requirements.
- You need to separate who can alter PSA labels and who can bind privileged ServiceAccounts.
- You want to enforce Restricted on normal workloads without breaking incompatible infrastructure.

A namespace is not a hard VM isolation boundary, yet it is **PSA's enforcement boundary**. Pair it with RBAC, NetworkPolicy, quotas, node pools, and tenancy controls across different trust tiers.

## 9. Runbook: Separating Pod Security Admission Errors from Runtime Errors

### 9.1. When Does Each Failure Happen?

| Timing | Symptom | First Layer to Inspect |
|---|---|---|
| `kubectl apply pod` rejected | `Forbidden` or `violates PodSecurity` | PSA admission, namespace labels, PodSpec. |
| `kubectl apply deployment` succeeds, no new Pod appears | ReplicaSet Events `FailedCreate` | Pod admission + controller. |
| Pod created, fails to schedule | `Pending`/`FailedScheduling` | Scheduler, resources, taints, topology. |
| Pod stuck in `ContainerCreating` | `FailedMount`/runtime errors | CSI/volume setup, seccomp/AppArmor/SELinux runtime support. |
| Pod Running then `CrashLoopBackOff` | App logs, exec permissions, file paths, UID/GID | Image compatibility, start command, volume ownership. |
| Pod Running yet not Ready | Readiness failures | App health/network/dependencies, not necessarily PSS. |
| Request returns 403 inside app or Kubernetes API | HTTP auth / RBAC | Distinct from PSA Pod creation denial. |

PSA is an admission check on the **API request path**; it does not continuously monitor running processes or kill them for violating a syscall. Pods hitting `OOMKilled`, `Permission denied`, or `Read-only file system` after startup point to **runtime and application layers**, not namespace labels.

### 9.2. Scoped Read-Only Inspection Commands

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pod,deploy,replicaset,daemonset,job,cronjob
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl -n TEN_NAMESPACE describe deployment TEN_DEPLOYMENT
kubectl -n TEN_NAMESPACE describe replicaset TEN_REPLICASET
kubectl get namespace TEN_NAMESPACE --show-labels
~~~

If the Pod was created:

~~~bash
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE logs TEN_POD -c TEN_CONTAINER
kubectl -n TEN_NAMESPACE get pod TEN_POD -o yaml
~~~

Never paste full Pod YAML or logs containing env vars, configs, or sensitive details into public tickets. If you lack read permissions on the Namespace or ReplicaSet, ask the team owner or platform team to provide redacted evidence.

### 9.3. Reading PSA Error Messages

Example:

~~~text
Error from server (Forbidden):
pods "legacy-app" is forbidden:
violates PodSecurity "restricted:latest":
allowPrivilegeEscalation != false,
unrestricted capabilities,
runAsNonRoot != true,
seccompProfile ...
~~~

Troubleshooting steps:

1. Confirm the namespace labels and active policy version.
2. Read the exact violated fields in the API response.
3. Inspect the **rendered PodSpec** (Helm/Operator/sidecar injection), checking every container, init container, and ephemeral container.
4. Cross-reference every field against the PSS matrix for your version.
5. Fix by **reducing privileges** and testing images/storage rather than weakening policies.
6. Re-verify via server-side dry-run, then test Pod creation in lab/staging.
7. Once created, confirm startup, logs, readiness, and workload behavior.

A single error message can report multiple violations. Fixing one field may not suffice; review all Restricted rules.

### 9.4. `Forbidden` Not Caused by PSA

Example:

~~~text
User "system:serviceaccount:apps:deployer" cannot create resource "pods"
in API group "" in the namespace "apps"
~~~

This indicates **authorization/RBAC**, not PSS.

Conversely:

~~~text
admission webhook "policy.example.test" denied the request:
image registry is not approved
~~~

This comes from **another admission policy**, even if the Pod satisfies Restricted. A single request can fail multiple layers; read the exact message so you don't weaken an unrelated control.

### 9.5. Pitfalls When Interpreting `warn` and `audit`

- `warn` returns warnings to the requesting client. It **does not** automatically build a dashboard without collection tooling.
- `audit` annotates audit events, yet **storing and reading audit logs** requires API server audit configuration and a logging backend.
- `warn/audit=restricted` alone never rejects Pods; only `enforce` blocks under PSA.
- A namespace with `enforce=privileged` can still be blocked by external webhooks while emitting `warn=restricted` if configured.
- Seeing no warnings does not prove a Pod is secure: the client might suppress warnings, API exemptions might apply, or the request may fall outside observed checks.

### 9.6. Separating Admission Errors from Runtime Commands

~~~mermaid
flowchart TD
    Start["Pod fails to run / not created"]
    Exists{"Does Pod object exist?"}
    Admission["Inspect API error, owner Events<br/>PodSecurity vs RBAC vs webhook"]
    Running{"Pod scheduled and<br/>containers Running?"}
    Runtime["Inspect Pod Events, kubelet,<br/>image/volume/seccomp errors"]
    Ready{"Pod Ready and<br/>app responds properly?"}
    App["Inspect UID/GID, filesystem,<br/>logs, probes, dependencies"]
    Done["Verify security + SLOs<br/>and document change"]
    Start --> Exists
    Exists -->|"No"| Admission
    Exists -->|"Yes"| Running
    Running -->|"No"| Runtime
    Running -->|"Yes"| Ready
    Ready -->|"No"| App
    Ready -->|"Yes"| Done
~~~

If the Pod object does not exist, `kubectl logs` against that Pod name returns nothing—inspect the **API request error** or **owner controller Events**. This is the most common pitfall when turning on `enforce=restricted` over an existing Deployment.

## 10. Troubleshooting Table for Common PSS Violations

| Symptom | PSS Interpretation | Safe Remediation |
|---|---|---|
| `privileged != false` | Baseline/Restricted forbid privileged containers | Remove privileges, swap image/tool if possible; review genuine infra workloads separately. |
| `host namespaces` / `hostNetwork` blocked | Pod requests host network/PID/IPC | Use Pod network/Services; isolate node agents needing host access. |
| `hostPath volumes` forbidden | Pod attempts mounting node filesystem | Switch to PVC, `emptyDir`, ConfigMap/Secret, or permitted CSI. |
| `allowPrivilegeEscalation != false` | Restricted mandates `false` on Linux containers | Add `allowPrivilegeEscalation: false`; test setuid/app behavior. |
| `unrestricted capabilities` | Restricted mandates dropping `ALL` | Set `capabilities.drop: ["ALL"]`; add `NET_BIND_SERVICE` only if needed. |
| `runAsNonRoot != true` | Pod/container does not require non-root | Set `runAsNonRoot: true` and verify image runs without UID 0. |
| `runAsUser=0` | Restricted forbids declaring UID 0 | Fix image/user/volume permissions; never simply omit the field to hide default root. |
| Invalid `seccompProfile` | Restricted requires `RuntimeDefault` or `Localhost` | Set a valid profile; verify node/runtime support. |
| `seccompProfile.type: Unconfined` | Blocked by Baseline/Restricted | Switch to `RuntimeDefault`/`Localhost` after testing syscalls. |
| `hostPort` rejected | Host port contention or outside allowlist | Use Service/Ingress/Gateway with regular `containerPort`. |
| `procMount: Unmasked` | Violates Baseline | Keep default; review infrastructure exceptions separately. |
| Unsafe sysctl | PSS blocks unsafe sysctls per version | Move node-wide tuning to approved node ops; avoid Pod kernel overrides. |
| Invalid AppArmor/SELinux field | Security profile/label violates policy | Use supported types/profiles; test on matching OS nodes. |
| Windows `HostProcess` blocked | Host-level privilege violates Baseline/Restricted | Check Windows PSS version; isolate admin agent exceptions. |
| Init container violates while app complies | Policy checks all container slots | Standardize image/entrypoint/securityContext for init and sidecars. |
| Debug ephemeral container rejected | Debug containers remain subject to active rules | Use compliant debug images/contexts; never raise namespace privileges. |
| Old Pods Running yet rollout hits `FailedCreate` | `enforce` tightened while template stayed non-compliant | Check ReplicaSet Events, fix template, roll out with monitoring. |
| Pod passes PSA yet hits `Permission denied` | Filesystem UID/GID/volume issue, not admission | Inspect `id`, ownership, `fsGroup`, PVC/CSI backend, and mounts. |
| Pod passes PSA yet hits `Operation not permitted` on syscall | Seccomp/capabilities/runtime blocking app call | Gather logs, profile/denial evidence, redesign under least privilege. |
| Pod passes PSA yet hits `Read-only file system` | `readOnlyRootFilesystem` or RO volume | Provision scoped writable paths/mounts; do not alter PSS policy. |
| Namespace has `warn=restricted` yet shows no warnings | Non-matching request, client suppression, policy/exemption, version | Check labels, API responses, audit, and PSA setup per access rights. |
| PSA `enforce=restricted` yet non-compliant Pod still runs | Pre-existing Pod, exemptions, request scope, or other policy | Check Pod creation time, admission config, policy ownership; never assume from `Running` alone. |

### 10.1. Fix the Specific Field Instead of Weakening the Level

For example, if a Pod is rejected for missing capability drops:

~~~yaml
# Excerpt inside containers[].securityContext
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

This is a **narrow**, easy-to-review fix that leaves the entire namespace's policy intact. If an image genuinely demands a Restricted-forbidden capability, never bypass it by quietly omitting `drop: ["ALL"]`. Fix the app/sidecar design or classify it as an explicitly reviewed infrastructure exception.

### 10.2. Fix Volumes Properly

If an app currently mounts the host filesystem:

~~~yaml
# Anti-pattern
volumes:
  - name: app-data
    hostPath:
      path: /srv/application-data
~~~

For durable data, use a PVC managed by the storage team:

~~~yaml
volumes:
  - name: app-data
    persistentVolumeClaim:
      claimName: application-data
~~~

**A PVC does not automatically guarantee** access modes, permissions, data migration, or backups. Moving from `hostPath` to a PVC is a real **data migration** requiring copy consistency planning, backups, rollback, and UID/GID testing. Never change two lines of YAML and assume data moves automatically.

### 10.3. Fixing `privileged`/`hostNetwork` for HTTP Apps

A web app simply listens on port `8080` and receives traffic via a Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: sample-web
  namespace: workload-security-lab
spec:
  type: ClusterIP
  selector:
    app: sample-web
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
~~~

This **illustrative Service** is not applied in the completed lab. It shows how apps use standard Pod networking without enabling `hostNetwork: true` or `hostPort: 80` just to serve port 80 inside the cluster.

### 10.4. PVC File Permissions and Restricted Are Separate Layers

A Pod with `runAsUser: 10001` can pass PSA Restricted yet fail to write to a root-owned `0700` PVC. In that case:

- Align UID/GID/mode/ACLs for the app and storage driver.
- Use `fsGroup` where supported by the filesystem/CSI and app group access.
- For pre-existing data, run a backed-up migration workflow.
- Never re-enable root or `privileged: true` just because `chown` fails with `Operation not permitted`.

Note that NFS `root_squash` prevents even a root init container from **chowning** a share; work with the storage server owner rather than disabling `root_squash` indiscriminately.

### 10.5. Do Not Mistake an Admission Error for Proof of Runtime Exploitation

A manifest violating Restricted is a **configuration risk** to fix, not proof that a Pod exploited the kernel or compromised the host. Conversely, passing Restricted does not prove an image is vulnerability-free. Security reports should distinguish **policy violations**, **runtime denials**, **vulnerability findings**, and **confirmed incidents**.

## 11. Designing Policies by Workload Type

### 11.1. Classify Workloads Rather Than Applying One Rule Blindly

| Workload Category | Target Level | Decision Criteria |
|---|---|---|
| Stateless HTTP/API backend | **Restricted** | Non-root image, no host access, seccomp-compatible, clear writable paths. |
| Queue-consuming worker | **Restricted** | Graceful shutdown, proper `fsGroup`/volumes, no dangerous Linux capabilities. |
| Batch Job/CronJob | **Restricted** if feasible | Init image, task filesystem, API credentials, and scheduled Pod creation tested. |
| StatefulSet database | **Restricted** if image/operator supports | Data UID, PVC/CSI, `fsGroup`, replication, backups; never alter data permissions blindly. |
| Proxy/Ingress/Gateway dataplane | **Restricted or Baseline** per implementation | Port binding, capabilities, bind mounts, vendor docs, real conformance. |
| Service mesh sidecar | Matches Pod target level | Sidecars must comply too; check injection and image version. |
| Metrics-only monitoring agent | **Restricted** if no host access needed | Service/API metrics, RBAC, network reachability. |
| CNI/CSI/host-access node agent | **Governed exception**, may need Privileged | Vendor docs, `hostPath`/namespaces, RBAC, node pool, auditing. |
| Node-level interactive debug | **Time-boxed exception task** | RBAC impersonation/exec, approval, isolated environment, logging. |

Belonging to "databases" or "Ingress" does not automatically force Baseline or Privileged. Aim for the **least privilege under which the workload operates reliably**, verified against actual images, storage, and networking.

### 11.2. Namespaces Are the Administrative Boundary for PSA

An organization might structure namespaces like:

~~~text
namespace apps-prod
  enforce=restricted
  app deployments, workers, jobs

namespace apps-legacy
  enforce=baseline
  warn/audit=restricted
  tracked exception list with owners and expiration dates

namespace node-agents
  privileged policy tightly governed by platform
  reviewed daemonsets only, strict RBAC and namespace labels
~~~

This is a **reference governance model**, not a Kubernetes requirement that every cluster create these exact three namespaces. Setting `privileged` on the agent namespace increases attack surface; strictly govern who can create Pods, edit labels, or bind ServiceAccounts there.

### 11.3. Prevent App Teams from Lowering Levels Themselves

If a user can:

1. Create Pods in an app namespace;
2. Change the namespace's `pod-security.kubernetes.io/enforce` label from Restricted to Privileged;
3. Create a new Pod with `hostPath: /`;

then PSS enforcement is no longer trustworthy against that actor. Restrict **namespace metadata** writes to platform admins or controlled automation, and audit label changes.

Restricting `update namespaces` via RBAC may require supplemental admission/policy if multiple systems need to edit other Namespace fields. Standard RBAC does not filter by individual label key; never assume a simple RBAC rule lets users "edit other labels without touching PSA labels."

### 11.4. Exceptions Must Expire, Never Be Permanent Defaults

When a node agent genuinely needs capabilities beyond Restricted:

- Document the owner, business justification, and image version.
- Audit exactly which host accesses are required and trim excess privileges.
- Scope namespace/runtimeClass/user exemptions as narrowly as possible.
- Verify ServiceAccount RBAC, image provenance, Pod spec, and node pool exposure.
- Maintain auditing/logging and re-review exceptions after upgrades.
- Set a review or expiration date to retire the exception once software supports lower privileges.

**Never exempt all of `kube-system` or all ServiceAccounts** when only one workload needs host access. API-server exemptions bypass PSA checks entirely, requiring stronger defense in depth around them.

### 11.5. Pod Security Admission and Policy Engines Work Together

In multi-tenant clusters, PSA sets a **clear per-namespace baseline**, while supplemental policy engines can enforce:

- Image registry allowlists, digest pinning, and signatures/attestations.
- Mandatory resource requests/limits and `ResourceQuota`.
- Blocking `:latest` tags or requiring chart metadata annotations.
- Restricting allowed PVCs, StorageClasses, and CSI drivers.
- Constraints on hostnames, networking, egress, and Secret references.
- Scoped exceptions per namespace, ServiceAccount, or label with proper governance.

Design a **single clear policy architecture**: if both PSA and a webhook validate the same field differently, error messages become confusing and change reviews break down. Distinguish each layer when troubleshooting.

### 11.6. Policy Level Must Align with Threat Model

Key questions to answer:

1. Whose code runs in the workload? Does it accept user plugins, scripts, or untrusted payloads?
2. If a container is compromised, which API tokens, PVCs, Secrets, or network segments can the attacker reach?
3. Is host access genuinely needed, or can data/metrics come from an API?
4. Does it need egress to the Internet or cloud metadata endpoints?
5. Do nodes host workloads from multiple tenants?
6. Do compliance/auditing rules mandate non-root, seccomp, RO rootfs, or image signing beyond PSS?

A Restricted namespace where a ServiceAccount can read cluster-wide Secrets over unrestricted network egress **still poses severe risk** if exploited. PSS is one layer, not the complete authorization model.

## 12. Verifying PSS in CI/CD and Change Management

### 12.1. Go Beyond YAML Linting

Valid YAML syntax, valid API versions, and successful Helm rendering **do not prove** Pods pass the target namespace's PSS.

Pipelines should verify:

1. **Static lint:** YAML schema, standard resources, Pod `securityContext`, and all container slots.
2. **Render:** Helm/Kustomize/operator output, environment variables, and injection behavior.
3. **Policy check:** evaluate against the **target PSS level and version**.
4. **Staging server-side dry-run:** real API server, PSA labels, and active admission webhooks.
5. **Live test workload:** verify Pods actually start and run healthy against real images, runtimes, and CSI drivers.
6. **Rollout/failure tests:** Pod recreation, canary, HPA scaling, CronJob scheduling, and node failover in authorized environments.

Offline linters validate only a rule subset for their configured version; they cannot replace runtime compatibility or live admission testing.

### 12.2. Pre-Apply Manifest Validation Workflow

~~~bash
# Use the assigned staging kubeconfig/context.
kubectl config current-context
kubectl get namespace TEN_NAMESPACE --show-labels

# Test the Pod directly against the namespace's PSA enforce level.
kubectl apply --dry-run=server -f pod.yaml

# Preview changes within authorized scope.
kubectl diff -f pod.yaml
~~~

`kubectl diff` returns exit code 1 when changes exist; distinguish that from API errors. Server dry-run **does not** spin up a real Pod or verify image pulls, SELinux runtime behavior, or PVC file permissions. If a namespace lacks PSA labels and the API server sets cluster defaults, verify the active defaults before interpreting results.

For Deployments/DaemonSets/Jobs:

- Validate Pod templates using tools aligned with the target PSS version.
- If the API server accepts the Deployment while Pods are blocked, monitor **controller Events** and test real Pod creation in staging.
- Never deploy a chart to production just because `helm template` ran cleanly.
- Watch for templates involving sidecar injection or environment differences between staging and production.

### 12.3. Metrics and Monitoring Signals

| Signal Group | Data to Capture | Rationale |
|---|---|---|
| PSA violations by mode | Warn/audit/enforce counts and policy versions | Track progress toward Restricted and catch regressions. |
| Pod admission failures | API audit/errors, ReplicaSet `FailedCreate`, Job failures | Ensure blocked workloads aren't overlooked before Pod creation. |
| Workload availability | Desired/Ready/Available replicas, SLOs, 5xx | Detect whether rejected Pods are starving capacity. |
| Runtime security denials | Seccomp/AppArmor/SELinux denials, container exits | Confirm Pods passing PSS actually function at runtime. |
| Image/volume failures | `ImagePullBackOff`, `FailedMount`, `Permission denied` | Separate operational issues from admission policy blocks. |
| Namespace label drift | Who changed `enforce`/`warn`/`audit` and when | Prevent unauthorized policy downgrades. |
| Exception inventory | Namespace/identity/owner/reason/version/review date | Prevent exceptions from living indefinitely. |

You do not need new monitoring tools solely for the lab; these belong in platform-managed production observability systems.

### 12.4. Before-and-After Checklist for Raising to Restricted

| Check | Before Change | After Change | Gate |
|---|---|---|---|
| Pod templates violating Restricted | Yes/No and root causes | None remaining in upgraded scope | Zero unapproved violations. |
| Pod creation in staging | Server dry-run results | Pods created cleanly | Zero `violates PodSecurity` errors. |
| Init/sidecar compatibility | Images, UIDs, capabilities | Verified | No crashes from tightened privileges. |
| PVC/data permissions | Owner/mode/ACLs, CSI driver | Read/write/restore work | Zero data loss. |
| Rollout / HPA scale-out | Desired vs. Ready | Recovers cleanly when spawning new Pods | SLOs met. |
| Job/CronJob | Job Pods admitted | Jobs complete cleanly | Next scheduled runs succeed. |
| Namespace labels/version | Baseline/Warn | Restricted with pinned version | GitOps owner and audit accurate. |
| Security posture | Pre-hardening | No new privileges added as workarounds | RBAC/host access not widened. |

**Never sign off on a migration solely because existing Pods stayed Running.** One of the most critical checks is **recreating Pods from controllers** in a test environment, because `enforce` governs new requests.

### 12.5. Cascading Failure Example

Suppose an API uses Deployment `replicas=3` with HPA:

~~~mermaid
flowchart LR
    Policy["Raise enforce to Restricted"]
    Old["3 old Pods stay Running"]
    Scale["HPA scales 3 -> 6"]
    RS["ReplicaSet creates 3 new Pods"]
    Deny["PSA rejects if template violates"]
    SLO["No new backends;<br/>latency/errors spike"]
    Policy --> Old
    Old --> Scale --> RS --> Deny --> SLO
~~~

HPA may continue requesting more replicas even as Pod admission fails. Raising `maxReplicas` will not help because **every new Pod uses the same non-compliant template**. Fix the `securityContext`/image or act via incident/change control.

### 12.6. Minimum Evidence for a Policy Change

In the change ticket, record:

~~~text
Namespace + owner + Kubernetes server version:
PSS level, enforce/audit/warn, and version labels:
Workload controller and manifest revision/image digest:
Pre-change violations list:
Server dry-run + staging Pod creation results:
Runtime tests: UID/GID, fs permissions, seccomp, readiness:
Rollout/Job/HPA regression tests:
Exception requests and approvals:
Rollback path + on-call contact:
Post-deployment SLO/availability:
~~~

Never attach Secret values, API tokens, or raw audit logs containing sensitive payloads. Store request IDs, check statuses, and links to access-controlled internal systems.

## 13. Checklist for Safely Applying All Three PSS Levels

### 13.1. Before Choosing a Level

- [ ] Identify namespace, owner, and workload security requirements.
- [ ] Classify as normal application workload vs. node/cluster infrastructure.
- [ ] Never treat Privileged as a default just because it lets every Pod start.
- [ ] Prefer Restricted for app workloads wherever images and drivers support it.
- [ ] Treat Baseline as a planned transitional step, not full security certification.
- [ ] Know the PSS version matching your Kubernetes server minor version and namespace policy.
- [ ] Verify whether PSA is enabled, which exemptions apply, and whether supplemental policy engines run.

### 13.2. When Writing Pod Manifests

- [ ] Avoid `privileged: true`, `hostNetwork`, `hostPID`, and `hostIPC` for Baseline/Restricted Pods.
- [ ] Avoid `hostPath` under Baseline/Restricted; pick suitable volume types.
- [ ] Ensure containers do not add disallowed Linux capabilities.
- [ ] For Restricted Linux, set `capabilities.drop: ["ALL"]` on all applicable containers.
- [ ] For Restricted Linux, set `allowPrivilegeEscalation: false` on every container.
- [ ] Set valid `runAsNonRoot: true` at Pod/container level; never leave containers with `runAsUser: 0`.
- [ ] Set valid `RuntimeDefault` or `Localhost` `seccompProfile` for Restricted Linux.
- [ ] Avoid AppArmor `Unconfined`, unsafe sysctls, or disallowed `procMount` per PSS version.
- [ ] Evaluate `readOnlyRootFilesystem: true` separately for app compatibility; recognize it as supplemental hardening.
- [ ] Mount ServiceAccount tokens only when Pods genuinely need the Kubernetes API and RBAC allows it.
- [ ] Verify every init, sidecar, and ephemeral container—not just the first container.
- [ ] Configure resource requests/limits, namespace quotas, and NetworkPolicy per supplemental policies.

### 13.3. When Configuring Namespaces

- [ ] Understand the differences among `enforce`, `warn`, and `audit`.
- [ ] Choose appropriate `enforce-version`/`warn-version`/`audit-version` and plan reviews across cluster upgrades.
- [ ] Enable `warn`/`audit` to survey workloads before enabling Restricted `enforce` on active namespaces.
- [ ] Check whether the namespace holds other teams' resources; if so, never modify its labels unilaterally.
- [ ] Restrict lowering namespace PSS levels solely to authorized admins/automation.
- [ ] Ensure exemptions have clear owners, rationales, and minimal scopes.
- [ ] Never create ClusterRoleBindings or privileged namespaces just to bypass a single Pod config error.

### 13.4. When Verifying Rollouts

- [ ] Run server dry-runs on staging API servers with matching target namespace labels.
- [ ] Inspect rendered controller Pod templates and post-injection sidecars.
- [ ] Test **creating new Pods**, rather than trusting old Running Pods.
- [ ] Inspect ReplicaSet/Job/CronJob Events for `FailedCreate`.
- [ ] Verify new Pods run non-root at runtime with valid volume permissions and writable paths.
- [ ] Confirm seccomp and dropped capabilities do not break startup or health checks.
- [ ] Verify rollouts and HPA scale-outs maintain Ready replicas and SLOs.
- [ ] Keep a security-approved rollback or exception plan ready in case of incidents.

### 13.5. Long-Term Operations

- [ ] Monitor changes to namespace PSA labels and cluster admission configs.
- [ ] Audit policy violations and rejected Pod creations.
- [ ] Review image and Helm chart upgrades for changes to `securityContext` or volumes.
- [ ] Test infrequent CronJobs and Operators after policy upgrades.
- [ ] Avoid granting host/privileged rights for debugging when lower-privilege tools exist.
- [ ] Pair PSS with RBAC, NetworkPolicy, image provenance, Secret management, and runtime monitoring.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "PSS is a continuous controller that kills non-compliant Pods." | PSS is a standard; PSA checks eligible requests at admission. |
| "Enabling `enforce=restricted` automatically evicts old non-compliant Pods." | Existing Pods are not evicted solely from a label change; new Pods on rollout/scale-out can be blocked. |
| "Only Baseline and Restricted are PSS standards." | PSS defines **three levels**, including Privileged (no PSS restrictions). |
| "Privileged PSS means containers run privileged." | The policy imposes no PSS restrictions, yet containers only run privileged if their spec/runtime and other layers allow it. |
| "Baseline forbids running as root." | Baseline blocks dangerous privilege escalations without mandating non-root. |
| "Restricted is just Baseline plus `runAsNonRoot`." | Restricted also adds seccomp, privilege escalation, capability, and volume restrictions. |
| "`readOnlyRootFilesystem: true` is mandatory for Restricted." | No; it is supplemental hardening. |
| "Restricted requires images to be scanned and signed." | No; that requires separate supply-chain policies. |
| "Setting `runAsUser: 10001` alone satisfies Restricted." | You also need `runAsNonRoot`, seccomp, no privilege escalation, `drop ALL`, and other rules. |
| "`runAsNonRoot: true` guarantees the app runs cleanly." | The image, entrypoint, or PVCs may still fail; test at runtime. |
| "Dropping ALL capabilities means you can't use Service port 80." | App Pods can listen on 8080 while Services expose 80 without low-port binding. |
| "Having the main app container comply with Restricted is enough." | Init, sidecar, and ephemeral containers must also satisfy applicable rules. |
| "Pods using `emptyDir` fail Restricted." | `emptyDir` is explicitly permitted under Restricted. |
| "PVCs are allowed, so `hostPath` is also allowed." | PVCs and `hostPath` differ; `hostPath` is forbidden under Baseline and Restricted. |
| "Baseline permits `seccomp: Unconfined` because seccomp isn't required." | Baseline forbids **explicitly setting `Unconfined`**, even when omitting seccomp is allowed. |
| "Restricted rules on Windows match Linux identically." | Several controls depend on `spec.os.name` and PSS version. |
| "`warn=restricted` rejects Pods." | `warn` emits warnings; only `enforce` blocks. |
| "`audit=restricted` prints warnings in `kubectl`." | `audit` annotates audit events; `warn` sends client warnings. |
| "`enforce=baseline` with `warn=restricted` is contradictory." | It is a valid pattern to block Baseline hazards while measuring readiness for Restricted. |
| "`latest` guarantees unchanged behavior across upgrades." | `latest` tracks the API server's newest policy version; pinning stabilizes behavior. |
| "`kubectl apply --dry-run=client` verifies PSA." | Client dry-run skips server admission; use server dry-run and real tests. |
| "Deployment `apply` succeeding means all Pods pass PSS." | Controller Pod creation can still fail PSA and emit `FailedCreate` Events. |
| "A namespace with `enforce=restricted` guarantees PSA checks every Pod." | Check exemptions, controller/API behavior, and permissions to edit labels. |
| "PSA is identical to the deprecated PSP." | PSA enforces PSS levels without all of PSP's custom/mutating features. |
| "A Restricted Pod cannot leak Secrets or make outbound connections." | RBAC, Secret scoping, NetworkPolicy, and app controls remain essential. |
| "If an admitted Pod fails a syscall, you must weaken the policy." | Check seccomp/runtime compatibility, analyze the exact syscall, and design with least privilege. |
| "A `cluster-admin` ServiceAccount doesn't matter if the Pod is Restricted." | Overly broad API credentials remain a severe risk even in non-root processes. |
| "Debugging nodes requires mounting `hostPath: /` into an app Pod." | Node debugging is a separate privileged workflow with dedicated ownership, approval, and isolation. |
| "No warnings means the Pod meets Restricted." | Clients may suppress warnings, exemptions or other policies may apply, or the request wasn't checked as assumed. |
| "A Pod violating Restricted proves a security breach occurred." | A policy violation is a configuration finding, not proof of runtime exploitation. |

## 15. Self-Check Questions

1. What are the three Pod Security Standards levels, and why does Privileged exist?
2. How is a Pod with `privileged: true` handled in an `enforce=baseline` namespace when PSA is active?
3. What is the fundamental difference between PSS and PSA?
4. Why are `runAsNonRoot: true` and `allowPrivilegeEscalation: false` distinct controls?
5. Can a Pod running as UID 0 without `hostPath`, `hostNetwork`, or `privileged` pass Baseline? Can it pass Restricted?
6. Why does Restricted require dropping `ALL` Linux capabilities, and what is the `NET_BIND_SERVICE` exception for?
7. Does an API listening on port 8080 need `NET_BIND_SERVICE` just because a Service exposes port 80?
8. How do Baseline and Restricted differ regarding `seccompProfile`?
9. Why can an `initContainer` with `privileged: true` cause an entire Pod to fail Baseline even when the app container is non-privileged?
10. How does `hostPath` differ in security risk from `emptyDir` and PVCs?
11. Is `readOnlyRootFilesystem: true` required by Restricted? Why is it still worth considering?
12. How should Pod-level vs. container-level `securityContext` fields be divided?
13. For Windows Pods, why can't all Linux-only rules be applied verbatim?
14. How do `enforce`, `audit`, and `warn` behave differently?
15. Can an `enforce=baseline, warn=restricted` namespace admit a root Pod while emitting warnings?
16. Why consider pinning `enforce-version` in production instead of always using `latest`?
17. Why does `kubectl apply --dry-run=client` fail to verify actual PSA behavior?
18. A Deployment applied cleanly, yet no new Pods appear. Which Events and statuses should you check?
19. When raising `enforce` to Restricted, are pre-existing running Pods automatically evicted?
20. An HPA raises desired replicas, yet new Pods hit `FailedCreate` due to PSA. Why won't increasing `maxReplicas` help?
21. A Restricted Pod runs non-root yet cannot write to a PVC. Where might the issue lie?
22. Can `warn` display client warnings even when `enforce` permits the request? Give an example.
23. Why can flipping every namespace to `enforce=restricted` in one step break infrequent CronJobs?
24. When a workload genuinely requires host filesystem access, why isolate its namespace and review an exception rather than lowering an entire app namespace's level?
25. In what cases can API-server PSA exemptions make reading namespace labels insufficient to know whether Pods were checked?
26. If a Pod passes PSS yet its ServiceAccount can read all Secrets without egress policies, what risks remain?
27. Why can a supplemental policy engine reject a Pod even when PSS Restricted accepts it?
28. When migrating an app from `hostPath` to a PVC, what data and permission checks are required?
29. How does an RBAC `Forbidden` error differ from a `violates PodSecurity` error?
30. Outline an inventory → warn/audit → remediate → canary → enforce → monitoring rollout plan for production APIs with strict SLOs.

## 16. References and Version Limitations

Official Kubernetes resources to verify specifics for your cluster version:

1. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, and Restricted levels and allowed fields per version.
2. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): built-in controller, namespace labels, enforce/audit/warn, and policy versioning.
3. [Kubernetes — Enforce Pod Security Standards with Namespace Labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/): guide to labeling and testing namespaces.
4. [Kubernetes — Apply Pod Security Standards at the Cluster Level](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/): cluster-level PSA defaults and exemptions.
5. [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): user/group, capabilities, privilege escalation, seccomp, and filesystems.
6. [Kubernetes — Seccomp Tutorial](https://kubernetes.io/docs/tutorials/security/seccomp/): `RuntimeDefault`/`Localhost` profiles, behavior, and safe testing.
7. [Kubernetes — Pod Security Admission Exemptions](https://kubernetes.io/docs/concepts/security/pod-security-admission/#exemptions): namespace/runtimeClass/user exemptions.
8. [Kubernetes — Pod Security Standards and Admission migration](https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/): migrating off PSP and policy change considerations.
9. [Kubernetes — Pod Security Standards reference source](https://github.com/kubernetes/website/blob/main/content/en/docs/concepts/security/pod-security-standards.md): upstream maintained specification text.
10. [Kubernetes — RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): least privilege for APIs and ServiceAccounts.
11. [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): complementary traffic controls where CNI supports them.
12. [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): evidence of requests, admission, and actors.

**Scope:** examples focus on **Linux workloads** and the `pod-security.kubernetes.io/*` Pod Security Admission API. Certain checks (Windows HostProcess, Linux seccomp/AppArmor/SELinux/`procMount`/sysctls), defaults, and exemptions depend on Kubernetes minor version, node OS, container runtime, and admission configuration. If your organization uses OpenShift SCC or another admission engine, verify the **actual enforcement mechanism** rather than assuming PSA label rules apply universally.

**Key Takeaways:** **Privileged** imposes no PSS restrictions, **Baseline** blocks many common privilege escalations, and **Restricted** adds non-root, no privilege escalation, seccomp, and dropped capabilities. **PSS defines the standards; PSA enforces them through namespace labels**: `enforce` rejects, `warn` notifies, and `audit` records. Never enable Restricted for production workloads solely because existing Pods stay Running: measure violations, remediate images/PodSpecs/volumes, test **post-rollout Pod creation**, verify SLOs, and protect namespace security boundaries.
