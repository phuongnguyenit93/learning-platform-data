# Dropping Capabilities and Prohibiting Privilege Escalation

> **Chapter:** Runtime Configuration  
> **Lesson:** Dropping Capabilities and Prohibiting Privilege Escalation  
> **Scope:** `DEVSECOPS_CONTAINER_SECURITY` — container security across the build pipeline, image distribution, and workload execution. This lesson focuses on **Linux process privileges at runtime**, how to restrict Linux capabilities, and how to prevent processes from gaining additional privileges when executing other programs, especially in Docker and Kubernetes.

## 1. Why Do Containers Need Fewer Privileges Than the Default?

An application image may already be CVE-scanned, have an SBOM generated, be signed, and be stored in a secure registry. However, when the application runs, an attacker can still exploit a bug in the process to attempt unauthorized data reads, network operations, or kernel interactions. Because all containers on a Linux node share the host kernel, **container process privileges** form a critical part of the defensive model.

Some workloads only need to open an HTTP port on `8080` and read a configuration file. They typically do not need privileges such as:

- Creating raw network sockets (related to `CAP_NET_RAW`).
- Changing UID/GID arbitrarily via `CAP_SETUID` or `CAP_SETGID`.
- Bypassing file permission checks with `CAP_DAC_OVERRIDE`.
- Performing broad mount/namespace operations via `CAP_SYS_ADMIN`.
- Inspecting other processes using `CAP_SYS_PTRACE` or loading kernel modules.

**Principle:** Start by **dropping all capabilities**, add back only privileges genuinely required and verified, and **prevent processes from gaining new privileges on `execve()`**. In Kubernetes, the typical pairing is:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

These two settings **complement** each other but are **not equivalent**. Dropping capabilities reduces the process's current privileges and ability to grant privileges; `allowPrivilegeEscalation: false` requests preventing additional privileges from being acquired during program execution via the Linux `no_new_privs` mechanism.

### Learning Objectives

After this lesson, learners can:

1. Explain why UID 0, Linux capabilities, `privileged`, and `no_new_privs` are distinct concepts.
2. Read `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, `CapAmb`, and `NoNewPrivs` in `/proc/<pid>/status`.
3. Configure Docker containers with `--cap-drop ALL` and `--security-opt no-new-privileges`.
4. Create Kubernetes Pods with `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false`, non-root UID, and appropriate seccomp.
5. Evaluate when a `NET_BIND_SERVICE` exception is needed; avoid granting `SYS_ADMIN` or `privileged` to fix application errors.
6. Test via runtime commands, server-side admission, and policy checks; diagnose permission errors rather than disabling protections wholesale.
7. Design checklists and broad rollout practices for real workloads, including init containers, sidecars, and CI builds.

**Lab prerequisites:** familiarity with Docker CLI, Pods, Deployments, ServiceAccounts, and basic `kubectl`; access to a **test** Docker/Kubernetes environment. Capability inspection commands apply to **Linux containers**; Windows containers have a different security model and do not directly use Linux capability fields.

## 2. What Are Linux Capabilities?

Linux historically had a coarse split between "root can do anything" and "non-root is restricted." Capabilities divide many special kernel privileges into **smaller units**, allowing each privilege to be granted or dropped independently. This is a **per-process/thread** mechanism; effective authority also depends on user namespaces, kernel version, LSMs, seccomp, and other settings.

Examples:

| Capability | Typical privilege | Why normal apps usually do not need it |
| --- | --- | --- |
| `CAP_NET_BIND_SERVICE` | Bind privileged TCP/UDP ports, typically below 1024 | Web apps can listen on port 8080 and let Service/Ingress route traffic |
| `CAP_NET_RAW` | Certain raw/packet socket operations | Normal REST APIs only use standard TCP/UDP sockets |
| `CAP_CHOWN` | Change file ownership in ways requiring privilege | Images should already have correct ownership before running |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC read/write/execute permission checks | Grant least-privilege file permissions instead of bypassing checks |
| `CAP_FOWNER` | Bypass certain checks requiring the process to own the file | Create files with appropriate UID/GID instead of loosening checks |
| `CAP_SETUID`, `CAP_SETGID` | Change UID/GID within capability scope | Application processes should normally run with fixed UID/GID |
| `CAP_KILL` | Send signals to processes beyond normal owner restrictions | App containers do not need to interfere with other processes |
| `CAP_SYS_CHROOT` | Perform certain `chroot` operations | Filesystem is normally already packaged by the runtime |
| `CAP_SYS_PTRACE` | Inspect/control processes with broad privilege | Risks exposing memory, tokens, or secrets of other processes |
| `CAP_SYS_ADMIN` | Very broad administrative set, including many mount/namespace operations | High-risk privilege, unsuitable for normal business apps |
| `CAP_SYS_MODULE` | Load/unload kernel modules | Normal workloads must not modify the host kernel |
| `CAP_SYS_TIME` | Modify system clock within kernel bounds | Apps can read time without setting system time |
| `CAP_MKNOD` | Create special device files within granted limits | Apps should not create device nodes |
| `CAP_SETPCAP` | Certain capability management operations | Usually unnecessary if the process does not manage privileges |

**Note:** this table is a high-level summary; effective permissions also depend on kernel version and namespaces. For instance, binding low ports may change if `net.ipv4.ip_unprivileged_port_start` is configured differently from the default. Do not infer that a command succeeding proves a specific capability is present without measuring actual conditions.

### 2.1. What Capabilities Do Not Solve

- They do not fix vulnerabilities in application code or base images; scanning, SBOMs, and image controls remain essential.
- They do not replace user namespaces, non-root UIDs, seccomp, AppArmor/SELinux, network policies, or volume restrictions.
- They do not prevent data from being read by a process **already permitted** to read the file or call the API.
- They do not create a VM-grade security boundary: containers still share the host kernel.
- They do not guarantee a safe sandbox if the container runs `privileged`, shares host namespaces, mounts the Docker/CRI socket, or receives other dangerous privileges.

## 3. Distinguishing Root, Capabilities, and Privileged Mode

### 3.1. UID 0 Does Not Equal "Has All Capabilities"

Inside a container, a process can have UID 0 while its capability sets are cleared. Conversely, a non-root process can be granted a specific capability depending on runtime configuration. Therefore, observe **both UID and capability sets**, not just `id`.

| Scenario | Assessment |
| --- | --- |
| `runAsUser: 0`, default capabilities | Often holds more privileges than the app needs; depends on runtime |
| `runAsUser: 0`, `drop: ["ALL"]` | Restricts many kernel privileges, yet UID 0 can still act on root-owned files within DAC scope |
| `runAsNonRoot: true` and `drop: ["ALL"]` | Suitable for many applications; reduces both UID and capability privileges |
| `privileged: true` | Significantly widens the security boundary; a "drop ALL" policy cannot be considered equivalent protection |
| Non-root but mounts host socket/runtime control API | Can still control the host via that API if permitted; a low UID does not compensate for architectural exposure |

**Do not build policy solely around "the image does not run as root."** Inspect capabilities, NNP, volume mounts, namespaces, devices, syscall profiles, and ServiceAccount/RBAC as well.

### 3.2. Why Is a Privileged Container a Serious Exception?

`privileged: true` grants a container broad access to devices and kernel privileges exposed by the runtime, far exceeding the needs of an HTTP service, queue worker, or cron job. Kubernetes documents `allowPrivilegeEscalation` as **always effectively true** for privileged containers or those with `CAP_SYS_ADMIN`; do not rely on `allowPrivilegeEscalation: false` to "lock down" a workload that already has these rights.

**Review rule:** If a fix introduces `privileged: true` or `CAP_SYS_ADMIN`, require technical justification, host-scope assessment, threat model review, and less-privileged alternatives before approval. Never use these two settings as default troubleshooting steps.

## 4. The Five Capability Sets and Reading Process State

Linux manages multiple capability sets, each governing part of a process's privilege lifecycle:

| `/proc/<pid>/status` field | Name | High-level meaning |
| --- | --- | --- |
| `CapInh` | Inheritable | Capabilities eligible to participate in inheritance rules across `execve()` |
| `CapPrm` | Permitted | Maximum set of capabilities the process can currently activate under kernel rules |
| `CapEff` | Effective | Capabilities the kernel checks when the process performs privileged operations |
| `CapBnd` | Bounding | Limits the ability to gain capabilities from files across `execve()`; critical to prevent "re-acquiring" dropped privileges |
| `CapAmb` | Ambient | Set that can be preserved across ordinary `execve()` under kernel-defined conditions |

Sets are represented as **hexadecimal bitmasks**, not string lists. Do not rely on `CapEff=0` alone to declare a process permanently unable to hold capabilities: you must also inspect `CapPrm`, `CapBnd`, `CapAmb`, and `execve()` rules.

Observation command on Linux:

```sh
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
```

**Illustrative** example when all capabilities are dropped and NNP is enabled:

```text
CapInh:  0000000000000000
CapPrm:  0000000000000000
CapEff:  0000000000000000
CapBnd:  0000000000000000
CapAmb:  0000000000000000
NoNewPrivs: 1
```

These values are a lab target, **not a guarantee that every runtime and kernel version always prints identically**. When reading `/proc/self/status`, note that `grep` itself is a separate process; read `/proc/1/status` to inspect container PID 1. Tools like `capsh` or `getpcaps` can decode bitmasks if installed in a lab environment; do not add them to production images solely for debugging.

## 5. `no_new_privs` and `allowPrivilegeEscalation: false`

### 5.1. What Does `no_new_privs` Do?

Linux provides the `no_new_privs` (NNP) flag. When enabled, `execve()` cannot grant higher privileges than the process would otherwise have without privilege-elevation mechanisms on the executable. For example:

- Programs with the **setuid** bit cannot use `execve()` to gain a new privileged UID, which NNP blocks.
- **File capabilities** cannot be used to elevate permitted capabilities across `execve()` when blocked by NNP.
- Certain other protections cannot be relaxed through `execve()`.

NNP is inherited by child processes and cannot simply be turned off once enabled. In OCI/container runtimes, setting `noNewPrivileges` instructs the runtime to enable the corresponding kernel flag.

### 5.2. What Does NNP **Not** Do?

- **It does not drop capabilities the process already holds.** If an app already possesses a powerful capability, `NoNewPrivs: 1` does not remove it.
- **It does not turn UID 0 into non-root.** The current UID remains unchanged.
- **It does not prevent logic bugs, RCE, kernel exploits, secret exposure, or network calls** using already-held privileges.
- **It does not replace seccomp or LSMs.** It primarily restricts **acquiring new** privileges upon execution.
- **It does not act as a boundary for privileged containers.** Base privileges must be removed first.

Thus, the standard triad for applications is **non-root UID + drop ALL + no_new_privs**. Add seccomp, read-only rootfs, network policies, admission controls, and ServiceAccount restrictions as needed.

### 5.3. Mapping Between Docker and Kubernetes

| Goal | Docker CLI (Linux) | Kubernetes (Linux) |
| --- | --- | --- |
| Drop default capabilities | `--cap-drop=ALL` | `securityContext.capabilities.drop: ["ALL"]` |
| Add a required capability | `--cap-add=NET_BIND_SERVICE` | `securityContext.capabilities.add: ["NET_BIND_SERVICE"]` |
| Prohibit escalation via exec | `--security-opt no-new-privileges` | `securityContext.allowPrivilegeEscalation: false` |
| Run non-root | `--user 10001:10001` | `runAsNonRoot: true`, `runAsUser: 10001` |
| Read-only root filesystem | `--read-only` | `readOnlyRootFilesystem: true` |
| Seccomp | Default or runtime-supported profile | `seccompProfile.type: RuntimeDefault` |

In Kubernetes, `capabilities` and `allowPrivilegeEscalation` are set in **each container's `securityContext`**, not only in the Pod's `spec.securityContext`. `runAsNonRoot`, UID/GID, and `seccompProfile` can be set at the Pod level and/or container level following precedence rules.

## 6. Recommended Runtime Baseline for Linux Applications

For a web service or worker that does not require special kernel privileges:

1. **Run non-root**, with fixed UID/GID and filesystem ownership configured at build time or via volume settings.
2. **Drop all capabilities:** do not implicitly retain default runtime privileges.
3. **Enable NNP:** prevent gaining extra privileges via setuid/file capabilities during exec.
4. **Seccomp RuntimeDefault:** restrict syscalls using the runtime's default profile; do not assume it is identical across all nodes.
5. **Read-only root filesystem** if supported by the app; mount dedicated volumes/`emptyDir` only where writes are genuinely needed.
6. **No `privileged`, no host namespaces, no mounting container runtime sockets or sensitive `hostPath`s.**
7. **Do not automount ServiceAccount tokens** if the app does not call the Kubernetes API.
8. **Scope privileges per container:** app containers, sidecars, and init containers have different needs, and each must be reviewed.
9. **NetworkPolicy and resource limits** per environment; these do not replace dropping capabilities.
10. **Verify in CI, admission, and on live processes**, not only during YAML review.

### 6.1. Why Drop `NET_RAW`?

Some runtimes grant `NET_RAW` by default. For typical HTTP applications, permission to create raw/packet sockets is usually unnecessary. Retaining it widens the network-stack interaction surface. Distinguish Linux behavior in user/network namespaces from tools requiring raw sockets, such as certain types of `ping` or network diagnostics. Do not keep it just so `ping` works; prefer TCP/HTTP health checks or separate least-privilege observability tools.

### 6.2. Why Drop `CHOWN`/`SETUID`/`DAC_OVERRIDE`?

Instead of running containers with privileges to change ownership or bypass file permissions, prepare the filesystem in the build pipeline: `COPY` with appropriate ownership, provide explicit writable paths, and configure consistent UIDs/GIDs. This also reduces drift between tested images and production containers.

## 7. Lab A — Inspecting Capabilities and NNP with Docker

**Goal:** observe the shift from default settings to reduced privileges; verify kernel flags without performing any exploit actions.

**Prerequisites:** Docker Engine running Linux containers on a lab machine/VM; Docker permissions; ability to pull `alpine:3.21`. Do not run examples on production hosts or Docker daemons running critical workloads. Image tags are for lab convenience; production must verify sources and pin reviewed digests.

### Step 1 — Observe Default Docker Configuration

```bash
docker run --rm alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Record:** PID 1's UID, `CapEff`, `CapBnd`, and `NoNewPrivs`. Do not paste hex values from examples into reports as actual measurements; values vary by Docker version, rootless/user namespace mode, and daemon configuration.

**Common expectation:** a container running with default UID 0 is granted several capabilities by the runtime; NNP may not be enabled. However, if the Docker daemon, security policy, or rootless mode imposes tighter restrictions, output may differ.

### Step 2 — Drop ALL and Prohibit Privilege Escalation

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  --read-only \
  --pids-limit 128 \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Expected on supported Linux runtimes:** `id` shows UID/GID 10001; `NoNewPrivs: 1`; all capability sets in this example are 0. Run the lab in an authorized environment; `--read-only` applies only to the container's root filesystem and does not affect reading `/proc`.

**Conclusion:** This is **process-observation** evidence. It is stronger than inspecting CLI flags alone, though it does not prove the image is vulnerability-free or the kernel cannot be exploited.

### Step 3 — Isolate the Effect of `cap-drop` and NNP

Run once more with UID 0 while still dropping ALL to see the difference:

```bash
docker run --rm \
  --user 0:0 \
  --cap-drop=ALL \
  --security-opt no-new-privileges \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status'
```

**Expected:** UID remains 0, yet `CapPrm`/`CapEff`/`CapBnd` are 0 and `NoNewPrivs: 1`. This demonstrates why **UID 0 is not identical to holding capabilities**, even though UID 0 should still be avoided for applications.

### Step 4 — Observe a `NET_BIND_SERVICE` Exception

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  --security-opt no-new-privileges \
  alpine:3.21 sh -c \
  'id; grep -E "^(Cap(Prm|Eff|Bnd)|NoNewPrivs):" /proc/1/status'
```

Compare `CapBnd` with Step 2. `CAP_NET_BIND_SERVICE` is bit 10 (hex `0x400`); depending on UID, runtime, exec rules, and NNP, the capability may appear in the bounding set without **necessarily appearing in the effective set** of a non-root process. Do not conclude that adding `--cap-add` gave the app actual privilege without checking `CapEff` and testing the exact function needed.

**Real-world check:** a web app listening on port `8080` normally does not need `NET_BIND_SERVICE`. That is simpler and safer than adding a capability for ports 80/443. If the environment allows non-root low-port binding via `net.ipv4.ip_unprivileged_port_start`, do not infer required capabilities from the port number alone either.

### Step 5 — PASS Criteria

| Check | Results to record | PASS when |
| --- | --- | --- |
| Default baseline | UID, capability masks, NNP | Actual data captured for comparison |
| Drop ALL, non-root, NNP | UID=10001, `Cap*`, `NoNewPrivs` | Confirmed capability reduction and NNP=1 |
| UID 0, drop ALL | UID=0, CapEff/CapBnd | Distinguishes root UID from capabilities |
| NET_BIND_SERVICE exception | CapBnd/CapEff and justification | Privilege not granted merely for feature naming |
| App startup capability | Program output inside container | Test command runs under reduced privileges |

**Lab cleanup:** commands use `--rm`, so containers are removed on exit; do not run `docker system prune` as it can affect other images/volumes.

## 8. Kubernetes: Configuring Safe `securityContext`

### 8.1. Pod Level and Container Level

A compliant configuration can be structured as follows:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cap-locked
  namespace: cap-lab
  labels:
    app: cap-locked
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
      image: busybox:1.36.1
      command: ["/bin/sh", "-c", "sleep 3600"]
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

Key fields:

- `runAsNonRoot` requires not running the main process as UID 0; `runAsUser` sets UID, `runAsGroup` sets GID.
- `capabilities.drop` lives under `containers[].securityContext`, applying to **that container**; when init/sidecars exist, control each container individually.
- `allowPrivilegeEscalation: false` prohibits acquiring additional privileges across `execve()` (mapped to NNP on Linux).
- `seccompProfile: RuntimeDefault` requests the CRI's default profile; not all syscalls are blocked, and exact contents can vary by runtime.
- `readOnlyRootFilesystem: true` supports restricting rootfs writes; apps needing writes should receive dedicated volumes.
- `automountServiceAccountToken: false` does not directly drop capabilities, but avoids placing a Kubernetes token into apps that do not call the API.
- `privileged: false` states explicit intent, though it does not guarantee safety if other sensitive permissions remain enabled.

The `busybox` image and tag are for lab use only; production releases should use verified digests, images stripped of unnecessary debug tools, and evaluated file write permissions.

### 8.2. Pod Security Standards (PSS) — Restricted

For Linux Pods, the **Restricted** level of Kubernetes Pod Security Standards requires settings aligned with this lesson:

- Containers must not run `privileged`.
- `allowPrivilegeEscalation` must be `false` for Linux containers.
- Each container must apply `capabilities.drop: ["ALL"]`; allowable additions are strictly limited, typically only `NET_BIND_SERVICE`.
- Non-root execution and an allowed seccomp profile (usually `RuntimeDefault` or `Localhost`) are required.
- Inherits Baseline restrictions, covering many dangerous host namespaces and volume types.

**Important:** PSS is a policy standard. Only when the cluster actually enables Pod Security Admission or an equivalent admission engine on the relevant namespace is the configuration enforced at Pod creation time. Check **enforce**, **audit**, and **warn**: warnings alone do not block deployment.

## 9. Lab B — Creating a Hardened Pod in a Dedicated Kubernetes Namespace

**Goal:** deploy a Pod with drop ALL and NNP, inspect the live process, then test a policy-violating Pod via **server-side dry-run** to confirm admission enforcement.

**Prerequisites:** lab cluster with Linux nodes, permission to create namespaces/Pods, and ability to pull test images. Do not modify Pod Security labels on shared namespaces; create a new lab namespace if permitted.

### Step 1 — Create Namespace and Illustrative Policy

Save the following as `cap-lab-namespace.yaml` **in the learner's lab environment**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cap-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/audit: restricted
```

Apply it:

```bash
kubectl apply -f cap-lab-namespace.yaml
kubectl get namespace cap-lab --show-labels
```

If the cluster lacks namespace-creation permissions or uses a different admission setup, ask the cluster administrator to provision a **dedicated test namespace** with equivalent policies. Never test policy changes on a production namespace.

### Step 2 — Create the Hardened Pod

Save the YAML from **Section 8.1** to `cap-locked.yaml`, then apply:

```bash
kubectl apply -f cap-locked.yaml

kubectl -n cap-lab wait --for=condition=Ready \
  pod/cap-locked --timeout=120s

kubectl -n cap-lab get pod cap-locked -o wide
```

**Expected:** Pod reaches `Ready` after image pull; no need to grant `NET_RAW`, `SYS_ADMIN`, or `privileged`. If image pull fails due to network/registry issues, that is separate from capability security.

### Step 3 — Verify Configuration **Accepted by the API Server**

```bash
kubectl -n cap-lab get pod cap-locked \
  -o jsonpath='{.spec.containers[0].securityContext.capabilities.drop[0]}{"\n"}{.spec.containers[0].securityContext.allowPrivilegeEscalation}{"\n"}{.spec.securityContext.runAsUser}{"\n"}'
```

**Expected:** outputs `ALL`, `false`, `10001`. This verifies the manifest passed API/admission checks, not yet kernel observation.

### Step 4 — Verify **Actual Privileges** Inside the Pod

```bash
kubectl -n cap-lab exec cap-locked -c app -- sh -c \
  'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/1/status'
```

**Expected:** UID/GID 10001; `NoNewPrivs: 1`; capability sets equal 0 in this example. If values differ, investigate the runtime, admission mutations, image configuration, user namespaces, or node support. Do not "fix" it by adding `privileged: true`.

### Step 5 — Negative Test via Server-Side Dry-Run

Create a separate `cap-negative.yaml`; identical to the hardened Pod except **intentionally setting `allowPrivilegeEscalation: true`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: cap-negative
  namespace: cap-lab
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
        privileged: false
        allowPrivilegeEscalation: true
        capabilities:
          drop: ["ALL"]
```

Run **server-side dry-run only**, without creating an insecure Pod:

```bash
kubectl apply --dry-run=server -f cap-negative.yaml
```

If the lab namespace has Pod Security Admission in `enforce=restricted` mode, the request is expected to be **rejected** because `allowPrivilegeEscalation: true`. If it is still allowed, inspect admission controllers, namespace labels, version, test paths, and possible policy exemptions; do not assume the cluster is enforcing properly just because YAML looks right.

### Step 6 — Resource Cleanup

```bash
kubectl -n cap-lab delete pod cap-locked --ignore-not-found

# Only delete the namespace if created specifically for this lab and
# you confirm no other resources are using it:
# kubectl delete namespace cap-lab
```

Do not run mass deletions or delete shared namespaces. Maintain verification records of PASS criteria in your learning/CI system rather than capturing sensitive information from other workloads.

## 10. Replacing Privileges with Application Architecture Changes

The best goal is **needing zero capabilities** by design. Some common situations:

| Stated requirement | Lower-privilege option to try first | When an exception is still needed |
| --- | --- | --- |
| "App must listen on port 80" | Have app listen on `8080`, let Service/Ingress/Gateway handle external port | Check sysctl and real need; if low-port bind is forced, evaluate `NET_BIND_SERVICE` |
| "Process must write `/var/log`" | Write logs to stdout/stderr; collect via agent | If files are required, provide properly permissioned volume instead of broad `CHOWN` |
| "App cannot read config file" | Fix owner/group/mode in image or Secret volume | Do not add `DAC_OVERRIDE` just to bypass checks |
| "Need `chown` on startup" | Use `COPY --chown` at build time, `fsGroup`/proper volume ownership | Exception only for controlled init task, not default for app |
| "Need to run `ping`" | Use HTTP/TCP readiness, DNS, or proper telemetry | If raw ICMP is truly required, evaluate privileges and kernel environment |
| "Need to inspect other processes" | Use controlled metrics, logs, tracing | Scoped debug pod/specialized tool, never permanent `SYS_PTRACE` on app |
| "Need to mount filesystems from Pod" | Configure volume/CSI at orchestration layer | Specialized driver or node-level component with security review |
| "Need to control Docker daemon" | Use isolated dedicated builder or least-privilege API, never mount host socket | Separate review since Docker socket far exceeds a single capability risk |

### 10.1. High-Port Service Routing Example

The application listens only on `8080`; a Service can serve port `80` inside the cluster and forward to Pod port 8080:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: demo
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
```

**Note:** A Service on port 80 **does not automatically provide TLS** or expose to the Internet. If HTTPS is needed, configure Gateway/Ingress/TLS or app TLS appropriately. This example solely illustrates avoiding low-port binding inside the container process.

### 10.2. Conditional `NET_BIND_SERVICE` Exception

If the requirement genuinely needs this capability:

```yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["NET_BIND_SERVICE"]
```

This aligns with the restricted exception allowed by PSS Restricted. However, **adding a capability does not guarantee a non-root process holds it in `CapEff`**; verify execution and kernel settings. If only a high TCP port is needed, **do not add it**.

## 11. Process for Identifying Genuinely Required Capabilities

When a container fails after dropping ALL, **do not turn all privileges back on**. Follow this workflow:

1. **Reproduce in a lab environment** matching production's image/digest, config, and kernel/runtime.
2. **Observe the exact error**: `Operation not permitted (EPERM)`, `Permission denied (EACCES)`, socket bind failure, file ownership, seccomp denial, or LSM audit.
3. **Identify the syscall/resource** without guessing: file path, port, UID, capability sets, namespaces, seccomp profile, and AppArmor/SELinux.
4. **Propose architectural changes** before proposing extra privileges: change ports, fix image ownership, attach volumes, or use an appropriate sidecar.
5. **If adding one capability is unavoidable**, prove it via A/B testing and inspect `CapEff/CapBnd`; document scope and review.
6. **Retest with NNP still enabled**, non-root UID, minimal filesystems/volumes, and seccomp/LSM intact.
7. **Record the exception with owner, justification, expiration, compensating controls, negative tests, and review date.**
8. **Enforce via policy-as-code** and alert on deviations from baseline or newly introduced capabilities.

Example: a `bind: permission denied` error on port 80 may stem from the privileged port threshold, or from network namespaces, SELinux, container runtime, or app config. Check `net.ipv4.ip_unprivileged_port_start` and socket state rather than automatically blaming `NET_BIND_SERVICE`.

### 11.1. Note on File Capabilities and Setuid Binaries

An executable carrying a setuid bit or capability xattr can grant extra privileges when executed in environments that permit it. You should:

- Inspect privileged files during image builds if required by your threat model.
- Not rely on dropping root UID **alone** to block setuid/file-capability paths.
- Enable NNP to block escalation on exec and drop the bounding capability set.
- Minimize binaries/utilities in production images; consider distroless where suitable.
- On writable volumes not needing execution, consider `noexec/nosuid` mount options where supported; do not claim those flags replace NNP.

There is no need to create setuid binaries in a cluster to prove policy: checking `NoNewPrivs` and admission suffices for basic labs; dedicated setuid testing should occur only in isolated VMs with proper authorization and monitoring.

## 12. Configuration in Deployments and Auxiliary Containers

A Deployment can run **multiple containers**: the main app, log/mesh sidecars, init containers, and sometimes ephemeral debug containers. A `securityContext` set on the main app container **does not automatically apply** to the other containers.

Excerpt Deployment example (illustrating key fields only; real deployments need actual image digests and proper volumes/ports):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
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
          image: registry.example.invalid/team/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - containerPort: 8080
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
```

**Before real use:** replace the placeholder digest with a valid OCI digest verified for signature/provenance; confirm the image runs non-root and needs no rootfs writes; add probes, volumes, and app configs. `containerPort` is purely metadata declaring the port—it does not open sockets or grant bind privileges.

### 12.1. Init Containers

An init container may need to prepare files, but should not automatically receive `privileged` or `CHOWN`. If volume ownership must be fixed, evaluate storage ownership mechanics, `fsGroup`, the CSI driver, and image design. When an exception is unavoidable, isolate the short-lived init work, restrict namespaces/mounts, monitor, and apply dedicated policy checks—never transfer init privileges onto the main app container by default.

### 12.2. Sidecars and Debug Containers

Sidecars injected by meshes or agents may carry different `securityContext` settings. Policies must cover containers added via admission/mutation, not only pre-apply YAML. Ephemeral debug containers must also obey proper policies and RBAC; do not use debug privileges as a runtime privilege-escalation shortcut.

### 12.3. PSS Does Not Replace Full Security Review

A namespace passing Restricted does not prove images are signed, secrets are scoped, network egress is safe, or the host has no kernel vulnerabilities. Pair PSS with image verification, SBOM/vulnerability scans, workload identity, registry policies, and runtime monitoring.

## 13. Policy Testing in CI and Admission

### 13.1. Static Review

A pipeline inspecting manifests or Helm/Kustomize output should check:

- Linux containers set `allowPrivilegeEscalation: false`.
- Every app/init/ephemeral container sets `capabilities.drop: ["ALL"]`.
- No capabilities are added outside an allowlist; review any `NET_BIND_SERVICE` exception.
- `privileged: true` and `CAP_SYS_ADMIN` are absent.
- `runAsNonRoot: true` and an appropriate seccomp profile are present.
- `securityContext` fields are placed at the **correct level**; do not mistakenly place capabilities at Pod level.
- Configurations are checked **after** Helm rendering and admission mutations if actual state is desired.

Static checks can use Policy-as-Code (Kyverno, OPA/Gatekeeper, Conftest, or equivalent) aligned with the deployed **schema and version**. Do not rely on simple regexes as the sole source of truth for multi-layered merged/patched YAML.

### 13.2. Admission Tests

On a test cluster with a Restricted namespace:

```bash
kubectl apply --dry-run=server -f cap-locked.yaml
kubectl apply --dry-run=server -f cap-negative.yaml
```

**Expected:** the baseline manifest is accepted; the escalation-enabled manifest is rejected. If results differ, check PodSecurity labels, API version, exceptions, default configs, and other admission policies.

### 13.3. Runtime Check

After the Pod starts, inspect `/proc/1/status`, UID, and compare against the server-returned Pod spec. Also test business operations (health/readiness, necessary file IO, network connectivity) to confirm the app still works. Never trade away safety by broadly granting privileges when hitting a single error.

### 13.4. Coverage Scope

Include CronJobs, Jobs, StatefulSets, DaemonSets, operator-created Pods, and init/sidecar containers in your inventory. If system agents genuinely require elevated exceptions, isolate them by namespace/node/pool and review separately—never apply exceptions globally to all workloads.

## 14. Relationship to Seccomp, AppArmor/SELinux, and User Namespaces

These mechanisms address **different layers** of the same risk:

| Mechanism | Primary control | Example |
| --- | --- | --- |
| Linux capabilities | Special kernel-checked privileges | Drop `NET_RAW`, `SYS_ADMIN` |
| `no_new_privs` | Prevents gaining privileges across `execve()` | Prevents abusing setuid/file capabilities to escalate |
| Seccomp | Restricts syscalls by profile | Blocks dangerous syscall groups per profile |
| AppArmor / SELinux | Policy for files, processes, sockets, and behaviors | Isolates process resource scope |
| User namespaces | Maps container UID/GID to host | Container root may not equate to host root |
| Read-only root filesystem | Restricts writes to the image filesystem | Prevents writing to `/etc` or `/usr` at runtime |
| NetworkPolicy | Controls network connections via CNI/policy | Restricts egress to required services |
| Kubernetes RBAC | Permissions to call the API server | Prevents workloads from arbitrarily reading Secrets or creating Pods |

**Do not add them mechanically:** Having `seccompProfile: RuntimeDefault` does not justify keeping `CAP_SYS_ADMIN`; using user namespaces does not make mounting the host socket safe; dropping all capabilities does not stop an app from reaching the Internet or reading Secret files already mounted into the Pod.

### 14.1. How Kernel and Runtime Versions Affect Behavior

New capabilities can appear in newer kernels, container runtime default profiles can evolve, and user namespace support varies. Policies must therefore be **stable in intent** (drop all, small allowlist) while **including real runtime tests** across the node/CRI combinations in use.

## 15. Troubleshooting Matrix After Dropping Privileges

| Symptom | Possible cause | Resolution in order of safety |
| --- | --- | --- |
| Cannot bind low port | Missing privileged-port rights or sysctl config | Switch to port 8080; consider `NET_BIND_SERVICE` only if mandatory |
| `Permission denied` on file write | UID/GID, file mode, read-only rootfs, or volume permission | Fix ownership in image/volume, add minimal writable volume |
| App depends on runtime `chown` | `CHOWN` dropped; image design incomplete | Set ownership during build or storage setup; avoid granting `CHOWN` to app |
| Network diagnostic tool fails | May need raw socket/capability or blocked syscall | Replace with lower-privilege HTTP/TCP/DNS checks |
| `Operation not permitted` on kernel op | Missing capability, seccomp/LSM denial, or namespace restriction | Inspect syscall/audit, redesign task, do not immediately add `SYS_ADMIN` |
| Pod rejected by Admission | `allowPrivilegeEscalation` not false, missing drop ALL, non-root, or seccomp | Read exact admission reason, fix the right container and policy |
| Sidecar causes Pod rejection | Injected sidecar has different privileges from app | Fix template/injector or pick lower-privilege sidecar; do not disable PSS globally |
| `NoNewPrivs: 0` despite YAML false | Pod runs `privileged`/`CAP_SYS_ADMIN`, runtime/OS, or unexpected mutation | Inspect final config, node, CRI; treat as **FAIL** for apps |
| `CapEff: 0` yet incident occurs | Logic bug/RCE can use normal rights, unrestrained secrets/egress | Add network/secret controls, scan, patch, and runtime monitoring |
| `NET_BIND_SERVICE` added yet app still fails bind | Non-root effective set, port policy, socket collision, SELinux/namespace | Inspect `CapEff`, syscall/port, consider high port |

### 15.1. Do Not Confuse `EPERM` and `EACCES`

The same "permission denied" message can originate from many layers: Unix DAC, NNP, capabilities, seccomp, LSMs, read-only mounts, Kubernetes RBAC, or cloud IAM. Fixing accurately requires pinpointing **the exact operation, syscall/file/API denied**. Enabling `privileged` is never an acceptable debugging step in production.

## 16. Practical Scenarios

### Scenario A — Container Runs as Root Yet Drops ALL

A Deployment declares `runAsUser: 0`, `capabilities.drop: ["ALL"]`, and `allowPrivilegeEscalation: false`. A reviewer notes that the "non-root" principle has been satisfied.

**Assessment:** Incorrect. The process still runs as UID 0 even though capabilities were dropped. Evaluate migrating the app to non-root, image/volume ownership, and PSS Restricted compliance.

### Scenario B — Keeping `NET_RAW` Just to Ping for Health Checks

An app exposes an HTTP readiness endpoint, yet the Dockerfile runs a script pinging a host. The dev team proposes `capabilities.add: ["NET_RAW"]`.

**Assessment:** Re-evaluate the health check method: TCP connect, DNS query, HTTP status, or metrics are better suited. Keep only genuinely required privileges backed by tests; do not treat working `ping` as a security criterion.

### Scenario C — `allowPrivilegeEscalation: false` Alongside `privileged: true`

A DaemonSet requests `privileged: true` while setting `allowPrivilegeEscalation: false`. A reviewer believes NNP neutralizes the risk.

**Assessment:** This configuration cannot be treated as baseline-compliant. `privileged` and `CAP_SYS_ADMIN` carry special semantics; review the design and observe runtime state. System DaemonSets may warrant dedicated exceptions, but must be isolated and strictly controlled.

### Scenario D — Missing Capability After Switching to Non-Root

An app previously listened on port 80 when running as root; now under UID 10001 it fails to bind. The dev team suggests reverting to UID 0.

**Assessment:** Try switching the app to listen on `8080` and map the port via Service/Ingress. If strict constraints remain, inspect sysctls and whether a `NET_BIND_SERVICE` exception is supported; do not default back to root.

### Scenario E — Main Container Secure, Injected Sidecar Dangerous

The Deployment template sets drop ALL and NNP for the app, but an admission injector adds a sidecar holding `CAP_SYS_ADMIN`.

**Assessment:** Final Pod state must be inspected post-mutation. Enforce policies across **all containers**, including init/sidecars, with explicitly reviewed exceptions.

### Scenario F — Setuid File Inside the Image

An image contains a setuid utility from the base image that the app never uses. The workload sets non-root without enabling NNP.

**Assessment:** Privilege escalation paths via `execve()` may remain if kernel conditions allow. Enable NNP, drop capabilities, minimize binaries, and inspect images; do not assume every setuid file is exploitable or harmless without checking.

## 17. Runtime Monitoring and Incident Response

Reducing privileges does not eliminate the need for observability. Signals to monitor:

- Newly created Pods or containers with `privileged: true`, `allowPrivilegeEscalation: true`, or `CAP_SYS_ADMIN`/`CAP_NET_RAW` outside an allowlist.
- Workloads whose actual capability set diverges from expected config, or `NoNewPrivs: 0` appearing after a rollout.
- Anomalous processes attempting mount operations, namespace actions, raw sockets, `ptrace`, or writes to system paths; meaning depends on runtime/audit sensors.
- Unusual modifications to Pod specs, admission exceptions, ServiceAccount RBAC, or registry permissions.
- Spikes in runtime `EPERM`/seccomp/LSM errors following a new policy rollout.

**Illustrative incident workflow:**

1. Capture the image digest, Pod UID, namespace, node, timestamp, and actual `securityContext`.
2. Correlate deployment changes, admission mutations, CI builds, and newly added special privileges.
3. If compromise is suspected, isolate the workload and restrict egress per runbook; preserve evidence—do not delete logs.
4. Revoke/rotate tokens and secrets readable by the process; dropping capabilities does not keep secrets safe after RCE.
5. Replace the image / roll out a secure configuration, verifying runtime capability sets and NNP.
6. Add regression/policy tests to prevent recurrence of unapproved exceptions.

**Do not declare "the attack failed" simply because `EPERM` occurred once**; an attacker may still perform many actions under normal privileges. Combine runtime behavior, network, identity, image provenance, and audit data.

## 18. Production Readiness Checklist

### Scope and Configuration

- [ ] Linux workload requires no special kernel capabilities; exception rationale is documented.
- [ ] All containers (app, init, sidecar) have `capabilities.drop: ["ALL"]`.
- [ ] `capabilities.add` is empty by default; any `NET_BIND_SERVICE` exception has an owner and tests, with no arbitrary `SYS_ADMIN`.
- [ ] `allowPrivilegeEscalation: false` is set in **each container's** `securityContext`.
- [ ] `privileged: false`; no host runtime sockets or sensitive host filesystems mounted.
- [ ] `runAsNonRoot: true`, explicit UID/GID, and proper filesystem ownership.
- [ ] Seccomp profile enabled, plus AppArmor/SELinux controls where supported by the environment.
- [ ] Read-only root filesystem if compatible; write paths assigned dedicated volumes.
- [ ] ServiceAccount token not automounted if the app does not use the Kubernetes API.
- [ ] System workloads requiring exceptions are separated by namespace/node/risk review.

### Testing and Enforcement

- [ ] CI inspects manifests/rendered charts, init/sidecars, and added privileges.
- [ ] Production namespaces enforce admission clearly, not merely in warning mode.
- [ ] Negative tests executed for `allowPrivilegeEscalation: true` and `privileged`.
- [ ] `/proc/1/status` inspected to verify `CapPrm/CapEff/CapBnd` and `NoNewPrivs`.
- [ ] Verified app startup, health checks, networking, file IO, and background jobs under reduced privileges.
- [ ] Tests run on nodes/container runtimes representative of production.
- [ ] `privileged` or dangerous rights never enabled to work around unknown errors.
- [ ] Images pinned by digest, scanned, and verified for signature/provenance per supply-chain policy.

### Operations

- [ ] Exceptions have narrow scope, rationale, approver, and review expiration date.
- [ ] Alerts configured when workloads exhibit capabilities or NNP deviating from baseline.
- [ ] Remediation runbook exists for bypassed admission, mutated containers, or abnormal process privileges.
- [ ] *Controlled* config rollback plan exists without disabling namespace-wide protections.
- [ ] Audits cover ServiceAccount permissions, secret mounts, egress, and node security alongside capability policy.

## 19. Self-Check Questions

1. Why does `runAsUser: 10001` alone not guarantee a least-privilege container?
2. How do `CapEff` and `CapBnd` differ when evaluating whether a process can gain more privileges?
3. Which Linux kernel mechanism does `allowPrivilegeEscalation: false` normally map to?
4. If an app already holds `CAP_SYS_ADMIN`, does NNP automatically drop that capability?
5. To let a web app receive external traffic on port 80, must the container itself bind port 80?
6. Why is having `NET_BIND_SERVICE` in the bounding set insufficient to conclude a non-root process can bind a low port?
7. In Kubernetes, is placing `capabilities.drop` in Pod-level `spec.securityContext` valid schema?
8. When an app fails with `EPERM` after dropping ALL, what should you check before adding a capability?
9. Why does Pod Security Restricted not mean an image is free of vulnerabilities?
10. Why might inspecting a manifest before admission miss a sidecar granted dangerous privileges?

**Hints:** (1) capabilities, files, secrets/namespaces/APIs, and syscalls still apply; (2) current effective rights vs. ceiling on acquirable rights; (3) `no_new_privs`; (4) no; (5) no, use Service/Ingress forwarding to 8080; (6) depends on UID/runtime/exec/kernel; (7) no, must be in container `securityContext`; (8) syscalls, DAC, seccomp, LSM, volumes, and design changes; (9) it is a runtime config layer, not a replacement for scanning/patching; (10) admission mutations add containers after the original manifest is reviewed.

## 20. Implementation Reference Documentation

- [Kubernetes: Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — meaning of `securityContext`, capabilities, `allowPrivilegeEscalation`, NNP, seccomp.
- [Kubernetes: Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — Baseline/Restricted requirements and allowed capabilities list.
- [Kubernetes: Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) — `enforce`, `audit`, `warn`, and namespace labels.
- [Linux man-pages: capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html) — capability sets and Linux privileges.
- [Linux kernel: no_new_privs](https://www.kernel.org/doc/html/latest/userspace-api/no_new_privs.html) — principles of preventing privilege elevation via exec.
- [Docker: docker container run](https://docs.docker.com/reference/cli/docker/container/run/) — `--cap-add`, `--cap-drop`, `--security-opt`, and `--user`.

Kubernetes, CRI, Docker, and Linux kernel versions vary in implementation details. When rolling out policies to real environments, verify against documentation for **the running versions** and live runtime results on the target nodes.

## 21. Key Takeaways

**Establishing least privilege at runtime is an essential protective layer after an image has been built and verified.** Start with **non-root + `capabilities.drop: ["ALL"]` + `allowPrivilegeEscalation: false`**, paired with appropriate seccomp and filesystem permissions. Do not use `privileged` or `CAP_SYS_ADMIN` to "fix" issues solvable with higher ports, proper ownership, or appropriate volumes. Evaluate both the **post-admission** Pod spec and actual process state (`Cap*`, `NoNewPrivs`), maintain negative tests, and govern exceptions tightly. Combined with image security, secrets management, registry controls, Kubernetes policies, and runtime monitoring, these settings significantly limit blast radius if a container is exploited.
