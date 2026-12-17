# Linux Capabilities and Privilege Separation

## 1. Why Must Privileges Be Separated in Containers?

On Linux, a process needs privileges to open network ports, access files, send signals, modify network configurations, or manage system resources. The traditional model often contrasts **root** (UID 0, holding extensive powers) with **regular users**. In container environments, viewing "running as root means allowed to do everything" is both inaccurate and dangerous: the kernel also checks **capabilities**, user namespaces, filesystem permissions, seccomp, Linux Security Modules (LSM), and many other restrictions.

**Linux capabilities** break down part of the special privileges historically tied to root into smaller units. Instead of granting full root powers to a service that only needs a single special operation, we can consider granting only the exact required capability, or redesigning the service so it **needs no capabilities at all**.

In the **Linux Privileges** chapter of **DEVSECOPS_CONTAINER_SECURITY**, learners apply the **least privilege** model throughout the chain: build → image distribution → Pod/container configuration → runtime → monitoring and incident response. This is the basis for understanding why non-root images, `capabilities.drop: ["ALL"]`, `allowPrivilegeEscalation: false`, seccomp, and Kubernetes policies must work together.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish UID/GID, root, Linux capabilities, and permissions on resources.
2. Explain the **Permitted, Effective, Inheritable, Bounding, Ambient** capability sets and how they relate to `execve`.
3. Identify high-risk capabilities such as `CAP_SYS_ADMIN`, `CAP_NET_ADMIN`, `CAP_SYS_PTRACE`, and `CAP_DAC_OVERRIDE`, and how to limit their scope.
4. Read capability masks in `/proc/<pid>/status`, and inspect Docker and Kubernetes configurations.
5. Design non-root applications, reduce capabilities, prevent privilege escalation, and govern exceptions.
6. Analyze container compromise scenarios and choose where to cut the privilege escalation chain.

## 2. Three Commonly Confused Concepts: Root, File Permissions, and Capabilities

### 2.1. UID 0 and the Root User

Every Linux process has user/group identifiers, including real UID, effective UID, and other related IDs. Traditionally, **UID 0** is treated as the privileged account. However, modern Linux also checks capabilities, and container runtimes can drop many capabilities even when a process runs as UID 0.

Two questions must be kept separate:

- **What UID does the process have?** Check with `id` or inspect `/proc/<pid>/status`.
- **Which special kernel operations is the process permitted to perform?** Check capability sets, object permissions, user namespaces, LSM, and enforced policies.

In a standard Linux container, UID 0 **does not mean** having every capability on the host. Conversely, a **non-root** process may still be granted certain capabilities via runtime configuration or file capabilities, depending on execution conditions.

### 2.2. Standard File Permissions (DAC)

Discretionary Access Control (DAC) uses UID, GID, owner, and permission bits like `rwx`. For example, a file readable only by root can block a non-root process lacking additional rights. Certain capabilities allow bypassing *parts* of DAC checks:

- `CAP_DAC_OVERRIDE`: bypasses many DAC read, write, and execute permission checks.
- `CAP_DAC_READ_SEARCH`: bypasses read/search checks within this capability's scope, though it does not imply arbitrary write access.

Bypassing DAC does not automatically override SELinux/AppArmor restrictions, read-only mounts, filesystem encryption, or other kernel checks.

### 2.3. Capabilities Are Not "Another Name" for Root

Each capability represents a specific group of privileged operations, such as:

- `CAP_NET_BIND_SERVICE` allows binding ports within the privileged port range per system configuration.
- `CAP_CHOWN` allows changing file owner/group beyond normal limits.
- `CAP_NET_ADMIN` allows various network stack administrative operations within the relevant network namespace.
- `CAP_SYS_TIME` allows adjusting the system clock within kernel checks.

Not every dangerous action is governed by capabilities: secrets leaked via environment variables, overly permissive Kubernetes tokens, a mounted Docker socket, or unauthenticated app endpoints still pose severe risks even when the capability set looks empty.

| Question | Primary Mechanism to Inspect | Example |
|---|---|---|
| "Which user am I?" | UID/GID, user namespace | `id -u` |
| "Can I read this file?" | DAC, ACL, capabilities, LSM, mount | `ls -l`, file owner |
| "Can I bind a privileged port?" | `CAP_NET_BIND_SERVICE` and related sysctl | Ports below configured threshold |
| "Can I create a raw network socket?" | `CAP_NET_RAW`, network namespace, seccomp | Program manipulating raw packets |
| "Can I administer Kubernetes?" | Service account/RBAC/API authentication | Permissions to create Pods/Secrets |
| "Can I use 8 CPUs?" | Cgroups and node resources | CPU quotas, scheduler |

**Do not use Linux permissions to infer Kubernetes API permissions**, and do not assume a service account token is disabled merely because a process runs non-root.

## 3. From "All-Powerful Superuser" to Discrete Capabilities

Linux divides special privileges into many capability bits. Each capability governs a set of operations the kernel may require authorization for. The list and semantics evolve across kernel versions; verify against the actual system.

| Capability | Typical Function | Why Be Cautious in Containers? |
|---|---|---|
| `CAP_CHOWN` | Change file owner UID/GID | Can alter ownership of shared files/volumes if permissions and mounts allow |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC permission checks | Increases unintended data read/write capability |
| `CAP_DAC_READ_SEARCH` | Bypass certain DAC read/search checks | Expands access to read resources |
| `CAP_FOWNER` | Bypass certain checks requiring file ownership | Can modify attributes of unowned files |
| `CAP_SETUID` / `CAP_SETGID` | Change user/group identities per rules | Allows process identity switching; verify user namespace scope |
| `CAP_SETPCAP` | Certain capability set management operations | Can affect permissions for the process and subsequent execs |
| `CAP_SETFCAP` | Set file capabilities | Changes how executables gain privileges on run |
| `CAP_NET_BIND_SERVICE` | Bind privileged Internet ports | Many services can use high ports and do not need this capability |
| `CAP_NET_RAW` | Create raw/packet sockets per kernel scope | Enables packet crafting/sniffing unnecessary for normal apps |
| `CAP_NET_ADMIN` | Configure interfaces, routes, firewalls, and other network admin tasks | Can alter namespace networking; especially risky if sharing host network |
| `CAP_SYS_PTRACE` | Certain operations to inspect/control other processes | Increases risk of reading secrets/data from accessible processes |
| `CAP_MKNOD` | Create special file nodes | Must pair with device policy; can widen device access surface |
| `CAP_IPC_LOCK` | Lock memory within permitted scope | Can affect resources if not capped by policies |
| `CAP_SYS_RESOURCE` | Override or adjust certain resource limits | Weakens quota enforcement for permitted operations |
| `CAP_SYS_ADMIN` | Broad range of system administration operations | Broad scope, hard to audit; avoid granting to ordinary apps |
| `CAP_SYS_MODULE` | Load/unload kernel modules | Extremely dangerous if actually able to affect the host kernel |
| `CAP_SYS_TIME` | Change system time within appropriate scope | Can disrupt system correctness, logs, and protocols |
| `CAP_BPF` / `CAP_PERFMON` | Groups of BPF/performance monitoring ops on supported kernels | Can grant deep observation or influence; inspect kernel and LSM |
| `CAP_CHECKPOINT_RESTORE` | Certain checkpoint/restore operations | Unnecessary for most ordinary applications |

Capabilities such as `CAP_BPF` and `CAP_PERFMON` were split out from functionality previously tied to `CAP_SYS_ADMIN` in modern kernels; `CAP_CHECKPOINT_RESTORE` appeared later. Therefore, **do not hard-code a "universally present" privilege list** for all Linux kernels.

### 3.1. Why Is CAP_SYS_ADMIN Particularly Dangerous?

`CAP_SYS_ADMIN` covers a wide variety of administrative tasks, including operations involving mounts and system management under kernel conditions. It is widely regarded as far too broad to grant casually.

This **does not mean** `CAP_SYS_ADMIN` alone lets every container take over the host. Actual impact still depends on user namespaces, mount namespaces, device rights, seccomp, LSM, and real kernel APIs. However, when combined with `--privileged`, host mounts, or other permissions, risk rises sharply.

Operational rule: whenever an application demands `CAP_SYS_ADMIN`, treat it as a request **requiring architectural review**, seek alternative APIs or mechanisms, isolate privileged tasks from the main service, and establish auditable scope.

### 3.2. Is CAP_NET_BIND_SERVICE Always Needed for Ports 80/443?

Traditionally, binding TCP/UDP ports below 1024 required `CAP_NET_BIND_SERVICE`. On modern Linux, this threshold can be tuned via `net.ipv4.ip_unprivileged_port_start` inside the network namespace. Therefore:

- Check the sysctl and runtime of the specific environment.
- A simpler option is having the app listen on **8080/8443** and letting external ingress/proxies accept **80/443**.
- If binding a privileged port is genuinely required, grant only the needed capability after reviewing user, networking, and runtime policies.

Never attach `CAP_NET_ADMIN` or run `--privileged` just to open a standard HTTP port.

## 4. Five Capability Sets of a Process

You cannot understand Linux capabilities merely by saying "the process has CAP_X." Linux maintains multiple **sets** governing privilege use and inheritance:

| Set | Common Notation | Practical Meaning |
|---|---|---|
| **Permitted** | P, `CapPrm` | Capabilities the process is allowed to move into Effective per kernel rules |
| **Effective** | E, `CapEff` | Capabilities the kernel typically checks when the process invokes a privileged operation |
| **Inheritable** | I, `CapInh` | Capabilities that can participate in inheritance during `execve`, combined with file inheritable bits |
| **Bounding** | B, `CapBnd` | Limits capabilities a program can acquire via file-permitted paths during `execve`; lowers the privilege ceiling |
| **Ambient** | A, `CapAmb` | Capabilities that can be preserved across `execve` of an unprivileged executable under suitable conditions |

Normally `Effective` is a subset of `Permitted`; `Ambient` must reside in both `Permitted` and `Inheritable`. **Bounding is not simply "everything the process currently has"**: it participates in capability calculation for newly executed programs and involves subtleties with file inheritable bits. The safe mindset when hardening is to minimize **both capabilities granted at container creation and paths to acquire further privileges later**.

### 4.1. Example: Reading Capability Masks

On Linux, `/proc/<pid>/status` typically includes lines like:

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
NoNewPrivs: 1
~~~

These example values illustrate a process with zero capability bits in the listed sets; **this is not the default result for every container**. Masks are printed in hexadecimal. To decode capability names, tools from **libcap** can help:

~~~bash
capsh --decode=0x0000000000000000
~~~

`capsh` is not pre-installed in every base image; use it only when already installed on a lab machine or approved observation environment. Never add privileged tools to production images just to read capabilities.

To inspect a specific process:

~~~bash
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/self/status
grep -E '^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):' /proc/1/status
~~~

Note that `/proc/self` refers to the process executing the read, whereas `/proc/1` inside a container is normally PID 1 **within the container's PID namespace**, not host PID 1. To check the application accurately, find its PID and inspect the right process while respecting `/proc` permissions.

### 4.2. How Do Capabilities Change When Executing Another Program?

When `execve` runs a new executable, the kernel recalculates the new process's capability sets based on current sets, file capabilities, privileged file attributes, and flags such as `no_new_privs`. These rules have special details for root, setuid, and user namespaces.

Consider two cases:

1. An ordinary executable with no file capabilities. If the process already holds a valid ambient capability, that capability can remain present in appropriate sets after exec.
2. An executable with privileged attributes (such as setuid or file capabilities). The ambient set is cleared under execution rules for privileged files; new privileges remain bounded by the bounding set and `no_new_privs`.

Do not predict post-`execve` capabilities solely from the UID or Dockerfile contents. Check the **effective capabilities of the running process**, runtime policies, and executable attributes.

## 5. File Capabilities, Setuid, and no_new_privs

### 5.1. File Capabilities

Linux supports the `security.capability` extended attribute attached to executables. `setcap` and `getcap` from libcap can manage/read this metadata:

~~~bash
# Administrative syntax illustration on an executable you own in a lab:
sudo setcap cap_net_bind_service=+ep /opt/lab/server
getcap /opt/lab/server
~~~

Conceptually, the executable is marked so it can gain `CAP_NET_BIND_SERVICE` upon execution if kernel rules allow. This is **not** an instruction to alter production systems or pre-existing host binaries. Only run `setcap` in a dedicated lab on a valid target file with authorized administrative privileges.

File capabilities also depend on:

- Filesystem support for extended attributes and preservation of metadata during build/copy.
- User namespaces, file ownership, file capability format, and kernel/runtime.
- Bounding set, `no_new_privs`, mount flags (e.g., `nosuid`), and other controls.
- How the container runtime initializes capability sets.

If Docker/Kubernetes has **dropped all capabilities**, setting a file capability on an executable does not necessarily allow the process to regain a capability already removed from the bounding set. Test on the actual runtime instead of treating `setcap` as a way to "bypass" all policies.

### 5.2. How Does Setuid/Setgid Differ from Capabilities?

An executable with the `setuid` bit can alter the effective UID upon execution under kernel conditions. File capabilities express specific privileges rather than relying purely on switching UID. Both carry risk if applied to vulnerable code.

Preferred approaches:

1. Design the service not to require privileged operations.
2. If needed, isolate a small helper performing only the sensitive task, with a narrow interface and input validation.
3. Constrain the helper via UID/GID, capabilities, filesystem/mounts, seccomp/LSM, and invocation permissions.
4. Monitor and audit usage of the helper.

### 5.3. no_new_privs

The kernel **no_new_privs** flag prevents a process from acquiring additional privileges via `execve` beyond those it already holds under the mechanism's semantics. It blocks privilege-escalation paths through setuid and file capabilities during program execution and is inherited by child processes.

Docker provides the option:

~~~bash
docker run --rm --security-opt no-new-privileges alpine:3.21 sh -c 'grep NoNewPrivs /proc/self/status'
~~~

The output is normally `NoNewPrivs: 1` when enforced. **`no_new_privs` does not remove currently effective privileges**, does not replace dropping capabilities, and does not restrict Kubernetes API access if an overly broad token is already present. It should be paired with minimizing privileges from the start.

## 6. Relationship to User Namespaces and Other Protection Mechanisms

### 6.1. Capabilities Are Always Scoped to a Context

Many capability checks are evaluated **within the relevant user namespace**. A container with its own user namespace can map internal UID 0 to an unprivileged UID on the host. Thus, the same `CAP_SYS_ADMIN` name carries different effective scope inside a user namespace and across dependent resources.

Nevertheless, never conclude that "having a user namespace means it is already safe." Resources still share the kernel; host mounts, device access, runtime vulnerabilities, and permission configurations can create boundary-crossing paths. On each platform, verify the actual user namespace configuration and applied permissions.

### 6.2. Multiple Defense Layers Serve Distinct Roles

| Control | Question It Answers | Does Not Replace |
|---|---|---|
| **Non-root user** | Which identity does the app run under? | Capability sets and kernel policies |
| **Capabilities** | Which special kernel operations are permitted? | Seccomp, LSM, filesystem permissions, RBAC |
| **no_new_privs** | Can privileges increase across `execve`? | Dropping existing rights and controlling tokens |
| **Seccomp** | Which system calls are denied/restricted? | Application data access permissions |
| **AppArmor / SELinux** | How are mandatory access policies enforced? | Cgroups, network policies, patching |
| **Namespaces** | Which resource scope is visible to the process? | Cgroups and least privilege principle |
| **Cgroups** | How are CPU/RAM/PIDs/I/O tracked and capped? | Kernel privilege controls |
| **Read-only root filesystem** | Is the root filesystem writable? | Blocking all network traffic or volume writes |
| **Kubernetes RBAC** | Which APIs can the service account invoke? | Linux permissions and image controls |

An attacker exploiting an app to run commands inside the container can still read data **that the app itself is permitted to read**. Even with zero capabilities, overly broad secret mounts or over-privileged service account tokens remain exploitable assets.

### 6.3. Why Avoid Privileged Mode?

In Docker, `--privileged` generally expands capabilities and device access dramatically while disabling or relaxing several isolation layers. Kubernetes `securityContext.privileged: true` similarly grants very broad rights as supported by the runtime.

If a workload "only works when privileged," pinpoint the exact denied operation; check logs, required capabilities/devices/mounts, and design a separate privileged helper if needed. Do not default to `CAP_SYS_ADMIN` or privileged to solve every permission error.

## 7. Privilege Separation Mindset in Application Architecture

**Privilege separation** means splitting a system into components with different privilege scopes so compromising one component does not automatically grant full system powers.

~~~mermaid
flowchart TD
    I["Internet / untrusted input"] --> A["Web application<br/>non-root, drop ALL"]
    A -->|"Authenticated API + validated data"| H["Narrow-purpose helper<br/>minimum required rights only"]
    H --> R["Resource needing special operation"]
    A --> L["Non-sensitive logs/metrics"]
    P["Policy/admission + runtime"] -.-> A
    P -.-> H
~~~

### 7.1. Four Ways to Eliminate Capability Needs

1. **Change design:** bind port 8080 inside the container instead of port 80; let ingress/gateway serve 80/443.
2. **Use platform services:** replace firewall manipulation inside the app with NetworkPolicy or platform-managed networking.
3. **Separate a helper:** a narrow-interface process performs the genuinely privileged task; the main API stays non-root.
4. **Task/time-scoped authorization:** where supported, use short-lived, object-scoped, audited delegation; avoid holding broad capabilities for a long-lived web service.

### 7.2. Functional Role Separation Table

| Component | Possible Privilege Needs | Preferred Design |
|---|---|---|
| HTTP API | Typically needs no special Linux capabilities | Non-root, port 8080, drop ALL |
| Queue worker | Read queue and write business results | Non-root, resource limits, minimal tokens |
| Process observability tool | May need tracing/BPF rights depending on mode | Platform-managed dedicated agent, each capability reviewed |
| Node network config task | May need `NET_ADMIN` or node permissions | Separate trusted daemon/agent, never bundled into internet-facing app |
| Database migration | Usually needs temporary DB privileges | Dedicated job with scoped credentials, no extra kernel capabilities |
| Image registry admin tool | Needs push/read artifact rights | CI identity and registry policy, not container root |

**Do not infer capabilities from tool names.** Verify exact syscalls/permissions, runtime configuration, and organization sandboxes to prove actual necessity.

## 8. Hardening with Docker: Configuration and Verification

### 8.1. Docker's Default Is Not "Zero Privileges"

Docker Engine in Linux containers mode typically grants a **restricted default set of capabilities** rather than all capabilities. This set can vary across engine versions, runtimes, and policies. Therefore:

- A default root container does not hold all host root powers.
- A container does not automatically start with an empty capability set.
- Inspect the **running process** instead of guessing based on the Docker version in use.

### 8.2. Lab A — Reading Default Container Privileges

Requires a lab machine with Docker Engine running Linux containers. Uses an Alpine image for illustration; never run lab commands in production. Images/software from registries must be evaluated and digest-pinned in official release pipelines.

~~~bash
docker run --rm alpine:3.21 sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

Record:

- `uid` and `gid`.
- `CapPrm`, `CapEff`, `CapBnd`.
- `NoNewPrivs`.

Results vary by engine/runtime/host. `id` reporting root does not mean every capability bit is set to 1.

### 8.3. Lab B — Running Non-Root and Dropping ALL

~~~bash
docker run --rm --name capability-lab --user 10001:10001 --cap-drop ALL --security-opt no-new-privileges --read-only --network none --pids-limit 64 --memory 64m --cpus 0.25 alpine:3.21 sh -c 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status'
~~~

This is a lightweight illustration that opens no ports, requires no host permissions, and only reads process info. Explanation:

| Setting | Purpose |
|---|---|
| `--user 10001:10001` | Run with non-zero UID/GID |
| `--cap-drop ALL` | Drop capabilities from the set granted at container creation |
| `--security-opt no-new-privileges` | Restrict paths to gain additional privileges via exec |
| `--read-only` | Prevent arbitrary writes to the root filesystem |
| `--network none` | Provide no application network connectivity for the lab |
| `--pids-limit`, `--memory`, `--cpus` | Resource limits via cgroups; these are not capabilities |

Expected result for the shell in this example: all ungranted capability masks are 0; `NoNewPrivs: 1`. If results differ, inspect Docker version, runtime policy, and how the command executed. Never add `--privileged` to make a lab run.

### 8.4. Testing Minimal Scope for a Legitimate Need

If a design strictly requires one capability, Docker supports `--cap-add` alongside `--cap-drop`:

~~~bash
# Configuration illustration; does not guarantee every non-root executable gets this Effective cap:
docker run --rm --cap-drop ALL --cap-add NET_BIND_SERVICE --network none alpine:3.21 sh -c 'grep -E "^Cap(Prm|Eff|Bnd):" /proc/self/status'
~~~

When combined with non-root `--user`, whether the capability stays in **Effective** depends on how the runtime spawns processes and exec capability rules. Verify via `/proc/<pid>/status` and test actual application behavior. This example uses `--network none` to avoid unintended network exposure.

### 8.5. Checking Runtime Configuration via Inspect

For a running container (illustrative name `my-app`):

~~~bash
docker inspect my-app --format '{{json .HostConfig.CapAdd}}'
docker inspect my-app --format '{{json .HostConfig.CapDrop}}'
docker inspect my-app --format '{{json .HostConfig.SecurityOpt}}'
docker inspect my-app --format '{{json .HostConfig.Privileged}}'
docker inspect my-app --format '{{json .Config.User}}'
~~~

`inspect` reveals the **requested configuration**; it does not always reflect exact Effective capabilities in every process after multiple execs. Always cross-check config against `/proc/<pid>/status` when investigative evidence is needed.

## 9. Hardening with Kubernetes

### 9.1. Pod and Container SecurityContext

In Kubernetes, `securityContext` fields at Pod and container levels have different scopes. The example below illustrates a Deployment with one container running non-root, disabling privilege escalation, dropping all capabilities, and using default seccomp:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: privilege-demo
  namespace: privilege-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: privilege-demo
  template:
    metadata:
      labels:
        app: privilege-demo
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
          image: alpine:3.21
          command: ["/bin/sh", "-c"]
          args:
            - 'id; grep -E "^(Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs):" /proc/self/status; sleep 300'
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "50m"
              memory: "16Mi"
            limits:
              cpu: "200m"
              memory: "64Mi"
~~~

**Limitations of the example:** `alpine:3.21` is solely for illustration; in real systems, replace it with an approved image referenced by digest, and ensure the app supports read-only filesystems and non-root execution. Namespace `privilege-lab` must exist before applying the Deployment.

### 9.2. Kubernetes Lab Exercise

Save the manifest above as `privilege-demo.yaml` on your lab machine, then run:

~~~bash
kubectl create namespace privilege-lab
kubectl apply -f privilege-demo.yaml
kubectl -n privilege-lab rollout status deployment/privilege-demo
kubectl -n privilege-lab logs deployment/privilege-demo
kubectl -n privilege-lab get pods -l app=privilege-demo -o wide
kubectl -n privilege-lab describe deployment privilege-demo
~~~

Observe logs showing `uid=10001` (or equivalent `id` output), capability masks, and `NoNewPrivs` status. Some environments enforce custom cluster policies, networking, or quotas, so the Pod may be rejected if the namespace disallows the image or specific security context.

Verify the PodSpec:

~~~bash
kubectl -n privilege-lab get deployment privilege-demo -o yaml
~~~

When finished, delete the objects and namespace **only if the namespace was created specifically for this lab**:

~~~bash
kubectl delete -f privilege-demo.yaml
kubectl delete namespace privilege-lab
~~~

Never delete a namespace shared with other workloads.

### 9.3. When Adding One Capability Is Truly Necessary

Kubernetes uses capability names **without the `CAP_` prefix** in `add`/`drop`:

~~~yaml
securityContext:
  allowPrivilegeEscalation: false
  capabilities:
    drop: ["ALL"]
    add: ["NET_BIND_SERVICE"]
~~~

This exemplifies a **small exception** when a workload truly must bind a privileged port in an environment requiring this capability. Each exception needs justification, an approver, and a removal plan when possible. Consider using high ports first.

### 9.4. Pod Security Admission and Key Points to Remember

Kubernetes **Pod Security Standards** at the Restricted level set protections for Linux containers, including dropping `ALL` capabilities and permitting only `NET_BIND_SERVICE` to be added under this standard policy. Other conditions cover non-root, seccomp, privilege escalation, and host namespace sharing.

Pod Security Admission must be configured with appropriate namespace labels/modes to enforce `enforce`, `audit`, or `warn` levels. A manifest with a secure `securityContext` is necessary, yet ensuring every team complies requires policy **enforced at admission**, exception checks, and violation monitoring.

**Note:** `allowPrivilegeEscalation: false` on Linux is implemented via `no_new_privs`. For `privileged` containers or those with `CAP_SYS_ADMIN`, Kubernetes treats privilege escalation as permitted regardless of the desired field value; thus privileged mode and overly broad rights must be blocked at admission.

## 10. Threat Modeling: From Application Flaw to Compromise

### 10.1. Hypothetical System

A web service pulled from a registry runs in Kubernetes as non-root and connects to a database. An attacker exploits an input vulnerability to execute code inside the web process.

~~~mermaid
flowchart LR
    E["Application vulnerability"] --> C["Code executes in container"]
    C --> A["Attempts privileged kernel operation"]
    C --> S["Reads secrets/files already accessible to app"]
    C --> K["Uses service-account token if present"]
    A --> P["Kernel: capabilities + seccomp + LSM + namespaces"]
    S --> D["Data exposure risk"]
    K --> R["Kubernetes RBAC / API"]
    P --> T["Permits or denies syscall"]
~~~

Capabilities reduce the kernel operation scope of branch **A**, yet do not automatically stop branches **S** and **K**. Therefore, data, tokens, and network access must be controlled in parallel.

### 10.2. Scenarios and Boundaries

| Scenario | Conditions Favoring Attacker | Potential Consequences | Defensive Measures |
|---|---|---|---|
| Abuse of `CAP_NET_ADMIN` | Workload holds network admin rights in sensitive network namespace | Alters routes/firewalls or performs unintended network operations | Do not grant NET_ADMIN, isolate netns, apply network policies |
| Abuse of `CAP_SYS_PTRACE` | Capability and process-access conditions align | Inspects/extracts data from other processes | Drop SYS_PTRACE, separate PID namespaces, LSM |
| File permission bypass | Broad `CAP_DAC_OVERRIDE` paired with sensitive mounts | Unauthorized file read/write under DAC | Drop capability, minimal mounts, non-root, SELinux/AppArmor |
| Kernel/host administration | `CAP_SYS_ADMIN` or privileged with host mounts | Expands blast radius via allowed admin operations | Remove privileged/SYS_ADMIN, ban sensitive mounts, admission |
| Service account abuse | Over-privileged Kubernetes token | Reads Secrets, creates workloads, moves across namespaces | Least-privilege RBAC, `automountServiceAccountToken: false` when possible |
| Unintended setuid helper execution | Executable has setuid/file cap and environment allows escalation | Process gains higher privileges than intended | `no_new_privs`, remove unneeded helpers, scan images/files |

### 10.3. A Concrete Architectural Decision

Suppose an API needs to listen on port 80. The options carry different risk levels:

1. **Preferred:** API runs non-root on port 8080; ingress/gateway terminates HTTPS/80/443 and forwards to the Pod.
2. **Controlled exception:** if binding a privileged port is strictly needed and required by the kernel, allow only `NET_BIND_SERVICE`; drop all other capabilities.
3. **Needs redesign:** running the whole API as `privileged` or adding `SYS_ADMIN` just because of a port bind error.

A small design change at ingress completely removes the need to grant privileges to Internet-facing application code.

## 11. Detection and Response for Suspected Capability Abuse

### 11.1. Gathering Evidence

For investigation, first preserve:

- Pod UID, namespace, node name, container ID, image digest, Deployment revision.
- Declared SecurityContext and admission outcome, including `capabilities.add/drop` and `allowPrivilegeEscalation`.
- UID/GID, `CapInh/CapPrm/CapEff/CapBnd/CapAmb`, and `NoNewPrivs` of relevant processes.
- Process tree, executable path, `execve` timestamps, app logs, runtime events.
- Sensitive mounts/volumes, host namespace state, cgroup limits, and service account rights.
- Kubernetes API audit logs, image provenance, scan results, and pipeline/registry change history.

In-container observation can be limited by missing tools or `/proc` permissions; use properly deployed telemetry/runtime security agents rather than turning production workloads privileged to "debug quickly."

### 11.2. Tiered Response Actions

1. **Verify:** an `EPERM` error or single syscall alert does not prove compromise; compare against app changes and baselines.
2. **Contain:** if compromise indicators exist, restrict egress, halt rollouts, or isolate the workload per incident response playbooks, keeping user impact in mind.
3. **Preserve evidence:** capture state and logs prior to deleting/restarting where circumstances allow.
4. **Eradicate cause:** patch the app, revoke secrets/tokens, strip unneeded capabilities, fix Dockerfiles/manifests/policies.
5. **Redeploy:** build image from trusted sources, scan, sign/verify per policy, redeploy by approved digest.
6. **Post-incident review:** check whether attackers touched the node, volumes, registry, or Kubernetes API permissions; monitor for recurring anomalies.

If there is reason to believe a container was compromised, merely altering capability sets of a running process does not restore a clean state. Recover from trusted artifacts and rotate affected credentials.

## 12. Common Mistakes When Applying Least Privilege

| Symptom | Hypothesis to Check | Approach |
|---|---|---|
| App binding port 80 gets permission denied | Missing NET_BIND_SERVICE or privileged port threshold | Check sysctl; prefer high port/gateway; minimal capability exception if required |
| Non-root app fails to write logs | File owner/permissions or read-only root filesystem | Write to stdout/stderr; choose writable volume with right permissions |
| Running `capsh` inside image gives "not found" | Minimal image lacks libcap tools | Read `/proc/self/status` or use an approved observation environment |
| `CapEff` still shows bits after only changing `USER` | Runtime still grants capabilities or valid file caps exist | Check real Effective set and `capabilities.drop` |
| Has `cap-add` yet non-root still fails operation | Capability not Effective after exec; blocked by seccomp/LSM or namespace | Inspect `CapPrm/CapEff/CapBnd`, syscall, and policies; do not jump to privileged |
| Docker/Kubernetes blocks system operation | Denied by kernel rights, namespace, LSM, or seccomp | Identify syscall, errno, config, and legitimate requirement |
| `allowPrivilegeEscalation: false` yet Pod fails admission | `privileged`, `SYS_ADMIN`, or other config violates policy | Fix security context; avoid conflicts with Pod Security Restricted |
| Container fails to create new Pods via API | RBAC denies it or service account token missing | Verify business need; never add Linux capabilities to fix RBAC |
| Image scan passed yet runtime was compromised | Unknown vulnerability or config/logic flaw | Combine scanning, admission, runtime monitoring, and incident response |

## 13. Self-Check Questions

**Q1.** A container process runs as UID 0, yet `CapEff` lacks `CAP_NET_ADMIN`. Can the process configure network interfaces by default?

**Hint:** No. The kernel checks the appropriate capability along with namespace and related policies; UID 0 inside a container does not automatically grant all powers.

**Q2.** Why is specifying `USER 10001` in a Dockerfile not equivalent to `--cap-drop ALL`?

**Hint:** UID/GID describes identity; runtime/file capabilities can still provide special privileges under certain conditions. Inspect actual capability sets.

**Q3.** An executable has file capability `cap_net_bind_service=ep`, yet the runtime drops `ALL` and enables `no_new_privs`. Should you expect the executable to regain the capability via `execve`?

**Hint:** No. The bounding set and `no_new_privs` constrain paths to acquire new privileges. Verify against the specific kernel/runtime.

**Q4.** An attacker has zero Linux capabilities, yet the app mounts DB secrets and holds a Kubernetes token allowed to read namespace Secrets. Does risk remain?

**Hint:** Yes. Data read permissions granted to the app and API permissions are boundaries separate from capabilities.

**Q5.** Why is `NET_BIND_SERVICE` an acceptable exception in some Pod Security Restricted policies, whereas `SYS_ADMIN` must be avoided?

**Hint:** `NET_BIND_SERVICE` has a narrow functional scope; `SYS_ADMIN` spans numerous administrative operations. Necessity must still be proven and exceptions scoped.

**Q6.** A monitoring tool needs to inspect the kernel, requesting `CAP_BPF` and `CAP_PERFMON`. Should those privileges be attached directly to all applications?

**Hint:** No. Design a dedicated platform-managed agent, consider kernel/LSM and least privilege, and expose controlled telemetry channels for applications.

**Q7.** If `CapBnd` retains some bits while `CapEff` is empty, can we conclude the process can never use any capability?

**Hint:** Not yet. Bounding is an input constraint for privilege transitions; Permitted/Inheritable/Ambient rules, file capabilities, `no_new_privs`, and executables also matter.

## 14. DevSecOps Adoption Checklist

- [ ] Identify which privileged kernel operations each service actually needs, rather than defaulting to root privileges.
- [ ] Images declare an appropriate non-root `USER` and avoid unneeded setuid/file-capability executables.
- [ ] CI scans images, checks secrets, produces SBOMs and provenance; artifacts are released by digest.
- [ ] Registry restricts push/pull permissions, protects tags, and enforces provenance verification policies.
- [ ] Docker/Kubernetes drop `ALL` capabilities, adding back only genuinely justified exceptions.
- [ ] Do not use `--privileged`, `CAP_SYS_ADMIN`, or sensitive host mounts for ordinary applications.
- [ ] Enable `no-new-privileges` or `allowPrivilegeEscalation: false` where appropriate.
- [ ] Apply seccomp, AppArmor/SELinux, read-only root filesystem, user namespaces, and resource limits.
- [ ] Do not auto-mount service account tokens for workloads not calling the Kubernetes API; enforce minimal RBAC.
- [ ] Enforce Admission/Pod Security Standards with an exception governance process.
- [ ] Maintain telemetry observing UIDs, capability changes, process execs, anomalous syscalls, and sensitive mounts.
- [ ] Maintain an incident response runbook: triage, isolate, revoke credentials, redeploy clean images, inspect nodes and registry.
- [ ] Empirically inspect capability sets of **running processes**, not just Dockerfiles or YAML.

## 15. Reference Documentation

Official sources helpful when configuring kernels/runtimes or updating version-specific policies:

1. Linux man-pages — [capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): definitions of capabilities, sets, and related rules.
2. Linux man-pages — [prctl(2)](https://man7.org/linux/man-pages/man2/prctl.2.html): operations managing process attributes, including `no_new_privs`.
3. Linux man-pages — [user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): privilege scope inside user namespaces.
4. Docker Docs — [Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--cap-add`, `--cap-drop`, and privileged mode.
5. Kubernetes Docs — [Configure a Security Context for a Pod or Container](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, capability add/drop, privilege escalation, and seccomp.
6. Kubernetes Docs — [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted requirements.

## 16. Takeaways

Linux capabilities help split parts of traditional root powers into specialized privileges, yet **least privilege does not mean just "dropping a few capabilities."** When deploying containers, evaluate UID/GID identity, **all five capability sets**, how privileges change across `execve`, file capabilities, `no_new_privs`, user namespaces, seccomp/LSM, mounts, and Kubernetes RBAC simultaneously.

An effective workflow is **design to avoid privileges → run non-root → drop ALL → grant only verified narrow exceptions → verify Effective/Bounding sets at runtime → monitor and respond**. Applied consistently from image, registry, and Pod to node, each control layer bounds the blast radius if an application is exploited.
