# Pod Security Admission with enforce, audit, and warn Modes

A development team wants to reduce the risk of containers taking control of a node. They plan to apply the **restricted** level of **Pod Security Standards (PSS)** to the production namespace. However, the namespace already has a Deployment using an older image that runs as root and a DaemonSet mounting `hostPath`. If they switch directly to `restricted` without checking, the controller may create the Deployment object but **fail to create new Pods** because admission rejects them. Labeling the namespace also **does not automatically delete running Pods**.

Kubernetes provides **Pod Security Admission (PSA)** to evaluate Pods and related workload templates against standard security levels. PSA has **three independent modes**: **enforce** rejects non-compliant Pods; **audit** records violations in audit events; and **warn** returns a warning to the user or tool sending the request. This allows the platform team to **observe first, remediate workloads, and only then raise enforcement**, reducing the risk of disruption.

This lesson belongs to the **Workload Security** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. The topic connects Pods, Deployment/DaemonSet/Job, scheduling, Service, networking, volumes, RBAC, and autoscaling—aiming toward deploying, updating, monitoring, and troubleshooting according to **desired state** and safe operations.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the role of PSA in the Kubernetes API request flow and its limitations.
- Distinguish the three PSS levels: **privileged**, **baseline**, and **restricted**; and avoid confusing the `privileged` PSS level with the container field **privileged: true**.
- Distinguish **enforce**, **audit**, and **warn** in terms of outcomes, observability signals, and blocking behavior.
- Configure the six namespace labels consisting of the three modes and three **-version** labels.
- Understand why **enforce=baseline**, **audit=restricted**, and **warn=restricted** are used when preparing to raise security levels.
- Distinguish behavior for new Pods, existing Pods, and Deployments/Jobs/DaemonSets containing a Pod template.
- Write a **restricted-compliant Pod manifest on Linux** using `securityContext`, capabilities, and seccomp.
- Know that PSA **does not mutate/default** missing Pod fields.
- Distinguish PSA errors from **RBAC Forbidden**, ResourceQuota, image policy, NetworkPolicy, and scheduler/kubelet errors.
- Plan a rollout following the order **warn/audit before enforce** with rollback and observability.
- Practice **server-side dry-run** with Pods that do not meet baseline or restricted **without actually creating a privileged Pod**.
- Understand API server-level **namespace/user/RuntimeClass exemptions** and the risks of using them.
- Apply a Pod security verification checklist when CI/CD, GitOps, or controllers create workloads.

## 2. Where Pod Security Admission Fits in an API Request

~~~mermaid
flowchart TD
    C["kubectl / GitOps / controller"] --> A["API Server: Authentication"]
    A --> Z{"Authorization / RBAC"}
    Z -->|Not allowed| D["403 Forbidden by RBAC"]
    Z -->|Allowed| M["Admission chain"]
    M --> P{"Pod Security Admission"}
    P -->|Enforce violation| E["Reject Pod"]
    P -->|Warn violation| W["Return Warning header"]
    P -->|Audit violation| U["Add audit annotation"]
    W --> V["Other admission / validation checks"]
    U --> V
    P -->|Enforce pass| V
    V --> S["API object and controllers"]
~~~

This diagram is a **conceptual model** and does not depict the exact ordering of all admission plugins. **Warn/audit does not guarantee a request will be accepted**, because enforce or another policy can still reject it.

| Layer | Question | Signal |
| --- | --- | --- |
| Authentication | Who sent the request? | 401 when credentials are invalid |
| Authorization/RBAC | Is the identity allowed to create Pods in the namespace? | 403 missing `create pods` |
| Pod Security Admission | Does the Pod comply with the applied PSS? | Enforce rejects a Pod running as root |
| Other Admission | Does it violate quota, image/signature, or org policies? | Validation/admission errors |
| Scheduler | Is there a node matching requests, taints, and PVC topology? | FailedScheduling |
| Kubelet/CNI/CSI | Can the node run the container and mount volumes? | ImagePullBackOff, FailedMount |
| Application | Does the process run properly and pass probes? | CrashLoopBackOff, NotReady |

**PSA validates a Pod's security configuration; it does not scan images for CVEs, create NetworkPolicies, grant RBAC, or control CPU usage.**

### 2.1. Admission Is Different from Runtime

A Pod with sufficient `requests.cpu`/`memory` can still be blocked by PSA if it lacks an appropriate `securityContext`. A restricted-compliant Pod can still stay `Pending` due to insufficient nodes, unbound PVCs, or an unpullable image. Never use a signal from one layer to conclude the root cause in another layer.

### 2.2. PSA Is an API Server Admission Plugin

PSA operates when the API server has the **PodSecurity admission plugin** enabled with appropriate configuration and namespace labels. No extra sidecar agent is needed in every Pod. However, self-managed and managed clusters may have different defaults, exemptions, and admission plugins; always verify the actual configuration instead of assuming from the Kubernetes version.

## 3. Pod Security Standards: Three Levels

**Pod Security Standards (PSS)** are predefined sets of constraints defined by Kubernetes and used by PSA.

| Level | Goal | Characteristics |
| --- | --- | --- |
| **privileged** | No PSS restrictions | Most permissive level; requires governance via other layers |
| **baseline** | Block common privilege escalation paths | Restricts privileged containers, host namespaces, `hostPath`, host ports, and certain sensitive settings |
| **restricted** | Stricter hardening, building on baseline | Adds requirements for non-root, seccomp, capabilities, privilege escalation, and volume type restrictions by OS/version |

### 3.1. The privileged Profile Does Not Automatically Create Privileged Containers

The label:

~~~yaml
pod-security.kubernetes.io/enforce: privileged
~~~

is **the PSS level that imposes no additional checks**. It does not rewrite a Pod to `securityContext.privileged: true`, does not grant `hostPath`, does not bypass RBAC, and does not bypass other admission policies. Do not choose `privileged` just to dodge an error without assessing workload risk.

### 3.2. Baseline

Baseline aims to restrict practices that easily lead to node compromise:

- **privileged: true** containers.
- **hostNetwork**, **hostPID**, **hostIPC**.
- **hostPath** volume usage.
- Host ports disallowed by the policy.
- Certain dangerous Linux capabilities.
- Unsafe values for AppArmor, SELinux, seccomp, `procMount`, and sysctls according to the standard version.

Baseline **does not require every application to run as non-root**, so a minimal Pod can pass baseline while still triggering restricted warnings.

### 3.3. Restricted

Restricted adds notable requirements for Linux Pods:

- **runAsNonRoot: true** at the appropriate Pod/container scope.
- **runAsUser**, if declared, must not equal **0**.
- **allowPrivilegeEscalation: false** for Linux containers.
- **capabilities.drop: ["ALL"]**; only a few additional capabilities are permitted by the standard, typically **NET_BIND_SERVICE**.
- **seccompProfile.type** set to **RuntimeDefault** or **Localhost**, not **Unconfined**.
- Restricts allowed volume types, such as **configMap**, **secret**, **emptyDir**, **persistentVolumeClaim**, **projected**, **downwardAPI**, **csi**, and other supported standard types.
- All baseline restrictions remain in effect.

**Rules vary by Kubernetes minor version and container OS.** Linux fields do not apply identically to Windows Pods. Check the PSS specification for your cluster version before writing cross-platform policies.

### 3.4. Good Hardening Is Not Always a Mandatory Restricted Requirement

The following practices are often useful, but **are not mandatory requirements of PSS restricted**:

- **readOnlyRootFilesystem: true**.
- **automountServiceAccountToken: false** when the workload does not need the Kubernetes API.
- Image scanning/signing and registry allowlists.
- NetworkPolicy/mTLS.
- CPU/memory requests/limits and liveness/readiness probes.

You must distinguish these control layers so you do not misreport the cause when a Pod is rejected.

## 4. Enforce, Audit, and Warn

PSA allows **each mode to use a different PSS level**.

| Mode | If configuration violates policy | Observability | Role |
| --- | --- | --- | --- |
| **enforce** | Blocks Pod create/update requests within enforcement scope | API client or controller receives an error | Prevents new violations |
| **audit** | Does not reject solely because of audit mode | Violations are marked in audit events when logging is configured | Aggregates compliance posture |
| **warn** | Does not reject solely because of warn mode | Client receives a warning (if it displays Warning headers) | Helps deployers fix issues early |

### 4.1. enforce: Mandatory Barrier

~~~yaml
pod-security.kubernetes.io/enforce: restricted
~~~

A Pod that fails `restricted` can be rejected at admission when created or when making policy-checked updates. A controller cannot fix this error merely by waiting for a new node.

**Enforce does not scan and delete all running Pods.** The policy applies to relevant API requests and does not replace workload migration/rollout workflows.

### 4.2. audit: Recording via the Audit Pipeline

~~~yaml
pod-security.kubernetes.io/audit: restricted
~~~

PSA can attach violation annotations in **audit events**. Kubernetes audit logs are a separate system from **Kubernetes Event objects** shown by `kubectl get events`. Viewing audit logs depends on the audit policy/sink and the permissions of the security/platform team.

Audit mode **does not block Pods**; a Pod can pass `enforce=baseline` and still be audited under `restricted` as non-compliant.

### 4.3. warn: Request-Time Warnings

~~~yaml
pod-security.kubernetes.io/warn: restricted
~~~

Clients may display output similar to:

~~~text
Warning: would violate PodSecurity "restricted:latest":
allowPrivilegeEscalation != false, unrestricted capabilities,
runAsNonRoot != true, seccompProfile
~~~

This is an illustrative example, not real log output. Exact wording varies by version and violating fields. **A warning does not mean the request failed**; distinguish receiving a warning from enforce/validation rejection.

### 4.4. Using Multiple Modes Simultaneously

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/warn: restricted
~~~

Effect:

1. Pods must meet **baseline** to pass `enforce`.
2. Workloads not yet meeting **restricted** can emit warnings.
3. The audit pipeline can record `restricted` violations.
4. The platform team inventories and fixes workloads before raising `enforce`.

**Enforce, audit, and warn are actions; privileged, baseline, and restricted are criteria sets.** These are two distinct configuration axes.

## 5. Six Namespace Labels Used for PSA

Namespace labels follow the format:

~~~text
pod-security.kubernetes.io/<mode>
pod-security.kubernetes.io/<mode>-version
~~~

Example:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop-staging
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

| Label | Function |
| --- | --- |
| **pod-security.kubernetes.io/enforce** | Enforced PSS level |
| **pod-security.kubernetes.io/enforce-version** | PSS version for `enforce` |
| **pod-security.kubernetes.io/audit** | Audited PSS level |
| **pod-security.kubernetes.io/audit-version** | PSS version for `audit` |
| **pod-security.kubernetes.io/warn** | Warned PSS level |
| **pod-security.kubernetes.io/warn-version** | PSS version for `warn` |

### 5.1. latest vs. Pinned Versions

- **latest** uses the newest PSS specification supported by the current API server. Upgrading Kubernetes minor versions can change the criteria.
- **v1.N** in documentation represents an actual minor version, such as **v1.30**, and must not be copied literally as `v1.N`.
- For production, consider **pinning a tested version** and upgrading intentionally after verifying compatibility.
- You can use newer `warn`/`audit` versions to prepare for migration while keeping `enforce` on a supported version if approved by the platform team.

### 5.2. Namespace Labels Differ from Pod Annotations

A hypothetical annotation:

~~~yaml
metadata:
  annotations:
    example.com/psa-exception: "true"
~~~

**does not create a PSA exemption**. PSA exemptions live in the API server admission plugin configuration; they cannot be enabled via arbitrary annotations declared on a Pod.

### 5.3. Checking Before Modifying a Namespace

~~~bash
kubectl get namespace shop-staging --show-labels
kubectl get namespace shop-staging -o yaml
kubectl auth can-i patch namespaces
~~~

**`patch namespaces` is a sensitive permission** because it can change enforcement for many workloads. If you are not granted it, ask the platform team to update it through the source of truth—do not request `cluster-admin` just to complete an exercise.

### 5.4. A Namespace Without Labels Does Not Prove PSA Is Off

When a namespace has no PSA labels, the API server may apply **defaults** configured by administrators. The cluster may also have exemptions or other admission policies. Do not assume **no labels = all Pods allowed**. To know what actually applies, check platform policy or run server-side admission checks in an authorized lab namespace.

## 6. Key securityContext Fields for Restricted

PSA does not provide a single umbrella field like `securityLevel: restricted` on a Pod. Instead, the `PodSpec` must include fields conforming to **Pod Security Standards**.

### 6.1. runAsNonRoot and runAsUser

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
~~~

- **runAsNonRoot: true** requires the container not to run as UID 0 via the runtime/kubelet check.
- **runAsUser: 10001** specifies a concrete non-root UID on Linux.
- Restricted requires explicitly expressing non-root intent and not setting UID 0; setting **runAsUser: 10001** makes it explicit, though `10001` **is not a mandatory PSS value**.
- For images with an unspecified UID or startup scripts requiring root, a Pod may pass API validation yet fail container startup when the runtime verifies user or filesystem permissions.

**PSA admission only inspects the Pod spec**; it does not guarantee the image actually runs successfully under that UID. Always test the image, writable directories, and UID/GID at runtime.

### 6.2. Pod Scope vs. Container Scope

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

Some fields can sit in **Pod `securityContext`** and are inherited by containers unless overridden. Other fields (such as **allowPrivilegeEscalation** and **capabilities**) live in **container `securityContext`**.

If a Pod has multiple containers, **all relevant containers** must be evaluated, including init containers and ephemeral containers per policy/version. One weak sidecar can cause the entire Pod to be rejected even if the main container is hardened.

**Do not place `allowPrivilegeEscalation` at Pod-level `securityContext` and assume policy passes**; fields must follow the proper schema.

### 6.3. allowPrivilegeEscalation: false

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
~~~

This field restricts privilege escalation paths during Linux process execution, tied to the **no_new_privs** mechanism. It is a key part of `restricted`.

**It does not mean** the container cannot be exploited through the application or kernel; it is simply one defense layer. It also interacts with privileged containers or `CAP_SYS_ADMIN` at runtime, though `restricted` prohibits using those privileged settings to legitimize a workload.

### 6.4. Linux Capabilities

Compliant container example:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
~~~

Dangerous example:

~~~yaml
securityContext:
  capabilities:
    add:
      - SYS_ADMIN
~~~

Restricted requires **drop ALL** and only allows adding back a very small set per PSS/version (typically **NET_BIND_SERVICE**). **SYS_ADMIN** does not comply with `restricted` and is generally a high-risk capability.

A Java application listening on port **8080** typically needs no added Linux capabilities. In environments requiring binding a privileged port, prefer changing the port/Service mapping or using a PSS-permitted capability after security review rather than making the entire container privileged.

### 6.5. seccompProfile

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

**RuntimeDefault** instructs the runtime to use its default seccomp profile. A **Localhost** configuration may be allowed when the profile is provisioned by the platform, though it requires node-specific management and testing.

~~~yaml
securityContext:
  seccompProfile:
    type: Unconfined
~~~

is generally disallowed by `restricted`. A Pod that omits seccomp can also be rejected by `restricted` depending on the applied PSS version, even if kubelet has its own default seccomp setting. **PSA does not automatically inject `seccompProfile` into `PodSpec`.**

### 6.6. Host Namespaces

These fields grant broad access to the node's namespaces:

~~~yaml
spec:
  hostNetwork: true
  hostPID: true
  hostIPC: true
~~~

Baseline/restricted do not allow enabling these fields under current rules. For a normal Java HTTP application, use a **Service** and CNI networking; `hostNetwork` and `hostPID` are unnecessary.

**A DaemonSet does not inherently require `hostNetwork`.** However, certain system DaemonSets—such as network plugins or security agents—genuinely need sensitive privileges and must be platform-managed with dedicated policy namespaces or exemptions.

### 6.7. hostPath and Volume Types

A `hostPath` volume:

~~~yaml
volumes:
  - name: host-root
    hostPath:
      path: /
~~~

is a high-risk example: it can expose the node's filesystem inside the container. **Do not execute** this sample in a lab. Baseline and restricted constrain `hostPath` per the standard.

Common volume types permitted by `restricted` in appropriate versions include **configMap, secret, emptyDir, persistentVolumeClaim, projected, downwardAPI, csi**, and other listed policy-approved sources. Allowing **PVC** does not mean a Pod automatically has rights to mount any PV, or that Secret data stays safe if someone has `exec` access into the container.

### 6.8. readOnlyRootFilesystem and fsGroup

~~~yaml
spec:
  securityContext:
    fsGroup: 20001
  containers:
    - name: app
      securityContext:
        readOnlyRootFilesystem: true
~~~

These are **useful hardening/permission settings**, but **readOnlyRootFilesystem** and a specific **fsGroup** value are not mandatory requirements of `restricted`.

For Java images, a read-only root filesystem may require mounting an **emptyDir** for writable temp directories while appropriately sizing memory/disk usage for temp space. Never work around this by mounting **hostPath** into a `restricted` namespace.

## 7. Restricted-Compliant Pod Manifest for Linux

Example test Pod using BusyBox that does not need the Kubernetes API, creates no Service/LoadBalancer, and uses no persistent storage:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-safe
  namespace: psa-lab
  labels:
    app.kubernetes.io/name: psa-safe
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "Restricted-compatible lab Pod started"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        privileged: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

### 7.1. Fields That Satisfy Restricted

| Field | Value | Meaning |
| --- | --- | --- |
| **runAsNonRoot** | true | Prevents root UID under Pod security policy |
| **runAsUser** | 10001 | Explicitly sets a non-zero Linux UID |
| **seccompProfile.type** | RuntimeDefault | Uses the runtime's default seccomp profile |
| **allowPrivilegeEscalation** | false | Prevents processes from gaining privileges via runtime mechanisms |
| **capabilities.drop** | ALL | Drops default Linux capabilities |
| **privileged** | false | Container does not request privileged mode |
| **hostNetwork/hostPID/hostIPC** | Omitted/false | Does not share host namespaces |
| **hostPath** | None | Does not expose the host filesystem |

### 7.2. Additional Hardening Fields That Are Not PSS Requirements

- **automountServiceAccountToken: false** limits automatic token mounting because the Pod does not call the API.
- **readOnlyRootFilesystem: true** prevents writes to the image filesystem.
- **requests/limits** assist the scheduler and runtime, not PSA `restricted` conditions.
- **kubernetes.io/os: linux** keeps the example scoped to the tested platform and avoids assuming it applies automatically to Windows.

**This sample does not prove the image was scanned, uses an immutable safe tag, or satisfies every organizational admission policy.** Production workloads should pin image digests, use approved image sources, define probes, and undergo separate resource/security review.

### 7.3. Multi-Container Pod Pattern

If adding an init container or sidecar:

~~~yaml
initContainers:
  - name: init
    image: busybox:1.36
    command: ["sh", "-c", "echo init"]
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
containers:
  - name: app
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop: ["ALL"]
~~~

Both can inherit `runAsNonRoot`/`seccomp` from Pod scope, but each container still needs its own container-scoped fields. If an `initContainer` omits **allowPrivilegeEscalation: false** or **drop ALL**, `restricted` can reject the **entire Pod**.

This YAML snippet only illustrates **Pod.spec** fields; it is not a complete Pod manifest to apply. When using ephemeral debug containers, check separate policies and API paths—do not assume you can spawn a privileged debug container inside a `restricted` namespace.

## 8. Deployments, Jobs, and Controllers: When Does Enforce Take Effect?

This is a major source of confusion: **enforce** primarily targets **actual Pods** being created/updated; it does not mean every **Deployment/Job** resource with a bad template is immediately rejected by the API server on creation.

~~~mermaid
sequenceDiagram
    participant U as CI/CD or kubectl
    participant API as API Server
    participant CTRL as Deployment controller
    participant PSA as Pod Security Admission
    participant K as Kubelet
    U->>API: Create Deployment with invalid Pod template
    API-->>U: May accept Deployment (warn/audit template)
    CTRL->>API: Create ReplicaSet and Pod
    API->>PSA: Evaluate Pod against enforce
    PSA-->>CTRL: Reject Pod if non-compliant
    Note over CTRL,K: Deployment exists but has no Ready Pods
    CTRL->>API: Retry/reconcile until spec or policy is fixed
~~~

### 8.1. Why Can a Deployment Exist When Pods Cannot Be Created?

Suppose a namespace has `enforce=restricted`, and a Deployment Pod template lacks seccomp and `allowPrivilegeEscalation`. **The Deployment object may be accepted**, but when the ReplicaSet controller creates Pods it receives a **violates PodSecurity** rejection. Consequences:

- The Deployment never reaches its desired replicas.
- The ReplicaSet has **FailedCreate** events or admission rejection messages.
- No new Pods exist for the scheduler to place.
- HPA may continue increasing `desiredReplicas` without resolving missing Pod spec security fields.
- Service/EndpointSlice receives no new Ready backends.

**Do not scale up the node autoscaler or resource requests** to fix an admission failure.

### 8.2. warn/audit Are Also Useful on Workload Templates

PSA can inspect **workload objects containing a Pod template** to emit **warn/audit** signals, helping CI/CD catch bad specs before controllers create real Pods. Do not interpret `enforce` as equivalent to rejecting every Deployment object.

Exact support across workload template types, API versions, and how Warnings surface can depend on implementation. Verify **final Pod admission results**, especially with custom controllers/CRDs whose templates PSA may not recognize like built-in workloads.

### 8.3. Job/CronJob and DaemonSet

- **Job:** the controller creates Pods; if Pods are rejected by `enforce`, the Job cannot complete even though the Job object exists.
- **CronJob:** spawns Jobs on a schedule, which then create Pods; each run is evaluated under the active policy at that time.
- **DaemonSet:** the controller creates Pods on eligible nodes, but Pods can be blocked by PSA if they use disallowed `hostNetwork`/`hostPath` or privileges.
- **StatefulSet:** creates Pods with stable identity; `restricted` rejections can stall rollouts/scaling and impact stateful services.
- **Deployment:** rollout strategy, `maxSurge`/`maxUnavailable`, and readiness are impacted when new Pods are rejected.

**Do not let a policy migration stall every rollout** and respond by force-deleting old Pods. Fix Pod templates via desired state or roll back namespace policy through an approved process.

## 9. Existing Pods and Changing Namespace Labels

PSA is not a continuous controller that scans and evicts violating Pods. If a Pod was already running before `enforce` was raised:

~~~text
T0: namespace enforce=baseline
T1: Pod-legacy is created, passes baseline but fails restricted
T2: namespace enforce changes to restricted
T3: Pod-legacy can continue running
T4: ReplicaSet creates replacement Pod-legacy
T5: replacement Pod is rejected if spec still fails restricted
~~~

### 9.1. Seeing No Pods Deleted Does Not Mean the Policy Is Inactive

An existing Pod remaining `Running` after setting `enforce=restricted` can be expected behavior. Enforcement applies to **new Pods and checked updates**, not by deleting or patching all old Pods automatically.

Updating a namespace `enforce` label may generate warnings when the cluster evaluates existing Pods, but it **does not automatically evict/delete** them.

### 9.2. Pod Update Semantics Have Exceptions

Do not claim that **every** update to a non-restricted-compliant Pod is blocked identically to creating a new Pod. Kubernetes PSA has specific update rules, including allowing **certain metadata-only updates** so running Pods are not needlessly wedged. Security-sensitive field changes are validated per policy/version.

If an application needs its Pod template updated, the proper fix is **updating the controller template** and rolling out new Pods—not trying to edit a field on an old Pod to bypass `enforce`.

### 9.3. Updating Namespace Labels Impacts Many Workloads

An operation like:

~~~bash
kubectl label namespace production \
  pod-security.kubernetes.io/enforce=restricted --overwrite
~~~

is an example of a **highly sensitive change**, not a casual lab command. Run it only through production review/approval/rollout workflows. A namespace shared across teams may hold heterogeneous workloads; abruptly raising `enforce` can prevent **system components or controllers** from recreating Pods.

### 9.4. Per-Namespace Migration Strategy

Instead of updating all namespaces at once, you can:

1. Inventory workloads and owner lists.
2. Apply **warn/audit restricted** while keeping current `enforce`.
3. Fix manifests and test with `dry-run` in staging.
4. Choose a low-impact canary namespace.
5. Monitor Warnings/audit logs and ReplicaSet `FailedCreate` events.
6. Raise `enforce=restricted` on compliant namespaces.
7. Expand across groups of namespaces once metrics and rollback plans are ready.
8. Pin versions to tested policies to avoid surprises during Kubernetes upgrades.

**The primary rollout unit is the namespace**, not an individual Pod annotation.

## 10. Observing Warn and Audit Properly

A policy upgrade campaign will fail if a team simply attaches **audit=restricted** and never collects or triages the recorded violations.

### 10.1. Warnings Returned to Clients

Suppose a client submits a non-restricted Pod spec to a namespace with **warn=restricted** and **enforce=baseline**. The client may display:

~~~text
Warning: would violate PodSecurity "restricted:latest":
allowPrivilegeEscalation != false,
unrestricted capabilities,
runAsNonRoot != true,
seccompProfile
pod/legacy-demo created
~~~

The two output lines do not contradict each other:

- **Warning** reports that the Pod fails the `restricted` target.
- **Created** means the request passed the current `enforce` level and other validation/admission checks.
- **Successful execution** after creation still depends on scheduling, image pull, storage, and runtime.

A GitOps system may record warnings in controller logs or API responses rather than printing directly to a terminal. Verify how your active controller logs warnings.

### 10.2. Audit Annotations and Audit Events

In audit mode, PSA can add metadata such as **pod-security.kubernetes.io/audit-violations** to the corresponding audit event, depending on version and admission behavior. Do not expect that annotation to appear in **Pod.metadata.annotations** on the running object.

The audit pipeline consists of:

~~~mermaid
flowchart LR
    API["API Server Admission"] --> PSA["PSA audit restricted"]
    PSA --> EVT["API audit event + annotations"]
    EVT --> SINK["Audit log backend / collector"]
    SINK --> DASH["Security dashboard"]
    DASH --> TEAM["Owner remediation + reporting"]
~~~

To make violation reports actionable, check:

- Does the API server audit policy capture the relevant requests and metadata?
- Is the audit sink operational and retaining logs long enough?
- Do authorized teams have access to the audit backend under data governance rules?
- Can reports filter by **namespace**, **workload owner**, **kind**, **security violation**, and **version**?
- Are duplicates deduplicated when controllers retry Pod creation?
- Are **exempt** namespaces/system identities excluded cleanly?

**`kubectl get events` is not a full query interface for API audit logs.** Pod/ReplicaSet Events help when `enforce` blocks creation, whereas audit mode relies on the platform audit pipeline.

### 10.3. Metrics to Track

| Metric | Meaning | What to Watch |
| --- | --- | --- |
| Workload templates triggering `warn=restricted` | Pre-enforcement incompatibility level | Is it trending down release over release? |
| Audit violations by namespace | Distribution of security debt | Which namespaces still have many violations? |
| Pod creates denied by PSA | Actual enforcement impact | Did denials spike right after a label change? |
| ReplicaSet `FailedCreate` | Blocked Deployment template | Did `AvailableReplicas` drop? |
| Recovery time after policy rollout | Incident response capability | Did it breach application SLOs? |
| Share of Pod templates with valid `securityContext` | Manifest maturity | Are init containers or sidecars overlooked? |
| Count of exemptions | Surface area bypassing controls | Are too many temporary exemptions lingering? |

Do not count **violations only by Pod count**: a Deployment with 50 replicas failing for the same reason emits 50 occurrences while the root fix is **one Pod template**. Aggregate by owner and template version.

### 10.4. No Warning Does Not Reflect All Runtime Risk

A Pod with zero `restricted` warnings **does not prove the application has no CVEs, uses signed images, is network-isolated, or protects tokens safely**. It only reflects the fields checked by PSS at API admission for that version.

Never use PSA compliance as the sole metric to declare a system meets a comprehensive security baseline.

## 11. Exemptions: Who Can Bypass PSA and Why It Is Dangerous

PSA supports **exemptions in API server admission configuration**; Pod owners cannot add an annotation to opt themselves out of checks.

Main exemption types:

- **Namespace exemption**: requests in listed namespaces can bypass corresponding enforcement/audit/warn checks.
- **Username exemption**: requests from listed identities are exempted per config; very sensitive if that identity can create Pods across many namespaces.
- **RuntimeClass exemption**: Pods using a listed `RuntimeClass` name are exempted per config.

**Exemptions typically bypass all corresponding PSA checks**, rather than "only ignoring `allowPrivilegeEscalation` in restricted." Overly broad exemptions therefore create significant gaps.

### 11.1. Platform-Managed Admission Configuration

Example **illustrating structure only**, strictly not a recommended production configuration:

~~~yaml
apiVersion: pod-security.admission.config.k8s.io/v1
kind: PodSecurityConfiguration
defaults:
  enforce: "baseline"
  enforce-version: "latest"
  audit: "restricted"
  audit-version: "latest"
  warn: "restricted"
  warn-version: "latest"
exemptions:
  usernames: []
  runtimeClasses: []
  namespaces: []
~~~

This is **not a ConfigMap for namespace owners to apply**. `PodSecurityConfiguration` is consumed by the API server/plugin via cluster deployment configuration. Changing plugin flags or admission config belongs to **cluster/platform administrators**.

In managed Kubernetes, application users may not have access to view or modify plugin settings directly. Verify against platform policy.

### 11.2. System Namespaces and Infrastructure DaemonSets

Some system Pods genuinely need privileges incompatible with `restricted` (e.g., CNI agents needing host networking, CSI node plugins needing host mounts, or security agents inspecting the host). Platform-specific exceptions and namespace separation may be needed.

However:

- **Do not exempt all of `kube-system` by default** without security review.
- Do not move application workloads into an "exempt" namespace to dodge policy.
- Do not label most team namespaces `privileged` simply because one daemon uses `hostPath`.
- If a special workload needs sensitive rights, consider a **dedicated namespace**, strict limits on who can create Pods there, and compensating controls (RBAC, NetworkPolicy, node isolation, audit).

### 11.3. RuntimeClass Is Not an Automatic Application Right

`RuntimeClass` can select an alternative sandbox runtime, and RuntimeClass-based PSA exemption is a plugin-level feature. Still:

- Not every cluster configures `RuntimeClass` exemptions.
- Do not add `runtimeClassName` to a Pod merely to bypass enforcement.
- Users able to create Pods and pick an exempt `RuntimeClass` can increase risk without extra admission/authorization controls.
- Manage `RuntimeClass` allowlists alongside genuine node/runtime isolation.

### 11.4. Evaluating Exemptions Before Approval

For every exemption, document:

1. Which workload/owner needs it?
2. What exact PSS rule is violated?
3. Can the image/`securityContext` be changed to meet `restricted`?
4. If `hostPath`/`hostNetwork` is needed, what is the minimal scope?
5. Why is `baseline` or a dedicated namespace better than a broad exemption?
6. Which accounts can create/patch Pods in the exempt namespace?
7. Are node isolation, policies, auditing, and egress limits in place?
8. Does the exemption have an expiration date and review schedule?
9. If a credential is compromised, what is the blast radius on the node/cluster?

**An exemption is a security governance decision**, not an undocumented temporary workaround.

## 12. PSA vs. PodSecurityPolicy and Other Admission Policies

### 12.1. Legacy PodSecurityPolicy Was Removed

**PodSecurityPolicy (PSP)** was the legacy mechanism removed from Kubernetes in **v1.25**. **PSA/PSS** offers a standard replacement for applying namespace-level Pod security levels, but **it is not a one-to-one migration** for every custom PSP.

Environments migrating from PSP may need to:

- Map PSP goals to **baseline/restricted**.
- Add **ValidatingAdmissionPolicy**, Kyverno, Gatekeeper, or a platform-approved admission framework for custom constraints.
- Check mutations/defaults that legacy PSP or webhooks used to apply.
- Audit which workloads genuinely require exceptions.
- Test upgrades before retiring legacy controllers/policies.

**Do not copy a legacy PSP manifest expecting PSA to provide identical defaults, custom `hostPath` allowlists, or ServiceAccount-specific rules.**

### 12.2. PSA Does Not Mutate Pods

If `restricted` requires a field such as:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
~~~

PSA **does not automatically insert the missing field** into the Pod. It evaluates the resulting spec after mutation/validation steps in the admission chain per configuration and rejects non-compliant Pods.

To default `securityContext` fields, update the Pod template/source manifests or use a platform-approved **mutating admission policy**. Even with mutation, developers remain responsible for understanding the privileges their Pods run under.

### 12.3. PSA Differs from RBAC

RBAC checks **whether the identity may create Pods**. PSA checks **whether the Pod spec complies with PSS**. Both must pass:

~~~text
User has create pods = yes
Pod fails enforce restricted = admission deny

User has create pods = no
Pod passes restricted = authorization deny
~~~

Never grant **cluster-admin** to fix a Pod failing `restricted`. `cluster-admin` grants broad API permissions, yet requests are not exempted from PSA just for being high-privilege unless configured in exemptions.

### 12.4. PSA Differs from ResourceQuota/LimitRange

**ResourceQuota** caps Pod/request/storage counts and totals; **LimitRange** sets default/min/max resource bounds in a namespace. They can reject Pods or default resource fields at admission, but they do not replace PSA privilege checks.

A non-root Pod exceeding `ResourceQuota` is still rejected. A Pod within CPU quota that enables `hostNetwork` can still be rejected by `baseline`/`restricted`.

### 12.5. PSA Differs from NetworkPolicy, Image Security, and Runtime Sandboxes

| Control | Primary Responsibility |
| --- | --- |
| **PSA/PSS** | Validates `PodSpec` against standard levels |
| **RBAC** | Controls who may invoke which API resources/verbs |
| **NetworkPolicy** | Controls traffic per CNI implementation and policy |
| **Image signing/scanning** | Verifies image provenance, vulnerabilities, and supply chain |
| **Custom admission policy** | Enforces image registries, labels, volumes, custom constraints, etc. |
| **Seccomp/AppArmor/SELinux** | Node runtime isolation and privilege reduction mechanisms |
| **RuntimeClass/sandbox** | Selects runtime and execution boundary per platform |
| **Secret encryption/RBAC** | Protects credentials at the API layer and across lifecycle |
| **ServiceAccount controls** | Governs Pod identity when calling the Kubernetes API |
| **Audit/monitoring** | Tracks actions and supports investigation |

PSA is **one layer** in defense in depth, not a standalone guarantee of workload security.

## 13. Planning Migration Before Enabling enforce=restricted

### 13.1. Inventory Every Workload That Creates Pods

Review:

- Deployment, StatefulSet, and DaemonSet Pod templates.
- Job and CronJob templates.
- Standalone Pods and debug Pods.
- Helm charts/Kustomize overlays affecting `securityContext`.
- Operators/controllers spawning Pods, including related CRDs.
- Init containers, sidecars, and ephemeral debugging workflows.
- System workloads requiring host mounts, host namespaces, or capabilities.
- Legacy Java workloads needing root to install packages or write to image directories.

Track an owner and version for every Pod template—not just currently running Pods.

### 13.2. Start with warn/audit

One approach:

~~~yaml
pod-security.kubernetes.io/enforce: baseline
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/warn: restricted
~~~

Keep enough blocking in place to prevent baseline risks while surfacing `restricted` violations early. Measure violations by namespace, template type, and owner.

If a cluster currently runs `enforce=privileged` or has no active enforcement, **switching straight to `baseline`** can also break Pod creation; always pre-check even though `baseline` is looser than `restricted`.

### 13.3. Fix Pod Templates at the Source

When warnings report missing **runAsNonRoot**, **allowPrivilegeEscalation**, **drop ALL**, or **seccomp**, fix:

- Helm **values.yaml** or chart templates.
- Kustomize bases/patches.
- Deployment/DaemonSet/Job manifests.
- Operator/custom resource Pod template fields, if supported by the operator.
- `Dockerfile`/image `USER` and writable paths.
- Container startup scripts and file ownership.

Never patch a ReplicaSet-created Pod directly expecting the controller to preserve it. **The Pod template and image** are the source of desired state.

### 13.4. Test Runtime After Fixing securityContext

A Pod can pass `restricted` while the Java app still fails:

- **Permission denied** writing `/tmp`, `/var/cache`, or log files.
- Image entrypoint expects root to `chown` directories.
- Binding low ports or requiring disallowed capabilities.
- `RuntimeDefault` seccomp blocking an unusual syscall.
- PersistentVolume ownership/`fsGroup` mismatch.
- Legacy `initContainer` still running as root or expecting `hostPath`.
- Debug/ephemeral containers failing to spawn under the new policy.

Verify **application logs, readiness, storage permissions, volume mounts, networking, and probes**. Never conclude a policy is production-safe solely because the API server admits the Pod.

### 13.5. Raise enforce via a Canary Namespace

Transition checklist:

~~~text
Audit/Warn restricted data collected
  -> owners fix all Pod templates
  -> server-side dry-run in staging
  -> run real workload, verify readiness and securityContext
  -> select canary namespace
  -> enable enforce=restricted on canary namespace
  -> monitor FailedCreate/Pod readiness/SLO
  -> roll out to remaining namespaces
  -> pin version, monitor upgrade compatibility
~~~

Have a rollback plan for namespace labels and manifests, and **avoid habitually rolling back to `privileged`**. If a policy bump breaks traffic, prefer fixing the template or rolling back the release, and only lower enforcement briefly with security/platform owner approval.

### 13.6. Coordinate with Kubernetes Version Upgrades

When a Kubernetes cluster upgrades its minor version, **latest** evaluates against the newer PSS rules. For production namespaces:

- Inventory version labels.
- Run `warn`/`audit` against the upcoming version in staging when supported.
- Verify OS-specific rules, especially Windows vs. Linux.
- Test all container types and rollout scenarios.
- Pin versions intentionally and schedule policy upgrades.
- After upgrading, run regression tests for both allowed Pods and Pods that must be rejected.

**Version pinning is not an excuse to ignore security flaws long-term.** It makes changes controlled while following the org's upgrade roadmap.

## 14. Safe Lab: Demonstrating enforce, audit, and warn

This lab uses **a dedicated namespace named `psa-lab`** and three Pod manifests to compare outcomes:

1. **psa-baseline-only.yaml**: omits `restricted`-required fields, without using `privileged`, `hostPath`, or host namespaces. Test **server-side dry-run only**—do not run the Pod.
2. **psa-privileged-denied.yaml**: includes a container requesting **privileged: true**, blocked by `baseline` or `restricted`. Test **server-side dry-run only**—**never apply it for real**.
3. **psa-safe.yaml**: a Linux Pod with `restricted`-compliant `securityContext`. You may **apply it for real in the lab namespace** if authorized, inspect its state, and clean up.

Goal:

~~~mermaid
flowchart TD
    LAB["Namespace psa-lab"] --> BASE["enforce baseline"]
    BASE --> WARN["warn restricted"]
    BASE --> AUD["audit restricted"]
    WARN --> DRY1["Dry-run baseline-only Pod: may emit warning"]
    BASE --> DRY2["Dry-run privileged Pod: must be rejected"]
    BASE --> HARD["Restricted-compatible Pod: evaluated normally"]
    HARD --> UPG["Raise enforce=restricted in lab"]
    UPG --> DRY3["Dry-run baseline-only Pod: rejected"]
    UPG --> APP["Apply safe Pod and observe"]
    APP --> CLEAN["Cleanup lab"]
~~~

**Never create a real privileged Pod, never modify production namespaces, never disable admission plugins, and do not require cloud infrastructure privileges.**

### 14.1. Prerequisites

- An authorized **lab/staging** cluster with verified kubeconfig context.
- Permission to create your own namespace or an assigned test namespace that truly belongs to you.
- Platform-approved permission to **patch namespace labels**; this is cluster-scoped and not granted by default.
- Cluster has PSA enabled as supported by the platform, with no **exemption** bypassing checks for the lab namespace.
- A Linux node with enough capacity to run the BusyBox image for the safe Pod (if applying it).
- **Server dry-run** supported by the API server/admission chain; output may reflect additional webhooks.
- No real credentials, host mounts, external Services, LoadBalancers, or PVCs.

**Scope limit:** if you lack namespace management permissions or PSA is disabled, **stop at manifest analysis**—do not install admission controllers or request `cluster-admin`.

### 14.2. Step 1 — Check Context and Permissions

~~~bash
kubectl config current-context

kubectl auth can-i create namespaces
kubectl auth can-i patch namespaces
kubectl auth can-i create pods -n default
kubectl get nodes -l kubernetes.io/os=linux -o wide
~~~

The result of **`can-i create pods -n default`** is only a preliminary check of your user identity; it **does not** prove you can create Pods in the lab namespace you plan to create. Recheck permissions specifically against the target namespace once created.

If you cannot create/patch namespaces, ask the platform team for a lab namespace already labeled per plan. **Never relabel a namespace holding live workloads to test PSA.**

### 14.3. Step 2 — Save psa-namespace.yaml

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: psa-lab
  labels:
    app.kubernetes.io/part-of: psa-training
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

This is a **training-only namespace**, not a production manifest. If `psa-lab` already exists and does not belong to you, do not overwrite existing labels with `kubectl apply`; use an assigned namespace and update the namespace field across all three Pod manifests accordingly.

Run if authorized:

~~~bash
kubectl apply --dry-run=server -f psa-namespace.yaml
kubectl apply -f psa-namespace.yaml

kubectl get namespace psa-lab --show-labels
kubectl auth can-i create pods -n psa-lab
kubectl auth can-i get pods -n psa-lab
~~~

At this point, the namespace has:

~~~text
enforce=baseline
audit=restricted
warn=restricted
~~~

Therefore a **Pod meeting baseline but failing restricted** can pass admission while emitting warnings; a `privileged` Pod will be blocked by `baseline`.

### 14.4. Step 3 — Save psa-baseline-only.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-baseline-only
  namespace: psa-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
~~~

**This Pod is for dry-run only.** It does not enable `hostNetwork`/`hostPath`/`privileged`, but lacks critical `restricted` settings:

- **runAsNonRoot: true**.
- **seccompProfile.type: RuntimeDefault** or another permitted option.
- **allowPrivilegeEscalation: false**.
- **capabilities.drop: ["ALL"]**.

With `enforce=baseline`, policy can admit this spec at baseline while **warn=restricted** flags the missing fields. Other admission policies might still reject it; do not assume identical behavior on every cluster.

Run **server dry-run only**:

~~~bash
kubectl apply --dry-run=server -f psa-baseline-only.yaml
~~~

Do not run `kubectl apply -f psa-baseline-only.yaml` in this lab. Running non-compliant Pods is unnecessary to observe PSA warnings.

### 14.5. Step 4 — Save psa-privileged-denied.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-privileged-denied
  namespace: psa-lab
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
~~~

**Never deploy this Pod for real.** The goal is to verify the API server rejects it on **dry-run**, ensuring no privileged container is created or scheduled onto a node.

~~~bash
# Run server dry-run ONLY, do NOT apply for real:
kubectl apply --dry-run=server -f psa-privileged-denied.yaml
~~~

Expected result when PSA is active without exemptions:

~~~text
Error from server (Forbidden):
pods "psa-privileged-denied" is forbidden:
violates PodSecurity "baseline:latest": privileged ...
~~~

Text is illustrative. This is an **intentional dry-run failure**. If the request is unexpectedly accepted, **do not apply for real**; inspect namespace labels, PSA defaults/exemptions, cluster/admission version, and platform documentation.

### 14.6. Step 5 — Save psa-safe.yaml

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-safe
  namespace: psa-lab
  labels:
    app.kubernetes.io/name: psa-safe
spec:
  nodeSelector:
    kubernetes.io/os: linux
  automountServiceAccountToken: false
  restartPolicy: Always
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: sleeper
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "PSA lab: restricted-compliant container"
          while true; do sleep 30; done
      resources:
        requests:
          cpu: 20m
          memory: 24Mi
        limits:
          cpu: 100m
          memory: 96Mi
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
~~~

This manifest **runs as non-root**, disables token automounting, adds no capabilities, and sets `RuntimeDefault` seccomp. The Pod prints a single non-sensitive log line.

Note that **readOnlyRootFilesystem: true** and **automountServiceAccountToken: false** are extra hardening rather than PSS `restricted` requirements. This setup requires no Service, network ingress, `hostPath`, or `cluster-admin`.

### 14.7. Step 6 — Dry-Run the Restricted-Compliant Pod

~~~bash
kubectl apply --dry-run=server -f psa-safe.yaml
~~~

If dry-run succeeds with no `restricted` warnings, **the `PodSpec` satisfies the checks executed for this request**. It **does not prove the app/runtime will start cleanly**, that the image is secure, or that no other namespace policies apply.

If dry-run is rejected, read the **specific violation names**. Never strip out `securityContext` just to pass; fix the exact field or verify whether a webhook/platform policy enforces additional rules.

### 14.8. Step 7 — Raise enforce in the Lab Namespace

After the dry-runs, **only within your owned lab namespace**:

~~~bash
kubectl label namespace psa-lab \
  pod-security.kubernetes.io/enforce=restricted --overwrite

kubectl get namespace psa-lab --show-labels
~~~

Expected:

~~~text
enforce=restricted
audit=restricted
warn=restricted
~~~

Keep version labels unchanged while comparing results to avoid introducing extra variables.

Retry the baseline-only Pod:

~~~bash
kubectl apply --dry-run=server -f psa-baseline-only.yaml
~~~

Now, if the cluster enforces PSA without exemptions, the Pod lacking non-root/seccomp/capability constraints is **rejected by `enforce=restricted`**. This demonstrates the difference between **warn** and **enforce**: same manifest, stricter blocking policy.

### 14.9. Step 8 — Create Only the Safe Pod

If authorized, using your own namespace and an approved image:

~~~bash
kubectl apply -f psa-safe.yaml

kubectl -n psa-lab wait --for=condition=Ready \
  pod/psa-safe --timeout=180s

kubectl -n psa-lab get pod psa-safe -o wide
kubectl -n psa-lab describe pod psa-safe
kubectl -n psa-lab logs pod/psa-safe --tail=20
~~~

Expected output:

~~~text
PSA lab: restricted-compliant container
~~~

If the Pod stays `Pending` due to CPU, taints, or image pull errors, that is not evidence of a PSA rejection. Once API **apply** succeeds, check **Pod Events** to separate scheduling from runtime errors. Never lower `enforce` just to work around `ImagePullBackOff`.

### 14.10. Step 9 — Inspect the Live Pod Spec

~~~bash
kubectl -n psa-lab get pod psa-safe \
  -o jsonpath='{.spec.securityContext}{"\n"}'

kubectl -n psa-lab get pod psa-safe \
  -o jsonpath='{.spec.containers[0].securityContext}{"\n"}'
~~~

Compare `runAsNonRoot`, `seccomp`, `allowPrivilegeEscalation`, and `capabilities`. There is no need to `exec` or print Secrets to verify. Even a shell-less container image can have its `PodSpec` verified via the API.

### 14.11. Step 10 — Clean Up Without Affecting Other Resources

~~~bash
kubectl -n psa-lab delete pod psa-safe --ignore-not-found
kubectl -n psa-lab get pods
~~~

If **psa-lab** was created exclusively by you, holds no other users' or teams' resources, and you are authorized to delete it:

~~~bash
kubectl delete namespace psa-lab
~~~

**Deleting a namespace deletes every resource inside it.** Only do this after verifying ownership. Never delete a production namespace or downgrade `enforce` just to clean up Pods.

### 14.12. What the Lab Proves and Does Not Prove

| Observation | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Baseline-only dry-run succeeds with warnings | `enforce=baseline` admits it; `warn=restricted` signals violations | Workload is safe by every criterion |
| Privileged dry-run is rejected | `enforce` blocks a dangerous configuration pattern | Cluster is free of all privilege escalation paths |
| Baseline-only dry-run is rejected after raising `enforce` | `restricted` enforcement takes effect on requests | Existing old Pods were terminated |
| `psa-safe` API apply succeeds | Admission accepts the `PodSpec` | Runtime/image/network are fully secure |
| `psa-safe` reaches Running/Ready | Pod can schedule and run on a lab node | Production apps can run non-root |
| Namespace labels changed | API accepts namespace policy updates | All other namespaces share that policy |
| No audit events seen in `kubectl get events` | Cannot conclude audit mode is disabled | API audit logs use a separate pipeline |

**You never need to run a real privileged Pod or break a node to understand PSA.**

## 15. Runbook for Pods Rejected by PSA

When a Deployment produces no new Pods, do not check only node CPU/memory or HPA. Determine **whether requests are blocked at the API server or Pods are created and fail at runtime**.

~~~mermaid
flowchart TD
    A["Workload not Ready"] --> B{"Was the Pod object created?"}
    B -->|No| C["Check ReplicaSet/Job/DaemonSet events"]
    C --> D{"Message contains violates PodSecurity?"}
    D -->|Yes| E["Inspect namespace PSA labels + violation"]
    D -->|No| F["RBAC, quota, admission, controller spec"]
    E --> G["Fix Pod template per PSS level/version"]
    G --> H["Server dry-run and canary rollout"]
    B -->|Yes| I{"Was the Pod scheduled?"}
    I -->|No| J["FailedScheduling / affinity / requests / PVC"]
    I -->|Yes| K["Image pull, CNI, CSI, runtime, app"]
    H --> L["Monitor Ready, SLO, audit/warn"]
~~~

### 15.1. Step 1 — Identify Which Layer Failed

~~~bash
kubectl -n production get deployments,replicasets,pods -o wide
kubectl -n production describe deployment <deployment-name>
kubectl -n production describe replicaset <replicaset-name>
kubectl -n production get events --sort-by=.metadata.creationTimestamp
~~~

If the controller is rejected when creating Pods, **no Pod object may exist** for `kubectl describe pod`. Instead inspect **ReplicaSet Events**, Job/DaemonSet/StatefulSet controller events, and logs per your permissions.

Example Event:

~~~text
Warning  FailedCreate  replicaset-controller
Error creating: pods "checkout-..." is forbidden:
violates PodSecurity "restricted:latest": ...
~~~

This text is illustrative; actual reasons, controller names, and error details depend on version.

### 15.2. Step 2 — Read Namespace Policy

~~~bash
kubectl get namespace production --show-labels

kubectl get namespace production \
  -o jsonpath='{.metadata.labels}{"\n"}'
~~~

Identify all six labels:

- `enforce` level and `enforce-version`.
- `audit` level and `audit-version`.
- `warn` level and `warn-version`.

If no labels exist, ask the platform team about **PSA defaults/exemptions**. Never assume missing labels mean no policy blocks Pods.

### 15.3. Step 3 — Locate the Pod Template Source

~~~bash
kubectl -n production get deployment <deployment-name> -o yaml
kubectl -n production get replicaset <replicaset-name> -o yaml
~~~

Key cases to check:

- Was the Deployment template updated while a new ReplicaSet still failed to spawn Pods?
- Is an **initContainer** missing `securityContext` while the main app container is valid?
- Did Helm/GitOps overwrite settings in a production overlay?
- Did an admission webhook inject a sidecar after your local validation?
- Does an operator generate a Pod template differing from what users edit?
- Does a container genuinely require `hostPath` or `hostNetwork`?
- Can the new image actually run with non-root UID, seccomp, and dropped capabilities?

Do not try to edit a rejected Pod (it may not exist). **Fix the source template**, deploy through the pipeline, and verify the new ReplicaSet/Pod.

### 15.4. Step 4 — Match Violated Fields Against PSS

| Admission Violation Reported | Possible Cause | Safe Fix |
| --- | --- | --- |
| **allowPrivilegeEscalation != false** | Container omitted it or set `true` | Set `false` in container `securityContext` |
| **unrestricted capabilities** | Did not drop `ALL` | Drop `ALL`, avoid disallowed `add` entries |
| **runAsNonRoot != true** | Pod/container omits non-root requirement | Set `runAsNonRoot: true`, test image |
| **runAsUser=0** | Image/workload asks for root UID or YAML sets `0` | Fix image/UID and file ownership |
| **seccompProfile** | Unset or `Unconfined` | Set `RuntimeDefault` or an approved profile |
| **privileged** | Container requests `privileged=true` | Redesign workload to drop privilege |
| **hostNetwork/hostPID/hostIPC** | Sharing host namespaces | Use CNI/Service or isolate as a reviewed system component |
| **hostPath** | Mounting node filesystem | Use `emptyDir`, PVC, CSI volume, or controlled exception |
| **hostPort** | Binding directly to node ports | Use Service/Ingress/Gateway where appropriate |
| **unsafe sysctls** | Needs kernel parameter outside standard allowlist | Fix app or handle exception via platform review |
| **procMount Unmasked** | Expands `/proc` access | Use default `procMount` |
| **AppArmor/SELinux options** | Profile/options disallowed by PSS | Use platform-approved profiles |
| **multiple containers** | Init/sidecar fails PSS | Inspect every container in the Pod template |

**Never remove `securityContext` fields just to silence admission errors.** If a required field is missing, PSA will not fill it in and issues may worsen.

### 15.5. Step 5 — Validate with Server Dry-Run Before Rollout

If manifests live in an organizational repository, run API dry-run against an authorized environment:

~~~bash
kubectl apply --dry-run=server -f <approved-manifest.yaml>
~~~

Dry-run validates admission against the context/namespace/cluster at request time. However:

- It does not prove the Pod runs successfully as non-root.
- It does not pull images or mount real volumes.
- Some webhooks have side-effect flags and separate dry-run behavior.
- Changes to namespace labels/versions between dry-run and apply can alter outcomes.
- It does not replace testing subsequent Pod creation by Deployment/Job controllers.

**All changes must flow through the GitOps/CI/CD source of truth for controller-managed workloads.**

### 15.6. Step 6 — Inspect Created Pods That Fail to Run

If the Pod object exists:

~~~bash
kubectl -n production get pod <pod-name> -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production logs pod/<pod-name> -c <container-name> --tail=100
~~~

Classify the failure:

- **Create denied by admission:** Pod does not exist and has no Node name.
- **FailedScheduling:** Pod exists but no node was selected.
- **CreateContainerConfigError/permission errors:** Pod passed admission; runtime failed.
- **ImagePullBackOff:** registry/image issue.
- **FailedMount:** Secret/PVC/CSI issue.
- **CrashLoopBackOff:** application/entrypoint failure.
- **Readiness failed:** HTTP/TCP/exec probes, dependencies, or warm-up.

**Never switch `enforce` to `privileged`** simply because a non-root image hits `Permission denied`; fix the image or writable paths.

### 15.7. Step 7 — Escalate to the Right Owner

When requesting help, share with platform/security:

~~~text
Cluster / environment:
Namespace and 6 PSA labels:
Workload type/name:
Pod template image/version:
Failure timestamp:
Exact Pod admission violation / warning:
Controller event, if Pod does not exist:
API request/CLI operation:
Target PSS level/version:
Related init/sidecars/hostPath/hostNetwork:
Staging server dry-run output:
SLO / Ready replicas impact:
Template fix / rollback plan:
~~~

Never share Secrets, SA tokens, kubeconfigs, or full Pod environment dumps containing credentials in insecure tickets.

## 16. Common Troubleshooting Table

| Symptom | Primary Possibility | Investigation Direction |
| --- | --- | --- |
| Deployment created, zero Ready Pods | Controller blocked creating Pods by `enforce` | ReplicaSet `FailedCreate`, namespace labels |
| Privileged Pod dry-run unexpectedly passes | PSA off / different defaults / exemption | Verify plugin, namespace, and policy |
| Baseline-only Pod warns yet is created | `enforce=baseline`, `warn=restricted` | Confirm distinction between modes |
| Baseline-only Pod denied after namespace change | `enforce=restricted` | Expected if not yet hardened |
| No warnings in GitOps logs | Controller/client omits Warning headers | API response, audit logs, controller logs |
| `kubectl get events` shows no audit violations | Audit API differs from Kubernetes Events | Cluster audit sink/policy |
| Old Pods keep running after raising `enforce` | No retroactive eviction | Inspect new Pods during rollout |
| An `initContainer` triggers `restricted` violation | Init container missing `securityContext` | Review all containers |
| Adding a sidecar breaks Pod creation | Sidecar template missing fields | Fix sidecar image/template/injector |
| `403 cannot create pods` | RBAC lacks `create pods` | Role/RoleBinding, user identity |
| `403 violates PodSecurity` | Admission PSS enforcement | Namespace labels, Pod spec |
| Pod runs non-root then hits `Permission denied` | Image/filesystem permissions mismatch | UID/GID, PVC/`emptyDir`, writable paths |
| Pod starts then enters `CrashLoopBackOff` | Startup/entrypoint needs root or app bug | Logs, probes, image design |
| `seccompProfile` reports violation | Missing or `Unconfined` | Set `RuntimeDefault`/`Localhost` per policy |
| `drop ALL` blocks binding low ports | Capability/port binding | Use unprivileged port; review `NET_BIND_SERVICE` |
| Read-only rootfs blocks writes to `/tmp` | Additional image hardening | Use `emptyDir`, not `hostPath` |
| DaemonSet blocked for `hostNetwork`/`hostPath` | Infra requires special permissions | Platform namespace/exception design |
| Job creates no Pods | Job controller receives admission rejection | Job Events and template |
| New Pods blocked after Kubernetes upgrade | `latest` PSS changed policy semantics | Version labels, PSS changelog |
| Production `enforce` label changed unexpectedly | User with `patch namespaces` | RBAC/audit/admission governance |
| Unlabeled app namespace still denies Pods | PSA default enforcement | API server config or managed platform policy |
| HPA raises `desiredReplicas` without new Pods | Controller Pod creates blocked by PSA | ReplicaSet events, not just Node autoscaler |
| Container with `privileged=false` still rejected | Missing other `restricted` fields | Read full violation list |
| `securityContext` placed at wrong scope | Invalid or non-matching `PodSpec` structure | Pod vs. container-level fields |
| Pod passes PSA but image has vulnerabilities | PSA does not scan images | Supply chain vulnerability scanning |
| NetworkPolicy has no effect | CNI/other policy issue | CNI implementation and network rules |
| Pod passes `restricted` yet holds broad API rights | RBAC/ServiceAccount/token | RoleBindings, automount policy |
| One namespace needs a special DaemonSet | Workload/exception separation unclear | Dedicated namespace, security review |
| Exempt `RuntimeClass` bypasses policy | API server exemption | Exemption inventory and access controls |
| Many Pods emit repeated violations | Controller retries same template | Group by owner/template version |
| Pinned version kept too long | Security policy drift | Schedule minor-version migration |

### 16.1. Operations Never to Put in Default Runbooks

- Never run `kubectl label namespace production ... enforce=privileged` as an unapproved quick fix.
- Never disable the **PodSecurity admission plugin** on the API server just to deploy an old chart.
- Never add an exemption for **all usernames** or an unrestricted `RuntimeClass` to dodge `restricted`.
- Never attach **`hostPath: /`** to a lab Pod or run a real privileged container to "verify denial."
- Never grant `cluster-admin` to application CI/CD to fix **violates PodSecurity**.
- Never bulk-delete running Pods during a policy bump; replacement Pods may be blocked and cause an outage.
- Never drop seccomp/capability restrictions solely because an image is incompatible.
- Never treat **warn/audit** as sufficient production protection if **enforce** stays permissive.
- Never use **PDB/HPA/node autoscaler** to resolve an admission-blocked Pod.

## 17. Integrating PSA with Java Applications

### 17.1. Pain Points When Moving Java Containers to Non-Root

An older Java image may:

- Use root in the `Dockerfile`/entrypoint to create directories and run `chown`.
- Write logs to `/var/log/app` inside the image instead of `stdout`/`stderr`.
- Write `/tmp`, caches, heap dumps, or JFR files to a path unwritable by UID `10001`.
- Read certificates/truststores at locations readable only by root.
- Bind privileged ports or rely on special capabilities.
- Mount PVCs with ownership incompatible with the UID/GID.
- Include an init container running as root to copy or fix file permissions.

Migrating to `restricted` requires examining **image builds**, **Pod `securityContext`**, **filesystems/mounts**, and **Java runtime flags**, not just adding three YAML lines.

### 17.2. Designing Explicit Writable Paths

Example Java container with a read-only root filesystem that needs a temp cache:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  volumes:
    - name: temp
      emptyDir:
        sizeLimit: 256Mi
  containers:
    - name: api
      image: registry.example.invalid/checkout-api:1.2.0
      env:
        - name: JAVA_TOOL_OPTIONS
          value: "-Djava.io.tmpdir=/work/tmp"
      volumeMounts:
        - name: temp
          mountPath: /work/tmp
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
~~~

This is an illustrative **Pod.spec** snippet. The image URI is a placeholder; do not apply directly. In real runtime tests, verify `emptyDir` ownership/permissions so UID `10001` can write to it; Pod `fsGroup` may be needed depending on storage semantics.

Notes:

- **emptyDir** is one of the volume types permitted by PSS `restricted`.
- **emptyDir.sizeLimit** caps temporary space per kubelet/storage behavior, but does not replace Pod/node memory or `ephemeral-storage` limits.
- **readOnlyRootFilesystem** is extra hardening, not a `restricted` requirement.
- Never mount `hostPath` solely to obtain a writable directory.
- Never write heap dumps to volumes storing Secrets/tokens or anywhere sensitive data could leak.

### 17.3. Logging to stdout/stderr

Sending application logs to **stdout/stderr** eliminates writing files to the image root filesystem and integrates with platform logging. However, **logs can still contain sensitive data**; enforce redaction, retention, `pods/log` RBAC, and logging backend policies.

### 17.4. Non-Root and Readiness

A Pod can pass PSA yet fail Readiness if the app cannot create temp files, open certificates, or reach its database. Check:

1. Container status and exit code.
2. Redacted logs and stack traces.
3. UID/GID, file modes, and PVC/ConfigMap/Secret ownership.
4. Java temp directory path, truststore, and JVM memory.
5. Probe endpoints and upstream dependencies.
6. Startup/termination behavior under the new `securityContext`.

**A JVM error does not mean PSA must be relaxed.** Fix the image/path or provision a valid writable volume.

## 18. Special Workloads Requiring Dedicated Planning

### 18.1. CNI/CSI/Monitoring DaemonSets

System-level DaemonSets sometimes need host namespaces, `hostPath`, or capabilities to operate nodes and may not satisfy `restricted`. Switching an entire infrastructure namespace to `enforce=restricted` without dedicated planning can prevent node plugins from recreating Pods, breaking cluster networking or storage.

Approach:

- Keep system components in platform-managed namespaces under platform ownership.
- Review least privilege and justify every host mount/capability.
- Use exemptions or a separate policy level only when genuinely required, paired with RBAC and auditing.
- Never allow tenant applications to deploy into loosely restricted system namespaces.

### 18.2. CI/CD and Build Tool Jobs

An image-build Job might require specialized container runtime/node privileges, whereas a normal Java compilation Job can run non-root with `emptyDir`. Never grant `privileged` simply because a workflow is named "build."

Evaluate unprivileged, daemonless, or sandboxed builders approved by the security team. When elevated privileges are truly required, isolate namespaces, node pools, and the image supply chain.

### 18.3. StatefulSets/PVCs

`Restricted` allows **persistentVolumeClaim**, yet a non-root UID may fail to write existing data due to legacy ownership, especially when migrating stateful databases. Plan backups/restores, verify `fsGroup`, CSI volume mount group behavior, and recovery before rolling out `securityContext` changes.

Never run an ad-hoc **`chown -R`** across a large production database PVC without a maintenance window and backups; recursive ownership changes can take a long time, cause contention, or break ACLs.

### 18.4. HPA, Cluster Autoscaler, and Policy Failures

A workload whose Pod template fails `enforce` cannot be fixed by scaling replicas or adding nodes. Fix the **admission failure** first; only after Pods are validly admitted should you analyze scheduler/resource constraints.

With HPA, continually raising target replicas while Pod creation fails leaves **`desiredReplicas` high and `availableReplicas` low**, misleading operators into thinking capacity is exhausted. Check ReplicaSet `FailedCreate` events before raising node autoscaling limits.

### 18.5. Debug Ephemeral Containers

Ephemeral containers are added via the **`pods/ephemeralcontainers`** subresource under separate RBAC. In a `restricted` namespace, debug containers must also meet active policy rules—never assume "ephemeral" implies a security bypass.

Some Kubernetes versions/conditions handle Pod updates distinctly. Verify API version/platform behavior and use only approved debug images rather than enabling privileged mode or host namespaces to inspect processes.

## 19. Kubernetes Versions, Operating Systems, and Compatibility

PSA/PSS must not be treated as an immutable set of checks across all Kubernetes releases.

### 19.1. PSS Varies by Minor Version

The **baseline/restricted** specifications are versioned in Kubernetes documentation. During cluster upgrades—especially when namespaces use **`-version: latest`**—checked fields or allowed values may change.

Example comparing two namespaces:

~~~yaml
# Namespace A: policy pinned to a tested PSS version
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/enforce-version: v1.30

# Namespace B: policy tracking the latest version supported by the API server
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/enforce-version: latest
~~~

These are **two label snippets**, not standalone manifests to apply. Never assume every cluster supports all older minor versions; check which minor versions your API server serves.

**Key takeaway:** pinning versions lowers the risk of **policy changing unexpectedly during a cluster upgrade**, but does not eliminate behavioral changes in images, CSI, CNI, runtimes, or new CVEs.

### 19.2. Windows Pods Differ from Linux

PSS `restricted` contains Linux-specific controls. In versions supporting **`Pod.spec.os.name`** discrimination, checks like seccomp, capabilities, and privilege escalation behave differently when a Pod targets Windows.

For Windows Pods, do not blindly copy:

~~~yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
~~~

from Linux examples. Consult the PSS matrix for your cluster version and Windows runtime support. Windows-specific settings such as **`hostProcess`** may also be restricted by PSS.

**Never label an entire mixed-OS namespace `privileged` just because Windows settings are unclear**; separate namespaces/policies by platform and test explicitly.

### 19.3. Admission Plugins and Managed Clusters

Self-managed and managed Kubernetes environments can differ in:

- Whether the PodSecurity admission plugin is enabled/disabled and its configured defaults.
- Exempt namespaces, users, and `RuntimeClasses`.
- Additional admission webhooks or policy engines.
- Audit policy/sink and visibility of controller warnings.
- Kubernetes minor version, PSS version labels, images, and runtimes.
- Enforcement behavior in namespaces shared with system addons.

Never deduce solely from a Kubernetes version that **namespace X definitely blocks Pod Y**; check namespace labels, plugin configuration/exemptions, and verify in a test environment.

## 20. Defense in Depth: What PSA Does Not Do

### 20.1. PSA Does Not Grant or Limit RBAC

A `restricted`-compliant Pod can still use a `ServiceAccount` authorized to read Secrets, patch Deployments, or request tokens if bindings exist. Conversely, a Pod with minimal RBAC can still be rejected by `restricted` for lacking `securityContext` settings.

Inspect separately:

~~~bash
kubectl -n production get serviceaccount <sa-name>
kubectl -n production get rolebindings,roles
kubectl auth can-i get secrets -n production
~~~

Running `kubectl auth can-i` without `--as` checks the caller's own identity, **not the Pod's `ServiceAccount`**. Checking another identity requires impersonation permissions or an authorized access review.

### 20.2. PSA Does Not Control Network Egress

`Restricted` creates no `NetworkPolicy`, blocks neither internet nor database access, and provides no mTLS. To restrict egress:

- Define `NetworkPolicy` objects supported by your deployed CNI.
- Verify namespace/service selectors.
- Ensure DNS and required endpoints remain permitted.
- Use TLS and real service identities.
- Add cloud firewalls or egress gateways where required by architecture.

**`NetworkPolicy` only enforces rules if the dataplane CNI plugin implements them.** Never assume an `enforce=restricted` namespace is network-isolated.

### 20.3. PSA Does Not Protect Secrets at Runtime

A `restricted`-compliant Pod can still mount Secrets, projected `serviceAccountToken`s, and config files. Users with `exec`/debug access or compromised app code can read whatever is accessible via filesystem permissions.

Still needed:

- RBAC and namespace separation for Secrets and Pod creation.
- Never printing secrets to logs/traces.
- Encryption at rest, secret managers, and rotation.
- Preventing unnecessary sidecars from mounting tokens/Secrets.
- Token audience scoping, TTLs, and least-privilege `ServiceAccount` RBAC.
- Tight controls on `exec`, `port-forward`, and `ephemeralcontainers`.

### 20.4. PSA Does Not Validate Image Provenance

A Pod using a vulnerable image still passes PSA if its `PodSpec` meets `restricted`. Add:

- Image registry allowlists.
- Digest pinning and signed provenance per policy.
- Vulnerability scanning and SBOMs.
- Runtime monitoring.
- Admission policies covering image/security patch compliance.
- Regular patching of Dockerfiles and Java dependencies.

### 20.5. PSA Does Not Replace Backups or Storage Isolation

`Restricted` permits volume types like **PVC**, yet it does not prevent:

- Accidental file deletion inside a PVC.
- Database corruption caused by dual writers.
- Pods failing to read data after switching to non-root.
- Storage backend data loss.
- CSI driver permission gaps or mis-mounts.

For stateful workloads, maintain separate backup/restore procedures, CSI/PV topology, read/write permissions, and application recovery plans.

## 21. Integrating PSA Checks into CI/CD and GitOps

### 21.1. Validate in the Pipeline Before Rollout

A pipeline can execute:

~~~text
Pull Request / Helm values / Kustomize overlays
  -> Render all Pod templates
  -> Validate restricted fields against target version
  -> Server-side dry-run in staging with matching PSA labels
  -> Review warnings
  -> Deploy canary and observe readiness
  -> Approve production rollout
  -> Monitor ReplicaSet/Job Events and SLOs
~~~

When using Helm charts, render the actual Pod templates generated with **each environment's values**, rather than only linting a base Deployment file. Sidecar injectors and controllers may also add containers at admission, so cluster-level verification remains essential.

### 21.2. Warnings Are Signals, Not a Universal Pass/Fail Gate

Suppose staging uses:

~~~text
enforce=baseline
warn=restricted
audit=restricted
~~~

A server dry-run of a legacy Pod can exit `0` **while still emitting warnings**. If CI/CD must fail merges that are not `restricted`-compliant, configure **explicit warning evaluation or separate policy validation tests** rather than treating exit code `0` as full compliance.

When the pipeline promotes to production with **enforce=restricted**, Pod specs still carrying warnings will be rejected when controllers spawn Pods. Keep namespace labels/versions aligned across environments.

### 21.3. Managing Namespace Labels via GitOps

When a platform manages namespace labels through GitOps:

- Modify labels via peer-reviewed pull requests.
- Document namespace/team scope, target version, and rationale for tightening policy.
- Generate a report of active violations first.
- Validate in a canary environment.
- Approve a rollout window if Pod churn is expected.
- Monitor incidents and maintain a reviewed rollback commit.
- Avoid manual namespace patches that cause **configuration drift** or get reverted by the reconciler.

**Namespace labels are part of desired state**; avoid having two controllers manage the same labels without clear boundaries.

### 21.4. Do Not Overlook Third-Party Charts

A vendor Helm chart may generate:

- An `initContainer` running as root to adjust permissions.
- A `hostPath` logs directory.
- A DaemonSet using `hostNetwork` or `hostPID`.
- A `PodSecurityContext` overridden via values.
- A post-install/upgrade Job failing `restricted`.
- Ephemeral debug workflows needing special rights.

Raising policy can leave a **Helm release whose top-level resources exist while hooks/Pods fail**. Inspect all rendered manifests, release status, controller Events, and vendor chart ownership.

### 21.5. Regression Testing Across Modes

An effective test suite covers:

| Scenario | enforce=baseline | warn=restricted | enforce=restricted |
| --- | --- | --- | --- |
| Properly hardened Linux Pod | Allowed by PSA | No restricted warning | Allowed by PSA |
| Pod missing seccomp/drop ALL/non-root | May be allowed | Warning | Rejected |
| Pod with `privileged=true` | Rejected | Warning per policy | Rejected |
| Pod using `hostPath` | Rejected | Warning per policy | Rejected |
| Pod created before policy bump | Not automatically deleted | May be evaluated on updates | Not evicted solely by label change |
| Deployment template missing fields | Deployment may be accepted | Warn/audit template if supported | New Pods spawned by controller are blocked |
| Pod using overly broad `ServiceAccount` | PSA ignores RBAC | Does not warn on API rights | Can pass PSA if spec complies |

All outcomes reflect **expected policy semantics** and do not replace running tests against real clusters that may have additional admission plugins and exemptions.

## 22. Incident Simulation After a Policy Rollout

Suppose the **payments** namespace is upgraded:

~~~text
Before:
  enforce=baseline
  audit=restricted
  warn=restricted

After:
  enforce=restricted

Deployment payment-api:
  replicas=4
  Legacy Pod template:
    runAsNonRoot: unset
    seccompProfile: unset
    capabilities.drop: unset
~~~

### 22.1. Incident Timeline

~~~text
09:00: Platform changes namespace enforce to restricted
09:10: CI/CD rolls out new payment-api image
09:11: API Server accepts Deployment spec
09:12: ReplicaSet controller attempts to create new Pods
09:12: Pod create denied due to restricted violations
09:13: Deployment availableReplicas fails to converge
09:15: On-call observes fewer Ready endpoints on Service
~~~

Timestamps are illustrative. Kubernetes may reconcile on different intervals, and the Deployment may retain its older Pods.

### 22.2. Appropriate Incident Response

1. Record which **namespace labels and versions** changed.
2. Read **ReplicaSet `FailedCreate`/PodSecurity violations** rather than looking only for Pending Pods.
3. Inspect the **Pod template** being rolled out, including sidecars and init containers.
4. Review prior `warn`/`audit` `restricted` signals to see known unresolved issues.
5. Fix `securityContext` in source manifests or roll back the application to an already compliant version.
6. Verify with server dry-run in the matching staging namespace.
7. Roll out via canary and check Ready state/SLOs.
8. If impact is severe and temporary `enforce` downgrade is necessary, require platform/security approval with an expiration window and audit trail.
9. Review the policy transition process to prevent recurrence.

**Never reflexively delete old Pods**: they may be the last Ready replicas while new Pods remain blocked. Never use node autoscaling to solve an admission failure.

### 22.3. Post-Incident Review

Conduct a postmortem examining:

- Why were `warn`/`audit` `restricted` violations left unresolved before raising `enforce`?
- Were rendered manifests for `initContainer`/sidecars or hook Jobs missed?
- Did CI/CD treat exit code `0` with warnings as full compliance?
- Are namespace labels/versions governed through GitOps?
- Are alerts wired for ReplicaSet `FailedCreate` and PSA rejections?
- Is there a clear canary namespace and rollback procedure?
- Are Java apps verified for non-root, seccomp, and filesystem permissions?

**Success is measured by Ready applications and SLOs, not merely the presence of the `restricted` label.**

## 23. Checklist for Safe Pod Security Admission Adoption

### Confirm Platform and Policy Baseline

- [ ] Which Kubernetes version do the cluster and API server run, and is the **PodSecurity admission plugin** enabled?
- [ ] What unique **Pod Security Standards** requirements apply to that version?
- [ ] Are **defaults** known for namespaces lacking PSA labels?
- [ ] Have all namespace/user/`RuntimeClass` **exemptions** been inventoried?
- [ ] Are other admission webhooks, image policies, `ResourceQuota`, `LimitRange`, or policy engines active?
- [ ] Who holds **`patch namespaces`** permission and who approves PSA label changes?
- [ ] Does each namespace have clear ownership and workload inventories?
- [ ] Are version labels set to **`latest`** or a tested minor version?
- [ ] Have Windows vs. Linux and `RuntimeClass` policies been analyzed separately?

### Design the Three Modes

- [ ] Does **enforce** reflect the strongest level currently safe without unintended downtime?
- [ ] Is **warn=restricted** enabled so deployers see errors early?
- [ ] Is **audit=restricted** enabled and verified to write events to the audit sink?
- [ ] Is there a violation dashboard or report broken down by namespace/owner/template?
- [ ] Is there a remediation plan before raising `enforce`?
- [ ] Are canary namespace rollout and approved label rollback plans documented?
- [ ] Have **`-version`** updates been tested for Kubernetes upgrades?
- [ ] Are warning-only checks clearly distinguished from active enforcement?

### Audit All Pod Templates

- [ ] Have Deployment, StatefulSet, Job, CronJob, DaemonSet, and standalone Pods all been checked?
- [ ] Have all **containers**, **initContainers**, and debug/ephemeral container workflows been reviewed?
- [ ] Is **runAsNonRoot: true** set and UID `0` removed wherever `restricted` requires it?
- [ ] Is **allowPrivilegeEscalation: false** set at container scope?
- [ ] Is **capabilities.drop: ["ALL"]** configured with no disallowed additions?
- [ ] Is **seccompProfile** set to `RuntimeDefault`/`Localhost` rather than `Unconfined`?
- [ ] Are `privileged`, `hostNetwork`/`hostPID`/`hostIPC`, and non-compliant `hostPath` avoided?
- [ ] Have `hostPorts`, `sysctls`, `procMount`, SELinux, and AppArmor been checked against the target version?
- [ ] Are all chosen volume types permitted under `restricted`?
- [ ] Is **readOnlyRootFilesystem** understood as extra hardening rather than a `restricted` requirement?
- [ ] Is **automountServiceAccountToken=false** not mistaken for solving RBAC/Secret security?

### Verify Runtime and Serviceability

- [ ] Do image Dockerfiles/entrypoints run non-root without needing `chown` at startup?
- [ ] Do Java apps have valid writable paths for `/tmp`, caches, logs, and heap dumps?
- [ ] Do PersistentVolume/ConfigMap/Secret permissions align with UID/GID/`fsGroup`?
- [ ] Are sufficient resource requests/limits, storage, and node capacity provisioned independently of PSA?
- [ ] Do readiness/startup probes accurately reflect application readiness?
- [ ] Has binding low ports or requesting special node permissions undergone security review?
- [ ] Is audit/log redaction active so Secrets/tokens do not leak?
- [ ] Are backups/restores planned before altering ownership on stateful PVCs?

### CI/CD, Rollout, and Troubleshooting

- [ ] Are manifests/Helm overlays rendered using environment-specific values?
- [ ] Does the pipeline run **`kubectl apply --dry-run=server`** before applying?
- [ ] Does CI/CD capture and triage Warning headers?
- [ ] Do teams avoid treating Deployment object creation as proof that Pods passed `enforce`?
- [ ] Are **ReplicaSet `FailedCreate`** and Job controller failures monitored?
- [ ] Are SLOs and Ready replica drops monitored after policy rollouts?
- [ ] Does GitOps/source of truth manage namespace labels and Pod templates?
- [ ] Can teams roll back to a previously compliant Pod template release?
- [ ] Do runbooks forbid force-deleting the last live Pods or disabling PSA without approval?
- [ ] Do runbooks separate PSA denials from RBAC, quota, scheduler, and kubelet errors?
- [ ] Do any exemptions have an owner, expiration date, and compensating security controls?
- [ ] Have both positive tests (compliant Pod admitted) and negative tests (privileged Pod denied) been verified safely via dry-run?

## 24. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "PSA is a sidecar that must be installed into Pods" | PSA is an admission plugin inside the API server |
| "PSS and PSA are the same thing" | PSS defines the standard levels; PSA is the evaluation/enforcement mechanism |
| "The privileged level turns on privileged for every container" | PSS `privileged` imposes no PSS restrictions; it does not mutate specs |
| "baseline is the same as restricted" | `restricted` adds non-root, seccomp, capabilities, privilege escalation, and extra restrictions |
| "enforce, warn, audit are three security levels" | They are three behaviors; levels are `privileged`/`baseline`/`restricted` |
| "warn=restricted blocks Pods" | `warn` only emits warnings; it never rejects on its own |
| "audit=restricted means `get events` shows every violation" | API server audit logs differ from Kubernetes Event objects |
| "If enforce=baseline, audit cannot be restricted" | Each mode can independently specify a different level |
| "latest means a policy that never changes" | `latest` tracks changes across API server upgrades |
| "`v1.N` is a literal valid label value" | You must use a real supported minor version |
| "No PSA labels means PSA is completely disabled" | The API server may enforce plugin defaults |
| "A Pod annotation can request a PSA exemption" | Exemptions are configured at the API server plugin level |
| "An exemption skips only a single rule" | PSA exemptions generally bypass all PSA checks for matching requests |
| "`kube-system` must always be completely exempt" | Depends on platform; requires security review and system workload separation |
| "PSA automatically adds `runAsNonRoot` when missing" | PSA validates; it does not mutate/default fields |
| "`readOnlyRootFilesystem` is mandatory for restricted" | It is useful hardening, not a PSS `restricted` requirement |
| "`automountServiceAccountToken=false` is a PSS restricted rule" | It is a separate credential control |
| "CPU requests/limits determine if restricted passes" | PSS checks Pod security fields, not resource scheduling |
| "Setting `securityContext` on the main container alone is enough" | Init containers and sidecars are checked too |
| "`runAsNonRoot=true` guarantees a Java app runs" | Also depends on image `USER`, permissions, writable paths, truststore |
| "`drop ALL` makes Kubernetes auto-add `NET_BIND_SERVICE`" | Any added capability must be explicit and policy-allowed |
| "`RuntimeDefault` seccomp makes apps unexploitable" | It is only one hardening layer |
| "restricted forbids all volumes" | `restricted` permits safer volume types like PVC/`emptyDir`/`projected` |
| "PSA also auto-creates NetworkPolicies" | Network isolation is a separate mechanism |
| "restricted guarantees images have no CVEs" | Image scanning/signing and supply chain policy are still required |
| "A restricted-compliant Pod means its `ServiceAccount` lacks broad access" | RBAC is a separate layer |
| "RBAC `create pods` lets you bypass PSA" | Passed authorization is still subject to admission |
| "`cluster-admin` is automatically exempt from PSA" | Only via configured exemptions, never inferred from RBAC alone |
| "Deployment created successfully means all Pods are valid" | Controllers create Pods afterward and can be denied by `enforce` |
| "Job created means Job Pods will run" | Job controller Pod creation can still be denied |
| "PSA automatically kills old Pods when raising enforce" | No such retroactive eviction occurs |
| "Old Running Pods mean restricted is broken" | Enforcement affects new requests, not deleting old Pods |
| "Scaling HPA replicas fixes PodSecurity errors" | Fix the template or admission violation instead |
| "Adding nodes fixes PodSecurity errors" | Node capacity only affects scheduling after admission |
| "A warning in CI means `apply` must fail" | Warnings and command exit status are not inherently coupled |
| "Having namespace edit rights lets you change enforce freely" | Needs governance, approval, and auditing because many workloads are impacted |
| "Dropping `hostPath` and using PVC guarantees data safety" | Storage backends, file permissions, and backups remain separate concerns |
| "Legacy PSP works unchanged on modern Kubernetes" | PSP was removed in v1.25; migration is required |
| "PSS restricted applies all Linux fields identically to Windows" | Rules vary by OS and Kubernetes version |
| "Safe Pod dry-run success guarantees Ready runtime" | Dry-run does not execute the image, CNI, CSI, or JVM |
| "Disabling PSA is the fastest way to fix an old chart" | Drops protections across workloads; fix templates and review policy instead |
| "Zero warnings guarantees full organizational security compliance" | PSS covers one set of controls; defense in depth is required |

## 25. Self-Check Questions

1. How do **Pod Security Standards** differ from **Pod Security Admission**?
2. What are the three PSS levels? Does the **privileged** level enable `securityContext.privileged` automatically?
3. How do the three PSA modes **enforce**, **audit**, and **warn** behave when a Pod violates policy?
4. Why might you configure **enforce=baseline**, **warn=restricted**, and **audit=restricted** together?
5. What are the six PSA namespace labels?
6. How does **enforce-version: latest** differ from **enforce-version: v1.30**?
7. Why do Kubernetes minor version upgrades require checking PSS labels/versions?
8. When a namespace has no PSA labels, is no policy guaranteed to apply? Why or why not?
9. At which layers of the API server do PSA and RBAC operate?
10. Does PSA mutate Pods to auto-fill missing `securityContext` settings?
11. Why does **runAsNonRoot: true** alone not guarantee a Java image runs successfully?
12. Is **runAsUser: 0** allowed under Linux `restricted`?
13. What is the role of **allowPrivilegeEscalation: false**?
14. Why does `restricted` require **drop ALL** Linux capabilities?
15. Which capability is commonly allowed to be added back under `restricted`, and needs extra review?
16. How do seccomp **RuntimeDefault**, **Localhost**, and **Unconfined** differ under PSS?
17. Why is **readOnlyRootFilesystem: true** useful yet not a `restricted` requirement?
18. Is **automountServiceAccountToken: false** required to pass PSS `restricted`?
19. What risks do **hostNetwork/hostPID/hostIPC** introduce?
20. Why is **hostPath** generally disallowed by `baseline`/`restricted`?
21. Can **emptyDir**, **PVC**, and **projected volumes** be used under `restricted`? Does that make storage automatically secure?
22. If the main container is hardened but an `initContainer` omits `drop ALL`, what can happen?
23. Why can a Deployment object be created yet produce no new Pods?
24. On which resource should you look for **FailedCreate** events when no Pod exists?
25. How do policy warnings on Deployment templates differ from `enforce` on actual Pods?
26. When can PSA affect a Job or CronJob?
27. If `enforce` rises from `baseline` to `restricted`, are running Pods deleted automatically?
28. Why can a replacement Pod be blocked even while the older Pod keeps `Running`?
29. Do audit violations appear by default in **`kubectl get events`**?
30. Why can a warning appear alongside a **`created`** message?
31. What are the three PSA exemption groups and who is authorized to configure them?
32. Why shouldn't a Pod annotation be used to self-exempt from PSA?
33. Why must `RuntimeClass` exemptions be tightly restricted?
34. Is legacy `PodSecurityPolicy` still a standard API in Kubernetes v1.25 and later?
35. For a Java image needing to write `/tmp`, how can you keep a read-only root filesystem working?
36. When seeing **Forbidden: violates PodSecurity**, should you grant `cluster-admin`?
37. If a Pod passes PSA yet hits `FailedScheduling`, what conditions should you inspect?
38. If a Pod passes PSA yet enters `CrashLoopBackOff` with `Permission denied`, what should you investigate?
39. In the lab, why is the privileged Pod tested via **server-side dry-run** only?
40. Why can a baseline-only dry-run emit warnings without being blocked?
41. After raising `enforce=restricted` in the lab namespace, how does the outcome change for the same baseline-only Pod?
42. Why does **PSA compliance** not imply NetworkPolicy, Secret RBAC, and image scanning are satisfied?
43. With HPA, why shouldn't low `availableReplicas` caused by PSA be treated via node autoscaling?
44. How should a CI/CD pipeline handle warnings before enforcing `restricted` in production?
45. When changing namespace PSA labels, what canary/rollback/audit steps are needed?
46. Why must **Windows vs. Linux** differences be checked by policy version?
47. When encountering violations in system namespaces, why are dedicated namespace isolation and exemption reviews required?
48. What details should you send to the security/platform team when PSA denies a Pod?
49. Why do pinned PSS versions reduce rollout risk without replacing security updates?
50. Which methods let you verify both Pods that **must be allowed** and Pods that **must be rejected** without creating real dangerous workloads?

**Key Takeaway:** **Pod Security Admission evaluates `PodSpec` against Pod Security Standards**, featuring three levels (**privileged, baseline, restricted**) and three behaviors (**enforce, audit, warn**). **Enforce blocks non-compliant Pods; warn alerts deployers ahead of time; audit supports systematic observability**, with each mode configurable to its own level/version via **namespace labels**. Enforce **does not delete older running Pods** and **does not necessarily reject Deployment objects before controllers create Pods**. To pass **restricted on Linux**, Pods must configure non-root execution, privilege escalation, capabilities, seccomp, and approved volumes properly; PSA **does not auto-mutate manifests** or replace RBAC, NetworkPolicy, image scanning, or storage safety. Always **warn/audit first, fix Pod templates, test with server dry-run, roll out via canary, monitor `FailedCreate`/Ready/SLOs, and only then raise `enforce`**. Exemptions require platform/security review, and real privileged Pods should never be run solely to test policy.
