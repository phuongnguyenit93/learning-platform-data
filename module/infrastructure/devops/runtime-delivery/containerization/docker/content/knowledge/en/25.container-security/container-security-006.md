# Role of seccomp, AppArmor, and SELinux

Containers share the **Linux kernel** with the Docker host. Namespaces separate visibility of processes, networks, mounts, and certain resources; cgroups regulate CPU, memory, and other resource usage. However, **isolating namespaces and setting resource limits are not enough to govern every action a process inside a container is allowed to perform**.

For example, an exploited web application might attempt to:

- Invoke a system call with broad kernel impact.
- Read or write a path outside its business scope.
- Access host bind-mount data despite normal Unix permissions on its account.
- Misuse a legitimate binary beyond the application's intended scope.
- Leverage capabilities or overly permissive container configs to expand blast radius.

Three Linux mechanisms commonly paired with Docker to reduce attack surface are:

1. **seccomp:** restricts **which system calls and syscall argument patterns** a process may invoke.
2. **AppArmor:** a Linux Security Module (LSM) applying **behavioral confinement profiles**, notably governing file-path access, capabilities, and related actions.
3. **SELinux:** a Linux Security Module enforcing **Mandatory Access Control (MAC) based on security labels** of processes and objects such as files, directories, and sockets.

**No single mechanism is an “absolute container sandbox.”** They complement user/group permissions, Linux capabilities, user namespaces, rootless Docker, read-only filesystems, network isolation, secrets management, image verification, and kernel patching.

This lesson belongs to the **Container Security** chapter of module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. It helps learners distinguish the three control layers, inspect actual Docker Engine configurations, diagnose `Permission denied` errors, design least-privilege runtimes, and avoid “fixing” errors by disabling entire protection layers.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why shared-kernel containers still need MAC policies and syscall filtering.
- Answer accurately **what seccomp restricts**, **what AppArmor controls**, and **what SELinux evaluates**.
- Distinguish kernel-level mechanisms from Docker CLI options like `--security-opt`.
- Inspect `docker info`, `docker inspect`, and `/proc/self/status` to verify protections.
- Understand that Docker defaults typically apply seccomp and `docker-default` AppArmor **when supported by the host**, rather than assuming every host is identical.
- Analyze SELinux process/file labels, MCS, and bind-mount relabeling `:z`/`:Z`.
- Diagnose seccomp denials, AppArmor denials, and SELinux AVC denials **without hastily disabling policy**.
- Integrate least-privilege controls into Dockerfiles/Compose and test per application.
- State the limitations of each mechanism as well as host operator responsibilities.

**Scope:** Linux containers on Docker Engine. Docker Desktop runs Linux containers inside a VM; native Windows containers use different OS security mechanisms. Steps requiring kernel auditing, SELinux enforcing, or active AppArmor apply only on compatible hosts.

## 2. Diagram of Container Defense Layers

~~~mermaid
flowchart TB
    APP["Application / process in container"] --> CALL["System calls and resource access"]
    CALL --> SYSCALL["seccomp<br/>filters syscalls + arguments"]
    CALL --> LSM["LSM authorization<br/>AppArmor or SELinux per host"]
    SYSCALL --> KERNEL["Linux kernel"]
    LSM --> KERNEL
    UID["UID/GID, DAC, Linux capabilities"] --> KERNEL
    NS["Namespaces<br/>PID, mount, net, user..."] --> KERNEL
    CG["cgroups<br/>CPU, memory, PIDs, I/O..."] --> KERNEL
    KERNEL --> HOST["Files, devices, network, host resources"]
~~~

This diagram shows how mechanisms contribute together; **it is not an exact map of kernel hook execution order**. A single operation can be blocked by multiple layers—for example, `mount()` may be blocked by seccomp, lack `CAP_SYS_ADMIN`, or be denied by LSM policy.

### 2.1. Two Different Questions: Visible or Permitted?

**Namespaces** govern which resources a process can see. **Security policies** govern what operations the process may execute within that view. A bind mount can make a host directory **appear** at `/data` inside a container, yet SELinux/AppArmor can still deny access; conversely, mounting a sensitive directory with wide permissions lets the container read it under effective policy.

A container without outbound networking can still make local syscalls. A container with a CPU quota is not thereby prevented from viewing or editing the filesystem. Never substitute resource constraints for security controls.

### 2.2. DAC, Capabilities, and MAC

| Mechanism | Primary Decision Basis | Example |
| --- | --- | --- |
| **DAC (Discretionary Access Control)** | File UID/GID, mode bits, and ACLs | UID 10001 cannot read a `0600` file owned by another UID |
| **Linux capabilities** | Granular kernel privileges separated from traditional root | Missing `CAP_SYS_ADMIN` blocks many mount operations |
| **seccomp** | Whether a syscall/argument variant may be called | Blocks certain sensitive syscalls |
| **AppArmor MAC** | Whether the program's profile allows or denies the action | Blocks file path reads/writes or capabilities per policy |
| **SELinux MAC** | Whether process label and object label have an allowed relation | Blocks container domain from reading wrong type/MCS object |
| **Namespaces** | Resource visibility boundary | Container has an isolated network namespace |
| **cgroups** | Resource budgets | `--cpus=0.5`, `--memory=256m` |

**MAC is not a new file `chmod`**, and `chmod 777` does not clear SELinux/AppArmor denials. Conversely, fixing an SELinux label does not guarantee DAC permissions permit access.

## 3. Quick Comparison Table of the Three Mechanisms

| Criterion | seccomp | AppArmor | SELinux |
| --- | --- | --- | --- |
| Category | Linux system-call filter | Linux Security Module | Linux Security Module |
| Core unit | Syscall number, argument values, action | Profile bound to program/process, paths, and capabilities | Process/object security context, type-enforcement policy |
| Question | “May the process invoke this syscall with these args?” | “Does this profile permit that access/action?” | “May source label act upon target label?” |
| File access | No full pathname-based MAC | Can enforce pathname-based rules | Enforces via type labels and MCS |
| System call access | Direct | Restricts certain ops via LSM hooks | Restricts via LSM policy hooks |
| Diagnostic log example | `SECCOMP` audit or syscall error (setup-dependent) | Kernel/audit `apparmor="DENIED"` | SELinux AVC `avc: denied` |
| Docker config | `--security-opt seccomp=...` | `--security-opt apparmor=...` | `--security-opt label=...`, daemon/policy, bind labels |
| Common default | Docker default seccomp profile when enabled/supported | `docker-default` on AppArmor-enabled hosts | Container policy/labels on SELinux-enabled Docker hosts |
| Interchangeable? | **No** | **No** | **No** |

AppArmor and SELinux are two LSMs with **different policy models**; depending on kernel/config, a host typically runs one primary LSM or supported stacking models. **Never assume both AppArmor and SELinux are enforcing on every Docker host.**

## 4. seccomp: Reducing the System-Call Attack Surface

**seccomp** (secure computing mode) uses the kernel to filter a process's system calls. Docker supports seccomp when the Engine is built with seccomp support and the kernel allows it.

A process invokes numerous syscalls to open files, spawn processes, map memory, open sockets, or request privileged actions. Seccomp asks: **“Which syscalls may be invoked, and under what argument conditions?”**

### 4.1. Seccomp Does Not Understand Business Data

A seccomp filter generally inspects syscall number, architecture, argument values, and return action. It is **not** a deep inspector of file contents, path strings, or JSON payloads:

- It can allow/deny `bpf`, `keyctl`, `mount`, or related syscall variants per policy.
- It cannot safely enforce pathname rules like “allow reading `/app/config.json` but forbid `/etc/shadow`” the way an LSM does.
- It does not enforce HTTP endpoint authorization or SQL query validation.

**Seccomp filters the doorway into the kernel**; it does not replace app permissions, MAC policies, or network filtering.

### 4.2. Docker Default Seccomp Profile

Docker typically ships a default seccomp profile providing solid protection while keeping most common workloads compatible. Docker versions may update the syscall list or rules across kernels, architectures, and security patches.

Docker documentation describes the default profile as an **allowlist** (`defaultAction` set to `SCMP_ACT_ERRNO`, permitted syscalls given `SCMP_ACT_ALLOW`, plus specific argument rules).

**Do not copy a static “blocked by default” syscall list into permanent runbooks.** Profiles evolve across Docker Engine releases and CPU architectures. Always check the actual profile/Engine version deployed.

### 4.3. Common Seccomp Actions

| Action | Conceptual Meaning | Note |
| --- | --- | --- |
| `SCMP_ACT_ALLOW` | Lets the syscall pass the filter | May still be blocked by LSM/capabilities/DAC |
| `SCMP_ACT_ERRNO` | Denies the syscall and returns configured error | `EPERM` alone does not prove seccomp caused it |
| `SCMP_ACT_KILL_PROCESS` / kill actions | Terminates the process/thread per action semantics | Use only under evaluated policy |
| `SCMP_ACT_LOG` | Logs the syscall via kernel support then allows it | Logs are not guaranteed on every host |
| `SCMP_ACT_TRACE`, `SCMP_ACT_NOTIFY` | Advanced mechanisms for tracers/supervisors where supported | Not Docker default; requires kernel/runtime support |

Do not write “if seccomp blocks, the Docker container becomes unhealthy.” A denied syscall may fail one operation, make the app log an error, or terminate the process depending on error handling.

### 4.4. Specifying Profiles via Docker

**Using the default** is usually the best option absent special requirements:

~~~bash
docker run --rm alpine:3.21 true
~~~

When your organization has authored and approved a custom profile:

~~~bash
docker run --rm \
  --security-opt seccomp=/path/to/reviewed-seccomp.json \
  alpine:3.21 true
~~~

`/path/to/reviewed-seccomp.json` is a placeholder for a **real, tested seccomp JSON file**. The Docker CLI reads the profile and passes it to the daemon; with a remote daemon, verify how profile paths are handled by your CLI version.

**Warning:** never write a tiny JSON allowlist of a few syscalls and expect an app to run. Dynamic loaders, threading, I/O, DNS, and language runtimes need far more syscalls than expected. Start from an approved default profile, measure the real workload, and refine carefully.

### 4.5. Avoid Disabling Seccomp as a Generic Fix

Docker provides `seccomp=unconfined`, which **removes an entire security control layer**. Never use it as a first step to “fix permission denied” or get an app running in production.

If a program breaks after upgrading Docker Engine:

1. Identify the syscall and log/errno.
2. Compare Docker Engine version, kernel, architecture, and image version.
3. Check the default profile, capabilities, and LSM denials.
4. Check if updating the app/library or configuring it cleanly avoids the call.
5. If an exception is strictly needed, scope it to a reviewed, tested, monitored custom profile rather than turning off seccomp entirely.

### 4.6. A Denied Operation Can Happen at Multiple Layers

For example, a failing `mount` call:

~~~text
App invokes mount()
   |
   +-- seccomp policy may block the syscall
   +-- Linux capabilities may lack CAP_SYS_ADMIN
   +-- LSM/AppArmor/SELinux may deny the operation
   +-- Kernel/filesystem may enforce other conditions
~~~

**`Operation not permitted` alone does not pinpoint the layer.** Always verify configs, error timing, and available audit records.

## 5. AppArmor: Program-Bound Confinement Profiles

**AppArmor** is a Linux Security Module using profiles to restrict allowed process behavior. A profile can express path-based file access rules, file operation rights, capabilities, networking, and other LSM-supported actions.

In short: **AppArmor describes what a program/process running under that profile is permitted to do**.

### 5.1. Docker and `docker-default`

On Linux hosts with properly configured AppArmor, Docker typically generates and loads the `docker-default` profile and applies it to **container processes** unless overridden.

Key points from Docker Docs:

- `docker-default` applies to **containers**, not to the Docker daemon itself.
- Docker may generate the default profile in a temporary location and load it into the kernel, so **`/etc/apparmor.d/docker-default` may not exist on disk**.
- If the host lacks or has not enabled AppArmor, running identical commands does not mean AppArmor protects the container.
- Custom profiles must be administered and loaded onto the host via AppArmor tools before Docker can attach them to containers.

### 5.2. Visualizing Path-Based Rules

Suppose an app only needs to read configs and write to a data dir:

~~~text
Process under AppArmor profile app-policy
   |
   +-- read /app/config/**  → may be permitted
   +-- write /data/**       → may be permitted
   +-- write /etc/**        → may be denied
   +-- use capability       → per policy rules
~~~

This is a **mental model**, not a complete AppArmor policy. Real policy syntax involves paths, access modes, mount namespaces, profile transitions, includes, capabilities, and environment rules.

AppArmor is not “just a filename allowlist”: it governs other behaviors supported by kernel/LSM. Still, its path-based orientation distinguishes it from SELinux, which centers on labels and type enforcement.

### 5.3. AppArmor Enforce, Complain, and Unconfined

Common states/modes:

| Mode | Meaning | Usage |
| --- | --- | --- |
| **Enforce** | Policy actively blocks violating operations | Production runtime protection goal |
| **Complain** | Logs violations instead of blocking per AppArmor mechanics | Controlled policy analysis/training |
| **Unconfined** | Not constrained by that AppArmor profile | Never use as a default production workaround |

Complain mode aids profile development yet weakens protection against behaviors that should be blocked. Changing host AppArmor modes affects system-wide posture and requires admin authorization.

### 5.4. Selecting a Profile via Docker CLI

When `docker-default` is available:

~~~bash
docker run --rm \
  --security-opt apparmor=docker-default \
  alpine:3.21 true
~~~

A custom profile already loaded on the host by an administrator:

~~~bash
docker run --rm \
  --security-opt apparmor=reviewed-web-profile \
  alpine:3.21 true
~~~

`reviewed-web-profile` is an **illustrative name**; the command fails if the profile does not exist or is unsupported by the runtime. **Never create or load kernel policies on shared hosts** just to run a lesson example.

### 5.5. How Do AppArmor Denials Typically Appear?

When policy denies access, the application sees `Permission denied`. Host audit/kernel logs on AppArmor systems may show lines like:

~~~text
apparmor="DENIED" operation="open" profile="docker-default" name="/some/path" requested_mask="w"
~~~

This is a **simulated log line**, not evidence of an attack or guaranteed output format across distros. Check profile name, command, path, UID/GID, mounts, and exact policy.

**Never respond reflexively with `chmod 777`**: file mode bits may already allow access while the MAC policy blocks it.

## 6. SELinux: Access Decisions Based on Security Labels

**SELinux** is an LSM enforcing Mandatory Access Control by policy—notably **type enforcement** and security context components.

Processes have security contexts; files/directories/sockets also have security contexts. SELinux checks **source label**, **target label**, **object class**, **permission**, and policy before allowing access.

### 6.1. What Is in an SELinux Context?

Conceptual format:

~~~text
SELinux_user : role : type : level/categories
~~~

Illustrative example:

~~~text
system_u:system_r:container_t:s0:c101,c202
system_u:object_r:container_file_t:s0:c101,c202
~~~

Names like `container_t`, `container_file_t`, and MCS category pairs are **examples from common container SELinux policies**, not mandatory across every distro/runtime. Exact labels depend on `container-selinux`, policy version, runtime, and host config.

### 6.2. Type Enforcement and MCS

Two containers can run processes with the same type `container_t` yet receive **different MCS levels/categories**. Policy uses these categories to stop Container A from reading Container B's private data even though both are container processes.

~~~mermaid
flowchart LR
    A["Container A<br/>process: container_t<br/>MCS c101,c202"] --> PA["SELinux policy"]
    B["Container B<br/>process: container_t<br/>MCS c303,c404"] --> PB["SELinux policy"]
    F1["File label<br/>container_file_t + c101,c202"] --> PA
    F2["File label<br/>container_file_t + c303,c404"] --> PB
    PA -->|"Per policy and DAC"| OKA["A accesses file A"]
    PA -.->|"MCS/TE may deny"| F2
    PB -->|"Per policy and DAC"| OKB["B accesses file B"]
    PB -.->|"MCS/TE may deny"| F1
~~~

This diagram does not claim **every SELinux type** is isolated by identical rules. Always inspect the effective policy and live labels.

### 6.3. SELinux Enforcing, Permissive, and Disabled

| State | Meaning | Note |
| --- | --- | --- |
| **Enforcing** | SELinux policy blocks violating actions | Production target where supported |
| **Permissive** | Logs denials without enforcing blocks | Used for controlled troubleshooting/transitions |
| **Disabled** | SELinux does not enforce on the host | No MAC layer even if Compose files include `:Z` |

Switching SELinux from enforcing to permissive/disabled alters **host security posture**, not a local app fix. Never perform this casually on operational hosts.

### 6.4. When Does Docker Use SELinux?

To use SELinux container labeling, the host must run compatible SELinux with container policies enabled and Docker daemon/runtime configured for SELinux. On distros using AppArmor without SELinux, adding `:Z` or `label=...` does not magically “turn on SELinux.”

**Never assume Docker Desktop, rootless Docker, CI VMs, or arbitrary Linux distros enforce SELinux.** Always measure host status and `docker info` first.

## 7. SELinux Bind Mounts: `:z` and `:Z`

A classic failure when running containers on an SELinux enforcing host:

~~~text
App runs with the right UID.
Host file chmod/owner look valid.
Container still gets Permission denied reading /data/config.
~~~

The cause can be **an SELinux label on the host path incompatible with the container process label**. Docker supports two suffixes in **`-v`/`--volume` bind mounts** to request relabeling:

| Mount Option | Intended Meaning | Caution |
| --- | --- | --- |
| `:z` | Label adjusted so contents can be **shared across multiple containers** per policy | Not restricted to a single service; suited when sharing is intentional |
| `:Z` | **Private/unshared** label, typically dedicated to one specific container | Other containers with different MCS may lose read access |
| `:ro,z` | Mount read-only with shared label semantics | Can still alter the **host SELinux label** |
| `:ro,Z` | Mount read-only with private label semantics | **Read-only does not skip relabeling the host source** |

### 7.1. Relative Syntax Example

~~~bash
# Example requiring a carefully chosen source path; run only on authorized SELinux hosts.
docker run --rm \
  -v "$PWD/demo-container-data:/data:ro,Z" \
  alpine:3.21 cat /data/example.txt
~~~

This is a syntax sample—**do not run without creating a dedicated lab folder and understanding SELinux relabeling effects**. It asks Docker to change host source SELinux labels to match the private container context. Without SELinux or backend support, behavior differs.

**Special warning:** `:z` and `:Z` **modify labels on the host's actual files/directories**. That can impact access by host applications and other containers **even after the test container is deleted**. Never assume `docker rm` restores original labels.

### 7.2. Never Arbitrarily Relabel System Directories

**Never use `:Z` on broad mounts like `/home`, `/usr`, `/etc`, or directories shared by other active apps** just to test. Docker Docs warn that relabeling system directories with `:Z` can break the host and require manual label restoration.

If experimenting with `:Z` in a lab, use **a small, isolated directory holding no critical data** owned by you, and know how to restore SELinux contexts per host policy. Never bind-mount production source code or real secret paths for relabel experiments.

### 7.3. Private `:Z` vs. Shared `:z` with Multiple Containers

If two containers bind-mount **the same host directory** and both specify `:Z`, relabeling for the second container can **strip MAC access** from the first because the private MCS label changes.

When sharing is truly needed, `:z` may fit better **where policy allows**, though you must still evaluate DAC, ACLs, read-only mount modes, ownership, and safe concurrent writes.

Using `:z` does not replace authorization design; it only adjusts SELinux labeling for that bind mount.

### 7.4. Limitations of `:z`/`:Z`

- These are **SELinux relabel options**, not AppArmor or seccomp flags.
- **`-v`/short syntax** supports `:z`/`:Z`; Docker Engine `--mount` documentation has no equivalent relabel flag for bind mounts.
- On platforms lacking SELinux, these options may be **ignored**.
- Docker Docs note that **some service deployment paths** may ignore SELinux relabel options and even `:ro`; never assume `docker run` behavior translates identically to every orchestrator/backend.
- Never apply `:Z` to a volume/source shared with differently labeled containers without understanding the consequences.
- SELinux relabeling does not replace Linux file permissions. **Both label and DAC must allow access.**

### 7.5. Named Volumes Do Not Mean Arbitrary Host Label Edits

Named volumes have Docker-managed lifecycles and avoid hardcoding host paths in manifests. Still, if a container hits `Permission denied` on a named volume, inspect ownership, user IDs, SELinux labels, volume driver, and runtime policy.

Do not blindly append `:Z` to every volume mapping as a cure-all; proper labeling depends on mount type, driver, and host.

## 8. Docker CLI: Which Options Relate to Security Profiles?

Common Docker option groups:

~~~bash
# Restrict capabilities and forbid privilege gain on exec
docker run --rm \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 true
~~~

Advanced options requiring approved host policies:

~~~text
--security-opt seccomp=/path/to/profile.json
--security-opt apparmor=reviewed-profile
--security-opt label=level:s0:c100,c200
~~~

They **do not replace each other**:

- `seccomp=...` configures container syscall filtering.
- `apparmor=...` selects an AppArmor profile when supported by the host.
- `label=...` adjusts SELinux labeling when enabled and supported by policy.
- `--cap-drop` reduces Linux capabilities—a **separate mechanism from seccomp and MAC**.
- `no-new-privileges` blocks exec-time privilege elevation where supported; it is not a syscall filter or file label.

### 8.1. Avoid Configs That Accidentally Strip Defenses

Options like `--privileged`, `--security-opt seccomp=unconfined`, `--security-opt apparmor=unconfined`, or `--security-opt label=disable` significantly weaken security boundaries.

**Treat them strictly as risk-evaluation cases; never run them in this lesson's labs.** `--privileged` has even wider effects across capabilities, devices, and confinement, so never treat it as a routine diagnostic trick.

### 8.2. Default Protections Differ Across Hosts

Docker Engine may run on native Linux, a Docker Desktop VM, rootless setups, and distros with different kernels, LSMs, and default profiles. Thus `docker run alpine true` succeeding **does not prove** seccomp, AppArmor, and SELinux are all active.

Always verify **Docker Security Options**, kernel/LSM state, container inspect data, and audit logs.

## 9. Safe Hands-On Practice: Observing Existing Protections

Lab goal: **observe and compare evidence** without disabling seccomp/LSMs, loading host policies, running privileged containers, or editing system files.

**Prerequisites:**

- Linux Docker Engine or corresponding Docker Desktop/VM.
- Permission to use Docker CLI and pull `alpine:3.21`.
- Never use shared/production hosts without permission.
- Use lab name `security-lab-006`; if colliding with an existing container, rename consistently.
- Bash/Linux/macOS/WSL commands; in PowerShell, adjust quoting accordingly.

### 9.1. Inspect Docker Context and Security Options

~~~bash
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'

docker ps -a --filter name=security-lab-006
~~~

`.SecurityOptions` lists mechanisms the Engine reports using—such as seccomp, AppArmor, SELinux, rootless, or user namespaces depending on backend.

**Do not conclude “not listed in one output means completely absent in kernel.”** Inspect full `docker info`, daemon version, host configuration, and respective LSM tools.

### 9.2. Run a Container with Least-Privilege Flags

~~~bash
docker run -d \
  --name security-lab-006 \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --pids-limit=64 \
  alpine:3.21 \
  sleep 3600
~~~

Explanation:

- `--user 10001:10001`: process runs with a non-root UID/GID.
- `--cap-drop=ALL`: drops runtime Linux capabilities.
- `no-new-privileges`: blocks privilege gain via eligible exec paths.
- `--read-only`: read-only root filesystem; prevents arbitrary writes to the root layer.
- `--tmpfs /tmp:...`: bounded scratch space without writing to the root filesystem.
- `--pids-limit=64`: limits process/task count via cgroups where supported, reducing fork-bomb impact.
- `sleep 3600`: generates zero CPU load; keeps the container alive for inspection.

This is a **least-privilege experiment**, not proof every app runs under all these limits. A server writing caches, binding privileged ports, running debug tracers, or spawning many threads may require justified adjustments.

### 9.3. Inspect PID 1 and Kernel Seccomp Mode

~~~bash
docker exec security-lab-006 \
  sh -c 'id; grep "^Seccomp:" /proc/self/status; grep "^NoNewPrivs:" /proc/self/status'
~~~

On a Linux host with a seccomp filter, the `Seccomp:` line may show:

~~~text
Seccomp: 2
NoNewPrivs: 1
~~~

In `/proc/self/status`, `Seccomp: 2` typically means the process is in **filter mode**; it **does not reveal which JSON profile is loaded** or which exact syscalls are permitted. `NoNewPrivs: 1` reflects the corresponding flag on the process.

When the host has AppArmor/SELinux or LSM stacking, `/proc/self/attr/current` may show the context/profile depending on LSM and kernel config, yet **never treat this single file as full proof for all LSMs**.

### 9.4. Check Docker Inspect

~~~bash
docker inspect security-lab-006 \
  --format 'AppArmor={{.AppArmorProfile}}'

docker inspect security-lab-006 \
  --format 'ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect security-lab-006 \
  --format 'SecurityOpt={{json .HostConfig.SecurityOpt}}'

docker inspect security-lab-006 \
  --format 'User={{.Config.User}} CapDrop={{json .HostConfig.CapDrop}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'
~~~

Interpretation:

- `.AppArmorProfile` may show `docker-default` on AppArmor-enabled hosts, or empty/other status.
- `.ProcessLabel`/`.MountLabel` may show SELinux contexts when daemon SELinux labeling is enabled, or empty.
- `.HostConfig.SecurityOpt` shows explicit options requested at creation; **not every default protection appears there**.
- `.Config.User`, `.HostConfig.CapDrop`, `.HostConfig.ReadonlyRootfs` show complementary settings.

**Do not conclude default seccomp is disabled simply because `SecurityOpt` lacks a JSON path.** Correlate `/proc`, `docker info`, and runtime profiles.

### 9.5. Test Writable Tmpfs vs. Non-Writable Root Filesystem

~~~bash
docker exec security-lab-006 \
  sh -c 'touch /tmp/probe && test -f /tmp/probe && echo "tmpfs writable"'

docker exec security-lab-006 \
  sh -c 'touch /etc/probe'
~~~

The second command **is expected to fail** due to the read-only root filesystem and process permissions, not necessarily AppArmor or SELinux. Lesson: classify `Permission denied` or `Read-only file system` errors before attributing them to an LSM.

### 9.6. Clean Up Only the Lab Container

~~~bash
docker rm -f security-lab-006
~~~

Delete only the container created in this section. Never run `docker system prune`, alter kernel sysctls, enable `--privileged`, or disable AppArmor/SELinux on the host.

## 10. Observing AppArmor and SELinux on the Host When Authorized

The tools below **are not guaranteed to exist on every host**. Use them only with authorized access to a real Linux host/VM where you understand the distro and security stack.

### 10.1. AppArmor: Profile Status

~~~bash
# Run on a Linux host supporting AppArmor
aa-status
~~~

If authorized to read kernel/audit logs:

~~~bash
journalctl -k --since "10 minutes ago"
~~~

Look for lines containing `apparmor="DENIED"`, profile name, and operation. Not every distro sends logs to journald identically; some hosts require `dmesg` or the audit subsystem.

**Never load/unload AppArmor profiles or switch complain/enforce modes host-wide without authorization.** That affects protection across many workloads, not just your learning container.

### 10.2. SELinux: Enforcement and Labels

~~~bash
# Linux host with SELinux tools
getenforce
sestatus
~~~

When authorized and tools are available:

~~~bash
ls -Zd /path/to/lab-directory
ps -eZ
~~~

`/path/to/lab-directory` is a placeholder for **a known lab directory**, not an instruction to scan all host files. `ls -Z` and `ps -Z` display SELinux labels where supported.

To inspect host AVC denials:

~~~bash
ausearch -m AVC,USER_AVC -ts recent
~~~

`ausearch` requires audit tooling and appropriate privileges. If unavailable, inspect kernel/audit logs permitted by host policy. Never claim zero SELinux denials just because one command finds no entries: audit rules, rate limiting, logging backends, and permissions vary.

### 10.3. Correlating Multiple Signals Together

| Question | Suggested Data | Why |
| --- | --- | --- |
| Does the host have AppArmor? | `aa-status`, `docker info` | Shows whether profiles can even be applied |
| What is the container's AppArmor profile? | `docker inspect .AppArmorProfile` | Avoid confusing daemon profile with container profile |
| Is the host SELinux enforcing? | `getenforce`, `sestatus` | Shows whether policy actively blocks violations |
| What is the SELinux process label? | `docker inspect .ProcessLabel`, `ps -Z` where applicable | Identifies domain/MCS |
| What is the host source label? | `ls -Z` on the **exact source path** | Detects bind-mount label mismatches |
| Is the seccomp filter active? | `/proc/.../status`, `docker info` | Observes filter mode |
| Which syscall or path was blocked? | Exit code/errno, audit/kernel logs | Identifies the layer instead of guessing |

## 11. Conditional SELinux Bind Mount Exercise

**Do not perform this section on hosts without SELinux or without host-owner permission to alter labels.** These commands can change security contexts of host files. If learning on Docker Desktop or a distro without SELinux enabled, read only to understand the syntax and consequences.

### 11.1. Choose a Dedicated Dummy Data Directory

On an SELinux-enforcing Linux lab host, inside a **safe directory owned by you**, create dummy data:

~~~bash
mkdir -p ./selinux-lab-data
printf 'hello-from-private-lab\n' > ./selinux-lab-data/hello.txt
~~~

**Stop if this directory already exists and contains other data.** Never reuse `/home`, `/usr`, `/etc`, production secret/config sources, or folders shared across services.

### 11.2. Read the Label Before Mounting

~~~bash
ls -Zd ./selinux-lab-data
ls -Z ./selinux-lab-data/hello.txt
~~~

Record the original context in your lab notes; never run `chcon` or `restorecon` blindly without understanding policy/paths. If `ls -Z` is missing or SELinux is disabled, relabeling labs do not demonstrate SELinux behavior.

### 11.3. Private Read-Only Mount Sample

~~~bash
docker run --rm \
  -v "$PWD/selinux-lab-data:/data:ro,Z" \
  alpine:3.21 \
  cat /data/hello.txt
~~~

Expected output when the host supports SELinux labeling and the source is properly prepared:

~~~text
hello-from-private-lab
~~~

However, **reading successfully alone does not prove SELinux is enforcing**. Verify `getenforce`, `docker info`, process labels, and file labels.

### 11.4. Read Labels After the Container Exits

~~~bash
ls -Zd ./selinux-lab-data
ls -Z ./selinux-lab-data/hello.txt
~~~

Labels may differ from before. **The container exiting does not revert host labels to their defaults.** Restoring contexts must follow host SELinux policy and ownership; never run unconditional recursive relabeling on arbitrary directories.

### 11.5. Why Not Test `:Z` on the Same Folder with Two Containers?

Private relabeling can change the MCS label for the second container, cutting off access for the first container. This experiment is unnecessary to prove the mechanism and can disrupt services sharing a source path. This lesson explains the behavior conceptually rather than creating label conflicts on shared hosts.

## 12. Compose: Applying Extra Restrictions Without Disabling LSMs

Start with a small Compose service combining least privilege **with** the host's default seccomp/LSM:

~~~yaml
services:
  security-demo:
    image: alpine:3.21
    user: "10001:10001"
    command: ["sh", "-c", "id; grep '^Seccomp:' /proc/self/status; sleep 3600"]
    cap_drop:
      - ALL
    security_opt:
      - "no-new-privileges:true"
    read_only: true
    tmpfs:
      - "/tmp:rw,nosuid,noexec,size=16m,mode=1777"
    pids_limit: 64
~~~

This configuration **does not specify custom seccomp/AppArmor/SELinux profiles**. It keeps the host/Engine defaults and adds:

- Non-root `user`.
- Minimal `cap_drop`.
- `no-new-privileges`.
- Read-only root filesystem.
- Ephemeral tmpfs for writes.
- PIDs limit to cap task creation.

### 12.1. Validate Compose Configuration Before Running

~~~bash
docker compose config --quiet
docker compose config
~~~

`config` validates only the resolved model—it does not prove AppArmor or SELinux is enforcing. To run the lab:

~~~bash
docker compose up -d security-demo
docker compose ps
docker compose logs --tail 30 security-demo

docker inspect "$(docker compose ps -q security-demo)" \
  --format 'AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} SecurityOpt={{json .HostConfig.SecurityOpt}}'
~~~

The command uses Bash `$(...)`; on PowerShell store the container ID in a variable first. To clean up:

~~~bash
docker compose down
~~~

Run only inside the test project; omit `--volumes` if data must be preserved.

### 12.2. When Custom `security_opt` Is Needed

A Compose file might include:

~~~yaml
services:
  app:
    image: example/app:1.0
    security_opt:
      - "seccomp=/path/to/reviewed-profile.json"
      - "apparmor=reviewed-web-profile"
~~~

This is a **template for a host with matching support and deployed policies**, not a standalone runnable Compose stack. SELinux hosts generally lack an AppArmor profile of that name. Never copy examples verbatim onto Docker Desktop, native Windows containers, or CI runners without checking the environment.

In production, manage security profiles as versioned artifacts with review, compatibility testing, rollout, and rollback; changing a profile is **a change to application privileges**.

### 12.3. SELinux Labeling and Compose Volumes

For a bind mount on an SELinux host, Compose supports short syntax with suffixes:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["cat", "/data/hello.txt"]
    volumes:
      - "./selinux-lab-data:/data:ro,Z"
~~~

However, **do not assume the exact same YAML applies identically across every Compose backend or Docker service**. Check SELinux support, Compose/runtime version, source path, actual labels, and host relabeling warnings. Never apply this suffix to large directories or real production data.

## 13. Crucial Limits and Intersections

### 13.1. Seccomp Does Not Replace AppArmor/SELinux

If a process is allowed to call `openat`, seccomp does not decide whether it can read every file. AppArmor or SELinux alongside DAC can still block opening a specific path/object.

Conversely, an AppArmor profile permitting reads of `/app/config` does not grant the process every special syscall. Seccomp and Linux capabilities can still restrict it.

### 13.2. AppArmor and SELinux Do Not Override File Permissions

When `ls -l` shows mode `0600` owned by root, a UID 10001 process cannot read it even if the SELinux label looks “right.” When file mode allows access yet the SELinux label mismatches, access can still be denied.

**Effective permission = intersection of all constraints**, never a single permission bit.

### 13.3. Linux Root in a Container Does Not Equal Full Host Root

Docker can run a UID 0 process inside a container while namespaces, capability bounding set, seccomp, LSMs, and mounts still constrain behavior. Still, running UID 0 unnecessarily increases risk if the app is exploited.

Prefer a **non-root USER**, drop capabilities, and protect host sockets/paths. Conversely, do not treat UID 10001 as safe if the container receives broad bind mounts, devices, or network access.

### 13.4. Privileged Can Break Multiple Defense Layers at Once

`--privileged` has wide impact, expanding capabilities, devices, and relaxing confinement depending on Engine/runtime. Never use it merely to fix:

- Permission denied writing to a bind mount.
- App failing to bind a port or misconfigured network.
- A disallowed syscall.
- An SELinux AVC denial.
- A debugging tool lacking rights.

Instead, identify the **minimal required privilege** and adjust one mechanism under approved policy.

### 13.5. Kernel, Distro, and Docker Versions All Matter

A container image like `alpine:3.21` does not dictate kernel security policy. Kernel and LSM belong primarily to the host/VM. Running the exact same image on two hosts can differ because of:

- AppArmor enabled vs. SELinux enforcing vs. no active LSM.
- Docker daemon/runtime/rootless settings.
- Kernel version, syscall availability, seccomp profile version.
- Host bind mounts and SELinux labels.
- User namespaces and capabilities.
- Organizational policies, auditing, and security agents.

Thus **“works on my laptop” does not prove production policy is right or overly strict**. Test on environments matching production kernel/LSM and configuration.

## 14. Diagnosing a `Permission denied` Error Properly

No single `Permission denied` message proves whether the blocker is seccomp, AppArmor, or SELinux.

~~~mermaid
flowchart TD
    START["App hits EPERM / EACCES"] --> OP{"Which operation failed?"}
    OP -->|"Sensitive syscall"| SC["Check seccomp filter,<br/>capabilities, kernel audit"]
    OP -->|"File / socket / mount"| FS["Check DAC, RO/RW mount,<br/>AppArmor/SELinux labels"]
    SC --> LOG["Audit logs + runtime config"]
    FS --> LOG
    LOG --> AA{"AppArmor DENIED?"}
    AA -->|Yes| AP["Inspect profile + path + permission"]
    AA -->|No| SE{"SELinux AVC denied?"}
    SE -->|Yes| SEL["Inspect source/target labels,<br/>class, permission, policy"]
    SE -->|No| C{"Seccomp event / errno,<br/>capabilities, or DAC?"}
    C -->|Yes| FIX["Adjust smallest needed permission/profile"]
    C -->|Unclear| MORE["Collect more traces/logs with proper rights"]
    AP --> FIX
    SEL --> FIX
    FIX --> TEST["Test functionality + verify<br/>security posture intact"]
~~~

This flowchart is an **initial triage workflow**, not a deterministic algorithm. Auditing may be restricted, disabled, rate-limited, or incomplete.

### 14.1. Symptoms and Investigation Directions

| Symptom | Potentially Involved Mechanism | How to Verify |
| --- | --- | --- |
| `Operation not permitted` on an unusual syscall | seccomp, capabilities, kernel policy | Check syscall, `Seccomp` mode, audit, capability set |
| AppArmor log `apparmor="DENIED"` | AppArmor profile | Inspect profile, path, operation, and `requested_mask` |
| SELinux log `avc: denied` | SELinux TE/MCS | Inspect scontext/tcontext/tclass/perms and actual labels |
| File mode allows access yet container cannot read bind mount | SELinux/AppArmor, RO mount, namespace | Inspect mounts, labels, policy, UID/GID |
| Second container cannot read file mounted with `:Z` | SELinux private relabel/MCS | Check which container relabeled source last, contexts |
| `chmod 777` still fails | MAC policy or read-only mount | Stop widening DAC; inspect audit/mounts |
| `Seccomp: 2` yet process calls a syscall successfully | Profile allows that syscall | Inspect profile/rules and live behavior |
| `Seccomp: 2`, app fails a syscall | Does not prove seccomp caused it | Inspect capabilities, LSM, errno/audit |
| AppArmor profile empty in `docker inspect` | Host/runtime not applying or supporting AppArmor per config | `docker info`, `aa-status` |
| `ProcessLabel` empty | SELinux container labeling unenabled or unsupported | `getenforce`, daemon options, policy |
| `:z`/`:Z` has no effect | No SELinux, unsupported backend/driver | Check host/runtime and mount syntax |
| App runs when privileged yet fails normally | One or more confinement layers relaxed | Gather evidence and narrow rights; **never keep privileged** |
| Non-root container reads sensitive data | Broad bind mount/file permissions or policy | Re-audit mounts, UID/GID, secrets, and access |
| Passes in CI yet denied in production | Different kernel/LSM/default profiles | Compare `docker info`, kernel, distro, profiles |

### 14.2. Read-Only Command Checklist

~~~bash
# 1. Confirm targeting the right Docker daemon
docker context show
docker info --format '{{json .SecurityOptions}}'

# 2. Check container security settings
docker inspect TEN_CONTAINER \
  --format 'AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}'

docker inspect TEN_CONTAINER \
  --format 'SecurityOpt={{json .HostConfig.SecurityOpt}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}'

docker inspect TEN_CONTAINER \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect TEN_CONTAINER \
  --format 'Mounts={{json .Mounts}}'

# 3. Check process/container logs
docker logs --tail 100 TEN_CONTAINER
~~~

Replace `TEN_CONTAINER` with a real name/ID. `docker inspect .Mounts` can expose **host source paths**; protect output in sensitive environments.

In containers with a compatible shell and procfs:

~~~bash
docker exec TEN_CONTAINER \
  sh -c 'grep "^Seccomp:" /proc/self/status; grep "^NoNewPrivs:" /proc/self/status'
~~~

For `scratch`/distroless images lacking a shell, never run `docker exec sh` and assume security is broken. Use app-provided diagnostics, `docker inspect`, host audits, or authorized debug tools.

### 14.3. Fix After Identifying Root Cause

- **Missing file permissions (DAC):** set UID/GID, ACLs, or ownership cleanly for source and service; avoid default `chmod 777`.
- **Read-only mount:** verify whether the app truly needs writes or is writing to the wrong path; add a dedicated writable volume/tmpfs per least privilege.
- **AppArmor denial:** inspect profile/path, adjust a narrow rule, and load policy via admin workflow.
- **SELinux denial:** verify source/target labels and policy; for small bind mounts use valid relabeling, never relabel system directories.
- **Seccomp denial:** check syscall/version and update the app or an **approved** profile.
- **Missing Linux capability:** add only the minimal required capability after review.
- **Host/platform differences:** resolve kernel/runtime compatibility rather than disabling controls to “match dev.”

After every change, re-run **functional tests** and **security regression tests** to verify privileges were not unintentionally widened.

## 15. Designing a Security Baseline for Containerized Web Apps

A strong runtime baseline typically layers multiple controls:

~~~text
Verified image
       |
       v
Non-root user + minimal file permissions
       |
       v
Not privileged, drop unneeded capabilities
       |
       v
Default seccomp + host LSM enforcement
       |
       v
Read-only root filesystem + scoped writable mounts
       |
       v
Network segmentation + publish only needed ports
       |
       v
Runtime secrets + TLS/auth + logging/monitoring
~~~

### 15.1. Start from Actual Application Requirements

For example, an HTTP API only binding TCP port `8080`, reading configs, and writing temp caches:

- Use a non-root UID and an unprivileged port.
- No `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, or `--privileged`.
- Read-only root filesystem; provide `/tmp` via tmpfs if needed.
- Mount volumes/config files read-only when writes are unnecessary.
- Keep default seccomp and host LSM profiles where supported.
- Publish only required ingress; backends communicate via internal DNS/networks.
- Never `COPY` secrets into images or print them to logs.

**This is a design direction, not a promise every framework runs under `--cap-drop=ALL`.** Apps using JITs, tracing, native extensions, internal sandboxes, or special filesystem layouts may need narrower custom rules. Measure on production-equivalent environments.

### 15.2. Do Not Equate Runtime Security with Image Supply-Chain Security

Seccomp/AppArmor/SELinux govern **runtime behavior**; they do not prove an image contains no malware, dependency bugs, leaked secrets, or untrusted registry artifacts.

Pipelines also require:

- Proper Dockerfile/BuildKit build secrets.
- Image digest pinning for reproducibility.
- Vulnerability scanning, SBOMs, and provenance/signatures per policy.
- Registry push/pull access controls.
- Avoiding root/privileged builds unless required.
- Patching kernels, container runtimes, and default policies.
- Runtime logging/auditing, alerting, and incident response.

### 15.3. Resources, Healthchecks, and Security Interconnect

An app experiencing CPU throttling or OOM can time out and turn unhealthy without any security denial. Conversely, `Permission denied` from SELinux can also fail healthchecks.

**Never attribute every unhealthy state to resource limits, nor every syscall error to seccomp.** Collect logs, health state, resource metrics, and audit events from the same timeframe.

## 16. Decision-Making Scenarios

### 16.1. Web App Cannot Write to a Bind Mount

**Avoid immediately:** disabling SELinux or running `:Z` across all of `/home`.

**Approach:** check `.Mounts`, read-only flags, source UID/GID, and modes. If host SELinux is enforcing, inspect `ls -Z`, process context, and AVC logs. Only after confirming labels are the cause, apply proper relabeling/volume policy on **a small controlled directory** with a label-restoration plan.

### 16.2. A New Library Needs a Denied Syscall

**Avoid immediately:** deploying `seccomp=unconfined` in production.

**Approach:** identify the syscall, platform architecture, and Engine version; inspect default seccomp profiles, kernel changes, capabilities, and LSMs. Prefer updating the app/library to a supported version; if a custom profile is needed, allow only the proven syscall/arguments, review, and regression-test.

### 16.3. AppArmor Blocks Reading a File

**Avoid immediately:** running the container privileged or switching host AppArmor entirely to complain mode.

**Approach:** check profile name, operation/path/mask in audit logs; verify whether the app truly needs the file. If not, fix the app/path/mount. If needed, add the **minimal rule** to a custom profile rather than dropping default confinement.

### 16.4. Two Containers Need to Share Data on an SELinux Host

**Avoid immediately:** mounting the same directory with `:Z` in both containers.

**Approach:** evaluate sharing/read-write needs, DAC, locking, and SELinux labeling. For host bind mounts, `:z` may fit better than private `:Z` in some cases, yet still **relabels the host path** and must match policy. Named volumes or dedicated storage backends are often cleaner architectures.

### 16.5. Debugging Command Denied While Main App Works

**Avoid immediately:** permanently elevating the entire container just to run `strace`/mount/debuggers.

**Approach:** use organization-approved dedicated debugging mechanisms following least privilege with auditing/logging. `CAP_SYS_PTRACE`, `SYS_ADMIN`, seccomp, and LSMs all affect debugging; never turn debugging exceptions into the app's runtime default.

## 17. Self-Check Questions

1. **What does seccomp restrict?** Which system calls and argument patterns a process can invoke.
2. **What type of mechanism is AppArmor?** An LSM enforcing MAC profiles on process behavior, commonly including path-based file access.
3. **What does SELinux base access decisions on?** Security contexts/labels, object classes, permissions, and policies—especially type enforcement.
4. **Do the three replace namespace isolation?** No; they complement it.
5. **What does `Seccomp: 2` in `/proc/self/status` mean?** The process is in seccomp filter mode, without naming the exact JSON profile.
6. **Does `EPERM` prove seccomp blocked it?** No; it can also stem from capabilities, DAC, LSMs, or the kernel.
7. **What does `SCMP_ACT_ERRNO` mean?** The syscall is denied by the filter and returns a configured error.
8. **Does seccomp filter exact file path strings like SELinux/AppArmor?** Not as path/label MAC; its scope is mainly syscalls and arguments.
9. **Is `docker-default` an AppArmor profile for the daemon or containers?** For container processes.
10. **If a Docker host lacks AppArmor support, can you assume `docker-default` still protects it?** No.
11. **How does AppArmor enforce differ from complain?** Enforce blocks violations; complain logs/observes per policy semantics.
12. **What is AppArmor log `apparmor="DENIED"`?** Probable evidence of an AppArmor policy denial.
13. **What components make up an SELinux context?** User, role, type, and level/categories.
14. **What are MCS categories used for?** Separating data isolation between container instances per policy.
15. **If `getenforce` returns Disabled, does `:Z` activate SELinux?** No.
16. **How does `:z` differ from `:Z`?** Shared vs. private relabeling semantics on bind mounts.
17. **Does `:Z` affect SELinux labels on the host source?** Yes; it explicitly requests relabeling host files.
18. **Is using `:Z` on `/home` safe?** No; it risks severely breaking host permissions.
19. **What happens if two containers both use `:Z` on the same host path?** The second container's relabel can strip MCS access from the first.
20. **Does `chmod 777` bypass SELinux/AppArmor?** No.
21. **Does `--read-only` replace seccomp?** No; it governs root filesystem mount write semantics.
22. **Does `--cap-drop=ALL` disable LSMs?** No; it drops Linux capabilities.
23. **Is `no-new-privileges` a seccomp profile?** No; it is a separate complementary protection.
24. **Should `--privileged` be used as a generic Permission denied fix?** No; it relaxes many privileges and boundaries.
25. **Is a container running UID 10001 immune to container escapes?** No; kernel, image, and other privileges still matter.
26. **Can the same image get denied differently on two hosts?** Yes; kernels, LSMs, labels, and policies differ.
27. **Does `docker inspect .HostConfig.SecurityOpt` always list default profiles?** Not necessarily.
28. **If `aa-status` is missing on a host, does that guarantee AppArmor doesn't exist?** No; check kernel/daemon/policies.
29. **When seeing an AVC denial, what must you inspect?** Source/target labels, class, permission, effective policy, and DAC rights.
30. **When seeing a seccomp syscall denial, how should you adjust?** Identify the syscall, check versions/runtime, and open a reviewed narrow rule only if truly needed.
31. **Does Compose `security_opt` automatically create a custom AppArmor profile?** No; the profile must already exist on the host/runtime.
32. **Does seccomp replace protecting secrets inside images?** No.
33. **Does a healthy container mean its security profile is right?** No; healthchecks usually test only partial functionality.
34. **Why must audit logs and Docker inspect be read together?** Inspect shows config; audit reveals which action policy denied.
35. **What is the guiding principle when handling denials?** Keep default protections, pinpoint the blocking layer, and grant only minimal verified privileges.

## 18. References

- [Docker Docs – Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default profile, syscall filtering, custom seccomp.
- [Docker Docs – AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): `docker-default`, customizing profiles, and checking AppArmor.
- [Docker Docs – SELinux security for Docker](https://docs.docker.com/engine/security/selinux/): SELinux container security and daemon/policy.
- [Docker Docs – Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): SELinux relabel `:z`/`:Z`, warnings on changing host labels.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--security-opt`, capabilities, user, read-only rootfs, and tmpfs.
- [Docker Docs – Docker Engine security](https://docs.docker.com/engine/security/): capabilities, namespaces, least privilege, and protection boundaries.
- [Docker Docs – Compose security_opt](https://docs.docker.com/reference/compose-file/services/#security_opt): service-level privilege limits.
- [Docker Docs – Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): bind options and platform limitations.
- [Linux kernel – Seccomp BPF](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html): seccomp filter semantics.
- [Linux kernel – AppArmor](https://docs.kernel.org/admin-guide/LSM/apparmor.html): Linux Security Module and AppArmor.
- [SELinux Project](https://selinuxproject.org/): security contexts, policies, and type enforcement.

**Mental Model to Remember:** **seccomp filters the kernel doorway by syscall**, **AppArmor constrains process behavior by profile—notably path-based rules**, and **SELinux uses process/object labels and MAC policies** for access decisions. Docker can supply default seccomp and `docker-default` AppArmor on supported hosts, or SELinux labeling when daemon/host are configured. **`Permission denied` never immediately names the blocking layer**: verify `docker info`, `docker inspect`, `/proc`, labels, and audit logs. Do not disable seccomp/LSMs, avoid `--privileged`, avoid careless `:Z` relabeling; adjust only the smallest rule and test both functionality and security posture.
