# Reading and applying seccomp profiles

> **Chapter:** Kernel security policies  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Scope:** Linux containers, Docker/OCI runtime, and Kubernetes; hands-on examples are strictly for VMs or lab namespaces where you have operational permissions.

## Learning objectives

Upon completing this lesson, learners will be able to:

1. Explain how **seccomp** reduces the kernel attack surface, and distinguish syscall filtering from privilege grants via Linux capabilities, seccomp, and MAC mechanisms such as AppArmor/SELinux.
2. Read JSON seccomp profiles: `defaultAction`, `architectures`/`archMap`, `syscalls[]`, `names`, `action`, `args`, `errnoRet`, and runtime-dependent conditions.
3. Distinguish `ALLOW`, `ERRNO`, `KILL_PROCESS`, `TRAP`, `LOG`, `TRACE`, and `USER_NOTIF` outcomes; evaluate impacts on functionality, logs, and error handling.
4. Observe actual seccomp filters via `/proc/<pid>/status`; use Docker to test an illustrative profile and restore a safe baseline.
5. Configure `RuntimeDefault` or `Localhost` using `securityContext.seccompProfile` on Kubernetes, understanding node profile storage locations, Pod Security policies, and runtime differences.
6. Build a workflow of **identifying required syscalls → selecting a baseline → positive/negative testing → analyzing denials → controlled rollout → monitoring** without disabling seccomp when errors occur.

## 1. Context: containerized applications still call into a shared kernel

Container processes can be isolated by Linux namespaces and resource-constrained by cgroups. Nevertheless, they typically share the **node's kernel**. When an application invokes `openat`, `clone`, `mount`, `bpf`, or other system calls, the request is still passed into the kernel for processing.

Suppose an HTTP service suffers an arbitrary code execution (RCE) flaw. An attacker may be blocked from accessing the full filesystem or network by other protection layers, yet can still try any system call the process is permitted to invoke. If an exploitation path lies within kernel functionality the workload **does not need**, denying the corresponding syscall can reduce exploitation opportunities.

**seccomp** (secure computing) is a Linux kernel mechanism for restricting the system calls a process can use. The common mode for containers is **seccomp filter**, which uses classic BPF filters (not to be conflated with general-purpose eBPF networking programs) to decide an action before executing a system call.

Visualization:

```mermaid
flowchart LR
  EXT["External request"]
  APP["Container process"]
  SYS["System call: number, architecture, arguments"]
  FILTER{"Seccomp filter"}
  K["Kernel executes syscall"]
  DENY["Deny / return errno / signal"]
  EXT --> APP --> SYS --> FILTER
  FILTER -->|"ALLOW"| K
  FILTER -->|"ERRNO, KILL, TRAP..."| DENY
```

Seccomp is an **attack surface reduction** layer, not a tool that prevents all RCE. A compromised program can still abuse **permitted syscalls** to read data it has access to, send requests to allowed destinations, exhaust resources if limits are missing, or perform unauthorized actions at the application layer.

### 1.1. Connection to the DevSecOps lifecycle

The DEVSECOPS_CONTAINER_SECURITY module protects containers from image design, vulnerability scanning/SBOM, and registry through runtime, secrets, Kubernetes, and incident response. Seccomp primarily participates in the **kernel runtime protection** layer:

| Stage | Role of seccomp and accompanying controls |
|---|---|
| Application design | Avoid features requiring unnecessary privileged syscalls; use minimal libraries and APIs |
| Image build | Control base image, dependencies, file capabilities; generate SBOM, scan vulnerabilities |
| CI/CD | Test the application under its intended seccomp profile; review privilege exceptions |
| Registry | Control image provenance, signatures/digests; seccomp does not replace artifact verification |
| Kubernetes admission | Require appropriate profiles; prevent policy-violating `Unconfined` configurations |
| Runtime | Kernel enforces syscall filtering; monitor `EPERM`, `SIGSYS` errors, and suspicious events |
| Incident response | Correlate Pod → profile → process → syscall → image digest → events/owner |

> **Key takeaway:** Even if an image has zero known CVEs, new application bugs can emerge. Even when seccomp is enabled, the kernel must still be patched. These two control layers **complement**, rather than replace, each other.

## 2. At which boundary does seccomp operate?

### 2.1. The unit of decision is the system call

For a process to access kernel-mediated functionality, user space performs a syscall. The seccomp filter receives information about the syscall and decides whether to let the kernel process it normally.

With seccomp filters on Linux, the filter can inspect:

- **Syscall number** (`nr`), e.g., the syscall corresponding to `mount` on the respective architecture.
- **Calling architecture** (`arch`), used to decode the syscall number in the proper ABI context.
- **Instruction address** (`instruction_pointer`), though this should not be relied upon as a trustworthy application identity/authorization mechanism.
- **Syscall arguments** (`args[0]` through `args[5]`) as 64-bit numeric values.

A seccomp filter **cannot dereference user-space pointers** to inspect file path contents, DNS names, HTTP strings, or JSON payloads. For instance, `openat(dirfd, "/etc/secret", flags)` passes a pointer to the path string; looking at the pointer value alone **does not reveal** which file is being opened.

Therefore, do not write seccomp policies expecting to "allow reading `/etc/app.conf` while blocking `/etc/secret`" solely by checking path names. Use Unix file permissions, read-only mounts, AppArmor/SELinux, secret/volume permissions, and appropriate authorization layers.

### 2.2. Seccomp modes

| Mode | General identification | Used in containers? |
|---|---|---|
| Disabled | No seccomp filter applied to the process | Not a desired baseline for untrusted workloads |
| Strict mode | Extremely small syscall set per kernel semantics (`read`, `write`, `_exit`, `sigreturn`, and related handling) | Almost never suitable for general container applications |
| Filter mode | BPF filter decides the action per syscall | **Standard approach** in Docker/OCI and Kubernetes |

Strict mode is not "enabling extra safety" for a typical web application: it will block many syscalls required for startup and operation. Throughout this document, **seccomp profile** defaults to **filter mode**.

### 2.3. Process scope and inheritance

- Seccomp is a **process/task-level** security attribute per kernel semantics; threads can hold separate state if installation is not synchronized.
- Properly installed filters persist across `fork`/`clone` and `execve` per kernel rules, preventing execution of another binary from dropping the filter.
- A process can have **multiple stacked filters**. A new filter cannot simply "override" restrictions from an earlier filter; when multiple actions are returned, the kernel evaluates **action precedence**.
- Installing a seccomp filter without privileges typically requires the process to enable `no_new_privs` beforehand; container runtimes usually prepare this mechanism during container creation.

Do not read `Seccomp: 2` and infer a single policy or specific profile name. A process may be subject to multiple filters and other layers; observing filter status **only confirms the mechanism is active**, without revealing every rule.

### 2.4. How seccomp differs from other protection layers

| Mechanism | What it restricts | What it **does not** solve by itself |
|---|---|---|
| **Seccomp** | Syscall types and certain syscall argument values | Does not authorize by path, HTTP user, service name, or URL |
| **Linux capabilities** | Operations requiring specific kernel privileges (`CAP_NET_ADMIN`, `CAP_SYS_ADMIN`, …) | Does not restrict all ordinary syscalls the app does not need |
| **Namespaces** | Visibility and resource scope (PID, mount, network, user…) | Does not automatically block dangerous syscalls or set resource quotas |
| **Cgroups** | CPU, memory, task counts, and other resources | Not a syscall allowlist |
| **AppArmor/SELinux** | Object access and operations per MAC policy | Not equivalent to filtering syscall numbers/ABIs |
| **NetworkPolicy/CNI** | Permitted Pod network flows within CNI-supported scope | Does not prevent `bpf`, `keyctl` syscalls or kernel bugs |
| **RBAC, service identity** | Permissions to call Kubernetes API/services | Does not replace kernel-level syscall controls |

An operation returning `Operation not permitted` may be blocked by seccomp, capabilities, file permissions, LSM, namespaces, or other settings. Verify the cause rather than rushing to disable seccomp.

## 3. Seccomp profile structure and core terminology

A **seccomp profile** for containers is usually a JSON document declaring conditions and actions. Docker uses a libseccomp-based seccomp configuration format close to the OCI runtime seccomp model, though it may include version-specific fields or extensions.

When a container is created, the runtime translates the profile into a filter installed in the kernel; the JSON file **is not read directly by the kernel** on every syscall the application makes.

### 3.1. Fields to read

| JSON field | Role | Review questions |
|---|---|---|
| `defaultAction` | Action for syscalls not matching a specific rule | Deny by default or allow by default? |
| `defaultErrnoRet` | Errno code for the default `SCMP_ACT_ERRNO` action when supported | Return `EPERM`, `ENOSYS`, or another value? |
| `architectures` | Applicable syscall architectures/ABIs per supported format | Does the profile fit `x86_64`/`arm64` platforms? |
| `archMap` | Architecture and sub-architecture description in some Docker profile formats | Are compat ABIs properly handled? |
| `syscalls[]` | List of syscall rule groups | Are any "allow" or "deny" rules unusually broad? |
| `names` | Syscall names to which the rule applies | Are the actual syscalls/variants accurate? |
| `action` | Handling result when the rule matches | Fail closed or log only? |
| `args` | Match certain arguments by index and operator | Are bit flags/indices checked accurately? |
| `errnoRet` | Error code for an errno-returning rule when supported | How does the app handle/recover from this error? |
| `includes` / `excludes` | Additional conditions in some Docker profiles, e.g., by kernel/arch/capability | Are there capability- or version-dependent rules? |

Exact fields and supported actions depend on the versions of Docker, containerd/CRI-O, OCI runtime, and libseccomp. **Do not copy profiles across runtimes/architectures without checking compatibility.**

### 3.2. JSON reading example: default deny and allowlist

The snippet below is a **syntax-analysis example, intentionally lacking enough syscalls to run an application or start a container**:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": ["read", "write", "close", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW",
      "args": []
    }
  ]
}
```

Reading part by part:

1. For syscalls **not** matching the `ALLOW` rule, the filter returns `EPERM` (errno 1).
2. The group `read`, `write`, `close`, `exit`, `exit_group` is permitted (if present on the target architecture).
3. A real app needs many more syscalls for memory allocation, thread initialization, signals, sockets, time, file operations, and other runtime mechanisms.
4. **Do not apply this snippet verbatim to Pods/hosts/CI runners:** it is far too incomplete and can prevent entrypoints from running.

This sample illustrates the **allowlist** mindset: deny by default and permit only the required list. However, building an application allowlist from scratch is neither the fastest nor lowest-risk path. Usually, start from a **runtime-maintained `RuntimeDefault`**, then adjust deliberately based on requirements and test evidence.

### 3.3. Argument matching example

A rule can constrain the **numeric value** of arguments. Example operators in the libseccomp ecosystem:

| Operator | Brief meaning |
|---|---|
| `SCMP_CMP_EQ` | Equal |
| `SCMP_CMP_NE` | Not equal |
| `SCMP_CMP_LT`, `SCMP_CMP_LE` | Less than, less than or equal |
| `SCMP_CMP_GT`, `SCMP_CMP_GE` | Greater than, greater than or equal |
| `SCMP_CMP_MASKED_EQ` | Match significant bitmask in flags |

Example **solely for reading semantics**, assuming `arg0` is a set of flags:

```json
{
  "names": ["unshare"],
  "action": "SCMP_ACT_ERRNO",
  "errnoRet": 1,
  "args": [
    {
      "index": 0,
      "value": 268435456,
      "valueTwo": 268435456,
      "op": "SCMP_CMP_MASKED_EQ"
    }
  ]
}
```

Here, `268435456 = 0x10000000` is the `CLONE_NEWUSER` flag value on Linux. The rule aims to block `unshare` calls that have **that bit set**. This is **not** a complete profile and **does not guarantee blocking every way to create a user namespace**: an application/kernel might use `clone`, `clone3`, or other paths. All related syscalls and flag interpretations must be evaluated on the exact architecture/kernel.

With multiple `args` conditions in **one** rule, they typically must all match (AND); separate rules can target the same syscall under distinct conditions. If OR combinations or complex bit checks are needed, read the exact library/runtime syntax and test matching and non-matching cases. Do not assume it behaves identically to a firewall JSON rule.

**Technical warning:** Across some ABIs, syscall numbers, bit flags, and argument layouts differ. For syscalls passing **pointers** (such as `openat` passing a pointer to a path), comparing numeric pointer addresses does not create a path-content policy.

## 4. Understanding seccomp actions and operational impact

Docker/libseccomp JSON action names typically carry the `SCMP_ACT_` prefix, mapping to kernel seccomp outcomes. Primary actions:

| Action | General consequence | When to use / warning |
|---|---|---|
| `SCMP_ACT_ALLOW` | Allows syscall to proceed into kernel | Evaluate abuse potential of the syscall |
| `SCMP_ACT_ERRNO` | Does not execute syscall; returns configured errno | Common for handleable denials; wrong errno can confuse applications |
| `SCMP_ACT_KILL_PROCESS` | Kernel terminates the process (thread group) per seccomp action | Strict enforcement, can crash containers; do not experiment with it in production |
| `SCMP_ACT_KILL`/`KILL_THREAD` | Terminates the offending thread, per API/runtime support | Risks leaving the application in unpredictable state |
| `SCMP_ACT_TRAP` | Raises `SIGSYS` for the thread; handleable per signal rules | Debugging/specialized mechanisms, not a simple baseline |
| `SCMP_ACT_LOG` | Logs per supported logging/audit mechanism and **allows syscall execution** | **Not a deny**; only provides visibility when logging is enabled/collected |
| `SCMP_ACT_TRACE` | Interacts with a `ptrace` tracer if configured | Advanced mechanism; should not be used as a general security sandbox |
| `SCMP_ACT_NOTIFY`/`USER_NOTIF` | Forwards request to a registered userspace supervisor | Advanced, carries race/TOCTOU risks; kernel/runtime dependent |

Some runtimes use the action name `SCMP_ACT_NOTIFY` in JSON while the kernel calls it `SECCOMP_RET_USER_NOTIF`. **Do not assume every runtime version supports every action.**

### 4.1. "Logged" does not mean "blocked"

If a filter returns `SCMP_ACT_LOG`, the syscall **still runs**, not having been blocked by policy. Using a log-all profile for syscalls can help study call paths in a lab, but **provides no syscall-restriction boundary equivalent to deny**.

Even when a filter returns `ERRNO`/`TRAP`, whether an event appears in audit logs depends on the action, kernel, audit settings, and logging pipeline. **Not seeing logs does not prove seccomp is inactive.**

### 4.2. Stacking multiple filters

When a process has multiple filters, the kernel applies action precedence rules; a filter returning `ALLOW` cannot cancel a stricter restriction from another filter. The supported precedence order can be observed via `/proc/sys/kernel/seccomp/actions_avail` when supported by the kernel.

Stricter actions take higher precedence, broadly:

```text
kill_process > kill_thread > trap > errno > user_notif > trace > log > allow
```

Therefore, when auditing stacked filters, **do not** assume a new profile with `defaultAction: SCMP_ACT_ALLOW` re-opens syscalls blocked by an earlier filter.

### 4.3. Why `ENOSYS` and `EPERM` errors can lead to major differences

- `EPERM`: "Operation not permitted"; many applications treat this as a permission error or fatal state.
- `ENOSYS`: "Function not implemented"; some runtimes/libcs implement a **fallback to an older syscall** upon receiving this error.

For example, a program trying `clone3` may fall back to `clone` if `clone3` returns `ENOSYS`, yet **fail to fall back** on `EPERM`, depending on the library version and application code. Changing a syscall's action/`errnoRet` can therefore cause regressions even when the intent is purely to harden security.

Do not pick an errno simply to "trick" a program into running; understand the code path, check the runtime default, and test across supported kernels and architectures.

### 4.4. Stronger actions are not always safer

`KILL_PROCESS` can put an application into `CrashLoopBackOff` if a syscall occurs during startup or a rare code path. `USER_NOTIF` may require a trusted supervisor process, increasing complexity and design risk. `TRACE`/`TRAP` do not by themselves turn seccomp into a filesystem/URL object control tool.

Decisions must be grounded in the **threat model, workload resilience, test evidence, and operational readiness**, not how strict an action name sounds.

## 5. RuntimeDefault, Unconfined, and custom profiles

### 5.1. Three common strategies

| Configuration type | Meaning | Assessment |
|---|---|---|
| **RuntimeDefault** | Uses the default profile provided by the container runtime | **Preferred baseline** for most apps when the runtime is well maintained |
| **Custom profile** | Uses a reviewed policy file tailored to a specific workload | Useful when tighter limits or specialized syscalls are needed; requires versioning/testing |
| **Unconfined** | Applies no seccomp profile restriction per workload config | Not a safe default; must be treated as a high-risk exception |

`RuntimeDefault` is not a globally immutable file. Docker, containerd, CRI-O, runc, and related versions/configurations may choose different rules. The same Pod YAML can yield different behavior if scheduled onto a node running a different runtime or version.

Never state "`RuntimeDefault` always blocks exact syscalls X, Y, Z" without verifying the **runtime/version/architecture/kernel** of the target environment. Lists commonly shown in documentation are **examples**, not guarantees for every cluster.

### 5.2. Deny-by-default model with exceptions

Many default profiles are built around `defaultAction=ERRNO` with an `ALLOW` list for widely used syscalls, plus conditions tied to architecture, capabilities, or kernel version. Certain syscalls may use alternative errnos or dedicated rules to maintain compatibility.

For standard application workloads, the preferred approach is:

1. Start with the actual default profile of the runtime on target nodes.
2. Exercise the application and real functional journeys.
3. Identify unneeded syscalls and code paths that must be preserved.
4. Create a custom profile (if justified) by keeping a known-working baseline and making controlled changes.
5. Test on every supported runtime/architecture/kernel; re-review on upgrades.

Do not use a short denylist with `defaultAction=ALLOW` in production and claim it is "hardened," because most other syscalls remain permitted.

### 5.3. Why not use an allowlist derived from a 5-minute trace?

Tracing during one test session only captures syscalls **that happened to run**. Infrequently executed branches may need different syscalls:

- Certificate reloads, automatic secret rotation, logging when disks fill.
- DNS timeouts, route changes, retries, backoff, crash handlers.
- Thread allocation under load spikes; GC, allocator, JIT.
- Library or base image upgrades changing syscalls (`clone3`, `openat2`, `futex` variants…).
- Startup/migration/backup or graceful shutdown.
- IPv6 or multi-architecture paths not triggered in the lab.

Generating an allowlist from a trace can be a **research starting point**, not proof of completeness. Production readiness requires regression tests, running in appropriate observation modes, testing rare failures, and rollback capability.

## 6. Docker hands-on: reading, testing, and verifying seccomp

**Lab prerequisites:** Isolated Linux VM, Docker Engine allowing container creation, kernel and runtime supporting seccomp. Do not operate on production hosts; do not use sensitive data. Image examples use placeholder `registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST`; replace it with an approved, digest-verified image containing `sh`, `id`, `uname`, and `grep`.

### 6.1. Observing seccomp status without changing configuration

On the lab VM:

```bash
# Runtime, seccomp, and platform information.
docker info

# Check mode in the current host shell process.
grep -E '^(Name|NoNewPrivs|Seccomp|Seccomp_filters):' /proc/self/status
```

In a container run with the runtime default:

```bash
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c '
    grep -E "^(Name|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/self/status
    uname -a
  '
```

If `Seccomp: 2`, the process is in **seccomp filter mode**. `Seccomp: 0` means no seccomp applies to the inspected process. `Seccomp: 1` is strict mode. The `Seccomp_filters` field may not be emitted by the kernel or may show more than one filter.

**Inspection caveat:** The shell's status inside `docker run` describes that shell process itself. `/proc/1/status` is useful for inspecting PID 1 in the container. When launching a new shell, do not assume every other process shares identical capabilities/sets/filters in all situations.

### 6.2. Writing an illustrative profile: blocking only `uname`

The lab objective is to **observe seccomp taking effect** on a benign syscall. We pick `uname` because the `uname -a` tool typically invokes the corresponding syscall. The JSON below **allows all other syscalls by default**, so it is strictly for **demonstrating the mechanism**; **it is not suitable as a production hardening profile**:

```json
{
  "defaultAction": "SCMP_ACT_ALLOW",
  "syscalls": [
    {
      "names": ["uname"],
      "action": "SCMP_ACT_ERRNO",
      "errnoRet": 1,
      "args": []
    }
  ]
}
```

On the **lab VM**, save the JSON content to a local file such as `/tmp/seccomp-lab-deny-uname.json`. This file is read by the Docker client on container creation; it is not a Kubernetes configuration and does not need to be copied into the image.

Reading the profile via table:

| Component | Value in example | Meaning |
|---|---|---|
| `defaultAction` | `SCMP_ACT_ALLOW` | Syscalls not matching a rule continue to be allowed |
| `syscalls[0].names` | `["uname"]` | Selects the `uname` syscall |
| `action` | `SCMP_ACT_ERRNO` | Prevents the kernel from executing the syscall; returns an error |
| `errnoRet` | `1` | `EPERM` on Linux |
| `args` | `[]` | Applies no additional conditions on syscall arguments |

This is a **single-entry denylist**. It demonstrates the action correctly, yet does not meaningfully reduce attack surface because nearly all syscalls remain permitted.

### 6.3. Running positive and negative tests

```bash
# Replace JSON path and image digest with values prepared in the lab.
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --security-opt seccomp=/tmp/seccomp-lab-deny-uname.json \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c '
    echo "Testing normal command:"
    id
    echo "Testing blocked syscall:"
    uname -a
    echo "Exit code of uname: $?"
    grep -E "^Seccomp:" /proc/self/status
  '
```

Expected on a runtime supporting this JSON format:

1. The shell and `id` still work because the syscalls they need are not blocked by the `uname` rule.
2. `uname -a` receives an error such as `Operation not permitted` and returns a non-zero exit code.
3. `Seccomp: 2` confirms filter mode on the shell process (it does not prove which file was used without checking runtime config).
4. If the image lacks `uname` or a different syscall is invoked than expected, the result must be re-investigated; do not conclude "seccomp is not working" from a command-not-found message.

`echo "Exit code of uname: $?"` prints the exit code of `uname` if the shell continues executing. Subsequent `echo` or `grep` commands can make the overall container exit code succeed even though `uname` failed; **inspect output step by step**, not just the final exit code.

**Reminder:** do not use this profile as a production defense. For real workloads, use `RuntimeDefault` or a profile built upon an audited baseline, not a nearly all-`ALLOW` profile.

### 6.4. Comparing with runtime default and ending the lab

Re-run the **same image** without specifying a custom seccomp profile, recording `uname` and filter status:

```bash
docker run --rm \
  --network=none \
  --cap-drop=ALL \
  registry.example.com/labs/diag@sha256:REPLACE_WITH_VETTED_DIGEST \
  sh -c 'uname -a; grep -E "^Seccomp:" /proc/self/status'
```

If `uname` succeeds under the default yet fails under the custom profile, you have observed the difference caused by the deny rule in the lab. Filter status may still read `2` in both runs because the default profile also uses seccomp.

After the exercise, delete **only the lab JSON file you created** per the VM cleanup process; do not change the Docker daemon-wide seccomp policy and do not let the illustrative profile enter production CI/CD.

### 6.5. What to check when the lab fails

| Symptom | Possible cause | Reasonable action |
|---|---|---|
| Docker reports JSON not found | Wrong path on the machine running Docker client | Check lab file, read permissions, absolute path |
| Runtime rejects profile | JSON/action/format unsupported, syscall/architecture mismatch | Check Docker, runtime, libseccomp versions and schema |
| `uname` succeeds under custom profile | Rule not applied, wrong file, platform not enforcing as expected | Check container creation command, `Seccomp` status, and syscall name |
| `id` or shell fails to start | Different profile or missing dependency/unsuitable image | Revert to RuntimeDefault; adjust only in the lab |
| `Permission denied` appears elsewhere | Could also be capabilities, file permissions, read-only mount, LSM | Classify error source rather than blaming seccomp |

**Do not fix this by running a `--privileged` container or turning off all controls.** Compare against the baseline, identify the affected syscall, and make minimal changes in a safe environment.

## 7. Kubernetes: `seccompProfile` at Pod and container level

Kubernetes provides `securityContext.seccompProfile` for Linux workloads. This is where the **intent to apply a syscall profile** to a container is declared; actual filter creation is coordinated by kubelet and the container runtime at container startup.

### 7.1. Values of `seccompProfile.type`

| Type | Interpretation | When to use |
|---|---|---|
| `RuntimeDefault` | Uses the runtime's default seccomp profile on the node | **Recommended baseline** for normal applications |
| `Localhost` | Uses a file-based profile installed **on the node** and referenced via `localhostProfile` | When a specialized, verified workload profile is needed |
| `Unconfined` | Requests no seccomp profile restriction for that target | Do not use as default; requires exception review and may be rejected by admission |

An **omitted** value should not automatically be assumed to provide `RuntimeDefault`: behavior depends on Kubernetes version, kubelet, the `seccompDefault` option, and runtime configuration. To keep policies readable and reviewable, **explicitly declare `RuntimeDefault`** at the Pod or container level where supported.

Seccomp applies to **Linux containers**, not syscall control for Windows containers. When managing multiple operating systems, inspect `spec.os.name`, scheduling, PSS, and corresponding runtime capabilities.

### 7.2. Example Pod with `RuntimeDefault`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-api
  namespace: security-lab
  labels:
    app: report-api
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/report-api@sha256:REPLACE_WITH_VALID_DIGEST
      ports:
        - containerPort: 8080
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
```

This is a **sample manifest** and cannot be deployed verbatim because the image digest is a placeholder. The `security-lab` namespace must also exist and the learner must have permissions to use it.

Layer-by-layer breakdown:

- `spec.securityContext.seccompProfile.type` at the **Pod** level serves as the default for eligible containers inside unless overridden at the container level.
- `runAsNonRoot` and `runAsUser` address process identity, **not** seccomp.
- `allowPrivilegeEscalation: false` reduces the ability to gain new privileges via `execve` and complements seccomp.
- `capabilities.drop: ["ALL"]` reduces granted kernel privileges; seccomp is still needed to block unwanted syscalls.
- `readOnlyRootFilesystem` protects the container filesystem; it is not a path-based syscall filter rule.
- `automountServiceAccountToken: false` prevents default token mounting when the app does not need the Kubernetes API; this is a separate control layer.
- `resources` governs CPU/memory; it is not a syscall allowlist.

Production workload design also requires health probes, Secrets/ConfigMaps, necessary writable volumes, NetworkPolicy, scanned/signed images, and other governance rules. Seccomp does not solve those needs.

### 7.3. Container-level override

Suppose a Pod includes an application container and a sidecar. The Pod uses `RuntimeDefault`, while in a lab environment we want **only one container** to use a dedicated profile:

```yaml
spec:
  securityContext:
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/app@sha256:REPLACE_WITH_VALID_DIGEST
    - name: test-sidecar
      image: registry.example.com/labs/diag@sha256:REPLACE_WITH_VALID_DIGEST
      securityContext:
        seccompProfile:
          type: Localhost
          localhostProfile: profiles/diag-v1.json
```

This is an **abbreviated `spec` snippet** to explain scope, not a standalone Pod manifest. Container `app` inherits the Pod's `RuntimeDefault`, while `test-sidecar` declares a separate `Localhost` profile. If init containers or ephemeral containers exist, policies applied to each component must be checked; do not inspect only the main container.

Leaving one container `Unconfined` or `privileged` in a Pod can affect the overall security assessment; an untrusted sidecar may share certain resources with the app. Do not use `Localhost` as a workaround to bypass container permission/secret controls.

### 7.4. Where are Localhost profiles placed?

When using:

```yaml
securityContext:
  seccompProfile:
    type: Localhost
    localhostProfile: profiles/report-api-v3.json
```

The `localhostProfile` value is a **path relative to kubelet's seccomp profile directory on the node**, not a URL and not file content inside a ConfigMap. In common configurations, kubelet's root is `/var/lib/kubelet` and the seccomp directory beneath it may be `/var/lib/kubelet/seccomp`, so the name above maps to:

```text
/var/lib/kubelet/seccomp/profiles/report-api-v3.json
```

The actual path **depends on the deployment setup and kubelet's `--root-dir`**, so verify it on the running nodes. Never assume a Pod YAML can copy profile files onto nodes by itself.

Prerequisites before selecting `Localhost`:

1. The profile is built, reviewed, and versioned in configuration management.
2. The file is securely distributed to **every node where the Pod can be scheduled**, or scheduling is restricted to prepared nodes.
3. Verify hash/checksum and file permissions so untrusted workloads cannot overwrite profiles on the host.
4. Kubelet/container runtime has read access to the profile and supports its schema/actions.
5. Test an actual Pod on each target node group; if the file is missing, sandbox/container creation may fail.
6. Maintain a clear rollback to an approved profile rather than defaulting to `Unconfined`.

**Do not create files under `/var/lib/kubelet/seccomp` manually on production nodes just to experiment.** Use cluster/node configuration workflows managed by the platform team, with consistency tracking and rollback mechanisms.

### 7.5. Setting seccomp under Restricted Pod Security Standards

Kubernetes **Pod Security Standards (PSS)** and **Pod Security Admission (PSA)** enforce requirements on manifests. For Linux Pods under **Restricted** in versions enforcing seccomp requirements, the profile must match allowed values—typically `RuntimeDefault` or `Localhost`—and must not intentionally choose `Unconfined`.

Restricted rules also cover other layers such as capabilities, privilege escalation, and non-root execution depending on PSS version. **Passing Restricted seccomp does not mean the entire Pod complies** if remaining fields violate the standard.

Example observing namespace policy labels:

```bash
kubectl get namespace security-lab --show-labels
kubectl describe namespace security-lab
```

Setting `enforce/audit/warn=restricted` is a **namespace policy change** and must be performed by authorized personnel in an approved environment. `enforce` mode can reject Pods on creation; `warn` emits warnings on matching requests; `audit` adds audit annotations per Kubernetes mechanics. They do not replace runtime verification.

### 7.6. `seccompDefault` on kubelet

Kubelet provides an option to manage default seccomp behavior for Pods/containers when no profile is declared. When the corresponding default mechanism is enabled, kubelet can apply `RuntimeDefault` to containers that do not declare their own seccomp profile.

Do not confuse three concepts:

- **`RuntimeDefault` in the manifest:** readable/reviewable configuration in Git and the Pod spec.
- **`seccompDefault` on kubelet:** node-level defaulting behavior, dependent on operations configuration.
- **Runtime default seccomp:** actual rule contents provided by the runtime.

In multi-node clusters, the same application can experience different baselines if runtimes/nodes are inconsistent. Manage runtime versions and verify enforcement during upgrades.

## 8. Reading and reviewing a real profile systematically

When receiving a seccomp JSON file from another team or platform engineering, review it step by step; do not just glance at a few blocked syscall names.

### 8.1. Questions before reading the file

1. **Target:** is the profile for a web app, data-processing job, build runner, or observability agent?
2. **Platform:** which Linux kernel, architecture, runtime, libseccomp, and cgroup/user namespaces?
3. **Legitimate operations:** what sockets, filesystems, threads, processes, IPC, mounts, or debug capabilities does the workload need?
4. **Threat model:** which syscalls could expose unnecessary kernel surface?
5. **Evidence:** which application version/digest was tested, and are canary/rollback plans in place?
6. **Owner:** who approves changes, and who updates it during runtime/kernel upgrades?

### 8.2. Layer-by-layer review process

| Step | What to check | Example finding |
|---|---|---|
| 1 | Identify `defaultAction` and errno | `SCMP_ACT_ALLOW` requires caution because nearly all syscalls are allowed |
| 2 | Read `architectures/archMap` list | Rules only cover `x86_64` while workload also runs on `arm64` |
| 3 | List unconditional/conditional `SCMP_ACT_ALLOW` rules | `mount` broadly allowed even though the app needs no mounts |
| 4 | List `ERRNO/TRAP/KILL/LOG/NOTIFY` | `LOG` does not block; `KILL_PROCESS` can cause crashes |
| 5 | Inspect `args` and masked flags | Using `EQ` instead of masked, or wrong argument index |
| 6 | Check capability/kernel/runtime conditions | Rule only applies when a capability is granted or syscall is supported |
| 7 | Compare against actual runtime default | Did it accidentally open a syscall the default previously blocked? |
| 8 | Check error/fallback cases and rare paths | `clone3` returning `EPERM` prevents library fallback |
| 9 | Inspect test and log evidence | App functions properly, negative tests prove unneeded syscalls are denied |
| 10 | Check version control | Has owner, hash, review schedule, and rollback plan |

**Tip:** A long JSON file with hundreds of syscalls is not automatically safer than a short one. What matters is **default behavior, breadth of each rule, conditions, and runtime outcomes**, not line count.

### 8.3. Syscall names and variants easily overlooked

| Operation group | Potentially related syscalls (illustrative) | What to consider |
|---|---|---|
| Process/thread creation | `clone`, `clone3`, `fork`, `vfork` | Libraries may switch variants; do not block indiscriminately if the app needs threads |
| Namespace changes | `unshare`, `setns`, certain uses of `clone` | Carries namespace risks, but policy must check flags and actual privileges |
| Mount | `mount`, `umount2`, newer mount APIs | Normal apps should not mount; runtime/init may act before the filter attaches |
| BPF/performance | `bpf`, `perf_event_open` | Some monitoring agents need controlled exceptions |
| Keyring | `keyctl`, `add_key`, `request_key` | Relevant to certain keyring operations, does not replace secret management |
| Process debugging | `ptrace`, `process_vm_readv` and related paths | Reading another process's state requires checking capabilities, namespaces, LSM |
| Filesystem | `open`, `openat`, `openat2`, `renameat2` | Do not use seccomp to compare paths; these may be legitimate app syscalls |
| Networking | `socket`, `connect`, `bind`, `sendto` | Blocking all of them breaks services; let NetworkPolicy and identity govern destinations |
| Sync/time | `futex`, `futex_waitv`, `clock_gettime` | Language runtimes/GCs may need these even if app code does not call them directly |

The syscalls in this table are **groups to review**, not claims that they are blocked by default or dangerous in every context. A single syscall can have multiple modes, flags, and additional permission/capability constraints.

### 8.4. Do not replace RuntimeDefault with an ad-hoc "deny all"

A hand-crafted allowlist containing only `read/write/exit` will not suit a real HTTP application. If startup fails, **do not** add every syscall by flipping `defaultAction` to `ALLOW` and declare security done.

The right process is to start from a working baseline profile, define small changes, and test. If a **deny-by-default** profile is needed for a specialized workload, build the allowlist around the runtime, ABI, error paths, and deep testing—never derive it from a short trace session.

## 9. Observing enforcement on Kubernetes

### 9.1. Reading deployed configuration

```bash
# Replace placeholders with a namespace and Pod you are authorized to observe.
kubectl get pods -n security-lab -o wide
kubectl get pod POD_NAME -n security-lab -o yaml
kubectl describe pod POD_NAME -n security-lab

# View current / previous container logs when restarting.
kubectl logs POD_NAME -n security-lab -c app
kubectl logs POD_NAME -n security-lab -c app --previous
```

What to look for:

- `spec.securityContext.seccompProfile` on the Pod.
- Whether `spec.containers[].securityContext.seccompProfile` overrides it.
- `status.containerStatuses[]`: running state, restart count, last termination reason/exit code.
- Events: admission rejections, container/sandbox creation errors, missing Localhost profile, mount errors, or other issues.
- Image digest/runtime version/node: verify the exact running environment.

`kubectl get pod` shows the **requested configuration**, but does not let you fully conclude what filter contents were installed. Especially with `Localhost`, verify the file and runtime on the node per platform procedures.

### 9.2. Reading `/proc` inside a container (when a shell exists)

```bash
kubectl exec -n security-lab POD_NAME -c app -- \
  sh -c 'grep -E "^(Name|NoNewPrivs|Seccomp|Seccomp_filters):" /proc/1/status'
```

If a minimal image lacks `sh`/`grep`, do not swap a production image for a less secure debug image just to read one field. Use approved node/runtime observability mechanisms or a staging environment with an equivalent diagnostic build. `kubectl exec` also requires Kubernetes RBAC; do not grant broad exec permissions to everyone just for lab exercises.

**Interpreting results:**

| `Seccomp` | Basic meaning |
|---:|---|
| 0 | No seccomp mode enabled on the inspected process |
| 1 | Strict mode |
| 2 | Filter mode |

Do not conclude from `Seccomp: 0` on a **host** process that a container lacks seccomp. You must inspect the right process, right PID namespace, and right time.

### 9.3. Audit and denial logs

Depending on audit/kernel settings and operator permissions, evidence sources may include:

```bash
# On a lab VM or authorized admin node (not a command for normal containers):
sudo ausearch -m SECCOMP

# View kernel journal if the system logs related events.
sudo journalctl -k --no-pager | grep -i seccomp

# Check supported actions and kernel logging configuration when present.
cat /proc/sys/kernel/seccomp/actions_avail
cat /proc/sys/kernel/seccomp/actions_logged
```

**Important:**

- Audit logs may lack events because logging is disabled, the profile returns unlogged `ERRNO`, permissions are lacking, or logs are routed elsewhere.
- `SCMP_ACT_LOG` **does not block syscalls**; its primary purpose is observation.
- Some events record only syscall number/arch and metadata, not the application's logical cause.
- Do not share logs containing PIDs, paths, arguments, or sensitive data outside authorized investigation channels.

If tracing is required, use approved tools in lab/staging. `strace` may require ptrace permissions and can be restricted by seccomp, capabilities, Yama, or LSM. **Do not grant `CAP_SYS_PTRACE` or enable privileged mode in production just to run strace.**

### 9.4. Distinguishing signs when syscalls are blocked

| Symptom | Possible causes | Next check |
|---|---|---|
| `Operation not permitted`/`EPERM` | Seccomp `ERRNO=EPERM`, capabilities, namespaces, LSM, or other permissions | Rule/errno, CapEff, LSM audit, syscall and environment |
| `Function not implemented`/`ENOSYS` | Kernel lacks syscall or seccomp intentionally returns ENOSYS | Kernel/ABI, runtime default, fallback behavior |
| Process receives `SIGSYS` | Seccomp `TRAP`/kill action or another signal source | Termination info, audit, action configuration |
| Container `CrashLoopBackOff` | Startup syscall blocked, broken image, invalid config… | Pod events, previous logs, profile and image version |
| Pod fails to create container | Missing Localhost file or unparseable/unsupported profile | Kubelet/container runtime logs and profile distribution |
| Errors only on certain nodes | Differing kernel/runtime/libseccomp/profile files | Node inventory, digest, arch, kubelet config |

If `SIGSYS` causes process exit, the exit code is sometimes displayed using the `128 + signal number` convention; however, **do not treat a fixed exit code as sole proof**. Handling and status reporting vary across init/runtime/shell.

## 10. Designing a least-privilege seccomp rollout workflow

### 10.1. From baseline to specialized profile

```mermaid
flowchart TD
  A["Identify workload, image digest, runtime, arch"]
  B["Apply RuntimeDefault + non-root + drop ALL"]
  C["Run startup, load, failure, and shutdown tests"]
  D{"Any syscall blocked?"}
  E["Collect logs, errno, syscall, ABI"]
  F{"Is this required functionality?"}
  G["Fix code/config; avoid unneeded syscalls"]
  H["Review narrow exception, test separately"]
  I["Positive & negative tests; inspect kernel filter"]
  J["Canary and monitor; roll back to safe baseline"]
  K["Attach profile version, owner, evidence"]
  A --> B --> C --> D
  D -->|"No"| I
  D -->|"Yes"| E --> F
  F -->|"No"| G --> C
  F -->|"Yes"| H --> C
  I --> J --> K
```

**Choosing the right fix direction:** Permission errors after enabling seccomp do not prove a syscall must be allowed. We must evaluate whether that feature fits the application's design. For instance, an app that mounts devices itself should usually be redesigned or moved to an infrastructure agent rather than letting the app call `mount` on every request.

### 10.2. Positive and negative testing

| Group | Test case | Expectation |
|---|---|---|
| Positive | Startup, config reading, opening app port | Runs normally under intended profile |
| Positive | Request handling, database connections, DNS, TLS | No functional or latency regressions |
| Positive | Increasing load/concurrency, creating needed threads | Legitimate syscalls not blocked at peak |
| Positive | Cert/log rotation, error handling, graceful shutdown | Rare execution paths not blocked |
| Negative | Attempt syscall listed in a **lab** deny rule | Denied with expected action/errno |
| Negative | Test diff between custom and RuntimeDefault | Only intentional changes produce differences |
| Negative | Test `Unconfined`/disallowed profile | Blocked by admission policy when enforced |
| Negative | Test missing Localhost profile on staging node | Pod creation fails clearly, never silently drops seccomp |

Do not build negative tests using destructive actions, DoS, or kernel config changes on real systems. You can pick a benign syscall like `uname` in a lab to verify policy mechanics.

### 10.3. Compatibility matrix before rollout

| Test axis | Values to cover |
|---|---|
| Architecture | `x86_64`, `arm64`, and secondary ABIs if actually used |
| Kernel/node image | Versions currently running in the cluster |
| Container runtime | Docker/containerd/CRI-O per actual configuration |
| Libseccomp/OCI runtime | Versions installed on nodes |
| Application | Approved image digests/versions for deployment |
| Functional paths | Startup, steady-state, errors, peak load, graceful shutdown |
| Policy scope | Pod-level, container-level, Localhost file distribution |
| Rollback capability | Revert to an approved profile, not `Unconfined` |

A profile tested on `x86_64` with one kernel is not guaranteed to run unchanged on `arm64`. New syscall usage can emerge after upgrading libc or language runtimes even without business code changes.

### 10.4. Template for recording a syscall exception

```text
Exception name:           SEC-EXAMPLE-001
Workload / namespace:     report-api / security-lab
Owner:                    Application team + platform team
Image digest:             sha256:<actual digest>
Runtime / kernel / arch:  <specify>
Base profile:             RuntimeDefault <runtime/version>
Syscall and conditions:   <name, number per ABI, args, action>
Error/evidence:           <timestamp, errno, log, test>
Why feature needs it:     <business description>
Non-syscall alternative:  <assessment>
Risks & compensating:     <description>
Positive test:            <result>
Negative test:            <result>
Reviewer / approval date: <person, date>
Review cadence:           <on image/kernel/runtime change>
Rollback:                 <known-safe profile/version>
```

In a public document, do not fill in sensitive internal details, secret paths, or unnecessary identifying data.

## 11. Threat analysis and the value of seccomp

### 11.1. Selecting syscalls from a threat model, not a generic "dangerous" list

| Workload / asset | Scenario to consider | Related syscalls (examples) | Accompanying boundaries/controls |
|---|---|---|---|
| Standard HTTP app | RCE attempts to change namespace/mount | `unshare`, `setns`, `mount`, `clone` variants | Seccomp + capabilities + namespaces + read-only filesystem |
| Untrusted code build job | Build code attempts kernel ops unrelated to compiling | `bpf`, `perf_event_open`, `keyctl` depending on toolchain | Worker isolation, seccomp, resource limits, no host socket mounts |
| Node monitoring agent | Tool authorized to observe processes, performance | `perf_event_open`, `bpf`, `ptrace` per task | Agent separation, node boundary, controlled privileges, audit |
| Secret management service | Key leakage from files/volumes or API | `openat`, `read` are valid syscalls for many apps | File permissions, minimal secret mounts, identity/RBAC; do not path-filter via seccomp |
| Frontend calling backend | Sending unauthorized requests or network scanning | `socket`, `connect` are normal functionality | NetworkPolicy, mTLS/TLS, authentication and authorization |

Do not apply deny rules to `socket` or `read` merely because they can be abused: an HTTP service genuinely needs networking and data reads. Seccomp is most effective when denying **classes of syscalls outside the workload's role**, after verifying compatibility risk.

### 11.2. Three failure modes to distinguish

**Case 1 — Overly permissive profile:** Workload has a seccomp filter with `defaultAction=ALLOW` and blocks almost nothing. On paper it "has a profile," yet fails to reduce the attack surface.

**Case 2 — Overly strict profile:** A Go/Java/Python or libc update calls a new syscall during peak load. The profile denies it; the app errors or crashes, hurting availability. This is also an operational security risk because it degrades service availability.

**Case 3 — Turning off the profile to fix errors:** The team sees `EPERM` and switches to `Unconfined` or a privileged container. Functionality may return, but most syscall-level defense goals are bypassed. Root-cause analysis and evidenced exceptions are needed instead.

Accordingly, the goal of hardening is not merely maximizing blocked syscall counts; it is **reducing unnecessary kernel behaviors while preserving all legitimate functionality**.

## 12. Real-world scenarios and handling

### Scenario A — Application fails after runtime upgrade

A Python container ran stably under `RuntimeDefault`. After changing node image/runtime, a new library invokes a syscall not handled as expected by the current profile; requests suddenly fail with `EPERM`.

**Investigation:** Record image digest, node, kernel, runtime/libseccomp version, and regression timestamp. Compare actual syscalls and errnos between old/new nodes in staging; inspect logs/audit if available. Check whether it is `clone3`/`openat2` or another syscall with fallback mechanics.

**Handling:** Determine application/library vs. runtime profile responsibility, perform controlled updates/adjustments, or pin/roll back the affected version; do not open all syscalls with `Unconfined`. Integrate compatibility testing into node upgrade pipelines.

### Scenario B — Localhost profile present on only half the nodes

Workload configures `Localhost` with `profiles/report-api-v3.json`. Pods run on node A but fail initialization on node B.

**Investigation:** Check kubelet's exact `--root-dir` and profile directory on each node, file checksums, ownership, JSON/schema, runtime support, and scheduling constraints. `kubectl describe pod` may show container creation failure events.

**Handling:** Use node management workflows to distribute the same reviewed profile to all eligible nodes, or schedule the workload only onto prepared nodes. Do not drop `seccompProfile` just to "run everywhere" without a risk assessment.

### Scenario C — Scanner sees `Seccomp: 2` and reports everything secure

An inventory tool reads `Seccomp: 2` from `/proc/1/status` and marks the workload "secured."

**Analysis:** `2` only indicates filter mode, not which syscalls the profile allows or denies. A profile with only default `ALLOW` still produces `Seccomp: 2`.

**Handling:** Cross-check Pod spec, runtime/default profile, Localhost file, and negative tests. Combine admission policies, capabilities, user identity, LSM, and secret/network controls.

### Scenario D — Team wants to capture all syscalls to learn

A team enables a `SCMP_ACT_LOG` profile for every syscall and assumes one hour of logs produces a complete production allowlist.

**Analysis:** `LOG` permits syscalls to run; logs may still be incomplete, particularly on error branches or rare situations. Audit data may contain sensitive details and impose significant observability overhead.

**Handling:** Profile in test environments using synthetic data, incorporating error/load traces and understanding runtime syscalls; build profiles from a solid baseline, then test both valid flows and forbidden behaviors.

### Scenario E — Kubernetes workload killed with `SIGSYS`

A container newly switched to a custom profile enters a restart loop. Application logs are brief or empty; terminated status shows a related signal.

**Investigation:** Look for `KILL_PROCESS`/`TRAP` actions in the profile, inspect runtime metadata and logs/audit on authorized nodes. Reproduce in staging with the exact production image digest and profile version. Identify the syscall/ABI and calling code.

**Handling:** Revert to the **previously approved profile** via rollback procedures, confirm service recovery, and analyze why the custom rule blocked a valid code path. Do not leave `Unconfined` as a long-term fix.

### Scenario F — Pod contains a privileged sidecar

The application uses `RuntimeDefault` and drops capabilities, yet a sidecar runs `privileged` or `Unconfined` to manipulate networking/processes.

**Analysis:** The main container's seccomp profile does not guarantee the entire Pod shares the same control level. A sidecar may share the network namespace, volumes, or credentials per Pod design. An overly privileged container creates a boundary requiring its own threat model.

**Handling:** Separate platform agents from application Pods if possible; review each container's privileges/volumes/secrets, enforce Pod Security admission, and document owned exceptions.

## 13. Managing profiles as security artifacts

Custom seccomp profiles should be governed similarly to policy/code:

- **Versioned and owned:** tied to workload, runtime, architecture, modification date, commit, and reviewer.
- **Provenance and hashed:** verify Localhost file checksums on every node; distribute only through approved channels.
- **Tested:** verify schema, runtime acceptance, valid functionality, forbidden operations, and error flows.
- **Canaried:** deploy to a small subset of workloads/nodes first; monitor restarts, latency, error rates, and audit.
- **Rollback-ready:** revert to a previously verified profile version, never "temporarily" enabling `Unconfined` outside an exception workflow.
- **Change-controlled:** review/update profiles whenever image, base image, libc, kernel, runtime, or architecture changes.
- **Monitored:** track Pod admission/restarts, relevant syscall denials, node discrepancies, and application behavior.

### 13.1. Example release management table

| Field | Illustrative value |
|---|---|
| Application | `report-api` |
| Image | `registry.example.com/apps/report-api@sha256:<actual digest>` |
| Baseline | `RuntimeDefault`, containerd/runc per inventory |
| Custom profile (if needed) | `profiles/report-api-v3.json` |
| Architecture | `x86_64`; `arm64` unapproved until tested |
| Reason for change | Deny syscalls outside application functionality |
| Positive checks | API, DB, TLS, DNS, shutdown, load tests |
| Negative checks | Representative test syscall matching expected action |
| Owner | Application team + platform |
| Approval | Security reviewer per organizational workflow |
| Rollback | Revert to tested `RuntimeDefault` or prior profile version |

In the illustrative table, `<actual digest>` is a placeholder. Do not put fake digests into real manifests; verify registry and scanned/signed images per policy before rollout.

### 13.2. CI/CD must go beyond JSON syntax checks

A CI job can:

1. Parse JSON and validate against the target runtime version's schema.
2. Block changes like `defaultAction=SCMP_ACT_ALLOW` or `Unconfined` outside approved exception lists.
3. Diff new rules against the approved profile; highlight widened or tightened syscalls/actions.
4. Run the workload using the current build's image digest and exact profile in a Linux environment with a compatible runtime.
5. Execute functional tests and defined negative tests.
6. Bind test results to commit/image digest/profile hash; allow promotion only on pass.

**Valid JSON checks are insufficient:** syntactically valid JSON can still contain syscall names unsupported by the runtime, actions disallowed by the kernel, or rules that break runtime behavior.

## 14. Pre-release profile review checklist

- [ ] Target workload, image digest, kernel/runtime/libseccomp/arch are identified.
- [ ] `RuntimeDefault`, `Localhost`, and `Unconfined` are distinguished; no implicit `Unconfined` outside policy.
- [ ] `defaultAction` is inspected first, never equating "has seccomp JSON" with hardened.
- [ ] Every expanded `ALLOW` rule is justified by required functionality.
- [ ] Every `ERRNO` rule specifies an errno matching how libraries handle errors/fallbacks.
- [ ] `args` rules have accurate index, operator, bitmask, and ABI; pointer values are not used to match file contents.
- [ ] Syscall variants such as `clone/clone3`, `openat/openat2`, ABIs, and runtime versions are checked.
- [ ] `LOG` is never treated as proof that syscalls are blocked.
- [ ] `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, or `privileged` are not granted just to fix seccomp errors.
- [ ] Real Docker or Kubernetes runtimes accept the profile and processes run with `Seccomp: 2` as expected.
- [ ] Positive tests cover startup, load handling, error branches, rotation, and shutdown.
- [ ] Negative tests verify intended syscalls are denied without introducing gaps when changing rules.
- [ ] If `Localhost`, files are distributed and checksum-verified across all eligible nodes.
- [ ] Admission/Kubernetes Pod Security is configured properly; sidecars and init containers are reviewed.
- [ ] Monitoring covers seccomp/audit errors, application latency, restarts, and node events.
- [ ] Owner, exception records, version, test evidence, and rollback to a verified baseline are in place.
- [ ] Seccomp is combined with non-root, minimal capabilities, LSM, filesystem, cgroups, network policies, and RBAC.

## 15. Reinforcement exercises and self-assessment

### Exercise 1 — Reading policy JSON

Suppose a profile contains:

```json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "syscalls": [
    {
      "names": ["read", "write", "exit", "exit_group"],
      "action": "SCMP_ACT_ALLOW",
      "args": []
    },
    {
      "names": ["uname"],
      "action": "SCMP_ACT_LOG",
      "args": []
    }
  ]
}
```

Answer:

1. How are syscalls outside the list handled?
2. Is `uname` blocked? Why or why not?
3. If applied to a full HTTP app, what is the likelihood of running successfully?
4. If the system has no audit log for `uname`, can you conclude the rule was not applied?

**Answer hint:** Default returns `EPERM`; `LOG` does not block `uname`, only requests logging when supported; the allowlist is far too incomplete so an HTTP app will likely fail; missing logs do not prove the filter is absent.

### Exercise 2 — Distinguishing control layers

Fill in the appropriate controls for each requirement:

| Requirement | Is seccomp sufficient? | Controls to combine |
|---|---|---|
| Allow app to read `/etc/app/config.yml`, not `/etc/secret` | ? | ? |
| Limit app to at most 256 MiB RAM | ? | ? |
| Prevent app from calling `bpf` if unneeded | ? | ? |
| Allow frontend Pod to connect to database only on 5432 | ? | ? |
| Prevent container from running as root | ? | ? |
| Prevent `mount` usage in a normal app container | ? | ? |

**Hint:** File permissions/LSM for paths; cgroups for memory; NetworkPolicy/identity for network flows; `runAsNonRoot` for UID; seccomp can help restrict `bpf`/`mount` while still checking other permission layers.

### Exercise 3 — Designing a profile for a workload

A Go-based `payments-api` has two containers (app and telemetry sidecar). The app listens on TCP 8080, calls a database, and logs to stdout; it needs no mounts, route changes, or eBPF operations.

Draft a design (without manually listing every syscall):

1. Pod-level seccomp configuration and container-level exceptions (if any).
2. Accompanying capability, non-root, and no-new-privileges settings.
3. Five positive test cases, two negative test cases.
4. Why not `SCMP_ACT_ERRNO` all other syscalls after seeing only a 30-second trace?
5. How to verify enforcement on the node and roll back on regression.

**Hint:** Prefer `RuntimeDefault` for both app and sidecar, with no exceptions absent evidence; check impact when upgrading Go runtime/libc and ensure compatibility across all allowed nodes.

### Exercise 4 — Multi-architecture failure analysis

A custom profile was written/tested on `x86_64`. After adding `arm64` nodes, roughly half of the Pods fail initialization.

Provide **at least six checks**, including:

- Architecture names and syscall numbers/ABIs.
- Schema/arch map compatibility with the runtime.
- Identical Localhost file hash across nodes.
- Runtime/libseccomp versions.
- Multi-arch image support.
- Pod events and container creation logs.
- Policy-compliant rollback procedure.

**Hint:** Do not diagnose solely from a `Seccomp: 2` field. Separate image/architecture failures from profile failures.

### Exercise 5 — Responding when seccomp blocks a syscall

After a rollout, the application reports `Operation not permitted`. Someone proposes changing the Pod to:

```yaml
securityContext:
  seccompProfile:
    type: Unconfined
```

Write an alternative seven-step handling plan: gather evidence, identify syscall/errno, check capabilities/LSM, review workload permissions, assess necessity, test minimal exception in staging, roll back to an approved profile, and monitor. Explain why `Unconfined` is not a safe security "fix."

### Exercise 6 — Distinguishing "has a filter" from "is protected"

Two containers yield:

```text
Container A: Seccomp: 2, profile defaultAction = SCMP_ACT_ALLOW
Container B: Seccomp: 2, profile from verified RuntimeDefault
```

Questions:

1. Why do both show `Seccomp: 2` while carrying different risk levels?
2. Does Container A actually block any syscalls if no deny rules exist?
3. Is Container B protected from all kernel bugs and secret leaks?
4. What evidence is required before marking a workload "compliant"?

**Hint:** Actual effectiveness depends on rules, actions, ABI, process scope, and other protection layers. A single checkbox cannot replace verification.

## 16. Summary

1. **Seccomp filter** is a Linux mechanism controlling system calls at the user-space → kernel boundary, reducing the attack surface of container processes.
2. **Start from `defaultAction`** when reading JSON: allow-by-default and deny-by-default are fundamentally different mindsets; `ALLOW`/`ERRNO`/`LOG` rules carry very different consequences.
3. **Seccomp inspects syscall numbers, architectures, and argument values**, not directly reading path/URL/pointer contents. It does not replace filesystem permissions, LSMs, NetworkPolicy, RBAC, capabilities, or cgroups.
4. **`RuntimeDefault` is the practical baseline** for most applications. Custom profiles need an owner, version, testing, node distribution, and rollback; `Unconfined` is a risky exception.
5. **Inspect `/proc/<pid>/status` on the right process** to determine filter state, but `Seccomp: 2` does not reveal what the policy blocks.
6. **Test both directions:** valid features must run and forbidden syscalls must be denied; do not hastily add `ALLOW` or turn off seccomp upon seeing `EPERM`.
7. **Seccomp belongs to a defense-in-depth strategy:** clean image sources, CVE/SBOM scanning, minimal capabilities, non-root execution, safe filesystems, network policies, resource limits, and runtime monitoring must work together.

## References

- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): modes, actions, filter installation, and precedence.
- [Linux kernel documentation — Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): seccomp filter architecture and `seccomp_data` object.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): capability privileges and relationship to syscalls.
- [Docker — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): how Docker uses default/custom seccomp profiles.
- [Open Container Initiative — Linux seccomp configuration](https://github.com/opencontainers/runtime-spec/blob/main/config-linux.md#seccomp): seccomp declaration model in the runtime spec.
- [Kubernetes — Restrict a Container's Syscalls with seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/): `RuntimeDefault`/`Localhost` guide and verification.
- [Kubernetes — Seccomp and Kubernetes](https://kubernetes.io/docs/reference/node/seccomp/): how kubelet/runtime handle seccomp and local profiles.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `seccompProfile`, capabilities, and complementary protection mechanisms.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): security requirements across policy levels.

**Core message:** A seccomp profile is only valuable when operators understand **which syscalls are allowed, blocked with which action, on which architecture/runtime**, and have evidence that the application still runs properly. Apply `RuntimeDefault` consistently, customize only from verified needs, and maintain monitoring and rollback like any critical security policy.
