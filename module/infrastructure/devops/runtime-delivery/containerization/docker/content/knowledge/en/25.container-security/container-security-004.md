# Dropping Linux Capabilities and Avoiding Over-Privileged Grants

A Java HTTP application inside a container only needs to read its configuration, connect to PostgreSQL, and listen on port 8080. During deployment, the app hits `Operation not permitted`. A teammate suggests rerunning with `--privileged` to “give it all permissions so it stops erroring.” That workaround may make the error disappear, yet it also **expands the container's privileges far beyond what the application requires**, creating additional attack paths if the image or application is compromised.

On Linux, **capabilities** split many privileges once tied to the root account into smaller units, such as changing file ownership (`CAP_CHOWN`), administering networks (`CAP_NET_ADMIN`), using raw sockets (`CAP_NET_RAW`), or broad system administration operations (`CAP_SYS_ADMIN`). Docker can **drop unneeded capabilities** with `--cap-drop` and **grant back only truly required ones** with `--cap-add`. This is the principle of **least privilege**.

This lesson belongs to the **Container Security** chapter of the Docker module covering Docker Engine, images, containers, Dockerfile, BuildKit, Compose, networking, volumes, runtime resource limits, supply-chain security, and operations. The focus is on **understanding Linux kernel-level privileges, dropping Linux capabilities properly, and avoiding overly broad grants**, while explaining why capabilities do not replace a non-root user, seccomp, AppArmor/SELinux, or securing Docker Engine itself.

**After this lesson**, you will be able to read and interpret a process's capability sets, compare defaults against `--cap-drop=ALL`, identify risks of `--privileged` and sensitive capabilities, write `docker run`/Compose hardening configs, verify an application still functions after dropping privileges, and diagnose permission errors **without disabling broad layers of protection**.

## 1. Why Do Containers Need a Least-Privilege Model?

### 1.1. Containers Are Not Virtual Machines with Separate Kernels

For Linux containers, processes inside a container **share the Linux kernel** of the Docker Engine host (directly on Linux or inside Docker Desktop's VM/WSL). Namespaces alter a process's view of PIDs, networking, mounts, and other objects; cgroups regulate resources. Yet the kernel remains the component handling system calls and deciding what a process is permitted to do.

~~~mermaid
flowchart TB
    APP["Web application in container"] --> UID["UID/GID and file permissions"]
    APP --> CAP["Linux capability sets"]
    APP --> FILTER["seccomp syscall filtering"]
    APP --> MAC["AppArmor/SELinux and other policies"]
    UID --> K["Docker Engine's Linux kernel"]
    CAP --> K
    FILTER --> K
    MAC --> K
    K --> NS["Permitted namespaces"]
    K --> RES["Filesystem, network, devices"]
    RES -.-> H["Host/VM and other workloads"]
~~~

Never treat “the container is isolated” as meaning it can safely run with full root privileges. In particular, privileges over **host mounts**, **host networking**, **devices**, and the **Docker daemon socket** can extend blast radius far beyond the application.

### 1.2. Risk Model

Suppose an API has a remote code execution (RCE) vulnerability. If an attacker takes control of the application process:

- With **least privilege**, the attacker can still cause harm within the data scope accessible to the app, while other privileged actions remain constrained.
- With **unnecessary capabilities**, the attacker may gain extra attack paths into the network stack, processes, file permissions, or kernel depending on the capability.
- With **`--privileged`**, device access and multiple security constraints are significantly relaxed; potential consequences are far more severe.
- With the **Docker socket mounted into the container**, the attacker can control the Docker daemon and launch privileged containers within the daemon's reach; this can be **root-equivalent** against the host.

Thus, dropping capabilities reduces **attack surface**, rather than claiming “the container is completely immune.”

### 1.3. Layered Security

| Control | Question It Answers | What It Does **Not** Replace |
|---|---|---|
| UID/GID, `USER` | Who is the process, and what are its DAC file permissions? | Capability sets and seccomp |
| `--cap-drop`/`--cap-add` | Which privileged kernel operations can the process perform? | Kernel isolation, file mount policies |
| Seccomp | Which system calls are allowed or restricted? | UID/file permissions and network rules |
| AppArmor/SELinux | Which resources can the process access under MAC policy? | Cgroup limits or image scanning |
| `no-new-privileges` | Can the process gain new privileges across `execve`? | Dropping already-held capabilities |
| Read-only filesystem/mounts | Which filesystem paths can be modified? | Blocking network access |
| Cgroup CPU/memory/PIDs | How many resources can it consume? | Blocking privileged operations |
| Image signing/scanning | Is the artifact trusted and free of known CVEs? | Runtime defense |
| Firewall/network policy | Which traffic is allowed in/out? | Linux capabilities |

**Least privilege is not a single flag**; it combines identity, capabilities, policies, mounts, networking, and operations.

## 2. What Are Linux Capabilities?

### 2.1. Root on Linux Is Not One Monolithic Privilege

Historically on Linux, UID 0 bypassed numerous checks applied to regular accounts. Linux capabilities break a portion of kernel privileges into named units `CAP_*`, such as:

- `CAP_CHOWN`: change file owner/group within kernel-permitted conditions.
- `CAP_NET_BIND_SERVICE`: bind ports considered privileged under system configuration.
- `CAP_NET_ADMIN`: perform numerous network configuration operations.
- `CAP_NET_RAW`: use raw/packet sockets under appropriate conditions.
- `CAP_SYS_PTRACE`: restricted process inspection/debugging operations per kernel and policy.
- `CAP_SYS_ADMIN`: a wide range of system administration tasks; huge scope, especially sensitive.

A UID 0 process **lacking the required capability** can still have privileged operations denied by the kernel. Conversely, a **non-root** process can receive an appropriate capability through Linux mechanisms (if executable, file capabilities, namespaces, bounding set, and policy all allow it).

**A capability is not permission to access “every resource.”** Many checks still depend on UID/GID, namespaces, LSMs, seccomp, mount flags, or object-level permissions.

### 2.2. Capability Set Concepts

The kernel tracks multiple capability sets per thread/process. Common field names in `/proc/self/status` are:

| Field | Name | General Meaning |
|---|---|---|
| `CapInh` | Inheritable | Capabilities eligible to participate in inheritance across `execve` per kernel rules |
| `CapPrm` | Permitted | Capabilities the process is allowed to hold/raise into effective per kernel rules |
| `CapEff` | Effective | Capability set **currently active for privilege checks** |
| `CapBnd` | Bounding | Ceiling limiting which capabilities can be acquired across eligible `execve` calls |
| `CapAmb` | Ambient | Capabilities preserved across `execve` of unprivileged programs per Linux rules |

~~~mermaid
flowchart LR
    CONF["Docker runtime<br/>CapAdd / CapDrop / user"] --> SETS["Permitted / Effective<br/>Inheritable / Bounding / Ambient"]
    SETS --> CHECK["Kernel permission check<br/>per operation"]
    NS["User/network/mount namespace"] --> CHECK
    LSM["Seccomp + MAC + DAC"] --> CHECK
    CHECK --> OK["Allowed when all conditions pass"]
    CHECK --> DENY["EPERM / EACCES or related error"]
~~~

**Key point:** reading `CapEff` alone does not prove a process **cannot regain privileges after an `execve`**; you also need to consider bounding/ambient sets, file capabilities, setuid, user namespaces, and `no-new-privileges`. Still, in our `--cap-drop=ALL` lab, the initial objective is observing **reduced capability sets** and verifying the app still works.

### 2.3. Each Thread Has Kernel Credentials

Capabilities are tracked by the kernel at the thread credentials level (commonly called “process capabilities” in documentation). Multithreaded apps, fork/exec, and UID changes can alter effective/permitted sets under Linux rules.

Hence output from:

~~~sh
grep '^Cap' /proc/self/status
~~~

shows the capability sets of **the `grep` process inside the shell**, not proof that **every process in the container** shares identical sets. To check the application process, read `/proc/PID/status` for the **exact PID** you are authorized to inspect—for example `/proc/1/status` when the app is PID 1.

### 2.4. Capability Names Are Often Written Two Ways

Docker CLI typically uses short names:

~~~text
CHOWN
NET_BIND_SERVICE
NET_RAW
NET_ADMIN
SYS_ADMIN
~~~

Kernel documentation uses the prefix:

~~~text
CAP_CHOWN
CAP_NET_BIND_SERVICE
CAP_NET_RAW
CAP_NET_ADMIN
CAP_SYS_ADMIN
~~~

Do not confuse **capability names** with Linux groups, Docker Compose profiles, or environment variables. A capability is a kernel privilege defined by kernel semantics.

## 3. How Does Docker Grant Default Capabilities?

### 3.1. Docker Does Not Grant All Root Privileges by Default

On standard Linux Engine configurations, Docker grants a **limited default capability set**, rather than every capability in the kernel. The exact set varies across Docker/container runtime versions, daemon setups, rootless mode, and operating systems.

Commonly seen capabilities in the default set on typical Docker Engine releases:

| Capability | Typical/Historical Need | Needed by Every Web App? |
|---|---|---|
| `CHOWN` | Change file owner/group | Usually not once files/volumes have proper ownership |
| `DAC_OVERRIDE` | Bypass certain DAC file permission checks | Should not be kept if the app has proper file permissions |
| `FOWNER` | Certain operations on files not owned by the process | Usually not |
| `SETUID`, `SETGID` | Switch identity per Linux rules | Not if the app runs under a fixed UID/GID |
| `NET_BIND_SERVICE` | Bind privileged ports per kernel settings | Usually not if the app listens on a high port |
| `NET_RAW` | Raw/packet sockets | Most HTTP apps do not need it |
| `KILL` | Signal other processes under certain conditions | Many apps need no cross-user signaling |
| `SYS_CHROOT` | Change root directory via `chroot` | Most apps do not need it |
| `AUDIT_WRITE`, `SETFCAP`, `FSETID`, `MKNOD` | Certain audit/permission/device tasks | Keep only with documented evidence of need |

This table explains **capabilities commonly found in the default set**, not a guarantee that all of them are granted on every Docker Engine or version.

Many sensitive capabilities such as `SYS_ADMIN` or `NET_ADMIN` **are not added by default** in standard Docker setups. A container “running as root” does not mean it has those capabilities.

### 3.2. Dockerfile `USER` Changes Identity, Not the Entire Capability Policy

Example:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/app.jar"]
~~~

This Dockerfile **illustrates a JAR path** and requires building the actual artifact first. `USER 10001:10001` makes the app run non-root. It lowers risk, **yet does not remove overly broad runtime settings passed via `docker run`/Compose**.

Conversely, `--cap-drop=ALL` while still running as UID 0 **does not turn UID 0 into a normal UID**. Root without capabilities can still read/write objects owned by UID 0 and access mounted resources under remaining rules. Therefore combine **non-root + capability drops** whenever the app needs no special privileges.

### 3.3. Privileges Are Affected by User Namespaces / Rootless Mode

Docker Engine can run as:

- **Rootful daemon:** the daemon holds high privileges on the Linux host; container processes follow user namespace/capability policies per config.
- **User namespace remapping:** internal root UID can map to an unprivileged host UID.
- **Rootless Docker:** the daemon/container runtime operates with lower host privileges, with its own support limits for capabilities, networking, and storage.

`CAP_NET_ADMIN` inside a **scoped network/user namespace** does not automatically confer full host network control. Yet if the container combines `--network host`, sensitive capabilities, host mounts, or wide namespaces, blast radius changes sharply. **Never rely on namespaces as an excuse to grant unnecessary privileges.**

## 4. Capabilities Requiring Special Scrutiny

### 4.1. Sensitive Privilege Group

| Capability | Ability/Meaning | Why Be Cautious |
|---|---|---|
| `CAP_SYS_ADMIN` | Broad administrative operations, including certain mounts/namespaces | Huge attack surface; widely treated as overly broad |
| `CAP_NET_ADMIN` | Configure interfaces/routes/firewalls and network properties | Can modify the network namespace; severe risk if paired with host networking/extra rights |
| `CAP_SYS_PTRACE` | Certain ptrace and process inspection operations | Risk of reading process memory; still subject to namespaces/ptrace_scope/LSM |
| `CAP_SYS_MODULE` | Load/unload kernel modules per kernel conditions | Extremely sensitive; never grant to normal applications |
| `CAP_SYS_RAWIO` | Low-level hardware I/O operations | Unsuitable for normal web/worker services |
| `CAP_DAC_OVERRIDE` | Bypass certain DAC file permission checks | Can widen file read/write scope across mounts |
| `CAP_DAC_READ_SEARCH` | Bypass certain DAC read/traversal checks | Sensitive when the container sees files it does not own |
| `CAP_NET_RAW` | Raw/packet sockets | Usually unneeded by ordinary HTTP/TCP clients |
| `CAP_BPF`, `CAP_PERFMON` | Certain BPF/performance operations per kernel support | Depending on kernel/version, exposes system-wide observation risks |
| `CAP_SYS_TIME` | Adjust system clock within kernel scope | Can affect shared host time; unsuitable for normal apps |
| `CAP_MKNOD` | Create device nodes under permitted conditions | Does not grant access to every device, yet rarely needed |
| `CAP_SETFCAP` | Set file capabilities under appropriate conditions | Unneeded by runtime apps that only read/execute code |

**This is not a list of “equally dangerous” items.** Actual power depends on kernel, seccomp, LSMs, user namespaces, filesystems, device cgroups, and other limits. The table reminds operators to **require proof of need** before adding privileges—especially `SYS_ADMIN`, `NET_ADMIN`, and `SYS_PTRACE`.

### 4.2. `NET_ADMIN` Differs from `NET_BIND_SERVICE`

- `CAP_NET_ADMIN`: administers broad **network** configurations; wide scope.
- `CAP_NET_BIND_SERVICE`: permits binding certain **privileged ports** per kernel policy; narrow scope.

An app simply serving HTTP **does not need `NET_ADMIN`**. A port-binding error is never a reason to grant route, firewall, and network-interface administration rights.

**Special note on ports below 1024:** Linux has the sysctl `net.ipv4.ip_unprivileged_port_start`; many Docker environments set it so unprivileged processes can bind low ports inside their own network namespace. Consequently, **“successfully binding port 80” does not prove the container holds `CAP_NET_BIND_SERVICE`**. Check both the namespace sysctl and actual capabilities rather than treating a successful bind as sole proof.

### 4.3. `NET_RAW` and Misleading `ping` Tests

Some engineers drop `NET_RAW`, run `ping`, see it succeed, and conclude the capability does nothing. On modern Linux, `ping` can use **ICMP datagram ping sockets** via `ping_group_range` without needing raw sockets or `CAP_NET_RAW`.

Conversely, packet capture or raw-socket tools may require `NET_RAW` and other privileges depending on context.

**Never judge capability policy solely by a passing/failing `ping`.** Inspect `/proc/self/status` sets, trace real syscalls, and test required business functionality.

### 4.4. `CHOWN` Cannot Alter Every File

`CAP_CHOWN` permits specific ownership changes, but does not bypass filesystem, namespace, or mount controls. Inside a container with a read-only rootfs, `CAP_CHOWN` will not make the filesystem writable. On host-managed volumes, UID/GID mappings and permissions also govern outcomes.

If an app runs `chown` at startup solely because the image or volume was packaged with the wrong owner, **fix ownership at build/provisioning time** rather than leaving `CHOWN` enabled throughout runtime.

## 5. Docker CLI: Drop First, Add Back Only with Evidence

### 5.1. Drop a Specific Capability

~~~bash
docker run --rm \
  --cap-drop=NET_RAW \
  alpine:3.21 \
  sh -c 'echo "started without NET_RAW"'
~~~

This asks Docker to remove `NET_RAW` from the container's capability policy within Engine support. It **does not mean the app retains only one other capability**, since remaining default capabilities may still be present.

Useful when removing a known risky capability that a workload doesn't use, though a stronger starting point for simple workloads is `--cap-drop=ALL`.

### 5.2. Drop All Capabilities

~~~bash
docker run --rm \
  --cap-drop=ALL \
  alpine:3.21 \
  sh -c 'echo "running with a reduced capability set"'
~~~

`--cap-drop=ALL` does not break every program: unprivileged operations (reading permitted files, making TCP connections, running apps, writing to authorized directories) continue working.

This is the **starting point for least privilege**, not a guarantee every app will work unmodified. Entrypoints calling `chown`, `setuid`, network config, or mounts will fail if stripped of a required capability.

### 5.3. Add Back Only the Smallest Necessary Capability

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  alpine:3.21 \
  sh -c 'echo "CHOWN was explicitly requested"'
~~~

The `--cap-drop=ALL --cap-add=CHOWN` pattern makes **intentionally granted privileges** explicit. Still, `--cap-add` alone does not guarantee a non-root process will hold that capability in its **effective set** across every exec. Behavior depends on Linux capability rules, UID, file capabilities, namespaces, and runtime.

A non-root HTTP app on port 8080 typically needs **no added capabilities**.

### 5.4. Commands to Avoid as “Fixes”

~~~bash
# NEVER use as a default response to Permission denied:
docker run --privileged IMAGE

# NEVER grant broad administrative rights just to test:
docker run --cap-add=SYS_ADMIN IMAGE
docker run --cap-add=NET_ADMIN IMAGE
~~~

These illustrate **anti-patterns**, not lab commands to execute. Run on a real host, they expand privileges beyond necessity with blast radius depending on host/network/mounts.

**Proper investigation order:** identify the denied operation → find why (UID/mount/cgroup/capability/seccomp/MAC) → fix config/ownership where possible → grant only the minimal proven capability.

## 6. Why Is `--privileged` a High-Risk Exception?

### 6.1. `--privileged` Does Far More Than `--cap-add=ALL`

`--privileged` does not merely add Linux capabilities. On Linux Docker Engine, it also **relaxes device restrictions and other security constraints** depending on daemon/kernel mechanics—such as seccomp/AppArmor/SELinux behavior and device access. Exact scope depends on version and platform.

Therefore:

- Never use `--privileged` just to fix opening an HTTP port.
- Never use `--privileged` so an app can write logs or edit config files.
- Never use `--privileged` to speed up Maven/Gradle builds.
- Never use `--privileged` to avoid properly configuring Dockerfile user, volume ownership, or cgroups.
- Never run Internet-facing services as `privileged` by default.

Some specialized infrastructure workloads (hardware access, kernel testing, admin tooling) genuinely require elevated privileges, but they require a documented **threat model, host isolation, policy, auditing, and approval**, never a blanket fallback.

### 6.2. `cap_add: [ALL]` Is Not Hardening Either

If Compose contains:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_add:
      - ALL
~~~

that is a red flag for review: the service requests **every capability supported by Docker/kernel** in that context. It is not identical to `--privileged` in every respect, yet remains overly broad for most applications.

Target pattern:

~~~yaml
services:
  api:
    image: example/api:1.0
    cap_drop:
      - ALL
~~~

Then add back only capabilities proven mandatory.

### 6.3. Devices, Host Networking, and the Docker Socket Are Separate Privilege Axes

A service with `cap_drop: [ALL]` **is not necessarily safe** if it:

- Mounts `/var/run/docker.sock` and can call the Docker API.
- Has writable bind mounts to sensitive host paths.
- Shares the host PID/network namespace alongside other rights.
- Receives special devices or runs on an insecure daemon/runtime.
- Holds high-privilege credentials in env/secret files readable by an attacker.
- Suffers from kernel/runtime vulnerabilities or untrusted images.

**Dropping capabilities must be paired with restrictions on mounts, devices, networking, user identity, and Docker Engine access.**

## 7. Observe Capability Sets Instead of Guessing

### 7.1. `/proc/self/status` Is a Simple Inspection Source

Inside a Linux container, run:

~~~sh
grep '^Cap' /proc/self/status
~~~

Illustrative example (not representative of every Docker release):

~~~text
CapInh: 0000000000000000
CapPrm: 0000000000000000
CapEff: 0000000000000000
CapBnd: 0000000000000000
CapAmb: 0000000000000000
~~~

The values are **hexadecimal bitmasks**, not lists of capability names. All-zero bitmasks across sets indicate **no capabilities held in those sets** as reported by the kernel for the inspected process.

**Do not copy a hex mask from a tutorial as a fixed baseline**: Docker/kernel defaults vary across versions, Linux hosts, user namespaces, and UIDs.

### 7.2. Inspect the Right Process

For example, when an Alpine shell is PID 1 in a simple container:

~~~bash
docker run --rm --cap-drop=ALL alpine:3.21 \
  sh -c 'echo "self"; grep "^Cap" /proc/self/status; echo "pid1"; grep "^Cap" /proc/1/status'
~~~

**Note:** `/proc/self/status` inside `grep` reflects the `grep` process itself, whereas `/proc/1/status` reflects PID 1. With `sh -c`, the shell and child processes can hold different credentials depending on how commands are invoked/exec'd.

To inspect a long-running app:

~~~bash
docker exec CONTAINER_NAME sh -c 'grep "^Cap" /proc/1/status'
~~~

PID 1 is not always the app: an image may use an init, shell wrapper, or supervisor. If PID 1 is only an init, identify the actual app PID within the container before concluding.

### 7.3. Tools to Decode Capability Masks

On a host/container with `libcap`'s `capsh` installed:

~~~bash
# TEMPLATE: replace HEX_MASK with the actual CapEff/CapBnd value.
capsh --decode=HEX_MASK
~~~

`capsh` is not included by default in Alpine/distroless images and should not be installed in production images just for decoding. Run it in a managed diagnostic environment; never escalate an app's privileges by adding extra tools.

`getcap`/`getpcaps` can also inspect file/process capabilities where installed and permitted. **File capabilities** on an executable are distinct from the running process's effective set; `exec` behavior also depends on bounding sets, `no-new-privileges`, and kernel rules.

### 7.4. `docker inspect` Shows Requested Configuration

~~~bash
docker inspect CONTAINER_NAME \
  --format 'privileged={{.HostConfig.Privileged}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}}'
~~~

This output shows the **Docker HostConfig** requested when creating the container, not a decoded dump of **each thread's effective set**. To verify reality, compare both inspect output and `/proc/<PID>/status`.

If `CapAdd=null` or `CapDrop=null`, do not infer the container holds all capabilities; it may simply mean **no overrides over the default policy**.

## 8. Lab A — Comparing Default, Dropping One Capability, and Dropping All

This lab only reads capability masks and runs unprivileged commands. **Do not modify host firewalls, network interfaces, kernel modules, or mounts.**

**Preparation:** Docker Engine running Linux containers, Docker CLI, ability to pull `alpine:3.21` if uncached. Docker Desktop using a Linux VM/WSL may show different masks from native Linux Engine. Ensure Docker context points to an authorized lab Engine.

### 8.1. Confirm Engine/Context

~~~bash
docker context show
docker info --format 'engine={{.Name}} security={{json .SecurityOptions}}'
docker version
~~~

`SecurityOptions` indicates security mechanisms the Engine reports supporting/using at a high level; it does not replace checking a specific container's capabilities.

### 8.2. Default Container

~~~bash
docker run --rm alpine:3.21 \
  sh -c 'echo "default"; grep "^Cap" /proc/1/status'
~~~

Record `CapPrm`, `CapEff`, and `CapBnd`. Actual levels depend on UID and how `sh` is launched.

### 8.3. Drop `NET_RAW`

~~~bash
docker run --rm --cap-drop=NET_RAW alpine:3.21 \
  sh -c 'echo "drop NET_RAW"; grep "^Cap" /proc/1/status'
~~~

Compare `CapBnd`/`CapEff` against default; if the default image/process held this capability and Docker applies the policy as expected, the mask changes.

**Do not judge solely by `ping`**: on kernels enabling ping sockets, `ping` may not require raw sockets.

### 8.4. Drop All

~~~bash
docker run --rm --cap-drop=ALL alpine:3.21 \
  sh -c 'echo "drop ALL"; grep "^Cap" /proc/1/status'
~~~

On a typical Linux Docker model, the lab process's relevant capability sets show zero masks after dropping all. If output differs from expectation, check the exact PID, rootless/userns, runtime traits, file capabilities, and Engine policy.

### 8.5. Results Recording Table

| Run | `CapEff` (observed) | `CapBnd` (observed) | Question to Explain |
|---|---|---|---|
| Default | Fill hex | Fill hex | Which capabilities does Docker grant by default? |
| `--cap-drop=NET_RAW` | Fill hex | Fill hex | Does it differ from default? |
| `--cap-drop=ALL` | Fill hex | Fill hex | Was the ability to re-acquire privileges via bounding removed? |

Do not rely merely on exit code 0 from `echo` to confirm policy. `echo` needs no privileged capabilities; **correct functionality + verified capability masks** together validate the lab goal.

## 9. Lab B — Proving `CHOWN` Is Granted Only When Genuinely Needed

To observe one privilege's effect, we create a file **inside the lab container's tmpfs** and try changing its owner. Never mount host directories or touch production files.

### 9.1. Test Without the Capability

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  alpine:3.21 \
  sh -c 'touch /tmp/example && chown 10001:10001 /tmp/example'
~~~

**Expected on a typical Linux Engine:** `chown` is denied because container root lost `CAP_CHOWN`, even though it created the file itself. This is the **intended lab error**, not a condition to “fix” with `--privileged`.

On certain backends/user namespaces/permission setups, error messages may vary. Do not hardcode exact output strings; the goal is verifying actual capability requirements.

### 9.2. Add Back Only `CHOWN`

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=CHOWN \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  alpine:3.21 \
  sh -c 'touch /tmp/example && chown 10001:10001 /tmp/example && ls -ln /tmp/example'
~~~

On a compatible Linux Engine, the command succeeds and `ls -ln` shows the file owned by UID/GID 10001. We **did not** add `SYS_ADMIN`, `NET_ADMIN`, or `--privileged`.

### 9.3. Operational Takeaway

Granting `CHOWN` makes sense only when ownership changes are an **unavoidable runtime requirement**. If the app simply needs to create files inside a data directory:

- Set ownership inside the image via `COPY --chown` where applicable.
- Provision named volume/file permissions in a preparation step.
- Run the app with a fixed UID/GID.
- Use orchestrator fsGroup/volume ownership policies where appropriate.
- Verify the app does not call `chown` on every startup unnecessarily.

Once the runtime ownership-change requirement is eliminated, **dropping `CHOWN` completely** yields a smaller privilege surface than leaving it enabled “just in case.”

## 10. Lab C — Running a Non-Root, Zero-Capability HTTP Service

An HTTP application only needs to open a TCP socket on port 8080, read permitted files, and return responses. For this functionality, a standard Python image can run as a non-root UID with **zero privileged Linux capabilities**.

**No changes to the Docker daemon or host firewall are required.** The command publishes the port solely on the host's `127.0.0.1` IPv4 loopback.

### 10.1. Launch a Public Image in Restricted Mode

~~~bash
docker run -d --rm \
  --name cap-http-lab \
  --user 10001:10001 \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=16m \
  --pids-limit=64 \
  --memory=128m \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18084:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0 --directory /tmp
~~~

Detailed explanation:

| Option | Role | What It Does Not Mean |
|---|---|---|
| `--user 10001:10001` | App runs with non-root UID/GID | Non-root UID alone stops every dangerous syscall |
| `--cap-drop=ALL` | Requests dropping all capabilities | App is automatically free of security risk |
| `no-new-privileges:true` | Prevents gaining privileges via exec per kernel semantics | Strips all already-held capabilities |
| `--read-only` | Root filesystem non-writable per mount policy | Every volume/tmpfs is read-only |
| `--tmpfs /tmp:...` | Writable scratch directory within specified bounds | Dedicated physical RAM or persistent storage |
| `--pids-limit=64` | Limits task count | Limits HTTP request size |
| `--memory=128m` | Cgroup memory cap | Pre-reserves 128 MiB of dedicated RAM |
| `-p 127.0.0.1:18084:8080` | Publishes only on host IPv4 loopback per config | Automatically encrypts HTTP/TLS |

The Python image pulls if not cached; in registry-restricted environments, use an organization-approved image with equivalent tooling. Never put secret scripts or real data inside `/tmp` in the lab.

### 10.2. Verify Functionality

~~~bash
docker ps --filter name=cap-http-lab
docker logs --tail 20 cap-http-lab
docker inspect cap-http-lab \
  --format 'user={{.Config.User}} privileged={{.HostConfig.Privileged}} capdrop={{json .HostConfig.CapDrop}}'
~~~

From a host with `curl`:

~~~bash
curl -i http://127.0.0.1:18084/
~~~

On Windows PowerShell use `curl.exe -i http://127.0.0.1:18084/`. HTTP 200 with a minimal directory listing is an acceptable result; the app merely demonstrates running unprivileged, not a production web service with auth/TLS.

### 10.3. Verify Process UID and Capabilities

~~~bash
docker exec cap-http-lab sh -c \
  'id; echo "PID 1 capability sets:"; grep "^Cap" /proc/1/status'
~~~

Some images lack `sh` or `id`; the Alpine Python image includes basic system utilities. For production distroless images, **do not add a shell just to debug**; inspect via operator-approved tools/metadata.

Expected meaning of results:

- App UID/GID is 10001.
- PID 1 requires no privileged capabilities for simple HTTP operations.
- Container is not running privileged.
- HTTP still responds over port 8080.

### 10.4. Stop and Clean Up Only This Container

~~~bash
docker stop cap-http-lab
~~~

Because `--rm` was used, Docker removes the container object once stopped. Do not run `docker kill` or `docker system prune` to clean up the lab. If startup failed before creating the container, `docker stop` may report it does not exist; inspect CLI/Engine errors first.

### 10.5. Limitations of This Example

A Python HTTP server merely reading a temp directory **does not prove** a production Java/Go/Node API has identical needs. Real applications may require:

- Writing caches, PID files, or Unix sockets in permitted paths.
- Reading certificates/configs from read-only volumes.
- Accessing special devices/IPC.
- Spawning child processes or switching UIDs via a legacy entrypoint.
- Binding privileged ports per kernel policy.

Therefore the sound security workflow is **start with low privileges, test the real workload, and relax only what is proven necessary**.

## 11. Docker Compose: Declaring Least Privilege as Code

### 11.1. Basic Compose Service

A dedicated `compose.yaml` for lab `cap-http-compose`:

~~~yaml
services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    command:
      - python
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    ports:
      - "127.0.0.1:18084:8080"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m
    pids_limit: 64
    mem_limit: 128m
    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    init: true
~~~

This is a **lab** config without data volumes or secrets. `init: true` inserts a tiny init process to forward signals and reap child processes per Docker mechanics; it does not replace the app's graceful shutdown logic.

`cap_drop` and `security_opt` are **complementary** controls. `read_only` and `tmpfs` restrict the filesystem without replacing capability policies. `ports` uses loopback so the lab does not expose the service on every host interface.

### 11.2. Run and Verify

Inside the directory containing only the lab's `compose.yaml`:

~~~bash
docker compose config --quiet
docker compose config
docker compose up -d web
docker compose ps
docker compose ps -q web
~~~

After retrieving the container ID:

~~~bash
docker inspect CONTAINER_ID \
  --format 'user={{.Config.User}} add={{json .HostConfig.CapAdd}} drop={{json .HostConfig.CapDrop}} privileged={{.HostConfig.Privileged}}'
~~~

Replace `CONTAINER_ID` with the actual ID from `docker compose ps -q web`. Test from the host:

~~~bash
curl -i http://127.0.0.1:18084/
~~~

Inspect the exact process via Compose:

~~~bash
docker compose exec -T web sh -c 'id; grep "^Cap" /proc/1/status'
~~~

Finally:

~~~bash
docker compose down
~~~

Run only inside the confirmed lab project. Do not add `--volumes` carelessly on other projects holding databases/persistent volumes.

### 11.3. When a Workload Genuinely Needs a Capability

Example of a container with a specialized entrypoint needing `CHOWN` because its volume model cannot yet be refactored:

~~~yaml
services:
  helper:
    image: your-approved-helper-image:version
    cap_drop:
      - ALL
    cap_add:
      - CHOWN
~~~

This is a **policy configuration template**, not runnable until a matching image and workflow exist. For a non-root app, merely adding `CHOWN` in HostConfig may not grant `chown` ability in the effective set due to capability set/exec rules.

More importantly: **split out a short-lived initialization job** with minimal permissions if ownership setup is only needed once, instead of keeping the capability active in an Internet-exposed web process 24/7. Exact init container/job mechanisms depend on the orchestrator.

### 11.4. Do Not Use Privileged Compose Configurations by Default

~~~yaml
# ANTI-PATTERN TO AVOID in ordinary application services
services:
  web:
    image: some-web-image:version
    privileged: true
    cap_add:
      - ALL
~~~

This config **is not a lab to run**. It represents an anti-pattern to reject in code review or restrict to strictly approved/controlled exceptions.

## 12. `no-new-privileges`, Seccomp, and LSMs: Layered Privileges

### 12.1. `no-new-privileges`

Example:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep "^NoNewPrivs" /proc/self/status'
~~~

On supported Linux systems, `NoNewPrivs: 1` confirms the restriction is enabled on the inspected process.

Concept: once `no_new_privs` is set, `execve` cannot grant new privileges exceeding prior entitlements under kernel rules—for example via setuid executables or file capabilities. It **does not strip previously held privileges**, so `--cap-drop` is still required to narrow effective/permitted/bounding sets.

Legacy programs relying on setuid helpers may fail when `no-new-privileges` is active; investigate the real functionality rather than immediately disabling the flag.

### 12.2. Seccomp Controls System Calls

Linux Docker Engine typically uses a **default seccomp profile** to restrict dangerous system calls. Capabilities authorize specific privileged operations; seccomp can block syscalls independently.

Hence when a command fails even though the process “has the capability”:

- The syscall may be blocked by the seccomp profile.
- AppArmor/SELinux may be denying the object/path.
- The kernel may deny based on namespaces or user namespaces.
- The mounted file may be read-only or lack permissions.
- The host kernel/runtime may not support the request.

**Never use `--security-opt seccomp=unconfined` as a default troubleshooting step.** It disables a significant protection layer without identifying the root cause.

### 12.3. AppArmor/SELinux (MAC)

AppArmor/SELinux enforce policies on resources and operations that capabilities do not directly replace. Even with a matching capability, an operation can still be denied by MAC. Conversely, running `--privileged` can alter how these policies apply and introduce risk.

For bind mounts on SELinux-enabled hosts, follow policy-compliant labeling/volume options. Never use `--privileged` to resolve mount-label mismatches; operators should fix permissions/labels cleanly.

### 12.4. Read-Only Rootfs and Writable Tmpfs

Even for an app with zero Linux capabilities, if the rootfs is writable and the app can write to files it owns, an attacker can alter data/configs within that scope. `read_only: true` narrows write scope, though the app may still need `/tmp` or cache directories.

Provision **minimal writable locations**:

~~~yaml
services:
  api:
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m
~~~

`tmpfs` uses host/VM memory and may count toward kernel memory accounting. `noexec` does not stop every form of content execution (e.g., an interpreter reading a script), yet helps restrict direct binary execution from that filesystem where applicable.

## 13. Non-Root, File Ownership, and Volume Permissions

### 13.1. Use a Fixed User for Runtime

A basic Dockerfile packaging a BuildKit-built app:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

COPY --chown=10001:10001 build/libs/app.jar /app/app.jar
USER 10001:10001

EXPOSE 8080
STOPSIGNAL SIGTERM
CMD ["java", "-jar", "/app/app.jar"]
~~~

With multi-stage builds, `COPY` the artifact from the builder stage into the runtime image. `COPY --chown` applies to files copied from the build context/stages, **and does not alter the owner of volumes mounted later**.

`USER 10001:10001` removes the need to run the Java service as root, provided the app has read access to the JAR/config and write access to provisioned directories.

### 13.2. Named Volumes Can Break Startup `chown`

Some legacy image entrypoints start as root to run `chown -R /data`, then use `su` to drop to the application user. Enabling `--cap-drop=ALL` or `no-new-privileges` can break those ownership/identity steps.

Better options:

1. Identify the exact paths and UID/GID the app needs.
2. Provision volume ownership/permissions through managed mechanisms **before the app starts**.
3. Separate initialization logic from the runtime process if temporary privileges are needed.
4. Grant minimal capability only to that init step when no alternative fits.
5. After initialization, run the application service with a non-root user and minimal capabilities.

**Never run `chmod -R 777` on a production volume** to bypass permission planning; doing so grants write access to other processes and endangers sensitive data.

### 13.3. Bind Mounts Carry Host/VM Permissions

With a bind mount:

~~~yaml
services:
  api:
    volumes:
      - ./config:/run/config:ro
~~~

A non-root process needs host file read access consistent with UID/GID mapping and filesystem policy. A read-only mount does not bypass DAC/SELinux/AppArmor. If reading the config fails, grant **minimal read permissions** on the exact path instead of adding `DAC_OVERRIDE` or `SYS_ADMIN`.

If Docker Engine runs remotely, `./config` is resolved by Compose per tool rules and mounted from the **targeted Docker host**; never assume it automatically transfers secrets from your local client to a remote daemon.

## 14. Linux Capabilities, Networking, and Real Scope Limits

### 14.1. Network Namespaces Do Not Make `NET_ADMIN` Harmless

On a standard bridge network, container processes see their own network namespace. Granting `NET_ADMIN` confines many admin actions to that namespace per kernel policy, yet:

- It can still break the container's own networking or assist other attack techniques.
- Combined with host networking, blast radius expands dramatically.
- A capability does not grant unconditional power if seccomp/LSM block it, yet **that is no excuse to grant unneeded capabilities**.
- Host network policies/firewalls still need separate protection.

A web app calling HTTP APIs or connecting to PostgreSQL **does not need `NET_ADMIN`** for normal TCP connections.

### 14.2. Port Publishing Does Not Require `NET_ADMIN` for the App

Example:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  -p 127.0.0.1:18084:8080 \
  python:3.12-alpine \
  python -m http.server 8080 --bind 0.0.0.0
~~~

This illustrates that the Docker daemon manages networking and host port publishing. **The app process inside the container does not need `NET_ADMIN`** merely because a port is published on the host.

Distinguish:

- **Docker daemon/runtime** performs bridge/NAT/port-mapping setup using daemon/host rights.
- **App process** opens a socket on a permitted interface/port inside the container.

Never grant extra network capabilities to the app to compensate for `port is already allocated` when a **host port is already taken**; that is a host/Compose configuration conflict, not missing `NET_ADMIN`.

### 14.3. DNS, IPv4/IPv6, and Capabilities

DNS lookups, TCP/UDP connections, and listening on unprivileged ports **normally require no special capabilities**. If an app cannot connect over the network, check:

- Docker networks and container attachments.
- DNS/service discovery.
- Socket listener and bind address.
- Routes/firewalls/proxies.
- Network policies and service dependencies.
- Capabilities only if the operation genuinely involves raw sockets or network administration.

Do not turn every networking failure into a reason to add `NET_RAW` or `NET_ADMIN`.

## 15. Diagnosing `Operation not permitted` by Root Cause

Two common errors:

- **`EACCES` / Permission denied:** may involve file permissions, DAC, mounts, policies, or specific operations.
- **`EPERM` / Operation not permitted:** may involve capabilities, seccomp, LSMs, user namespaces, syscalls, or other policies.

Neither error string **identifies the exact blocking layer by itself**.

### 15.1. Symptom Table

| Symptom | Potential Causes | Preferred Resolution |
|---|---|---|
| App denied writing `/app` | `read_only: true` or filesystem/UID forbids writes | Move temp data to `/tmp`/suitable volume; fix permissions |
| Bind-mounted config file unreadable | UID/GID/ACL/SELinux/mount target | Check actual source, mode, and labels; avoid `DAC_OVERRIDE` |
| Entrypoint `chown /data` fails | Dropped `CHOWN`, wrong volume ownership, read-only mount | Provision ownership beforehand or extract an init step |
| Binding port 80 fails | Privileged port sysctl, UID/capability, port in use, or policy | Check `ip_unprivileged_port_start`, listener, port mapping |
| `ping` fails | Tool/socket type, `NET_RAW`, or ping group/routing | Check how `ping` opens sockets; never add `NET_ADMIN` |
| Packet capture fails | Raw/packet socket rights, seccomp/LSM, network namespace | Use a dedicated authorized observability tool; do not make app privileged |
| `ip link`/`ip route` fails | Missing `NET_ADMIN` or seccomp/namespace policy | Ask why the app alters networking; offload to host/network admin |
| `mount` inside container fails | `SYS_ADMIN`, seccomp, LSM, namespace/mount flags | Avoid letting apps mount; let Docker configure mounts at creation |
| Attaching/debugging another process fails | `SYS_PTRACE`, UID, ptrace_scope, seccomp/LSM | Use policy-compliant debug tooling; never grant permanently |
| Setuid executable fails to escalate | `no-new-privileges`, `nosuid` mount, userns, file policy | Redesign without setuid helpers or isolate explicit exception |
| Compose `cap_add` set yet non-root app still fails | Capability missing from effective set, userns/exec rules | Inspect exact PID capability sets and kernel logs |
| Root process still hits `Operation not permitted` | Root lacks required capability, seccomp/MAC/userns mode | Never equate UID 0 with unlimited privileges |
| Container works only with `--privileged` | One or more security restrictions relaxed | Never ship that as a fix; narrow controls systematically to find root cause |
| BuildKit build hits permission error | Build stage user, mount/cache/secret permissions, or builder policy | Separate build-container rights from Compose runtime |
| App OOMKilled or hits pids limit | Insufficient cgroup memory/PIDs | Inspect cgroups/stats; adding capabilities will not help |
| Logs missing in Docker | App writes to file or logging driver/sink issue | Fix stdout/stderr and logging policy; do not use privileged |

### 15.2. Ordered Investigation Workflow

1. **Record the exact failing operation.** Which command/syscall? Which path/port? What was the app doing?
2. **Identify scope.** Docker context, container name/ID, networks/mounts, and host/VM.
3. **Check UID/GID.** `id` or process metadata; are file ownership/ACLs correct?
4. **Inspect mounts.** Is rootfs read-only? Bind mount read-only? Does source exist with matching mode/labels?
5. **Read Docker HostConfig.** `Privileged`, `CapAdd`, `CapDrop`, `SecurityOpt`, and user.
6. **Read capability sets of the real PID.** `/proc/PID/status`, not merely assuming from the image.
7. **Correlate seccomp/LSM/namespaces.** Any signs of syscall denial or user namespace restriction?
8. **Test in an isolated lab** with the smallest possible change if truly needed; measure functionality and capabilities.
9. **Fix the root cause before adding privileges.** Ownership, mount paths, ports, log destination, app design.
10. **Document minimal exceptions.** Which capability, why, which service, approver, risk, and review deadline.

Never debug by disabling `seccomp`, `AppArmor`, `SELinux`, `no-new-privileges`, and adding `--privileged` all at once; if the error disappears, you still do not know which control caused it and you have opened multiple new risks.

## 16. Applying Least Privilege in CI/CD and Production

### 16.1. Build Images with an Appropriate Runtime User

In Dockerfile:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
CMD ["java", "-jar", "/app/app.jar"]
~~~

This is a short illustrative sample; production needs trusted base images, version/digest pinning, build/test, vulnerability scanning, and logging/secrets setup.

**Do not grant capabilities in a Dockerfile to bypass environment policies:** capability configs belong in Docker run/Compose/orchestrator manifests where deployment and threat models are managed, not in uncontrolled `setcap` calls on runtime files.

### 16.2. Deploy via Policy-as-Code

A version-controlled Compose file can specify:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.1.0
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=32m
    pids_limit: 128
    mem_limit: 512m
    ports:
      - "127.0.0.1:18085:8080"
    stop_grace_period: 30s
~~~

**This is a policy template and does not prove a hypothetical `team/api` image is compatible.** Verify the app supports non-root, read-only rootfs, port 8080, adequate tmpfs capacity, no extra file-write paths, and suitable memory/PIDs limits.

Review rules:

- `privileged: true` → reject by default or require strictly reviewed exception.
- `cap_add: [ALL]` → reject by default.
- `cap_add: [SYS_ADMIN]`/`NET_ADMIN` → require justification of use case, scope, and alternatives.
- Host socket/host network/host PID/device mounts → review independently; dropping capabilities does not make them harmless.
- `cap_drop: [ALL]` + non-root `user` + `no-new-privileges` → solid baseline for common services **when tests pass**.
- Read-only rootfs/bounded tmpfs, scoped volumes, secrets, and network policies → further reduce attack surface.

### 16.3. Functional Testing After Hardening

A test pipeline should verify:

1. Container launches under the selected policy.
2. App startup, healthchecks, and readiness succeed.
3. Service handles representative business requests.
4. Reads/writes to authorized volumes/temp succeed without writing to rootfs.
5. Database/DNS/TLS connections succeed.
6. Graceful stop/`SIGTERM` and in-flight request draining work.
7. Stdout/stderr logs are collected without leaking secrets.
8. App PID capability sets and Docker HostConfig match expectations.
9. No unexpected syscall/SELinux/AppArmor denials occur.
10. Rollback/fallback plans are tested in case policy blocks an infrequently used feature.

**Testing only `/healthz` returning 200 is insufficient** if the app also handles uploads, report generation, TLS connections, data imports, or workers with different privileges.

### 16.4. Rootless, Signing, and Scanning Do Not Make Capability Reviews Redundant

- **Rootless Docker** reduces daemon/runtime privileges on the host per config, yet the app still needs minimal privileges inside its scope.
- **Image scanning/SBOM/signatures** reduce supply-chain risk, yet do not constrain code actions if exploited via RCE.
- **Cgroup limits** limit resource exhaustion, yet do not block filesystem/network privilege escalation.
- **TLS and secrets** protect transport/credentials, yet do not replace capability policies.
- **Network isolation** restricts connectivity paths, yet does not verify safe syscall/file permissions.

Container security is the sum of multiple layers, and **capabilities are one critical layer**.

## 17. When Is Retaining a Capability Reasonable?

Do not take an absolutist stance that **every service must run `--cap-drop=ALL` in all scenarios**. An infrastructure workload may legitimately need a narrow privilege to perform its assigned job.

Examples:

| Workload Type | Potentially Needed Privilege | Deciding Condition |
|---|---|---|
| HTTP API on port 8080 accessing a DB | Usually **no extra caps** | Run non-root and test all paths |
| Legacy image changing volume owner on startup | `CHOWN` during init phase | Prefer fixing ownership/provisioning; do not keep long-term |
| Daemon required to bind a privileged port per kernel settings | `NET_BIND_SERVICE` or change port | Check namespace sysctl; prefer high ports |
| Network agent genuinely altering routes/interfaces | `NET_ADMIN` within narrow scope | Dedicated isolation, audit, never attach to public app |
| Approved packet capture/diagnostic tool | May need `NET_RAW` and/or other rights | Prefer short-lived debug jobs, protect packet data |
| Specialized performance debugger | `SYS_PTRACE`/`PERFMON` per kernel | Assess privacy, syscall/LSM, duration of grant |
| Kernel/host management tooling | Very high rights, possibly unsuited to standard containers | Re-evaluate architecture; prefer managed host tools |

Capability requirements must map to **a specific program operation**, not a service category. Saying “the service is a database” does not justify `SYS_ADMIN`; inspect the image documentation, entrypoint, syscalls, and real configuration.

### 17.1. Temporary Grants Differ from Lifetime Grants

If only a setup script needs `CHOWN` while the web app runs 24/7, you can:

- Fix ownership at build time.
- Provision volumes via a separate deployment step with minimal, time-bounded privileges.
- Use an orchestrator init mechanism/job where supported.
- Run the main app non-root with `cap_drop ALL`.

Never grant a container broad capabilities for its entire lifetime solely because startup needs a few milliseconds of setup.

### 17.2. Exceptions Need Evidence and a Review Date

Exception record template:

~~~text
Service: network-diagnostic-worker
Capability: NET_RAW
Reason: requires raw packet socket in an approved diagnostic job
Scope: dedicated network namespace; no host network; no host mounts
Duration: run-once maintenance job, not permanent web service
Alternatives considered: use external monitored capture service
Validation: exact command tested, cap sets and denied syscalls reviewed
Owner/review: security + platform; periodic reapproval
~~~

This is a **process template**, not a default recommendation to grant `NET_RAW`. For ordinary applications, unnecessary privileges should be dropped entirely.

## 18. Comprehensive Exercise and Self-Assessment Questions

**Scenario:** a team runs a Spring Boot API and a queue-reading worker in Docker Compose. The API listens on port 8080, reads config and secrets from files, and logs to stdout; the worker processes data in a named volume. A legacy image entrypoint runs `chown /data` before starting, and the team previously set `privileged: true` after hitting Permission denied. For the new release, security review requires removing `privileged`, running non-root, dropping capabilities, and keeping both API and worker functional.

### 18.1. Hands-On Tasks

| Step | Evidence to Collect | Question to Explain |
|---|---|---|
| 1 | Diagram Docker Engine host/VM → namespaces/cgroups/capabilities → app | Why don't containers have separate kernels? |
| 2 | Explain `CapEff`, `CapPrm`, `CapBnd` | How does the effective set differ from the bounding set? |
| 3 | Run Lab A and record default/`NET_RAW` drop/`ALL` drop masks | Why can't you infer security policy solely from UID 0? |
| 4 | Run Lab B with `CHOWN` | When is a narrow grant warranted vs. fixing ownership upfront? |
| 5 | Run Lab C non-root HTTP on port 8080 | Why can the app still work with `--cap-drop=ALL`? |
| 6 | Write Compose with `cap_drop: [ALL]`, `user`, `no-new-privileges` | What does each protection layer address? |
| 7 | Inspect file/volume ownership | Is a `chown`/Permission denied error always a missing capability? |
| 8 | Check seccomp/LSM/namespaces on EPERM | Why does `cap_add` not guarantee a syscall will succeed? |
| 9 | Propose separating initialization from the web API | Why are short-lived privileges better than lifetime privileges? |
| 10 | Review Docker socket, host mounts, and networking | Why doesn't `cap_drop ALL` make a container completely secure? |
| 11 | Design pipeline security tests and exception reviews | How do you prove hardening doesn't break rare features? |
| 12 | Draft a rollback plan if hardening causes issues | How do you recover safely without reverting indefinitely to privileged? |

### 18.2. Self-Check Questions

- **What is a Linux capability?** A kernel privilege separated from the monolithic root model, such as `CAP_CHOWN` or `CAP_NET_ADMIN`.
- **Does `--cap-drop=ALL` stop containers from running any program?** No. Many unprivileged operations still work; test the real workload.
- **Is `--cap-add=SYS_ADMIN` a standard fix for permission errors?** No; it is a very broad, sensitive privilege.
- **Is `--privileged` the same as `--cap-add=ALL`?** No; `--privileged` also relaxes device limits and other security layers.
- **Does running `USER 10001` automatically drop all capabilities?** Never assume so; inspect actual process credentials/capability sets.
- **Does UID 0 inside a container hold all capabilities?** No. Docker typically applies a restricted default set.
- **What does `CapEff` show?** Capabilities currently effective for process/thread privilege checks.
- **Is `CapBnd` a list of Docker commands that were run?** No; it is the Linux bounding set, distinct from HostConfig.
- **Is `NET_ADMIN` needed for a web app to connect to PostgreSQL over TCP?** Normally no; that is an unprivileged network operation.
- **Does successfully binding port 80 prove the process holds `NET_BIND_SERVICE`?** No; the privileged-port sysctl may have been adjusted.
- **Does `ping` succeeding after dropping `NET_RAW` prove the capability is useless?** No; it may be using ICMP ping sockets that require no raw socket.
- **Does `no-new-privileges` strip already-held capabilities?** No; it restricts gaining new privileges on exec per kernel rules.
- **Are seccomp and capabilities the same thing?** No; one filters syscalls, the other governs certain kernel privileges.
- **Can an app with `CHOWN` modify files on a read-only mount?** No; mount flags/namespaces/LSMs still apply.
- **Is `cap_drop ALL` enough when the Docker socket is mounted into the container?** No; Docker API access is an independent privilege surface.
- **Does Compose `cap_add` guarantee a non-root app has that capability in `CapEff`?** No; it depends on UID, exec, file caps, and kernel rules.
- **Is `Operation not permitted` always a missing capability?** No; it can come from seccomp, LSMs, user namespaces, mounts, DAC, or other policies.
- **Where should privilege reduction start?** Identify real requirements, drop broad privileges, test the app, add back only the minimum, and verify the real process.
- **Do capabilities protect an image from dependency vulnerabilities?** No; scanning/updates, provenance, and app security are still necessary.
- **When should higher privileges be granted?** Only for specialized workloads with technical evidence, isolated scope, expiration, and explicit approval.

**Conclusion:** **Reducing Linux capabilities narrows the privileged operations a container process can perform on the Linux kernel—not merely renaming a user or hiding commands.** For many web/worker apps, a `--cap-drop=ALL` baseline combined with non-root, `no-new-privileges`, a read-only filesystem, and minimal mount/network rights meets full operational requirements. When permission errors arise, inspect UID, mounts, capability sets, seccomp, and MAC before adding privileges. **Avoid `--privileged` and broad grants like `SYS_ADMIN`/`NET_ADMIN` without real need**, and verify hardening with business tests, logs, and controlled release/rollback workflows.

## References

- [Linux manual — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): capability list, effective/permitted/bounding/ambient sets, and `execve` rules.
- [Docker Docs — Running containers: runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--cap-add`, `--cap-drop`, and `--privileged`.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon security, namespaces, control groups, and privilege-limiting mechanisms.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): Docker's system-call filtering layer.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `cap_add`, `cap_drop`, `privileged`, `security_opt`, `read_only`, and service parameters.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): distinguishing rootless daemons from container users/capabilities.

Capability names, allowed operations, and security controls vary by Linux kernel, Docker Engine, container runtime, rootless/user namespace mode, and platform. Always inspect `docker inspect` and `/proc/<PID>/status` on the **actual target Engine** rather than assuming identical default masks or grants across environments.
