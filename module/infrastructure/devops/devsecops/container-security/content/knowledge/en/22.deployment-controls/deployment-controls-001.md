# Pod Security Standards and the Privileged, Baseline, and Restricted Levels

> **Module:** `DEVSECOPS_CONTAINER_SECURITY` — container security across build, distribution, and workload operation: image design, scanning, SBOM, registry, Linux privileges, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response.  
> **Chapter:** Deployment Controls.  
> **Focus:** Properly understand **Pod Security Standards (PSS)** and how to use **Pod Security Admission (PSA)** to apply the **Privileged, Baseline, and Restricted** levels during Kubernetes deployment.  
> **Boundaries:** All cluster, namespace, Pod, and image names in the examples are for learning purposes. Commands that modify resources must only be executed on a lab cluster/namespace where the learner has been granted permissions. Do not change labels on production or system namespaces just to test a policy.

## 1. Opening Scenario: Scanned Image, Yet the Pod Can Still Access the Host

An operations team built a minimal image, ran a vulnerability scanner, and signed the image by digest. However, a Kubernetes manifest still declares:

```yaml
# UNSAFE CONFIGURATION EXAMPLE — DO NOT DEPLOY.
apiVersion: v1
kind: Pod
metadata:
  name: unsafe-example
  namespace: training-pss
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.example.invalid/demo/app@sha256:<approved-digest>
      securityContext:
        privileged: true
      volumeMounts:
        - name: host
          mountPath: /host
  volumes:
    - name: host
      hostPath:
        path: /
```

Even though the image may be signed and scanned, this Pod requests sharing the PID namespace with the node, running a privileged container, and mounting the host filesystem. These are **deployment-time** privileges and are not resolved by image scanning alone.

**Pod Security Standards** provide security condition sets with increasing strictness; **Pod Security Admission** can inspect Pods before creation to restrict these risky declarations.

### 1.1. Core Questions

1. How do Privileged, Baseline, and Restricted differ?
2. Why does Baseline not yet guarantee that processes run as non-root?
3. Which `securityContext` fields does a Restricted Pod need?
4. Who decides which namespace uses enforce, audit, or warn?
5. If a Deployment is created but its Pods are rejected, is that a contradiction?
6. Are already-running Pods automatically deleted when a namespace switches to Restricted?
7. Can exceptions be used for networking/storage systems without opening permissions cluster-wide?
8. Does PSS replace image signatures, Secrets RBAC, NetworkPolicy, or runtime detection?

### 1.2. Technical Takeaway

**PSS sets Pod configuration standards; PSA checks configurations at admission time.** Both mechanisms are very useful, but they do not replace full controls for identity, supply chain, networking, secrets, and runtime process behavior.

## 2. Learning Objectives and Verifiable Outcomes

After this lesson, learners can:

- Distinguish between PSS (the standard), PSA (the admission controller), and the legacy PodSecurityPolicy.
- Accurately explain the purpose of the Privileged, Baseline, and Restricted levels.
- Identify restricted Pod field groups: host namespaces, hostPath, host ports, privilege escalation, Linux capabilities, seccomp, AppArmor, SELinux, sysctls, and volumes.
- Write a Pod/Deployment complying with Restricted for Linux workloads when the image genuinely supports it.
- Apply namespace labels for `enforce`, `warn`, `audit`, and pin an appropriate version.
- Predict admission behavior for direct Pods and controller-created Pods.
- Inspect `initContainers`, `ephemeralContainers`, and multi-container configurations.
- Analyze how PSS applies on Windows/Linux and differences across policy versions.
- Build a migration plan from audit/warn to enforce without causing unexpected outages.
- Analyze audit annotations, events, and denied errors from the API server.
- Design time-bound exceptions/break-glass controls compensated by other protection layers.
- Execute safe lab negative tests, readbacks, and rollout impact checks.

### 2.1. Passing Criteria

Work is considered passing when the learner can identify the namespace's **policy level + mode + version**; accurately pinpoint why a Pod was rejected; fix the manifest without disabling all controls; prove that one valid Pod and one violating Pod are handled properly; and clearly state the risks that PSS does **not** address.

## 3. PSS, PSA, and PodSecurityPolicy Are Not the Same

| Concept | What Is It? | Role |
|---|---|---|
| **Pod Security Standards (PSS)** | A set of Pod configuration standards with three levels | Defines which configurations are allowed at each level |
| **Pod Security Admission (PSA)** | Built-in Kubernetes admission controller | Evaluates Pods against PSS based on labels/config |
| **PodSecurityPolicy (PSP)** | Legacy policy API/mechanism, removed from modern Kubernetes | Not used for new deployments |
| **ValidatingAdmissionPolicy / webhook / policy engine** | Extensible admission mechanisms | More specific constraints: image, workload, labels, owner, exceptions |
| **RBAC** | Kubernetes resource authorization | Decides who can create/modify Pods, namespaces, roles, policies |
| **Runtime security** | Seccomp/LSM, telemetry, behavioral detection | Reduces and detects actual behavior after a Pod starts running |

PSP was removed from Kubernetes in version 1.25. Modern clusters typically use PSA alongside other policy engines when more flexible criteria are needed. Do not copy an old PSP manifest and assume it is enforced by the API server.

### 3.1. PSS Is a Standard, Not a Pod Label

There is no single `securityStandard: restricted` field inside PodSpec that automatically makes a Pod secure. PSS describes **multiple conditions** on PodSpec. The enforcement mechanism can be PSA, a validating policy/webhook, or a policy engine supporting PSS.

### 3.2. PSA Focuses on the Namespace

In typical configurations, the PSS level for PSA is selected using namespace labels (per mode). Exemptions are configured on the admission controller via dedicated administrative mechanisms, not arbitrary labels assigned by users on a Pod.

### 3.3. Not "One Single Test for All of Kubernetes"

PSS changes across Kubernetes versions; operating systems, runtime support, and policy engines affect details. Therefore, always record the **Kubernetes version**, **PSS policy version**, and **mode** when designing/testing.

## 4. Three Levels: Privileged, Baseline, Restricted — Same Reference Frame, Different Goals

| Level | Goal | Allowed Permissions Compared to Other Levels | Intended For |
|---|---|---|---|
| **Privileged** | Applies no PSS restrictions | Can declare very high privileges if other mechanisms allow | System components needing special host access; use only under strict control |
| **Baseline** | Blocks configurations commonly known to enable privilege escalation | May still allow root and some configurations lacking strict hardening | Initial workload migration, broad compatibility |
| **Restricted** | Follows current Pod hardening best practices | Adds non-root, no privilege escalation, capability drops, seccomp, and volume limits | Target default for production application workloads |

### 4.1. Level Relationship

**Restricted ⊂ Baseline ⊂ Privileged** when considering the set of configurations allowed by PSS at the same policy version; these can be viewed as progressively stricter levels. Distinguish the **Privileged** level name from the `securityContext.privileged: true` field: choosing the Privileged level does not mean every container automatically runs privileged; it only means PSS does not forbid that configuration.

### 4.2. The Privileged Level Is Not a "Security-Exempt" Environment

A namespace at the Privileged level can still be controlled by RBAC, admission webhooks, cloud IAM, image policy, NetworkPolicy, Linux/LSM, and infrastructure restrictions. However, **PSS Privileged does not prevent Pods from declaring privileged fields**, so it is unsuitable as a default for applications.

### 4.3. Baseline Is a Minimum Compatibility Level, Not the Final Destination

A Pod passing Baseline may still run as root, omit `allowPrivilegeEscalation: false`, or fail to drop all Linux capabilities. That is why Baseline reduces obviously risky configurations without replacing Restricted.

### 4.4. Restricted Does Not Prove a Process Is Vulnerability-Free

Restricted checks configuration; it does not scan for CVEs, verify who signed the image, know whether application logic has injection flaws, or check business API permissions. Restricted is one layer in defense-in-depth.

## 5. Threat Model by PSS Level

```mermaid
flowchart TD
    A["Pod manifest submitted"]
    B{"Effective PSS level?"}
    P["Privileged: no PSS restrictions"]
    L["Baseline: block known risky Pod settings"]
    R["Restricted: Baseline + strict hardening"]
    X["Other controls: RBAC, image trust, network, secrets, runtime"]
    A --> B
    B --> P
    B --> L
    B --> R
    P --> X
    L --> X
    R --> X
```

### 5.1. Risks PSS Aims to Reduce

- Privileged containers can access kernel/host resources beyond requirements.
- Host namespaces weaken network/process/IPC isolation.
- HostPath mounts the node filesystem into the Pod.
- Powerful Linux capabilities, unconfined seccomp, or privilege escalation expand a process's action scope.
- Unsafely configured SELinux/AppArmor/sysctls/proc mounts can reduce host isolation.
- Root processes and broad volume types increase the blast radius of an application RCE.

### 5.2. Principals and Assets to Protect

| Principal / Asset | At-Risk Resources | Security Question |
|---|---|---|
| Application Pod | App data, Secret mounts, service tokens | Does the Pod have excessive privileges? |
| Kubelet/node | Host filesystem, kernel, other workloads | Are there host namespaces/hostPath/privileged settings? |
| Kubernetes API | PodSpec, secrets, RBAC | Who is allowed to create/modify Pods? |
| Cluster operator | CNI/CSI/monitoring/system components | How much special privilege is truly required? |
| Supply-chain publisher | Image registry/signature | Is the artifact from the right trusted source? |
| Other tenants | Pods on the same node/namespace | Is there a path across the trust boundary? |

### 5.3. Do Not Equate Admission with Absolute Isolation

A Pod satisfying Restricted still shares the node kernel with other containers (unless using another sandbox/runtime), can still reach services over the network per policy, and can still read legitimately mounted Secrets. PSS does not turn a container into a VM.

## 6. Core Control Groups Across the Three Levels

The following table is a **learning model**; exact field/value lists must be verified against the PSS specification of the Kubernetes/PSS version in use.

| Control Group | Privileged | Baseline | Restricted |
|---|---|---|---|
| Host network/PID/IPC | Not blocked by PSS | Disallows host namespaces | Retains Baseline limits |
| Privileged containers | Not blocked by PSS | Forbids `privileged: true` | Retains Baseline limits |
| HostPath volumes | Not blocked by PSS | Directly forbidden | Retains Baseline limits + only specific volume types |
| Host ports | Not blocked by PSS | Forbidden or allowlist-only depending on engine; built-in PSA has no arbitrary hostPort allowlist | Retains Baseline limits |
| Linux capabilities | Not blocked by PSS | Blocks adding capabilities outside the allowed set | Must drop `ALL`; only allows adding `NET_BIND_SERVICE` per policy |
| Privilege escalation | Not blocked by PSS | Not always required to be false | Requires `allowPrivilegeEscalation: false` for Linux |
| Running as non-root | Not blocked by PSS | Not required | Requires non-root and forbids declaring `runAsUser: 0` where applicable |
| Seccomp | Not blocked by PSS | Forbids `Unconfined` | Requires valid `RuntimeDefault` or `Localhost` |
| AppArmor/SELinux | Not blocked by PSS | Rejects configurations outside the safe set | Inherits Baseline plus additional conditions per version |
| Proc mount, sysctls | Not blocked by PSS | Restricts dangerous types/values | Inherits Baseline |
| Volume types | Not blocked by PSS | Blocks hostPath | Restricted only accepts the allowed set of volume types |

### 6.1. Controls at Pod and Per-Container Level

Many conditions apply to `spec.containers`, `spec.initContainers`, and `spec.ephemeralContainers`. An application container meeting Restricted with a privileged init container still causes the **entire Pod** to fail compliance.

### 6.2. Some Fields May Be Omitted

PSS does not require every field to appear in every location the same way: you can use a Pod-level `securityContext` satisfying the rule so containers inherit it, or certain default values may already be valid in Baseline. However, **never assume missing values are always valid** in Restricted; in particular, non-root, seccomp, and capability drops need explicit configuration when required by policy.

## 7. Baseline: Host Namespaces, Privileged Mode, and Host Filesystem

### 7.1. Host Namespaces

Enabling `hostNetwork`, `hostPID`, or `hostIPC` can let a Pod share the corresponding namespace with the node. Baseline does not allow these host namespace modes.

```yaml
# POD-LEVEL ATTRIBUTE SAMPLE: valid regarding host namespaces for Baseline/Restricted.
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
```

Usually these fields can be omitted to use the default value `false`. Setting them to `false` only addresses the host namespaces group and is not sufficient for Restricted.

### 7.2. Privileged Container

`securityContext.privileged: true` removes many container isolation layers and can grant broad permissions on the host depending on the runtime. Both Baseline and Restricted forbid it.

```yaml
# Container securityContext not requesting privileged mode.
securityContext:
  privileged: false
```

Setting `false` or omitting it usually satisfies this control; Restricted still requires several additional fields.

### 7.3. HostPath

A `hostPath` volume mounts a file/directory from the node into the container. Mounting `/var/run`, `/etc`, or `/` can expose runtime sockets, kubelet credentials, or host files. Baseline forbids `hostPath` **in PodSpec**. Do not legitimize `hostPath` by setting `readOnly: true`; a read-only mount can still expose sensitive information.

### 7.4. HostPort

`hostPort` exposes a container port through the node network depending on the CNI/runtime implementation. PSS Baseline has rules restricting host ports; built-in PSA does not provide arbitrary hostPort allowlist configuration like a general policy engine. The standard design for application Pods is **not declaring hostPort**, using a Service/Ingress/Gateway with authentication/network policy instead.

### 7.5. System Components Needing Host Privileges

CNI, CSI, kube-proxy, node-exporter, or host agents may have genuine needs for `hostNetwork`/`hostPID`/`hostPath`/`privileged`. Do not place them in an application namespace and switch the entire namespace to Privileged. Separate namespaces/identities, reviewed policies/exemptions, runtime/node restrictions, and auditing are required.

## 8. Baseline: Linux Capabilities and `procMount`

Linux capabilities split traditional root privileges into smaller units, such as `NET_BIND_SERVICE`. At Baseline, PSS limits which capabilities can be **added**; you cannot arbitrarily add `SYS_ADMIN` or `NET_ADMIN`.

### 8.1. Baseline Does Not Mean Drop ALL

A Baseline Pod may omit `capabilities.drop: ["ALL"]`. Therefore, a process may still retain default capabilities granted by the runtime/security context, within Baseline bounds. Restricted further tightens this to require dropping `ALL` and only allows adding `NET_BIND_SERVICE` conditionally.

### 8.2. Non-Compliant Baseline Example

```yaml
# VIOLATING EXAMPLE: do not deploy.
securityContext:
  capabilities:
    add:
      - SYS_ADMIN
```

`SYS_ADMIN` is a very powerful capability that can significantly expand the attack surface. Do not "fix" an error by switching the application namespace to Privileged if the program only needs a minor operation; review the application/runtime design.

### 8.3. `procMount`

Depending on how `/proc` is mounted, a process can access different information/kernel interfaces. Baseline requires the `Default` value or an omitted configuration depending on version/policy; unmasked modes should not be used for application workloads.

### 8.4. Capabilities at Pod vs. Container Level

Capabilities typically reside in `containers[*].securityContext`. With multiple init/sidecar/ephemeral containers, every container must be evaluated. Never inspect only the first container during a policy review.

## 9. Baseline: Seccomp, AppArmor, SELinux, Sysctls

### 9.1. Seccomp at Baseline

PSS Baseline forbids declaring `seccompProfile.type: Unconfined` where the policy applies. This does **not necessarily require** the manifest to declare `RuntimeDefault`; that is a Restricted requirement for applicable Linux cases.

### 9.2. AppArmor

AppArmor can restrict filesystem/process behavior on supported hosts. PSS has rules avoiding explicit `Unconfined` and limiting profile configurations by policy version. API field/annotation representations vary across Kubernetes versions; only use configurations matching node support and cluster documentation.

### 9.3. SELinux

PSS restricts allowed SELinux user/role/type fields; the set of accepted types depends on the policy version. Do not invent a custom SELinux type or alter node policies just to get a Pod past admission without a security review.

### 9.4. Sysctls

Certain sysctls are namespaced/safe depending on policy version; other sysctls affect the host kernel/network and are disallowed by Baseline. Do not use `securityContext.sysctls` to request arbitrary values; consult the **allowed** list for the actual PSS/Kubernetes version.

### 9.5. Kernel/Runtime Compatibility

PSS evaluates the PodSpec, whereas seccomp, AppArmor, and SELinux also depend on kernel/runtime/node support. A Pod that passes admission can still fail at runtime if the node lacks the `Localhost` profile or corresponding policy support. Verify node images, OS, CRI, and security profiles as part of acceptance testing.

## 10. Restricted Additions: Non-Root and Privilege Escalation

Restricted aims to reduce consequences when an application process suffers RCE or a library is exploited.

### 10.1. Non-Root Is a Configuration Requirement

For Linux, Restricted requires running in non-root mode (`runAsNonRoot: true`) at the Pod/container level per inheritance rules and forbids declaring `runAsUser: 0`. Example:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
```

`runAsUser: 10001` is a sample choice, not a mandatory UID for every image. The application must have compatible file ownership, permissions, and runtime assumptions.

### 10.2. Is Declaring Only `runAsUser: 10001` Enough?

Not necessarily. Restricted checks `runAsNonRoot` and `runAsUser` according to PSS conditions; a positive UID value alone does not substitute for every field. Always inspect the complete spec and policy version.

### 10.3. `allowPrivilegeEscalation: false`

Restricted requires this field for Linux containers where the rule applies. It corresponds to blocking certain privilege escalation paths (such as setuid/setgid binaries) via `no_new_privs` on Linux.

```yaml
securityContext:
  allowPrivilegeEscalation: false
```

Do not misunderstand this as meaning the process cannot perform any privileged actions: the process still has legitimate permissions based on its UID, group, capabilities, mounted credentials, and network service identities.

### 10.4. Root in the Image vs. Root at Runtime

An image may use root during build stages, but a Restricted Pod must not launch the app process under UID 0 per policy. An image with `USER 0` or needing to write to root-owned paths may need to be rebuilt or have ownership fixed before meeting Restricted.

### 10.5. Writable Files and Non-Root

An app may need an `emptyDir` for cache or its own PVC; constrain UID/group/`fsGroup` and mount permissions rather than switching the whole container to root. Test startup, probes, log writing, and workload shutdown.

## 11. Restricted Additions: Dropping Capabilities and Explicitly Declaring Seccomp

### 11.1. Mandatory Drop `ALL` for Linux Containers

Restricted requires Linux containers to drop all capabilities and only allows adding `NET_BIND_SERVICE` if needed, depending on the policy version.

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
  allowPrivilegeEscalation: false
```

Some services need to bind low ports; before adding `NET_BIND_SERVICE`, consider running the application on an unprivileged port and having a Kubernetes Service map the external port.

### 11.2. Why Does Baseline Accept What Restricted Rejects?

A container without `capabilities.drop` can pass Baseline if it adds no forbidden capability. However, Restricted explicitly requires dropping `ALL`; this illustrates the difference between "not doing something dangerous" and "explicitly declaring full hardening policy".

### 11.3. Seccomp in Restricted

A Restricted Linux Pod must have a valid seccomp profile such as `RuntimeDefault` or `Localhost` per inheritance rules; it cannot declare `Unconfined` or omit it where required by policy.

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
```

`Localhost` requires a matching profile already provisioned and managed on the node, not just an arbitrary string name. `RuntimeDefault` depends on the runtime's default seccomp profile; track node/runtime versions and test application functionality.

### 11.4. Container-Level Overrides Can Cause a Pod Violation

If Pod-level `securityContext.seccompProfile.type: RuntimeDefault` is set, but an init container declares `Unconfined`, the Pod will fail Restricted. Check Pod/container configuration precedence and all container kinds.

### 11.5. Linux Conditions Do Not Apply the Same Way to Windows

Some rules such as Linux capabilities, `allowPrivilegeEscalation`, seccomp, and `runAsNonRoot` are not applied identically to Windows Pods when the policy version is aware of `spec.os.name`. Do not copy a Linux template directly into a Windows Pod and conclude it is safe; use appropriate Windows policies and HostProcess controls.

## 12. Restricted Limits Volume Types and Why PVCs Still Need Review

Restricted only permits the set of volume types defined in PSS, typically including:

- `configMap`
- `csi`
- `downwardAPI`
- `emptyDir`
- `ephemeral`
- `persistentVolumeClaim`
- `projected`
- `secret`

**Direct `hostPath` is not in the allowed set.** Verify the official list for the selected version.

### 12.1. CSI/PVC Can Still Open Paths to Sensitive Data

PSS evaluates `PodSpec`; it does not guarantee the backend PVC/CSI driver only serves harmless data. A volume with an allowed PVC type can still hold sensitive application data or be backed by weakly configured storage. Separate StorageClass policies, access modes, filesystem permissions, and audits are needed.

### 12.2. An Allowed Secret Volume Does Not Mean the Secret Is Safe

`secret` is an allowed volume type in Restricted, yet a Pod can still mount credentials. PSS does not check ServiceAccount RBAC, who can use which Secret, or the secret manager lifecycle. Use admission/RBAC/secret isolation for those controls.

### 12.3. `emptyDir` and Writable Paths

A read-only root filesystem can still have a writable `emptyDir`. This is a sound way to provide scratch space for non-root apps when permissions are correct. However, **`readOnlyRootFilesystem` is not a mandatory requirement of PSS Restricted**; do not list it as mandatory when explaining PSS, even though it is useful hardening.

### 12.4. Indirect HostPath Through the Storage Layer

A Pod using a PVC may be backed by a PV/CSI configuration with host-access implications depending on the backend. PSS Restricted does not automatically inspect every PV/StorageClass parameter or CSI controller policy. Storage boundaries must be governed separately.

## 13. Init Containers, Sidecars, and Ephemeral Containers Must Follow the Same Standard

A Pod does not contain only regular `containers`. A manifest may include:

- `initContainers` for setup/data migration;
- Sidecars (some represented as init containers with an appropriate restart policy, depending on Kubernetes version);
- `containers` running the application;
- `ephemeralContainers` added during debugging.

### 13.1. Commonly Overlooked Scenarios

| Component | Common Violation | Remediation |
|---|---|---|
| Main app | `runAsUser: 0` | Switch image/runtime to non-root |
| Init container | Runs as root to `chown` a volume | Use FS permissions/`fsGroup`/controlled init job |
| Sidecar proxy | Missing `capabilities.drop: ["ALL"]` | Set its own `securityContext` |
| Log shipper | Wants to mount `/var/log` hostPath | Use a separate node agent/collection architecture |
| Ephemeral debugger | Default debug image runs as root | Approved non-root debug image/profile |
| CNI/CSI daemon | Uses hostNetwork/privileged | Separate platform/system namespace, governed exception |
| Migration job | Localhost seccomp absent on node | Choose RuntimeDefault or provision profile |

### 13.2. Do Not Loosen the Entire Namespace for One Init Container

If an init container needs root to fix ownership on startup, find a sustainable solution: build the image with proper ownership, configure `fsGroup` where feasible, fix PVC ownership via a controlled admin migration, or use a separate approved operational workload. Widening to Privileged for all applications is usually excessive.

### 13.3. Ephemeral Debug Containers Can Be Rejected by PSA

Adding `ephemeralContainers` updates the Pod via a subresource and can be checked by admission against PSS. A debug profile running as root/privileged in a Restricted namespace can fail, even while the original Pod continues running normally.

### 13.4. Do Not Assume Ephemeral Containers Can Be Immediately Removed from the Pod Spec

Ephemeral containers have different lifecycle characteristics from regular containers. If a privileged debug session is required, use a sandbox/copy Pod or an approved incident procedure; do not disable enforcement on a production namespace just to run a diagnostic tool.

## 14. Linux and Windows Pods: Policy Must Understand the Operating System

PSS distinguishes between Linux and Windows. Certain fields such as Linux seccomp, Linux capabilities, and privilege escalation do not have the same semantics on Windows. Modern policy versions can use `spec.os.name` to apply Linux-specific controls only to Linux Pods.

### 14.1. Explicit PodSpec OS Example

```yaml
spec:
  os:
    name: linux
```

This is an illustrative fragment, not a complete manifest. Do not change `spec.os.name` to `windows` to bypass Linux checks and expect a Linux container to run: kubelet/container runtime and admission also enforce OS compatibility conditions.

### 14.2. Windows HostProcess

Windows HostProcess containers can interact at the host level. PSS has rules restricting host processes depending on policy version. When using Windows workloads, review host isolation, Windows identity, group/service accounts, runtime, and node security policies.

### 14.3. Cross-Platform Policy Versions

For clusters with both Linux and Windows nodes, do not use a single Linux YAML checklist as the sole criterion. Record Kubernetes/PSS versions and apply manifests/tests separated by OS, especially when a policy version introduces new rules.

## 15. Sample Restricted Linux Pod for a Simple Application

Below is a manifest containing the core conditions typically required by Restricted. It **does not prove the application is comprehensively secure**: image, runtime, secrets, network, and API identity must be checked separately.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restricted-demo
  namespace: training-pss
  labels:
    app: restricted-demo
spec:
  os:
    name: linux
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      imagePullPolicy: IfNotPresent
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
        privileged: false
        readOnlyRootFilesystem: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

### 15.1. What Is PSS vs. What Is Additional Hardening?

- `runAsNonRoot`, `runAsUser != 0`, `allowPrivilegeEscalation: false`, `drop: ALL`, and valid seccomp are especially critical for Restricted.
- `readOnlyRootFilesystem: true` is **additional hardening**, not a mandatory requirement of PSS Restricted.
- `automountServiceAccountToken: false` is **credential/API identity protection**, not a PSS Restricted requirement.
- `resources.requests/limits` help manage resources/DoS, but are **not** PSS Restricted.
- Pinning an image by **digest** is better than using a tag for production; the `pause:3.10` form is only for a readable lab example, not a production release image recommendation.
- The `pause` image is for policy testing, not an enterprise app. Startup behavior and availability depend on whether the cluster has registry access or a cached image.

### 15.2. When the App Image Does Not Support Non-Root

Do not remove `runAsNonRoot` to force the Pod past admission. Fix Dockerfile/image ownership/runtime paths, run pipeline scans, test functionality, and only then deploy. Some images contain setuid binaries or startup scripts assuming UID 0; review the design.

### 15.3. Do Not Add "Just in Case" Privileges

Do not declare `hostNetwork`, `hostPID`, `hostIPC`, `privileged`, `hostPath`, `NET_ADMIN`, or `SYS_ADMIN` unless the application has a verified requirement and approval. Fewer capabilities mean a smaller blast radius when RCE occurs.

## 16. Restricted Deployment: `securityContext` in the Right Place

When adding hardening to a Deployment, `securityContext` belongs on the **Pod template** rather than top-level Deployment metadata.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: training-pss
spec:
  replicas: 2
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/approved/payments@sha256:<verified-image-digest>
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
            readOnlyRootFilesystem: true
          volumeMounts:
            - name: scratch
              mountPath: /tmp
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
      volumes:
        - name: scratch
          emptyDir: {}
```

The digest placeholder must be replaced with a real digest whose signature/provenance has been verified; the image must support UID 10001, port 8080, no privilege escalation, and writable `/tmp`. Do not apply the template verbatim to production. `emptyDir` is allowed by Restricted; limit capacity and secure contents per policy.

### 16.1. Pod Template Is Not the Deployment Object

PSA `enforce` applies directly when a Pod is created, whereas creating/updating a Deployment/ReplicaSet is handled differently (see the section on controller admission). Therefore, a Deployment resource can exist while Pods subsequently created by the controller are denied. Always inspect `Deployment.status`, ReplicaSet events, and Pods—do not stop at "kubectl apply succeeded".

### 16.2. Sidecars Must Comply Per Container

Adding a sidecar and forgetting `allowPrivilegeEscalation: false` or `drop ALL` is a common mistake. Even if the main container complies, the Pod can fail Restricted. Inspect every entry in `containers[]`, `initContainers[]`, and ephemeral updates.

## 17. Namespace Labels Select Mode and Level for PSA

PSA uses labels following this pattern:

```text
pod-security.kubernetes.io/enforce: restricted
pod-security.kubernetes.io/warn: restricted
pod-security.kubernetes.io/audit: restricted
pod-security.kubernetes.io/enforce-version: v1.34
pod-security.kubernetes.io/warn-version: v1.34
pod-security.kubernetes.io/audit-version: v1.34
```

This example **pins policy version v1.34** for illustration. Only use it when the API server supports that version; in practice, choose a PSS version compatible with the cluster with a migration/test plan. The value `latest` can be useful in labs, but changes upon Kubernetes upgrades.

### 17.1. Meaning of the Labels

- `enforce`: rejects creating/updating violating Pods at enforcement points.
- `warn`: sends client/user-facing warnings for checked requests, exposing violations without blocking on its own.
- `audit`: adds audit annotations/records on violations per configured policy and audit pipeline.
- `*-version`: specifies the PSS version used for the corresponding mode.

### 17.2. The Three Modes Can Be at Different Levels

For example, during migration: `enforce=baseline`, `warn=restricted`, `audit=restricted`. Workloads not yet meeting Restricted can still be created if they meet Baseline, while operations teams receive warnings/audit data for remediation before tightening enforcement.

### 17.3. Setting Labels Directly on a Namespace

```bash
# ONLY execute on a lab namespace you created and are authorized to modify.
kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

This illustrative command uses `latest` if version labels are not explicitly pinned; do not apply to `kube-system` or production namespaces. If the namespace does not exist yet, it must be created through a separate process; changing labels can emit warnings about existing Pods.

### 17.4. Do Not Confuse Namespace Labels with Pod Labels

Setting `pod-security.kubernetes.io/enforce=restricted` on a **Pod** does not configure PSA for the namespace. PSA uses the appropriate labels on the **Namespace**; verify Namespace metadata and actual admission configuration.

## 18. Enforce, Warn, and Audit: Three Outputs, Three Purposes

| Mode | Reaction on Pod Violation | Feedback Data | Used For |
|---|---|---|---|
| `enforce` | Rejects the violating Pod request at the enforcement point | API error/Forbidden with reason details | Preventing risky configurations from appearing |
| `warn` | Does not deny solely because of warn | Warning response on supported clients | Early feedback for developers/operators |
| `audit` | Does not deny solely because of audit | Audit annotations/events in backend | Fleet visibility and migration readiness |

### 18.1. One Request Can Produce Multiple Outcomes

With `enforce=baseline` and `warn=restricted`, a Pod passing Baseline but failing Restricted can be created with a warning. If the Pod fails Baseline, enforce rejects it. Do not treat the presence of a warning as proof that a Pod was blocked.

### 18.2. Audit Needs a Real Pipeline

Setting `audit=restricted` does not automatically create a dashboard or guarantee infinite log retention. You need an audit policy/backend, storage, retention, read permissions, and detectors. Audit annotations are only useful if a system collects and monitors them.

### 18.3. Warnings Can Be Ignored

Warnings appear in compatible clients, but are not a hard gate. Build pipelines should have static/admission testing and stage-based blocking criteria. Do not switch to `enforce=restricted` before checking dependencies and updating manifests.

### 18.4. Three Modes Are Three Independent Evaluations

Each mode can specify a different PSS level and version. Release reviews must record all three, not just an arbitrary `security=restricted` tag.

## 19. PSA with Pods, Deployments, and Controllers: A Common Misconception

### 19.1. Direct Pods

When creating/updating a Pod, PSA evaluates PSS according to the corresponding policy; in `enforce` mode, non-compliant Pods are rejected at admission. Note that updating certain Pod fields may follow specific rules to avoid needlessly disrupting existing resources; do not assume every update is processed identically to a new Pod creation.

### 19.2. Deployments and Controller Pod Templates

Built-in PSA typically applies `warn/audit` when creating/updating workload controllers such as Deployment/DaemonSet/StatefulSet/Job templates, while **`enforce` does not necessarily block the controller object immediately**. The controller later creates Pods; at that point, Pod creation can be denied.

Important consequence: `kubectl apply -f deployment.yaml` succeeding does **not** prove replicas are Running. Check Deployment rollout status, ReplicaSet events, and admission deny logs.

### 19.3. Existing Pods Are Not Automatically Deleted

Switching a namespace from Baseline to Restricted does not automatically evict all old Pods simply because they fail the standard. However, when new Pods are created after scale-out, rescheduling, rollout, or node loss, Restricted enforce can block them.

### 19.4. Controller Reconciliation and Availability

A Deployment with pre-existing running Pods can look healthy even if its current template violates policy. Upon changing replica count or rolling out an update, new Pods are denied and the rollout stalls. Before tightening the mode, test all Pod templates and related init/ephemeral containers.

### 19.5. Server-Side Dry-Run Is Useful, Not Production

`kubectl apply --dry-run=server` sends the request through many parts of admission if supported by configuration; it helps catch some errors without persisting the resource. However, test **actual Pod creation** in a lab namespace because controller templates, webhook behavior, RBAC, and image pull/runtime can differ.

## 20. Pinning PSS Versions and Avoiding Policy Drift

PSS can add/modify restrictions over time as Kubernetes evolves. With `*-version=latest`, a cluster upgrade can alter admission semantics.

### 20.1. Two Strategies

| Strategy | Benefit | Cost/Risk |
|---|---|---|
| `latest` | Receives policy updates when upgrading Kubernetes | Can introduce unexpected warnings/denials after an upgrade |
| Pin `v1.N` | Stable policy behavior during migration | Must proactively test and update when upgrading versions |

### 20.2. Version Pinning Example in a Lab

```bash
# ONLY on clusters supporting policy version v1.34; do not use without verification.
kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce-version=v1.34 \
  pod-security.kubernetes.io/warn-version=v1.34 \
  pod-security.kubernetes.io/audit-version=v1.34 \
  --overwrite
```

This is merely an illustrative version, not a recommendation for every cluster to stay on v1.34 forever. Check policy versions supported by the API server and upgrade schedules, auditing/warning results against the target release.

### 20.3. Do Not Pin Indefinitely

Pinning too old a version can miss security improvements in newer PSS releases. Use version pinning to reduce unintended breakage, but assign an owner and deadline for policy upgrades rather than keeping weaker rules indefinitely.

### 20.4. Record Release Metadata

Audits should store: cluster version, mode levels, mode versions, namespace labels, workload/image digest, test evidence, exemptions, and approver. If a Pod is denied after an upgrade, this information helps identify policy changes instead of guessing image errors.

## 21. Phased Migration from Baseline to Restricted

For an organization not yet enforcing Restricted, transition by namespace, service tier, and rollout window.

```mermaid
flowchart TD
    I["Inventory namespaces, workloads and current risks"]
    B["Enforce Baseline"]
    O["Warn+Audit Restricted, version pinned"]
    F["Fix images, init, sidecars, volumes, seccomp"]
    T["Test direct Pods and controller-created Pods"]
    G{"All required workloads pass? "}
    W["Owner exception or remediation ticket"]
    R["Enforce Restricted in target namespace"]
    M["Monitor rollouts, new nodes, debug flows"]
    I --> B --> O --> F --> T --> G
    G -->|"No"| W --> F
    G -->|"Yes"| R --> M
```

### 21.1. Phase 0 — Inventory

- List namespaces, owners, cluster versions, and PSA labels/config.
- List Deployments, StatefulSets, DaemonSets, Jobs/CronJobs, and direct Pods.
- Identify init/sidecar/ephemeral debug requirements.
- Find `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `privileged`, extra capabilities, and sysctls.
- Check Linux/Windows workloads and CNI/CSI/host agents.
- Classify images needing rebuilds for non-root and writable paths.

### 21.2. Phase 1 — Baseline + Observe Restricted

Enable `enforce=baseline` for compatible namespaces, along with `warn=restricted` and `audit=restricted`. Avoid flipping large batches of namespaces without testing. Collect violations, assign owners, and distinguish critical workloads from debug tools.

### 21.3. Phase 2 — Remediation

Fix manifests, Dockerfiles/image ownership, volumes, `securityContext`, sidecar charts, Helm templates, and GitOps sources. Do not strip probes, logs, or init tasks just to make a Pod "look valid". Test real functionality and access permissions.

### 21.4. Phase 3 — Enforce with Availability Protection

- Preflight all Pod templates and direct Pods.
- Test canary/rolling updates in lab and staging namespaces.
- Ensure image pull credentials, nodes/runtime, and storage profiles work.
- Set a rollback owner/window and runbook.
- Switch to `enforce=restricted` once evidence quality is met.
- Verify rollout/new Pod creation, audit denials, workload SLOs, and node replacement.

### 21.5. Phase 4 — Maintain

Monitor violations after every chart, image, Kubernetes version, or operator release change. Re-test ephemeral debug flows, break-glass workflows, and DR workloads; do not treat a single passing `kubectl apply` as sufficient.

## 22. Exemptions: When Bypassing PSS Is Required, Boundaries Must Be Clear

PSA supports exemptions in **cluster admission configuration**, such as by username, namespace, or RuntimeClass depending on API version/configuration. This is a special mechanism requiring cluster admin privileges, distinct from setting a namespace label `enforce=privileged`.

### 22.1. Why Are Exemptions Dangerous?

A broad exemption by namespace or identity can leave many workloads unchecked by PSS, even when they do not genuinely need host access. If external admission/monitoring does not compensate, an attacker could target that namespace/identity to create a privileged Pod.

### 22.2. Governed Exception Process

1. Prove a specific technical requirement: CNI, CSI, node diagnostics, or a system daemon.
2. Specify the owner and affected asset/namespace/identity.
3. Define access conditions: Pod type, image digest/signer, node pool, RuntimeClass, role.
4. Review accessible host namespaces, volumes, capabilities, and secrets.
5. Use the narrowest exemption configuration; separate system namespaces/node pools if possible.
6. Apply logging, supplementary admission, runtime telemetry, and a ticket with a review deadline.
7. Revalidate after every cluster upgrade/operator release.
8. Revoke the exemption when no longer needed.

### 22.3. Not Every Exception Is `enforce=privileged`

A Privileged namespace label can allow all Pods in the namespace to bypass PSS constraints. Cluster exemptions have different semantics; whichever approach is chosen, understand the blast radius. Do not let development teams change production namespace labels or configure exemptions themselves.

### 22.4. Break-Glass for Debugging

A privileged debug Pod may be needed during a severe incident. Plans should include a dedicated diagnostic namespace/node pool, JIT permissions, short sessions, individual identity, auditing, and cleanup. Do not downgrade an entire application namespace to Privileged for hours just to run one debug tool.

## 23. RBAC and Namespace Label Modification Rights: Privilege Escalation Outside PodSpec

PSA namespace labels are only secure if actors cannot arbitrarily modify them.

### 23.1. Actions to Restrict

- `update/patch namespaces`: can alter `pod-security.kubernetes.io/enforce`.
- `create pods`/`update workload controllers`: can submit violating PodSpecs if namespace enforcement is weak.
- `update/patch pods/ephemeralcontainers`: can add debug containers.
- `impersonate`: assumes a broader identity if misgranted.
- `create/update rolebindings` or cluster bindings: can widen access.
- Node/SSH/runtime socket access: can bypass the API server admission path.

### 23.2. Do Not Grant Namespace Patch Broadly

If a developer has `patch namespaces`, they could switch `enforce=restricted` to `privileged`, create a Pod, and then restore the label. Restrict Namespace modification permissions to platform admins/protected GitOps controllers and audit all label changes. Also use a policy engine to protect labels from unauthorized modifications if available.

### 23.3. RBAC Does Not Automatically Inspect Pod `securityContext`

A user with `create pods` can submit any configuration; PSA/admission decides which specs are accepted. Conversely, PSA does not check whether a user has permission to read Secrets via the API or create a RoleBinding. These are two independent layers that must work together.

### 23.4. ServiceAccount, `imagePullSecrets`, and Volume Secrets

Restricted still permits the `secret` volume type, and does not automatically forbid `automountServiceAccountToken` or limit registry pull credential scopes. Someone permitted to create Pods in a namespace may have indirect paths to mount Secrets depending on permissions/admission. Restrict SA usage, Secret references, and application identities separately.

## 24. Which Controls Are Not Covered by PSS/PSA?

| Control | Guaranteed by PSS/PSA Alone? | Must Supplement With |
|---|---|---|
| Image signed by approved identity | No | Sigstore/Cosign, provenance admission |
| SBOM/CVE policy | No | Scanners, attestations, remediation gates |
| Private registry allowlist and pull rights | No | ImagePolicy, registry IAM/credential providers |
| Network egress/ingress | No | NetworkPolicy, CNI enforcement, service auth |
| ServiceAccount RBAC | No | Least privilege, token audience, rotation |
| Secrets readable/mountable | Does not check ownership/ACL | Secrets RBAC, admission, KMS |
| `readOnlyRootFilesystem` | Not mandatory in Restricted | Separate hardening baseline |
| CPU/memory limits | Not PSS | ResourceQuota, LimitRange, QoS review |
| Image digest pinning | No | Release/admission policy |
| Runtime exploit detection | No | eBPF/audit/process/network telemetry |
| Host kernel vulnerabilities | No | Node patching, kernel security, isolation |
| External storage/PVC backend policy | No | CSI/PV controls, access modes, encryption |
| Node admin/runtime socket | Not comprehensive | IAM/SSH/JIT/node isolation |
| Supply-chain CI/workflow trust | No | Protected pipelines and provenance |
| Authorization to databases/APIs | No | Workload identity and application authorization |

### 24.1. A Restricted Configuration Can Still Allow Broad Traffic

PSS does not prevent a Pod from sending traffic to databases, metadata endpoints, or the internet. NetworkPolicy/CNI egress, TLS, and API auth must be configured independently.

### 24.2. An Allowed Secret Volume Still Holds Credentials

PSS Restricted treats `secret` as an allowed volume type. It does not prevent data exposure if the application or an attacker process has permission to read the mounted file. Use Secret scoping, projected tokens, workload identity, and auditing.

### 24.3. Resource Limits Are Not Restricted

Do not write a policy claiming "PSS Restricted = resource limits required". You can combine LimitRange/ResourceQuota or additional admission rules, but keep them distinct to debug the exact source of a denial.

## 25. Integrating PSS into CI/CD and GitOps

The goal is to catch violating manifests **before** the production Kubernetes API server rejects a Pod.

### 25.1. Checkpoints

1. Lint Kubernetes schemas/Helm charts/Kustomize renderings.
2. Run policy-as-code PSS profiles matching the target namespace and version.
3. Scan all Pod templates: Deployments, StatefulSets, DaemonSets, Jobs/CronJobs.
4. Inspect init/sidecar/debug container security contexts.
5. Run integration tests with server-side dry-run in a test namespace.
6. Run a canary rollout and verify Pods are created/Ready, not just that the controller was applied.
7. Verify image identity, registry, SBOM, vulnerability policy, and secrets separately.
8. Store evidence of policy version, git commit, image digest, findings, and owner.

### 25.2. Render Helm/Kustomize Before Checking

Raw manifests in a repository may contain templates, defaults from chart dependencies, or overlays; the **rendered PodSpec** is what actually hits admission. A chart might add an init container or a different `securityContext` when deployed with production values.

### 25.3. GitOps Controllers Do Not Automatically Replace PSA

GitOps applies desired manifests and watches for drift. It does not inherently enforce policies against `privileged`/`hostPath` without admission/policy enforcement. Conversely, PSA can block Pods, causing GitOps-reported sync status to require investigation.

### 25.4. Block Unauthorized Namespace Label Changes

GitOps repos containing Namespace manifests/labels carry high impact. Use protected branches, code review, approvals, and audit cluster events for all `pod-security.kubernetes.io/*` changes. Never allow an application PR to change `enforce=restricted` to `privileged`.

## 26. Admission Modes and Lifecycle on Failure

### 26.1. Pod Denied

When `enforce` rejects a Pod, the API server typically returns an error describing violations such as `host namespaces`, `privileged`, `allowPrivilegeEscalation`, `capabilities`, or `seccompProfile` per policy version. This is a **Pod security configuration** error, not an image pull or readiness probe failure.

### 26.2. Controller Created, Yet No Pods Appear

If Deployment apply succeeds but the ReplicaSet fails to create Pods due to denial, `FailedCreate` events and missing replicas may appear. Thus `kubectl apply` exiting 0 is **not enough**; check `kubectl rollout status` and controller events.

### 26.3. Pod Exists but Enters `CrashLoopBackOff`

This is typically a runtime/app error rather than PSA. After switching `runAsUser` to non-root, the process may fail to write cache files or bind low ports. Inspect logs/events/filesystem permissions and fix the image/config; do not loosen the mode unnecessarily.

### 26.4. Pod `ImagePullBackOff`

PSS does not check registry credentials. If image pull fails, inspect `imagePullSecrets`, CA, repo, image digest, tokens, and networking. Never try to fix this by enabling privileged mode or removing seccomp.

### 26.5. Node Lacks Seccomp Profile Support

A Pod can pass admission yet fail to run if a `Localhost` seccomp profile is missing on the node. Fix by provisioning/rolling out profiles or using compatible `RuntimeDefault`, verifying node/runtime images.

### 26.6. Existing Pods and Delayed Failures

Tightening policy on a namespace may not immediately affect running Pods. However, rolling updates, autoscaling, node replacement, or restarts can begin creating new Pods that get denied. Monitor early and have a rollback plan rather than waiting for an outage and blindly loosening policy.

## 27. Verifying Namespace Labels and PodSpec with Read-Only Commands

The commands below read lab namespace metadata and **do not read secrets**:

```bash
kubectl get namespace training-pss \
  --show-labels

kubectl get namespace training-pss \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
```

With multiple dots/slashes in label keys, JSONPath escaping can be hard to read; you can use `--show-labels` or query `metadata.labels` with an audited tool. Never conclude no policy exists from empty output caused by a malformed JSONPath string.

### 27.1. Observing Controllers and Pods

```bash
kubectl -n training-pss get deployments,replicasets,pods

kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-pss describe deployment payments-api
```

A `describe` command can contain sensitive annotations/events depending on the organization; review output before posting to tickets/chat. Never print `Secret.data` or projected tokens.

### 27.2. Recording a Policy Snapshot Before Rollout

```bash
# Read-only: view relevant namespace labels at an overview level.
kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit
```

Only run on clusters where you have corresponding read permissions. Some managed clusters use defaults/exemptions from admission configuration; namespace labels do not reveal the entire effective configuration.

## 28. Layer-by-Layer Failure Analysis: Authorization, Admission, Scheduling, Runtime

```mermaid
flowchart TD
    Req["kubectl / controller asks for Pod"]
    Auth{"RBAC authorization allows request?"}
    PSA{"PSA and other admission checks pass?"}
    Store["Pod persisted in API"]
    Sched{"Scheduler can place Pod?"}
    Pull{"Runtime can pull image?"}
    Run{"Container starts and stays healthy?"}
    OK["Ready / continue monitoring"]
    Deny["Forbidden / policy violations"]
    Pause["Pending / Unschedulable"]
    Image["ErrImagePull / ImagePullBackOff"]
    Crash["CreateContainerError / CrashLoopBackOff"]
    Req --> Auth
    Auth -->|"No"| Deny
    Auth -->|"Yes"| PSA
    PSA -->|"No"| Deny
    PSA -->|"Yes"| Store --> Sched
    Sched -->|"No"| Pause
    Sched -->|"Yes"| Pull
    Pull -->|"No"| Image
    Pull -->|"Yes"| Run
    Run -->|"No"| Crash
    Run -->|"Yes"| OK
```

### 28.1. Debugging in Order to Avoid Bypasses

1. `Forbidden` from RBAC? Check user/roles/bindings.
2. `violates PodSecurity restricted`? Check namespace modes/version and listed fields.
3. Scheduler Pending? Check node selectors, taints, resource capacity, storage.
4. Image pull failure? Check registry auth/network/digest; do not touch PSS.
5. Runtime startup failure? Check UID/ownership, seccomp/LSM, writable paths, capabilities.
6. App health failure? Check configuration/probes/dependencies.
7. Fix at the right layer; do not downgrade the namespace to Privileged to "test quickly".

### 28.2. One Request Can Be Checked by Multiple Admission Controllers

PSA is only one part of the admission chain; a validating policy/image policy webhook can reject a Pod even if it satisfies PSS. Read the error message source and policy audit ID; do not attribute every denial to PSA.

## 29. Policy Drift When Kubernetes Versions or Charts Change

### 29.1. Sources of Drift

- Upgrading Kubernetes changes the semantics of `latest` PSS.
- Container runtime updates seccomp defaults or AppArmor profiles.
- Chart dependency adds an init container running as root.
- Operator upgrade enables `hostNetwork`/`hostPath`.
- New image changes `USER` or file ownership.
- A Namespace label change from Baseline to Restricted.
- Admission webhook changes allowed values.
- Windows/Linux scheduling changes field compatibility.

### 29.2. How to Control Drift

- Pin PSS versions for a migration phase with an owner/deadline.
- Run a test matrix against the target API server version.
- Have audit/warn signals before enforce.
- Put rendered manifests and policy tests into CI.
- Check actual workloads, not just Helm templates.
- Record old/new policy versions, exception identities, image digests, and rollout outcomes.

### 29.3. Security Regressions After Updates

If an app fails Restricted because a chart added `NET_ADMIN`, do not simply remove `allowPrivilegeEscalation: false` or switch the policy to Privileged. Review whether the capability is needed, find a separated network/sidecar/host-agent design, and re-test.

## 30. HostPort, NodePort, and hostNetwork Are Not the Same

In Kubernetes design:

- `hostNetwork: true` lets the Pod share the host's network namespace, forbidden by Baseline/Restricted.
- `hostPort` binds a container port through a host port, subject to PSS Baseline hostPort restrictions.
- `containerPort` only declares container-facing port metadata; it **does not automatically open a host port**.
- `Service.spec.type: NodePort` is a Service property, not a `Pod.spec.hostPort` field; PSS does not directly forbid a NodePort Service just because Restricted is set on the namespace.
- `Ingress/Gateway/LoadBalancer` handle traffic at different resource/network layers.

### 30.1. Example Without Needing `hostPort`

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments-api
  namespace: training-pss
spec:
  selector:
    app: payments-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
```

An application Pod listening on port 8080 with a Service routing traffic to it normally does not need `hostNetwork` or `hostPort`. Appropriate NetworkPolicy and authentication are required; `ClusterIP` alone does not make a service secure if the endpoint lacks auth.

## 31. PSS with Security Agents, CNI/CSI, and Platform Services

Some infrastructure DaemonSets/Controllers genuinely require host privileges.

### 31.1. Do Not Put All Workloads in an Exempt Namespace

If CNI/CSI/monitoring agents need host privileges, isolate them in dedicated namespaces managed by the platform team. Do not use the application namespace `payments-prod` to host privileged node agents and switch its label to Privileged.

### 31.2. Reviewing System Component Scope

- Is `hostNetwork` required, or can the Pod network be used?
- Is `hostPath` needed for the entire filesystem, or just one read-only path?
- Is `privileged` required, or is a specific capability/cgroup permission enough?
- Can a node-level service be used instead of a Pod?
- Are the image, signer, registry, and publisher verified?
- Do runtime telemetry and node-level access generate alerts?
- Who has permission to update DaemonSet images/configs and Namespace labels?

### 31.3. Adding Compensating Controls

Even when a system component needs the Privileged level, restrict ServiceAccount RBAC, node selectors, network destinations, image digests, permissions of mounted paths, execution identity, and auditing. Privileged PSS is no reason to discard all other controls.

## 32. Sandboxes, User Namespaces, and RuntimeClass: Supplements, Not PSS Replacements

### 32.1. RuntimeClass Does Not Automatically Mean Restricted

`RuntimeClass` can specify how the runtime executes a workload (sandboxed runtimes, handler configuration, etc.). However, PSS does not automatically treat `RuntimeClass=secure` as safe. Admission/RBAC and PSS levels must still be checked; exemptions by RuntimeClass are an administrative mechanism requiring separate review.

### 32.2. User Namespaces

User namespace mapping can make root inside a container non-equivalent to host root in specific ways, but does not automatically resolve unsafe host mounts, network access, registry trust, or Pod RBAC. When running PSS Restricted, do not assume another runtime feature lets you drop mandatory constraints.

### 32.3. Sandbox Runtimes

gVisor, Kata Containers, or other sandboxing solutions can increase isolation (depending on implementation), yet still require image provenance, Seccomp/LSM/runtime controls, and proper Pod policy. They are not a "PSS off switch". Verify support for host devices, CSI, performance, and kernel interfaces.

### 32.4. The Real Kernel Still Needs Protection

Even with Restricted, a kernel vulnerability or node compromise can impact multiple workloads. Kernel patching, minimizing node access, runtime telemetry, and incident response must run in parallel.

## 33. Case Study 1 — Valid App Image, Yet Chart Enables `hostNetwork`

**Context:** A new `payments-api` chart declares `hostNetwork: true` to "fix DNS errors" after a rollout. The namespace is set to `enforce=baseline`.

### 33.1. Analysis

- Image signature, SBOM, and vulnerability scan may still PASS.
- Pod creation will violate PSS Baseline because of using the host network namespace.
- The change does not directly fix DNS and can introduce port collisions and widen access to the host network.
- Deployment apply may succeed, yet the ReplicaSet fails to create Pods at admission.

### 33.2. Resolution

1. Read the full denial message/ReplicaSet events.
2. Determine why DNS resolution failed on the Pod network; inspect CoreDNS/Service/DNSPolicy/CNI.
3. Remove `hostNetwork` if not genuinely required.
4. If a node agent requires `hostNetwork`, separate it into an approved system workload/namespace.
5. Test fresh Pod creation and application DNS, not just chart lint/render.
6. Keep `enforce=baseline/restricted` instead of switching to Privileged to force the rollout.

**Lesson:** Image trust and Pod runtime configuration are two distinct layers; fix failures at the proper layer.

## 34. Case Study 2 — Init Container Running as Root to Fix PVC Permissions

**Context:** The main application runs `runAsUser: 10001`, while an init container runs `runAsUser: 0` to `chown -R` on a volume.

### 34.1. Outcome

- Baseline may allow certain root configurations if no other Baseline condition is violated.
- Restricted will reject a Pod whose init container fails non-root/capability/no-escalation/seccomp requirements.
- Fixing only the main container does not help because the init container belongs to the Pod.

### 34.2. Remediation Options

- Set proper ownership during image build if the path belongs to the image.
- Evaluate `fsGroup`/StorageClass/CSI `fsGroup` policies if supported by the volume.
- Provision PVC/ownership through a controlled migration job with separate security review.
- Design the app to write to directories/volumes with appropriate permissions.
- Keep image build and runtime UIDs consistent.
- Test real Pod startup and data access; do not switch the entire namespace to Privileged.

**Lesson:** Restricted applies to init/sidecar/ephemeral containers alike; need-by-design matters more than "add root to make it run".

## 35. Case Study 3 — Namespace Tightened to Restricted, Existing Pods Still Running

**Context:** An SRE switches `enforce=baseline` to `enforce=restricted` at the end of the day. Ten old Pods remain Running. The next morning the autoscaler provisions a new node, and an old Pod fails to recreate because the template lacks a seccomp profile.

### 35.1. Why Did This Happen?

PSA does not evict Pods that existed before the level change. When a Pod must be recreated by its controller, the new request is checked against the active policy. Runtime cache/already-running Pods masked the deployment risk.

### 35.2. Remediation

1. Inspect Namespace labels and effective PSA settings.
2. Inspect the rendered Pod template from the Deployment/StatefulSet.
3. Add seccomp `RuntimeDefault`, non-root, drop ALL, and missing fields.
4. Test dry-run, canary, and rollout.
5. Monitor `ReplicaSet FailedCreate` and readiness.
6. Create pre-upgrade/migration tests before the next policy change.

**Lesson:** "Pods are still running" does not prove the current manifest can be redeployed.

## 36. Case Study 4 — Ephemeral Debug Container Fails Restricted

**Context:** On-call wants to debug a distroless image and runs `kubectl debug` with a profile allowing root/privileged. The application namespace is Restricted.

### 36.1. Assessment

- Adding the ephemeral container can be rejected by admission due to non-root, capabilities, privilege escalation, or seccomp.
- Having `pods/ephemeralcontainers` RBAC permission does not exempt PSS checks.
- A privileged debug profile may be acceptable in a dedicated environment, but is not automatically suitable for an application namespace.

### 36.2. Handling

- Prefer sanitized logs/metrics/traces.
- Use an approved debug image running non-root, with seccomp and drop ALL.
- Verify compatibility when targeting the process namespace.
- If host-level debugging is required, use an approved JIT node debug workflow or isolated namespace.
- Record incident ID, actor, image digest, Pod UID, and session evidence.
- After debugging, verify runtime state, permissions, and rotate secrets if any exposure occurred.

**Lesson:** Never disable Restricted across an entire namespace for a debugger's convenience.

## 37. Case Study 5 — Team Downgrades Label from Restricted to Privileged

**Context:** A developer with `patch` rights on Namespace `team-prod` changes `pod-security.kubernetes.io/enforce` to `privileged`, creates a Pod with `hostPath`, and flips the label back to `restricted`.

### 37.1. Why Is PSS Alone Insufficient?

At the moment the Pod was created, the effective policy was Privileged, so PSS did not block the privileged configuration. Once the label was restored to Restricted, the existing Pod was not evicted. Without auditing/monitoring, the change could go unnoticed.

### 37.2. Controls

- Restrict `patch/update Namespace` RBAC.
- Require protected GitOps/approvals when changing PSA labels.
- Use a policy engine to alert/block unauthorized label downgrades.
- Audit events for Namespace mutations and privileged Pod creations.
- Run runtime reconciliation to find Pods violating desired policy.
- Maintain an incident runbook to revoke permissions, preserve evidence, and assess host access.

**Lesson:** Protect **who can change the rules**, not just enforce rules on Pods.

## 38. Lab A — Classifying Manifests by PSS Level

> **Exercise type:** offline analysis; do not touch clusters or credentials.

### 38.1. Input Data

Given the following four Pod fragments (assuming all other parts are valid):

| Case | Pod Fragment | Baseline? | Restricted? |
|---|---|---|---|
| A | `hostNetwork: true` | ? | ? |
| B | `privileged: true` | ? | ? |
| C | `runAsNonRoot` omitted, but no hostPath/privileged | ? | ? |
| D | Non-root true, seccomp RuntimeDefault, drop ALL, no escalation, allowed volumes | ? | ? |

### 38.2. Answers

- **A:** Fails Baseline and Restricted due to host network.
- **B:** Fails Baseline and Restricted due to privileged.
- **C:** Can pass Baseline if **all other Baseline conditions** are met, but fails Restricted on Linux if the non-root requirement is not satisfied.
- **D:** Can pass Restricted if the rest of the Pod, init/sidecars, OS, and other fields also comply. The listed fields alone do not guarantee PASS without inspecting the full spec.

### 38.3. Advanced Question

A Pod has a fully Restricted main container, but an init container with `runAsUser: 0`—what is the result? **Answer:** The Pod fails Restricted because controls apply to all relevant container types.

## 39. Lab B — Observing Namespace PSA Configuration (Read-Only)

> **Environment:** a lab cluster or namespace with granted read permissions. Do not patch namespaces in this lab.

```bash
kubectl get namespace training-pss --show-labels

kubectl get namespaces \
  -L pod-security.kubernetes.io/enforce \
  -L pod-security.kubernetes.io/warn \
  -L pod-security.kubernetes.io/audit

kubectl -n training-pss get pods,deployments,replicasets
```

### 39.1. Tasks

1. Identify `enforce`, `warn`, and `audit` from Namespace labels.
2. Read any `*-version` labels; determine whether they are `latest` or `v1.N`.
3. Compare against the Kubernetes server version and cluster admission config confirmed by the owner.
4. Identify which application namespaces lack baseline enforcement.
5. Identify system namespaces with Privileged/exemptions and their owners.
6. Document the risk of modifying Namespace labels when users hold update permissions.

### 39.2. Expected Answer

Namespace labels are part of the effective PSA configuration and do not reveal all cluster defaults/exemptions. Do not assume an absent label means admission is inactive; cluster defaults may exist. Do not edit production labels to "verify".

## 40. Lab C — Testing Namespace with Enforce Baseline, Warn Restricted

> **Environment:** a **new or dedicated lab** namespace; requires create/label namespace permissions. Do not run on production or system namespaces.

### 40.1. Safe Setup

```bash
# Run if the namespace does not exist yet and you are authorized.
kubectl create namespace training-pss

kubectl label namespace training-pss \
  pod-security.kubernetes.io/enforce=baseline \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted \
  --overwrite
```

The `create` command may return AlreadyExists if the lab was already prepared; do not delete and recreate it automatically. Do not alter labels if the namespace contains other people's workloads.

### 40.2. Testing a Pod Passing Baseline but Failing Restricted

Use manifest `baseline-only.yaml` **for lab use only**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: baseline-only
  namespace: training-pss
spec:
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        privileged: false
```

This Pod avoids `privileged` and `hostPath`, yet omits sufficient `runAsNonRoot`, `allowPrivilegeEscalation: false`, `drop ALL`, and seccomp for Linux Restricted.

### 40.3. Server-Side Dry-Run

```bash
kubectl apply --dry-run=server -f baseline-only.yaml
```

Observe the Restricted warning and whether the request is accepted under `enforce=baseline`. Results depend on Kubernetes server version, cluster defaults, other webhooks, and object state; **do not conclude a warning means it was blocked**.

### 40.4. Answers

- Enforce Baseline can allow a Pod that does not yet satisfy Restricted.
- Warn Restricted can emit warnings.
- Audit Restricted creates audit annotations when the backend is active.
- Never turn warnings into a reason to loosen `enforce`.
- After fixing the full `securityContext`, re-test and compare differences.

## 41. Lab D — Negative Test with Host Namespaces (Without Creating a Pod)

> **Lab type:** server-side dry-run in an `enforce=baseline` or `restricted` namespace. Do not create privileged Pods on the node.

### 41.1. Intentionally Violating Manifest

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-hostpid
  namespace: training-pss
spec:
  hostPID: true
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
```

### 41.2. Verification

```bash
kubectl apply --dry-run=server -f denied-hostpid.yaml
```

Expected: PSA `enforce=baseline` (or Restricted) rejects it due to `hostPID: true`, provided the cluster runs proper admission/policy without a bypassing exemption. The command does not persist the Pod when server-side dry-run is supported.

### 41.3. Answer and Remediation

Change `hostPID: false` or omit the field if unnecessary, then add the required Restricted controls if the target level is Restricted. Do not switch the namespace to Privileged "to make the lab work".

### 41.4. Negative Tests Must Actually Measure Admission

If `kubectl` fails because RBAC forbids creating Pods, the namespace does not exist, or an external webhook errors out, you have not proven PSA denied the intended field. Always read the **specific error cause**.

## 42. Lab E — Negative Test on Capabilities and Seccomp

### 42.1. A Non-Compliant Restricted Linux Pod

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: denied-capability
  namespace: training-pss
spec:
  securityContext:
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.k8s.io/pause:3.10
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          add:
            - SYS_ADMIN
```

### 42.2. Requirements

1. Identify why `SYS_ADMIN` is rejected in Baseline and Restricted.
2. List the missing Restricted fields.
3. Compare `seccompProfile: Unconfined` with `RuntimeDefault`.
4. Fix `securityContext` to include `drop: ["ALL"]` and remove `SYS_ADMIN`.
5. Ensure the app can run without these capabilities.
6. Test with server-side dry-run when the target namespace is Restricted.

### 42.3. Answers

Linux Restricted requires dropping ALL and only allowlists capability additions per PSS. `SYS_ADMIN` is not in the allowed set. `RuntimeDefault` is allowed, whereas `Unconfined` fails both Baseline and Restricted. Fixing only the capability does not guarantee the Pod passes if other violations remain.

## 43. Lab F — Testing a Restricted Pod with Dry-Run Then Rollout

> **Environment:** a lab cluster with Namespace `training-pss` set to `enforce=restricted` after inspecting workloads inside it; do not use production namespaces.

### 43.1. Verification Steps

1. Prepare a Linux manifest similar to Section 15, choosing an image capable of running non-root.
2. Verify all init/app/sidecar containers have appropriate `securityContext`.
3. Set `enforce=restricted` and pin/test the cluster-compatible PSS version.
4. Run server-side dry-run to catch admission errors.
5. With granted lab permissions, create the real Pod and wait for Running.
6. Observe Pod spec/conditions and events (without reading secrets).
7. On runtime failure, distinguish admission rejection from image pull or filesystem permission errors.
8. Clean up the lab Pod once required evidence is saved.

### 43.2. Sample Observation Commands

```bash
kubectl -n training-pss get pods -o wide

kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp

kubectl -n training-pss describe pod restricted-demo
```

### 43.3. Passing Result

The Pod is admitted under Restricted and starts successfully without host namespaces/hostPath/privileged; process is non-root, no privilege escalation, drop ALL, `RuntimeDefault` seccomp, and allowed volume types. If the cluster does not support the runtime configuration, report the real cause rather than disabling PSA.

## 44. Lab G — Checking Deployment/ReplicaSet When Controller Apply Succeeds but Pods Are Denied

**Goal:** Distinguish the outcome of a Kubernetes controller object from the outcome of Pod creation.

### 44.1. Context

A Deployment `payments-api` in namespace `training-pss` has a Pod template missing `capabilities.drop: ["ALL"]`. The namespace enforces Restricted; the deployer only checks the apply success message.

### 44.2. Analysis Sequence

1. Render the Deployment manifest from source/Helm/Kustomize (without modifying production).
2. Inspect `spec.template.spec`, not just Deployment metadata.
3. Inspect init/app/sidecar security contexts.
4. Try `kubectl apply --dry-run=server` and record warnings.
5. If permitted in the lab, apply the Deployment and observe the ReplicaSet.
6. Inspect `ReplicaSet FailedCreate`/PodSecurity denial events.
7. Add the missing Restricted fields to the Pod template.
8. Apply the fix and verify real Pods are created and Ready.
9. Record the image/manifest/policy version checksum and timestamp.

### 44.3. Read-Only Commands

```bash
kubectl -n training-pss get deployment payments-api
kubectl -n training-pss get replicasets
kubectl -n training-pss describe deployment payments-api
kubectl -n training-pss get events \
  --sort-by=.metadata.creationTimestamp
```

### 44.4. Answers

A controller accepted by the API server does not prove its Pod template satisfies `enforce`. PSA handles controller operations differently from Pod creation; failures may be recorded when the ReplicaSet attempts to create Pods. Passing means a complete rollout with actual Pods complying with PSS, not just the Deployment existing.

## 45. Lab H — Checking Init Containers, Sidecars, and Ephemeral Debug

**Context:** The app runs non-root, but an init container needs to fix volume permissions and a sidecar lacks seccomp; on-call wants a debug image with a shell.

### 45.1. Evaluation Checklist

| Component | What to Check |
|---|---|
| Main container | Non-root, drop ALL, no escalation, seccomp |
| Init container | Non-root and the same hardening requirements |
| Sidecar | Its own `securityContext`, not blindly assumed inherited from main container |
| Ephemeral container | Does the debug image/profile comply with PSS and policy? |
| Shared volumes | Allowed types, permissions, sensitive data |
| ServiceAccount | RBAC and token automount (outside PSS) |
| Image | Registry/signature/digest (outside PSS) |

### 45.2. Questions

1. Should the init container run as root for convenience and the whole namespace be loosened to Privileged?
2. Can `fsGroup` and building the image with proper ownership be used instead?
3. Why can a root-running ephemeral debugger be rejected by PSA?
4. Does `kubectl debug` bypass PSS because it calls a subresource instead of creating a Pod?
5. If host-level debugging is required, who approves it and where?

### 45.3. Answers

Do not loosen an application namespace just for an init/debug workload. Remediate ownership, pick a non-root debug image, and test policy. Ephemeral container updates still undergo relevant controls; host-level debugging requires a separate high-privilege process, JIT, auditing, and runtime isolation.

## 46. Lab I — Assessing Impact of Version Pinning and Kubernetes Upgrades

> **Lab type:** analysis, static policy testing, or staging cluster; do not alter production version labels.

### 46.1. Scenario

An `enforce=restricted` namespace uses `enforce-version=v1.34`. The platform team plans to upgrade Kubernetes and wants to switch to PSS `latest`.

### 46.2. Tasks

- Record current/target cluster versions.
- Read PSS changes between the pinned version and target.
- Inspect all rendered Pod templates and init/ephemeral debug flows.
- Enable `warn/audit` at the target policy in staging to collect violations.
- Separately identify impacts on Linux and Windows workloads.
- Assign owners and timelines for remediation/exceptions.
- Test workload creation, rollout, autoscaling, and node replacement.
- Update `enforce-version` only after acceptance tests and change approval.

### 46.3. Check Questions

- Why is keeping `latest` convenient yet prone to surprises after an upgrade?
- Why does pinning a version too long miss policy improvements?
- Does an already-Running Pod prove new rollouts won't be blocked?
- If warnings appear while enforce stays on the old version, are workloads blocked yet?

### 46.4. Answers

`latest` tracks the PSS version provided by the current control plane; version pinning ensures repeatable behavior, though periodic migration is needed. Existing Pods do not guarantee new creations will succeed. Warn is a signal and does not replace a hard gate.

## 47. Lab J — Tabletop Break-Glass: System Agent Needing `hostPath`

**Context:** A node monitoring agent fails in a production cluster. The vendor requires `hostPID`, `hostPath`, and occasionally `privileged`. Application namespaces default to Restricted.

### 47.1. Decision Design

1. Verify whether the agent truly needs to run on the host, or if metrics/runtime APIs suffice.
2. Constrain the agent's image digest/signer/source.
3. Evaluate `privileged`, host namespaces, `hostPath`, and required capabilities.
4. Separate namespace/system node pool and identity owned by the platform team.
5. Grant JIT permissions per incident/change approval.
6. Configure auditing and runtime monitoring for the privileged workload.
7. Set network/Secret/RBAC restrictions independent of PSS.
8. Record a timebox and cleanup/review deadline.
10. Deploy only after verifying scope and rollback plans.

### 47.2. Failure Scenarios

- Developer wants to patch a production Namespace to Privileged.
- Agent image uses a mutable tag and is unsigned.
- RoleBinding allows every group to edit namespace labels.
- Debug daemon mounts the node root filesystem read-write.
- Exemption stays permanent after the incident.

### 47.3. Answers

Do not allow arbitrary changes to production labels. Use a dedicated privileged system workload/namespace with necessary compensations only when engineering proves host privileges are required; audit and review expiry. PSS Privileged does not replace trust/identity controls.

## 48. Troubleshooting: Symptoms, Failing Layers, and Proper Fixes

| Symptom | Most Likely Failing Layer | Verification Step |
|---|---|---|
| `forbidden: violates PodSecurity "baseline"` | PSA enforce | Host namespaces/hostPath/privileged/capabilities |
| `forbidden: violates PodSecurity "restricted"` | PSA enforce | Non-root, seccomp, drop ALL, no escalation, volumes |
| Deployment apply PASS, no Pods | Controller vs. Pod admission | ReplicaSet `FailedCreate` events |
| Old Pods Running, new Pods fail to create | Policy tightened after old Pods started | Template and namespace labels/version |
| `Warning: would violate PodSecurity` | Warn mode | Determine whether enforce actually denies |
| `CrashLoopBackOff` after setting non-root | Runtime/app permissions | Image USER, ownership, writable paths |
| `CreateContainerError` using Localhost seccomp | Runtime/node | Is the profile present on the node/CRI? |
| `ImagePullBackOff` | Registry/auth/network | `imagePullSecrets`, token, CA, digest |
| Pod Pending/Unschedulable | Scheduler/resources | Nodes, taints, selectors, quota |
| Ephemeral debug container denied | Subresource admission | Debug `securityContext` and policy |
| Namespace label modified outside GitOps | RBAC/policy drift | Audit who changed it, restore policy |
| Windows Pod fails Linux security fields | OS-specific config | PSS version, Windows compatibility |
| Audit policy label set, no dashboard | Audit backend | API audit configuration, retention, ingestion |
| `privileged: false` yet fails Restricted | Insufficient hardening | drop ALL, non-root, seccomp, no escalation |
| Allowed PVC volume exposes data | Storage/Secret authorization | PV/CSI policy, access modes, data ACLs |

### 48.1. How to Interpret a Restricted Error

For example, a message listing `allowPrivilegeEscalation != false`, `unrestricted capabilities`, `runAsNonRoot != true`, and an invalid `seccompProfile`. Fix the exact container named (main/init/ephemeral), check Pod-level inheritance, and re-check the full manifest. Fixing one field may not clear remaining errors.

### 48.2. Do Not Fix Admission Errors with Admin Privileges

Switching the Namespace level to Privileged may hide the error, yet opens permissions for **every Pod** in the namespace. Use sandbox/staging to investigate and design an owned exception if needed; avoid open-ended bypasses.

### 48.3. Do Not Fix App Errors by "Disabling Seccomp"

If a process hits a blocked syscall under seccomp, identify the syscall/profile and required functionality. Prioritize fixing the application or using a supported `RuntimeDefault`. Do not set `Unconfined` across the board when Restricted rejects it.

### 48.4. Results to Preserve

Record namespace policy/versions, manifest/image digest, user/controller, rejected fields, source of denial, remediation commit, server-side test, and Pod rollout result. Never store raw secrets, API tokens, or customer data in incident tickets.

## 49. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "The Privileged level automatically runs every container privileged." | It merely imposes no PSS restrictions; container fields still come from the spec. |
| "Baseline forbids all Pods from running as root." | Baseline does not mandate non-root. |
| "Restricted means a Pod can never be compromised." | It constrains privilege configuration, not image/app safety. |
| "PSS and PSA are the same Kubernetes resource." | PSS is the standard; PSA is the admission controller enforcing it. |
| "PSP is still the recommended modern mechanism." | PSP was removed in Kubernetes v1.25. |
| "PSA enforce and warn both block." | Warn warns; enforce rejects at the enforcement point. |
| "Audit mode records terminal sessions." | It generates audit metadata/annotations, not terminal streams. |
| "Putting an enforce label on a Pod is enough." | PSA typically selects policy via Namespace labels/default config. |
| "Enforce=Restricted deletes all old Pods." | Existing Pods are not automatically evicted. |
| "Deployment apply PASS means Pods definitely PASS." | The controller object can exist while Pod creation is denied. |
| "Only the main container needs fixing." | Init/sidecar/ephemeral containers are also evaluated. |
| "`readOnlyRootFilesystem` is mandatory for PSS Restricted." | It is additional hardening, not a mandatory PSS Restricted criterion. |
| "If the PVC is allowed, the storage backend is definitely secure." | PSS does not inspect all PV/CSI backend permissions. |
| "Restricted forbids using Secret volumes." | The `secret` volume type is allowed; data ACLs still need checking. |
| "`runAsUser=10001` alone is always enough for Restricted." | `runAsNonRoot` and other policy fields are also required. |
| "Baseline requires dropping ALL capabilities." | Restricted adds the drop ALL requirement. |
| "Seccomp Unconfined fits Baseline." | Baseline forbids explicit `Unconfined` where applied. |
| "PSS automatically checks image signatures and SBOMs." | Separate image/admission/supply-chain policies are needed. |
| "Kubernetes NetworkPolicy is auto-configured by PSS." | NetworkPolicy is a separate control. |
| "A Pod failing to run is always PSA's fault." | There are also scheduling, image pull, runtime, app/volume errors. |
| "We can lower policy during debugging and turn it back on risk-free." | Pods created while policy was weak can persist after tightening. |
| "Namespace exemptions are low-privilege." | Broad namespaces can hold many workloads; scope/owner/timebox are needed. |
| "Pinning v1.N is safe forever." | Newer PSS versions may add controls; periodic migration is needed. |
| "`latest` never changes." | Semantics can change when the control plane is upgraded. |
| "Restricted and a RuntimeClass sandbox are the same thing." | RuntimeClass and PSS are distinct mechanisms that can complement each other. |
| "A non-root UID container cannot read Secrets." | It can read Secret mounts if filesystem permissions allow. |

## 50. Acceptance Checklist for PSS and PSA

### Namespace and Governance

- [ ] Correct Namespace, owner, cluster version, OS, and policy version identified.
- [ ] `enforce`, `warn`, and `audit` set according to plan with an owner.
- [ ] `*-version` pinned/tested or `latest` planned with upgrade tests.
- [ ] RBAC to modify Namespace labels restricted to platform admins/protected GitOps.
- [ ] Cluster defaults and exemptions reviewed by security.
- [ ] System components needing host privileges separated from application namespaces.
- [ ] Exemptions have scope, justification, audit, owner, and review cadence.
- [ ] Audit pipeline exists for label changes and denied Pod creations.

### Pod Manifests

- [ ] No `hostNetwork`/`hostPID`/`hostIPC` in Baseline/Restricted.
- [ ] No `securityContext.privileged: true`.
- [ ] No direct `hostPath` mounts in app Pods.
- [ ] No `hostPort` unless approved by exception/policy.
- [ ] No capabilities added outside the PSS-allowed set.
- [ ] `procMount`, AppArmor, SELinux, and sysctls comply with the policy version.
- [ ] Restricted Linux: `runAsNonRoot: true` and no `runAsUser: 0`.
- [ ] Restricted Linux: `allowPrivilegeEscalation: false`.
- [ ] Restricted Linux: `capabilities.drop: ["ALL"]`; valid additions if any.
- [ ] Restricted Linux: `seccompProfile.type: RuntimeDefault` or provisioned `Localhost`.
- [ ] Restricted volumes belong to the allowed set.
- [ ] Main, init, sidecar, and ephemeral container specs all checked.
- [ ] Linux/Windows policies and runtime support align.
- [ ] Application image supports file ownership/permissions/ports as non-root.

### Additional Controls Outside PSS

- [ ] Registry/image digest/signer/provenance/SBOM/vulnerability gates verified.
- [ ] Secret/ServiceAccount RBAC and workload identity least-privileged.
- [ ] No unapproved Docker/containerd sockets, `hostPath`, or node access.
- [ ] NetworkPolicy/egress and service authentication designed separately.
- [ ] `readOnlyRootFilesystem`, resource limits, probes, and quotas applied per workload need.
- [ ] PV/CSI data access, secret mounts, and storage encryption reviewed.
- [ ] Runtime monitoring and incident/break-glass playbooks in place.

### Release/Operations

- [ ] Rendered manifests/Helm values tested against target PSS.
- [ ] Server-side dry-run and negative tests have evidence, not just lint.
- [ ] Deployment/ReplicaSet Pod creations observed; real rollout PASSED.
- [ ] Existing Pods and reschedule/scale-out feasibility evaluated.
- [ ] Rollout window, owner, rollback, and `FailedCreate` alerts established.
- [ ] Cluster upgrades test target PSS version before changing labels.
- [ ] Debug/ephemeral container workflows operate within policy.
- [ ] Audit logs avoid recording unnecessary tokens/secrets.
- [ ] Post-Baseline-to-Restricted transition review completed.

## 51. Self-Assessment Questions and Answers

**Q1.** How does PSS differ from PSA?  
**A:** PSS defines Pod configuration standard levels; PSA is the admission controller enforcing those standards based on Namespace/default/exemption configuration.

**Q2.** Does the `Privileged` level automatically enable `securityContext.privileged: true` for all containers?  
**A:** No; it imposes no PSS restrictions, while PodSpec still determines container configuration.

**Q3.** Does Baseline mandate running as non-root?  
**A:** No. Restricted requires non-root for Linux depending on policy version.

**Q4.** What does Restricted require for Linux capabilities?  
**A:** Drop `ALL` and only permit additions defined by PSS (typically `NET_BIND_SERVICE`).

**Q5.** Does Baseline accept explicit `seccompProfile: Unconfined`?  
**A:** Not where the control applies; Restricted additionally requires a valid `RuntimeDefault` or `Localhost`.

**Q6.** Is `readOnlyRootFilesystem: true` mandatory under PSS Restricted?  
**A:** No. It is useful additional hardening.

**Q7.** Are `secret` volumes forbidden by Restricted?  
**A:** No; the `secret` volume type is allowed, though data read permissions must be controlled separately.

**Q8.** How does an init container running as root affect a Restricted Pod?  
**A:** It can cause the entire Pod to fail Restricted, even if the main container is non-root.

**Q9.** How does `enforce` differ from `warn`?  
**A:** Enforce can reject violating Pod requests at the enforcement point; warn emits warnings without blocking solely because of the warning.

**Q10.** Does `audit` automatically send SIEM alerts?  
**A:** No; an appropriate audit backend/collection/detectors pipeline is needed.

**Q11.** Does `enforce=restricted` on a namespace delete old violating Pods?  
**A:** It does not automatically evict them; new Pods created on rollout/reschedule are evaluated under current admission.

**Q12.** Why can Deployment apply succeed while replicas never become Ready?  
**A:** The controller object was accepted, while the ReplicaSet may be rejected by PSA when creating Pods.

**Q13.** What is the risk of a developer patching a Namespace label to Privileged?  
**A:** They can create privileged Pods while policy is weakened, and those Pods can remain running after the label is reverted.

**Q14.** What are the benefits and risks of using `latest`?  
**A:** Receives new policy updates on upgrades, yet can cause unexpected denials; requires warn/audit/testing.

**Q15.** Does pinning `v1.N` require a maintenance plan?  
**A:** Yes; pinning keeps semantics stable, yet requires review/migration so policies do not remain outdated.

**Q16.** Does a Restricted Pod automatically have a signed, CVE-free image?  
**A:** No; image trust and vulnerability policies are independent.

**Q17.** Does `hostPath` with `readOnly: true` pass Baseline?  
**A:** No; Baseline forbids direct Pod `hostPath` even when mounted read-only.

**Q18.** Can a non-root Linux Pod still read a Secret volume?  
**A:** Yes, if filesystem permissions and the Secret mount permit it.

**Q19.** What happens if a node lacks a `Localhost` seccomp profile?  
**A:** The Pod may fail to start even after passing admission; provision the profile or use `RuntimeDefault` where suitable.

**Q20.** What are the minimum acceptance tests before switching to Enforce Restricted?  
**A:** Full coverage of rendered manifests, server-side tests, negative denied cases, successful Pod creation/rollout, runtime readiness, version/OS compatibility, owner/rollback, and auditing.

## 52. Key Terminology

- **PSS — Pod Security Standards:** Pod configuration standards with Privileged/Baseline/Restricted.
- **PSA — Pod Security Admission:** Built-in admission controller enforcing PSS.
- **Privileged (level):** Level imposing no PSS restrictions; distinct from container `privileged: true`.
- **Baseline:** Level reducing obvious privilege escalation settings while preserving compatibility.
- **Restricted:** Stricter hardening level adding non-root, seccomp, and capability controls.
- **Enforce:** Mode rejecting violating requests at the enforcement point.
- **Warn:** Mode warning about violations.
- **Audit:** Mode recording violations in audit events.
- **Policy version:** Version of PSS rules used by each mode.
- **Admission:** Controlling requests before API resources are persisted/applied.
- **PodSecurityPolicy (PSP):** Legacy mechanism removed in v1.25.
- **securityContext:** Privilege/security configuration section at Pod/container level.
- **runAsNonRoot:** Requirement that containers not run with UID 0.
- **allowPrivilegeEscalation:** Field tied to `no_new_privs` on Linux.
- **Capabilities:** Special Linux process privileges.
- **Seccomp:** Linux system call filtering mechanism.
- **AppArmor / SELinux:** Mandatory access control mechanisms.
- **hostNetwork/hostPID/hostIPC:** Sharing host namespaces.
- **hostPath:** Volume mounting a node filesystem path.
- **hostPort:** Exposing a container port via a host port.
- **RuntimeClass:** Selection of runtime handler/configuration.
- **PVC/CSI:** Storage resource interface and driver.
- **Init container:** Container running during Pod initialization.
- **Ephemeral container:** Container added to a Pod for debugging.
- **Deployment/ReplicaSet:** Controllers creating and managing Pods toward desired state.
- **RBAC:** Kubernetes authorization via Roles/Bindings.
- **Policy drift:** Policy/config behavior diverging from the expected baseline.
- **Break-glass:** Controlled emergency access or exception.
- **Defense in depth:** Multiple independent security layers jointly reducing risk.

## 53. Official Technical Documentation

Use official documentation to verify specifics per Kubernetes/PSS version and deployment environment:

- Kubernetes — Pod Security Standards: https://kubernetes.io/docs/concepts/security/pod-security-standards/
- Kubernetes — Pod Security Admission: https://kubernetes.io/docs/concepts/security/pod-security-admission/
- Kubernetes — Enforce Pod Security Standards with Namespace Labels: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/
- Kubernetes — Enforce Pod Security Standards with Admission Controller: https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-admission-controller/
- Kubernetes — Migrate from PodSecurityPolicy: https://kubernetes.io/docs/tasks/configure-pod-container/migrate-from-psp/
- Kubernetes — Admission Controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes — Security Context: https://kubernetes.io/docs/tasks/configure-pod-container/security-context/
- Kubernetes — Seccomp: https://kubernetes.io/docs/tutorials/security/seccomp/
- Kubernetes — AppArmor: https://kubernetes.io/docs/concepts/security/app-armor/
- Kubernetes — Ephemeral Containers: https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/
- Kubernetes — Debugging Running Pods: https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/
- Kubernetes — RBAC: https://kubernetes.io/docs/reference/access-authn-authz/rbac/
- Kubernetes — Network Policies: https://kubernetes.io/docs/concepts/services-networking/network-policies/
- Kubernetes — Volumes: https://kubernetes.io/docs/concepts/storage/volumes/
- Kubernetes — Audit: https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/

Detailed criteria such as AppArmor, SELinux types, sysctls, HostPorts, and OS-specific exceptions can change across PSS versions. In real deployments, verify against the PSS table for the exact Kubernetes release, inspect admission config, and test on a staging cluster before altering production policy.

## 54. Summary: Restricted Is a Deployment Foundation, Not an Absolute Security Certificate

**Privileged** allows Pod configurations with virtually no PSS limits, making it suitable only for system workloads with clear justification and strict privilege governance. **Baseline** eliminates overtly dangerous settings without enforcing all best practices. **Restricted** sets higher expectations for Linux application Pods: non-root, no privilege escalation, dropped capabilities, valid seccomp, restricted volume types, and all Baseline conditions inherited.

Eight principles to remember:

1. **Distinguish standard from mechanism:** PSS is the rule set; PSA is one way to enforce it.
2. **Choose the right level:** applications should generally target Restricted; system components needing host access must be isolated and reviewed.
3. **Check every container:** main, init, sidecar, and ephemeral debug containers can all cause a Pod to fail.
4. **Understand the modes:** enforce rejects, warn warns, audit supports observation; each mode has its own policy level/version.
5. **Do not confuse controller apply with Pod creation:** verify ReplicaSets, Pod conditions, and real rollouts.
6. **Verified migration:** inventory, baseline enforcement, restricted warn/audit, remediation, canary, then restricted enforcement.
7. **Protect who changes policy:** Namespace labels/exemptions are sensitive administrative privileges requiring RBAC, auditing, and approval.
8. **Combine other layers:** image signatures, SBOM/scanning, registry access, Secrets RBAC, NetworkPolicy, node hardening, and runtime monitoring remain essential.

**Core Message:** A Pod is truly under control only when the organization knows **which PSS level is active, in which mode and version, which PodSpecs are rejected, who can alter the policy, and whether workloads can be safely redeployed during scale-out, rollout, or incident recovery**. PSS/PSA is an important deployment guardrail, but it does not replace identity management, supply-chain security, and runtime monitoring.
