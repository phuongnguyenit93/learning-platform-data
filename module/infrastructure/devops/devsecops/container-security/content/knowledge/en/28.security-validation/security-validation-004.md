# Testing Seccomp, Capabilities, and File Write Permissions

A container running with `runAsNonRoot: true` **is not automatically safe**: the process can still hold unnecessary capabilities, invoke dangerous syscalls, write to sensitive filesystem areas, or abuse overly permissive volumes/mounts. Conversely, a Pod declaring `seccompProfile: RuntimeDefault`, `capabilities.drop: ["ALL"]`, and `readOnlyRootFilesystem: true` in YAML is **also insufficient to prove those controls are actually enforced**. You must combine configuration checks, runtime introspection, benign allow/deny behavior tests, and evidence recording to avoid "paper compliance."

The lesson **"Testing Seccomp, Capabilities, and File Write Permissions"** belongs to the **Security Validation** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module. The module spans the container security lifecycle from image design, CVE/SBOM scanning, and registries to Linux privileges, Secrets, Kubernetes Pod policies, runtime monitoring, and incident response. This lesson focuses deeply on three runtime restriction layers in **Linux containers**: syscall filtering via seccomp, kernel privileges via Linux capabilities, and write permissions across root filesystems and mounts/volumes. Additional controls such as non-root UIDs, no-new-privileges, SELinux/AppArmor, RBAC, and admission are included to interpret test outcomes in the right context.

> **Principle:** test across three layers: **desired state → effective state → behavior**. YAML/CLI flags express *intent*; `/proc/self/status` and runtime metadata help verify *effective state*; a harmless test with expected allow/deny outcomes helps prove *behavior*. Never infer "fully protected" from a single `grep Seccomp` or an unexplained `Permission denied` error.

**Lab safety:** run commands only on an **approved sandbox** Docker host or Kubernetes namespace. Never use `--privileged`, disable seccomp with `unconfined` for comparison, mount `docker.sock`/`/proc`/`/sys` from the host, grant `CAP_SYS_ADMIN`, run exploit code, or attempt to access real credentials. Commands containing image placeholders may be executed only after learners substitute an **approved, digest-pinned** image known to include the needed utilities. Never alter cluster-wide policies or node configs in the lab. Every file-creation test uses distinct names inside the test namespace/container, and cleanup deletes only lab resources after evidence is collected.

## Learning Objectives

After this lesson, learners can:

1. Explain how seccomp works (modes, filters, syscalls, errno), limitations of `RuntimeDefault`, and the gap between configured policy and runtime enforcement.
2. Read `Seccomp`, `Seccomp_filters`, `CapInh`/`CapPrm`/`CapEff`/`CapBnd`/`CapAmb`, and `NoNewPrivs` in `/proc/self/status`.
3. Explain Linux capabilities and why dropping `ALL` matters more than non-root alone; bound exceptions such as `NET_BIND_SERVICE`.
4. Distinguish `allowPrivilegeEscalation: false` from Linux capabilities and seccomp, understanding `no_new_privs` within its exact scope.
5. Verify `readOnlyRootFilesystem`, DAC permissions, immutable image layers, writable overlays, and writable volumes/`emptyDir`/tmpfs.
6. Design non-destructive positive/negative controls measuring both expected allow and expected deny, classifying EPERM/EACCES/EROFS accurately in context.
7. Execute repeatable Docker and Kubernetes labs without requiring host privileges or access to real data.
8. Use admission/Pod Security Standards, policy-as-code, CI, and runtime audits to confirm baselines do not drift.
9. Handle portability issues across Linux amd64/arm64, container runtimes, kernel versions, and Windows environments.
10. Produce evidence manifests, security validation matrices, and production checklists per workload.

## 1. What Is Security Validation?

### 1.1. "Configured" Differs from "Enforced"

| Layer | Question | Typical Evidence | Limitations |
| --- | --- | --- | --- |
| **Declared** | What policy does the Pod/Docker command declare? | Pod spec, Deployment template, `docker inspect` | Defaults and overrides may apply; config does not prove kernel enforcement |
| **Effective** | What runtime state does the process have? | `/proc/self/status`, container runtime/CRI metadata | Reveals filter mode/capability masks, not yet whether specific syscalls/paths are blocked |
| **Behavioral** | Do harmless operations succeed/fail as expected? | Expected allow/deny tests, exit codes, errno, audits | A single test checks one case; does not prove all attack paths are blocked |
| **Operational** | Is the policy sustained across all nodes/restarts/releases? | CI, admission logs, runtime monitoring, drift alerts | Requires scope/version/owner and periodic re-verification |

### 1.2. Three Mandatory Questions for Every Test

1. **What should be allowed?** For example, the app can write to the `/work` volume.
2. **What must be denied?** For example, writing to the root filesystem outside writable mounts, or invoking a syscall blocked by a specific profile.
3. **How do you confirm the cause of denial?** Correlate same user, mount mode, seccomp profile, capability sets, and syscall/errno to avoid confusing `EACCES` (DAC) with `EROFS` (read-only mount).

### 1.3. Never Turn Validation into an Isolation-Breaking Attempt

Labs test **harmless** actions such as reading `/proc/self/status`, creating a probe file in the container's `/tmp`, or verifying runtime policy. Never attempt container escapes, privileged mounts, token access, kernel exploits, breaking cgroups, or downloading suspicious binaries. Invasive syscall-specific tests belong to security engineering on isolated runners with approved policies and owners.

## 2. Three Control Layers and the Kernel's Role

~~~mermaid
flowchart TB
  APP["Application process inside container"]
  USER["UID/GID, DAC, file/mount permissions"]
  CAPS["Linux capabilities + no_new_privs"]
  SECC["seccomp syscall filters"]
  VFS["VFS + read-only root mount, writable volumes"]
  KERNEL["Linux host kernel"]
  APP --> USER
  APP --> CAPS
  APP --> SECC
  APP --> VFS
  USER --> KERNEL
  CAPS --> KERNEL
  SECC --> KERNEL
  VFS --> KERNEL
~~~

Seccomp filters/restricts **syscalls**, without understanding business intent or all pathnames. Capabilities partition traditional root kernel privileges. `readOnlyRootFilesystem` prevents writes to the **root filesystem mount**, but does not lock down separate volumes or networks. UID/GID, DAC, SELinux/AppArmor, container namespaces, cgroups, admission, host hardening, and RBAC are distinct layers—never interchangeable.

### 2.1. Why Combine Them?

| Threat | Seccomp | Capabilities | Read-Only Rootfs | Complementary Controls |
| --- | --- | --- | --- | --- |
| Process invokes sensitive syscall | Restricts syscalls per profile | May be kernel privilege prerequisite | Not directly | Runtime audit, LSM, app hardening |
| Process attempts kernel privilege use | Can restrict syscall paths | Drops unneeded capabilities | Not directly | Non-root UID, no-new-privileges |
| Process modifies app binary/config in image rootfs | Not primary path control | Partial via DAC overrides | Blocks writes on rootfs | File integrity, signed images, writable mounts |
| Process writes unintended data to PVC | Unaware of mounts/paths | Does not prevent | Separate PVC remains writable | DAC/ACLs, readOnly mount, volume policy, app identity |
| Attacker executes code inside workload | Shrinks syscall surface | Shrinks privileges | Limits writes/persistence | NetworkPolicy, SA/RBAC, Secrets, detection |

### 2.2. Platform Assumptions

Commands and fields like `seccompProfile`, `capabilities`, and `readOnlyRootFilesystem` apply primarily to **Linux containers**. Kubernetes Windows containers do not support Linux seccomp/capabilities or read-only rootfs in the same way; use Windows identity/ACL/HostProcess controls. Never attach Linux-specific fields to a Windows Pod and conclude policy protects across OSes.

## 3. Seccomp: Syscall Filtering, Not an All-Powerful Sandbox

### 3.1. What Is Seccomp?

Seccomp (secure computing mode) is a Linux kernel mechanism restricting which syscalls a process can invoke. Under `SECCOMP_MODE_FILTER`, a BPF/classic-BPF program returns an action such as allow, errno, kill, trap, or log depending on the filter and kernel/libseccomp version. Container runtimes typically load the filter before starting the process. Filters are inherited by child processes; once applied, a process cannot simply remove its filter to widen privileges.

### 3.2. Seccomp Modes in `/proc/self/status`

| `Seccomp` Value | Interpretation |
| --- | --- |
| `0` | No seccomp mode applied to that process |
| `1` | Strict mode, allowing only a minimal set of syscalls |
| `2` | Filter mode; a seccomp filter is attached |

`Seccomp_filters` (when provided by the kernel) displays how many filters are attached to the process. **`Seccomp: 2` does not prove the filter is `RuntimeDefault`, does not prove syscall X is denied, and does not rule out a permissive filter.** You must inspect declared runtime profiles, node configs, and behavior where permitted.

### 3.3. Docker Default Seccomp

Docker Engine on Linux typically applies a default seccomp profile to containers depending on runtime/daemon version/config; the profile generally allowlists syscalls with a default deny/errno for syscalls lacking an allow rule. The syscall list varies across kernels, architectures, runtimes, and Docker versions. Never hardcode "every Docker version blocks syscall X"; check the actual profile or effective behavior.

### 3.4. Kubernetes Seccomp

Kubernetes supports:

- `seccompProfile.type: RuntimeDefault`: uses the container runtime's default profile for Linux containers.
- `seccompProfile.type: Localhost` with `localhostProfile`: uses a profile file located under the kubelet-permitted directory on **each node**; maintenance/distribution belongs to the platform owner.
- `seccompProfile.type: Unconfined`: applies no seccomp confinement at this layer; never use as a secure baseline.

Kubelet's `SeccompDefault` behavior depends on cluster features/configuration and version; never assume omitting `seccompProfile` means `RuntimeDefault` or `Unconfined`. **Explicitly setting `RuntimeDefault`** in manifests reduces ambiguity for validation.

### 3.5. Risk of Looking at a Single Syscall Failure

An operation returning `Operation not permitted` could result from seccomp, a missing capability, a user namespace, AppArmor/SELinux, admission/mount policies, or other kernel permissions. Concluding **seccomp** specifically blocked a syscall requires filter/audit evidence or a controlled comparison keeping all other variables constant. Never disable seccomp in production to "prove" it.

### 3.6. Configuring Seccomp in a Pod

~~~yaml
# Linux-specific Pod spec excerpt.
spec:
  os:
    name: linux
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      securityContext:
        allowPrivilegeEscalation: false
~~~

Pod-level `securityContext.seccompProfile` applies to containers that do not override it; container-level fields can override if policy permits. Admission must validate Pod and container/init/ephemeral containers per API version, not just one location.

## 4. Linux Capabilities: Kernel Privileges That Must Be Minimized

### 4.1. What Are Capabilities?

Linux splits superuser kernel privileges into **capabilities**, such as:

| Capability | Example Risk / Purpose | Assessment |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind low ports when kernel/netns requires it | May be a narrow exception, though Linux sysctl may allow unprivileged bind |
| `CAP_NET_RAW` | Raw sockets, certain network tools | Drop if app does not need it; `ping` working does not prove this capability exists |
| `CAP_NET_ADMIN` | Alter routes/firewalls/network stack | Never grant to ordinary apps |
| `CAP_SYS_PTRACE` | Inspect/attach processes per kernel checks | Dangerous when processes/namespaces share trust domain |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC file permission checks | Does not mean writing to a read-only filesystem |
| `CAP_CHOWN` | Change file ownership (`chown`) | Rarely needed by runtime apps |
| `CAP_SETUID` / `CAP_SETGID` | Alter process UID/GID within bounds | Review carefully if images contain helpers |
| `CAP_SYS_ADMIN` | Broad range of sensitive host/kernel actions | Never use as a quick fix |

This is not an exhaustive list; consult `capabilities(7)` for your actual kernel and distro. Docker/Kubernetes may grant a default set of capabilities—**never assume a non-root container automatically has `CapBnd=0`**.

### 4.2. Five Capability Sets in Linux

- **`CapInh` (Inheritable):** capabilities able to influence privileges across `exec` per rules.
- **`CapPrm` (Permitted):** capabilities the process may activate into its effective set.
- **`CapEff` (Effective):** privileges actively checked by the kernel for capability operations.
- **`CapBnd` (Bounding):** upper bound on capabilities obtainable across `exec`; not itself the active effective set.
- **`CapAmb` (Ambient):** capabilities preserved across unprivileged `exec` under specific kernel conditions.

`CapEff=0` is useful, yet does not replace checking `CapPrm`/`CapBnd`/`CapAmb` and file capabilities. Pod `capabilities.drop: ["ALL"]` or Docker `--cap-drop=ALL` should be verified via these masks after runtime startup.

### 4.3. Drop ALL Is Baseline; Add-Backs Require Justification

~~~yaml
securityContext:
  capabilities:
    drop: ["ALL"]
  allowPrivilegeEscalation: false
~~~

If an application genuinely needs to bind a low port in a restricted-port environment, consider `NET_BIND_SERVICE` under a time-bound, owner-approved, tested exception. Never add `SYS_ADMIN`/`NET_ADMIN` merely because a command returned `EPERM`; investigate the syscall, process UID, and Linux sysctls first.

### 4.4. No-New-Privileges and `allowPrivilegeEscalation`

On Kubernetes Linux, `allowPrivilegeEscalation: false` typically sets `no_new_privs`, preventing privilege gain across `execve` (such as via setuid binaries or file capabilities). It **does not strip existing capabilities** and does not replace seccomp or mount restrictions. For privileged containers or `CAP_SYS_ADMIN`, Kubernetes notes conditions where this field behaves differently than expected; admission must reject those privileged settings for standard apps.

### 4.5. Impact of Runtime UID

Running as UID 10001 typically yields zero `CapEff`, yet still requires dropping capabilities, `no-new-privs`, and proper file/mount permissions. An app needing no DAC/ownership edits, host mounts, or low-port binds when the cluster already allows unprivileged ports should avoid unnecessary exceptions.

## 5. File Write Permissions: Read-Only Rootfs Does Not Mean "Read-Only Everywhere"

### 5.1. Distinct Filesystem Layers

| Area | Example | Validation Expectation |
| --- | --- | --- |
| Image layers | Base + application files | Content-addressed layers, not directly modified |
| Container writable layer | Runtime overlay/upperdir | Writable when rootfs is mounted read-write |
| Read-only root filesystem | `readOnlyRootFilesystem: true` or Docker `--read-only` | Writes to rootfs typically fail with `EROFS` |
| Writable mount | `emptyDir`, tmpfs, PVC, RW bind mount | Writable per mount mode and DAC/ACLs |
| Read-only volume mount | `volumeMounts[].readOnly: true` | Blocks writes via that mount; does not restrict other consumers |
| Pseudo filesystems | `/proc`, `/sys`, `/dev` | Runtime applies distinct semantics/permissions |

### 5.2. Why `/tmp` Easily Causes Confusion

Many images ship `/tmp` with mode `1777`, writable when rootfs is RW. When `--read-only`/`readOnlyRootFilesystem` is enabled, `/tmp` on the rootfs becomes non-writable, breaking applications at runtime. The proper fix is adding an **explicit, bounded writable mount** such as tmpfs or `emptyDir` at `/tmp`/`/work`—not disabling read-only rootfs entirely.

### 5.3. Read-Only Rootfs Does Not Block Writes to a Writable PVC

A process with `readOnlyRootFilesystem: true` can still write to a PVC mounted `readOnly: false` if DAC/ACLs permit. That may be intended for app persistence, yet it does not prove volume file integrity. Inspect all `volumeMounts`, `subPath`, `hostPath`, CSI, mount options, and user permissions.

### 5.4. Distinguish DAC, Mount Mode, and Errno

| Symptom | Possible Cause | Further Check |
| --- | --- | --- |
| `Read-only file system` (`EROFS`) | Read-only mount | `/proc/self/mountinfo`, effective mount |
| `Permission denied` (`EACCES`/`EPERM`) | UID/GID/DAC, LSM, capabilities, seccomp, or policy | `id`, `stat`, mount options, audit |
| `No space left on device` | Storage limit, tmpfs/`emptyDir` quota, disk full | Volume limits/metrics |
| `Operation not permitted` on `chmod`/`chown` | Ownership, capability, filesystem/LSM | Effective UID/cap sets, policy |

A failed write **is insufficient to confirm `readOnlyRootFilesystem`** if the directory was already non-writable for that user. Use the **same user and same image**, comparing an RW rootfs baseline against an RO rootfs test alongside `mountinfo` and errno in a sandbox.

### 5.5. Protections Beyond Rootfs

Filesystem immutability also requires image digest pinning/signatures/provenance, non-root execution, minimal writable paths, DAC/SELinux/AppArmor, read-only Secret volumes, and auditing. Read-only rootfs **does not** prevent network egress or reading mounted secrets; never treat it as data-exfiltration defense.

## 6. Designing Reproducible Tests

### 6.1. Fix Inputs for Every Test

Each test case specifies:

- Image reference as an immutable digest of a Linux sandbox image (providing `sh`, `cat`, `grep`, `touch`, `id`).
- Runtime/CRI version, kernel, architecture, container ID or Pod UID, and node.
- UID/GID, no-new-privileges, seccomp type, capability add/drop, rootfs mount mode.
- Volume mounts and root/path permissions.
- Test command, expected output/exit code/errno, and log collection method.
- Negative control, positive control, and rollback/cleanup.

Never use `latest`, mutable tags, or unvetted images to complete labs. Learners replace `<APPROVED_IMAGE>` with the instructor-provided local or registry digest.

### 6.2. Never Rely on a Single Negative Test

| Test | Expected Allow | Expected Deny | Evidence |
| --- | --- | --- | --- |
| Seccomp | Process runs `cat`, `id`, `echo` normally | Specific syscall blocked by approved profile, if controlled test exists | `Seccomp` mode + policy ID + syscall audit/errno |
| Capabilities | Ordinary process runs without caps | `CapEff`/`CapBnd` contain no forbidden privileges | `/proc/self/status` + runtime config |
| Rootfs | Reads app config, executes binary | Writing to path writable in baseline fails after RO flag | Exit status/errno + `mountinfo` |
| Volumes | Writes to approved `/work` mount | Writes to RO mount or non-allowlisted path fail | `mountinfo`/DAC + write test |
| No-new-privileges | Non-privileged executable runs | No privilege gain across `exec` | `NoNewPrivs: 1` + approved targeted tests |

### 6.3. Separating PASS, FAIL, and UNKNOWN

**PASS:** config is right, runtime evidence matches, and scoped positive/negative behavioral tests pass. **FAIL:** mandatory policy missing, capabilities violate allowlist, rootfs is writable outside allowed mounts, or evidence confirms a forbidden syscall succeeded. **UNKNOWN:** test did not run, agent/CRI cannot read filters, arch unsupported, admission denied before runtime, or output is missing/unexplained. UNKNOWN is never PASS.

### 6.4. Recording "Why It Was Denied"

An `EROFS` writing to the root mount helps prove the read-only flag applies to that mount. An `EACCES` may be caused by a non-root UID and does not prove RO rootfs. A syscall `EPERM` could stem from dropped capabilities, seccomp, or an LSM; compare filters, audits, and capability sets before attributing cause.

### 6.5. Re-Check After Restarts, Node Changes, and New Images

Policy drift often appears when controllers spawn new Pods, image tags update, nodes run different runtimes, or namespace admission labels change. Security validation should run in CI pre-deploy, at admission during Pod creation, and at runtime/canary post-deploy.

## 7. Preparing a Safe Docker/Kubernetes Sandbox

### 7.1. Verify Context Before Running

~~~sh
# Which daemon is the Docker CLI targeting?
docker context show
docker version

# Kubernetes context and namespace: inspect only within an authorized lab.
kubectl config current-context
kubectl -n container-security-lab get pods
~~~

Stop immediately if the Docker context points to a production host or kubeconfig points to an out-of-scope production cluster. Docker daemon access grants near-host-level privileges in many setups; only authorized operators may run Docker commands.

### 7.2. Choosing a Measurement Image

Test images should:

- Be provided as `repo@sha256:<VALID_DIGEST>` or a verified local image ID.
- Contain needed utilities; never install packages into production hosts/containers.
- Contain no secrets and no host mounts.
- Require no root UID, `CAP_SYS_ADMIN`, `privileged`, or network egress.
- Support the Linux amd64/arm64 node pools used in the exercise.

If a distroless image lacks a shell/`cat`, do not alter the production image just to add tools. Use a **dedicated test image** with clear provenance and matching policy for the lab; production runtimes are verified via proper node/agent telemetry.

### 7.3. Never Access Secrets During Validation

Never run `kubectl exec -- cat /var/run/secrets/...`, dump environment variables, or read workload kubeconfigs/tokens. You need only `/proc/self/status`, selective `mountinfo`, runtime metadata, benign log probes, and Pod specs.

### 7.4. Collect Logs Before Cleanup

In Kubernetes tests, use a dedicated Pod with `restartPolicy: Never` and inspect `kubectl logs` after exit. Cleanup must occur only in the lab namespace, by an authorized learner/owner, **after** recording evidence. Never run `kubectl delete --all` or `docker system prune`.

## 8. Lab A — Docker: Observing Seccomp, Capabilities, and No-New-Privileges

### 8.1. Objective

Collect runtime evidence of a Linux process: `Seccomp`, `Seccomp_filters`, `NoNewPrivs`, and all five capability masks. This is a **state check**, not an exhaustive test of all syscall-level restrictions. Never run `privileged` or `unconfined`.

### 8.2. Prerequisites

- Docker context points to an approved **sandbox** permitting test container execution.
- Approved Linux image preloaded into the local image store, containing `sh` and `grep`.
- Replace `<APPROVED_LINUX_IMAGE>` with a real `repo@sha256:digest` or image ID.
- Do not run if using Windows container daemon mode, missing the image, or lacking permissions.

### 8.3. Status Collection Command

~~~sh
# Bash/Unix shell on sandbox machine; image preloaded before lab.
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    echo "== identity ==";
    id;
    echo "== effective process security ==";
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/self/status
  '
~~~

Never substitute an unverified image for the placeholder. Docker CLI will not accept literal `<APPROVED_LINUX_IMAGE>` in a shell because `<`/`>` are parsed as redirection; **replace it with a valid reference before running**.

### 8.4. Conditional Expected Output

~~~text
uid=10001 gid=10001 ...
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
Seccomp: 2
Seccomp_filters: <N>
~~~

This is an **idealized example**, not live output. `Seccomp: 2` appears only if the Docker daemon/runtime actually applies a filter; `Seccomp_filters` may be unsupported by older kernels or show multiple inherited filters. If values differ, record actual output and assess against runtime policy rather than altering expectations to force a PASS.

### 8.5. Interpretation

- `NoNewPrivs: 1` helps verify `no-new-privileges` is active on the process.
- `CapBnd=0` with drop ALL shows kernel privileges cannot simply be regained across `exec` via the bounding set.
- `CapEff=0`/`CapPrm=0` aligns with least privilege; confirming the entire process tree requires runtime monitoring/app behavior checks.
- `Seccomp: 2` confirms a filter is attached, but not its exact rules. Cross-check Docker/CRI configs and/or controlled syscall tests to verify profile specifics.

### 8.6. Analytical Negative Case

If `Seccomp: 0` when policy mandates filter mode, mark **FAIL** or investigate runtime/daemon config and container overrides. If `CapBnd` remains nonzero despite drop ALL, confirm the observed process belongs to the right test container, Docker context, and flags. If `NoNewPrivs: 0` despite setting true, mark fail/unknown per evidence and inspect host/runtime—never "fix" it by enabling `privileged`.

### 8.7. Passing Criteria

Record image digest, Docker Engine version, host OS/arch, complete masks, and timestamp; `CapBnd`/`CapEff` zero, `NoNewPrivs` accurate, and seccomp filter enabled per policy. Never include `/proc/self/environ` or credentials in evidence.

## 9. Lab B — Docker: Verifying Write Denial and Writable tmpfs

### 9.1. Objective and Method

Run three probes using the **same image, same UID, and same capability/no-new-privileges baseline**:

1. Default RW rootfs: harmless file write in `/tmp` expected to succeed (control).
2. RO rootfs with no `/tmp` mount: identical operation must fail.
3. RO rootfs + tmpfs at `/tmp`: write succeeds on the mount, while rootfs remains RO.

This isolates `--read-only` far better than trying to write `/etc` under a non-root UID (which can always return `EACCES`).

### 9.2. Verifying Image Conditions

The lab image must have `/tmp` on the **root filesystem** with permissions allowing UID 10001 to write when mounted RW (typically `1777`), and no default volume overriding `/tmp`. A Dockerfile `VOLUME /tmp` or runtime auto-mounted `/tmp` will invalidate test #2. Instructors must inspect image metadata and confirm the directory beforehand.

### 9.3. Positive Control — RW Rootfs (Lab Only)

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  <APPROVED_LINUX_IMAGE> sh -ec '
    id;
    touch /tmp/secval-write-probe;
    test -f /tmp/secval-write-probe;
    echo "PASS: /tmp is writable in RW control"
  '
~~~

This is **not** a recommended production security config; it is strictly a positive control in a disposable sandbox. No host mounts and no writes outside the container occur.

### 9.4. Negative Control — RO Rootfs Without tmpfs

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    if touch /tmp/secval-write-probe 2>/dev/null; then
      echo "FAIL: wrote to /tmp even though no writable mount is expected";
      exit 1;
    fi;
    echo "PASS: root filesystem write blocked"
  '
~~~

If an image defines `VOLUME /tmp` or the Docker runtime attaches a writable mount there, the command may **not fail**—a real finding requiring `docker inspect`/`mountinfo` review rather than ignoring it. Redirecting to `/dev/null` uses the normal pseudo-device and does not write to rootfs.

### 9.5. Restoring Legitimate Functionality with Explicit tmpfs

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m,mode=1777 \
  <APPROVED_LINUX_IMAGE> sh -ec '
    touch /tmp/secval-write-probe;
    test -f /tmp/secval-write-probe;
    echo "PASS: explicitly mounted tmpfs writable";
    grep " /tmp " /proc/self/mountinfo || true
  '
~~~

`/proc/self/mountinfo` output typically shows the tmpfs mount (layout depends on kernel/runtime). Because `tmpfs` is size-limited, tests must not create large files. Never mount host paths, PVCs, or Secrets to test.

### 9.6. Interpreting Control Results

| Case | Rootfs Mode | `/tmp` Mount | Write in `/tmp` | Conclusion |
| --- | --- | --- | --- | --- |
| A | RW | None | PASS expected | Proves UID/image can write so the test is meaningful |
| B | RO | None | DENY expected | Proves RO rootfs on this write path, if `mountinfo` confirms |
| C | RO | tmpfs RW | PASS expected | App has minimal writable path; rootfs does not become RW |

Never treat a failure in Case A as PASS: without the positive control, Case B could fail due to DAC rather than RO. Never treat writes in Case C as a bypass when tmpfs is an **approved** mount.

### 9.7. Passing Criteria

All three cases record actual exit status/output, matching image/UID/caps/seccomp runtime, rootfs/mount evidence, and clear causal explanation. Otherwise record FAIL/UNKNOWN; never modify host files to force tests to pass.

## 10. Lab C — Docker: Checking Capability Masks and Narrow Exceptions

### 10.1. Negative Test — Drop ALL

Re-run Lab A and record all masks, especially `CapBnd`, `CapPrm`, and `CapEff`. Do not use intrusive host/network probes to "prove" `SYS_ADMIN`/`NET_ADMIN` are absent; masks are far more direct evidence of restricted scope.

### 10.2. Comparing Against an Approved Exception

In an isolated sandbox, solely to observe the effect of a narrow add-back:

~~~sh
docker run --rm --pull=never --network=none \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_LINUX_IMAGE> sh -ec '
    id;
    grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status
  '
~~~

`CapBnd` typically includes the bit for `CAP_NET_BIND_SERVICE` (capability number 10; hex mask `0000000000000400`), while `CapEff`/`CapPrm` may differ depending on non-root UID, image file caps, runtime, and `no_new_privs`. **Never treat a nonzero `CapBnd` as proof the app is actively using that privilege.**

### 10.3. Why "Bind Port 80" Is Not a Reliable Oracle

Linux allows configuring `net.ipv4.ip_unprivileged_port_start` per network namespace; in many container setups it defaults to `0`, allowing non-root processes to bind low ports **without** `CAP_NET_BIND_SERVICE`. Thus, a successful bind does not prove the capability is effective, and a failed bind does not necessarily prove it is missing. If an app genuinely needs an exception, verify the sysctl, `CapEff`, and functional service behavior in a sandbox.

### 10.4. Decoding Hex Masks

If `capsh` is available in the approved test image:

~~~sh
# Run inside a lab environment with libcap/capsh; do not install on production nodes.
capsh --decode=0x0000000000000400
~~~

Without the tool, use verified kernel capability number references and bitmask math. Never guess masks from filenames or container labels. Never run `setcap`/`chown`/`chmod` on hosts to test privileges.

### 10.5. Passing Criteria

Learners accurately contrast `drop ALL` against `drop ALL + NET_BIND_SERVICE`, distinguish `CapBnd` from `CapEff`, and explain why low-port binding is not a specific capability test. **Exceptions require an owner and justification** and must never become the default baseline.

## 11. Lab D — Testing a Self-Imposed Seccomp Filter Without Disabling Docker Default

### 11.1. Why Run an Additional Filter Test?

Checking `Seccomp: 2` confirms a filter exists, not that a specific syscall is denied. This advanced lab adds **a supplementary restrictive filter inside the test process itself**: blocking the harmless `getpid` syscall with `EPERM` while allowing other syscalls through this added layer. The container runtime's own filter **remains intact** and active; `Unconfined` is never used. The added filter vanishes when the test process exits.

### 11.2. Explicit Limitations

- **Linux x86_64 only**; syscall numbers, audit architecture constants, and ABIs are architecture-specific.
- Requires Python 3 with `ctypes`; test image must be approved and digest-pinned.
- Never apply this filter to a host process; run only inside a `--network=none --cap-drop=ALL --read-only` container.
- Kernel/container runtime may disallow `prctl(PR_SET_SECCOMP)`; if so, record **NOT EXECUTED/UNKNOWN**, not that `RuntimeDefault` is disabled.
- Proves only that **the self-attached filter** works. It does not prove Docker `RuntimeDefault` blocks `getpid` (most runtimes must allow it by default).
- Never use this code in production workloads; disposable sandboxes only.

### 11.3. Python Standard Library Program

Learners may save this in their **own lab directory** as `seccomp-self-test.py`. No lab files are created in the module; this is purely lesson content.

~~~python
#!/usr/bin/env python3
"""X86_64-only self-imposed seccomp-BPF check, isolated sandbox only."""
import ctypes as C
import errno
import platform
import sys

if platform.machine().lower() not in ("x86_64", "amd64"):
    print("SKIP: only Linux x86_64 syscall numbers supported")
    sys.exit(0)

class SockFilter(C.Structure):
    _fields_ = [
        ("code", C.c_ushort),
        ("jt", C.c_ubyte),
        ("jf", C.c_ubyte),
        ("k", C.c_uint32),
    ]

class SockFprog(C.Structure):
    _fields_ = [
        ("length", C.c_ushort),
        ("filter", C.POINTER(SockFilter)),
    ]

BPF_LD_W_ABS = 0x20
BPF_JMP_JEQ_K = 0x15
BPF_RET_K = 0x06
AUDIT_ARCH_X86_64 = 0xC000003E
SYS_GETPID_X86_64 = 39
SECCOMP_RET_ALLOW = 0x7FFF0000
SECCOMP_RET_ERRNO_EPERM = 0x00050000 | errno.EPERM
PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2

# seccomp_data: syscall number at offset 0, arch at offset 4.
# For x86_64 only: deny getpid with errno EPERM; allow all other
# calls through THIS ADDED filter. Existing runtime filters stay active.
filters = (SockFilter * 7)(
    SockFilter(BPF_LD_W_ABS, 0, 0, 4),
    SockFilter(BPF_JMP_JEQ_K, 1, 0, AUDIT_ARCH_X86_64),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO_EPERM),
    SockFilter(BPF_LD_W_ABS, 0, 0, 0),
    SockFilter(BPF_JMP_JEQ_K, 0, 1, SYS_GETPID_X86_64),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ERRNO_EPERM),
    SockFilter(BPF_RET_K, 0, 0, SECCOMP_RET_ALLOW),
)
prog = SockFprog(len(filters), C.cast(filters, C.POINTER(SockFilter)))

libc = C.CDLL(None, use_errno=True)
libc.prctl.restype = C.c_int
libc.prctl.argtypes = [
    C.c_int, C.c_ulong, C.c_void_p, C.c_ulong, C.c_ulong
]
libc.syscall.restype = C.c_long
libc.syscall.argtypes = [C.c_long]

def fail_or_skip(step):
    err = C.get_errno()
    print("UNKNOWN: " + step + " failed, errno=" + str(err))
    sys.exit(2)

if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, None, 0, 0) != 0:
    fail_or_skip("PR_SET_NO_NEW_PRIVS")
if libc.prctl(
    PR_SET_SECCOMP, SECCOMP_MODE_FILTER,
    C.cast(C.pointer(prog), C.c_void_p), 0, 0
) != 0:
    fail_or_skip("PR_SET_SECCOMP")

C.set_errno(0)
result = libc.syscall(SYS_GETPID_X86_64)
err = C.get_errno()
if result == -1 and err == errno.EPERM:
    print("PASS: self-added seccomp filter denied getpid with EPERM")
else:
    print("FAIL: unexpected getpid result", result, err)
    sys.exit(1)
~~~

### 11.4. Running in the Docker Sandbox (Approved Python Image Only)

~~~sh
# Replace <APPROVED_PYTHON_IMAGE> with a preloaded, pinned Linux x86_64 image.
# seccomp-self-test.py stays on the sandbox machine and holds no credentials.
docker run --rm -i --pull=never --network=none \
  --platform linux/amd64 \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  <APPROVED_PYTHON_IMAGE> python3 - < seccomp-self-test.py
~~~

`--platform linux/amd64` may require compatible host/builder architecture; prefer running on an actual x86_64 node/machine. Never install privileged QEMU/`binfmt` just for a lab. Some Python images omit `python3` from `PATH` or lack compatible `libc`; choose an instructor-verified image.

### 11.5. Interpreting Results

| Output | Conclusion |
| --- | --- |
| `PASS: self-added seccomp filter denied getpid with EPERM` | Self-attached filter blocked the probe syscall; runtime filter still blocks any additional syscalls |
| `UNKNOWN: PR_SET_SECCOMP failed` | Runtime/kernel/policy disallowed installing a new filter; do not infer `RuntimeDefault` is missing |
| `SKIP: only Linux x86_64...` | Different architecture; test not run |
| `FAIL: unexpected getpid result` | Test failed; inspect script/runtime and evidence without loosening seccomp |

### 11.6. Why This Does Not Certify `RuntimeDefault`

A process can attach a new filter even when the runtime baseline differs from expectations. Therefore, **combine** Lab A (`Seccomp: 2` under valid config), runtime/daemon policy evidence, and Lab D (kernel capability to enforce a specified filter), without conflating their conclusions. Verifying a specific runtime profile requires a known-good conformance suite, policy digests, and platform-security-approved syscall audits/tests.

## 12. Result Matrix Across All Three Control Layers

### 12.1. From Declaration to Enforcement

| Control | Desired | Effective Evidence | Behavioral Proof | Pitfalls to Avoid |
| --- | --- | --- | --- | --- |
| Seccomp | `RuntimeDefault` | `Seccomp` mode 2, policy/runtime ID | Approved syscall test or audit for specific rules | `Seccomp: 2` does not identify the profile |
| Capabilities | Drop ALL | `CapBnd`/`CapPrm`/`CapEff`/`Amb` masks | Targeted safe app behavior | Non-root/`CapEff=0` alone is insufficient |
| No-new-privileges | False escalation | `NoNewPrivs=1` | Controlled exec tests if needed | NNP does not drop existing caps |
| Rootfs | Read-only | `mountinfo`/root mount RO | Same-UID RW/RO positive-negative cases | DAC `EACCES` mistaken for `EROFS` |
| Writable volume | `/work` only | `VolumeMount`/`mountinfo`/DAC | `/work` writes allowed; outside mount denied | RO rootfs does not protect RW PVCs |

### 12.2. Per-Workload Result Summary

~~~text
WORKLOAD: payments-api
IMAGE: approved immutable digest
NODE: Linux amd64 / approved containerd

seccomp desired: RuntimeDefault
seccomp effective: Seccomp=2 (observed)
seccomp behavior: specific syscall test NOT EXECUTED
seccomp decision: PARTIAL / UNKNOWN for rule-level

capabilities desired: drop ALL
CapEff/CapBnd observed: 0/0
capabilities decision: PASS for tested process

no_new_privs desired: true
NoNewPrivs observed: 1
NNP decision: PASS for tested process

rootfs desired: read-only
rootfs mount/negative test: RO + deny observed
authorized /work volume positive test: writable
file-write decision: PASS for tested paths

overall: NOT FULL PASS until required seccomp rule-level evidence resolved
~~~

Never mark "overall PASS" just because all three settings appear in the manifest. If policy requires checking mode/runtime profile only without syscall-specific tests, you may PASS at that level while **explicitly stating the scope of the claim**.

## 13. Lab E — Hardened Kubernetes Pod: Testing Seccomp, Caps, and Rootfs Together

### 13.1. Objective

In an **authorized sandbox namespace**, launch **one unprivileged Pod with no SA token and no active outbound network egress** to verify:

1. Pod declares `RuntimeDefault` and process displays `Seccomp: 2`.
2. `CapBnd`/`CapEff` are zero under `drop: ALL`.
3. `NoNewPrivs` is `1` under `allowPrivilegeEscalation: false`.
4. Writes to `/tmp` on the rootfs are denied.
5. Writes to `/work` on `emptyDir` are allowed (minimal writable app mount).

Never use production images, exec into Pods holding Secrets, or modify cluster policies.

### 13.2. Prerequisites

Namespace `container-security-lab` created by the platform owner allowing a disposable Pod. Approved, digest-pinned Linux sandbox image containing `/bin/sh`, `id`, `grep`, `awk`, `touch`, `cat`, and `/tmp` in the image rootfs. Linux node supports seccomp and appropriate CNI/config. If any prerequisite is missing, perform static review/dry-run and record runtime tests `NOT EXECUTED`.

### 13.3. Illustrative Pod Manifest

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secval-probe
  namespace: container-security-lab
  labels:
    app: secval-probe
    purpose: security-validation
spec:
  os:
    name: linux
  nodeSelector:
    kubernetes.io/os: linux
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: probe
      image: registry.example.invalid/security-lab/probe@sha256:<APPROVED_DIGEST>
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-ec"]
      args:
        - |
          id
          grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
          FAIL=0
          CAPS=$(awk '$1=="CapBnd:" {print $2}' /proc/self/status)
          SC=$(awk '$1=="Seccomp:" {print $2}' /proc/self/status)
          NNP=$(awk '$1=="NoNewPrivs:" {print $2}' /proc/self/status)
          if [ "$CAPS" = "0000000000000000" ]; then
            echo "PASS: CapBnd=0"
          else
            echo "FAIL: unexpected CapBnd"; FAIL=1
          fi
          if [ "$SC" = "2" ]; then
            echo "PASS: seccomp filter mode"
          else
            echo "FAIL: seccomp is not filter mode"; FAIL=1
          fi
          if [ "$NNP" = "1" ]; then
            echo "PASS: NoNewPrivs=1"
          else
            echo "FAIL: no_new_privs not set"; FAIL=1
          fi
          if touch /tmp/secval-root-probe 2>/dev/null; then
            echo "FAIL: rootfs /tmp unexpectedly writable"; FAIL=1
          else
            echo "PASS: writing rootfs /tmp denied"
          fi
          if touch /work/secval-volume-probe; then
            echo "PASS: approved /work volume writable"
          else
            echo "FAIL: approved /work not writable"; FAIL=1
          fi
          exit "$FAIL"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          memory: 128Mi
  volumes:
    - name: work
      emptyDir:
        medium: Memory
        sizeLimit: 16Mi
~~~

`registry.example.invalid` and `<APPROVED_DIGEST>` are placeholders and **do not exist as a real runnable image**. Instructors must substitute a real approved immutable digest, verify shell/utilities/architecture, and place the manifest in a dedicated lab file. Never commit placeholder-image manifests to production GitOps.

### 13.4. Why Use `fsGroup`?

The `emptyDir` mounted at `/work` may be owned by root on the node. Because the Pod runs as UID 10001, group 10001 needs write permission; `fsGroup` is a Kubernetes Linux mechanism letting kubelet adjust group ownership/permissions on supported volume types. Never assume all CSI volumes behave identically; here we use memory-backed `emptyDir`. If `/work` is still denied, log the error and inspect ownership and volume/mount policies rather than granting root/`privileged` to "fix" the lab.

### 13.5. Pre-Run Checks

~~~sh
# Confirm context is the sandbox.
kubectl config current-context

# Server-side dry-run: runs admission without persisting the Pod.
kubectl apply --dry-run=server -f secval-linux-pod.yaml
~~~

Dry-run success does not prove the node/container runtime enforces seccomp, drops caps, or mounts RO. If admission rejects, record the policy ID/reason without bypassing. If a webhook does not support dry-run or API permissions are absent, fall back to manifest review.

### 13.6. Running in the Sandbox If Approved

~~~sh
kubectl apply -f secval-linux-pod.yaml
kubectl -n container-security-lab get pod secval-probe -o wide
kubectl -n container-security-lab logs pod/secval-probe -c probe
kubectl -n container-security-lab get pod secval-probe \
  -o jsonpath='{.status.phase}{"\n"}{.status.containerStatuses[0].state.terminated.exitCode}{"\n"}'
~~~

The Pod should complete quickly and transition to `Succeeded` with exit code `0` if checks pass. If it hits `Pending`/`ImagePullBackOff`/`Rejected`, that is **`NOT EXECUTED`/`FAIL` per error type**—never report runtime assertions as PASS. Never use `kubectl exec` on production workloads.

### 13.7. Test Limitations

- The script checks `CapBnd`, yet you should still record `CapEff`/`CapPrm`/`CapAmb` and confirm all are zero per baseline.
- `/tmp` rootfs writes were tested without directly checking `EROFS`. To distinguish causes, cross-check `mountinfo`/Pod spec and the Docker positive control in Lab B.
- `/work` is writable because it is a writable `emptyDir`, not a failure of `readOnlyRootFilesystem`.
- `Seccomp` mode 2 proves filter attachment, not that every syscall in the approved profile is denied.
- `NoNewPrivs` does not replace testing all setuid/filecap paths.

### 13.8. Cleaning Up Only the Lab Pod After Saving Evidence

~~~sh
# Only authorized operators, and only after logs/evidence are saved.
kubectl -n container-security-lab delete pod secval-probe
~~~

This command is **not a forensic containment step**; it merely cleans up a disposable lab Pod. Never run it during a live incident before preserving evidence.

## 14. Lab F — Read-Only Inspection of Pods and Workload Templates

### 14.1. Objective

Inspect seccomp/caps/rootfs baselines across Pods **and** controller templates, catching workloads missing policies or containers overriding Pod-level defaults. This lab creates no new Pods.

### 14.2. Configuration Read Commands

~~~sh
kubectl -n container-security-lab get pod secval-probe -o yaml
kubectl -n container-security-lab get deployments -o yaml
kubectl -n container-security-lab get jobs -o yaml
kubectl -n container-security-lab get cronjobs -o yaml
~~~

Limit scope to assigned workloads and redact sensitive metadata/log values before sharing. YAML outputs may contain env values, annotations, and sensitive ConfigMap references.

### 14.3. Checklist Paths by Object Kind

~~~text
Pod:
  spec.securityContext.seccompProfile
  spec.containers[*].securityContext
  spec.initContainers[*].securityContext
  spec.ephemeralContainers[*].securityContext

Deployment/StatefulSet/DaemonSet/Job:
  spec.template.spec.securityContext.seccompProfile
  spec.template.spec.containers[*].securityContext
  spec.template.spec.initContainers[*].securityContext

CronJob:
  spec.jobTemplate.spec.template.spec.securityContext
  spec.jobTemplate.spec.template.spec.containers[*].securityContext
~~~

### 14.4. Pod-Level vs. Container-Level Precedence

Containers inherit Pod-level seccomp unless overridden; a container can override with `Localhost`/`RuntimeDefault`/`Unconfined` depending on policy. Capability drops, `allowPrivilegeEscalation`, and `readOnlyRootFilesystem` are **container `securityContext` fields** and must be checked per container (including init/ephemeral where applicable), rather than setting them once at Pod level and assuming all containers inherit them.

### 14.5. JSONPath Field Extraction (Without Reading Secrets)

~~~sh
kubectl -n container-security-lab get pod secval-probe \
  -o jsonpath='{.spec.securityContext.seccompProfile.type}{"\n"}{range .spec.containers[*]}{.name}{"\t"}{.securityContext.allowPrivilegeEscalation}{"\t"}{.securityContext.readOnlyRootFilesystem}{"\n"}{end}'
~~~

This reads declarations, **not** runtime enforcement; empty output may mean an omitted field whose defaults must be verified at node/admission level. Never guess `false` or `RuntimeDefault` for empty output.

### 14.6. When to Record UNKNOWN

If the namespace lacks permission to read controller templates, the Pod was deleted, the ephemeral container API differs by version, or runtime telemetry is absent, mark that item `UNKNOWN` with an owner. Never request `cluster-admin` just to inspect everything.

## 15. Catching Errors in Multi-Container Pods

### 15.1. `securityContext` Can Differ Across Containers

A single Pod might have:

- Main app: `drop ALL`, seccomp `RuntimeDefault`, RO rootfs.
- Init container: runs as root with writable rootfs to alter the filesystem.
- Logging/mesh sidecar: missing seccomp or adding `NET_ADMIN`.
- Ephemeral debug container: attached by a group with special privileges.

Testing only the main app **does not prove the entire Pod meets baseline**. Check Pod-level seccomp inheritance and every container config, then reconcile with monitored runtime processes.

### 15.2. Sidecar Scenarios That Skew Verdicts

A service mesh sidecar might need a writable tmpfs for runtime sockets; that is no reason to turn off RO rootfs for the entire app. Define mount allowlists per container, minimize shared volumes, and validate where both app and sidecar can write.

### 15.3. Ephemeral Containers

Ephemeral containers are typically added for debugging with distinct API constraints. They still alter attack surface and observability and should not be automatically exempted from admission/monitoring. Audit who can create ephemeral containers, logging, and lifecycles; avoid labs requiring `kubectl debug` in production.

### 15.4. Test Design Advice

Key test rows by `namespace / Pod UID / container name / container ID / image digest / node / securityContext`—not just Deployment name. Require passing criteria across **all containers in scope**, separating owner-approved exceptions from unapproved bypasses.

## 16. Pod Security Standards: What Is Enforced and What Is Not?

### 16.1. Baseline and Restricted

Kubernetes Pod Security Standards (PSS) define Pod security conditions. In the **Restricted** profile on Linux, key requirements include:

- Disallow privilege escalation: `allowPrivilegeEscalation: false`.
- Linux capabilities: must drop `ALL`; only `NET_BIND_SERVICE` may be added back per upstream rules.
- Seccomp must not be `Unconfined`; requires `RuntimeDefault` or `Localhost` per field-level version rules.
- Non-root execution and restrictions on privileged/host configurations per policy.

Starting in Kubernetes v1.25, several Linux-only PSS requirements (seccomp, capabilities, privilege escalation) inspect the Pod OS field `spec.os.name`; check exact evaluation rules for your cluster version. **Never mechanically apply Linux fields to Windows Pods.**

### 16.2. Common Pitfall: PSS Restricted Does Not Require Read-Only Rootfs by Default

Upstream Pod Security Standards **do not mandate `readOnlyRootFilesystem: true` as a default Restricted requirement**. If an organization wants mandatory RO rootfs, it needs a **separate admission/policy-as-code rule** alongside exceptions for apps needing writable paths and runtime validation. Therefore:

- `PSS Restricted PASS` does not mean `read-only root filesystem PASS`.
- `PSS Restricted PASS` does not mean all mounted volumes are read-only.
- Never claim "PSA automatically rejects every writable rootfs" without an extended policy.

### 16.3. Pod Security Admission Modes

Namespaces can configure `enforce`, `warn`, and `audit` with policy version labels. `warn`/`audit` emit signals but **do not block Pods** like `enforce`. For mandatory controls, negative admission tests must confirm objects are rejected while `enforce` is active, not just logged as warnings.

### 16.4. Inspecting Namespace Labels in the Sandbox (Read-Only)

~~~sh
kubectl get namespace container-security-lab \
  -o jsonpath='{.metadata.labels.pod-security\.kubernetes\.io/enforce}{"\n"}'
~~~

This command is read-only; empty output does not prove the namespace lacks policies from another admission webhook. Never alter `enforce`/`enforce-version` labels while auditing production.

### 16.5. Using `Localhost` Seccomp

PSS permits `Localhost` profiles, but the environment must ensure the profile file is managed and distributed across **every eligible node** with versioning/digests and integrity checks. Never let apps pick arbitrary paths to weaker profiles or fall back to `Unconfined` when scheduled to another node.

## 17. Policy-as-Code: Checking the Right Pod Security Fields

### 17.1. Why Custom Policies Are Needed

Kubernetes offers multiple API paths creating Pods; a security validator must examine:

- Bare Pods and templates of Deployments, StatefulSets, DaemonSets, Jobs, CronJobs.
- Pod-level `seccompProfile` and container-level overrides.
- `containers`, `initContainers`, and `ephemeralContainers` per API/version.
- Whether containers hold approved exceptions.
- Image/OS/architecture, node pools, and admission coverage.

Grepping for `RuntimeDefault` in YAML is insufficient: a main container might configure it while an init container overrides it with `Unconfined`.

### 17.2. Sample Policy Logic (Not a Complete Production Policy)

~~~text
for each Linux Pod / controller Pod template:
  require Pod spec.os.name is linux (or known Linux default by schema)
  for each container, init container, and supported ephemeral container:
    effective_seccomp = container.seccompProfile or pod.seccompProfile
    require effective_seccomp.type is RuntimeDefault or approved Localhost
    require capabilities.drop includes ALL
    require capabilities.add contains only explicitly approved exceptions
    require allowPrivilegeEscalation is false
    require readOnlyRootFilesystem is true (custom organization rule)
    require not privileged, no host namespace/mount policy exception
    check declared writable mounts against per-container allowlist

  require non-root application identity, no unneeded SA token
  record owner/reason/expiry for every deviation
  deny missing fields or unknown image platform if policy requires
~~~

This is pseudocode; do not drop it directly into an admission engine. Notably, PSS and organizational policies may differ on capability add-backs, `Localhost` seccomp profiles, and rootfs exceptions.

### 17.3. Rego v1 Example for a Pod JSON (Offline)

If an OPA runner exists **in the sandbox** and the Pod JSON contains no secrets, you can evaluate this policy logic:

~~~rego
package secval

import rego.v1

containers := array.concat(
    array.concat(
        object.get(input.spec, "containers", []),
        object.get(input.spec, "initContainers", [])
    ),
    object.get(input.spec, "ephemeralContainers", [])
)

pod_sc := object.get(input.spec, "securityContext", {})
pod_seccomp := object.get(pod_sc, "seccompProfile", {})

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    object.get(sc, "allowPrivilegeEscalation", true) != false
    msg := sprintf("%s: privilege escalation not explicitly false", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    object.get(sc, "readOnlyRootFilesystem", false) != true
    msg := sprintf("%s: rootfs not explicitly read-only", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    caps := object.get(sc, "capabilities", {})
    drops := object.get(caps, "drop", [])
    not "ALL" in drops
    msg := sprintf("%s: missing drop ALL", [c.name])
}

deny contains msg if {
    some c in containers
    sc := object.get(c, "securityContext", {})
    effective := object.get(sc, "seccompProfile", pod_seccomp)
    object.get(effective, "type", "") != "RuntimeDefault"
    msg := sprintf("%s: seccomp not RuntimeDefault", [c.name])
}
~~~

**Read scope carefully:** this Rego checks an assumed-normalized **Linux Pod JSON**; it does not check `capabilities.add`/`privileged`/`hostPath`, does not branch on Windows, does not resolve CRI defaults, and does not verify runtime state. Organizations allowing approved `Localhost` profiles must extend the rule. To check Deployments, extract the Pod template first. Validators must fail closed on malformed schemas/inputs—never treat `deny=[]` on empty input as PASS.

### 17.4. Testing Policies with Fixtures

A good fixture suite includes:

| Fixture | Single Change | Expected Outcome |
| --- | --- | --- |
| `valid-pod.json` | All fields compliant | `deny=[]` |
| `no-seccomp.json` | Omit seccomp on Pod and container | Seccomp deny emitted |
| `unconfined-override.json` | Container overrides seccomp to `Unconfined` | Seccomp deny emitted |
| `cap-not-dropped.json` | Omit `drop: ["ALL"]` | Capability deny emitted |
| `privilege-escalation.json` | Set `allowPrivilegeEscalation: true` | Deny emitted |
| `rootfs-writable.json` | Set `readOnlyRootFilesystem: false` | Deny emitted |
| `init-container-bypass.json` | Only init container omits policy | Deny emitted for init |

Each fixture alters **one variable** to isolate cause. On policy evaluation errors or unsupported OPA versions, report UNKNOWN and block release.

### 17.5. Running OPA If Pre-Installed

~~~sh
# Files are lab fixtures only, not files created inside the project.
# Use an OPA version supporting Rego v1.
opa eval -f pretty -d secval.rego -i valid-pod.json 'data.secval.deny'
opa eval -f pretty -d secval.rego -i rootfs-writable.json 'data.secval.deny'
~~~

Output is a set/list of denies depending on tool mode; CI policy gates must require zero denies on **valid inputs**, rather than merely checking whether stdout exists. This Rego does not replace PSS/admission and is not runtime evidence.

## 18. From Static Manifests to Admission and Runtime Conformance

### 18.1. Complete Validation Chain

~~~mermaid
flowchart LR
  SRC["GitOps / Pod templates"] --> STATIC["Static policy validation"]
  STATIC --> API["Kubernetes admission"]
  API --> RUNTIME["CRI process + mounts + capabilities + seccomp"]
  RUNTIME --> TEST["Behavioral positive and negative tests"]
  TEST --> EVIDENCE["Evidence, PASS/FAIL/UNKNOWN and regression gate"]
~~~

### 18.2. Checks at Each Gate

| Gate | Example | Owner |
| --- | --- | --- |
| PR/CI | Rego/Kyverno/CEL manifest tests; require `RuntimeDefault`/drop ALL/RO rootfs | App & security engineers |
| Image build | Check user, writable paths, packages/entrypoint, signature/digest | Build/Supply-chain owner |
| Admission | Reject insecure Pod fields, unapproved exceptions, and OS mismatches | Kubernetes platform/security |
| Kubelet/CRI | Verify seccomp/capabilities/RO mounts are applied | Node/runtime owner |
| Canary | Lab-equivalent harmless probes, app startup/health | App/SRE |
| Continuous monitoring | Drift, seccomp violations, unexpected mounts/caps, and file writes | Detection/IR |

### 18.3. Two Types of CI Gate PASS

- **Static PASS:** manifests satisfy configured rules; says nothing about the kernel/runtime.
- **Runtime PASS:** the exact workload was verified on the target node/CRI with effective evidence and authorized behavioral tests.

Pipelines must state the PASS type, OS/arch/node pool, image digest, and timestamp rather than issuing a blanket, unscoped "compliant" verdict.

### 18.4. Safe Negative Admission Testing

When a sandbox namespace has `enforce` enabled, run **`--dry-run=server`** on a manifest intentionally omitting `allowPrivilegeEscalation: false` or `capabilities.drop: ALL` and confirm admission rejects it. Never deploy unsafe manifests at runtime. If policy is `warn/audit` only, dry-run may succeed with warnings—evidence of the current mode, not enforcement.

### 18.5. Rootfs Rules Must Be Self-Managed

Because upstream PSS Restricted does not require `readOnlyRootFilesystem` by default, CI/admission must enforce a separate rule if required by your organization. That rule should permit approved writable mounts rather than breaking apps needing caches/temp files and causing teams to disable admission policies altogether.

## 19. Testing Mounts, DAC, Writable Paths, and Persistent Data

### 19.1. RO Rootfs Is a Mount Condition

In Linux containers, writable rootfs usually uses the runtime's copy-on-write/overlay layer, while mounts (tmpfs, volumes, secrets, ConfigMaps, PVCs) are attached afterward. Enabling read-only rootfs mounts the root filesystem read-only per runtime behavior; **an RW mount layered beneath a path remains writable**. Thus, you must inspect the full mount topology, not a single flag.

### 19.2. `mountinfo` and Directory Permissions

In a test container **containing no secrets**:

~~~sh
id
grep ' / ' /proc/self/mountinfo
grep ' /tmp ' /proc/self/mountinfo || true
grep ' /work ' /proc/self/mountinfo || true
ls -ld / /tmp /work
~~~

Some images lack `ls`/`grep`; use a dedicated test image instead of adding debug tools to production images. `mountinfo` displays mounts in the container's namespace, without guaranteeing another process sees the same layout.

### 19.3. Distinguishing DAC from Read-Only Mounts

Suppose `/opt/app/settings.json` is mode `0444` owned by root. Process UID 10001 fails to write even when the root filesystem is RW. If RO is enabled afterward and writing fails again, **the second test does not prove RO**. To isolate the flag:

1. Pick a path **writable in the RW control case** (like `/tmp`) and verify UID/permissions.
2. Enable RO with the same UID/image/caps and no volume mounted at that path.
3. Capture actual result + errno + `mountinfo`.
4. Add an RW mount at an approved path and confirm the app still works.

### 19.4. Volume Read and Write Permissions

| Volume / Mount | Blocked by Read-Only Rootfs? | Additional Checks Needed |
| --- | --- | --- |
| `emptyDir` at `/work`, RW | Not by default | Mount mode, `sizeLimit`, `fsGroup`, group permissions |
| PVC RW at `/data` | Not by default | FS permissions, CSI mount options, backup/integrity |
| ConfigMap/Secret projected volume | Typically mounted read-only per semantics | **Reading** values still possible; not data-exfiltration defense |
| `hostPath` RW | Not by default | Host risk; admission should deny in app namespaces |
| Docker bind mount RW | Not by default | Host file access risk, path ownership, `readOnly` flag |
| tmpfs at `/tmp` | No | `noexec`/`nosuid`/`nodev`, quota/size, memory accounting |

### 19.5. `volumeMounts[].readOnly` Differs from `readOnlyRootFilesystem`

`readOnlyRootFilesystem: true` applies to the container's root filesystem. `volumeMounts[].readOnly: true` applies to **that specific volume mount in one container**; the same volume might still be mounted RW in another container in the Pod or by another workload, depending on storage/provisioning. Check per-container mount modes rather than assuming one flag protects all data.

### 19.6. Writable Path Allowlist

~~~text
/app         RO, application binary and configs
/etc         RO, base configuration
/tmp         RW tmpfs 16 MiB, noexec/nosuid/nodev where supported
/work        RW emptyDir 64 MiB, expected temporary processing
/data        RW PVC, only if business requirement and app owner confirmed
/secrets     read-only projected secret volume with least-privilege access
everything else: no writes expected
~~~

This is a **policy design example**, not verified mount state. With Kubernetes `emptyDir`/PVCs, `noexec`/`nodev` and mount options may not be directly exposed per mount, depending on runtime/CSI; never blindly write `noexec` into YAML and assume enforcement.

### 19.7. How to Validate Production When Images Are Distroless

Never force a shell into a distroless production image. Rely on Deployment/Pod declarations, approved CRI/node forensics/monitoring, and app-specific health checks. Tests needing a shell/utilities run on a **test build** sharing the same image lineage/policy, then admission/runtime telemetry confirms the production digest/UID/mount mode. Report surrogate test differences and confidence levels clearly.

## 20. Checking Portability, Runtime Defaults, and Security Baseline Drift

### 20.1. `RuntimeDefault` Is Not a Single Immutable JSON

`RuntimeDefault` is supplied by the container runtime/daemon/CRI. Docker Engine, containerd, CRI-O, and differing versions/kernels may enforce different allowlists/filters. If security policy mandates blocking syscall X on **every** node, checking `seccompProfile: RuntimeDefault` alone is insufficient: collect controlled conformance evidence per runtime/node pool or use a centrally managed approved `Localhost` profile.

### 20.2. Architecture-Specific Syscall Numbers

Syscall IDs and availability differ across `linux/amd64`, `linux/arm64`, and other CPU architectures. A seccomp JSON using syscall names can be translated by `libseccomp` per architecture, whereas a custom profile hardcoding amd64 syscall numbers is not portable. Lab D intentionally targets x86_64 only to avoid errors. Never cite x86_64 `getpid=39` results to certify arm64.

### 20.3. Seccomp on Windows

Windows containers do not use Linux seccomp/`CAP_*` and do not support Linux `readOnlyRootFilesystem` identically. Mixed-OS clusters need policy branches keyed by `spec.os.name`, node selectors, and image OS; on Windows, check `ContainerUser`/ACLs, `HostProcess` denials, Secrets at rest, and Windows node builds/patches. Never exempt all runtime controls merely from `spec.os.name=windows`, as policies must align with actual images and scheduling.

### 20.4. Rootless Docker/Containers

Rootless mode and user namespaces change certain capability semantics and file permissions. Test effective UID/capability masks **inside the namespace** while understanding host mapping. `CapEff` inside a namespace differs from host root privileges; even if the namespace runs as "root," it does not hold full host kernel rights.

### 20.5. Filesystem Behavior Varies by Runtime

Overlay filesystems, tmpfs mounts, writable volumes, `/dev/shm`, and bind mounts can differ across Docker CLI, Podman, Kubernetes containerd/CRI-O, CSI drivers, and node OSes. Testing Docker `--read-only` does not prove `readOnlyRootFilesystem` on Kubernetes if manifests or volume layouts differ. Use both Docker labs **and** conformance tests on actual Pods/CRI.

### 20.6. Triggers Requiring Re-Review

- Docker/Buildx/kernel/CRI updates, runtime migrations, or default seccomp profile changes.
- Adding Linux arm64 or other architecture node pools.
- Kubernetes or Pod Security Standards version upgrades.
- Application image digest, base image, user, or entrypoint changes.
- PVC/CSI/`emptyDir`, `volumeMount` paths, or storage class changes.
- Adding sidecar/init/ephemeral containers or debug permissions.
- Changes to admission namespace selectors/policies or exceptions.
- New app needs to bind low ports or modify config/runtime caches.
- Audits recording unusual syscall denials or file writes after rollout.

### 20.7. Explicitly Documenting Evidence Scope

~~~text
Validated: payments-api, image digest sha256:<APPROVED>, Pod UID <UID>
Runtime: Linux amd64, Kubernetes vX.Y, containerd vA.B
Seccomp: RuntimeDefault declared, mode 2 observed
Capabilities: drop ALL declared, CapEff/CapBnd 0 observed
Rootfs: RO declared; /tmp write denied, /work emptyDir write allowed
Validity: representative node pool, current deployment revision
Not covered: ARM nodes, all seccomp syscall rules, Windows, persistence on PVC
Decision: PASS in scoped tests; additional coverage REQUIRED elsewhere
~~~

"PASS in scoped tests" does not mean the entire module or production estate follows least privilege. Untested areas stay `UNKNOWN` with an assigned owner.

## 21. Troubleshooting: When Results Differ from Expectations

| Symptom | Possible Cause | Safe Check | Remediation |
| --- | --- | --- | --- |
| `Seccomp: 0` despite `RuntimeDefault` Pod | Runtime misconfig, field override, different workload | Pod spec + `containerID` + node/CRI config | Notify platform owner; never set `Unconfined` |
| `Seccomp: 2` yet syscall still runs | Profile allows syscall or test non-specific | Profile ID, syscall/arch, controlled test | Adjust approved profile if needed |
| Syscall `EPERM` under seccomp mode 2 | Capability/LSM/missing permission or filter | `CapEff`, audit, runtime profile | Never blame seccomp without evidence |
| Lab D self-filter `UNKNOWN` | `PR_SET_SECCOMP` blocked by policy/kernel | errno, Linux arch/runtime | Record `NOT EXECUTED`; do not loosen profile |
| `CapEff=0` yet `CapBnd` nonzero | Bounding set still holds defaults | Inspect all five masks | Drop ALL or verify exception |
| `CapEff` nonzero despite non-root | Filecaps/runtime config/ambient privileges | Image config, masks, capability policy | Remove unneeded privileges |
| `CapBnd=0` yet app fails to run | App genuinely needs capability or other bug | App logs + errno + functional tests | Eliminate need; narrow approved exception |
| Port 80 bind succeeds despite drop ALL | `ip_unprivileged_port_start` may be `0` | Read-only sysctl + `CapEff` | Never treat bind as proof of `CAP_NET_BIND_SERVICE` |
| `NoNewPrivs` equals `0` | Flag not applied, special container | Docker flags/Pod spec + runtime status | Fix config; never add `privileged` |
| Rootfs RO yet `/tmp` still writable | Writable mount / `VOLUME /tmp` | `mountinfo`, Docker mounts/Pod volumes | Verify path allowlist |
| `/etc` write fails when rootfs RW | UID/DAC/LSM blocked it | `id`, file mode/owner | Pick valid positive control |
| `/work` write fails in Pod | `emptyDir` ownership/`fsGroup`/mount | Pod spec, mount permissions | Adjust group/volume policy; never run `privileged` |
| App crashes with read-only rootfs | App needs cache/pid/socket/temp writes | Logs, path requirements | Mount minimal tmpfs/`emptyDir` |
| `EACCES` and `EROFS` confused | Errno omitted or missing control | Same-UID RW/RO test + `mountinfo` | Fix test oracle and evidence |
| PVC writable despite RO rootfs | PVC mounted RW per spec | `volumeMounts`, CSI, DAC | Use `readOnly` mount if app does not write |
| Init container skipped drop ALL | Validator checks only `containers` | Pod/Deployment `initContainer` `securityContext` | Expand checks to all containers |
| Admission dry-run PASS, runtime test FAIL | Admission checks declarations only | Node/CRI effective evidence | Fix node/security runtime policy |
| PSS Restricted PASS yet rootfs RW | Upstream PSS does not require RO rootfs | Custom policy present? | Add organization-level rule |
| ARM test differs from amd64 | Syscall ABI/runtime profile, image ABI | Node OS/arch, digest, kernel/CRI | Test per node pool; avoid hardcoded syscall numbers |
| Windows Pod lacks `seccompProfile` | Linux field unsupported on Windows | OS field/Windows node/image | Use Windows-specific guardrails |
| Docker command fails pre-start | Unpreloaded image / daemon permissions | Context, image identity, Docker error | Fix setup; record `NOT EXECUTED` |
| `/proc/self/status` missing | Different container runtime/proc mount/test image | Runtime/namespace/OS | Never fake PASS; use platform diagnostics |

### 21.1. Investigation Method

When a test fails, identify the exact **failure layer**: setup → admission → scheduling/image pull → process startup → effective kernel status → behavioral assertion → evidence. If the Pod never started, never declare kernel enforcement FAIL or PASS from the manifest alone. When a syscall is denied, investigate non-seccomp causes before loosening permissions.

### 21.2. One Failure Can Mask Other Checks

For example, `readOnlyRootFilesystem: true` prevents the app from creating a PID file and crashes the Pod before the probe reads `CapBnd`. You have evidence for the rootfs test, while capability/seccomp runtime tests **did not run** and must be marked `UNKNOWN`. Fix the app with a writable mount and retest—never weaken the rootfs policy.

## 22. Eight Misconfiguration Scenarios to Catch

### 22.1. Scenario 1 — Seccomp Declared, Overridden by Container

**Context:** Pod sets `securityContext.seccompProfile: RuntimeDefault`, while a sidecar declares `Unconfined`. **Risk:** another process in the same Pod runs without the expected filter. **Check:** Pod-level + per-container `securityContext`, actual `Seccomp` of that exact sidecar. **Conclusion:** FAIL the entire Pod if policy forbids overrides; fix the sidecar/compatibility tests rather than deleting the Pod-level field.

### 22.2. Scenario 2 — Non-Root Yet Broad Bounding Set

**Context:** image runs as UID 10001 with `CapEff=0`, yet `CapBnd` keeps default capabilities. **Risk:** privilege surface or `exec`/filecaps behavior is not narrowed to baseline. **Check:** all five masks + filecap/NNP context. **Action:** drop `ALL` at container level, adding back only if proven necessary.

### 22.3. Scenario 3 — Drop ALL Prevents App Binding Port 80

**Context:** app fails to bind a low port after hardening. **Risk:** engineer wants to add `SYS_ADMIN` or run as root. **Check:** actual sysctl `ip_unprivileged_port_start`, app networking, capability masks. **Fix:** bind an unprivileged port and map Service `targetPort`/Ingress to port 80, or grant a narrow `NET_BIND_SERVICE` exception if genuinely required. **Never** add `SYS_ADMIN`.

### 22.4. Scenario 4 — Read-Only Rootfs Yet `/tmp` Remains Writable

**Context:** `touch /tmp/x` succeeds and a scanner screams "bypass." **Cause:** Pod has an approved `emptyDir`/tmpfs mount at `/tmp`. **Check:** `mountinfo` and Pod `volumeMounts`. **Conclusion:** rootfs may still be RO; review the writable path allowlist, size/permissions, and data flowing through that mount.

### 22.5. Scenario 5 — `/etc` Write Fails Even Without RO Enabled

**Context:** app runs non-root, `touch /etc/foo` returns `EACCES`; policy bot declares rootfs RO. **Cause:** directory DAC permissions. **Fix test:** run a same-UID RW control on a writable path like `/tmp`, then test RO and verify `EROFS`/`mountinfo`. **Never** turn an ambiguous write failure into compliance proof.

### 22.6. Scenario 6 — PSS Restricted Enabled Yet App Rootfs Is RW

**Context:** namespace `enforce=restricted`, Pod runs with `readOnlyRootFilesystem: false` and is not rejected. **Cause:** upstream PSS does not mandate RO rootfs. **Action:** add a separate policy-as-code rule for rootfs if required by your organization; test with server dry-run and runtime conformance.

### 22.7. Scenario 7 — `Localhost` Seccomp Profile Missing on One Node

**Context:** workload PASSED on Node A yet fails startup/scheduling on Node B. **Cause:** profile not distributed or profile version differs. **Check:** Pod spec and node runtime/profile rollout evidence from platform. **Fix:** distribute integrity-checked profiles consistently across all node pools, canarying by OS/arch—never fall back to `Unconfined`.

### 22.8. Scenario 8 — Writable PVC Hides Persistence Risk

**Context:** RO rootfs yet app uses a shared RW PVC; untrusted binaries/malware can persist on the PVC. **Check:** mount paths, DAC/ACLs, volume access, app integrity, image digest, egress. **Fix:** narrow writable scope/permissions, use RO mounts where possible, monitor PVC contents, and align persistent-data IR. RO rootfs does not replace volume governance.

### 22.9. Comparing All Eight Scenarios

Each scenario tests a **concrete hypothesis** and states expected result, actual result, possible causes, missing evidence, and remediation. Never fix failures by escalating privileges or turning off policies just to keep an app running.

## 23. When Security Validation Uncovers a Production Violation

### 23.1. Is a Validation Failure an Incident or a Finding?

- **Finding:** a Pod has long lacked `readOnlyRootFilesystem` or held broad capabilities with no exploit evidence. Open a ticket with owner and remediation SLA per risk.
- **High-risk exposure:** public-facing, privileged Pod with host mounts/Secrets and disabled policies. May trigger urgent security review or incident escalation per policy even without observed exploitation.
- **Suspected/confirmed incident:** runtime anomalies paired with signs of unauthorized code execution, file tampering, API/credential abuse, network exfiltration, or node compromise. Engage IR immediately.

Never equate every lab `FAIL` with compromise, nor wait for full exploitation before acting on severe host-level exposure.

### 23.2. Policy Drift Response Runbook

1. Record cluster, namespace, Pod UID/container ID, node OS/kernel/CRI, and image digest.
2. Record desired YAML/CI rule version and observed `/proc/self/status`/`mountinfo`/behavioral logs.
3. Identify actor/change record, image rollout, node/runtime upgrade, and admission events.
4. Assess impact: excess capabilities, missing seccomp, non-allowlisted writable paths; classify severity.
5. If compromise indicators exist, preserve process/runtime/evidence per IR; avoid deleting Pods before preservation.
6. Confirm owner and mitigation; pause rollouts or shift traffic per approved change/incident authority.
7. Fix Pod templates, image write paths, volume mounts, or runtime profiles—never patch only the running Pod since controllers recreate it.
8. Canary on the exact node pool; re-run positive/negative/effective checks and app health/SLOs.
9. Monitor runtime audits and drift; close the finding once evidence is complete.

### 23.3. What Never to Do to "Pass the Gate"

- Never enable `privileged`, `CAP_SYS_ADMIN`, or `seccomp=unconfined`.
- Never run all workloads as root to resolve `EACCES`.
- Never set `readOnlyRootFilesystem: false` if the app needs only a temp directory; use a narrow mount.
- Never disable PSS/admission namespace-wide for one sidecar.
- Never skip containers/init/ephemerals or platforms unsupported by scanners/runtimes.
- Never fabricate a PASS when tests cannot run due to missing permissions/tools.

### 23.4. Verified Rollback

Rollback means reverting to an **approved image digest and manifest/policy revision**, not an arbitrary mutable tag. Post-rollback, check effective runtime state and app SLOs, as older releases might also carry weak policies. For node security profile drift, platform owners cordon/replace nodes under change control rather than ad-hoc lab fixes.

## 24. Lab G — Offline Auditing with Synthetic Logs and Manifests

### 24.1. Objective

Learners inspect a set of **synthetic evidence** and classify each control PASS/FAIL/UNKNOWN without Docker, Kubernetes, or Internet access. This lab exposes the myths that "a flag in YAML equals enforcement" and "write failure proves RO rootfs."

### 24.2. Dataset A (Synthetic)

~~~text
Workload: invoicing-api
Container: main
Platform: Linux amd64
Kubernetes desired:
  spec.securityContext.seccompProfile.type = RuntimeDefault
  container.allowPrivilegeEscalation = false
  container.capabilities.drop = ["ALL"]
  container.readOnlyRootFilesystem = true

Observed /proc/self/status:
  Seccomp: 2
  Seccomp_filters: 1
  NoNewPrivs: 1
  CapPrm: 0000000000000000
  CapEff: 0000000000000000
  CapBnd: 0000000000000000

Filesystem:
  Same-UID RW control, /tmp write: PASS
  Same-UID RO test, /tmp write: EROFS
  /work is approved emptyDir RW mount
  /work write: PASS

Evidence gaps:
  No syscall-specific RuntimeDefault conformance test
  ARM64 node pool not sampled
~~~

### 24.3. Dataset B (Synthetic)

~~~text
Workload: invoicing-api
Container: sidecar
Platform: Linux amd64
Kubernetes desired:
  Pod seccompProfile.type = RuntimeDefault
  sidecar seccompProfile.type = Unconfined
  sidecar capabilities.drop = absent
  sidecar readOnlyRootFilesystem = false

Observed:
  Seccomp: 0
  CapBnd: 00000000a80425fb
  /etc write attempt by uid=10001: EACCES
  No matching RW control available

Deployment policy:
  Every Linux container must use RuntimeDefault, drop ALL, RO rootfs.
~~~

### 24.4. Tasks

1. For A, what can be concluded from `Seccomp: 2`, and what **cannot** be concluded?
2. For A, which evidence supports RO rootfs?
3. For A, why does `/work` write PASS not indicate a bypass?
4. For A, how should you document missing ARM64 coverage?
5. For B, does Pod-level seccomp protect the sidecar when overridden?
6. For B, what does nonzero `CapBnd` signify?
7. For B, does `EACCES` under non-root prove RO rootfs?
8. In CI, may the overall release PASS if the main app passes while the sidecar FAILS?

### 24.5. Answers and Rubric

- A: PASS for filter mode, no-new-privileges, drop ALL, and rootfs behavior **within the documented container/node/test scope**. Rule-level seccomp and ARM64 coverage remain UNKNOWN and require follow-up per policy.
- A: RW positive control + RO `EROFS` + mount evidence support RO rootfs; writable `/work` is a valid excepted mount under an explicit allowlist.
- B: FAIL: sidecar `Unconfined` override, missing drop ALL, RW rootfs, nonzero `CapBnd`; `EACCES` does not prove RO.
- Never accept overall PASS for a Pod with a policy-violating container. Assign an owner, remediation, and retest.

| Criterion | Points |
| --- | ---: |
| Distinguishes declaration/effective/behavior | 3 |
| Does not equate `Seccomp: 2` with rule conformance | 2 |
| Does not confuse `EACCES` with `EROFS` | 2 |
| Checks Pod-level/container-level overrides and scopes | 2 |
| Assigns owner for UNKNOWN/FAIL | 1 |
| **Total** | **10** |

## 25. Lab H — Tabletop: Application Fails After Enabling Hardening

### 25.1. Hypothetical Context

A Python API Deployment switches to:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop: ["ALL"]
~~~

Pod level adds `seccompProfile.type: RuntimeDefault` and `runAsUser: 10001`. After canary rollout:

~~~text
Application startup: FAILED
error A: cannot write /tmp/app-session.tmp
error B: cannot bind tcp/80
runtime: Seccomp=2, NoNewPrivs=1
capabilities: CapEff=0, CapBnd=0
application owner: "give SYS_ADMIN and disable seccomp to fix it"
~~~

### 25.2. Team Questions

1. Does Error A prove seccomp blocked a syscall?
2. What must be checked in `mountinfo`, rootfs, and `/tmp`?
3. How do you provide a writable temp path without breaking RO rootfs?
4. Is Error B always caused by missing `NET_BIND_SERVICE`?
5. Why inspect `ip_unprivileged_port_start` and port mappings?
6. Should you enable `CAP_SYS_ADMIN` or `Unconfined` to test?
7. How do you design the canary and rollback to prevent an outage?
8. Which positive/negative tests must PASS before merging?

### 25.3. Resolution Path

- Error A: check `/tmp` on rootfs; mount an `emptyDir`/tmpfs at `/tmp` with matching UID/GID, size limit, and mount options. Keep `readOnlyRootFilesystem: true`, and verify other rootfs paths remain denied.
- Error B: prefer binding the app to an unprivileged port (e.g., 8080) and mapping Service `targetPort`/Ingress to port 80 at the network layer; if a low port inside the container is truly needed and sysctl demands the capability, consider only a narrow `NET_BIND_SERVICE` exception per policy.
- Retain `RuntimeDefault`, drop ALL, and no-new-privileges; add exceptions only when evidence and owner confirm.
- Re-run status/mount/smoke tests on canary and inspect logs/SLOs without running host/kernel-modifying commands.

### 25.4. Release Decision

~~~text
CHANGE: security hardening of invoicing-api
Rootfs RO: KEEP
Temporary writes: /tmp emptyDir with correct permissions
Capabilities: DROP ALL; no SYS_ADMIN
Low-port bind: move app to 8080, map Service port externally
Seccomp: RuntimeDefault
Admission: PASS if policy configured and enforced
Runtime status: retest
Positive/negative checks: retest
Canary health/SLO: retest
Rollback digest: approved immutable digest
Decision: HOLD until evidence PASS
~~~

### 25.5. PASS Criteria

Learners resolve issues by **scoping writable mounts and adjusting app/network design**, never by escalating privileges. Identify at least two independent possible causes and specify verifiable tests/rollbacks.

## 26. Common Misconceptions When Testing Container Security

| Misconception | Accurate Understanding |
| --- | --- |
| "Setting `RuntimeDefault` blocks every dangerous syscall." | Profiles vary by runtime/kernel and block only defined syscalls/rules. |
| "`Seccomp: 2` proves the right profile." | Proves filter mode is active; does not identify the profile or all rules. |
| "Seccomp filters by file pathname." | Seccomp operates at syscall level; DAC/LSMs/mounts protect paths. |
| "An `EPERM` definitely comes from seccomp." | Can stem from capabilities, DAC/LSMs, user namespaces, kernel, or mounts. |
| "Testing seccomp requires enabling `unconfined` as a control." | No; use approved profile evidence and a supplementary restrictive filter in a sandbox. |
| "Testing Docker proves Kubernetes." | Runtime/CRI/Pod configs/mounts can differ. |
| "Non-root means zero capabilities." | Inspect `CapPrm`/`CapEff`/`CapBnd`/`Amb` and filecaps. |
| "`CapBnd` is the active effective privilege set." | `CapEff` is active; `CapBnd` bounds privileges obtainable across `exec`. |
| "`CapEff=0` means subsequent `exec` calls cannot gain privileges." | Still depends on bounding, inheritable, ambient, filecaps, and NNP. |
| "Drop ALL makes the container unable to write any file." | File writes still depend on DAC/mounts; apps can write to writable volumes. |
| "`allowPrivilegeEscalation: false` strips all capabilities." | NNP does not remove already-granted capabilities. |
| "`CAP_SYS_ADMIN` is an acceptable quick fix." | It is an overly broad capability that must be avoided for apps. |
| "Binding port 80 proves `CAP_NET_BIND_SERVICE`." | Unprivileged port start sysctl may allow binding without the capability. |
| "Ping working means `NET_RAW` is present." | Ping sockets/ICMP permissions may permit it without `NET_RAW`. |
| "Read-only rootfs makes every volume read-only." | Separate RW mounts remain writable. |
| "Read-only rootfs blocks reading Secrets." | No; it restricts writes to rootfs, not reading data allowed to the app. |
| "Writing `/etc` failing proves RO rootfs." | Non-root can hit `EACCES` from DAC even when rootfs is RW. |
| "Writing `/tmp` succeeding proves RW rootfs." | `/tmp` may be an RW tmpfs/`emptyDir` layered over an RO rootfs. |
| "`EROFS` and `EACCES` mean the same thing." | `EROFS` indicates an RO mount; `EACCES` indicates access/DAC denial. |
| "No positive control is needed." | Without a positive control, negative failures might stem from image/UID setup. |
| "`readOnlyRootFilesystem` restricts network egress too." | No; network policy is a separate layer. |
| "PSS Restricted enforces `readOnlyRootFilesystem: true` automatically." | Upstream PSS omits that requirement; use a separate policy. |
| "PSS Restricted PASS proves runtime enforcement." | PSS evaluates object policy, not kernel runtime effectiveness. |
| "Admission dry-run PASS means the Pod will definitely run." | Validates part of API/admission only; node/runtime still need testing. |
| "Pod-level `securityContext` drops capabilities for every container." | Capabilities/RO rootfs/`allowPrivilegeEscalation` are container-level fields. |
| "Main app PASS means the whole Pod PASSes." | Sidecars/init/ephemeral containers may carry different settings. |
| "No need to check Windows since the Pod has a Linux template." | Mixed-OS clusters require OS-specific validation and node matching. |
| "Kubernetes `RuntimeDefault` matches Docker default identically." | Runtimes/versions/profiles can differ. |
| "A self-imposed seccomp filter proves Docker default." | Proves only the self-added filter; other sources must verify default profiles. |
| "Fix missing `Localhost` profile by using `Unconfined`." | Distribute and verify the approved profile across nodes instead. |
| "One PASS on amd64 suffices for arm64." | Syscall numbers, kernels, runtimes, and image binaries can differ. |
| "Rootless Docker means no capability checks needed." | User namespaces alter semantics; effective state still needs inspection. |
| "Empty runtime logs mean policy has zero violations." | Monitoring coverage or retention may be missing. |
| "Test failure due to unpulled image is a security FAIL." | Classify as setup/`NOT EXECUTED`, not a kernel policy verdict. |
| "Test script exit 0 means secure." | Review assertions, expected outcomes, and gaps. |
| "Passing a gate by changing test expectations is fine." | Test oracles must tie to policy and be pre-reviewed. |
| "Writing a host file for a quick test is harmless." | Labs never mount hosts or write outside containers. |
| "Delete a suspected compromised Pod before collecting evidence." | IR requires preservation, approvals, and chain of custody. |
| "Capability exceptions never need expiry." | Every exception needs an owner, justification, scope, expiry, and monitoring. |
| "A manifest PASS equals PASS for every node." | Requires node/CRI/kernel-scoped runtime conformance and drift checks. |

## 27. Forty-Five Review Questions with Answers

**1. What are the three evidence layers in security validation?**  
Desired/declared state, effective runtime state, and observed behavior—plus operational/drift evidence for ongoing assurance.

**2. What is seccomp?**  
A Linux kernel mechanism restricting syscalls via modes and seccomp filters.

**3. What does `Seccomp: 2` mean?**  
The process is in seccomp filter mode; it does not identify which filter or which syscalls are denied.

**4. What does `Seccomp: 0` mean?**  
The process has no seccomp mode at observation time—a policy violation if filtering is required.

**5. Does seccomp control file pathnames directly?**  
No. It inspects syscall metadata via BPF rules and does not replace DAC/LSM/mount access controls.

**6. Whose profile is `RuntimeDefault`?**  
The default profile supplied by the container runtime; its contents depend on runtime/version/config.

**7. How does `Localhost` differ from `RuntimeDefault`?**  
`Localhost` uses a platform-managed profile file on the node; `RuntimeDefault` uses the runtime default.

**8. Why avoid `Unconfined` when debugging production?**  
It disables seccomp confinement, widens the attack surface, and may violate policy.

**9. What does `Seccomp_filters` report?**  
The number of filters reported by the kernel if supported, not their rules or whether a specific syscall is blocked.

**10. Is an `EPERM` definitely caused by seccomp?**  
No; capabilities, LSMs, DAC, kernel checks, and user namespaces can also cause errors.

**11. Why run controlled syscall-level tests?**  
To prove a specific syscall is denied by an identified filter rather than inferring from mode alone.

**12. Does Lab D prove Docker `RuntimeDefault` blocks `getpid`?**  
No. Lab D attaches a supplementary filter inside the test process; that is not a `RuntimeDefault` rule.

**13. Why does Lab D run only on Linux x86_64?**  
Syscall numbers and audit architecture constants in the script are x86_64-specific; other architectures need matching codes/profiles.

**14. What are Linux capabilities?**  
Units of kernel privilege split from traditional superuser authority, managed across multiple capability sets.

**15. What does `CapEff` mean?**  
The effective capability set checked by the kernel during privilege enforcement.

**16. What does `CapBnd` mean?**  
The bounding set limiting capabilities obtainable across `exec`; not the currently active set.

**17. Does non-root automatically make `CapBnd` zero?**  
No. Capabilities must be explicitly dropped and verified at runtime.

**18. What is `drop: ["ALL"]` used for?**  
Instructs the runtime to drop all default capabilities, adding back only approved exceptions if needed.

**19. When is `CAP_NET_BIND_SERVICE` used?**  
In kernel setups requiring the capability to bind low ports; inspect sysctl and prefer unprivileged ports first.

**20. Why is binding port 80 a poor test for `CAP_NET_BIND_SERVICE`?**  
`net.ipv4.ip_unprivileged_port_start` in the namespace may allow unprivileged binding.

**21. Why avoid `CAP_SYS_ADMIN` for applications?**  
It has an excessively broad scope covering many sensitive kernel/host operations.

**22. What does `allowPrivilegeEscalation: false` relate to?**  
Linux `no_new_privs` to block gaining privileges across `exec`; it does not drop existing capabilities.

**23. Does `NoNewPrivs=1` prove Secrets cannot be read?**  
No. Secret access depends on DAC/mounts/APIs/RBAC and separate identities.

**24. What does `readOnlyRootFilesystem: true` protect?**  
Restricts writes to the container's root filesystem mount; does not make other volume mounts read-only.

**25. Does RO rootfs block writes to `emptyDir`?**  
Not if `emptyDir` is mounted RW and user permissions allow writing.

**26. Does RO rootfs block writes to a PVC?**  
Not by default; an RW PVC remains writable per mount mode and DAC/ACLs.

**27. Why is testing writes to `/etc` under UID 10001 insufficient?**  
The directory may be root-writable only; `EACCES` occurs even when rootfs is RW.

**28. Why use a same-UID positive control?**  
To prove the path is writable when rootfs is RW, making the RO negative test specific.

**29. How do `EROFS` and `EACCES` differ?**  
`EROFS` indicates a read-only mount/filesystem; `EACCES` indicates permission denial with multiple possible causes.

**30. Can `/tmp` still be writable when rootfs is RO?**  
Yes, if `/tmp` is an explicitly mounted RW tmpfs or `emptyDir`.

**31. What should you do when an app needs temp files under RO rootfs?**  
Use a narrow writable mount with proper limits/permissions rather than disabling RO rootfs entirely.

**32. What role does `fsGroup` play in Lab E?**  
Adjusts group ownership/permissions on supported volumes so non-root UIDs/GIDs can write.

**33. How does `volumeMounts[].readOnly` differ from `readOnlyRootFilesystem`?**  
The former applies to a single volume mount in a container; the latter applies to the root filesystem.

**34. Does PSS Restricted automatically enforce `readOnlyRootFilesystem: true`?**  
No. A separate policy-as-code rule is required if mandated by the organization.

**35. Which notable Linux fields does PSS Restricted check?**  
Drop `ALL` capabilities, disallow privilege escalation, seccomp profile, and non-root per version/OS, among other restrictions.

**36. Why inspect init containers?**  
Init containers carry separate `securityContext` settings and can write to volumes or modify state before the app starts.

**37. Can a Pod with `RuntimeDefault` seccomp have an `Unconfined` sidecar?**  
A container can override per API/runtime/policy; inspect every container and enforce at admission.

**38. Does server-side dry-run prove runtime enforcement?**  
No; it tests API/admission without persisting or running processes on nodes.

**39. Do static Rego rules replace kernel tests?**  
No; rules evaluate manifest inputs, not running kernel processes.

**40. Why don't Docker tests fully represent Kubernetes?**  
CRI, nodes, mount layouts, defaults, and admission configs can differ.

**41. Which fields must be recorded to reproduce a test?**  
Image digest, context/cluster, node OS/kernel/arch/CRI, `securityContext`, mount layout, commands, actual output/errno/timestamps, and policy version.

**42. What do you conclude when lacking node/runtime access?**  
`UNKNOWN` for unverified runtime aspects—never PASS, and never request admin privileges yourself.

**43. What should you do upon seeing seccomp denials after an upgrade?**  
Identify syscall/arch/app path, compare runtime profiles/versions, audit, and run controlled tests—never enable `Unconfined`.

**44. If the main app PASSes yet a sidecar FAILs, what is the Pod verdict?**  
FAIL/needs remediation when policy covers all containers; never declare PASS from the main app alone.

**45. When can a security validation finding be closed?**  
After fixing at the source, passing CI/admission and scoped runtime tests, verifying app/SLO stability, confirming exception owners, and establishing evidence/monitoring/rollback.

## 28. Production Checklist: Validating Seccomp, Capabilities, and Write Permissions

### 28.1. Scoping and Reproducibility

- [ ] Cluster/context, namespace, workload, owner, and environment identified.
- [ ] Image pinned by immutable digest; test image matches workload OS/arch with approved provenance.
- [ ] Node OS/architecture, kernel, Kubernetes, kubelet, and container runtime/CRI versions recorded.
- [ ] Main, init, sidecar, and ephemeral containers in scope inventoried.
- [ ] Genuine writable path requirements documented per container.
- [ ] Every test records command, expected result, actual result, exit status, source, and timestamp.
- [ ] Positive and negative controls exist for tests prone to permission confusion.
- [ ] No secrets, host mounts, `privileged`, raw tokens, or exploit payloads used in tests.
- [ ] No privileged agents/`binfmt`/QEMU/host tooling installed for labs.
- [ ] Unexecuted or unobservable checks recorded as `UNKNOWN`/`NOT EXECUTED`.

### 28.2. Seccomp Validation

- [ ] Linux Pods declare `RuntimeDefault` or approved `Localhost` with policy ID.
- [ ] No container-level `Unconfined` overrides violate policy.
- [ ] If using `Localhost`, profile is distributed and verified across all eligible nodes.
- [ ] Process `Seccomp` mode and `Seccomp_filters` (when supported by kernel) inspected.
- [ ] Runtime seccomp profile identity/version verified when required.
- [ ] Syscall-specific deny cases tested for exact syscall/arch/profile per policy, not inferred from mode 2.
- [ ] Ambiguous `EPERM` errors never used as sole seccomp proof.
- [ ] Runtime/kernel audit evidence collected if policy requires rule-level assurance.
- [ ] Conformance tests executed across representative Linux amd64/arm64 node pools.
- [ ] Seccomp defaults re-evaluated on runtime/kernel upgrades.

### 28.3. Capability and Privilege Validation

- [ ] Container `capabilities.drop` includes `ALL` per baseline.
- [ ] `CapInh`/`CapPrm`/`CapEff`/`CapBnd`/`CapAmb` observed and compared against allowlists.
- [ ] No `SYS_ADMIN`, `NET_ADMIN`, `SYS_PTRACE`, or excess privileges outside approved exceptions.
- [ ] Any `NET_BIND_SERVICE` add-back has business need, owner, and evidence.
- [ ] Low-port bind/`ping` never used as sole capability oracle.
- [ ] `allowPrivilegeEscalation: false` yields `NoNewPrivs: 1` on Linux test processes.
- [ ] Containers are not `privileged` and hold no policy-violating host namespace/device/socket grants.
- [ ] `runAsNonRoot`/UID/GID align with image filesystem/volume ownership.
- [ ] App binary filecaps/setuid bits checked if required by threat model.
- [ ] Capability exceptions carry scope, expiry, and revalidation triggers.

### 28.4. File Write Permissions

- [ ] `readOnlyRootFilesystem: true` declared for every required Linux app container.
- [ ] Actual root mount verified read-only via `mountinfo`/behavior.
- [ ] Same-UID RW positive control succeeds on the selected probe path.
- [ ] Same-UID RO negative control fails due to RO rootfs, not merely DAC/LSM.
- [ ] Application starts cleanly with RO rootfs; cache/temp/pid/socket paths explicitly mounted.
- [ ] Writable `emptyDir`/tmpfs/PVCs exist only at needed paths with size/resource caps.
- [ ] `fsGroup`, UID/GID, and volume ownership permissions tested effectively per volume type.
- [ ] Secret/ConfigMap/projected volumes mounted read-only per need.
- [ ] Writable PVC/bind mounts reviewed separately; RO rootfs never mistaken for PVC protection.
- [ ] `hostPath`/runtime sockets/host root mounts forbidden in app namespaces absent approved exceptions.
- [ ] No writable paths for app binaries/trust stores unless strictly necessary.
- [ ] Enabling read-only does not break logging, monitoring, or app health.

### 28.5. Policy/Admission/CI and Operations

- [ ] CI static rules inspect Pod/controller templates and init/sidecar/ephemeral containers.
- [ ] PSS `enforce`/`warn`/`audit`/version and exemptions clearly understood.
- [ ] Custom `readOnlyRootFilesystem` policy exists if mandated by the organization; not left to PSS Restricted.
- [ ] Admission negative dry-runs tested in sandbox under active mode.
- [ ] CI gates fail closed on missing/invalid inputs or tool errors; never treat `deny=[]` on empty input as PASS.
- [ ] Runtime/canary tests run on supported nodes/CRI/OS/architectures.
- [ ] Every policy violation has rule ID, owner, remediation, escalation, and rollback.
- [ ] Monitoring detects seccomp denials, capability drift, and mount changes within scope.
- [ ] Validation re-runs when images, node runtimes, kernels, admission, or volume designs change.
- [ ] Retention and access controls govern logs/evidence without storing secrets.
- [ ] Runbooks clearly separate security findings from suspected compromises without premature evidence deletion.

### 28.6. Release-Blocking Criteria

Block release or require a policy exception when:

- Seccomp is required yet runtime mode is wrong or unverifiable.
- Capabilities exist outside allowlists or `drop ALL` is absent on any container.
- Rootfs must be RO yet an unexplained writable root path exists or policy declaration is missing.
- The app runs only by enabling `privileged`/`Unconfined`/`SYS_ADMIN` without security design approval.
- A sidecar/init/ephemeral container violates baseline yet was skipped by checkers.
- Runtime evidence is missing for mandatory node pools, or CI/admission tests fail.

Never block solely due to a poorly written test with a bad expectation; verify the oracle, permissions, and setup first. Equally, never flip FAIL to PASS because of deadline pressure.

## 29. Validation Record Template and Verdict Aggregation Rules

### 29.1. Evidence Record Template

~~~text
CONTAINER SECURITY VALIDATION RECORD
Review ID / UTC timestamp:
Module / chapter / lesson:
Environment / cluster / namespace:
Workload / owner / deployment revision:
Pod UID / container name / container ID:
Image repository / immutable digest:
Node OS / arch / kernel / runtime / Kubernetes version:
Policy version / reviewer:

DECLARED SETTINGS
  Pod-level seccomp profile:
  Container-level seccomp override:
  Capabilities drop/add:
  allowPrivilegeEscalation:
  runAsNonRoot / runAsUser / runAsGroup / fsGroup:
  readOnlyRootFilesystem:
  Volume mounts and writable path allowlist:

EFFECTIVE PROCESS STATUS
  Seccomp mode:
  Seccomp_filters:
  NoNewPrivs:
  CapInh:
  CapPrm:
  CapEff:
  CapBnd:
  CapAmb:
  Root mount mode:
  Writable mount evidence:

BEHAVIORAL TESTS
  RW positive control command / exit code:
  Rootfs RO negative command / errno:
  Approved volume positive command / exit code:
  Seccomp specific rule test / profile ID (if required):
  Application smoke test:
  Admission negative dry-run (if required):

GATE DECISIONS
  Seccomp: PASS / FAIL / UNKNOWN
  Capabilities: PASS / FAIL / UNKNOWN
  No-new-privileges: PASS / FAIL / UNKNOWN
  Rootfs and mounts: PASS / FAIL / UNKNOWN
  CI/admission: PASS / FAIL / UNKNOWN
  Runtime compatibility: PASS / FAIL / UNKNOWN
  Overall policy verdict:

EVIDENCE AND GOVERNANCE
  Command/output evidence references:
  Evidence checksum / collection time:
  Redaction scope:
  Deviations, exceptions, owner and expiry:
  Missing coverage / responsible owner:
  Remediation and rollout plan:
  Rollback target digest:
  Next review trigger:
~~~

Never place raw credentials, `/proc/self/environ`, Secret contents, kubeconfigs, or customer data into records. For unreadable or untested items, record `UNKNOWN` and the missing source/evidence.

### 29.2. Aggregation Rules

- **PASS:** all mandatory checks in scope have valid declared/effective/behavioral evidence, zero expired exceptions, and no skipped containers or node pools.
- **FAIL:** a mandatory control is genuinely violated, such as forbidden rights in `CapBnd`, Pod seccomp overridden to `Unconfined`, or non-RO rootfs where mandated.
- **UNKNOWN:** unexecuted, missing evidence, unsupported tool/runtime, Pod failed to start, broken test setup, or unattributed denial cause. Under fail-safe gating, `UNKNOWN` never becomes `PASS`.

**Never infer cluster-wide PASS** from a single canary. Verdicts remain strictly scoped to workload, container, image digest, OS/arch, node pool, timestamp, and policy version.

### 29.3. Minimum Executive/Owner Summary Template

~~~text
VALIDATION RESULT
STATUS: PASS / FAIL / UNKNOWN
SCOPE: Linux container name, immutable image digest, namespace, node pool
SECCOMP: declaration; observed mode; rule-level result or gap
CAPABILITIES: CapEff/CapBnd, drop/add baseline
NO_NEW_PRIVS: 0/1 observation and declaration
ROOTFS: RO declaration + mountinfo + RW/RO test results
WRITABLE MOUNTS: approved paths, limits, actual write test
WORKLOAD HEALTH: startup/functionality after hardening
EVIDENCE: source, time, command, redacted output, checksum
EXCEPTIONS: owner, justification, expiry
BLOCKERS: missing tools, platform, runtime or authority
NEXT ACTION: remediation/canary/retest/approval
~~~

### 29.4. Re-Check After Every Change

Even after fixing findings, changing an image digest can change file permissions/UIDs/entrypoints; changing node pools can alter default runtime seccomp profiles; changing volume mounts can open writable paths. Bind validation to release digests and periodic drift detection rather than marking "permanently complete."

## 30. Official References and Version Scope

The upstream sources below clarify Linux kernel semantics, Docker runtime behavior, and Kubernetes API/Pod Security Standards. Verify **exact running versions** of your cluster, node OS/kernel, container runtime, and policy tools before promoting examples to production gates.

| Reference | What to Cross-Check |
| --- | --- |
| [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html) | Modes, seccomp filters, return actions, `no_new_privs`, and kernel conditions |
| [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) | Capability sets, bounding/ambient, exec transitions, and permission checks |
| [Linux proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) | `CapInh/Prm/Eff/Bnd/Amb`, `Seccomp`, and `NoNewPrivs` fields |
| [Docker seccomp security profiles](https://docs.docker.com/engine/security/seccomp/) | Default profile, syscalls, and how the runtime applies filters |
| [Docker Engine security](https://docs.docker.com/engine/security/) | Namespaces, capabilities, and daemon/host trust boundaries |
| [Docker container run CLI](https://docs.docker.com/reference/cli/docker/container/run/) | `--cap-drop`, `--cap-add`, `--read-only`, `--security-opt`, `--tmpfs` |
| [Docker tmpfs mounts](https://docs.docker.com/engine/storage/tmpfs/) | Writable tmpfs, size/options, and data lifecycle |
| [Kubernetes Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) | Pod/container `securityContext`, Linux capabilities, seccomp, `readOnlyRootFilesystem`, `fsGroup` |
| [Kubernetes Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/) | `RuntimeDefault`, `Localhost` profiles, seccomp conformance, and examples |
| [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) | Baseline/Restricted, Linux-only fields, and what upstream PSS actually enforces |
| [Kubernetes Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) | Enforce/audit/warn, versioned namespace policies, and exemptions |
| [Kubernetes Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/) | Seccomp, Linux capabilities, SELinux/AppArmor, and kernel security boundaries |
| [Kubernetes Windows security](https://kubernetes.io/docs/concepts/security/windows-security/) | Windows-specific runtime protection vs. Linux security fields |
| [Kubernetes Security Checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Hardening, admission, images, nodes, and runtime security |
| [Kubernetes Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) | Audit event fields, retention/evidence, and policy coverage |
| [OPA Rego policy language](https://www.openpolicyagent.org/docs/policy-language) | Rego expressions, sets, deny tests, and schema validation in CI |

### 30.1. Version Differences to Re-Verify

1. **Docker/CRI/runtime defaults:** the list of syscalls allowed/blocked by `RuntimeDefault` can change.
2. **Linux kernel/`libseccomp`:** supported syscall names/numbers, `Seccomp_filters`, return actions, and CPU arch behavior.
3. **Kubernetes/PSS:** Linux-only rules and `spec.os.name` per release; `readOnlyRootFilesystem` is a supplementary organizational rule, not an upstream Restricted default.
4. **Kubelet/runtime profile distribution:** `Localhost` requires consistent profile rollout on nodes.
5. **Volumes/CSI/`fsGroup`:** ownership, `readOnly` mount semantics, tmpfs, and storage limits depend on driver/node/platform.
6. **User namespaces/rootless mode:** capability sets and host DAC mappings differ from standard non-root containers.
7. **OPA/Rego/admission tools:** versions, schemas, input paths, and missing-data behavior must be fixture-tested.
8. **Mixed OS:** Windows does not implement Linux seccomp/capabilities/RO rootfs identically; handle via separate branch.

### 30.2. Citing Evidence in Work Records

Record **document title and version**, not just URLs—for example, Kubernetes API version, kernel release, Docker Engine/CRI version, policy revision, profile file hash, image digest, and exact command. Never cite Docker `RuntimeDefault` test results for a cluster using a different CRI without matching verification.

## 31. Conclusion: Validate Reality, Not Just YAML

**Seccomp** constrains Linux process syscalls; assessing it requires inspecting declarations, `Seccomp` mode/filter status, and—where policy requires—reproducible syscall-specific tests or audits. `Seccomp: 2` does not identify which profile is active. **Capabilities** govern kernel privileges: drop `ALL`, inspect `CapEff`/`CapBnd` and other masks, and never equate non-root with zero capabilities. **No-new-privileges** curtails escalation across `exec` without stripping existing privileges.

**Read-only root filesystem** limits modifying root image/app files and persisting on the writable layer, yet an `emptyDir`, tmpfs, or RW PVC remains writable. Therefore, test **the same UID and image** in RW state to prove writability, in RO state to prove write denial, and with an explicit RW mount to prove legitimate functionality. Distinguish `EROFS` from `EACCES`, review writable path allowlists, and never treat `readOnlyRootFilesystem` as a substitute for DAC/LSMs, Secrets/NetworkPolicy, or volume governance.

In Kubernetes, Pod Security Standards Restricted constrains seccomp/capabilities/privilege escalation on Linux, **yet does not enforce `readOnlyRootFilesystem` by default**. Complete validation needs custom CI/admission rules, evaluation across all main/init/sidecar/ephemeral containers, and verification of process/mount behavior on the exact node OS/architecture/CRI. Flags like `RuntimeDefault`, `drop: ALL`, and `readOnlyRootFilesystem: true` become meaningful evidence only when bound to a workload, image digest, Pod UID/containerID, runtime/version, expected outcome, and actual test result.

This lesson provides unprivileged Docker/Kubernetes labs, an x86_64 sandbox seccomp self-filter exercise, offline auditing data, troubleshooting tables, policy examples, a PASS/FAIL/UNKNOWN model, and a production checklist. No single test proves a container is "completely safe"; the goal is catching **policy drift, excess privileges, and unintended writable paths** early with reproducible evidence and zero disruption to live operations.

In **DEVSECOPS_CONTAINER_SECURITY**, sound security validation must both **prevent privilege overreach** and **keep applications running under least privilege**, backed by owners, evidence, rollbacks, and revalidation schedules across image, node, or runtime changes. When a control cannot be measured, mark `UNKNOWN` and gather evidence instead of turning an observability gap into `PASS`.
