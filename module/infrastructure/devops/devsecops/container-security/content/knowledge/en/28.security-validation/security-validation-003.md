# Automated Validation of Users, Privileges, Mounts, and Namespaces

> **Chapter:** Security Validation  
> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Topic:** Building automated, evidence-backed checks for Linux users/groups, privileges and Linux capabilities, Kubernetes ServiceAccounts/RBAC, filesystem mounts, Pod/Linux namespaces, and image/runtime identities; combining static policy, admission, runtime attestation, and negative tests.  
> **Safe practice scope:** Examples use synthetic data, secret-free manifests, offline Python standard library, and **read-only** `kubectl`/Docker commands in an authorized sandbox. Never run `--privileged` containers, mount the Docker socket/host root, SSH into production nodes, grant cluster-admin, or install privileged eBPF agents just for a lab. Check commands are described rather than **executed** while authoring this lesson.

A Pod with `runAsNonRoot: true` does not prove every process inside it lacks a dangerous Linux capability. A Dockerfile with `USER 10001` does not prove the container has no host filesystem or Docker socket mount. A Kubernetes namespace named `production` is not a Linux kernel namespace, and `volumeMounts[*].readOnly: true` does not by itself prove data on the backend storage is properly isolated across tenants.

That is the core of this lesson: **automate validation across every boundary that can be crossed, rather than matching a few YAML keys and marking PASS**. A sound result must answer: *which asset must be protected, what does policy expect, what did the manifest declare, what did API/admission accept, what actually runs at process/runtime level, did negative tests deny as expected, and what evidence is still missing?*

For example, suppose a system receives a Deployment from CI with a signed image, the scanner finds no critical CVEs, and Pod Security Admission (PSA) reports valid. The app might still hold permissions to call the Kubernetes API via an unneeded ServiceAccount, write to a shared PVC, or run on a node with different host interfaces. Therefore, container/Kubernetes security validation must **connect four domains**: users, privileges, mounts, and namespaces—and evaluate them together against a concrete threat model.

**Safety principle:** Use policy to block unauthorized privileges at review/admission time, use runtime checks to verify actual state, use audits/negative tests to measure effectiveness, and report `UNKNOWN` explicitly when observability is missing. Never run an exploit to "prove" a configuration is vulnerable.

## Learning Objectives

After this lesson, learners can:

1. Distinguish Dockerfile `USER`, OCI image config `User`, Kubernetes `runAsUser/runAsGroup/runAsNonRoot`, and effective process UID/GID.
2. Explain Linux real/effective/filesystem UID/GID, supplementary groups, setuid, user namespaces, and host/container mapping.
3. Evaluate `privileged`, `allowPrivilegeEscalation`, Linux capabilities, `seccompProfile`, AppArmor/SELinux, and `readOnlyRootFilesystem`.
4. Separate Linux/process privileges from Kubernetes ServiceAccount/RBAC and cloud workload identity.
5. Build a mount matrix covering rootfs, `emptyDir`, `hostPath`, PVC, Secret/ConfigMap/projected volumes, `subPath`, and runtime sockets.
6. Distinguish Kubernetes Namespaces (API scope) from Linux PID, network, IPC, mount, user, and UTS namespaces.
7. Identify the impact of `hostPID`, `hostIPC`, `hostNetwork`, `shareProcessNamespace`, and user namespace `hostUsers` per version support.
8. Understand why containers usually share the **host kernel**, whereas sandbox/VM runtimes provide a different boundary layer.
9. Write static checks covering **all containers**: app, init containers, sidecars, and ephemeral containers, plus Pod-level settings.
10. Separate validation phases: source manifests, rendered manifests, API admission, persisted objects, and runtime process/mount/namespace state.
11. Design a policy engine with `PASS`, `FAIL`, `NEEDS_REVIEW`, and `NOT_APPLICABLE` verdicts and traceable evidence IDs.
12. Use `kubectl auth can-i`, JSONPath/describe metadata, scoped Docker inspect, and policy dry-run within authorized bounds.
13. Write negative tests using intentionally invalid fixtures without deploying dangerous Pods.
14. Spot false positives/false negatives caused by container defaults, image `USER`, admission mutation, runtime handlers, CSI/CNI, and stale metadata.
15. Protect sensitive data and privileged nodes during evidence collection: never log `Secret.data`, `docker inspect` environments, raw tokens, host mounts, or process env.
16. Integrate validation into CI, admission, drift scanning, and release gates with exception/expiry tracking and rollback.
17. Complete five safe labs: static matrix, offline Python linter, read-only Docker/K8s inventory, RBAC/namespace tabletop, and gate/incident response.
18. Write validation reports containing expected vs. observed, policy version, asset scope, missing evidence, and owner.

## 1. How Security Validation Differs from Syntax Checking

### 1.1. Four Layers of Evidence

```mermaid
flowchart TD
  A["Source Dockerfile/Helm/Kustomize/POD YAML"]
  B["Render + static security policy"]
  C["Kubernetes API RBAC/admission/persisted Pod"]
  D["Kubelet/CRI/OCI runtime + host kernel"]
  E["Process UID/GID/caps + mounts + Linux namespaces"]
  F["Evidence + negative tests + audit + release decision"]
  A --> B --> C --> D --> E --> F
```

**Layer 1 — Intent:** Manifest requests `runAsUser: 10001`.  
**Layer 2 — API:** Did admission accept or mutate the resource?  
**Layer 3 — Runtime:** What UID/GID/capabilities/namespaces do PID 1 and child processes actually run with?  
**Layer 4 — Enforcement:** Are disallowed actions denied as expected (in a safe test environment), and do logs/metrics prove it?

One source proves only what it observes. Checking Helm values is insufficient if the chart renders differently; `kubectl get pod` does not show all actual host mounts; `id` in one process does not prove Kubernetes RBAC is restricted.

### 1.2. Commonly Confused Pairs

| First Concept | Does Not Equal | Reason |
|---|---|---|
| `USER 10001` in Dockerfile | All processes always run non-root | K8s/OCI runtime overrides, setuid helpers, app logic |
| `runAsNonRoot: true` | All privilege types locked down | Capabilities, API tokens, `hostPath`, storage remain independent |
| `privileged: false` | Zero host access | `hostPath`/runtime sockets/caps/host namespaces still need review |
| `allowPrivilegeEscalation: false` | Zero capabilities | Controls `no_new_privs`/setuid paths; does not strip existing privileges |
| `readOnlyRootFilesystem: true` | Cannot write anywhere | Writable volumes/`emptyDir`/PVC can still be mounted |
| `volumeMount.readOnly: true` | Backend storage and replicas are immutable | Other writers, storage ACLs, filesystem semantics |
| Kubernetes Namespace | Linux PID/mount/net/user namespace | API isolation differs from kernel isolation |
| `hostNetwork: false` | Default-deny egress exists | CNI NetworkPolicy and traffic paths require verification |
| `serviceAccountName: app` | App has no Kubernetes API rights | RBAC/token mounts and cloud identity must be checked |
| Pod `Running` | Kernel policy is fully enforced | Runtime evidence/hooks/negative tests may still be missing |

### 1.3. Splitting PASS into Tiers

```text
PASS_CONFIG:       Source/rendered manifest satisfies static policy.
PASS_ADMISSION:    API admission enforces as expected with right scope/version.
PASS_RUNTIME:      Effective process/mount/namespace/identity observed.
PASS_NEGATIVE:     Forbidden operations are denied in sandbox.
PASS_OPERATIONAL:  Drift, audit, data protection, exceptions, and SLO are healthy.

NOT_TESTED:        No actual test evidence collected yet.
NEEDS_REVIEW:      Missing fields/sources or policy-dependent.
FAIL:              Confirmed rule violation.
```

An offline linter can prove `PASS_CONFIG` on a fixture, but it **cannot** record `PASS_RUNTIME` for a live cluster.

### 1.4. Why Validation Should Be Threat-Driven

A container processing untrusted external code needs stricter isolation than a trusted internal job. A database Pod legitimately needs a writable PVC, whereas a web frontend should not mount `hostPath` or an SA token. A blanket rule like "all mounts must be read-only" will break workloads or be meaningless; it is far better to specify **which exact volume is writable, by whom, under which path, and for how long**.

## 2. Validation Objective Matrix

### 2.1. Four Core Target Domains

| Domain | Question | Configuration Data | Runtime Data |
|---|---|---|---|
| **Users** | Which UID/GID does the process run as, and how does it map to the host? | Image `User`, `runAs*`, `supplementalGroups` | `/proc/self/status`, `id` if permitted, userns mapping |
| **Privileges** | What kernel caps, privileges, and API/IAM rights exist? | `privileged`, `allowPrivilegeEscalation`, caps, PSA, RBAC | Effective caps, `NoNewPrivs`, runtime observations, API audit |
| **Mounts** | Which data/host paths are readable/writable? | `volumeMounts`, volume types, `readOnlyRootFilesystem` | Actual mounts/mount flags/CSI metadata, access outcomes |
| **Namespaces** | Which host/Pod/tenant resources does the process share? | `hostNetwork`/`hostPID`/`hostIPC`/`shareProcessNamespace`/`hostUsers` | Namespace inodes/IDs, runtime handler, node/Pod identity |

### 2.2. Asset-Based Risk Classification

Example policy for namespace `orders-prod`:

```yaml
# SECURITY INTENT FIXTURE — not a Kubernetes resource.
workload_class: web-standard
assets:
  - customer-order-API
  - short-lived-service-token
  - internal-config
expect:
  uid_nonzero: true
  drop_all_capabilities: true
  privileged: false
  allow_privilege_escalation: false
  seccomp: RuntimeDefault
  rootfs_readonly: true
  writable_paths: ["/tmp"]
  host_namespace_sharing: false
  hostpath: forbidden
  service_account_token: not-mounted
  kubernetes_api_access: no-unnecessary-permissions
gates:
  static: mandatory
  admission: mandatory
  runtime: evidence-required
  negative: sandbox-only
```

Policy intent must be versioned, approved, and tied to a workload class—never allowing apps to attach self-exempting annotations.

### 2.3. Why Multiple Sources Must Be Checked

Manifests can change via Helm/Kustomize rendering, mutating admission, manual `kubectl patch`, ephemeral container updates, node runtime defaults, or replacement after rescheduling. If CI checks only a YAML file in a repo, the persisted Pod may differ. If runtime checks only `id -u`, RBAC or host mount changes go unseen.

### 2.4. Objects That Must Be in Scope

- Workloads: Deployment, StatefulSet, DaemonSet, Job, CronJob, bare Pod.
- App containers **and** init/sidecar containers; modern Kubernetes sidecars may be expressed under `initContainers` with a restart policy depending on version.
- Ephemeral containers added via subresource have different permissions/restrictions and require dedicated scope checks.
- Privileged system Pods: CNI/CSI/monitoring/backup agents, with explicit exceptions rather than excluding an entire namespace.
- Linux nodes/container runtimes and VM-based/Kata/gVisor workloads, where host vs. guest semantics differ.
- ServiceAccounts, Role/RoleBinding/ClusterRole/ClusterRoleBinding, cloud IAM associations.
- Persistent volumes, `hostPath`, `emptyDir`, projected secret/config, CSI, and runtime socket mounts.

### 2.5. Minimum Audit Evidence

Every finding should include `policy_id`, `policy_version`, workload UID/owner, scope, field path, expected vs. observed, source and timestamp, verdict, explanation, and remediation/exception owner. Never record environment variables, tokens, `Secret.data`, or full Kubernetes Secret objects.

## 3. An Explainable Automated Verdict Model

### 3.1. Check States

| Verdict | Used When | Example |
|---|---|---|
| **PASS** | Evidence satisfies condition within scope | Container declares `runAsUser: 10001` and static policy requires UID > 0 |
| **FAIL** | Confirmed violation | `privileged: true` on a standard app |
| **NEEDS_REVIEW** | Missing effective context or version-dependent | Image `USER` not inspected, `runAsUser` undeclared |
| **NOT_APPLICABLE** | Control does not apply to platform/workload | Linux capabilities rule on Windows Pod, with `spec.os.name: windows` evidence |
| **NOT_TESTED** | Corresponding phase has not run | Offline linter cannot inspect actual OCI process caps |

**PASS is a conclusion for a specific check**, not a blanket certificate of container security.

### 3.2. When Fields Are Omitted

For example, leaving `allowPrivilegeEscalation` unset does not automatically equal `false`; an omitted `runAsUser` may inherit Pod `securityContext` or image user; an omitted `seccompProfile` may fall back to kubelet defaults/version, though static policy may still require explicit `RuntimeDefault` to prevent drift.

A sound linter can:

1. Evaluate Pod-level inheritance.
2. Evaluate container overrides.
3. Check whether policy demands explicit fields.
4. Check whether platform/kubelet defaults are documented + verified.
5. If effective value cannot be determined, return `NEEDS_REVIEW`, not `PASS`.

### 3.3. Recording Auditable Evidence

```json
{
  "check_id": "USER-001",
  "phase": "STATIC_RENDERED",
  "policy_version": "container-validation-v1",
  "resource": {
    "kind": "Deployment",
    "namespace": "orders-prod",
    "name": "orders-api",
    "container": "app"
  },
  "field_path": "spec.template.spec.containers[app].securityContext.runAsUser",
  "expected": "explicit nonzero Linux UID",
  "observed": 10001,
  "verdict": "PASS",
  "source": "synthetic-rendered-manifest",
  "runtime_verified": false
}
```

This is a synthetic record, not real scan output. `runtime_verified=false` prevents mistaking static compliance for host/runtime proof.

### 3.4. Rule Precedence and Aggregation

A resource with 20 PASSes and 1 FAIL on `privileged: true` **must still FAIL** under mandatory policy. If there are no FAILs but two mandatory controls lack evidence, the aggregate is `NEEDS_REVIEW`. An exception must never silently convert FAIL into PASS; it must record `WAIVED_WITH_OWNER` alongside expiry, compensating controls, and scope.

### 3.5. Do Not Replace Evidence with a Scalar "Security Score"

A score of 95/100 can hide an RW Docker socket mount (host risk), while numerous minor "deductions" might just be style choices. Use blocking rules driven by risk/threat model and report exact fields and evidence. Optional scores may aid dashboards, never release decisions.

## 4. Validating Linux Users: Image, Pod, and Live Process

### 4.1. Dockerfile `USER`

```dockerfile
# Example only — not an executable build in this lesson.
FROM scratch
USER 10001:10001
COPY app /app
ENTRYPOINT ["/app"]
```

This example expresses image build intent to run as UID/GID 10001; it **does not prove** binary `/app` works on `scratch`/static linking or performs no privilege transitions, nor does it prevent Kubernetes from overriding `runAsUser`.

An image with `USER appuser` using a name rather than a numeric ID requires resolving the user database inside the image, with runtime caveats; a static policy enforcing non-root may require a numeric ID or runtime evidence. Never read `/etc/shadow` to verify users.

### 4.2. Kubernetes Pod vs. Container `securityContext`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: identity-example
  namespace: security-lab
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
  containers:
    - name: app
      image: registry.example.invalid/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
```

**Illustrative manifest only**—placeholder image digest cannot be pulled; do not deploy directly. Pod-level `securityContext` supplies defaults for containers when not overridden at container level. For fields supported at both scopes, container overrides take precedence per Kubernetes semantics; review the *effective* setting for every container.

### 4.3. `runAsNonRoot` Differs from `runAsUser`

- `runAsNonRoot: true` requires the runtime/kubelet to avoid running the container process as root per corresponding checks; startup can fail if the image user is root or unknown.
- `runAsUser: 10001` specifies an exact numeric UID.
- `runAsGroup: 10001` sets the primary GID, but does not eliminate supplementary groups.
- Inherited `fsGroup`/`supplementalGroups` and image `/etc/group` can affect volume permissions; behavior must be verified per Kubernetes/runtime/version.
- UID 0 inside a **user namespace** is not always host root; policy must still be enforced per threat model/PSA.

### 4.4. Real/Effective/Saved/Filesystem UID and Groups

Linux processes have real UID, effective UID, saved-set UID, and filesystem UID, and similarly GIDs and supplementary group lists. Running `id -u` reveals only the effective UID in that command's process context; it does not prove the identity of all processes. `/proc/<pid>/status` (when authorized) exposes `Uid`, `Gid`, `Groups`, `Cap*`, `NoNewPrivs`, and `Seccomp`, subject to host vs. PID namespace boundaries and privilege/LSM restrictions.

### 4.5. Supplementary Group Inheritance and PVCs

A process with primary GID 10001 may still belong to another group granting read access to PVC/host-mounted files. Kubernetes `supplementalGroupsPolicy: Strict` helps constrain group merging on supported platforms/versions/nodes; do not enforce it universally without verifying cluster API/node support. For proof, inspect effective groups/volume ACLs and run negative file access tests in a sandbox.

### 4.6. Image Name Resolution Is Not a Security Boundary

An image running `USER nginx` can resolve to different UIDs across base images/releases; UID 10001 can also collide with a host UID on bind mounts without user namespaces. Select a nonzero numeric UID, explicit GID, proper volume permissions, and userns per threat model; do not assume every app can run with an arbitrary UID unless the filesystem is prepared.

### 4.7. Inspect Init and Ephemeral Containers Separately

```text
Check Pod.spec:
  containers[]:          every app and regular sidecar
  initContainers[]:      initializers and supported restartable sidecars
  ephemeralContainers[]: debug containers added via subresource

For each:
  image/user, securityContext, caps, mounts, privilege flags,
  process identity and authorized exception.
```

A Pod with a non-root app container but a privileged/`hostPath` `initContainer` still creates attack surface. If a policy engine scans only `containers[0]`, that is a blind spot.

### 4.8. Practical Conclusion Levels

| Evidence | Permitted Conclusion |
|---|---|
| Dockerfile `USER 10001` | Image build intent; must inspect final image config |
| OCI image config `User` | Default image identity |
| Rendered Pod `runAsUser: 10001` | Requested effective UID at config level |
| Persisted Pod after admission | Accepted Pod spec on the API server |
| Authorized runtime `/proc/.../status` | UID/GID/caps of the *observed process* |
| Kernel security/audit events | May reveal credential transitions per hooks/outcomes |

Never claim "all processes are non-root" from a single PID 1 sample.

## 5. Linux Privileges: Root, Capabilities, No-New-Privileges, and Syscalls

### 5.1. Not All Privileges Reside in UID 0

Linux splits many special privileges into **capabilities**. A non-root process can still hold capabilities depending on file/runtime/namespace context, while a UID 0 process with dropped capabilities has different privileges than root with default sets. Assessment must inspect **real/effective credentials + capability sets + namespaces + kernel/LSM restrictions + mounts**.

Capability sets are typically **Permitted, Effective, Inheritable, Bounding, Ambient**. A scanner seeing only `capabilities.add` in a manifest cannot confirm active capabilities on every process: base runtime defaults, bounding sets, file capabilities, exec transitions, and user namespaces all influence the outcome.

### 5.2. Capabilities Requiring Strict Review

| Capability | Risk Depending on Environment | Assessment |
|---|---|---|
| `CAP_SYS_ADMIN` | Broad host/kernel actions | Block for ordinary apps absent approved exception |
| `CAP_SYS_PTRACE` | Process inspection/manipulation subject to restrictions | Never grant to ordinary apps |
| `CAP_DAC_OVERRIDE` | Bypasses certain file permission checks | Review access to mounted data |
| `CAP_NET_ADMIN` | Network stack/rules/interface control per namespace | Scoped platform/CNI use only |
| `CAP_SYS_MODULE` | Kernel module operations where permitted | Very high host risk |
| `CAP_BPF`/`CAP_PERFMON` | BPF/performance interfaces depending on kernel | Node sensor exception; protect agent |
| `CAP_CHOWN`/`CAP_FOWNER` | Change ownership / bypass certain ownership checks | Restrict where `hostPath`/PVC exist |
| `CAP_NET_BIND_SERVICE` | Bind privileged ports under Linux rules | Specific use cases only; consider eliminating need |

Do not treat this table as an exploit map: a capability's impact depends on kernel version, namespaces, file permissions, LSMs, sysctls, and container isolation.

### 5.3. Baseline `securityContext` for Apps Needing No Linux Capabilities

```yaml
# Container securityContext fragment, not a standalone manifest.
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 10001
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
  seccompProfile:
    type: RuntimeDefault
  readOnlyRootFilesystem: true
```

This is a **recommended baseline for compatible apps**, not a compatibility guarantee for every CNI, CSI, DB, networking, or system DaemonSet. Exceptions require asset/risk assessment, an owner, and an expiry.

### 5.4. `allowPrivilegeEscalation: false` Does Not Replace `capabilities.drop: ALL`

On Linux, `allowPrivilegeEscalation: false` sets `no_new_privs` on the process per runtime support; it prevents certain paths from gaining privileges during `execve` (such as setuid binaries or file capabilities), but **does not revoke existing capabilities or credentials**. Kubernetes also notes this field effectively stays true for privileged containers or those with `CAP_SYS_ADMIN`. Policy must therefore check the combination:

1. `privileged: false`.
2. `allowPrivilegeEscalation: false`.
3. `capabilities.drop` includes `ALL`.
4. No dangerous `capabilities.add`; under a strict baseline, add none.
5. Non-root UID/GID and proper filesystem permissions.
6. Seccomp/LSM + mounts + separate identities.

### 5.5. Which Commands Can Inspect Effective Caps?

In an **authorized lab**, `/proc/self/status` shows `CapEff`, `CapPrm`, `CapBnd`, `NoNewPrivs`/`Seccomp`, and tools like `capsh --print` help decode masks if already present. However, these describe only the current process, not all processes. Never run `kubectl exec` into production Pods to "measure" without approval. For node agents, use sanitized telemetry provided by the platform owner.

### 5.6. Setuid Files and Ambient Capabilities

A binary with the setuid bit or file capabilities can alter credentials upon exec if kernel/mount/`no_new_privs`/userns/LSM rules permit. Static capability checks are only part of the picture; assessing escalation paths requires understanding file provenance, mounted filesystems, current capability sets, no-new-privs, and outcomes. **Never** create root setuid binaries or alter host file permissions for a lab.

### 5.7. Meaning of `privileged: false`

`privileged: false` is an important baseline requirement, yet an app could still mount sensitive `hostPath`s, run `hostNetwork`, or use an over-privileged ServiceAccount. Check it alongside `host*` namespace flags, `volumeMounts`, capabilities, and the authorization graph. When a system workload requires privileged mode, audit its image/digest, host mounts, ServiceAccount, update permissions, node pool, and compensating controls.

### 5.8. Distinguishing Intent from Effective State

| Layer | Evidence | Typical Pitfall |
|---|---|---|
| Source Pod | `capabilities.drop: ["ALL"]` | Mutating controller or Helm overrides change it |
| Persisted Pod | `privileged: false` | Init/ephemeral containers left unchecked |
| OCI runtime | Effective capability/bounding sets | Inconsistent runtime defaults/versions |
| Kernel process | `CapEff`/`NoNewPrivs`/`Seccomp` | Sampling PID from the wrong container/process |
| Negative sandbox test | Permission denied accessing fake asset | Denial might stem from another control, not isolating the capability itself |

## 6. Seccomp, AppArmor/SELinux, and Validation Limits

### 6.1. Seccomp Reduces Syscall Surface; It Does Not Grant Privileges

`seccompProfile.type: RuntimeDefault` requests the container runtime's default profile per Kubernetes semantics. **The default profile is not guaranteed identical** across containerd/CRI-O/runtime versions; never write "RuntimeDefault always blocks syscall X" without verifying on the target runtime.

`Unconfined` removes that filtering layer per corresponding semantics and typically violates baselines for standard workloads. `Localhost` requires the profile to exist on the node per kubelet/runtime configuration; seeing a filename in YAML does not prove the profile is actually loaded on every node.

### 6.2. Pod-Level and Container-Level Seccomp

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.invalid/api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

This is an illustrative fragment (a Pod object needs metadata and other fields). Check the effective profile: does container `securityContext` override it? Does Pod-level apply to every relevant container type? Did admission mutate anything? Do nodes/runtimes implement the exact profile?

### 6.3. AppArmor/SELinux

AppArmor and SELinux are Linux Security Modules (LSMs) capable of restricting file/process/network operations per policy. Depending on Kubernetes/kernel/version, AppArmor may be configured via `securityContext.appArmorProfile` or legacy annotations; SELinux via `seLinuxOptions` per runtime/platform. Never add annotations/templates blindly without checking cluster docs.

Key differences:

- **AppArmor profile reference** does not prove the module/profile exists on the node.
- **SELinux labels/options** must align with file/volume labeling and host policy.
- LSM rules can block an operation even when Linux UID/capabilities suffice.
- `privileged` and host-level policies interact differently with LSMs and require platform evidence.

### 6.4. Validating by Platform Capability

| Check | Static | Runtime / Negative |
|---|---|---|
| Do not use `Unconfined` on standard apps | Inspect rendered `securityContext` | Runtime observed profile/alerts if available |
| Explicit `RuntimeDefault` | Check Pod/container inheritance | Compare runtime version/profile enabled |
| `Localhost` profile deployment | Reference profile name | Verify node file/profile loaded via owner |
| AppArmor profile | CRD/API field/annotation per version | Profile exists/enforced on node |
| SELinux context | `seLinuxOptions`, CSI/FS context | Actual process/file labels and denied ops in sandbox |

### 6.5. Use Caution with Syscall-Denial-Based Validation

A syscall returning `EPERM` may be blocked by capabilities, seccomp, LSM, filesystem permissions, userns, or runtime restrictions. An errno alone does not confirm *seccomp* specifically blocked it. Kernel audit/LSM/agent verdicts or controlled variable-isolation tests are needed where authorized and safe.

### 6.6. Windows Containers Are a Separate Branch

Linux fields such as capabilities, seccomp, AppArmor, and SELinux have no equivalent semantics on Windows Pods. If `spec.os.name: windows` and the cluster supports it, the policy engine needs a dedicated control matrix; never falsely pass or fail Linux baselines because fields are absent. Report `NOT_APPLICABLE` with OS evidence, then apply Windows-appropriate security checks.

## 7. Validating Kubernetes API Permissions and Cloud Identity

### 7.1. A Linux UID Is Not a Kubernetes Principal

A UID 10001 process can still call the Kubernetes API using a ServiceAccount token if mounted/readable. Likewise, a UID 0 process does not automatically hold `cluster-admin`. The policy engine must separate two axes:

- **Local kernel privilege:** UID/GID, caps, seccomp/LSM, namespaces, mounts.
- **Kubernetes authorization:** ServiceAccount, Role/ClusterRole/Bindings, and token mount/audience.

Cloud workload identity is a third axis; Kubernetes RBAC does not describe AWS/Azure/GCP IAM grants.

### 7.2. Disable Auto-Mounted API Tokens for Apps Not Using the API

```yaml
# Pod spec fragment.
spec:
  serviceAccountName: orders-app
  automountServiceAccountToken: false
```

When set on the Pod, `automountServiceAccountToken` takes precedence over the ServiceAccount-level field per Kubernetes semantics. However, this is **not** proof all API/cloud credentials are eliminated: a manual `projected.serviceAccountToken` volume can still be declared, and workload identity federation or injected app secrets can provide other paths. Check Pod volumes and API/cloud grants separately.

### 7.3. Evaluate RBAC Rights by Verbs and Resources

| Permission | Impact to Analyze | Verification |
|---|---|---|
| `get/list/watch secrets` | Potential access to secret material within scope | RoleBindings, authz/audit; never read secret data |
| `create/patch pods` | Can create/modify workloads subject to admission | RBAC + PSA/validating policy + audit |
| `create pods/exec` | Can interact with processes inside permitted Pods | Subresource grants, audit |
| `update deployments` | Can alter images/templates/replicas | Scope, policy controls, rollout logs |
| `bind/escalate/impersonate` | Can bypass RBAC governance constraints depending on grants | Explicit high-risk rule review |
| Cluster-wide wildcard `*` | Broad blast-radius risk | Block for standard apps; narrow approvals |

An RBAC `RoleBinding` grants rights within the binding's namespace (even when binding a ClusterRole). A `ClusterRoleBinding` is cluster-wide. Static scanners must not miscount a RoleBinding in namespace A as cluster-wide.

### 7.4. Non-Mutating Permission Check Commands

```bash
# Run with granted sandbox kubeconfig; do not impersonate other principals.
kubectl auth can-i get pods -n security-lab
kubectl auth can-i create pods/exec -n security-lab

# Query the ServiceAccount name of a hypothetical Pod in the sandbox.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.serviceAccountName}{"\t"}{.spec.automountServiceAccountToken}{"\n"}'
```

`kubectl auth can-i` checks the **current caller**, not another Pod's ServiceAccount. Auditing effective permissions of other SAs requires cluster-owner-authorized `SelfSubjectAccessReview`/`SubjectAccessReview`, impersonation, or a platform RBAC graph; learners must not add `--as` to bypass access controls.

### 7.5. A Secret Reference Does Not Prove Contents Were Read

A Pod spec referencing a Secret via `secretKeyRef` or a projected volume creates a potential access path if mount/env injection succeeds. Yet declaring the reference does **not** prove the secret was read by an attacker or exfiltrated; check actual Pod status/access logs per permissions. Never run `kubectl get secret -o yaml` for a lab: Base64 is not data protection.

### 7.6. Independent Cloud IAM Scopes

Cloud workload identity federation or instance roles can grant storage, KMS, or other cloud API access even when Kubernetes RBAC is minimal. Validation must map `namespace/SA subject → cloud principal/audience/trust policy/role grants`; request read-only sanitized policy exports from the cloud owner. Never query metadata endpoints for live credentials in a lab.

### 7.7. Permission Does Not Equal Usage

RBAC/manifests reflect **possibility**; Kubernetes/cloud audits reflect **requests** and **outcomes** when logging is enabled; forensic claims require provenance, timestamps, and actor attribution. Rule `RBAC-SECRET-001` may FAIL because an SA holds unnecessary `list secrets`, but an incident report must never automatically say "secrets stolen."

## 8. Root Filesystem and Mount Points: Checking What Is Actually Writable

### 8.1. Read-Only Rootfs Does Not Block All Writes

`readOnlyRootFilesystem: true` requests that the container's root filesystem be mounted read-only per runtime semantics. The app can still write to `emptyDir`, PVC, tmpfs, or mounted writable volumes; image files could even be copied to a writable volume for modification. Therefore, the security baseline needs:

1. Read-only rootfs whenever app-compatible.
2. Allowlist only necessary writable volume mount paths.
3. No arbitrary `hostPath`/runtime sockets.
4. Read-only mounts for read-only data/config/secrets.
5. No overlapping mounts/path shadowing causing bypasses.
6. Backend ACLs, UID/GID, CSI policies, and auditing.

### 8.2. Least-Privilege Filesystem Manifest Example

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-example
  namespace: security-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.invalid/static-app@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /tmp
          readOnly: false
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

This is a **manifest fixture**—not deployable due to the placeholder digest. Mounting `/tmp` writable is an explicit exception; `emptyDir.sizeLimit` does not replace resource quotas/cgroups/eviction handling, and node storage backing semantics depend on configuration. Never assume an app with RO rootfs cannot write logs, caches, or temp files.

### 8.3. Volume Type Matrix

| Volume | Security Characteristics | What to Verify |
|---|---|---|
| `emptyDir` | Pod-shared ephemeral data tied to Pod lifecycle; disk or memory | Write paths, resource limits, cross-container access |
| `hostPath` | Mounts a node filesystem path | Path/type/RO/RW/privileges; typically banned for apps |
| PVC/CSI | Persistent/backend storage | Access modes, ACLs, encryption, mount flags, tenant isolation |
| Secret | Data from K8s API resource mounted/projected | Never log contents, mount scope, SA/RBAC, rotation |
| ConfigMap | Config data that may hold sensitive settings even if not meant for secrets | Mounts/env refs, update behavior |
| Projected volume | Aggregates token/config/downwardAPI sources | Token audience/TTL, no unneeded projections |
| `subPath` | Mounts a subdirectory/file | Path/ownership/updates; do not infer from parent volume |
| CSI ephemeral | Driver-provided data | Driver node rights, storage credentials, lifecycle |
| Device/socket mount | Can grant powerful non-filesystem access | Runtime sockets, host services, safe interface controls |

### 8.4. `volumeMounts[].readOnly` Has Narrow Scope

`readOnly: true` on a mount reduces writes through that mount, but **does not guarantee** another Pod cannot write to the backend volume, does not verify application authorization, and does not block unauthorized reads. Verify:

- Exact mount name/path and volume type.
- Which containers use the mount, and whether each mounts it `readOnly`.
- Whether another mount points RW to the same backend.
- Filesystem ACLs, backend credentials, and mount options.
- Data owner, mount history, and access logs where available.

### 8.5. `hostPath` and Runtime Sockets Are Especially Sensitive

An app with `hostPath: /var/run` or a bind mount of `/var/run/docker.sock` can reach critical host interfaces depending on runtime permissions. A rootful Docker daemon socket often equates to broad host control and cannot be "made safe" merely via `runAsNonRoot`. Static policy should block `hostPath` entirely for standard apps; exceptions for CSI/CNI/node agents require scoped paths, mode, node pools, image digests, and auditing.

### 8.6. Checking Mount Shadowing and Path Collisions

If an app sets `readOnlyRootFilesystem: true` yet mounts a writable PVC over `/app/config`, code or configs under that path remain modifiable. Mounting `/tmp` or `/dev/shm` can provide writable space for code/IPC; consider `noexec`/`nosuid`/`nodev`/mount flags per platform when needed, but **do not assume they are enforced just because the manifest omits options**.

### 8.7. Volume Permission Errors Do Not Prove Host Policy

A file write returning `EACCES` could stem from file mode/ACL/LSM/read-only mount/CSI backend rather than `readOnlyRootFilesystem` specifically. Proving a specific control requires a negative test with an observable target outcome and controlled setup (sandbox only). Avoid altering ownership/permissions on production PVCs just to generate an event.

### 8.8. Sensitive File Reads Require Least Privilege, Not Just Read-Only

A Secret volume is mounted read-only by default, yet a process with permissions can still **read** the credential. If the workload does not need the secret or SA token, remove the mount/scope; if needed, enforce file mode, UID/GID, audiences, key lifecycle, and app permissions. Never expose secret values in validator output or tickets.

## 9. Linux Namespaces vs. Kubernetes Namespaces: Two Different Concepts

### 9.1. Linux Namespaces Isolate a Process's View of Resources

Linux namespaces can partition views of PIDs, network interfaces, IPC, mount points, UTS hostnames, user IDs, cgroups, and time (depending on kernel/configuration). They are building blocks of container isolation **on the same host kernel**. They do not protect files or credentials if the process still holds mount, read, or API permissions.

### 9.2. A Kubernetes Namespace Is an API Scope

A Kubernetes Namespace scopes namespaced resources and policies like RBAC, resource quotas, PSA labels, and NetworkPolicy selectors. It **does not** create a separate host kernel or guest VM. Two Pods in different namespaces can still sit on the same node, share the same kernel, and communicate over the network if policies allow.

### 9.3. Linux Namespace Types Table

| Namespace | Isolates View Of | Additional Considerations |
|---|---|---|
| PID | Process IDs / process tree | `hostPID`, Pod PID sharing, process privileges |
| Network | Interfaces / routes / sockets | `hostNetwork`, CNI, localhost, host services |
| IPC | Shared memory / message queues / semaphores | `hostIPC` and IPC permissions |
| Mount | Filesystem mount tree | `hostPath`, bind mounts/CSI, path mappings |
| UTS | Hostname / domainname | Does not block API or volume access |
| User | UID/GID mappings / capability scope | `hostUsers`, host UID exposure, runtime support |
| Cgroup | Cgroup namespace view | Separate resource limits / cgroup controller policies |
| Time | Certain clocks on supported kernels | Not an authorization boundary |

A distinct namespace inode does not prove assets are properly authorized; different namespace views can still share underlying kernel resources.

### 9.4. Dangerous Pod-Level Flags for Standard Workloads

```yaml
# Intention-only Pod.spec excerpt for ordinary isolated Pod.
spec:
  hostPID: false
  hostIPC: false
  hostNetwork: false
  shareProcessNamespace: false
```

There is no `hostMount: false` equivalent in the core Pod spec: mount namespaces and volume mounts are governed by runtime/Pod sandbox/mount configuration. Never treat defaults as policy; evaluate the actual Pod spec and kernel view when the threat model demands it.

### 9.5. `hostPID: true`

Allows the Pod to share the host PID namespace per Kubernetes/runtime semantics, increasing exposure to the host process list and host process interfaces subject to permissions/LSM. `hostPID` does not automatically grant `CAP_SYS_PTRACE` or host-root, but it mandates reviewing capabilities, `/proc` mounts, ServiceAccounts, node pools, and other controls. Typically forbidden for apps, with narrow exceptions for system agents.

### 9.6. `hostNetwork: true`

Allows the Pod to share the host network namespace, altering IP/routes/localhost surface and how CNI NetworkPolicies may apply. It does not grant "network admin privileges" without capabilities, but expands reachability to node-local services. DNS policy `ClusterFirstWithHostNet` may be used when specific DNS is needed—a networking function, not a security guarantee.

### 9.7. `hostIPC: true`

Shares the host IPC namespace, opening access to host IPC resources subject to Linux permissions. Check whether the app genuinely needs host IPC, kernel/userspace implications, and policy approvals. A Pod needing shared IPC only among containers *in the same Pod* does not necessarily require `hostIPC: true`.

### 9.8. `shareProcessNamespace: true`

Shares a process namespace among containers inside the same Pod per configuration; entirely distinct from host PID sharing. Process visibility and signals remain governed by Linux credentials/LSM, though process metadata exposure widens. Linters must check `shareProcessNamespace` and `hostPID` separately rather than merging them into one flag.

### 9.9. Namespace IDs at Runtime

On Linux, `/proc/<pid>/ns/{pid,net,ipc,mnt,user,...}` links show namespace identities; two processes sharing the same inode for a namespace type may share that view. Reading these paths **in an authorized sandbox** can aid validation, accounting for permissions, symlink details, versions, and host/guest boundaries. Never access `/proc` on a production node from a privileged Pod.

## 10. User Namespaces and Rootless: Container UID Differs from Host UID

### 10.1. Root Inside a Namespace Is Not Necessarily Host Root

User namespaces map container UID/GIDs to host UID/GID ranges. **Hypothetical** example:

```text
Container-visible UID:      0       10001
Host mapped UID:            100000  110001

Container UID 0 = root *inside user namespace*;
it is not automatically host UID 0.
```

This is an illustrative mapping, not output from any node. The mechanism has limits: user namespaces still share the host Linux kernel and do not replace a guest VM/kernel. Capability checks depend on the owning user namespace and resource context.

### 10.2. Docker Rootless vs. Docker `userns-remap`

- **Rootless mode:** Docker daemon and containers run without host root per runtime design/support; review storage/network/cgroup limitations and kernel/userns configs.
- **`userns-remap`:** Docker daemon typically remains rootful, while container UID/GIDs remap into host subuid/subgid ranges.
- **`USER`/`--user`:** Sets the application process identity; does not imply a rootless daemon or enabled user namespaces.
- **Kubernetes `runAsUser`:** Selects the user for the container process; does not automatically enable a user namespace.

All four are distinct controls with different goals. Never record `rootless=true` merely because a Dockerfile includes `USER`.

### 10.3. Kubernetes `hostUsers: false`

On Kubernetes versions/nodes/runtimes/kernels and storage implementations supporting Pod user namespaces, `spec.hostUsers: false` requests that the Pod not use the host user namespace per feature semantics. Support conditions and stability change across releases; verify server API, kubelet, CRI, userns mapping, volumes/idmapped mounts, and node support. Never apply it blindly across unverified clusters.

```yaml
# Feature-dependent sample, not a universally deployable manifest.
spec:
  hostUsers: false
  securityContext:
    runAsUser: 10001
    runAsNonRoot: true
```

If the API does not support the field or nodes lack userns support, a validator must return `NEEDS_REVIEW/UNSUPPORTED`, not silently skip it and pass.

### 10.4. Mount Permissions Under User Namespaces

When container UID 10001 maps to a different host UID, bind-mount/CSI filesystem permissions can mismatch unless the backend/mount supports mapping/idmapped mounts or matching ACLs. Fixing "app cannot write to PVC" must never mean enabling privileged/`hostUsers` or `chmod 777` on the host. Check:

- Container and host UID/GID mapping, if permitted by the platform.
- Volume ownership, `fsGroup`, and supplementary groups.
- CSI driver/backend support for idmapped mounts.
- Actual Pod `securityContext` and kubelet errors.
- Negative/positive file writes on a **test volume**, not production data.

### 10.5. Userns and Containment Effectiveness

Userns lowers certain risks from container root UID to the host, but does not prevent Kubernetes API misuse, ServiceAccount token theft, network egress, or authorized PVC reads. When the host kernel is vulnerable, userns is not a second kernel instance. Complete validation still requires RBAC, mounts, seccomp/LSM, and runtime evidence.

## 11. `RuntimeClass` and Sandboxed Containers Change the Observation Boundary

### 11.1. `RuntimeClass` Selects a Handler, Not a Certificate

In Kubernetes, `runtimeClassName` selects a runtime handler via CRI; if omitted, the platform default applies. Names like `sandbox` or `kata` **do not prove** the Pod actually runs inside a guest VM. Verify:

1. `RuntimeClass` resource `handler` and scheduling/overhead settings.
2. Node kubelet/CRI configured handler mappings.
3. Actual Pod placement/node pool and no-fallback policy.
4. Runtime/guest evidence supplied by the platform.
5. Compatibility of Linux UID/GID/caps/mounts/network with the sandbox.

### 11.2. Comparing Observation Surfaces

| Runtime Type | Primary Boundary | Additional Validation Needed |
|---|---|---|
| Shared-kernel OCI/`runc` | Host kernel namespaces/cgroups/caps/LSM | Host UID/caps/mount/namespace mapping |
| gVisor | Userspace-kernel mediation per implementation | Sandbox policy, syscall compatibility, actual handler |
| Kata/microVM | Guest kernel + VMM/hypervisor boundary | Guest users/mounts/caps, VMM/host interface, attestation if any |
| Dedicated VM/node | Reduced compute co-tenancy via placement | Node pool labels, admin/control-plane/IAM separation |
| Confidential workload | Data-in-use/TEE per platform | Attestation/trust anchors, key release, guest context |

If a host eBPF sensor cannot observe guest PID/`execve`, `NOT_OBSERVED_IN_SCOPE` is insufficient to declare the guest app safe. Use guest/runtime-specific telemetry or document the coverage gap.

### 11.3. Storage, Network, and Identity Remain Connectivity Paths

A VM sandbox does not stop a valid app from reading a mounted PVC or using Kubernetes SA/cloud IAM to call APIs; mounts, identities, and networks must still be validated normally. A "VM-based runtime" is *compute isolation*, not an automatic authorization boundary for all data.

### 11.4. No Silent Fallback

If policy mandates guest kernel isolation, a missing handler on nodes should result in failure/unschedulability per supported platform—**never** silently switching `runtimeClassName` back to default so the app runs. Automated checks must compare the actual runtime handler, Pod scheduling, and explicit exceptions. Node labels/tolerations are placement inputs, not host isolation proof.

## 12. Docker CLI and Kubernetes API: From Static Inventory to Runtime Evidence

### 12.1. Where `docker inspect` Helps—and Where It Is Risky

`docker inspect` reveals `Config.User`, `HostConfig.Privileged`, `CapAdd`/`CapDrop`, `SecurityOpt`, `ReadonlyRootfs`, mounts, namespace modes, and container state. However, raw inspect output can expose sensitive **environment variables, mount paths, and labels**. Query only required fields on containers you are authorized to manage.

```bash
# Sandbox Docker only; DO NOT add yourself to a rootful docker group for this lab.
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}} IpcMode={{.HostConfig.IpcMode}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' \
  LAB_CONTAINER_NAME
```

Docker group access to a rootful daemon can carry extensive host privileges. Never request adding users to that group, mounting `docker.sock` into containers, or running Docker `exec` in production.

### 12.2. Docker Bind Mounts and Volumes

```bash
# Metadata-only; path names can be sensitive and require authorization.
docker inspect --format '{{range .Mounts}}{{.Type}} {{.Destination}} RW={{.RW}}{{println}}{{end}}' LAB_CONTAINER_NAME
```

`.Mounts[].RW` reflects runtime mount metadata; verifying whether an app can actually write requires checking file permissions/LSM/backend and sandbox testing. Never infer from `RW=false` on one mount that the entire host filesystem is protected.

### 12.3. Scoped Kubernetes JSONPath Queries

```bash
# Only in owned/approved sandbox namespace.
kubectl auth can-i get pods -n security-lab
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\n"}'
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.hostPID}{"\t"}{.spec.hostIPC}{"\t"}{.spec.hostNetwork}{"\n"}'
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.seccompProfile.type}{"\n"}'
```

Empty output does not equal `false` in all contexts; check Kubernetes defaults and container-level overrides. Avoid bulk-dumping Pod YAML into logs when annotations and env/secret references may be sensitive.

### 12.4. Inspecting Every Container with JSONPath

```bash
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.runAsUser}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'

# Do not forget init containers/sidecars if present.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{.securityContext.runAsUser}{"\t"}{.securityContext.privileged}{"\n"}{end}'
```

When container-level `runAsUser` is empty, check Pod-level defaults rather than automatically flagging FAIL if policy allows inheritance. Ephemeral containers must be inventoried via `spec.ephemeralContainers`/audits; verify version support and subresource permissions.

### 12.5. Conditional Runtime Process Evidence

Commands like `cat /proc/self/status`, `readlink /proc/self/ns/*`, or `id -a` observe a process **when** run in a sandbox and the right process context. They must not be executed automatically on live clusters by a CI linter or via unauthorized `kubectl exec`. Instead, the platform owner can supply sanitized snapshots from trusted runtime sensors with Pod UID, node, container ID, and process start time.

### 12.6. Differences Between Docker and Kubernetes Metadata

| Field Domain | Docker | Kubernetes | Additional Checks |
|---|---|---|---|
| User | `Config.User` | `runAsUser/runAsGroup/runAsNonRoot` | OCI effective UID/GID |
| Privilege | `HostConfig.Privileged` | Container `privileged` | Cap sets/LSM |
| Rootfs | `ReadonlyRootfs` | `readOnlyRootFilesystem` | Volume overlays/RW mounts |
| Capabilities | `CapAdd/CapDrop` | `securityContext.capabilities` | `CapEff`/`CapBnd` |
| PID/IPC/net | `PidMode/IpcMode/NetworkMode` | `hostPID/hostIPC/hostNetwork` | Actual namespace IDs |
| User namespace | Docker daemon/userns settings | `hostUsers` when supported | Host/guest UID map and node |
| API identity | Docker daemon auth | SA/RBAC and cloud identity | Independent authorization/audit |
| Mounts | `.Mounts[]` | `volumes + volumeMounts` | CSI/backend ACLs and runtime mounts |

A tool inspecting one row must never automatically conclude other rows pass.

## 13. From YAML to Policy Engine: Selecting Testable Conditions

### 13.1. Starting with a Control Catalog

| ID | Control | Expectation for Standard Linux App | Validation Layer |
|---|---|---|---|
| USER-001 | UID | Explicit nonzero or verified non-root per policy | Image + rendered Pod + runtime |
| USER-002 | GID/groups | Least-privilege primary GID and supplementary groups | Pod/volume + runtime |
| PRIV-001 | Privileged | `false` | Pod/OCI |
| PRIV-002 | Escalation | `allowPrivilegeEscalation: false` | Pod/NoNewPrivs |
| PRIV-003 | Capabilities | Drop ALL, add none per strict profile | Pod + `CapEff`/`CapBnd` |
| PRIV-004 | Seccomp | `RuntimeDefault` / approved `Localhost` | Pod/CRI/kernel |
| PRIV-005 | AppArmor/SELinux | Approved/enforced profile if applicable | Pod/node/runtime |
| MOUNT-001 | Rootfs | Read-only for ordinary apps | Pod/OCI |
| MOUNT-002 | Host mounts | No `hostPath` / runtime sockets | Pod + runtime |
| MOUNT-003 | Writable paths | Allowed paths only + explicit owner | Pod/CSI/backend |
| MOUNT-004 | Secret and token | Only truly needed mounts; no unused SA exposure | Pod/ServiceAccount/audit |
| NS-001 | Host namespaces | `hostPID/hostIPC/hostNetwork` false | Pod + node runtime |
| NS-002 | Pod PID sharing | `shareProcessNamespace` per policy | Pod + runtime |
| NS-003 | User namespace | Host UID mapping or approved exception per platform | `hostUsers`/CRI/kernel |
| API-001 | ServiceAccount | Scoped to least privilege; avoid `default` if possible | SA/RBAC/audit |
| API-002 | Cloud IAM | Narrow trust/permissions | Provider IAM + audit |
| OPS-001 | Coverage | App/init/ephemeral/Pod-level all inspected | Linter/admission/runtime |
| OPS-002 | Exceptions | Owner/expiry/compensating controls | Policy registry |

A scanner reading only a Pod manifest can evaluate certain rows, and must never emit `PASS_RUNTIME`/`PASS_API_PERMISSIONS` when data is absent.

### 13.2. Every Rule Needs Clear Policy Semantics

Example `USER-001`:

```text
Applies if:
  spec.os.name is linux or omitted with verified Linux platform
  AND workload class is standard-application.

PASS if:
  effective (container > pod) runAsUser is an integer > 0
  AND runAsNonRoot is explicitly true (strict internal policy).

FAIL if:
  effective runAsUser == 0
  OR runAsNonRoot is explicitly false (strict internal policy).

NEEDS_REVIEW if:
  no resolvable numeric UID; image default not independently inspected,
  or OS/runtime support is uncertain.
```

This is a **chosen strict internal policy**. Kubernetes Pod Security Standards Restricted has its own exact rules (e.g., permitting non-root combinations matching its spec); do not conflate internal policy with Kubernetes standards. Linters need versioned policies and clear reasons.

### 13.3. Field Inheritance Rules

For Kubernetes fields supported at both Pod and container scopes:

```text
effective_value = container.securityContext[field]
                  if field is explicitly present at container scope
                  else pod.securityContext[field]
                  if Pod scope supports this field
                  else unknown/default per Kubernetes/runtime docs.
```

Do not apply inheritance logic to `privileged` or `readOnlyRootFilesystem` at Pod scope if the corresponding Kubernetes field is container-only. Never blindly generic-merge all YAML keys; each field has its own precedence and schema.

### 13.4. Classifying by OS and Workload Class

A CNI DaemonSet needing host networking/privileges will not satisfy a standard app profile. Do not grant it PASS by excluding it from scanning: create a `system-agent` class with a mandatory owner, node pool, allowed paths/caps, and auditing. Windows Pods require their own policies without Linux seccomp/capabilities.

### 13.5. Where Can Policies Be Authored?

- **CI static:** OPA/Conftest, Kyverno CLI, custom Python/Go linters, Trivy config/misconfiguration, `kube-linter`, Checkov per version.
- **Kubernetes admission:** Pod Security Admission, ValidatingAdmissionPolicy/CEL where platform-supported, Kyverno/Gatekeeper/webhooks per permissions.
- **Runtime drift:** Kubernetes watch/inventory, agent/eBPF/CRI evidence, file/namespace/identity telemetry, cloud IAM audits.
- **Storage/network backends:** CSI/CNI/cloud policy audits and independent validation.

You do not need every tool; pick mechanisms with strong support, predictability, coverage, and testability on your actual cluster.

### 13.6. Policy Anti-Patterns to Avoid

- Scanning only the first container `containers[0]`.
- Allowing `privileged: true` based on a developer-supplied exemption annotation.
- Assuming missing `runAsUser` means UID 10001 because the repo Dockerfile has `USER` without checking the final image.
- Treating `readOnlyRootFilesystem` as proof a PVC is non-writable.
- Treating an API Namespace as isolating the Linux kernel.
- Ignoring system DaemonSets with broad privileges instead of conducting risk reviews.
- Enabling production admission deny before running audit/warn and staging tests.

## 14. Scanning Source vs. Rendered Pods: Helm, Kustomize, Controllers

### 14.1. Why Source Scanning Alone Easily Fails

Suppose a chart has values:

```yaml
securityContext:
  runAsNonRoot: true
  readOnlyRootFilesystem: true
```

Yet the chart template might ignore the field or place it at the wrong level; an environment overlay might override `privileged`, `hostNetwork`, mounts, or the image digest. Scanners should inspect **final rendered manifests** and identify workload controllers.

### 14.2. Differing Pod Template Paths

| Resource Kind | Where Is the Pod Spec? |
|---|---|
| Pod | `spec` |
| Deployment | `spec.template.spec` |
| StatefulSet | `spec.template.spec` |
| DaemonSet | `spec.template.spec` |
| Job | `spec.template.spec` |
| CronJob | `spec.jobTemplate.spec.template.spec` |

A linter lacking CronJob path support must return `UNSUPPORTED_RESOURCE`/`NEEDS_REVIEW` or fail explicitly—never silently skip it.

### 14.3. Controller Create vs. Persisted Pod

Even when a Pod template passes CI policy:

- Mutating admission may inject a sidecar or volume.
- An external controller may create Pods directly.
- Users with RBAC may patch live resources.
- Ephemeral containers may be added via subresource.
- Defaulting may alter field values.
- Pods may have existed prior to enabling policy.

Therefore, admission checks on Pod CREATE/UPDATE/subresources and periodic drift scans must complement CI.

### 14.4. Source Integrity

Linter output should bind Git commit, chart version, rendered manifest digest, policy version, and target test environment. Recording "Helm values PASS" is insufficient; reviewers need evidence that exact manifest was applied/approved and the live Pod has the right owner.

### 14.5. Checking Static Schema Before Security Rules

A YAML placing a field at the wrong level (such as `spec.privileged`) may be rejected or silently dropped by the API server depending on client validation/version. Security linters must handle invalid/unknown fields, server-schema support, and template expansion; a field spelled right in the **wrong location** provides no protection.

### 14.6. Duplicate YAML Keys and Merges

If a manifest contains duplicate keys or Helm values merge unexpectedly, a parser may keep one value and drop another. Use parsers/validators with strict duplicate-key policies, strict schemas, and immutable build artifacts—never run regex matches on raw YAML to certify privileges.

## 15. Admission Enforcement: Pod Security Admission and Policy-as-Code

### 15.1. PSA Is a Baseline Layer, Not a Replacement for Custom Controls

Kubernetes Pod Security Standards define Privileged, Baseline, and Restricted levels. Pod Security Admission applies `enforce`, `warn`, and `audit` with version labels per namespace. Restricted addresses host namespaces, seccomp, capabilities, privilege escalation, non-root, and volume types; it **does not replace** full RBAC/cloud IAM, network policies, PVC backend ACLs, container runtime inspection, or signed image policies.

### 15.2. Sample Namespace Labels (For Analysis Only)

```yaml
# METADATA FRAGMENT — do not auto-apply in this lesson.
metadata:
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.XX
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

`v1.XX` is a placeholder for the platform owner to pin the actual Kubernetes version, not an immediate value. Labels can be modified by actors holding namespace update rights, so audit RBAC/namespace changes. A namespace with Restricted enabled does not prove pre-existing Pods were deleted or runtime state "auto-healed."

### 15.3. Warn/Audit Before Enforce

Sensible rollout workflow:

1. Inventory existing workloads, controllers, init/ephemeral containers, and system agents.
2. Run static lint + policy unit tests on rendered manifests.
3. Run `warn/audit` or dry-run in an authorized sandbox.
4. Analyze false positives, runtime compatibility, owners, and exceptions.
5. Enable `enforce` per canary namespace/node pool or risk tier.
6. Monitor admission denials, rollout failures, latency, and policy bypasses.
7. Maintain rollback/change approval without silently disabling enforcement when an app errors.

### 15.4. Admission Bypasses and Trust Boundaries

A privileged subject can manipulate namespace labels, exemptions, webhook configs, or policy objects. Govern RBAC for:

- Updating Namespace/PSA labels.
- Writing ValidatingAdmissionPolicy/Bindings where supported.
- Modifying webhook configurations or Kyverno/Gatekeeper policies/exceptions.
- Creating privileged workloads in exempted namespaces.
- Patching Pod `ephemeralcontainers` subresources.
- Modifying ServiceAccounts/RBAC.

"A policy exists" does not prove it covers every API path and every user.

### 15.5. Falco, Kyverno, and OPA Serve Distinct Roles

OPA/Gatekeeper/Kyverno/ValidatingAdmissionPolicy inspect/enforce API objects at admission or in background reports per capability; Falco/Tetragon and runtime sensors capture live execution behavior. They may share policy concepts, yet an admission "non-root" check is never proof of runtime `CapEff`.

### 15.6. Example Admission Decision (Fixture)

```json
{
  "phase": "ADMISSION_SANDBOX",
  "policy_id": "PRIV-001",
  "resource": "Pod",
  "namespace": "security-lab",
  "container": "bad-debug",
  "observed": {"privileged": true},
  "expected": {"privileged": false},
  "decision": "DENY",
  "audit_id": "synthetic-admission-001",
  "persisted": false
}
```

Never read this synthetic `DENY` decision as evidence that a live cluster blocked anything. A real sandbox server-side test result or admission audit is required for `PASS_ADMISSION`.

## 16. Negative Tests: Verifying Denials Without Dangerous Operations

### 16.1. Falsifiable Verification

A policy is trustworthy only when:

- Valid manifests are permitted within scope.
- Invalid manifests are flagged FAIL or denied on dry-run.
- Inheritance, missing fields, and wrong-level placements are handled explicitly.
- Init/ephemeral/sidecar containers cannot bypass rules.
- Exceptions enforce exact owner, scope, and expiry.
- Policy versions and result phases are reproducible.

None of this requires exploiting host escapes or running real privileged Pods.

### 16.2. Intentionally Invalid Fixtures

```yaml
# SYNTHETIC TEST CASES — do not apply to a live cluster.
cases:
  - id: root-user
    podSecurityContext: {runAsUser: 0}
    expected: FAIL
  - id: privileged-init
    initContainerSecurityContext: {privileged: true}
    expected: FAIL
  - id: extra-cap
    containerSecurityContext:
      capabilities: {drop: ["ALL"], add: ["SYS_ADMIN"]}
    expected: FAIL
  - id: host-pid
    podSpec: {hostPID: true}
    expected: FAIL
  - id: host-path
    volumes: [{name: host, hostPath: {path: /var/run}}]
    expected: FAIL
  - id: unknown-image-user
    podSecurityContext: {}
    expected: NEEDS_REVIEW
  - id: approved-nonroot
    podSecurityContext: {runAsUser: 10001, runAsNonRoot: true}
    expected: PASS_USER_RULE_ONLY
```

These fixtures are **not complete Kubernetes Pod resources** and must not be run with `kubectl apply`. They unit-test individual linter checks; the last case does not mean the full workload satisfies every control.

### 16.3. Verifying "Denied" Events Without Misattributing Causes

If a sandbox uses user 10001 and fails to read a synthetic mode-0600 file owned by another user, that is evidence of effective access denial in the fixture. You cannot yet conclude that `seccomp`, `readOnlyRootFilesystem`, or a user namespace specifically caused the denial, as DAC/ACL/LSM all interact.

### 16.4. Fail-Open vs. Fail-Closed

An unavailable policy engine or admission webhook timeout behaves according to `failurePolicy`/bindings/version. For mandatory controls, decide fail-closed behavior per operational capacity and runbook; monitor rollout failures and exceptions. Never auto-bypass policies during enforcement outages without audit trails.

### 16.5. Proper Denial Evidence

A server dry-run response showing an error/deny + policy ID/field path proves admission processed the request per that source without creating a Pod or running a process—a major **advantage** of dry-run in security testing. Never turn negative tests into production activity.

## 17. Runtime Attestation: Verifying Actual Processes, Mounts, and Namespaces

### 17.1. When Static PASS Is Still Insufficient

A manifest with non-root, drop ALL, and `hostNetwork: false` may pass CI, yet node kubelet/runtime versions, userns, CSI drivers, admission mutations, and host permissions can cause actual runtime state to diverge. Runtime verification does not require writing a custom privileged agent; sanitized evidence can come from existing approved platform telemetry.

### 17.2. Reading Process Identity in Context

```text
Evidence label:
  node_uid, node_boot_id, pod_uid, container_id,
  host_pid, process_start_time_ns, pidns_inode,
  uid_real, uid_effective, gid_real, gid_effective,
  supplementary_groups, CapEff, CapBnd, NoNewPrivs,
  Seccomp, LSM_profile_if_supported.
```

A `/proc/self/status` snapshot from a debug shell reflects the **debug shell**, not the original PID 1. Without evidence from the target process, record `process_scope=sampled` / `NEEDS_REVIEW`.

### 17.3. Mount Evidence at Runtime

`/proc/<pid>/mountinfo` (when authorized) exposes mount IDs, roots, mount points, propagation, filesystem/source/options; interpretation must account for the container mount namespace and overlay/bind/CSI layers. A runtime monitor can compare expected allowlisted mount destinations against effective mounts.

Never dump raw `mountinfo` from all nodes into unrestricted tenant dashboards: host paths, storage topology, and mount options can be sensitive. Normalize into `volume type + destination + RO/RW + pod UID + source confidence`.

### 17.4. Namespace Evidence at Runtime

Namespace symlink identities or runtime metadata identify which PID/net/IPC/user namespaces a process uses. However:

- IDs/paths change after reboots and container restarts.
- A Pod's PID namespace is not a Kubernetes Namespace.
- `shareProcessNamespace` alters sharing **within the Pod**, not `hostPID`.
- VM guest processes have their own namespace IDs inside the guest kernel.
- Shared user namespace mappings do not by themselves establish effective host permissions.

Never compare namespace inodes across two different hosts/boots and assume identical numbers mean the same boundary.

### 17.5. `RuntimeClass`/Sandbox Attestation Requires a Trusted Source

Pod `runtimeClassName: sandbox` or `kata` is a request; the node CRI handler/guest evidence reveals the actual sandbox mode. If guest-kernel isolation is required, static configuration achieves only `PASS_CONFIG`; missing CRI mappings or VM evidence leave it at `NEEDS_REVIEW` or BLOCK per criticality.

### 17.6. Evaluating Event Coverage

If a runtime sensor lacks support for userns or guest file access, zero events do not prove zero activity. Record hook class, kernel version, CRI handler, sensor health, event drops, sampling, timestamp precision, and confidence. Any report claiming "100% containers validated" must define its denominator (app/init/ephemeral/static Pods/short-lived jobs/Windows).

### 17.7. Do Not Measure via Production Shell Exec

`kubectl exec`/`docker exec` spawns a new process, alters the forensic timeline, and may violate security policy. Runtime proof should come from existing telemetry, controlled sandbox canaries, or data gathered by the platform team under an approved SOP—never turn a tutorial into justification for host privileges.

## 18. Drift Detection: From Approved Baseline to Running State

### 18.1. Why Pods Diverge After CI

A Git revision may deploy via automation, yet the persisted Pod changes due to mutating admission, mutable image tags, manual patches, ephemeral container injections, controller reconciliation, or policy exemptions. Node runtime updates can also shift default seccomp/capability sets. **Drift** is any gap between the approved expected state and actual API/runtime state.

### 18.2. Forms of Drift

| Form | Example | Source |
|---|---|---|
| Manifest drift | Deployment adds `hostNetwork: true` | GitOps diff, Kubernetes audit |
| Pod admission drift | Sidecar injection adds a new mount | Persisted Pod vs. rendered template |
| Identity drift | ServiceAccount gets broader RoleBinding | RBAC change audit / policy inventory |
| Storage drift | PVC mounted RW in another container | Pod `volumeMounts` + CSI/actual mounts |
| Runtime drift | Pod scheduled onto node lacking security agent | Scheduling, runtime telemetry |
| Image drift | Mutable tag resolves to a different digest | Registry/runtime `imageID` |
| Namespace drift | `hostPID` enabled or Pod `shareProcessNamespace` | Pod API audit/runtime |
| Policy drift | PSA namespace label or exemption altered | Namespace/RBAC/admission audit |

### 18.3. Drift Scanning Must Not Mutate Apps

A periodic scanner can use Kubernetes `list/watch` resource metadata with minimal permissions granted by the platform owner and controlled retention. However, audit traffic carries volume and privacy implications, and cluster-wide list access is a sensitive permission. Labs read only assigned namespaces; do not deploy `cluster-admin` watchers.

### 18.4. Historical State Requires Time Bounds

A Pod currently showing `hostNetwork: false` does not prove a Pod deleted yesterday did not run with `hostNetwork: true`. Use Pod UIDs, creation timestamps, controller revisions, API audits, and retained inventories. A ServiceAccount RoleBinding revoked today may still have been active during an incident. `PASS_CURRENT_CONFIG` differs from `PASS_HISTORICAL_SCOPE`.

### 18.5. Comparing Expected Rootfs vs. Mounts

If the app baseline permits only `/tmp` writable yet the actual mount list shows an RW PVC at `/app/bin`, raise a drift finding even when `readOnlyRootFilesystem: true`. If the backend volume has additional writers, investigate data authorization separately rather than assuming the app modified binaries.

### 18.6. Drift and Exception Lifecycle

An exception for a CSI agent on a node pool can linger after the agent changes images or no longer needs `hostPath`. Track exception scope, approver, expiration, exact image digest, allowed paths, runtime class, RBAC, and change ticket. Expired exceptions require re-review—never auto-renew.

## 19. Privacy, Evidence Provenance, and Validator Governance

### 19.1. Validators Can Collect Highly Sensitive Data

Outputs such as `docker inspect`, `kubectl get pod -o yaml`, `/proc/<pid>/environ`, or raw audit records can expose secrets, host paths, infrastructure IDs, user IDs, tenant details, and cloud identity names. Scanners must therefore:

1. Collect allowlisted fields only.
2. Redact/omit environments and `Secret.data`.
3. Scope Kubernetes requests via RBAC.
4. Never log raw error payloads containing embedded secrets.
5. Encrypt storage/transport and audit viewer access.
6. Retain reports per data classification and expiry.

A "security dashboard" leaking every mounted credential does not improve security.

### 19.2. Evidence Requires Clear Provenance

```json
{
  "report_version": "1",
  "policy_id": "MOUNT-002",
  "policy_version": "2026-lab-v1",
  "resource": "Pod/security-lab/app-a",
  "resource_uid": "synthetic-pod-uid-001",
  "phase": "PERSISTED_API",
  "observed_at": "2026-12-14T09:00:00Z",
  "source": "read-only-kubernetes-api",
  "field": "spec.volumes",
  "observed": "one emptyDir, no hostPath",
  "verdict": "PASS_FOR_STATIC_HOSTPATH_RULE",
  "runtime_mounts_verified": false,
  "evidence_ref": "restricted-sanitized-report-001"
}
```

Never let `PASS_FOR_STATIC_HOSTPATH_RULE` stand in for an entire report; it checks one Pod spec at one point in time, not host paths mounted elsewhere at runtime or on other Pods.

### 19.3. Separating Read Access for Logs and Exceptions

Segregate roles for:

- Application developers reading findings for their own workloads.
- Platform/security owners viewing cross-namespace health aggregates and exception records.
- Incident responders accessing restricted raw evidence under approval.
- CI bots running static lint without `cluster-admin`.
- Admission controllers holding minimal API integration rights with protected signing/identities.

Never allow developers to modify validator policies, exclude namespaces, or self-approve exceptions on mandatory controls.

### 19.4. When Node Trust Is Suspected Compromised

Host-local runtime evidence may have been tampered with or erased. Rely on independent Kubernetes API audits, cloud/node integrity checks, remote CNI collectors, and signed build evidence. Flag evidence quality and never interpret missing events as a security PASS.

### 19.5. Tamper Resistance and Rollback

Protected Git revisions, policy signatures, update audit logs, versioned rule registries, immutable report archives where appropriate, and rollback plans prevent actors from disabling scans to bypass pipelines. Still, a signed report proves the file was protected after signing—it **does not prove the originally collected input data was complete or truthful**.

## 20. Integrating CI/CD, Admission, and Release Decisions

### 20.1. Recommended Workflow

```mermaid
flowchart LR
  G["Git: Dockerfile + manifests + policy"]
  R["Render + schema validation"]
  S["Static user/cap/mount/ns/RBAC checks"]
  F{"FAIL mandatory?"}
  H["Block promotion + actionable findings"]
  P["Signed/pinned artifact"]
  A["Admission warn/audit/enforce"]
  V["Read-only runtime drift/attestation"]
  I["Evidence-based release/incident decision"]
  G --> R --> S --> F
  F -->|"Yes"| H
  F -->|"No, review complete"| P --> A --> V --> I
```

### 20.2. "Fail" Should Be an Actionable Event

A solid finding reports:

```text
FAIL PRIV-003
workload: Deployment/orders-api (app container)
field: spec.template.spec.containers[app].securityContext.capabilities.add
observed: ["SYS_ADMIN"]
expected: [] for standard application
evidence: rendered-manifest digest + policy version
remediation: remove capability or request scoped review
runtime_verified: NOT_TESTED
```

Never print env/secret values, and never declare "exploit confirmed" from a configuration field alone.

### 20.3. Recommended Gates

| Gate | Requirement | Verified By |
|---|---|---|
| **PASS_SCHEMA** | Manifests parse and validate against target API version | CI/platform |
| **PASS_CONFIG** | Rendered manifest has zero mandatory FAILs; exceptions approved | CI/security |
| **PASS_ADMISSION** | Positive/negative dry-runs enforce for right policy/version/scope | Platform |
| **PASS_RUNTIME** | Effective process/mount/ns/CRI state backed by trusted evidence | Runtime/platform owner |
| **PASS_API_IDENTITY** | ServiceAccount/RBAC/cloud grants follow least privilege | IAM/security |
| **PASS_DATA_ACCESS** | PVC/Secret/volume backend authorization meets policy | Storage/data owner |
| **PASS_OPERATIONAL** | Drift, sensor health, retention, SLO, rollback, and exception expiry healthy | Platform/SOC |

Organizations may require all gates before high-risk releases; if proceeding without runtime evidence, issue time-bound conditional approval with compensating controls rather than relabeling `NOT_TESTED` as PASS.

### 20.4. Standard Exception Record

```yaml
# DOCUMENTATION FIXTURE — not a Kubernetes exception CRD.
exception_id: SECVAL-LAB-001
policy_id: MOUNT-002
workload: csi-node-agent
namespace: kube-system
node_pool: storage-nodes
allowed_host_paths:
  - "/var/lib/kubelet/plugins"
image_digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
reason: CSI integration requires a narrowly scoped host mount
approver: platform-security
owner: storage-platform
compensating_controls:
  - dedicated-node-pool
  - read-only-where-compatible
  - signed-agent-image
  - runtime-audit
expires_at: "2027-01-31T00:00:00Z"
status: NEEDS_REVIEW
```

Never apply this fixture directly; exceptions must be enforced by the real policy engine and never self-issued by a namespace owner when mandatory controls protect the host.

### 20.5. Canary Rollouts and Failure Modes

A deny policy can block critical system Pods if CNI/CSI dependencies are overlooked. Before enforcing, run synthetic unit tests, sandbox server dry-runs, canary namespaces/node pools, change approvals, admission latency/denial metrics, and rollback plans. Still, rollback should mean scoped exceptions and remediation—not "deleting all validation" because one workload is incompatible.

### 20.6. Policy SLOs

Track the percentage of scanned Pods (including init/ephemeral), missing-field counts, parser/schema failures, baseline drift, admission denials, expiring exceptions, runtime coverage/guest blind spots, CI scan duration, and false-positive triage. A dashboard showing 100% PASS when the scanner inspects only the first Deployment container is unreliable.

### 20.7. Certifying Workloads by Evidence, Not Dashboard Tiles

```yaml
# EXAMPLE result document — deliberately NOT a passing result.
workload: orders-api
checks:
  static_user: PASS
  static_caps: PASS
  static_mounts: PASS
  static_namespaces: PASS
  kubernetes_api_identity: NEEDS_REVIEW
  runtime_process_identity: NOT_TESTED
  runtime_mounts: NOT_TESTED
  runtime_namespace_proof: NOT_TESTED
  negative_admission_tests: NOT_TESTED
decision: CONDITIONAL_HOLD
owner: platform-security
```

This document illustrates a policy run, not certification that a live cluster passed.

## 21. Lab A — Validating the User, Privilege, Mount, and Namespace Matrix (Offline)

### 21.1. Prerequisites

Lab A is entirely **on paper/Markdown**, requiring no cluster, shell, Docker, or external packages. The goal is distinguishing the presence of a field from genuine *effective assurance*.

### 21.2. Assumptions

A standard web app in namespace `orders-prod`:

- Image `registry.example.invalid/orders@sha256:PLACEHOLDER` (illustrative digest, not pullable).
- Pod `securityContext` sets UID 10001, `runAsNonRoot: true`, GID 10001.
- App container drops ALL caps, `privileged: false`, `allowPrivilegeEscalation: false`, RO rootfs.
- Volume `scratch` is RW `emptyDir` at `/tmp`.
- Volume `config` is a ConfigMap mounted `readOnly` at `/app/config`.
- No `hostPID`/`hostIPC`/`hostNetwork`/`shareProcessNamespace`.
- Pod `automountServiceAccountToken: false`; SA permissions need independent review.
- No actual process/CSI/namespace evidence from nodes.

### 21.3. Step A1 — Map Each Control

| Check | Fixture Observation | Classification |
|---|---|---|
| USER-001 (UID) | Explicit 10001 and `runAsNonRoot: true` | `PASS_CONFIG` |
| USER-002 (GID) | `runAsGroup: 10001`, supplementary groups unknown | PASS primary GID; `NEEDS_REVIEW` group membership |
| PRIV-001/002 | `privileged: false`, `allowPrivilegeEscalation: false` | `PASS_CONFIG` |
| PRIV-003 | Drop ALL, no adds | `PASS_CONFIG` |
| PRIV-004 | Seccomp field absent in fixture | `NEEDS_REVIEW` |
| MOUNT-001 | RO rootfs | `PASS_CONFIG` |
| MOUNT-003 | RW `/tmp` allowed; config RO | `PASS_CONFIG` for listed paths |
| MOUNT-002 | No `hostPath` in synthetic volume list | `PASS_CONFIG` within fixture |
| NS-001/002 | `host*` and `shareProcessNamespace` false | `PASS_CONFIG` |
| API-001 | SA grants not yet audited | `NEEDS_REVIEW` |
| RUNTIME-ALL | No actual process/mount/ns evidence | `NOT_TESTED` |

**Never collapse** `PASS_CONFIG` items into a full PASS; seccomp, groups, RBAC, and runtime remain unverified.

### 21.4. Step A2 — Counterexamples

Modify one detail at a time (on paper only):

1. App sets `runAsUser: 0` at container level → must FAIL despite Pod-level UID 10001.
2. Init container sets `privileged: true` → FAIL even though app container is compliant.
3. App sets `capabilities.add: ["SYS_ADMIN"]` → FAIL under strict profile despite dropping ALL.
4. `hostPID: true` → FAIL, regardless of userns.
5. `hostPath` volume RW to `/var/run` → FAIL.
6. `readOnlyRootFilesystem: true` yet `/app/bin` mounts an RW PVC → FAIL writable-path policy.
7. `automountServiceAccountToken: false` yet projected SA token manually mounted → cannot PASS API-token control.
8. `runtimeClassName: sandbox` without handler/guest evidence → `NEEDS_REVIEW` runtime isolation.

### 21.5. Step A3 — Evidence to Request from the Right Owners

- Platform: persisted Pod UID, actual container runtime/CRI handler, node/Pod OS.
- Runtime owner: effective process UID/GID/caps/no-new-privs, trusted mount/namespace evidence.
- Storage owner: actual PVC/CSI ACLs, RW/RO mounts, file modes (without reading contents).
- IAM owner: SA/RBAC/cloud grants and audit metadata.
- Security: admission policy version, exceptions/expiry, negative test outcomes.

### 21.6. Discussion Questions

1. If `runAsNonRoot` is true without `runAsUser`, what conclusion is valid?
2. If the image `USER` is a string name, who can verify the final numeric UID?
3. If a Pod has `hostNetwork: false` with no egress NetworkPolicy, what can be concluded about network isolation?
4. If a `ConfigMap` is read-only yet a backend author updates it, can the app still see new config per semantics?
5. Why should you not test `CAP_SYS_ADMIN` by spinning up a privileged helper?
6. How can a file mode/ACL fixture Pod test permissions, and why must it never target a production PVC?

### 21.7. Passing Criteria

Submissions must include **expected, observed, phase, verdict, and evidence gap** for each control. Every negative case is accurately marked FAIL/NEEDS_REVIEW. Never conclude "the container cannot escape the host" solely from passing a static profile.

## 22. Lab B — Python Standard Library Linter on In-Memory Fixtures

### 22.1. Objective and Safety

This script is a **static model** validating a Pod-spec-like structure (Python dictionary). It **does not read files, write files, open networks, run shells, read kubeconfigs, or call the Kubernetes API, Docker, or cloud IAM**; all inputs live in memory. The author did not execute Python during this task. Learners may copy it into a sandbox file they own and run it if permitted.

The model intentionally enforces a *strict internal policy for standard Linux apps*, without claiming to replicate full Kubernetes Pod Security Standards or OCI/kubelet defaulting. It checks:

- UID, `runAsNonRoot`, `privileged`, `allowPrivilegeEscalation`, drop/add caps, rootfs, seccomp.
- `hostPID`/`hostIPC`/`hostNetwork`/`shareProcessNamespace` flags.
- `hostPath` and projected SA tokens that could create exposure.
- Writable mount path allowlist and volume references.
- **All** app/init/ephemeral containers, plus Pod `securityContext` inheritance.
- Missing fields → `NEEDS_REVIEW`, never auto-PASS.

### 22.2. Complete Script

```python
#!/usr/bin/env python3
"""Offline Pod-like security policy exercise. Uses in-memory fixtures only."""

from copy import deepcopy

HOST_FLAGS = ("hostPID", "hostIPC", "hostNetwork", "shareProcessNamespace")
CONTAINER_TYPES = ("containers", "initContainers", "ephemeralContainers")
ALLOWED_RW = {"/tmp"}


def effective(container, pod_context, field):
    """Resolve only fields known to exist at Pod + container scope."""
    child = container.get("securityContext", {})
    if field in child:
        return child[field]
    return pod_context.get(field)


def report(pod):
    """Return tuples (rule_id, subject, verdict, explanation)."""
    spec = pod["spec"]
    pod_context = spec.get("securityContext", {})
    result = []

    def add(rule, subject, verdict, reason):
        result.append((rule, subject, verdict, reason))

    if spec.get("os", {}).get("name", "linux") == "windows":
        add("OS-001", "pod", "NEEDS_REVIEW",
            "Windows Pod requires separate OS policy; Linux rules not tested")
        return result

    for flag in HOST_FLAGS:
        value = spec.get(flag)
        verdict = "FAIL" if value is True else (
            "PASS" if value is False else "NEEDS_REVIEW")
        add("NS-001", "pod", verdict, flag + "=" + str(value))

    automount = spec.get("automountServiceAccountToken")
    add("API-001", "pod",
        "PASS" if automount is False else (
            "FAIL" if automount is True else "NEEDS_REVIEW"),
        "automountServiceAccountToken=" + str(automount))

    volumes = {v.get("name"): v for v in spec.get("volumes", [])}
    for name, volume in volumes.items():
        if "hostPath" in volume:
            add("MOUNT-002", str(name), "FAIL", "hostPath in volumes")
        if any("serviceAccountToken" in source
               for source in volume.get("projected", {}).get("sources", [])):
            add("API-002", str(name), "FAIL", "projected SA token mounted")

    for kind in CONTAINER_TYPES:
        for container in spec.get(kind, []):
            name = kind + "/" + container.get("name", "UNNAMED")
            context = container.get("securityContext", {})
            uid = effective(container, pod_context, "runAsUser")
            nonroot = effective(container, pod_context, "runAsNonRoot")

            add("USER-001", name,
                "FAIL" if uid == 0 or nonroot is False else (
                    "PASS" if isinstance(uid, int) and uid > 0
                    and nonroot is True else "NEEDS_REVIEW"),
                "uid=" + str(uid) + " nonroot=" + str(nonroot))

            for flag in ("privileged", "allowPrivilegeEscalation"):
                value = context.get(flag)
                # This strict exercise requires explicitly false values.
                verdict = "PASS" if value is False else (
                    "FAIL" if value is True else "NEEDS_REVIEW")
                add("PRIV-001", name, verdict, flag + "=" + str(value))

            caps = context.get("capabilities")
            if caps is None:
                add("PRIV-003", name, "NEEDS_REVIEW",
                    "capabilities not explicitly defined")
            else:
                drops = set(caps.get("drop", []))
                added = set(caps.get("add", []))
                verdict = "PASS" if "ALL" in drops and not added else "FAIL"
                add("PRIV-003", name, verdict,
                    "drop_all=" + str("ALL" in drops)
                    + " add=" + str(sorted(added)))

            ro_root = context.get("readOnlyRootFilesystem")
            add("MOUNT-001", name,
                "PASS" if ro_root is True else (
                    "FAIL" if ro_root is False else "NEEDS_REVIEW"),
                "readOnlyRootFilesystem=" + str(ro_root))

            profile = effective(container, pod_context, "seccompProfile")
            ptype = profile.get("type") if isinstance(profile, dict) else None
            add("PRIV-004", name,
                "PASS" if ptype == "RuntimeDefault" else (
                    "FAIL" if ptype == "Unconfined" else "NEEDS_REVIEW"),
                "seccomp.type=" + str(ptype))

            for mount in container.get("volumeMounts", []):
                path = mount.get("mountPath")
                volume = mount.get("name")
                if volume not in volumes:
                    add("MOUNT-003", name, "FAIL",
                        "unknown volume reference: " + str(volume))
                    continue
                # Missing readOnly defaults to writable in this exercise.
                writable = mount.get("readOnly") is not True
                verdict = "FAIL" if writable and path not in ALLOWED_RW \
                    else "PASS"
                add("MOUNT-003", name, verdict,
                    str(path) + " writable=" + str(writable))
    return result


GOOD = {
    "spec": {
        "os": {"name": "linux"},
        "securityContext": {
            "runAsUser": 10001,
            "runAsNonRoot": True,
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "hostPID": False,
        "hostIPC": False,
        "hostNetwork": False,
        "shareProcessNamespace": False,
        "automountServiceAccountToken": False,
        "volumes": [{"name": "scratch", "emptyDir": {}}],
        "containers": [{
            "name": "app",
            "securityContext": {
                "privileged": False,
                "allowPrivilegeEscalation": False,
                "capabilities": {"drop": ["ALL"], "add": []},
                "readOnlyRootFilesystem": True,
            },
            "volumeMounts": [
                {"name": "scratch", "mountPath": "/tmp", "readOnly": False}
            ],
        }],
        "initContainers": [],
        "ephemeralContainers": [],
    }
}


def has_failure(rows, rule=None):
    return any(verdict == "FAIL" and (rule is None or rid == rule)
               for rid, _, verdict, _ in rows)


good = report(GOOD)
assert good and all(v == "PASS" for _, _, v, _ in good)

root = deepcopy(GOOD)
root["spec"]["containers"][0]["securityContext"]["runAsUser"] = 0
assert has_failure(report(root), "USER-001")

privileged_init = deepcopy(GOOD)
privileged_init["spec"]["initContainers"] = [{
    "name": "installer",
    "securityContext": {
        "privileged": True,
        "allowPrivilegeEscalation": False,
        "capabilities": {"drop": ["ALL"], "add": []},
        "readOnlyRootFilesystem": True,
    },
}]
assert has_failure(report(privileged_init), "PRIV-001")

hostpath = deepcopy(GOOD)
hostpath["spec"]["volumes"].append({
    "name": "hostdata", "hostPath": {"path": "/var/run"}
})
assert has_failure(report(hostpath), "MOUNT-002")

bad_mount = deepcopy(GOOD)
bad_mount["spec"]["containers"][0]["volumeMounts"][0]["mountPath"] = "/app/bin"
assert has_failure(report(bad_mount), "MOUNT-003")

hostpid = deepcopy(GOOD)
hostpid["spec"]["hostPID"] = True
assert has_failure(report(hostpid), "NS-001")

capadd = deepcopy(GOOD)
capadd["spec"]["containers"][0]["securityContext"]["capabilities"]["add"] = [
    "SYS_ADMIN"
]
assert has_failure(report(capadd), "PRIV-003")

unknown_uid = deepcopy(GOOD)
del unknown_uid["spec"]["securityContext"]["runAsUser"]
rows = report(unknown_uid)
assert any(rid == "USER-001" and v == "NEEDS_REVIEW"
           for rid, _, v, _ in rows)

manual_token = deepcopy(GOOD)
manual_token["spec"]["volumes"].append({
    "name": "projected-token",
    "projected": {"sources": [{"serviceAccountToken": {
        "path": "token", "audience": "lab.example.invalid"
    }}]},
})
manual_token["spec"]["containers"][0]["volumeMounts"].append({
    "name": "projected-token",
    "mountPath": "/var/run/secrets/manual",
    "readOnly": True,
})
assert has_failure(report(manual_token), "API-002")

print("GOOD checks:", len(good))
print("Negative cases:", 8)
print("LAB PASS")
```

### 22.3. Expected Output and Meaning

```text
GOOD checks: 12
Negative cases: 8
LAB PASS
```

This is **expected** output; the author did not run the script live. The count 12 comes from 4 host flags + 1 SA automount + 1 USER + 2 privilege flags + 1 capability + 1 rootfs + 1 seccomp + 1 mount; negative cases test root, privileged init, `hostPath`, wrong RW mount, `hostPID`, `SYS_ADMIN` capability, unknown UID, and manual token.

### 22.4. Intentional Limitations

1. Dictionary fixtures are not full schema-valid Kubernetes manifests.
2. The script does not parse YAML, render Helm/Kustomize, or connect to Kubernetes.
3. It requires explicit booleans, whereas Kubernetes defaults and PSA follow different rules; this is an *internal strict training policy*.
4. It does not inspect image `USER`, runtime `CapEff`, POSIX ACLs, CSI/backend permissions, cloud IAM, or actual namespace inodes.
5. It ignores container-level `runAsGroup`, `fsGroup`, or `supplementalGroups` (left for learners to extend).
6. Missing `spec.os` is assumed Linux in the fixture; production must verify node OS/runtime.
7. It does not resolve numeric UIDs of ephemeral containers at final runtime; it inspects only declared specs.
8. `MOUNT-003` matches exact path strings only and does not detect mount path overlap/traversal/`subPath` semantics.
9. The linter does not cover `RuntimeClass` handler/guest kernel evidence.
10. PASS indicates **`PASS_CONFIG` only** on the fixture, with no admission/runtime/security proof.

### 22.5. Suggested Extensions (On Paper or Offline)

- Add a Pod with `initContainers` having a `hostPath` mount.
- Add an ephemeral container missing `securityContext` → `NEEDS_REVIEW`.
- Add a default-root image with `runAsNonRoot: true` and no `runAsUser` → `NEEDS_REVIEW` rather than `PASS`.
- Add a Windows Pod → return OS `NEEDS_REVIEW` instead of applying Linux checks.
- Add container override `runAsUser: 10002` → `PASS` when `runAsNonRoot` is true.
- Add a `readOnly` volume mount at `/app/config` → `PASS` mount mode, while still checking data exposure.
- Add `hostUsers: false` where platform lacks support → dependency/`NEEDS_REVIEW`, do not auto-pass.
- Add `supplementalGroupsPolicy` strict rule per target Kubernetes version.
- Emit reports containing policy version, evidence source, and per-check owner.

### 22.6. Never Use This Script as a Real Admission Controller

The script exists solely to teach the logic. A production tool needs full schema validation, Kubernetes version support, YAML duplicate-key rules, dry-run/admission tests, audit/evidence handling, proper workload path traversal, type validation, exception governance, and performance budgets.

## 23. Lab C — Scoped Read-Only Docker and Kubernetes Inventory

### 23.1. Safety Conditions

Lab C is **optional** if the learner already has a Docker sandbox or Kubernetes namespace `security-lab` approved by the platform owner. It requires no new containers, privileged daemon, root shell, or collector installation. Without access, learners may analyze the sample outputs below as fixtures.

Commands retrieve **selected metadata only**, without dumping env, `Secret.data`, or file contents. Membership in the `docker` group on a rootful daemon carries high host-level privilege; **never request adding your account to the `docker` group** just to complete a lab.

### 23.2. Step C1 — Inspecting an Owned Docker Container

```bash
# Only inside a Docker sandbox under the learner's authorized scope.
docker inspect --format \
  'Name={{.Name}} User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  'PID={{.HostConfig.PidMode}} NET={{.HostConfig.NetworkMode}} IPC={{.HostConfig.IpcMode}}' \
  LAB_CONTAINER_NAME

docker inspect --format \
  '{{range .Mounts}}{{.Type}} {{.Destination}} RW={{.RW}}{{println}}{{end}}' \
  LAB_CONTAINER_NAME
```

Docker `User` metadata can be a string/default, and cap lists may express configurations differing from effective process capability sets. `NetworkMode` like `bridge` does not prove egress denial; `Mounts[].RW=false` does not prove another Pod cannot write to the backend volume.

### 23.3. Step C2 — Building the Result Table

| Docker Field | Synthetic Value | Verdict |
|---|---|---|
| `Config.User` | `10001:10001` | `PASS_CONFIG` user identity |
| `HostConfig.Privileged` | `false` | `PASS_CONFIG` |
| `HostConfig.CapDrop` | `["ALL"]` | `PASS_CONFIG` if no unexpected `CapAdd` |
| `HostConfig.ReadonlyRootfs` | `true` | `PASS_CONFIG` rootfs |
| `.Mounts` | one RW volume at `/tmp` | Requires path/volume owner review |
| `PidMode/NetworkMode/IpcMode` | default isolated modes | Confirm runtime/host mapping and actual namespace context |

If you did not run Docker, record **SYNTHETIC** and never mark `PASS_RUNTIME`.

### 23.4. Step C3 — Confirming Kubernetes Permissions

```bash
kubectl auth can-i get pods -n security-lab
kubectl auth can-i get events -n security-lab
kubectl auth can-i get deployments -n security-lab
```

If `no` or `Forbidden`, stop querying and use fixtures; never borrow an admin kubeconfig or add `--as` to impersonate.

### 23.5. Step C4 — Pod `securityContext`/Namespace Metadata

```bash
# User/namespace flags of an existing lab Pod.
kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.nodeName}{"\t"}{.spec.hostPID}{"\t"}{.spec.hostIPC}{"\t"}{.spec.hostNetwork}{"\n"}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\t"}{.spec.securityContext.runAsGroup}{"\t"}{.spec.securityContext.runAsNonRoot}{"\n"}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.containers[*]}{.name}{"\t"}{.securityContext.privileged}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'

kubectl get pod POD_NAME -n security-lab \
  -o jsonpath='{range .spec.initContainers[*]}{.name}{"\t"}{.securityContext.privileged}{"\n"}{end}'
```

Omitted fields may be **undeclared**; never infer `false`/`true` for every field. Container-level `runAsUser` can override Pod-level. Record support for `spec.os.name`, `RuntimeClass`, and `hostUsers` per version in the report.

### 23.6. Step C5 — Scoped Conclusion

Report template:

```yaml
# LAB EVIDENCE — hypothetical; not actual cluster output.
source: read-only-kubernetes-api
namespace: security-lab
pod_uid: synthetic-pod-uid-01
checks:
  hostPID_config: PASS
  runAsUser_config: PASS
  all_containers_checked: NEEDS_REVIEW
  runtime_effective_caps: NOT_TESTED
  runtime_mount_namespace: NOT_TESTED
  serviceaccount_rbac: NOT_TESTED
decision: CONFIG_PARTIAL
```

Crucially, state **which fields were observed and which are missing**, without fabricating comprehensive runtime claims from a few lines of JSONPath.

### 23.7. Why Not `kubectl exec` to Run `id`?

`kubectl exec` alters Pod activity, requires shell/exec privileges, and can disturb forensic evidence. On production Pods, use it only with IR/operator approval; it is unnecessary in this lab. Runtime data, when required, comes from existing telemetry or a dedicated canary sandbox supplied by the platform owner.

### 23.8. Deliverable

A table noting whether each command was authorized, whether output is fixture or actual, namespace/Pod UID, inspected config fields, conclusions that cannot be drawn, and which owners must supply further evidence.

## 24. Lab D — RBAC, Mount, and Namespace Tabletop Without Modifying Configs

### 24.1. Scenario

Two workloads in two different Kubernetes Namespaces:

```text
Pod A: namespace=orders, node=node-a, Linux UID=10001,
       hostNetwork=false, SA=orders-sa,
       PVC=customer-data mounted readOnly,
       no hostPath.

Pod B: namespace=reports, node=node-a, Linux UID=10001,
       hostNetwork=false, SA=reports-sa,
       same backend PVC mounted readWrite,
       no hostPath.

RBAC:
  orders-sa: get pods only in orders.
  reports-sa: get configmaps only in reports.

NetworkPolicy:
  orders-to-reports: allowed by selected policy.
```

All data is **synthetic**. Although the Pods live in separate Kubernetes Namespaces, they share the host kernel under the standard Linux container model and may share backend storage; matching UIDs do not grant shared Kubernetes API permissions.

### 24.2. Step D1 — Mapping Four Boundaries

| Boundary | Pod A | Pod B | Conclusion |
|---|---|---|---|
| Linux user | UID 10001 | UID 10001 | Matching numbers do not equate namespace or permission context |
| Kubernetes API | `orders-sa` grants | `reports-sa` grants | RBAC scopes per binding; never infer from UID |
| Filesystem | PVC RO mount | PVC RW mount | Backend can be altered by B while A reads data per permissions |
| Linux/network namespace | `hostNetwork: false`, same node | `hostNetwork: false`, same node | No host netns sharing by default, but service routes may exist |

### 24.3. Step D2 — Changing Assumptions on Paper

1. If Pod A sets `hostPID: true`, which risk paths increase?
2. If Pod B sets `privileged: true` and mounts the host root RW, does the node trust boundary change?
3. If Pod A sets `hostUsers: false`, what host UID mapping evidence is needed?
4. If Pod B enables `shareProcessNamespace` *within the Pod* without `hostPID`, can it see all host processes?
5. If A sets `readOnlyRootFilesystem: true`, can A still read the PVC and write to `emptyDir`?
6. If `orders-sa` is bound to a ClusterRole via a RoleBinding in namespace `orders`, do those rights apply cluster-wide?
7. If `NetworkPolicy` is currently default-deny, was it definitely default-deny during last week's incident?
8. If B writes to the PVC, can A read the new contents, and what evidence is required?

### 24.4. Step D3 — Proposing Safe Negative Tests

Do not send live network traffic to real backends. Instead:

- Unit-test policy with `hostPID: true` → static FAIL.
- Unit-test disallowed writable path → FAIL.
- Unit-test wildcard RBAC grant → FAIL.
- Unit-test `volumeMount.readOnly: true` against an RW backend → **config PASS for A alone**, storage ACL `NEEDS_REVIEW`.
- Test admission denial in a sandbox cluster via server-side dry-run if owner-approved; do not persist objects.
- Test app file permissions on **synthetic data** in an isolated sandbox without touching real PVCs.

### 24.5. Step D4 — Writing the Conclusion

Format:

```text
Observed in fixture:
  A and B have nonzero Linux UID, separate SA identities.
  Same backend storage, different mount modes.
  Both on node-a but no hostNetwork configured.

Validated only statically:
  UID configuration, mount intent, hostNetwork flag.

Unknown:
  Actual process UID/caps, backend ACL, CNI enforcement,
  historic RBAC grants, effective user namespaces.

Decision:
  PASS_CONFIG for explicit listed controls;
  NEEDS_REVIEW for storage authorization/runtime.
```

### 24.6. Passing Criteria

Never confuse a Kubernetes Namespace with a Linux namespace, never treat matching UIDs as matching API principals, never assume an RO PVC mount protects data from other writers, and never probe permissions by exploiting a live cluster.

## 25. Lab E — CI Gate and Incident Tabletop When Policy Is Bypassed

### 25.1. Scenario

A CI release runs policy-as-code and reports `PASS_CONFIG`. Later, an operator discovers the Deployment has a sidecar adding `hostPath` and a new ServiceAccount granted `list secrets`; meanwhile, the runtime sensor saw zero process events for 5 minutes following a node kernel upgrade.

```text
08:00 CI static manifest PASS_CONFIG
08:05 admission mutator injects sidecar with hostPath (hypothetical)
08:06 persisted Pod created
08:20 ServiceAccount RoleBinding changed; API audit indicates success
08:30 node kernel upgrade
08:31 runtime sensor hook attach fails
08:35 dashboard reports 0 suspicious process events
08:36 security review begins
```

This is a **tabletop exercise**, not a real release or incident.

### 25.2. Investigation Questions

1. Why did CI `PASS_CONFIG` fail to validate the persisted Pod?
2. How should a sidecar with `hostPath` be caught at admission and periodic drift checks?
3. Who is authorized to modify mutating webhooks or sidecar injection?
4. What impact does the new RoleBinding carry, and does an API audit `list secrets` success prove secrets were read?
5. Why do 0 suspicious process events after a kernel upgrade not prove safety?
6. If the Pod used Kata, would a host sensor observe guest `exec` calls?
7. Should you immediately delete the Pod or drain the node upon spotting policy drift?
8. What data-privacy rules govern collecting `docker inspect` and API audits during an incident?
9. Who may approve a `hostPath` exception and for how long?
10. Which negative tests prove admission bypasses no longer exist?

### 25.3. Defensive Action Plan

**Config analysis:** retrieve persisted Pod UID, sidecar/container mounts, admission audit, webhook/policy versions, and render digest (redacted metadata).

**Identity check:** inspect RoleBinding diff, actor, and SA effective permissions via authorized audit; never read `Secret.data` or self-impersonate principals.

**Restoring visibility:** platform owner inspects sensor driver/kernel/BTF/hook support, dropped events, queue/collector lag, and positive/negative canary fixtures; explicitly flag the monitoring gap.

**Containment:** security/incident owner assesses host access and possible credential exposure; restrict permissions/infrastructure per change control while preserving evidence. Avoid deleting Pods prior to forensic decisions unless active harm requires immediate action.

**Improvements:** admission policy covering injected containers, policy drift scanner, RBAC change alerts, signed agent images, canary node upgrades, exception ownership, and rollback.

### 25.4. Release Gate Decision

```yaml
# SYNTHETIC TABLETOP RECORD — actions not executed.
release: synthetic-orders-v2
static_policy: PASS_CONFIG
persisted_pod_policy: FAIL
  # Reason: injected sidecar with unapproved hostPath
rbac_review: FAIL
  # Reason: unexpected list secrets grant
runtime_attestation: NOT_TESTED
  # Reason: node sensor unable to attach hooks
negative_admission_tests: NEEDS_REVIEW
decision: BLOCK_RELEASE_AND_INVESTIGATE
owner: platform-security
approver: incident-commander
```

**Accurate phrasing:** "Policy drift and a monitoring blind spot detected; insufficient evidence that the application was exploited." Never write "Secrets stolen" from a RoleBinding grant alone, and never write "node safe" when sensor hook attachment failed.

### 25.5. Recovery Criteria

1. Sidecar mount reviewed/removed per policy, with change history preserved.
2. RBAC/service identity grants conform to least privilege and are audited.
3. Admission negative tests pass on the exact version/namespace with no silent bypasses.
4. Runtime sensor/CRI hooks or guest telemetry coverage verified.
5. Runtime process/mount/namespace evidence includes confidence and event-drop metrics.
6. Release artifact digest, signatures, and ownership reconciled.
7. Exceptions, rollback, and monitoring runbooks approved.
8. Incident status updated as confirmed/suspected/exposed/unknown.

### 25.6. Deliverable

Write an issue report listing failure origin per phase (source/admission/runtime/IAM), asset impact, evidence IDs, owner, *unexecuted* containment recommendations, validation plan, and conclusion limitations. Never turn missing logs into PASS.

## 26. Troubleshooting When Checks Report False, Missing, or Incompatible Results

### 26.1. Symptom Matrix

| Symptom | Possible Cause | Safe Verification |
|---|---|---|
| CI PASS but live Pod has `hostPath` | Render mismatch, sidecar injection, manual patch | Persisted Pod vs. render digest and admission audit |
| CI misses privileged init | Linter scans only `containers[]` | Scan `initContainers[]`/`ephemeralContainers[]` |
| `runAsUser` field empty | Inherits Pod-level or image user | Resolve inheritance; check image config evidence |
| `runAsNonRoot: true` yet Pod fails to start | Image user is non-numeric or root/unknown per kubelet | Pod Events/kubelet reason from owner |
| Nonzero `runAsUser` yet file access too broad | Supplementary groups, ACL/CSI, writable PVC | Effective groups/permissions in sandbox |
| Container omits `allowPrivilegeEscalation` | Manifest default, policy explicitness | Return `NEEDS_REVIEW`; check runtime `NoNewPrivs` |
| Caps drop ALL yet privileged syscall succeeds | Kernel namespace/resource context, other privileges | Process `CapEff`/LSM/runtime evidence |
| `privileged: false` yet host accessible | `hostPath`/socket/`hostNetwork`/identity | Full mount/namespace/API inventory |
| Seccomp `RuntimeDefault` behaves differently | Runtime defaults/version | Actual CRI/host policy + negative tests |
| AppArmor profile declared, no effect | Node module/profile not loaded/unsupported | Platform LSM status evidence |
| SELinux blocks file access unexpectedly | Labeling, CSI mount context, policy | SELinux audit and file labels via owner |
| RO rootfs yet app still writes files | Writable `emptyDir`/PVC or bind mount | Actual mount destinations/modes |
| `volumeMount.readOnly: true` yet file changes | Other writer / backend writes | Storage access audit and owner |
| Token volume appears despite `automount: false` | Manual projected token source | Inspect `volumes` and every `volumeMount` |
| Docker `Config.User` empty | Image default/root/overridden user | Inspect final OCI config, actual UID |
| Docker `CapDrop` null | Runtime defaults/daemon settings | Do not infer ALL; check effective `CapEff` evidence |
| `docker inspect` output leaks password | Full env/labels/raw dump | Restrict, redact, rotate if exposed |
| API `kubectl auth can-i` returns no | Current caller lacks access | Do not impersonate; ask scoped owner |
| Pod has `hostNetwork: false` yet reaches node | CNI/network policy and special paths | NetworkPolicy + CNI enforcement evidence |
| Linux Namespace differs from Kubernetes Namespace | Concept mismatch | Separate API namespace from kernel ns inode |
| `hostPID: false` yet PID 1 is visible | Local PID 1 inside container PID namespace | Compare host/guest namespace identities |
| `hostUsers: false` rejected by API | Unsupported feature/version/node/runtime | Check target support matrix |
| Rootless app hits PVC `EACCES` | UID mapping/CSI backend ACL | Idmapped mount / `fsGroup` support |
| Kata Pod lacks host eBPF process events | Guest kernel blind spot | Guest/runtime-specific telemetry |
| PSA label restricted yet new Pod admitted | Namespace/version/exemption/pre-existing Pod | Verify actual admission policy and audit |
| PSA restricted blocks CSI system Pod | Policy scope lacks system-agent exception | Owner review; narrower namespace/node controls |
| Admission webhook outage lets app deploy | `failurePolicy` or bypass | Audit webhook health and `failurePolicy` |
| Result PASS yet app uses broad cloud role | Scanner checks K8s RBAC only | Add independent IAM graph gate |
| Negative test returns only 403 | May be RBAC rather than target policy | Confirm reason/field/policy source |
| Sensor Pod Running yet zero events | Driver/hook/BTF attach failed | Hook health and source/drop counters |
| Checklist "100%" yet skips CronJob | Resource path unsupported | Scope inventory; mark unsupported `NEEDS_REVIEW` |
| Old Pod retains broad rights after CI fix | Not rolled/reconciled, historical instance | Pod UID/revision/runtime drift scan |

### 26.2. Phase-by-Phase Diagnostic Flow

```mermaid
flowchart TD
  A["Finding surprising / missing"]
  B{"Source/rendered manifest correct?"}
  C["Render/schema/overlay/dup-key investigation"]
  D{"Persisted Pod matches expected?"}
  E["Admission/defaulting/mutation/RBAC audit"]
  F{"Runtime source covers process/mount/ns?"}
  G["Node/CRI/guest/version/telemetry health"]
  H{"Expected denial observed?"}
  I["Check event outcome and which control denied"]
  J["Report phase-specific PASS/FAIL/NEEDS_REVIEW"]
  A --> B
  B -->|"No"| C
  B -->|"Yes"| D
  D -->|"No"| E
  D -->|"Yes"| F
  F -->|"No/unknown"| G
  F -->|"Yes"| H
  H -->|"No/unknown"| I
  H -->|"Yes"| J
  C --> J
  E --> J
  G --> J
  I --> J
```

Sometimes a finding achieves only `PASS_CONFIG` while the runtime phase remains `NOT_TESTED`; never "resolve" it by forcing the overall result to PASS.

### 26.3. When Image `USER` Disagrees with the Process

Inspect the real image config digest, container/Pod `securityContext` overrides, admission mutations, and entrypoint/spawned process credentials alongside userns mapping. A setuid binary or file capability can also alter effective credentials per runtime/LSM. Never use `id` from an ephemeral debug shell to conclude PID 1 runs as the same user.

### 26.4. When Read-Only Mounts Behave Unexpectedly

Identify whether the mount is rootfs, bind/`hostPath`, PVC/CSI, projected volume, or `emptyDir`; find the actual mount point, namespace, file ACLs, and potential second writers. `readOnlyRootFilesystem` covers only the rootfs, and `volumeMount.readOnly` covers only that specific mount. Never alter production PV ownership or remount nodes to test.

### 26.5. When Kernel or Runtime Versions Change

Check:

1. Kubelet/CRI/container runtime versions and supported `securityContext` fields.
2. Seccomp profile compatibility and actual process `Seccomp`.
3. AppArmor/SELinux availability and profile loading.
4. User namespace support and CSI idmapped mounts.
5. eBPF/LSM sensor hook status if used.
6. `RuntimeClass` handler/guest path if Pods are sandboxed.
7. Negative fixtures in staging and rollback plans.

If a field is no longer supported, never silently drop it to deploy on a weaker runtime.

### 26.6. When a Policy Engine Passes While Skipping `initContainers`

That is a **coverage failure**. Before expanding enforcement, add positive/negative fixtures for init/ephemeral/sidecars and CronJob paths. A privileged init container running before the app can leave persistent data/volume side effects even if the main app is compliant.

### 26.7. When Too Many False Positives Occur

Avoid permanent namespace allowlists. Classify workloads, create exceptions with owners/expiries for CSI/CNI/monitoring, review genuine security requirements, verify observed outcomes/defaulting, then refine policy logic or app compatibility. Never fix noise by deleting the entire `hostPath` check rule.

### 26.8. When Lacking Permission to View Evidence

Lack of RBAC is normal; never grant yourself `cluster-admin`, impersonate, or borrow someone else's credentials. Ask the authorized platform/security team for **sanitized fields** and evidence references per data classification. Any unverified claim must be marked `NOT_TESTED`/`NEEDS_REVIEW`.

### 26.9. Avoiding False Conclusions from Missing Logs

Seeing no syscall denials on a sensor does not prove Seccomp/LSM failed to work, nor does it prove every action succeeded. The sensor may not cover syscalls, may filter/drop events, or the Pod may use a guest VM. Check source coverage, kernel hook state, and selective safe tests.

### 26.10. Commands Not to Turn into Production "Security Validation"

- Do not run `docker run --privileged` or mount host root to compare rights.
- Do not grant `CAP_SYS_ADMIN`/`SYS_PTRACE` to "check" a service.
- Do not run `kubectl debug --profile=sysadmin` on production nodes for a lab.
- Do not mount `docker.sock` or kubelet credentials into a Pod.
- Do not dump `/proc/*/environ`, `Secret.data`, or full `docker inspect`.
- Do not run kernel exploit PoCs, brute-force `kube-apiserver`, or port-scan other tenants.
- Do not `chmod -R 777` a PVC to fix permission errors.
- Do not delete Pods, drain nodes, or disable PSA to manufacture a negative test.

The safer path is static fixtures + sandbox dry-run + scoped read-only metadata + approved runtime telemetry.

## 27. Pre- and Post-Deployment Security Validation Runbook

### 27.1. Before Build/Release

- Identify workload class, data/tenant sensitivity, and required privileged interfaces.
- Inspect the Dockerfile/source image config for the exact final artifact; lock image digest/provenance.
- Render K8s manifests for the target environment; run strict schema + duplicate-key checks.
- Verify USER/privileges/mounts/namespaces across all Pod templates and all container types.
- Check SA/RBAC/cloud IAM via authorized policy exports.
- Record policy version, result IDs, and exception expiries.

### 27.2. In CI

```text
Render:
  source commit + chart/Kustomize version -> effective Pod templates.
Static gate:
  USER-*, PRIV-*, MOUNT-*, NS-*, API-* with source evidence.
Tests:
  good/bad fixtures, init/ephemeral coverage,
  missing-field, userns/runtime/version compatibility.
Decision:
  FAIL mandatory => BLOCK.
  Only UNKNOWN on required controls => NEEDS_REVIEW/HOLD.
  PASS_CONFIG => continue, not equal PASS_RUNTIME.
```

### 27.3. At Admission

PSA/validating policies/webhooks inspect resources at the API boundary. Audit all API paths capable of creating/updating Pod templates or ephemerals, controller sidecars, namespace label changes, and exceptions; monitor `failurePolicy`/timeouts/canaries. Run sandbox dry-runs before enabling production deny.

### 27.4. Post-Scheduling

Platform collects evidence from the API persisted Pod and trusted runtime/node telemetry:

- Pod UID/node/container IDs/image ID/digest/`RuntimeClass` handler.
- Process UID/GID/caps/no-new-privs/seccomp/LSM.
- Actual mount points/types/RO-RW and absence of `hostPath`.
- Matching Linux namespace IDs/userns mappings.
- ServiceAccount token mounts and RBAC/cloud grants.
- Sensor health, event drops, and time completeness.

There is no need to run `kubectl exec` in production without authorization.

### 27.5. On Drift or FAIL

1. Confirm field/source/version to rule out false alarms.
2. Identify Pod UID/owner/namespace/node and sensitive assets.
3. Assess risk without assuming an attacker already exploited it.
4. If active high-risk exposure exists (`hostPath`/privileged/RBAC secret access), security owner decides containment per runbook.
5. Preserve evidence and change audits; avoid deleting Pods before preservation when required.
6. Fix source/policy/SA/volume/handler, then rebuild/redeploy a safe artifact.
7. Run static + admission + runtime negative tests in sandbox.
8. Classify root cause: CI gap, admission bypass, runtime drift, IAM grant, or missing visibility.

### 27.6. When an Exception Is Necessary

An exception must specify workload UID/owner/image digest, exact path/capability/namespace field, reason, approval, compensating controls, expiration, and review trigger. A CNI agent using `hostNetwork` does not exempt developer apps from `NS-001`; enforce clear namespace/class boundaries.

### 27.7. Assessing Operational Impact

Blocking a Job from writing `/tmp` or forcing a fixed user ID can break an app due to filesystem ownership. Blocking a privileged CSI agent can break mounts and availability. Run canaries, monitor Pod readiness/events, CSI/CNI health, resource overhead, and rollbacks—never widen privileges arbitrarily to silence permission errors.

### 27.8. Validation Chain and Final Report

```yaml
# EXAMPLE RUN RECORD — synthetic, do not treat as signed attestation.
review_id: SECURITY-VALIDATION-003-LAB
workload: orders-api
image_digest: sha256:APPROVED_DIGEST_PLACEHOLDER
policy_version: secval-v1
source_render_check: PASS_CONFIG
admission_check: NOT_TESTED
runtime_user_check: NOT_TESTED
runtime_capabilities_check: NOT_TESTED
actual_mounts_check: NOT_TESTED
namespace_isolation_check: NOT_TESTED
service_account_rbac: NEEDS_REVIEW
cloud_iam: NEEDS_REVIEW
negative_tests: PASS_OFFLINE_FIXTURES
decision: NEEDS_REVIEW
owner: platform-security
```

`PASS_OFFLINE_FIXTURES` validates only unit-test logic; it does not claim the Kubernetes cluster or runtime kernel is enforcing controls.

### 27.9. Acceptance Criteria by Layer

| Layer | Required Evidence |
|---|---|
| Source | Manifest/render/image digest and policy version |
| Admission | Allow/deny/negative tests with scope/verifier/version |
| Identity | Runtime UID/GID/capabilities and SA/RBAC/cloud IAM graphs |
| Mount | Expected Pod volumes and backend/actual mount proof |
| Namespace | Host flags + actual namespace/runtime handler evidence |
| Operation | Drift monitoring, rule health, data privacy, exceptions |
| Incident | Accountable owner, altered risk, recovery, and audit references |

Never close a FAIL simply because a developer says "fixed on a branch" if the active deployment has not rolled out and applied.

## 28. Fourteen Validation Scenarios Prone to Error

### Scenario A — Dockerfile `USER` Differs from Pod `securityContext`

The final image sets `USER 10001`, yet an environment Helm overlay sets `runAsUser: 0`. CI greps only the Dockerfile and reports PASS.

**Analysis:** Pod-level/container-level runtime settings can override image defaults. `runAsUser: 0` violates strict non-root policy and behaves differently under userns.

**Right verdict:** `FAIL USER-001` on rendered manifests, recording source commit/overlay and checking persisted Pods. Never use a Dockerfile alone to validate every environment.

### Scenario B — Image `USER` Is a String

Image config specifies `USER appuser`, and the Pod omits `runAsUser`. Usernames can resolve differently across images; Kubernetes `runAsNonRoot` checks carry specific semantics and limits.

**Right verdict:** `NEEDS_REVIEW` when a static linter cannot prove a nonzero numeric UID; inspect the final OCI config/valid user database or enforce explicit numeric identities.

### Scenario C — Privileged Init Container, Compliant App

The app container has drop ALL, read-only rootfs, and non-root. An init container has `privileged: true` and an RW mount to a host path from an old script.

**Analysis:** Init containers can affect the host and volumes before the app starts; scanning only `containers[0]` misses it.

**Right verdict:** `FAIL PRIV-001/MOUNT-002` with owner review; never rationalize it away because the init container already terminated.

### Scenario D — Capabilities Added Back After Drop ALL

The container declares `capabilities.drop: ["ALL"]` and `capabilities.add: ["SYS_ADMIN"]`. A scanner checks only `drop contains ALL` and reports compliant.

**Analysis:** Re-adding a high-privilege capability alters privileges depending on runtime/namespace.

**Right verdict:** `FAIL PRIV-003` under strict profile; inspect `CapEff` and workload requirements without running a privileged exploit test.

### Scenario E — `allowPrivilegeEscalation: false` While `privileged: true`

The Pod spec sets both. A reviewer assumes `no-new-privs` always neutralizes host actions.

**Analysis:** Kubernetes notes `allowPrivilegeEscalation` is always effectively true when `privileged` or `CAP_SYS_ADMIN` is present. Moreover, `no-new-privs` never strips existing privileges.

**Right verdict:** Block `privileged: true`, review `CapEff`/runtime evidence, and separate approved system exceptions.

### Scenario F — Root Filesystem RO Yet Scripts Still Write to Code Paths

The app sets `readOnlyRootFilesystem: true`, while mounting a writable PVC at `/app`. The scanner checks only the rootfs flag.

**Analysis:** The writable volume shadows the image path; code/configs under that mount can be altered per backend permissions.

**Right verdict:** `FAIL MOUNT-003` if `/app` is not allowlisted; check actual mounts and downstream data. Never assume immutable binaries from the rootfs flag alone.

### Scenario G — Read-Only Secret Volume Yet Token Remains Readable

A Pod has `volumeMounts[].readOnly: true` pointing to a Secret. The security report says "Secret protected."

**Analysis:** Read-only blocks writes via that mount, yet processes with read permissions can still read the secret. If unused, the mount creates needless exposure.

**Right verdict:** Verify necessity, namespace, SA, RBAC, audience, and file mode without dumping `Secret.data`. Verdict may FAIL for an unused mount even if the RO mount check passes.

### Scenario H — Read-Only `hostPath` Still Exposes Sensitive Data

A non-root Pod mounts `/var/log` `hostPath` read-only for debugging. The team claims `hostPath` is safe because writes are blocked.

**Analysis:** The Pod can still read host logs/data subject to file permissions; the mount exposes host data even with RO flags.

**Right verdict:** `FAIL MOUNT-002` for standard apps; platform reviews the need and replaces it with scoped log collection.

### Scenario I — Different Kubernetes Namespaces Yet Same Node and Kernel

Two Pods in `orders` and `reports` run on the same node. A reviewer writes "isolated Linux namespaces because different Kubernetes Namespaces."

**Analysis:** A Kubernetes Namespace is an API scope; shared-kernel Linux containers derive PID/net/mount/user boundaries from the runtime, not namespace labels.

**Right verdict:** Review host flags, actual namespace IDs, network policies, and mounts; never cite namespace names as proof of compute isolation.

### Scenario J — `hostNetwork: false` Yet Broad Egress

A Pod sets `hostNetwork: false` with no egress NetworkPolicy, and the app can reach external APIs. Rule `NS-001` passes; the dashboard reads "network isolated."

**Analysis:** Not sharing the host network namespace does not block application socket connections or CNI egress if policy permits them.

**Right verdict:** `PASS_CONFIG NS-001` but `NEEDS_REVIEW/FAIL` on network least-privilege rules per threat model, backed by CNI flow/policy evidence.

### Scenario K — UID 0 Inside a User Namespace

A node uses userns mapping; a process reports container UID 0 mapped to host UID 100000. A linter flags "host-root compromise."

**Analysis:** Container UID 0 inside userns does not equal host UID 0; however, strict profiles may still require non-root inside the container.

**Right verdict:** Separate non-root-in-container policy from host-root exposure assessment; verify userns/CRI/volume support and `CapEff`.

### Scenario L — `automountServiceAccountToken: false` With Manual Projection

A Pod sets `automountServiceAccountToken: false`, yet `volumes` mounts a `projected.serviceAccountToken` for the app; the team concludes there is no API identity.

**Analysis:** Disabling auto-mount does not block manual token projection, and cloud workload identity may still exist regardless.

**Right verdict:** `FAIL API-002` if the token is unneeded per policy; inspect `volumes`, mounts, RBAC, and cloud roles independently.

### Scenario M — `RuntimeClass` Named `kata` With a Different Handler

A Pod selects `runtimeClassName: kata`. Without guest kernel evidence or CRI handler mapping, operators assume VM isolation.

**Analysis:** The class name is just a reference; the node handler, guest metadata, and actual placement decide the boundary. Host eBPF sensors may see only the VMM.

**Right verdict:** `PASS_CONFIG` for the requested field if permitted by policy, while `NEEDS_REVIEW/PASS_RUNTIME` depends on trusted runtime evidence; no silent fallback.

### Scenario N — Telemetry Lost After Kernel Upgrade

A canary node upgrades; the sensor Pod remains Running, yet eBPF hook attachment fails. Dashboards show zero violations and CI still reports `PASS_CONFIG`.

**Analysis:** Zero sensor events ≠ secure workloads; monitor attach status, coverage, and drops, and re-verify effective runtime process/mount/ns state.

**Right verdict:** `NEEDS_REVIEW` runtime, keep static PASS strictly within scope, and report visibility loss; restore the sensor and run synthetic positive/negative fixtures in a sandbox before releasing.

### 28.1. Table Distinguishing Conclusions from Five Common Signals

| Signal | What It Proves | What It Does Not Prove |
|---|---|---|
| `runAsUser: 10001` in YAML | Intended UID | All runtime processes/volumes are safe |
| `privileged: false` | One configuration flag | No host access or cloud IAM |
| `readOnlyRootFilesystem: true` | Read-only rootfs intent | PVCs/`emptyDir`/bind mounts are non-writable |
| `hostNetwork: false` | Does not request host netns | Egress is blocked or network peers unreachable |
| `automountServiceAccountToken: false` | Disables default SA token auto-mount | No manual projection or other credentials exist |

### 28.2. Common Lesson from All 14 Scenarios

Every control requires **the right data source + phase + scope + effective behavior**. One valid field addresses only part of the threat model; missing data stays `NEEDS_REVIEW`, and exceptions must be reviewed and bounded rather than used to "inflate PASS scores."

## 29. Fifteen Self-Assessment Exercises

### Exercise 1 — UID/GID Inheritance

Pod `securityContext` sets `runAsUser: 10001` and `runAsNonRoot: true`; app A does not override, while app B sets `runAsUser: 0`. Compute effective UIDs from the rendered spec for each container, write `USER-001` verdicts, and explain why runtime evidence is still needed.

### Exercise 2 — Dockerfile vs. Final OCI Image

A Dockerfile has `USER app`, the base image changes in a later release, and the Pod omits `runAsUser`. Design a 4-step workflow checking trusted image digest/config, UID resolution, Pod overrides, and runtime identity; state the verdict when source alone is insufficient.

### Exercise 3 — Linux Real/Effective UID and User Namespaces

A process runs as UID 0 inside a Pod user namespace mapped to host UID 100000. Distinguish root-in-container, host-root, Linux capabilities, and `runAsNonRoot` policy; describe how to inspect the mapping **using owner-supplied evidence only**.

### Exercise 4 — Capabilities and Escalation

A container sets `drop: ["ALL"]` yet `add: ["NET_ADMIN"]`, `allowPrivilegeEscalation: false`, `privileged: false`. Evaluate FAIL/PASS under a strict app policy and explain why `no-new-privs` does not revoke existing privileges.

### Exercise 5 — Seccomp/AppArmor/SELinux

A Pod uses `seccompProfile: RuntimeDefault` across two CRI versions. Specify the config source, runtime proof, and false inference from seeing `EPERM`; evaluate AppArmor/SELinux where target policy supports them.

### Exercise 6 — Writable Mounts

An app has an RO rootfs, an RW `volumeMount` at `/app/bin`, and an RW `emptyDir` at `/tmp`. Assess which mounts are acceptable for an immutable-web workload and why `readOnlyRootFilesystem` is insufficient. Specify ACL/backend/actual mount evidence.

### Exercise 7 — `hostPath` and Docker Socket

A system agent mounts `/var/run/docker.sock` read-only. Why can the socket still act as a privileged interface in effective access? State criteria to review or remove it without probing a live Docker API/socket.

### Exercise 8 — Kubernetes Namespaces vs. Linux Namespaces

Two Pods in different namespaces share a node; Pod B sets `hostPID: true` and Pod A sets `shareProcessNamespace: true`. Distinguish each flag's scope, host visibility, kernel co-residency, and NetworkPolicy.

### Exercise 9 — ServiceAccount, RBAC, and Tokens

A Pod sets `automountServiceAccountToken: false` yet declares a projected SA token, and the ServiceAccount has `list secrets` in the current namespace. Draft `API-001`/`API-002` findings and explain how to gather authorization evidence without reading `Secret.data` or impersonating.

### Exercise 10 — Windows vs. Linux Policy

A workload sets `spec.os.name: windows`. Why must Linux seccomp/AppArmor/capabilities not be evaluated as a hard FAIL? Specify the `NOT_APPLICABLE` verdict, replacement OS-specific policies, and platform version evidence.

### Exercise 11 — Linter Lab B

Inspect `report(GOOD)` in the Python fixture. Explain why 12 checks are expected, and why root override, privileged init, `hostPath`, bad mount, `hostPID`, `capadd`, and manual token must FAIL while missing UID yields `NEEDS_REVIEW`. Why does the script not prove `PASS_RUNTIME`?

### Exercise 12 — Helm Render and Policy Bypasses

Helm values include `runAsNonRoot: true`, yet the rendered manifest drops the field; a mutating webhook injects a sidecar and `hostNetwork` (which is not a container-level field). Classify the syntax/source/admission/drift issues and write two negative tests avoiding field-scope mistakes.

### Exercise 13 — SLOs and Evidence Integrity

A runtime sensor reports zero events after a kernel upgrade while the sensor Pod is Running and webhook rules still PASS. Draft a verification plan checking kernel/BTF hooks, event loss, guest VMs, Pod UID mappings, clock skew, and independent sources. What should the status be?

### Exercise 14 — Exception for a CSI Node Agent

A CSI agent requires a host mount and privileged rights to operate. Design a scoped exception specifying node pool, image digest, exact path, capabilities, reason, owner, approver, expiry, audit, and revocation—avoiding a permanent exemption across all of `kube-system`.

### Exercise 15 — Designing End-to-End Automated Validation

A SaaS platform runs 120 nodes, 25 namespaces, regular web apps, CSI/CNI agents, untrusted CI jobs, Kata workloads, and RWX PVCs. Produce:

1. Threat model and workload classes.
2. Control catalog (`USER`/`PRIV`/`MOUNT`/`NS`/`API`) with mandatory/exception scopes.
3. Helm/Kustomize render + Kubernetes schema checks.
4. Traversal across all app/init/ephemeral containers.
5. Image `USER`/final digest/OCI config validation.
6. Effective evidence plan for Linux UID/GID/capabilities/no-new-privs/seccomp.
7. Support matrix for `hostPID`/`hostIPC`/`hostNetwork`/`shareProcessNamespace`/`hostUsers` userns.
8. Review of volume types/`hostPath`/RO-RW/PVC/CSI backend ACLs.
9. ServiceAccount/RBAC/cloud IAM authorization graph.
10. PSA/admission policy mapping and sandbox deny/allow tests.
11. `RuntimeClass` guest-vs-host observability and no-fallback validation.
12. Privacy/RBAC/retention/evidence provenance controls for the validator.
13. False-positive exceptions for system agents and CI.
14. Drift/detection/incident/rollback runbook.
15. Release gates and criteria for `PASS_CONFIG`/`PASS_ADMISSION`/`PASS_RUNTIME`/`PASS_OPERATIONAL`.

**Passing criteria:** submissions clearly separate evidence sources/layers, never extrapolate one YAML field into "secured," and never execute privileged tools or touch production workloads. Unobserved controls stay `NEEDS_REVIEW`/`NOT_TESTED` with a next owner.

## 30. Automated Validation Acceptance Checklist

Every box is checked based on **source, timestamp, workload class, and policy version**. If evidence is missing, record `NEEDS_REVIEW` instead of checking "PASS." Never use an expired exception to bypass mandatory controls.

### 30.1. Threat Model and Inventory

- [ ] Identify application, system-agent, CI, VM-sandbox, and Windows workload classes.
- [ ] Know namespace, Pod UID/owner, cluster/node pool, OS/kernel/runtime versions.
- [ ] Image digest/signer/provenance and data classification have owners.
- [ ] Threat model enumerates kernel/host/API/storage/network/registry attack paths.
- [ ] Pod templates of Deployment/StatefulSet/DaemonSet/Job/CronJob are all discovered.
- [ ] Scan all app, init/sidecar, and ephemeral containers in scope.
- [ ] Maintain an exception registry with approver, reason, expiry, and compensating controls.

### 30.2. Linux User/Group

- [ ] Final image `User` field verified against exact digest, not just Dockerfile.
- [ ] `runAsNonRoot` and `runAsUser` effective inheritance follows Kubernetes field semantics.
- [ ] UID 0 prohibited per app policy; omitted fields handled transparently.
- [ ] `runAsGroup`/`fsGroup`/`supplementalGroups` policies align with storage requirements.
- [ ] Image group memberships and `supplementalGroupsPolicy` support checked where needed.
- [ ] User namespaces/rootless/UID mapping distinct from host UID understood properly.
- [ ] Trusted runtime evidence collected for process identity, or marked `NOT_TESTED`.
- [ ] Never infer all Pod processes from a single PID sample.

### 30.3. Linux Privileges, Capabilities, LSM

- [ ] App containers set `privileged: false` or hold a specific approved exception.
- [ ] `allowPrivilegeEscalation: false`/`NoNewPrivs` aligned with Linux runtime support.
- [ ] `capabilities.drop` includes `ALL` per strict profile with no unauthorized adds.
- [ ] Effective `CapEff`/`CapBnd`/mount/userns context reviewed when needed.
- [ ] Seccomp `RuntimeDefault` / approved `Localhost` declared and verified.
- [ ] Node runtime profiles/versions not assumed identical.
- [ ] AppArmor/SELinux availability/enforcement verified, or marked `NOT_APPLICABLE`/`NEEDS_REVIEW`.
- [ ] Never attribute `EPERM` causes without audit/policy verdicts.
- [ ] Windows Pods evaluated with OS-specific controls.

### 30.4. Mounts and Filesystem

- [ ] `readOnlyRootFilesystem` enabled where app-compatible.
- [ ] `hostPath`/Docker sockets/host devices prohibited for standard apps.
- [ ] System-agent `hostPath` exceptions scoped to exact paths/RO-RW/image/node pool.
- [ ] `volumeMounts` reference valid volumes; path collisions reviewed.
- [ ] Writable directories follow allowlist and explicit owners.
- [ ] PVC/CSI/backend ACLs, UID/GID/`fsGroup`, and tenant access verified.
- [ ] `emptyDir`/tmpfs sizing and cross-container reads/writes evaluated.
- [ ] Secret/ConfigMap/projected token mounts restricted to real needs.
- [ ] `automountServiceAccountToken: false` not mistaken for absence of manual tokens.
- [ ] Never capture Secret/data file contents in scanner outputs.
- [ ] Runtime mounts/RO-RW state backed by evidence or marked `NOT_TESTED`.

### 30.5. Namespaces and Compute

- [ ] `hostPID`, `hostIPC`, and `hostNetwork` expected false for ordinary apps.
- [ ] `shareProcessNamespace` governed by separate policy, distinct from `hostPID`.
- [ ] Kubernetes Namespace never treated as a Linux kernel boundary.
- [ ] User namespace `hostUsers`/node/CRI/CSI feature support verified.
- [ ] PID/net/IPC/mount/user namespace evidence tied to node/boot/container/guest context.
- [ ] `RuntimeClass` handler and actual sandbox/VM evidence verified when mandatory.
- [ ] No-silent-fallback enforced for sandbox-required workloads.
- [ ] Cross-Pod network/PVC/API access not assumed blocked merely from namespace flags.

### 30.6. Kubernetes/Cloud Identity

- [ ] ServiceAccount names and auto/manual token projections reviewed.
- [ ] RBAC Role/ClusterRole/Bindings/verbs/resources/subresources scoped properly.
- [ ] No wildcards or Secret access granted to ordinary apps without business need.
- [ ] `kubectl auth can-i` evidence tied to exact caller/timestamp/namespace.
- [ ] Cloud IAM federation/instance roles have separate trust policy/grant reviews.
- [ ] API/cloud audit usage never inferred solely from a permission grant.
- [ ] RoleBinding changes, admission exemptions, and PSA labels covered by change audits.
- [ ] Tokens/`Secret.data` never read or logged in labs.

### 30.7. Static/Admission/Runtime Pipeline

- [ ] Scan **rendered** manifests with strict schema, version, and duplicate-key rules.
- [ ] Pod templates/ephemerals cannot bypass policy paths.
- [ ] Unit fixtures cover positive, negative, missing-field, and wrong-level cases.
- [ ] Admission dry-run or auditable allow/deny verified in sandbox.
- [ ] PSA Restricted/Baseline checked per version without confusing custom rules.
- [ ] Admission `failurePolicy`/timeouts/namespace exemptions monitored.
- [ ] Runtime effective user/caps/mount/ns evidence linked to Pod UID/container ID/node.
- [ ] Runtime sensor coverage/drops/guest blind spots disclosed.
- [ ] Drift scanner catches manual patches and sidecar injections.
- [ ] False positives and compatibility issues triaged with owners.

### 30.8. Evidence, Privacy, Operations

- [ ] Every finding has policy ID/version, resource UID, source, phase, timestamp, and reason.
- [ ] Missing evidence never becomes false/zero or full PASS.
- [ ] RBAC governs read access to scanner reports and exceptions per workload/tenant.
- [ ] No full env, `Secret.data`, runtime socket contents, or raw tokens in logs.
- [ ] Transport/storage encryption, retention, and viewer auditing enforced.
- [ ] Sensor/CI/admission health, policy loads, parse errors, and queue lag monitored.
- [ ] Canary upgrades/rollbacks established for kernel, CRI, PSA, and policy engines.
- [ ] Expiring exceptions and policy drift alerts carry remediation deadlines.
- [ ] Incident response separates exposure from confirmed exploitation.

### 30.9. Decision Table

| Verdict | Condition |
|---|---|
| **BLOCK** | Mandatory policy FAIL such as privileged app, unexpected `hostPath`, `hostPID`, dangerous caps, excessive RBAC |
| **NEEDS_REVIEW** | Unresolved image user, runtime handler, PVC ACL, cloud IAM, or missing source |
| **CONDITIONAL_APPROVAL** | Time-bound acceptance of exception with owner/expiry, compensating controls, and missing evidence |
| **PASS_CONFIG** | Rendered manifest satisfies schema and static policy within scope |
| **PASS_ADMISSION** | Positive/negative admission tests verified on target platform |
| **PASS_RUNTIME** | Effective process, mounts, namespaces/identity backed by sufficient evidence |
| **PASS_OPERATIONAL** | Drift, telemetry coverage, privacy, retention, and IR/rollback pass |

Never merge `PASS_CONFIG` and `PASS_RUNTIME` into one label to paint a dashboard green. **An unknown critical control can keep a release at `NEEDS_REVIEW` even when all other controls PASS.**

## 31. Frequently Asked Questions

**1. Is checking YAML enough to confirm a container runs securely?**  
No. YAML represents desired configuration; you also need persisted API objects, actual runtime state, identity/mount/namespace evidence, and negative tests.

**2. Does Dockerfile `USER 10001` prove an app never runs as root?**  
Not completely. Check the final image config, Pod/runtime overrides, process credentials, and user namespace context.

**3. How does `runAsNonRoot: true` differ from `runAsUser: 10001`?**  
One enforces non-root execution per kubelet semantics; the other requests a specific UID. Verify inheritance and the image user.

**4. Does an empty `runAsUser` field mean UID 0?**  
Not necessarily. It may inherit Pod-level settings or the image user; static linters should emit `NEEDS_REVIEW` when unresolved.

**5. Does `runAsGroup` strip all supplementary groups?**  
No. Supplementary groups/`fsGroup` and image group memberships can still affect file access.

**6. Is UID 0 inside a user namespace host root?**  
Not by default. UID/GID mappings and user namespace permissions must be verified, and the host kernel is still shared.

**7. Does rootless Docker mean the image `USER` is non-root?**  
No. Rootless Engine is a daemon/runtime architecture; `USER` selects the app process identity.

**8. Is Kubernetes `hostUsers: false` always usable?**  
No. It requires Kubernetes API/node/kernel/CRI/CSI support in the target release, especially for userns/idmapped volumes.

**9. Is `privileged: false` enough to block all host access?**  
No. `hostPath`/runtime sockets, capabilities, host namespaces, and SA/cloud IAM must still be checked.

**10. Does dropping ALL capabilities mean the app has no filesystem rights?**  
No. Standard UID/GID/ACL permissions remain active, and mounted volumes and API credentials stay independent.

**11. Is `capabilities.drop: ["ALL"]` with `add: ["SYS_ADMIN"]` acceptable?**  
Not under a strict app profile. Any added capability requires evaluation and generally FAILS for ordinary workloads.

**12. Does `allowPrivilegeEscalation: false` remove existing privileges?**  
No. It controls `no-new-privs`/exec transitions per runtime, and does not strip current capabilities or credentials.

**13. Is seccomp `RuntimeDefault` identical across all nodes?**  
Not guaranteed. The runtime/version supplies the profile; verify target compatibility and effective enforcement.

**14. Is seccomp `Unconfined` appropriate for standard applications?**  
Usually violates strict baselines; exceptions need owner/risk review rather than disabling `RuntimeDefault`.

**15. Does `EPERM` prove seccomp blocked a syscall?**  
No. Capabilities, DAC/ACLs, LSMs, userns, or other kernel restrictions can also deny it.

**16. Do AppArmor/SELinux apply on Windows Pods?**  
Not with Linux semantics. Windows workloads need OS-specific validation, not fake Linux rules.

**17. Does `readOnlyRootFilesystem: true` prevent writing to `/tmp`?**  
Not when `/tmp` is a writable `emptyDir` or other mount; check the real mount list.

**18. Does `volumeMounts.readOnly: true` stop other Pods from modifying the volume?**  
No. It restricts writes through one container's mount; the backend or other writers may still exist.

**19. Does a `ReadWriteMany` PVC provide tenant authorization?**  
No. Access modes/mount capabilities differ from ACLs, UID/GID, storage credentials, and data authorization.

**20. Is a read-only `hostPath` always safe?**  
No. Read access to host data or Unix sockets can be highly sensitive; standard apps should avoid arbitrary `hostPath` mounts.

**21. Can a rootful Docker socket pose risk even for a non-root process?**  
Yes. If the process can reach the runtime socket, daemon/API privileges can exceed the app's Linux UID.

**22. Does a Kubernetes Namespace create a separate kernel?**  
No. It is an API resource scope; Linux PID/net/mount/user namespaces and VM sandboxes are completely different.

**23. Does `hostPID: true` automatically grant `CAP_SYS_PTRACE`?**  
No. It changes PID namespace sharing; Linux permissions/capabilities/LSM still govern impact.

**24. Does `shareProcessNamespace: true` equal `hostPID: true`?**  
No. It shares the process namespace among containers in the same Pod, not the host PID namespace.

**25. Does `hostNetwork: false` guarantee egress is blocked?**  
No. NetworkPolicy/CNI enforcement, egress proxies, and app network access must be verified separately.

**26. Does `automountServiceAccountToken: false` block manual token projection?**  
No. Inspect `projected.serviceAccountToken`, mounts, and other cloud/app credentials.

**27. Does the Linux UID determine which ServiceAccount is used?**  
No. Kubernetes SA identity/tokens are independent of numeric process UIDs.

**28. Whose permissions does `kubectl auth can-i` check?**  
By default, the current caller/kubeconfig for that namespace/resource—not another Pod's SA.

**29. Should you use `--as` impersonation to probe forbidden namespaces?**  
Not without explicit authorization from the platform owner. Use authorized reviews or sanitized RBAC exports.

**30. Do Kyverno/Gatekeeper/PSA replace runtime monitoring?**  
No. Admission validates API objects; runtime proof of processes/caps/mounts/namespaces and drift detection complement them.

**31. Does a PSA Restricted Pod prove no excessive cloud IAM exists?**  
No. PSA does not replace provider IAM trust/grants or data-plane auditing.

**32. Must init and ephemeral containers be scanned?**  
Yes. A privileged init or debug container can breach boundaries even if the app container complies.

**33. Does a `RuntimeClass` named `kata` prove a Pod is VM-isolated?**  
No. You need actual CRI handler/guest/runtime evidence and node placement/no-fallback validation.

**34. Does a host eBPF sensor always observe Kata guest processes?**  
Not by default. A guest kernel has a separate observation surface requiring guest/runtime-specific telemetry.

**35. Do zero alerts mean all checks PASS?**  
No. Sensors may fail to attach, events may drop/be filtered, or validators may miss resources.

**36. Why might CI PASS while the persisted Pod FAILS?**  
Render mismatches, admission mutations, sidecar injections, manual patches, or differing policy scopes; compare artifacts and audits.

**37. Should you enable a deny policy directly in production to test it?**  
No. Use fixtures, sandbox server dry-runs, warn/audit, canaries, and approved rollbacks.

**38. Should you export full `docker inspect`/Pod YAML as evidence?**  
Not by default. Env/annotations can leak secrets; extract allowlisted fields into a restricted evidence store.

**39. When should you record `NEEDS_REVIEW` instead of `FAIL`?**  
When a policy requirement has unverified source/effective value/OS support; `FAIL` is for evidenced rule violations.

**40. When is a validation system accepted?**  
When static schema/policy, admission allow/deny, runtime UID/caps/mount/ns, IAM/storage rights, negative tests, and drift/privacy/ops all have proper evidence with documented gaps and owners.

## 32. References, Glossary, and Summary

The references below help verify API semantics, Linux security primitives, and validation tools. **Check documentation and release notes for your exact Kubernetes, Linux kernel, CRI, Docker, CNI/CSI, and cloud versions** before turning examples into production gates. `v1.XX`, `.invalid` registries, and `PLACEHOLDER` digests in this lesson are **fixtures**, not deployment-ready configurations.

### 32.1. Kubernetes `securityContext`, Pod Security, and User Namespaces

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `runAsNonRoot`, capabilities, privilege escalation, rootfs, seccomp, and volume ownership.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted/Privileged profiles, field rules, and versioned semantics.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): namespace labels, enforce/warn/audit, policy versions, and exemptions.
- [Kubernetes — Linux User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): `hostUsers`, node/runtime/storage support, and UID mappings.
- [Kubernetes — Security for Linux Nodes](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): Linux kernel isolation, LSMs, and related constraints.
- [Kubernetes — Runtime Class](https://kubernetes.io/docs/concepts/containers/runtime-class/): runtime handlers, scheduling, and resource overhead.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod UID/conditions/restarts and lifecycle evidence.
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/): restartable sidecars and `initContainers` semantics per release.
- [Kubernetes — Ephemeral Containers](https://kubernetes.io/docs/concepts/workloads/pods/ephemeral-containers/): debug containers and subresource boundaries.

### 32.2. Kubernetes API Permissions, Storage, and Policy Testing

- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): token projections, automount, API workload identities.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Binding scope, verbs, and subresources.
- [Kubernetes — Authorization](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authorization decisions and `SelfSubjectAccessReview`.
- [Kubernetes — Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/): admission workflow, defaulting/validation.
- [Kubernetes — Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/): CEL-based policies where supported by the target platform.
- [Kubernetes — API Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): evidence, policy stages, request privacy.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): token/Secret access, volumes, confidentiality.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): `emptyDir`, `hostPath`, projected, `subPath`, `volumeMount` semantics.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC modes, CSI backends, and access scopes.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI enforcement, ingress/egress boundaries.
- [Kubernetes — API Conventions](https://github.com/kubernetes/community/blob/master/contributors/devel/sig-architecture/api-conventions.md): API field/defaulting design context.

### 32.3. Linux Kernel and Docker

- [Linux man-pages — credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html): real/effective/saved/fs UID/GID and supplementary groups.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): permitted/effective/inheritable/bounding/ambient sets.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): PID/net/IPC/mount/user/UTS/cgroup/time namespaces.
- [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): mapping and capability scope.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering, return modes.
- [Linux man-pages — proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html): process `Uid`/`Gid`/`CapEff`/`NoNewPrivs`/`Seccomp` evidence.
- [Linux man-pages — proc_pid_mountinfo(5)](https://man7.org/linux/man-pages/man5/proc_pid_mountinfo.5.html): mount namespace/filesystem metadata.
- [Docker Engine — Security](https://docs.docker.com/engine/security/): runtime/daemon/security and userns concepts.
- [Docker — Rootless Mode](https://docs.docker.com/engine/security/rootless/): daemon without host root per supported mode.
- [Docker — User Namespace Remapping](https://docs.docker.com/engine/security/userns-remap/): host/container UID mapping differences.
- [Docker — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): formatted resource metadata inspection.
- [AppArmor](https://apparmor.net/): AppArmor policy framework.
- [SELinux Project](https://selinuxproject.org/): mandatory access control and file/process labeling.

### 32.4. Policy-as-Code, Supply Chain, and Container Security

- [Kyverno — Documentation](https://kyverno.io/docs/): Kubernetes policy validation/mutation/generate/background capabilities per version.
- [OPA Gatekeeper](https://open-policy-agent.github.io/gatekeeper/website/docs/): Kubernetes admission constraints, auditing, and policy composition.
- [Open Policy Agent](https://www.openpolicyagent.org/docs/latest/): rule evaluation and policy-as-code concepts.
- [Conftest](https://www.conftest.dev/): static test framework for structured configs.
- [Trivy — Configuration Scanning](https://trivy.dev/latest/docs/scanner/misconfiguration/): misconfiguration scanner concepts and versioned policy checks.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): container image/runtime/host/orchestrator security considerations.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Pod hardening, RBAC, and policy review.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): privileges, daemon socket, non-root, and mounts.
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes): node/control-plane security baseline review.
- [SLSA](https://slsa.dev/): software supply-chain integrity/provenance.
- [Sigstore](https://docs.sigstore.dev/): artifact signing and verification.
- [Falco](https://falco.org/docs/): runtime threat detection, distinct from admission/static validation.
- [Tetragon](https://tetragon.io/docs/): eBPF-based runtime process/kernel observability, with version/guest limitations.

### 32.5. Glossary

| Term | Meaning |
|---|---|
| **Image USER** | Default identity declared in OCI image config |
| **runAsUser/runAsGroup** | Kubernetes-requested UID/GID for running the process |
| **runAsNonRoot** | Runtime/kubelet constraint disallowing root per semantics |
| **Supplementary groups** | Additional groups affecting DAC/file access |
| **fsGroup** | Group used to assist volume ownership/access per semantics |
| **Linux capability** | Fine-grained kernel privileges split from traditional root |
| **NoNewPrivs** | Linux flag restricting privilege escalation transitions via exec |
| **Privileged** | Container runtime privilege mode with broad host attack surface |
| **Seccomp** | Syscall filter for processes |
| **AppArmor/SELinux** | Linux Security Modules and mandatory access controls |
| **Read-only rootfs** | Blocks writes to rootfs writable layer; does not block all mounted volumes |
| **HostPath** | Kubernetes volume mounting a host path into a Pod |
| **Read-only mount** | Mount restricting writes by that consumer; does not validate backend isolation |
| **PVC/CSI** | PersistentVolumeClaim / storage driver and backend authorization |
| **Linux namespace** | Kernel mechanism isolating processes' views of resources |
| **Kubernetes Namespace** | Scope for API/RBAC/resource objects; has no separate guest kernel |
| **hostPID/hostNetwork/hostIPC** | Pod shares the corresponding namespace of the host node |
| **shareProcessNamespace** | Shares the PID namespace across containers within a Pod |
| **User namespace/hostUsers** | UID/GID mapping boundary; does not create a separate kernel |
| **Rootless** | Daemon/runtime executing without host root where supported |
| **RuntimeClass** | Kubernetes selector for a Pod's CRI runtime handler |
| **ServiceAccount/RBAC** | Kubernetes workload API identity and authorization |
| **Cloud IAM** | Provider identity/permissions independent of Kubernetes RBAC |
| **Rendered manifest** | Actual resource output after Helm/Kustomize/template expansion |
| **Admission** | API policy/defaulting/mutation/validation prior to persistence |
| **Drift** | Divergence between approved spec and actual persisted/runtime state |
| **Negative test** | Test verifying forbidden input is rejected by policy |
| **Evidence provenance** | Source/time/version/identifiers of a validation record |
| **PASS_CONFIG** | Static configuration evidence meets policy within scope |
| **PASS_RUNTIME** | Effective state observed from a trusted source |
| **NEEDS_REVIEW** | Missing data or unresolved context/version |
| **NOT_TESTED** | Validation phase/feature not yet executed |

**Source note:** None of the links above verify that any specific cluster enables seccomp, user namespaces, LSMs, or blocks `hostPath`. Real compliance reporting requires versions, actual configurations, and telemetry from the managed environment.

### 32.6. Final Workload Report Template

```yaml
# SYNTHETIC SECURITY VALIDATION RECORD; no production test was performed.
review_id: SECVAL-KNOWLEDGE-003
module: DEVSECOPS_CONTAINER_SECURITY
workload:
  kind: Deployment
  namespace: security-lab
  name: orders-api
  image_digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
platform:
  os: linux
  kubernetes_version: "VERIFY_TARGET_VERSION"
  runtime: "VERIFY_CRI_HANDLER"
checks:
  user:
    run_as_non_root: PASS_CONFIG
    numeric_uid: PASS_CONFIG
    effective_runtime_uid: NOT_TESTED
    supplementary_groups: NEEDS_REVIEW
  permissions:
    privileged: PASS_CONFIG
    drop_all_capabilities: PASS_CONFIG
    allow_privilege_escalation: PASS_CONFIG
    seccomp: PASS_CONFIG
    effective_capabilities: NOT_TESTED
  mounts:
    readonly_rootfs: PASS_CONFIG
    hostpath_absence: PASS_CONFIG
    writable_paths: PASS_CONFIG
    pvc_backend_acl: NEEDS_REVIEW
    effective_mounts: NOT_TESTED
  namespaces:
    host_pid_ipc_network: PASS_CONFIG
    actual_kernel_namespaces: NOT_TESTED
    user_namespace_support: NEEDS_REVIEW
  identity:
    service_account_token: PASS_CONFIG
    kubernetes_rbac: NEEDS_REVIEW
    cloud_iam: NEEDS_REVIEW
admission_negative_tests: NOT_TESTED
runtime_attestation: NOT_TESTED
privacy_review: NEEDS_REVIEW
decision: HOLD_PENDING_EVIDENCE
required_evidence:
  - effective-process-uid-gid-capabilities
  - runtime-mount-and-namespace-observation
  - serviceaccount-and-cloud-iam-least-privilege
  - storage-backend-authorization
  - admission-negative-tests-on-sandbox
owner: platform-security
status: NEEDS_REVIEW
```

The values in this record merely illustrate how to **store an incomplete validation result**. Never edit `NOT_TESTED` to PASS to clear a release gate, and never export raw credentials or sensitive mount metadata into shared tickets.

## Summary

**Automated validation of users, privileges, mounts, and namespaces** means checking multiple distinct yet interconnected boundaries. A UID 10001 process can still hold Linux capabilities, API tokens, cloud IAM grants, or a writable PVC; a read-only rootfs does not protect every volume; a Kubernetes Namespace does not create a separate host kernel; and `RuntimeDefault` holds full meaning only when the runtime/kernel actually applies the profile.

A trustworthy DevSecOps pipeline executes **threat model/workload class definition → final image and rendered manifest inspection → scanning all app/init/ephemeral containers → checking user/caps/seccomp/LSM/mounts/host namespace flags → auditing SA/RBAC/cloud IAM → positive/negative admission tests → collecting runtime UID/GID/caps/mount/namespace evidence → monitoring drift/coverage → storing reports with owners and exception expiries**.

**Success is not a sea of green dashboard tiles.** Success means every verdict carries *source, scope, timestamp, meaning, and evidence*; missing fields remain `NEEDS_REVIEW`/`NOT_TESTED`; false positives and compatibility are resolved safely; and access to hosts or sensitive data is minimized to genuine need. When gates are validated in the right environments, organizations gain an accurate, auditable basis for release decisions and incident response.
