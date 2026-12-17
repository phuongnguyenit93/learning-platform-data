# No-new-privileges and Controlling Privilege Escalation

> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Chapter:** Linux Privileges  
> **Lesson:** No-new-privileges and Controlling Privilege Escalation
>
> **Core Question:** If a containerized application is exploited and an attacker can execute another program, how do we prevent that execution from granting **new privileges** via setuid, setgid, or file capabilities? How far does the `no_new_privs` flag help, and what can it **not** protect?

## 1. Learning Objectives and Role in DevSecOps

In a Linux container, a process's actual permissions are determined by **UID/GID**, **Linux capability** sets, access control policies, namespace configs, mounts, runtime settings, and granted resources. An application started with restricted privileges can still invoke another program. If that program carries a special privilege-granting mechanism, a single `execve()` can alter the privilege context.

**`no_new_privs` (NNP)** is a Linux kernel mechanism preventing a process from gaining additional privileges through `execve()` beyond what it could perform without that `execve()`. It is a highly useful control for **least privilege** and post-exploitation defense; however, it does not strip existing privileges, is not a syscall filter, and does not replace kernel/host isolation.

After this lesson, learners will be able to:

1. Explain what **privilege escalation** means, distinguishing escalation via `execve()` from attack paths that do not rely on `execve()`.
2. Describe the `no_new_privs` state, how the kernel preserves it across `fork()`, `clone()`, and `execve()`, and its **one-way irreversibility** within that execution chain.
3. State NNP's effect on **set-user-ID, set-group-ID, file capabilities**, and certain Linux Security Module (LSM) privilege transitions.
4. Read `NoNewPrivs` in `/proc/<pid>/status` and verify it using Linux, Docker, and Kubernetes tools.
5. Configure **Docker `--security-opt no-new-privileges`** and Kubernetes **`allowPrivilegeEscalation: false`** in context.
6. Distinguish NNP from **non-root**, **dropping capabilities**, **seccomp**, **read-only filesystems**, **user namespaces/rootless**, **RBAC**, and **network policies**.
7. Identify compatibility impacts when legitimate apps depend on setuid helpers, file capabilities, or domain-transition mechanisms.
8. Analyze real scenarios, design defense-in-depth, and record evidence rather than declaring "secure" from a single flag.

Across DEVSECOPS_CONTAINER_SECURITY, NNP is a **runtime-stage control**. Combine it with secure images, vulnerability scanning and SBOMs, registry controls, secret management, Pod/Kubernetes policies, process monitoring, and incident response workflows.

## 2. Before Learning NNP: What Types of Privileges Does a Linux Process Hold?

### 2.1. UID, EUID, GID, and EGID

A Linux process holds several privilege-related identities:

- **Real UID (RUID):** the original user identity of the process in normal circumstances.
- **Effective UID (EUID):** used for most access and privilege checks.
- **Saved set-user-ID:** saves an identity so the process can restore EUID under permitted conditions.
- **Filesystem UID (FSUID):** directly involved in filesystem access checks in certain kernel paths.
- Equivalent identifiers exist for **GID**, including real/effective/saved and filesystem GID.

For example, `id` reports current UID/GID; `Uid` and `Gid` in `/proc/self/status` display all four values in order.

```bash
id
grep -E '^(Uid|Gid|Groups):' /proc/self/status
```

When evaluating containers, **`USER` in a Dockerfile or `runAsUser` in a Pod spec is only part of the picture**. Runtime credentials also depend on the runtime, entrypoint, capabilities, and user namespace mapping.

### 2.2. "Root" and Special Capabilities

Traditionally, UID 0 represents **root**. On modern Linux, many special privileges are separated into **capabilities**, for example:

| Capability | Typical Power | Risk If Over-Granted |
|---|---|---|
| `CAP_SETUID` / `CAP_SETGID` | Change UID/GID identities within permitted bounds | App can switch identities unnecessarily |
| `CAP_DAC_OVERRIDE` | Bypass normal filesystem permission checks | Read/write DAC-protected files |
| `CAP_NET_ADMIN` | Network administration within permitted scope | Modify routes/interfaces or sensitive network settings |
| `CAP_SYS_PTRACE` | Expands process tracing/inspection when other conditions permit | Read/manipulate process state |
| `CAP_SYS_ADMIN` | Very broad group covering many kernel functions | Expands interaction surface with kernel and host |

The kernel also evaluates **user namespaces, permissions, seccomp, LSM**, and exact context. Simply seeing a capability name in a config does not confirm a dangerous action will succeed.

### 2.3. A Process Can Hold Multiple Capability Sets

Linux models capabilities via sets including:

- **Permitted (P):** capabilities the process may place into the effective set per kernel rules.
- **Effective (E):** set actively checked during most privileged checks.
- **Inheritable (I):** participates in permission calculations when executing a new file.
- **Bounding (B):** limits capability acquisition along kernel-defined paths, especially file execution.
- **Ambient (A):** capabilities preserved across `execve()` of non-privileged programs per kernel conditions.

Example status check:

```bash
grep -E '^(CapInh|CapPrm|CapEff|CapBnd|CapAmb):' /proc/self/status
```

These sets matter because **NNP does not automatically zero them all out**. A process already holding capabilities can still use them after NNP is enabled if permissions and other restrictions allow.

## 3. When Can Privileges Change?

### 3.1. `execve()` Is Not `fork()`

- **`fork()`:** creates a child process from the current process, inheriting many attributes.
- **`clone()`:** creates tasks/processes or threads with resources shared per flags; container runtimes also use related mechanisms for namespaces.
- **`execve()`:** replaces the running program inside a process with another program; PID can stay the same while the executable image, stack, mappings, and certain security attributes are recomputed.

Many mechanisms that **grant additional privileges** happen during `execve()`, such as running a setuid file or a file carrying file capabilities.

```mermaid
flowchart TD
    A["Running process: existing UID/capabilities"] --> B["execve() a new binary"]
    B --> C{"Can file/policy alter privileges?"}
    C -->|"Has setuid/setgid/file capabilities"| D["Kernel computes new credentials"]
    C -->|"No"| E["Runs binary with current privileges"]
    D --> F{"no_new_privs = 1?"}
    F -->|"Yes"| G["No additional privileges gained via execve"]
    F -->|"No"| H["Standard privilege-grant rules may apply"]
```

This is a conceptual diagram. Exact results are shaped by user namespaces, mount flags, capabilities, LSM, and kernel rules.

### 3.2. Setuid/Setgid Binaries

An executable on Linux can carry the **set-user-ID** or **set-group-ID bit**. If permitted to operate, running the binary can change the process's EUID/EGID to the file's owner or group.

Illustrative `ls -l` output:

```text
-rwsr-xr-x 1 root root 60000 Jan 01 10:00 /usr/bin/example-helper
```

The `s` in the owner execute slot denotes setuid. This example **does not imply every system has a file of that name**.

When enabled, NNP causes an `execve()` **not to grant extra privileges based on setuid/setgid**. The binary may still execute, though its behavior depends on what permissions its functions need.

### 3.3. File Capabilities

Rather than marking a binary to run as root, administrators can assign file capabilities so a binary receives targeted powers upon execution. This is another privilege-transition point at the `execve()` boundary.

For example, a program may carry a file capability for networking in an appropriate setup. When NNP is enabled on the process, `execve()` cannot grant **new powers** the process lacked beforehand solely from that file capability. Existing process rights or non-escalating transitions must be evaluated under actual capability rules.

Do not overstate this as "NNP deletes all file capabilities from the system" or "no program with file capabilities can run." Files remain intact; **gaining privileges via file execution** is what gets blocked.

### 3.4. LSM and Privilege Transitions on Program Execution

Some Linux Security Modules apply a security domain transition or adjust constraints when a process calls `execve()`. Under NNP rules, transitions that **relax** restrictions along execution paths cannot be used to acquire new privileges. Specific profiles/labels and policies may impose further limits.

**Operational consequence:** apps relying on special domain/privilege transitions may behave differently when NNP is enabled. Test against target AppArmor/SELinux profiles and distributions.

## 4. What Is `no_new_privs`?

### 4.1. Exact Definition

`no_new_privs` is a task state bit in Linux. When enabled, **`execve()` cannot grant privileges the process could not already exercise without that `execve()`**.

Typical examples blocked at this boundary include:

- **Setuid** cannot give the process a new privileged EUID merely by executing the file.
- **Setgid** cannot give the process a new privileged EGID merely by executing the file.
- **File capabilities** cannot be used to grant new capabilities beyond what NNP allows.
- Certain LSM mechanisms cannot loosen constraints across `execve()`.

This is a **guarantee against privilege gain via program execution**, not a filter on all process actions.

### 4.2. Key Properties

| Property | Meaning | Consequence |
|---|---|---|
| **One-way toggle** | Once NNP is enabled on a task, it cannot be turned off in that execution chain | Prevents child programs from disabling protection before running helpers |
| **Inherited on fork/clone** | State is inherited by tasks spawned from an NNP-enabled task | Child processes cannot "escape" NNP by forking |
| **Preserved across execve** | NNP is not cleared when switching executables | Cannot invoke a setuid binary to restore escalation paths |
| **No root needed to enable** | Processes can request NNP for themselves | Applications and launchers can self-apply it |
| **Does not drop existing rights** | UID 0 or pre-existing capabilities do not vanish | Must pair with non-root, capability drops, and policies |
| **Does not stop all attack types** | Kernel bugs, secrets/APIs, mounts, network can still cause impact | Requires defense in depth |

NNP binds to task/thread state and is inherited per kernel rules; in multi-threaded apps, inspect the exact **thread and execution chain**. Do not observe one thread having NNP and assume all sibling threads share the same state.

### 4.3. Does NNP Require New Privileges to Call `prctl()`?

No. A process can use `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)` to **set the restriction flag on itself**. Doing so creates no new capabilities or file permissions. Because the mechanism narrows an escalation path, the kernel allows unprivileged processes to turn it on.

Once enabled, attempting to reset it to 0 or otherwise disable the flag fails via standard kernel interfaces.

### 4.4. Reading NNP Status

In a Linux environment with `/proc`:

```bash
grep '^NoNewPrivs:' /proc/self/status
```

Output typically looks like:

```text
NoNewPrivs:	0
```

or:

```text
NoNewPrivs:	1
```

- `0`: the inspected process does not have NNP enabled.
- `1`: the inspected process has NNP enabled.

**Note:** `/proc/self` represents the process executing the read command, usually `grep` in this example. It does not automatically reflect every process in the Pod. To inspect a specific process, read `/proc/<pid>/status` under proper permissions, and cross-check runtime configuration.

## 5. What Does NNP Prevent, and What Does It Not Prevent?

### 5.1. Impact Assessment Matrix

| Situation | How Does NNP Affect It? | What Else Needs Control? |
|---|---|---|
| Normal user runs setuid-root executable | Gains no new root rights merely from that `execve()` | Helper inventory, filesystem permissions, software patching |
| Binary carries file capabilities | Gains no extra capabilities via `execve()` violating NNP | Capability sets, file provenance, runtime policies |
| Process was already root before NNP | **Does not strip** UID 0 or pre-existing powers | Run non-root, drop capabilities, user namespaces |
| Process held `CAP_SYS_ADMIN` before NNP | NNP does not drop this capability | Drop capabilities, LSM, seccomp, policies |
| Compromised app reads mounted secrets | NNP **does not block** legitimate reads by the process | Secret scoping, filesystem permissions, rotation |
| Workload holds over-privileged Kubernetes API token | NNP does not restrict token verbs/resources | RBAC, ServiceAccounts, admission, API audits |
| Container has writable hostPath | NNP does not unmount or revoke file access | Remove hostPath, read-only, user mapping |
| Workload exfiltrates data over network | NNP does not filter traffic | NetworkPolicy/egress, firewalls, mTLS, monitoring |
| Kernel or runtime has exploitable bug | NNP may narrow some preconditions, **does not guarantee bug immunity** | Patching, seccomp, LSM, extra isolation |
| Spawning too many processes | NNP does not cap process count | Cgroup pids, resource limits, code fixes |

### 5.2. Why Can't NNP Replace `runAsNonRoot`?

Suppose a container starts with UID 0. Enabling NNP does not change that UID to 10001. The process can continue exercising already-granted rights, including file/system operations allowed to its UID or capabilities.

Conversely, running non-root **without NNP** does not stop a process from calling a legitimate setuid helper to raise EUID within allowed contexts.

The two controls answer different questions:

- **Non-root:** with which identity does the process start?
- **NNP:** can executing a new program yield new privileges?

They complement each other.

### 5.3. Why Does NNP Not Replace Seccomp?

NNP focuses on **gaining privileges across `execve()`**. Seccomp governs **which system calls** a process may invoke, per a profile.

A process with NNP can still invoke many syscalls if seccomp/policies allow. A process with seccomp yet without NNP may still face unhandled privilege transitions.

Evaluate both independently: **Is NNP enabled? Which seccomp mode is active? Which profile applies? Which special syscalls remain permitted?**

### 5.4. Why Is NNP Not a Secret Protection Tool?

If a process has permission to read a secret file or environment credentials, NNP does not remove that read permission. An attacker controlling the process can still use secrets within its permission scope.

Therefore, secret managers, mounting only required secrets, restricting file access, keeping secrets out of images or command lines, and rotation/auditing remain separate essential measures.

## 6. Kernel Mechanism and API: `PR_SET_NO_NEW_PRIVS`

### 6.1. The `prctl` Interface

Linux provides these operations:

- `prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)`: enables NNP.
- `prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0)`: reads NNP status of the current task; success returns 0 or 1.

Minimal C example for an **unprivileged lab**:

```c
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

static void show_status(const char *phase) {
    int nnp = prctl(PR_GET_NO_NEW_PRIVS, 0, 0, 0, 0);
    if (nnp == -1) {
        perror("PR_GET_NO_NEW_PRIVS");
        exit(EXIT_FAILURE);
    }
    printf("%s: no_new_privs=%d\n", phase, nnp);
    fflush(stdout);
}

int main(void) {
    show_status("before");

    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == -1) {
        perror("PR_SET_NO_NEW_PRIVS");
        return EXIT_FAILURE;
    }
    show_status("after set");

    pid_t child = fork();
    if (child == -1) {
        perror("fork");
        return EXIT_FAILURE;
    }
    if (child == 0) {
        execl("/bin/sh", "sh", "-c",
              "grep '^NoNewPrivs:' /proc/self/status",
              (char *)NULL);
        perror("execl");
        _exit(127);
    }

    int status = 0;
    if (waitpid(child, &status, 0) == -1) {
        perror("waitpid");
        return EXIT_FAILURE;
    }
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        fprintf(stderr, "child failed\n");
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
```

Compilation suggestion **on a Linux lab machine with gcc and procfs**:

```bash
gcc -Wall -Wextra -O2 -o nnp-demo nnp-demo.c
./nnp-demo
```

Reference output:

```text
before: no_new_privs=0
after set: no_new_privs=1
NoNewPrivs:	1
```

If a launcher enabled NNP before starting the program, `before` may already be `1`. That aligns with inheritance. The program spawns a child via `fork()`, the child executes shell/grep via `execve()` indirectly, and **still observes `NoNewPrivs: 1`**.

**Test limitations:** it proves the flag exists, gets enabled, and is inherited. It **does not prove** all system privileges are stripped and does not test an actual setuid path.

### 6.2. Why Is NNP a One-Way Attribute?

Its security purpose would break if a process carrying the flag could:

1. Enable NNP to pass a policy check requiring NNP.
2. Disable NNP.
3. Execute a setuid helper or file-capability binary to gain new privileges.

The kernel forbids this standard toggle-off sequence. When using NNP as a precondition for sandbox policies, the one-way guarantee closes launcher design loopholes.

### 6.3. Caution in Multi-Threaded Applications

In multi-threaded processes, never assume "one thread set NNP, so every thread has it." When launching complex programs or spawning children across threads, check:

- Which thread actually calls `prctl()`?
- Which thread calls `fork()`/`clone()`/`execve()`?
- Does the runtime/language framework spawn worker threads before sandboxing is applied?
- Should policy sync across the thread group, or should NNP be set **by the launcher before the app spawns threads**?

In production containers, a cleaner, easier-to-verify option is **enabling NNP via runtime configuration before the app process runs**, rather than expecting every piece of app code to set it manually.

## 7. Relationship to Seccomp: Why Do They Often Appear Together?

### 7.1. What Is Seccomp?

Seccomp (secure computing mode) restricts which system calls a process can invoke. In filter mode, a BPF filter decides how to handle each syscall—such as allowing, returning an error, or blocking/logging depending on config and kernel support.

A syscall allowed by seccomp **can still be denied** by UID/capabilities/LSM. A syscall blocked by seccomp will fail regardless of broad filesystem permissions.

### 7.2. Why Does the Kernel Check NNP When Installing a Seccomp Filter?

Under the Linux seccomp model, to install a filter via an unprivileged mechanism, a task typically must have **NNP enabled**; otherwise it needs `CAP_SYS_ADMIN` in the relevant user namespace.

The security rationale: prevent an unprivileged process from installing a seccomp filter in a way that alters the behavior of a subsequently executed setuid program, creating unsafe outcomes. NNP guarantees subsequent child programs cannot gain new privileges via exec.

This does not mean NNP **installs seccomp automatically**:

```text
NNP = 1                     → blocks privilege escalation via execve
Seccomp filter = active     → filters syscalls per profile
```

Depending on the runtime, NNP can be enabled without a seccomp filter; conversely, seccomp can be installed by a suitably privileged process without relying on NNP.

### 7.3. In Docker and Kubernetes

Docker can apply the engine's default seccomp profile while NNP is controlled via `no-new-privileges`. Kubernetes configures seccomp at Pod/container level and controls NNP indirectly via `allowPrivilegeEscalation` on Linux.

Do not infer solely from one manifest field:

- `allowPrivilegeEscalation: false` does not tell you which seccomp profile applies.
- `seccompProfile: RuntimeDefault` does not prove `NoNewPrivs` equals `1`.
- Runtime reporting "seccomp enabled" says nothing about secret read access or RBAC.

Verify **both states** in `/proc/self/status` and record the runtime profile configuration.

## 8. NNP and Other Control Layers

### 8.1. Responsibility Matrix

| Mechanism | Question It Solves | Example |
|---|---|---|
| **NNP** | Can **new privileges be gained via execve**? | `allowPrivilegeEscalation: false` |
| **Non-root** | Under which UID/GID does the process start? | `runAsUser: 10001` |
| **Capability drop** | Which kernel capabilities may the process retain? | `drop: ["ALL"]` |
| **Seccomp** | Which syscalls are allowed? | `RuntimeDefault` |
| **AppArmor/SELinux** | Which resources/actions are allowed under MAC? | Host security profile |
| **User namespace** | How do container UID/GIDs map to the host? | Userns-remap/rootless |
| **Read-only rootfs** | Is the root filesystem writable? | `readOnlyRootFilesystem: true` |
| **Cgroups/resource limits** | How much CPU/RAM/PIDs may processes consume? | `--pids-limit 64` |
| **NetworkPolicy** | Where can the workload communicate? | Ingress/egress rules |
| **ServiceAccount/RBAC** | What Kubernetes API permissions does the workload identity hold? | Namespace-scoped Role |
| **Image provenance/scan** | What is the artifact's origin and contents? | Digest, SBOM, CVE scan, signature |
| **Runtime monitoring** | Is behavior deviating from baseline? | Process/network/syscall telemetry |

### 8.2. NNP and User Namespaces/Rootless

User namespaces change UID/GID mappings and scope of certain capabilities. Rootless engines reduce daemon/process privileges relative to the host. NNP specifically limits **privilege transitions via execve**.

None of these three creates a **separate guest kernel**. Low-trust workloads may require stronger VM/sandbox isolation depending on the threat model.

### 8.3. Never Read "NNP = Privilege Escalation Is Impossible"

NNP establishes a guarantee for the **`execve` path**. If a process **already holds privileges** to perform an action, NNP does not revoke them. Other failure vectors such as:

- misusing already-granted credentials or tokens;
- kernel or runtime vulnerabilities;
- overly privileged host mounts/sockets;
- application or Kubernetes API authorization flaws;
- privileged actions performed with existing process rights;

...can still cause severe impact. In threat modeling, phrase it as: **"NNP eliminates certain paths to gain new privileges via execve"** rather than **"NNP stops all privilege escalation."**

## 9. Configuring NNP in Docker

### 9.1. The `--security-opt` Flag

With Docker Engine on Linux supporting this feature:

```bash
docker run --rm \
  --security-opt no-new-privileges:true \
  busybox:1.36 sh -c "grep '^NoNewPrivs:' /proc/self/status"
```

Expected output in supported environments:

```text
NoNewPrivs:	1
```

Some documentation also writes `--security-opt no-new-privileges`. For automation, standardize syntax per engine version and verify actual status.

### 9.2. Creating a Lower-Privilege Container

```bash
docker run --rm \
  --name nnp-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

Each flag addresses **a different concern**:

- `--user`: reduces default identity.
- `--cap-drop ALL`: reduces runtime-granted capability sets.
- `--security-opt no-new-privileges:true`: blocks privilege gain via execve.
- `--read-only`: restricts writes to the root filesystem.
- `--network none`: removes normal network interfaces beyond loopback in the lab.
- `--pids-limit` and `--memory`: cap specific resources.

**Never promise** such a container "cannot escape." The kernel remains shared; images, runtime, mounts, tokens, and host configs still require management.

### 9.3. Can a Dockerfile Set NNP?

Do not treat the Dockerfile as the final determinant of NNP. A Dockerfile can set **`USER`**, define entrypoints, and organize the filesystem, whereas NNP is an attribute applied to the **process when the runtime launches it**.

Therefore:

1. Dockerfiles should use an unprivileged user and minimal packages/secrets.
2. Deployments/Docker run/Compose/orchestrators must apply runtime security settings.
3. CI should check deployment manifests in addition to scanning images.

NNP **is not inside an SBOM** in terms of listing dependencies, and scanning an image cannot tell whether a running Pod actually enabled NNP.

### 9.4. Inspecting Docker Configuration

To inspect a running container, use:

```bash
docker inspect <container-name-or-id> \
  --format '{{json .HostConfig.SecurityOpt}}'

docker inspect <container-name-or-id> \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'
```

Replace placeholders with actual names/IDs. `HostConfig.SecurityOpt` reflects engine configuration; **status inside `/proc`** provides further evidence that NNP is applied to the observed process.

Note for Docker Desktop/WSL2: kernel/process status belongs to the Linux environment where the Docker engine runs, not Windows host processes.

## 10. Kubernetes: `allowPrivilegeEscalation: false`

### 10.1. Where Is the Field Located?

For Linux workloads, Kubernetes provides **`allowPrivilegeEscalation`** inside **container-level `securityContext`**. Setting `false` controls the **`no_new_privs`** mechanism to restrict privilege gain via file execution.

Pod example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nnp-demo
  namespace: lab
  labels:
    app: nnp-demo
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
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          id
          grep -E '^(NoNewPrivs|CapEff|Seccomp):' /proc/self/status
          sleep 300
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Meaning:** there are two `securityContext` blocks in different places:

- `spec.securityContext`: Pod-level shared settings, e.g., UID/GID and seccomp.
- `spec.containers[].securityContext`: **container-level** settings; in this example, `allowPrivilegeEscalation: false` sits here.

In multi-container Pods, **inspect every container and init container**; never assume a field on container A applies to container B.

### 10.2. Important Exceptions

Kubernetes documents `allowPrivilegeEscalation` as **always true** whenever a container:

- runs **privileged**;
- holds `CAP_SYS_ADMIN`.

Reviews must catch contradictory configurations, such as setting `allowPrivilegeEscalation: false` alongside `privileged: true`. Never assume writing `false` in YAML magically overrides real granted privileges.

This field applies primarily to **Linux containers**. Do not apply it mechanically to Windows containers or runtimes with different privilege models.

### 10.3. What If It Is Omitted?

Do not assume "omitting `allowPrivilegeEscalation` means it is blocked." In the Kubernetes API, the field can be unset/defaulted, and effective values depend on the runtime/admission and related flags.

Best practice for ordinary Linux applications: **explicitly declare `allowPrivilegeEscalation: false`**, check admission, and verify `NoNewPrivs: 1` in the actual running process.

### 10.4. Pod Security Standards

Kubernetes **Pod Security Standards (PSS)** define tiers such as **Privileged, Baseline, Restricted**. The **Restricted** tier enforces requirements limiting privilege escalation for Linux containers alongside seccomp, capabilities, and non-root per the applicable policy version.

**Do not confuse three concepts:**

1. **Standard policy (PSS):** reference criteria.
2. **Pod Security Admission / admission policy:** enforcement mechanism supporting **enforce, audit, warn**.
3. **Actual process state:** NNP and effective privileges on the node/runtime.

A namespace labeled audit/warn reports violations **without blocking** Pods. Check labels, modes, exemptions, policy version, and test in a lab cluster before claiming a policy is enforced.

## 11. NNP in Other Environments: Systemd, Launchers, and CI

### 11.1. Systemd `NoNewPrivileges=yes`

For systemd-managed services on Linux, a unit can declare:

```ini
[Service]
User=app
NoNewPrivileges=yes
```

This is a **partial service unit snippet**, not a complete deployment unit file. Systemd configures the appropriate state so the service and child processes gain no additional privileges across exec per NNP semantics.

Understand:

- `User=app` sets the service identity.
- `NoNewPrivileges=yes` controls privilege transitions across exec.
- Systemd also offers controls like `CapabilityBoundingSet=`, `AmbientCapabilities=`, `ProtectSystem=`, `PrivateTmp=`, `RestrictAddressFamilies=`, and `SystemCallFilter=`.

These fields serve different goals. Never edit production units during lab exercises; use this only to recognize analogous controls outside containers.

### 11.2. Launchers and Build/CI Workflows

Certain CI runners or jobs executing third-party scripts require sandboxing. NNP can narrow exploitation of privileged helpers; however, jobs may still hold:

- image push credentials or registry tokens;
- access to Docker/container runtime sockets;
- volumes holding source code/secrets;
- network egress to internal systems.

Thus NNP **is insufficient** to make multi-tenant runners safe against untrusted input. Isolate runners/nodes, minimize API permissions, protect secrets, and consider stronger isolation.

### 11.3. Separating Build Privileges from Runtime Privileges

A Dockerfile may need root to install packages **during the build stage**. That does not require the runtime app process to run as root or allow privilege escalation.

Separate two stages:

- **Build:** run artifact-building tools in a controlled CI environment, verifying sources/dependencies and build secrets.
- **Runtime:** run the built image with the required user/capabilities/NNP/LSM/namespaces/policies.

Multi-stage builds keep build tools out of runtime images; NNP closes a runtime process escalation vector. The two complement rather than replace each other.

## 12. Security Scenarios: Privilege Escalation via Special Programs

### 12.1. Scenario A — Web Process Suffers RCE with a Setuid Helper in Image

**Hypothetical context:**

- `orders-api` runs as UID 10001 and needs no root.
- The image contains a setuid executable able to grant higher privileges when run under right conditions.
- An attacker executes commands with `orders-api` process permissions via an app bug.

**If NNP is off:** setuid may offer an EUID transition path on `execve()`, depending on mount flags, kernel rights, and the program.

**If NNP is on:** `execve()` gains no extra privileges from setuid. However, the attacker **can still** use existing app privileges to read allowed data or invoke APIs/egress.

**Coordinated choke points:** patch RCE, strip unneeded helpers from images, non-root, drop capabilities, NNP, seccomp/LSM, minimal secrets, egress controls, and runtime visibility.

### 12.2. Scenario B — Container Runs as Root Yet Enables NNP

**Context:** an app deploys as default UID 0 with `allowPrivilegeEscalation: false`.

Accurate conclusion: **NNP may be active, yet the app already holds elevated privileges**. NNP does not downgrade UID 0 to non-root or revoke existing capabilities.

**Remediation:** switch to an unprivileged user where viable, manage writable directory ownership, drop capabilities, avoid privileged and broad mounts, and keep NNP as an extra layer.

### 12.3. Scenario C — Sidecar Needs a Helper Program with File Capabilities

**Context:** a legitimate monitoring sidecar relies on a helper requiring a capability when run. Enabling NNP prevents the helper from receiving the capability as previously expected.

**What not to do:** disable all hardening or switch the Pod to privileged immediately.

**Proper workflow:**

1. Identify the helper's function and required capability.
2. Read logs/exit status to prove the exact cause.
3. Seek privilege-free alternatives, lower-privilege APIs, or managed node agents.
4. If mandatory, design least privilege, isolate the workload, document a policy exception, assign an owner, and monitor.
5. Verify in a lab environment before adjusting production.

**Lesson:** failure under NNP can signal that **the app architecture relies on privilege transitions**; re-evaluate actual needs.

### 12.4. Scenario D — Attacker Uses ServiceAccount Token Instead of Setuid Helper

NNP may be configured properly, yet the Pod mounts a token allowed to read Secrets or create resources. Upon app compromise, the attacker calls the Kubernetes API using the token; this action **never needs an EUID transition via execve**.

Proper defenses are least-privilege RBAC, ServiceAccount token governance, `automountServiceAccountToken: false` when unneeded, admission, egress controls, and Kubernetes audit logs.

This is why threat modeling must state precisely **"escalation at which layer?"**: Linux process rights, host runtime rights, and Kubernetes API rights can be three separate systems.

### 12.5. Scenario E — Suspected Kernel/Runtime Vulnerability

If a CVE exists in the node kernel or container runtime, NNP can reduce certain post-exploitation preconditions if the exploit relies on exec gaining new privileges. Yet a kernel/runtime bug may follow an entirely different mechanism.

Verify:

- Exact kernel and runtime versions/patches/backports on **actual nodes**.
- Relevant syscall permissions, capabilities, seccomp, namespaces, and mounts.
- How an attacker obtains an initial foothold.
- Proven impact, logs, and exploitability conditions.

Never write "NNP blocked CVE X" without technical evidence covering CVE X and the deployed configuration.

## 13. Operational and Compatibility Risks Requiring Testing

### 13.1. Programs Likely to Be Affected

Types of programs typically requiring scrutiny:

| Program Type | Why Affected? | Testing Recommendation |
|---|---|---|
| Setuid/setgid helpers | Expect new EUID/EGID on exec | Run legitimate workflows in lab with NNP and watch for failures |
| File-capability binaries | Expect extra capabilities on exec | Check dependencies and file capabilities; evaluate required rights |
| Security-domain launchers | Expect LSM transitions relaxing restrictions | Inspect audit/AppArmor/SELinux logs |
| User/privilege admin tools | Built specifically for privileged tasks | Keep out of runtime apps; avoid inside business containers |
| Legacy apps calling helpers | Rely on hidden helper privileges | Refactor architecture or grant exact required capability if justified |

For instance, never cite a failing `sudo` command inside a container as proof Docker or Kubernetes is broken. With NNP enabled, failing to gain new privileges through protected mechanisms is the **intended** behavior.

### 13.2. Factors Causing Diagnostic Confusion

- Container runs as UID root with NNP `1`: **not a contradiction**; NNP does not lower UIDs.
- Non-root process has `NoNewPrivs: 0`: low initial privileges **do not prove** NNP is enabled.
- Seccomp is in filter mode: **does not imply** NNP = 1.
- A child process after `execve()` still has NNP `1`: this is **expected inheritance**.
- Reading `/proc/self/status` from another shell: that shows **the command process's state**, not every task in the container.
- Docker Desktop shows different PID/kernel than Windows host: the Linux engine runs inside a VM/WSL.
- Pod manifest sets `allowPrivilegeEscalation: false` alongside privileged or `CAP_SYS_ADMIN`: examine exceptions and effective privileges, not a single field.
- Process held capabilities before enabling NNP: NNP **does not automatically drop** them.

### 13.3. Rollout Order Minimizing Disruption Risk

1. Inventory applications, helper binaries, file capabilities, and currently granted runtime privileges.
2. Identify genuine needs for elevated privileges when spawning child programs.
3. Stand up a staging environment matching production kernel/runtime/LSM/images.
4. Enable non-root and minimal capabilities, configure NNP and suitable seccomp.
5. Run smoke tests, integration tests, and observe audit logs/permission errors.
6. Roll out incrementally, monitoring behavior, readiness, latency, and rollback readiness.
7. Verify actual NNP and process privileges post-deploy; document exceptions if any.

NNP is a **runtime condition**: include it in deployment/policy checklists rather than relying on manual instructions.

## 14. Practice Lab 1 — Observing NNP in Docker

### 14.1. Conditions and Safety Limits

Requires Linux/WSL2/Docker Desktop with a Linux container engine. Uses the public BusyBox image on a **lab machine**; no special host root needed, never pass `--privileged`, and never attach host sockets or secrets.

Check environment:

```bash
docker version
docker info
```

If Docker cannot connect to the daemon, resolve via authorized permissions and Docker context config; **never make the socket world-writable**.

### 14.2. Observing Default Configuration

```bash
docker run --rm busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

Actual results depend on Docker Engine, runtime, and environment policies. You may see `NoNewPrivs: 0` in some defaults; **do not assume 0 is mandatory** because a launcher or policy may already enable NNP.

Record:

- UID/GID.
- `NoNewPrivs`.
- `CapEff`.
- `Seccomp`.

### 14.3. Running with NNP Explicitly Enabled

```bash
docker run --rm \
  --user 10001:10001 \
  --security-opt no-new-privileges:true \
  --cap-drop ALL \
  busybox:1.36 \
  sh -c 'id; grep -E "^(NoNewPrivs|CapEff|Seccomp):" /proc/self/status'
```

**Expected:** `NoNewPrivs: 1`. `CapEff` usually equals 0 under this config. Seccomp may be in filter mode per engine defaults; do not substitute that value for inspecting NNP.

### 14.4. Reasoning Questions

1. For the same UID 10001 process, which risk path does changing `NoNewPrivs` from 0 to 1 reduce?
2. Why is `--cap-drop ALL` a different layer from NNP?
3. If the process holds a high-privilege API token, does NNP invalidate that token?
4. If `CapEff` is already 0, is NNP still needed? Answer with respect to gaining **new privileges via exec**.

**Passing criteria:** capture real output from both commands, accurately explain the mechanisms and limits of observed results.

## 15. Practice Lab 2 — Proving NNP Inheritance Across Fork and Exec

Use the C program from Section 6.1 on a Linux lab machine. This exercise **does not require creating setuid files, changing root permissions, or attempting exploits**.

### 15.1. Steps

1. Save the C code as `nnp-demo.c` in your personal lab directory.
2. Compile with `gcc -Wall -Wextra -O2 -o nnp-demo nnp-demo.c`.
3. Run `./nnp-demo`.
4. Compare `before`, `after set`, and the line read by the child process.
5. If the launcher already enabled NNP, record `before=1` and explain why no 0 → 1 transition occurred.

### 15.2. Expected Takeaways

- A process can **enable** NNP.
- After enabling, the process continues operating normally.
- Child processes after `fork()` and new programs after `execve()` **do not automatically lose** NNP.
- No step grants/drops capabilities or modifies lab machine file permissions.

### 15.3. Extension Question

Why must the kernel preserve NNP across `execve()`? Describe the issue that would arise if a process could turn off NNP right before running a setuid executable.

## 16. Practice Lab 3 — Verifying Kubernetes Configuration

### 16.1. Preparation

Requires a Kubernetes **lab cluster** and an authorized `lab` namespace. Save the `nnp-demo` manifest from Section 10.1 as `nnp-demo.yaml` in your lab workspace.

```bash
kubectl apply -f nnp-demo.yaml
kubectl get pod nnp-demo -n lab -o wide
kubectl describe pod nnp-demo -n lab
```

If admission rejects it, record the error and reason; never disable enforcement or switch the Pod to privileged to force the example to run.

### 16.2. Inspecting the Admitted Configuration

```bash
kubectl get pod nnp-demo -n lab \
  -o jsonpath='{.spec.containers[0].securityContext.allowPrivilegeEscalation}'

kubectl get pod nnp-demo -n lab -o yaml
```

The first command should return `false`. The second inspects the full container security context, service account, image, and seccomp info.

### 16.3. Cross-Checking Runtime

The manifest sets `command` to print `NoNewPrivs`, `CapEff`, and `Seccomp` right at container startup, so inspect:

```bash
kubectl logs nnp-demo -n lab -c app
```

**Expected:** `NoNewPrivs: 1` when the runtime applies the setting to the Linux process, with `CapEff` zeroed by drop ALL. Logs alone do not prove zero other risks remain; combine Pod spec, image digest, node/runtime, and policies.

If the container fails to start, inspect Pod events, admission, image pull, and resource errors. Do not assume NNP caused the failure without checking.

### 16.4. Cleanup

```bash
kubectl delete pod nnp-demo -n lab
```

**Passing criteria:** demonstrate the path **manifest → admission → process status**, and state one limitation of this verification.

## 17. Practice Lab 4 — Reviewing a Conflicting Configuration

The YAML below is **for paper analysis only**, never deploy it:

```yaml
# ANTI-PATTERN: do not apply to cluster
apiVersion: v1
kind: Pod
metadata:
  name: contradictory-example
spec:
  containers:
    - name: app
      image: registry.example.invalid/app:latest
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          add: ["SYS_ADMIN"]
```

### 17.1. Questions

1. Why cannot `allowPrivilegeEscalation: false` serve as practical evidence that the process is unprivileged?
2. Which two settings are weakening Linux boundaries?
3. To protect a business application, what should be changed?
4. Beyond privilege settings, which supply-chain and runtime layers require checking?

### 17.2. Suggested Answers

- `privileged: true` and `CAP_SYS_ADMIN` grant/require very high privileges and fall under Kubernetes exceptions where `allowPrivilegeEscalation` is always treated as true; the sample config contradicts itself.
- For a business app needing no host rights, remove `privileged` and special capabilities, run non-root, drop ALL, set NNP via `allowPrivilegeEscalation: false`, apply RuntimeDefault seccomp, and limit mounts and resources.
- Check image provenance/digest, SBOM/scans, registry permissions, Secrets and ServiceAccount RBAC, network egress, logs, and Pod Security Admission.
- Review **effective boundaries** rather than grepping for `false` in YAML.

### 17.3. Desired Changes Table

| Sample Setting | Risk | Direction for Adjustment |
|---|---|---|
| `privileged: true` | Relaxes many kernel/device restrictions | Remove for apps not needing it; separate exception for system agents |
| `CAP_SYS_ADMIN` | Grants very broad kernel powers | Do not grant; inspect smaller targeted capabilities if strictly required |
| `allowPrivilegeEscalation: false` inside privileged config | Does not prove NNP takes effect | Remove conflicting privilege sources, verify runtime status |
| `latest` tag | Target artifact can change | Control digests, provenance, and update workflows |
| Missing other protection layers | Risks via data, network/APIs, and runtime | Non-root, drop ALL, seccomp, admission, RBAC, egress, telemetry |

## 18. Controlling NNP in Pipelines and Deployment Policies

### 18.1. What CI Can Check

For Linux apps needing no special privileges:

- Do Docker/Helm/Kustomize/Pod YAML configs declare **`allowPrivilegeEscalation: false`** on every relevant container?
- Are `privileged: true`, `CAP_SYS_ADMIN`, or host mounts present?
- Are `runAsNonRoot` and an image-compatible UID set?
- Are `capabilities.drop: ["ALL"]` and a valid seccomp profile present?
- Is there an approved justification if any workload fails policy?
- Do integration/smoke tests run with NNP active at runtime?

Static checks catch **wrong/missing fields**, yet **do not prove kernel state**. Add lab cluster verification and runtime observability.

### 18.2. Links to Build, Registry, and SBOM

Defense lifecycle:

```mermaid
flowchart LR
    SRC["Source and dependencies"] --> BUILD["Build image"]
    BUILD --> SCAN["Scan / SBOM / provenance"]
    SCAN --> REG["Registry and image digest"]
    REG --> ADMIT["Admission policy"]
    ADMIT --> RUN["Container runtime: user, caps, NNP, seccomp"]
    RUN --> DET["Monitoring and incident response"]
    ADMIT -. "Check manifest / policy" .-> RUN
```

- **Image scan/SBOM:** shows components and known vulnerabilities; does not provide post-deploy NNP status of processes.
- **Registry controls:** protect push/pull rights, provenance, and artifact integrity; do not set NNP directly.
- **Admission:** blocks Pods failing securityContext criteria; confirm enforce mode.
- **Runtime:** where NNP and process policies actually apply.
- **Monitoring:** detects runtime reality, anomalous processes/network activity, and config drift.

### 18.3. Policy Exceptions

Certain system agents or legacy apps may require special privileges or exec transitions. Exceptions must document:

1. Technical justification and exact functionality needing privileges.
2. Owner and review deadline.
3. Restricted scope: namespace/node, image, service account, capabilities, mounts.
4. Compensating controls: stronger sandboxing, dedicated node pools, logging/auditing, network restrictions.
5. Test evidence and an exit plan to retire the exception once redesigned.

Never enable `privileged` for all workloads just because one app breaks under NNP.

## 19. Monitoring and Incident Response for Privilege Escalation

### 19.1. Signals to Observe

| Signal | Data Source | What to Verify |
|---|---|---|
| New Pod lacks `allowPrivilegeEscalation: false` | Admission audit, manifest scan | Config change or approved exception? |
| Container switched to privileged | K8s audit, deploy diff, runtime inspect | Who did it, why, did policy allow it? |
| Unexpected UID 0 process | Process/runtime telemetry | Did `runAsUser` or entrypoint change? |
| Setuid/file-cap helper shows unusual activity | Process tree, audits, file metadata | Legitimate action or post-exploitation? |
| Permission errors after enabling NNP | App logs, audit/LSM logs | Which privilege transition did the app depend on? |
| App spawns out-of-baseline shell/child process | Runtime monitoring, process events | Indicator of foothold/RCE? |
| ServiceAccount makes unusual API calls | Kubernetes audit | Which API permissions, token, and resources were used? |
| Sensitive host socket/mount accessed | Node/runtime audit | How far do actual workload rights reach? |

A "permission denied" error **does not prove** an attack; the app may rely on a privileged helper that NNP is blocking as designed.

### 19.2. Investigation Chain

```mermaid
flowchart TD
    A["Process / privilege anomaly alert"] --> B["Identify Pod UID, container ID, node, image digest"]
    B --> C["Cross-check UID, capabilities, NNP, seccomp, mounts"]
    C --> D["Inspect process tree, app logs, audits, network, RBAC"]
    D --> E{"Signs of compromise or misconfiguration?"}
    E -->|"Insufficient"| F["Gather more evidence and compare baseline"]
    E -->|"Yes / strong suspicion"| G["Isolate per runbook and preserve evidence"]
    G --> H["Revoke credentials, fix root cause, redeploy"]
    H --> I["Verify effective NNP/policies and monitor post-recovery"]
```

NNP is **one observation point** in an investigation. If host/node compromise is suspected, escalate procedures to the kernel/runtime and co-located Pods rather than just patching `allowPrivilegeEscalation` and closing the ticket.

### 19.3. Recording Evidence-Based Conclusions

Example report wording:

- **Observation:** "Pod `orders-api` has `allowPrivilegeEscalation: false`; startup logs record `NoNewPrivs: 1`."
- **Limitation:** "Status of all threads and child processes not yet verified; this control does not block ServiceAccount abuse."
- **Action:** "Continue auditing RBAC permissions, host mounts, capabilities, image vulnerabilities, and runtime telemetry."

Saying "the Pod is secure because NNP is on" skips too many conditions and does not fit threat modeling.

## 20. Common Misconceptions

| Misconception | Accurate Interpretation |
|---|---|
| "`no_new_privs` means zero root rights left." | NNP does not change UIDs or revoke existing privileges. |
| "NNP blocks all privilege escalation." | NNP blocks gaining new privileges via `execve()`; other vectors remain. |
| "NNP and seccomp are the same feature." | NNP controls privileges on exec; seccomp filters syscalls. |
| "With NNP, dropping capabilities is unnecessary." | Pre-existing capabilities remain usable; drop to minimum needs. |
| "Non-root enables NNP by default." | Process identity and the NNP flag are two independent states. |
| "With `allowPrivilegeEscalation: false`, a privileged Pod is still safe." | Privileged and `CAP_SYS_ADMIN` are special exceptions breaking privilege reduction. |
| "NNP makes setuid files disappear." | Files remain; gaining extra rights via exec is restricted. |
| "NNP strips all active file capabilities." | NNP does not erase existing process rights. |
| "NNP blocks reading Kubernetes Secrets." | Secret reads depend on filesystem, API permissions, and related policies. |
| "Non-root Dockerfile means runtime security context is unneeded." | Dockerfiles do not replace deployment process/mount/network policies. |
| "Image scans prove NNP is enabled." | Artifact scans do not reflect full runtime security state. |
| "Enabling NNP never breaks applications." | Legitimate setuid/file-cap helpers and LSM domain transitions can be affected. |
| "Seeing `NoNewPrivs: 1` on one process means all processes on the node match." | Must observe the exact process/thread and specific container/runtime. |
| "With NNP enabled, kernel patches can be skipped." | Kernel/runtime CVEs and other attack paths still need remediation. |
| "NNP hides processes from other containers." | Process visibility is governed primarily by PID namespaces, `/proc`, and permissions. |

## 21. Self-Assessment Checklist

Check off each item once you can **explain it and provide supporting verification output**:

- [ ] I distinguish `fork()`, `execve()`, and privilege-gain paths via executables.
- [ ] I understand UID/EUID and capability sets are not synonymous with NNP.
- [ ] I can state the exact goal of `no_new_privs`.
- [ ] I know NNP is inherited across `fork()`, `clone()`, and `execve()`.
- [ ] I know NNP cannot be turned off once enabled through normal means.
- [ ] I can explain NNP's effect on setuid, setgid, and file capabilities.
- [ ] I understand NNP does not revoke existing capabilities or root identity.
- [ ] I distinguish roles of NNP, non-root, capability drops, seccomp, and LSM.
- [ ] I can read `NoNewPrivs`, `CapEff`, and `Seccomp` in `/proc`.
- [ ] I can configure `--security-opt no-new-privileges:true` in a Docker lab.
- [ ] I know where `allowPrivilegeEscalation: false` lives in Kubernetes container securityContext.
- [ ] I recognize privileged/`CAP_SYS_ADMIN` cases requiring special review.
- [ ] I know how to inspect manifests, admission, and runtime rather than trusting YAML alone.
- [ ] I can describe one scenario where a legitimate app fails under NNP.
- [ ] I completed at least two labs, recording commands, outputs, and explanations.
- [ ] I can connect NNP to hardening, secret protection, registries, runtime monitoring, and incident response.

### Short-Answer Review Questions

1. **What does NNP prevent?** It prevents `execve()` from granting new privileges the process could not hold without that exec.
2. **Does NNP change root into a normal user?** No. It does not change UIDs.
3. **Are strong capabilities held by a process revoked by NNP?** Not automatically; manage capabilities separately.
4. **Does NNP filter syscalls?** No. That is the role of seccomp or other policies.
5. **Why does NNP relate to unprivileged seccomp filters?** The kernel usually requires NNP or `CAP_SYS_ADMIN` when a task installs a seccomp filter, preventing unsafe interactions with privilege-granting exec paths.
6. **Can NNP be disabled after being enabled?** Not via standard kernel interfaces for that task and its inherited execution chain.
7. **Where is NNP configured for Linux containers in Kubernetes?** `securityContext.allowPrivilegeEscalation: false` at the container level.
8. **If a Pod has `privileged: true` and `allowPrivilegeEscalation: false`, what do you conclude?** The config has high privileges/contradictory goals; Kubernetes treats privilege escalation as true for privileged or `CAP_SYS_ADMIN`; inspect runtime and policies.
9. **Why doesn't NNP block leaked tokens?** API tokens are pre-existing granted capabilities, not new privileges gained via exec.
10. **Why might an app fail after NNP is enabled?** It may rely on setuid/setgid helpers, file capabilities, or LSM domain transitions.
11. **With NNP active, must images and kernels still be patched?** Yes. NNP is a runtime hardening layer, not a CVE fix.
12. **How do you verify NNP actually applies?** Inspect runtime config and `NoNewPrivs: 1` of the relevant processes, and review exceptions.

## 22. Reference Material

The following primary sources verify kernel semantics and real configurations. Cross-check against your exact Linux, Docker Engine, Kubernetes, and runtime versions:

- [Linux manual — PR_SET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html): enabling NNP and inheritance rules.
- [Linux manual — PR_GET_NO_NEW_PRIVS(2const)](https://man7.org/linux/man-pages/man2/PR_GET_NO_NEW_PRIVS.2const.html): reading NNP state.
- [Linux kernel documentation — No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html): goals, limits, and exec interactions.
- [Linux manual — execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html): program replacement, setuid/file capabilities, and related conditions.
- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): permitted/effective/inheritable/bounding/ambient sets.
- [Linux manual — seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): conditions for installing seccomp filters.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--security-opt` and runtime options.
- [Docker Engine — Security](https://docs.docker.com/engine/security/): privilege model and isolation layers.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `allowPrivilegeEscalation`, capabilities, seccomp, and security fields.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Privileged, Baseline, and Restricted tiers.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): enforce/audit/warn and policy mechanics.
- [systemd.exec — NoNewPrivileges](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#NoNewPrivileges=): corresponding systemd service option.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): lifecycle container defense model.

**Transition point:** `no_new_privs` closes **a class of privilege escalation when a process runs a new program**, yet damage upon container compromise still depends on existing user/capabilities, namespace and kernel boundaries, mounts, secrets, network, Kubernetes RBAC, and runtime. When designing secure workloads, trace **initial privileges → exec privilege transitions → other granted rights → runtime policies → observed evidence → residual risk**.
