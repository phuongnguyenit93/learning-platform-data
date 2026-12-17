# SecurityContext at the Pod and Container Levels

> **Chapter:** Pod Protection  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Context:** A container may run from an image that has been scanned for CVEs, has an SBOM, is signed, and is pulled from a trusted registry, yet still pose risks if the process runs as root, holds excessive Linux capabilities, is allowed to escalate privileges, writes arbitrarily to the root filesystem, or uses host resources. Kubernetes **SecurityContext** allows defining part of the security attributes at both the Pod level and individual container level to reduce privileges when the workload runs.

## Learning Objectives

After this lesson, learners can:

1. Distinguish between `PodSecurityContext` and `Container.securityContext`; know which fields apply at the Pod level and which can only be configured at the container level.
2. Explain the inheritance and override behavior of `runAsUser`, `runAsGroup`, `runAsNonRoot`, `seccompProfile`, and fields with the same name at both levels.
3. Configure non-root UID/GID, `fsGroup`, supplementary groups, and volume permissions according to the principle of least privilege.
4. Use `capabilities.drop: ["ALL"]`, add only the capabilities actually needed, and set `allowPrivilegeEscalation: false` and `privileged: false`.
5. Distinguish `readOnlyRootFilesystem` from volume write permissions; design dedicated scratch spaces with quotas.
6. Apply seccomp, AppArmor, SELinux, safe sysctls, and options appropriate for the operating system/container runtime.
7. Combine SecurityContext with Pod Security Admission, RBAC, admission policies, NetworkPolicy, secrets, and node hardening.
8. Practice with Docker and Kubernetes sandboxes, testing both allowed and denied behaviors, and explain the limitations of each test.

**Scope:** Examples focus on Linux containers in Kubernetes. Some fields depend on the Kubernetes version, kernel, container runtime, CNI/CSI, or provider policies. Before applying, check the API version and documentation of the cluster in operation. Do not use experimental manifests in production.

## 1. What Problem Does SecurityContext Solve?

A container is not a virtual machine with its own kernel. On Linux, processes inside a container share the node's kernel and are constrained by namespaces, cgroups, capabilities, seccomp, LSMs (AppArmor/SELinux), mount flags, and runtime configuration. If a workload receives excessive privileges, an application bug or RCE can escalate into:

- Reading or modifying data beyond what is needed, including files in volumes mounted into the Pod.
- Spawning child processes with higher privileges or exploiting excessive Linux capabilities.
- Accessing host namespaces, devices, or system paths when combined with dangerous configurations.
- Overwriting binaries/configuration, establishing persistence, or filling up the filesystem.
- Calling unnecessary syscalls that expand the kernel attack surface.

SecurityContext helps **limit process privileges and how the container sees the filesystem/kernel**. It is one layer of defense in depth; it does not by itself verify images, grant application identities, block network traffic, or protect all host resources.

~~~mermaid
flowchart TB
    P["Pod spec"] --> PS["PodSecurityContext<br/>UID/GID, fsGroup,<br/>seccomp, sysctls"]
    P --> C1["Container A securityContext"]
    P --> C2["Container B securityContext"]
    PS --> E["Effective runtime settings"]
    C1 --> E
    C2 --> E
    E --> L["Linux process identity<br/>capabilities / LSM / seccomp"]
    E --> M["Rootfs + volume mounts<br/>RO/RW + ownership"]
    L --> R["Reduced runtime privileges"]
    M --> R
    A["Pod Security Admission<br/>RBAC / admission policy"] --> P
~~~

## 2. Two Configuration Levels: Pod and Container

Kubernetes has two configuration locations:

- `spec.securityContext`: **PodSecurityContext**, which sets shared defaults for containers in the Pod for fields supported at the Pod level.
- `spec.containers[].securityContext`: **ContainerSecurityContext**, configured per container; some fields exist only at the container level.

A Pod may consist of an application container, sidecars, and init containers. All of those containers must be reviewed; hardening the main container while leaving a sidecar running privileged or mounting a host path still creates risk.

### 2.1. Common Fields

| Field | Pod level | Container level | Meaning |
| --- | --- | --- | --- |
| `runAsUser` | Yes | Yes | Process UID |
| `runAsGroup` | Yes | Yes | Process primary GID |
| `runAsNonRoot` | Yes | Yes | Require the process not to run as UID 0 |
| `seLinuxOptions` | Yes | Yes | SELinux process/file labels according to the environment |
| `seccompProfile` | Yes | Yes | Syscall profile; container configuration can override Pod |
| `appArmorProfile` | Depends on API/version support | Yes in supported versions | AppArmor profile |
| `fsGroup` | Yes | No | Supplementary group and volume permissions as supported by the volume/driver |
| `supplementalGroups` | Yes | No | Supplementary GIDs for processes in the Pod |
| `fsGroupChangePolicy` | Yes | No | Controls when volume permissions are handled in supported cases |
| `sysctls` | Yes | No | Kernel parameters permitted by node/cluster policy |
| `capabilities` | No | Yes | Linux capabilities to add/drop |
| `privileged` | No | Yes | Broad privileged mode |
| `allowPrivilegeEscalation` | No | Yes | Controls privilege escalation capability via exec |
| `readOnlyRootFilesystem` | No | Yes | Container root filesystem is read-only |
| `procMount` | No | Yes | How `/proc` is mounted; avoid unmasked configurations |
| `windowsOptions` | Yes | Yes | Some identity attributes for Windows containers |

The list of fields and support levels may vary across Kubernetes versions. Use schema/API discovery and documentation for the actual cluster version instead of assuming every field is present in every release.

### 2.2. Inheritance and Override

When a field exists at both the Pod and container levels, the container configuration can **override** the Pod value for that container. Pod-only fields such as `fsGroup` cannot be changed for an individual container via `containers[].securityContext`.

For example: the Pod sets `runAsUser: 10001`; container A does not set `runAsUser` so it uses that default; container B sets `runAsUser: 10002`, so B's process runs with UID 10002. This is why you must inspect the **effective configuration of each container**, rather than only reading `spec.securityContext`.

**Policy note:** If Pod-level `runAsNonRoot: true` is mandatory, do not allow a container to override it to `false` without an approved exception. Admission policy must inspect all containers, initContainers, and ephemeralContainers according to organizational requirements.

## 3. Running Processes as Non-Root: runAsNonRoot, runAsUser, and runAsGroup

### 3.1. Why Is UID 0 Inside a Container Still Dangerous?

Root inside a container is generally not equivalent to unrestricted root on the host thanks to namespaces and capability restrictions, yet UID 0 still holds broad permissions within the container and can exploit misconfigurations such as privileged mode, hostPath, host namespaces, runtime sockets, or kernel vulnerabilities. Do not treat "container root is restricted" as a reason to run all applications as root.

Image design should include a non-root user and declare a stable UID/GID:

~~~dockerfile
FROM busybox:1.36

# Illustrates UID/GID only; real images must pin digest,
# scan, generate SBOM, and verify per release policy.
USER 10001:20001
WORKDIR /app
COPY --chown=10001:20001 ./app /app/
ENTRYPOINT ["/app/server"]
~~~

Kubernetes should declare explicitly:

~~~yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
  runAsGroup: 20001
~~~

- `runAsUser`: Primary UID of the process in the container.
- `runAsGroup`: Primary GID of the process.
- `runAsNonRoot: true`: Requires the runtime/kubelet not to run the process with UID 0. If the image specifies the root user or a UID that cannot be verified under runtime rules, the container may be refused startup.

Setting explicit numeric UID/GID helps make file permissions on volumes predictable and reduces reliance on usernames in `/etc/passwd`. However, ensure application directories, configuration files, and volumes have appropriate owner/group settings.

### 3.2. Do Not Confuse Image USER with Runtime Policy

Dockerfile `USER` is the image default. The runtime or Kubernetes can configure a different user. When enforcement at the cluster level is needed, enforce it via admission/Pod policy and verify at runtime rather than relying solely on the Dockerfile.

### 3.3. Supplementary Groups and fsGroup

`fsGroup` is a Pod-level attribute. It can add a group to processes and affect how Kubernetes handles permissions on supported volumes. `supplementalGroups` adds other GIDs so processes can access group-owned resources.

Example:

~~~yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 30001
    supplementalGroups:
      - 30002
~~~

Do not assume every CSI/NFS/PVC automatically runs `chown` on data to `fsGroup`. Behavior depends on the volume type and driver; `fsGroupChangePolicy` also does not control all backends. Check `id`, `stat`, ACLs, and test read/write in a sandbox before applying to real data.

## 4. Linux Capabilities: Drop All First, Add Only What Is Truly Needed

Linux capabilities split up certain privileges traditionally tied to root. A container does not need all capabilities just to run an HTTP server on a high port. Common configuration:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
~~~

If the application has a verified requirement, **one specific capability** can be added:

~~~yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
~~~

`NET_BIND_SERVICE` may be required in some configurations to bind privileged ports below 1024; applications listening on high ports usually do not need it. Kernel/container runtime and `ip_unprivileged_port_start` settings can affect actual requirements, so measure instead of adding out of habit.

### 4.1. Capabilities Requiring Special Scrutiny

| Capability | General Risk | Handling Guidance |
| --- | --- | --- |
| `SYS_ADMIN` | Very broad; covers many kernel/mount/namespace administrative operations | Avoid granting to apps; review the architecture |
| `NET_ADMIN` | Modifies network configuration within the namespace | Grant only to approved network agents |
| `SYS_PTRACE` | Observes/controls other processes within permitted scope | Do not grant to regular applications |
| `DAC_OVERRIDE` | Bypasses certain discretionary file permission checks | Fix owner/group/mode properly |
| `CHOWN` | Changes file owner/group within permitted scope | Provision data with proper ownership instead of granting broadly |
| `NET_BIND_SERVICE` | Binds privileged ports under system conditions | Add only if the application genuinely needs it |

`drop: ["ALL"]` is a good baseline; do not automatically add a capability because of a startup error. Investigate the specific syscall/permission, test in a sandbox, and document the exception rationale.

## 5. Preventing Privilege Escalation: privileged and allowPrivilegeEscalation

### 5.1. privileged: true Exposes a Very Large Host Surface

A privileged container is granted exceptionally broad privileges, typically holding nearly all Linux capabilities and much greater access to host devices and resources. It weakens many isolation mechanisms. A compromised privileged Pod can become an attack path against the node and co-located workloads.

Regular applications should set:

~~~yaml
securityContext:
  privileged: false
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
~~~

`privileged: false` is the API default in many cases, but stating it explicitly in policies/templates helps reviewers see the intent. Do not use privileged mode to fix permission errors or access volumes.

### 5.2. allowPrivilegeEscalation: false

This field controls `no_new_privs` for processes on Linux, limiting the ability of child processes to gain additional privileges via mechanisms such as setuid/setgid binaries or file capabilities. This is an important safeguard for non-root apps.

Kubernetes notes cases where `allowPrivilegeEscalation` **is always effectively true**, such as privileged containers or containers with `CAP_SYS_ADMIN`; therefore, setting false while still granting privileged mode or dangerous capabilities is contradictory. Reduce privileges across every layer.

### 5.3. Do Not Use Host Namespaces to Bypass Container Errors

Options such as `hostPID`, `hostIPC`, `hostNetwork`, `hostPath`, and mounting a runtime socket are not strictly inside SecurityContext, yet they strongly impact the host boundary. Pod Security Standards and admission policies must check these fields as well. Host privileges must be infrastructure exceptions with an owner, scope, and expiration, not default app configurations.

## 6. Seccomp: Restricting Syscalls a Container Can Invoke

Seccomp-BPF allows the runtime to restrict syscalls made by a process. Kubernetes supports `seccompProfile` at the Pod or container level in modern versions:

~~~yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
~~~

`RuntimeDefault` requests the default profile provided by the container runtime. The exact profile can differ between container runtimes and versions; do not assume every node has the exact same syscall allowlist.

Common types:

| Type | Meaning | When to Use |
| --- | --- | --- |
| `RuntimeDefault` | Runtime's default profile | Recommended baseline for regular workloads |
| `Localhost` | Node-managed profile at a configured path | When a custom profile is needed that has been tested and distributed uniformly |
| `Unconfined` | No seccomp profile applied via this mechanism | Avoid for regular apps; requires an approved exception |

### 6.1. Pod-Level and Container-Level Profiles

A Pod can set a shared profile; an individual container can configure its own if supported by the API/version. When a separate profile is needed for a sidecar or init container, inspect the configuration of **each container** and admission policy.

Do not hand-write a seccomp profile by denying large numbers of syscalls without observing the application. An overly strict profile can crash the app or cause hard-to-diagnose failures. The proper workflow is to inventory syscalls in a test environment, determine requirements, build the profile, run regression tests, and roll out with a canary.

### 6.2. Seccomp Does Not Replace LSMs and Capabilities

Seccomp checks syscalls; Linux capabilities restrict kernel privileges; AppArmor/SELinux enforce MAC policies by profile/label. These three layers complement each other. Do not claim `RuntimeDefault` blocks all kernel exploits or all dangerous syscalls.

## 7. AppArmor and SELinux: Mandatory Access Control

### 7.1. AppArmor

AppArmor restricts process behavior according to a profile—for example, accessible file paths, capabilities, and system operations. If the node/runtime supports it and the profile is loaded properly, you can choose `RuntimeDefault` or a `Localhost` profile depending on the Kubernetes API/version.

Example illustrating the container field in supported clusters:

~~~yaml
securityContext:
  appArmorProfile:
    type: RuntimeDefault
~~~

Do not copy a Localhost profile configuration when nodes do not yet have the corresponding profile file. If the profile is not loaded or the runtime does not support it, the policy may not take the expected effect; check the node/runtime and audit logs.

### 7.2. SELinux

SELinux attaches security labels to processes and files, controlling permissions beyond POSIX modes. `seLinuxOptions` can configure user, role, type, and level in supported environments:

~~~yaml
securityContext:
  seLinuxOptions:
    # Value is for syntax illustration only, not a universal label:
    level: "s0:c123,c456"
~~~

Do not assign arbitrary categories/levels in production. Labels must be compatible with node policy, storage backends, and how the runtime allocates MCS categories. A `Permission denied` error may come from SELinux even when UID/GID/mode look valid.

### 7.3. Verification When Using an LSM

- Verify that the kernel and runtime have AppArmor/SELinux enabled.
- Verify that the profile/label is actually applied to the process.
- Inspect audit denials on the node according to granted permissions.
- Test both allowed and denied behaviors.
- Do not disable the LSM node-wide to fix a volume or startup error.

## 8. Read-Only Root Filesystem and Controlled Writable Volumes

### 8.1. readOnlyRootFilesystem Does Not Lock Every Volume

`readOnlyRootFilesystem: true` sets the root filesystem of **one container** to read-only. It does not automatically make separately mounted volumes read-only. If a container needs to write logs/cache/tmp, mount a specific writable area with appropriate ownership and quota:

~~~yaml
containers:
  - name: app
    securityContext:
      readOnlyRootFilesystem: true
    volumeMounts:
      - name: scratch
        mountPath: /tmp
        readOnly: false
volumes:
  - name: scratch
    emptyDir:
      sizeLimit: 64Mi
~~~

In real environments, add appropriate resource requests/limits for memory and ephemeral storage. `emptyDir` has a lifecycle tied to the Pod; Pod deletion/recreation can lose data. Do not use it for business data requiring durability.

### 8.2. Classifying Data Areas

| Data Type | Typically Appropriate Handling | Controls to Consider |
| --- | --- | --- |
| Binaries and application code | Image layer, RO rootfs | Image digest, signature, ownership |
| Non-secret configuration | ConfigMap/volume RO | Integrity, update/reload |
| Secrets/certificates | Secret/CSI/projected volume RO | RBAC, rotation, encryption, no logging |
| Cache and temporary files | `emptyDir` or `tmpfs` | Quota, UID/GID, cleanup |
| Persistent data | PVC/CSI as required | Access mode, ACL, encryption, backup |
| Logs | stdout/stderr or dedicated volume by design | Retention, access, avoid containing secrets |

Do not mount a RW volume over a directory containing binaries/configs just so the application can write. Separating writable paths from executable paths reduces the chance of an attacker modifying code used by another privileged process.

### 8.3. Mount Flags and Filesystem Permissions Are Two Separate Layers

`volumeMounts[].readOnly: true` blocks writes through that mount from the corresponding container. POSIX owner/group/mode, ACLs, SELinux, and backend permissions still determine who can read the data. Another Pod with a RW mount to the same backend can modify data that the RO container still reads. Therefore, inspect **all writers**, not just the current Pod.

## 9. Sysctls and Other SecurityContext Fields

### 9.1. Sysctls at the Pod Level

`spec.securityContext.sysctls` allows setting certain kernel parameters within the appropriate namespace scope. Kubernetes distinguishes between **safe sysctls** and **unsafe sysctls**; the permitted set depends on the version, kernel, kubelet configuration, and cluster policy.

~~~yaml
spec:
  securityContext:
    sysctls:
      - name: net.ipv4.ip_unprivileged_port_start
        value: "1024"
~~~

This is a syntax example, not an optimal value for every workload. Before adding a sysctl:

1. Identify what the application needs to change and the impact on the Pod/network namespace.
2. Check whether that sysctl is considered safe by Kubernetes/runtime or requires a node allowlist.
3. Check admission policy and the node pool's kubelet configuration.
4. Check the impact on co-located Pods if the sysctl is not isolated as expected.
5. Test in a sandbox and document rollback.

Do not use sysctls to bypass capability restrictions or alter global node settings from a Pod.

### 9.2. procMount

`procMount` controls how `/proc` is mounted in the container. Setting `Unmasked` can expose additional `/proc` contents/paths and weaken protections; regular workloads should use the default. Only consider changing it for special infrastructure workloads with a clear risk assessment and policy.

### 9.3. Windows Containers

Some fields such as `windowsOptions` and `runAsUserName` apply to Windows containers; Linux concepts such as UID/GID, capabilities, seccomp, and SELinux do not apply directly. Windows HostProcess containers carry highly sensitive host privileges and require separate controls. Do not copy Linux hardening manifests to Windows without verifying the corresponding API/runtime and Pod Security policy.

### 9.4. RuntimeClass and Sandboxed Runtimes

`runtimeClassName` belongs to PodSpec, not SecurityContext. It selects a runtime handler configured on the node, such as an appropriate sandbox runtime. RuntimeClass can add isolation, but requires admission controls, node compatibility, storage/network integration, and real runtime verification. Simply setting a RuntimeClass name does not automatically install a sandbox.

## 10. Sample Manifest: Non-Root Pod with Two Containers and Dedicated Writable Space

The example below shows Pod-level defaults and container-level settings. It is a learning manifest; the image tag must be replaced with an approved digest before use in real environments.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secure-context-demo
  namespace: security-sandbox
  labels:
    app: secure-context-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          id
          printf 'app data\n' > /work/app.txt
          sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
        - name: settings
          mountPath: /config
          readOnly: true
    - name: observer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 20002
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
    - name: settings
      configMap:
        name: secure-context-settings
        defaultMode: 0444
~~~

### 10.1. How to Read the Manifest

- The Pod sets `runAsNonRoot`, default UID/GID, and seccomp `RuntimeDefault`.
- Container `app` inherits the Pod UID/GID because it does not override them; rootfs is RO, all capabilities are dropped, and writes go only to `/work`.
- Container `observer` overrides its own UID/GID, while still inheriting Pod-level `runAsNonRoot` and seccomp if there is no corresponding override. It mounts the same scratch volume in RO mode.
- `fsGroup` is Pod-level; volume ownership behavior depends on the volume type/runtime.
- `automountServiceAccountToken: false` is appropriate because the demo does not need to call the Kubernetes API.
- `settings` is a placeholder ConfigMap; it must be created before applying the manifest. ConfigMaps do not hold secrets.

**Warning:** Two containers in the same Pod share the Pod network namespace and can share volumes. A RO mount on observer does not stop app from writing; observer can read files created by app if filesystem permissions allow it. SecurityContext does not replace application-level authorization or tenant separation.

### 10.2. What Needs to Change Before Production?

1. Pin images by digest, verify signatures, provenance, and SBOM; do not use mutable tags as release evidence.
2. Replace namespace/configs and confirm actual owner/GID and file modes.
3. Add resource requests/limits, probes, NetworkPolicy, logging, and monitoring.
4. Enable Pod Security Admission or an appropriate admission policy; inspect all init/sidecar containers.
5. Add tokens/Secret/CSI mounts only if the workload needs them; restrict principals and rotation.
6. Verify seccomp/LSM compatibility with node images and runtimes.

## 11. Pod Security Admission: Enforcing a Namespace Baseline

SecurityContext is the configuration on a Pod/container; **Pod Security Standards (PSS)** define security requirement sets at the `Privileged`, `Baseline`, and `Restricted` levels; **Pod Security Admission (PSA)** is the admission controller that enforces these standards per namespace.

| Level | Purpose | Examples |
| --- | --- | --- |
| `privileged` | No PSS restrictions enforced | Managed infrastructure namespaces/exceptions |
| `baseline` | Blocks several common dangerous configurations | Non-privileged, restricts certain host namespaces/capabilities |
| `restricted` | Stricter hardening for application workloads | Non-root, seccomp, drop capabilities, no privilege escalation |

### 11.1. Labeling a Namespace

~~~bash
kubectl label namespace security-sandbox \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  pod-security.kubernetes.io/audit=restricted
~~~

This command modifies namespace labels; **run it only on a sandbox namespace you own**. Production requires an impact-assessed rollout, pinned policy versions when appropriate, and an exception process. `enforce` rejects non-compliant Pods; `warn` returns warnings to the creator; `audit` records violations in audit annotations according to PSA mechanics.

### 11.2. PSA Does Not Replace Organizational Admission Policies

PSS/PSA has a standardized scope and does not cover every requirement, such as:

- Application-specific UID/GID ranges;
- Allowing only a specific set of node pools or RuntimeClasses;
- Requiring image digests/signatures/provenance;
- Prohibiting a specific ServiceAccount or requiring workload identity;
- Checking PVC/CSI, volume ownership, or data classification;
- Controlling NetworkPolicy egress, cloud IAM, or secret access.

ValidatingAdmissionPolicy, Kyverno, Gatekeeper, or an appropriate webhook may be needed to enforce additional requirements. Check versions, failure policies, and permissions to modify policy/namespace labels.

### 11.3. RBAC and Permission to Modify Policy

Pod creators should not be permitted to downgrade a namespace from `restricted` to `privileged`, remove PSA labels, or modify admission webhooks. Restrict `patch/update namespaces`, policy administration, and exceptions. Audit all changes with an owner and expiration.

## 12. Lab A — Docker: Non-Root, RO Rootfs, and Minimal Capabilities

**Objective:** Create a container running only as non-root UID/GID, drop all Linux capabilities, enable no-new-privileges, lock the root filesystem, and allow writes only to temporary `/tmp`.

**Prerequisites:** Docker Engine on a Linux sandbox, Bash/WSL/Linux/macOS with compatible Docker CLI, permission to pull `busybox:1.36`. Docker Desktop/rootless/userns-remap may alter host file permissions; the lab does not use host bind mounts. Do not run on a production daemon or someone else's containers.

### Step 1. Check Docker Daemon and Container Name

~~~bash
docker version
docker info

if docker inspect pod-security-context-lab >/dev/null 2>&1; then
  echo "STOP: container name already exists; choose a new lab name" >&2
  exit 1
fi
~~~

### Step 2. Create Container with Restricted Configuration

~~~bash
docker create \
  --name pod-security-context-lab \
  --user 10001:20001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges=true \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1770,uid=10001,gid=20001,size=16m \
  busybox:1.36 sh -ec '
    echo "process identity:"
    id
    test "$(id -u)" = "10001"

    echo "writable scratch:"
    printf "temporary data\n" > /tmp/lab.txt
    test -s /tmp/lab.txt

    echo "read-only rootfs negative test:"
    if touch /etc/should-not-exist 2>/dev/null; then
      echo "FAIL: root filesystem accepted a write" >&2
      exit 1
    else
      echo "PASS: root filesystem is read-only"
    fi
  '
~~~

`docker create` only creates the container configuration without starting the process. `--tmpfs` creates a bounded in-memory temporary space; `--cap-drop ALL` drops capabilities; `--security-opt no-new-privileges=true` restricts privilege escalation. Docker Engine typically applies a default seccomp profile unless another profile is configured; verify per runtime/daemon rather than inferring from this command that seccomp is disabled or identical across machines.

### Step 3. Inspect Created Configuration

~~~bash
docker inspect pod-security-context-lab \
  --format 'User={{.Config.User}} ReadOnlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} Tmpfs={{json .HostConfig.Tmpfs}}'
~~~

**Expected:** user `10001:20001`, RO rootfs, CapDrop containing `ALL`, no-new-privileges, and tmpfs at `/tmp`. If inspect shows otherwise, stop and investigate the engine/version instead of assuming it is enabled.

### Step 4. Run Positive and Negative Tests

~~~bash
docker start -a pod-security-context-lab
EXIT_CODE=$?

if [ "$EXIT_CODE" -ne 0 ]; then
  echo "FAIL: container command failed; inspect runtime output" >&2
  exit "$EXIT_CODE"
fi
~~~

**Expected:** Process UID 10001; writing to `/tmp/lab.txt` succeeds; writing to `/etc` is denied. If the container stops due to a missing image, tmpfs option error, or daemon policy, that is not evidence of a successful negative test.

### Step 5. Clean Up the Lab Container

~~~bash
docker rm pod-security-context-lab
~~~

This command removes only the specific container created by the lab. Do not use `docker container prune` or `docker system prune`. Tmpfs data is lost when the container is removed.

## 13. Lab B — Kubernetes: Pod Defaults, Container Override, and PSA Restricted

**Objective:** On a dedicated `kind` cluster:

- Apply namespace PSA `restricted`.
- Use Pod-level defaults for UID/GID, non-root, fsGroup, and seccomp.
- Let container `app` inherit UID/GID; have container `observer` override with its own UID/GID.
- Allow only `app` to write to the volume; `observer` mounts RO; both have RO rootfs and drop capabilities.
- Test a privileged Pod and verify PSA rejects it on server-side dry-run.

**Prerequisites:** Docker/engine compatible with `kind`, `kubectl`, Bash/WSL/Linux/macOS, and permission to pull nodes/images. A cluster named `pod-sec-context-lab` must not already exist; do not affect other clusters.

### Step 1. Create a Temporary Cluster

~~~bash
set -euo pipefail
LAB_CLUSTER="pod-sec-context-lab"
CTX="kind-$LAB_CLUSTER"

if kind get clusters | grep -Fxq "$LAB_CLUSTER"; then
  echo "STOP: cluster already exists; use another name" >&2
  exit 1
fi

kind create cluster --name "$LAB_CLUSTER"
kubectl --context "$CTX" get nodes -o wide
~~~

All Kubernetes commands in the lab must keep `--context "$CTX"`. Double-check the cluster context before applying; do not rely on the default current context because `kind create cluster` can change kubeconfig's current context.

### Step 2. Create a Namespace with PSA Restricted Enabled

~~~bash
cat > namespace.yaml <<'YAML'
apiVersion: v1
kind: Namespace
metadata:
  name: pod-security-lab
  labels:
    owner: pod-security-context-lab
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
YAML

kubectl --context "$CTX" apply -f namespace.yaml
kubectl --context "$CTX" get namespace pod-security-lab --show-labels
~~~

This namespace belongs only to the newly created kind cluster. PSA Restricted can reject violating Pods before the scheduler places the Pod onto a node; do not use a production namespace to test negative manifests.

### Step 3. Create a Pod with Two Containers

~~~bash
cat > secure-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: secure-context-demo
  namespace: pod-security-lab
  labels:
    app: secure-context-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 20001
    fsGroup: 20001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-ec"]
      args:
        - |
          id
          printf 'app data\n' > /work/app.txt
          sleep 3600
      securityContext:
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /work
          readOnly: false
    - name: observer
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        runAsUser: 10002
        runAsGroup: 20002
        readOnlyRootFilesystem: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /shared
          readOnly: true
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 32Mi
YAML

kubectl --context "$CTX" apply --dry-run=server -f secure-pod.yaml
kubectl --context "$CTX" apply -f secure-pod.yaml
kubectl --context "$CTX" -n pod-security-lab wait \
  --for=condition=Ready pod/secure-context-demo --timeout=180s
~~~

**Expected:** PSA accepts the Pod. Container `app` inherits UID/GID `10001:20001`; `observer` uses UID/GID `10002:20002`. Pod-level `runAsNonRoot` and seccomp are inherited because the containers do not override them. Both have RO rootfs; only app mounts the volume RW.

If the Pod is rejected, read the PSA message; if it stays in Pending/ContainerCreating, inspect Events/logs to distinguish policy issues from image pull or runtime errors. Do not disable PSA to force the lab to pass.

### Step 4. Verify Effective Identity and Mount Behavior

~~~bash
kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c app -- id

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c observer -- id

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c app -- sh -ec '
    test -s /work/app.txt
    if touch /etc/blocked 2>/dev/null; then
      echo "FAIL: app rootfs writable" >&2
      exit 1
    fi
    echo "PASS: app writes scratch only"
  '

kubectl --context "$CTX" -n pod-security-lab exec secure-context-demo \
  -c observer -- sh -ec '
    test -s /shared/app.txt
    if touch /shared/observer-write 2>/dev/null; then
      echo "FAIL: observer mount unexpectedly writable" >&2
      exit 1
    fi
    if touch /etc/blocked 2>/dev/null; then
      echo "FAIL: observer rootfs writable" >&2
      exit 1
    fi
    echo "PASS: observer reads shared file but cannot write either mount"
  '
~~~

**Expected:** Distinct UID/GID per container; observer can read the file created by app if volume group/mode permit, but cannot write through the RO mount; neither container's rootfs is writable. If observer cannot read the file, check ownership/mode/`fsGroup` and runtime before concluding the RO mount is working.

### Step 5. Negative Test: PSA Rejects Privileged Container

~~~bash
cat > forbidden-pod.yaml <<'YAML'
apiVersion: v1
kind: Pod
metadata:
  name: forbidden-privileged
  namespace: pod-security-lab
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        privileged: true
        allowPrivilegeEscalation: true
YAML

if kubectl --context "$CTX" apply --dry-run=server -f forbidden-pod.yaml; then
  echo "FAIL: PSA accepted privileged Pod" >&2
  exit 1
else
  echo "PASS: PSA rejected privileged Pod"
fi
~~~

Server dry-run sends the request to the API server without creating the Pod. **The rejection output must explicitly cite a PSA/policy violation**; connection errors, RBAC errors, or the wrong context do not count as PASS. If the kind cluster/API version does not enforce PSA as expected, check the version and namespace labels before evaluating.

### Step 6. Inspect Manifest and Clean Up Cluster

~~~bash
kubectl --context "$CTX" -n pod-security-lab get pod secure-context-demo -o yaml
kubectl --context "$CTX" -n pod-security-lab describe pod secure-context-demo

# Delete only the kind cluster created by this lab.
kind delete cluster --name pod-sec-context-lab
~~~

Do not run `kubectl delete pods --all -A` or delete namespaces on a shared cluster.

## 14. Reading SecurityContext Errors and Diagnosing the Right Layer

### 14.1. Common Symptoms

| Symptom | Possible Cause | Evidence to Inspect |
| --- | --- | --- |
| Pod rejected by PSA | privileged, root, missing seccomp, allowPrivilegeEscalation, capability, or host settings violating level | API response, warning/audit annotation, namespace labels |
| Container fails to start with runAsNonRoot | Image declares UID 0 or an unverifiable user | Pod Events, image metadata, Dockerfile USER |
| App receives EACCES on write | UID/GID, mode, ACL, fsGroup, SELinux, or CSI/NFS | `id`, `stat`, mount info, driver logs |
| App receives EROFS | RO rootfs or RO volume mount | `mountinfo`, PodSpec `readOnlyRootFilesystem`, `volumeMounts.readOnly` |
| Process cannot bind port | Missing required capability or port policy/kernel setting | App error, UID/capabilities, port configuration |
| App fails after enabling seccomp | Needed syscall blocked by profile | Runtime logs, seccomp audit, syscall trace in sandbox |
| AppArmor/SELinux denial | Profile/label forbids operation | Node audit logs, profile and file labels |
| Init container fails while app container is safe | Init container has different securityContext or mounts | Check all `initContainers`, events, and logs |
| Sidecar container has high privileges | Policy checks only the main container | PodSpec for all containers, admission evaluation |
| Pod starts slowly when using fsGroup | Runtime/kubelet changing ownership of a large volume | Events, CSI docs, volume metadata, mount timing |

### 14.2. Checking Process Identity Inside a Container

~~~bash
id
cat /proc/self/status | grep -E '^(Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):'
~~~

This command shows UID/GID, supplementary groups, capability masks, `NoNewPrivs`, and seccomp status of the **current process** on Linux. Do not print the entire environment because it may contain secrets. A minimal container may lack `grep`; use an approved debug image or runtime tooling according to procedure.

### 14.3. Checking Mounts and File Permissions

~~~bash
grep -E ' /($|tmp|work|config)( |/)' /proc/self/mountinfo
stat -c 'mode=%a uid=%u gid=%g path=%n' / /tmp /work /config 2>/dev/null || true
~~~

`mountinfo` reflects the process's mount namespace. `stat` shows owner/mode visible from the container; it does not fully show ACLs, SELinux labels, or backend IAM. When needed, use `getfacl`/`ls -Z` and node audit logs per granted permissions.

### 14.4. Checking Pod and Per-Container Configuration

~~~bash
NS="security-sandbox"
POD="example-app"

kubectl get pod -n "$NS" "$POD" -o yaml
kubectl describe pod -n "$NS" "$POD"

# Inspect containers and securityContext in the Pod.
kubectl get pod -n "$NS" "$POD" -o json |
  jq '{
    podSecurityContext: .spec.securityContext,
    containers: [
      .spec.containers[] |
      {name, securityContext, volumeMounts}
    ],
    initContainers: [
      .spec.initContainers[]? |
      {name, securityContext, volumeMounts}
    ],
    ephemeralContainers: [
      .spec.ephemeralContainers[]? |
      {name, securityContext, volumeMounts}
    ]
  }'
~~~

This command only reads the API object. Compare the Pod template in Deployment/Job with the running Pod because admission mutation, rollouts, and controllers can produce a configuration different from the manifest being viewed.

### 14.5. Investigation Workflow Without Weakening Protections

1. Determine whether the error occurred at **admission**, **scheduling**, **container startup**, or **process runtime**.
2. Read the API response, Pod Events, and logs of the exact container; do not look only at the overall Pod status.
3. Compare Pod-level and container-level SecurityContext to find overrides.
4. Check UID/GID, capabilities, `NoNewPrivs`, seccomp/LSM, and mount flags at runtime.
5. Check owner/mode/ACL/SELinux/CSI if the error involves a volume.
6. Test a minimal change in a sandbox; keep negative tests intact.
7. Request an exception with an owner, rationale, scope, and expiration only if the application genuinely needs an additional privilege.

Do not fix errors by switching the app to root, enabling privileged mode, adding `SYS_ADMIN`, disabling seccomp/LSM node-wide, or setting volume permissions to `0777`.

## 15. CI/CD and Admission: Check Every Container, Not Just Pod-Level Defaults

### 15.1. Checks to Automate

- `runAsNonRoot: true` is required at the Pod or container level per policy; no unauthorized container overrides.
- Numeric UID/GID is declared or the image user is verified; never run as UID 0.
- `allowPrivilegeEscalation: false` and `capabilities.drop: ["ALL"]`; allow only approved capability exceptions.
- `privileged` is disabled; check hostPID/hostIPC/hostNetwork/hostPath and runtime sockets separately.
- `seccompProfile` is `RuntimeDefault` or an approved `Localhost`; avoid `Unconfined`.
- AppArmor/SELinux profiles are checked against node OS/runtime; do not specify nonexistent profiles.
- `readOnlyRootFilesystem: true` for applicable workloads; writable volumes have a clear purpose, quota, and owner.
- Inspect `containers`, `initContainers`, and `ephemeralContainers`, without missing sidecars.
- Namespace enforces the appropriate PSA level; deployers do not have permission to downgrade levels or remove labels.
- Images are pinned by digest, scanned, and have SBOM and signatures/provenance; SecurityContext does not replace supply-chain verification.

### 15.2. Policy Pseudocode (Not an Applicable Manifest)

~~~text
FOR each Pod:
  REQUIRE approved namespace security level
  REQUIRE pod runAsNonRoot = true
  REQUIRE pod seccomp profile = RuntimeDefault or approved Localhost

  FOR each container, initContainer, ephemeralContainer:
    REQUIRE privileged != true
    REQUIRE allowPrivilegeEscalation = false
    REQUIRE capabilities.drop includes ALL
    REQUIRE runAsNonRoot != false
    DENY unapproved capability additions
    REQUIRE readOnlyRootFilesystem = true unless approved exception
    REVIEW writable volume mounts and host resources

  DENY host namespaces, unapproved hostPath and runtime sockets
  REQUIRE image digest/signature policy
  AUDIT policy exceptions with owner and expiry
~~~

This is review logic. Syntax and access to `ephemeralContainers`/fields depend on the admission engine/API version. Pod Security Admission enforces PSS; custom requirements such as mandatory RO rootfs or specific UIDs require additional policies.

### 15.3. Reviewing Policies and Exceptions

A good exception must include:

- Workload owner and service owner;
- Specific privilege, syscall/operation, or volume path required;
- Reason why a less-privileged design cannot be used;
- Scope limited to container/namespace/node pool, not cluster-wide;
- Expiration date and approver;
- Tests proving the privilege cannot expand beyond the requirement;
- A plan to retire the exception once the application is fixed.

Do not grant broad exceptions such as `privileged=true` for an entire namespace just because one DaemonSet requires host privileges. Separate namespaces, node pools, and service accounts for special infrastructure components.

## 16. SecurityContext Acceptance Checklist

| Item | PASS Condition | Evidence |
| --- | --- | --- |
| Pod identity | `runAsNonRoot` and UID/GID per policy | PodSpec + `id` at runtime |
| Container override | No container/init/ephemeral container weakens privileges without authorization | Rendered manifest + API object |
| Capabilities | Drop ALL; additions justified | PodSpec + `/proc/self/status` |
| Privilege escalation | `allowPrivilegeEscalation: false` | PodSpec + `NoNewPrivs` |
| Privileged | Disabled for regular applications | Admission test |
| Seccomp | RuntimeDefault or approved Localhost profile | PodSpec + runtime/node evidence |
| AppArmor/SELinux | Supported profile/label actively enforcing | Node audit/profile state |
| Root filesystem | RO for applicable workloads | PodSpec + negative write test |
| Volume mounts | RW only on necessary paths; correct owner/quota | Mount inventory + positive/negative tests |
| fsGroup | Appropriate group and supported by driver | `id`, `stat`, CSI documentation |
| Sysctls | Only safe/allowlisted sysctls | PodSpec + node policy |
| Host access | No unapproved host namespaces/paths/sockets | Admission and PodSpec review |
| PSA | Namespace enforces appropriate level, labels protected | Namespace labels + denied test |
| RBAC | Developers cannot downgrade policy/namespace labels | `kubectl auth can-i` + audit |
| Image | Digest, scan, SBOM, signature/provenance | Release gate evidence |
| Runtime visibility | Auditing for process/capability/LSM/volume denials | Logs/alerts/runbook |
| Exception | Has owner, scope, expiration, and review | Approval record |

**Completion Criteria:** Learners can explain Pod defaults and container overrides; demonstrate non-root processes, minimal capability sets, no-new-privileges, RO rootfs, and proper volume mounts; verify PSA rejects privileged configurations; and understand that SecurityContext does not replace RBAC, NetworkPolicy, IAM, image verification, or node hardening.

## 17. Self-Assessment Questions

**Question 1.** Pod-level `runAsUser: 10001`, container-level `runAsUser: 10002`. Which UID does the process in that container run with?

**Question 2.** Can `fsGroup` be set inside `containers[].securityContext`? Why or why not?

**Question 3.** Does `runAsNonRoot: true` automatically change Dockerfile USER or grant volume write permissions?

**Question 4.** Why should all capabilities be dropped (`drop: ALL`) before adding an individual capability?

**Question 5.** Can `allowPrivilegeEscalation: false` be relied upon as false when a container is privileged or has `CAP_SYS_ADMIN`?

**Question 6.** Does `readOnlyRootFilesystem: true` make a RW PVC mount read-only?

**Question 7.** Does `seccompProfile: RuntimeDefault` guarantee the exact same syscall allowlist across every container runtime?

**Question 8.** Does Pod Security Admission Restricted require a read-only root filesystem?

**Question 9.** How can a privileged sidecar in a Pod undermine the hardening of the app container?

**Question 10.** If an app cannot write to `/work`, which layers should be checked before adding `CHOWN` or `DAC_OVERRIDE`?

**Question 11.** A Pod has `automountServiceAccountToken: false` but has an explicit projected token volume. Does it have a token?

**Question 12.** Should SELinux/AppArmor be disabled node-wide so a container can start?

**Question 13.** At which level are `sysctls` configured, and why should unsafe sysctls not be added arbitrarily?

**Question 14.** Why must `initContainers` and `ephemeralContainers` be checked in policy?

### Suggested Answers

1. UID 10002, because the container-level value overrides the Pod-level value for that container.
2. No. `fsGroup` is a PodSecurityContext field and affects groups/volumes at the Pod scope.
3. No. It requires the process not to run as UID 0; write permissions still depend on volume mounts, owner/group/ACLs, and the driver.
4. To remove unnecessary privileges and grant only the minimal capability with justification.
5. No. Privileged mode or `CAP_SYS_ADMIN` can cause `allowPrivilegeEscalation` to take effect as true.
6. No. It locks the rootfs; RW volumes remain writable unless that mount is set to RO or filesystem permissions block writes.
7. No. The RuntimeDefault profile is provided by the runtime and can vary by runtime/version.
8. No. RO rootfs is recommended hardening, but it is not a universal requirement of PSS Restricted.
9. A privileged sidecar shares Pod network/volumes depending on configuration and can reach host resources; policies must check every container.
10. Check UID/GID, mode/ACL, mount RO/RW, fsGroup/CSI, SELinux, and volume ownership first.
11. Potentially yes. `automountServiceAccountToken: false` disables automatic mounting; an explicit projected volume still supplies a token.
12. No. Investigate the denial and adjust the specific profile/label in a sandbox.
13. Pod-level. Unsafe sysctls can affect host or node policies and are allowed only when explicitly permitted by the cluster.
14. They are also container workloads within the Pod and can receive dangerous privileges or mounts if overlooked.

## 18. References

- [Kubernetes — Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container fields, UID/GID, fsGroup, capabilities, and seccomp.
- [Kubernetes API — SecurityContext](https://kubernetes.io/docs/reference/kubernetes-api/workload-resources/pod-v1/#security-context): Schema and field scope per API.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce, warn, audit, and namespace labels.
- [Kubernetes — Linux Kernel Security Constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): seccomp, AppArmor, and SELinux.
- [Kubernetes — Safe and Unsafe Sysctls](https://kubernetes.io/docs/tasks/administer-cluster/sysctl-cluster/): sysctl scope and allowlists.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, projected volumes, and mount permissions.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): token mounting and workload identity.
- [Docker — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/): user, capabilities, and security options.
- [Docker — Run containers as a non-root user](https://docs.docker.com/engine/containers/run/#user): process identity.
- [Docker — Read-only containers](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, tmpfs, and runtime flags.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capabilities.
- [Linux man-pages — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): syscall filtering.
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/): sandbox cluster used in the lab.

**Core Takeaway:** SecurityContext sets **execution privileges for processes at the right scope**: Pod-level defaults maintain consistency, while container-level overrides are used only with justification. Run non-root, drop capabilities, block privilege escalation, apply appropriate seccomp/LSM, set rootfs to RO, and open only necessary writable volumes. Then verify **effective runtime settings**, combine with PSA/admission and RBAC, and maintain image verification, network/storage controls, and monitoring. Never treat a single SecurityContext field as a guarantee of safety for the entire Pod or node.
