# Limiting Privileges, Devices, and Host Access

## Learning Objectives

After this lesson, you will be able to:

- Explain why a process inside a Docker container can still affect the **Linux host**, even when placed in separate namespaces.
- Distinguish user identity, Linux capabilities, seccomp, Linux Security Modules (LSM) protections, and the `no-new-privileges` setting.
- Grant access to **host devices, directories, sockets, networks, and namespaces** following least-privilege principles.
- Understand the effects and limits of `--privileged`, `--device`, `--read-only`, `--user`, `--cap-drop`, `--security-opt`, and related options.
- Write runtime configurations in Docker CLI/Compose, verify them with `docker inspect`, and troubleshoot permission errors without opening up full privileges arbitrarily.

## 1. Why Do Containers Need Host Access Restrictions?

Docker uses Linux namespaces to create isolated views of processes, networking, mounts, and other resources. Cgroups cap CPU, memory, and task counts. However, Linux containers **share the Linux kernel** with the host environment running Docker Engine. Processes inside a container still issue system calls to that kernel.

Suppose a service accepts user-uploaded files. If a remote code execution vulnerability occurs in the app, the attacker's code executes with **the privileges of the container process**. The impact depends on which system calls the container may invoke, which capabilities it holds, which host mounts it can see, which networks/devices it can reach, and whether it can control Docker Engine.

~~~mermaid
flowchart TB
    A["Application inside container<br/>may have bugs or be exploited"] --> U["UID/GID identity<br/>user namespace"]
    U --> C["Linux capabilities<br/>and no-new-privileges"]
    C --> S["Seccomp + AppArmor/SELinux<br/>if enforced"]
    S --> N["Namespaces, mounts,<br/>device cgroup"]
    N --> K["Linux kernel and host resources"]
    O["Docker daemon / API<br/>privileged control plane"] -. "If access is granted" .-> K
    A -. "Mount Docker socket / API" .-> O
~~~

Control layers work together to contain the blast radius of a compromised process. **No single option turns a container into a VM with its own kernel or guarantees absolute isolation.** In practice, ask: what privileges does the application genuinely need to function, and what happens if those privileges are abused?

## 2. Map of Runtime Control Mechanisms

| Mechanism | Primarily controls | Docker example | What it cannot replace |
| --- | --- | --- | --- |
| **UID/GID** | Identity used for file/process permission checks | `--user 10001:10001` | Does not replace capabilities, seccomp, or device controls. |
| **User namespace** | Maps UID/GID between container and host | `userns-remap`/rootless config; `--userns` where applicable | Does not automatically block all dangerous syscalls or mounts. |
| **Capabilities** | Splits traditional root superpowers into discrete privileges | `--cap-drop ALL`, `--cap-add NET_BIND_SERVICE` | Does not cap CPU/RAM or prevent every kernel-bug escalation. |
| **Seccomp** | Filters a set of system calls and arguments by policy | `--security-opt seccomp=...` | Does not replace file permission or network controls. |
| **AppArmor/SELinux** | Mandatory access control policies, subject to host support | `--security-opt apparmor=...`, label settings | Does not automatically assign or revoke namespaces. |
| **no-new-privileges** | Prevents `execve` from granting new privileges to the process or children | `--security-opt no-new-privileges` | Does not revoke already-held privileges. |
| **Read-only mounts / tmpfs** | Where writes are permitted; how long data lasts | `--read-only`, `--mount ...readonly`, `--tmpfs` | Does not block network access or Docker API calls. |
| **Device access** | Host devices mapped into the container and allowed operations | `--device`, `--device-cgroup-rule` | Does not make drivers safe; devices still belong to the host. |
| **Namespace sharing** | Shares host resources instead of creating separate namespaces | `--pid=host`, `--network=host`, `--ipc=host` | Does not grant all host privileges itself, yet widens visibility/reach. |
| **Cgroups / ulimits** | Resources and object counts a process may consume | `--memory`, `--pids-limit`, `--ulimit` | Does not replace authentication or access control. |

Every choice touches a **trust boundary**. For example, `--network=host` affects network isolation; `--device` touches hardware resources; `--mount` exposes data and filesystems; Docker API access can allow creating containers with broader privileges.

## 3. UID/GID Inside a Container: What Does Root Inside Mean?

An application running as **UID 0** inside a container normally holds more power than a non-root process within its namespaces and allowed capabilities. Still, effective authority depends on user namespaces, capabilities, mounts, LSMs, and how the Docker daemon operates.

If an image configures `USER` in its Dockerfile, Docker uses that user when creating containers unless overridden. When omitted, many images run as root by default. You can pick a runtime identity without editing the image:

~~~bash
docker run --rm --user 10001:10001 alpine:3.21 id
~~~

`id` shows the process's UID and GID inside the container. This provides **Unix user-model privilege reduction**, though it may prevent the app from reading or writing certain paths; prepare file, volume, and writable directory ownership before deploying.

### User namespaces and host permissions

Inside a user namespace, **UID 0 inside** can map to an **unprivileged UID outside**. Docker supports `userns-remap` and **rootless mode**, though they are not identical:

- **userns-remap:** the Docker daemon may still run as root, while container identities map to unprivileged IDs on the host.
- **Rootless Docker:** both the Docker daemon and containers run under a non-root user, subject to kernel/host prerequisites and feature limits.
- **Running with `--user`:** sets only the process UID/GID; it does not enable user namespaces or make the Docker daemon rootless.

In some setups, `--userns=host` lets a container **bypass the daemon's user namespace remapping policy**. Never use that flag as a "quick fix" for file permission errors without evaluating the security impact.

**Note on bind mounts:** host file UID/GIDs and container-visible UID/GIDs can differ when user namespace remapping is enabled. When a container cannot write to a volume, inspect `id`, `ls -ln`, and user namespace settings together; never default to `chmod 777`.

## 4. Linux Capabilities: Splitting Root into Discrete Abilities

On Linux, portions of root's special powers are broken down into **capabilities**, such as configuring network interfaces, changing file ownership, signaling processes, mounting filesystems, or altering system configuration.

Docker normally gives containers a **restricted default capability set**. You can drop or add deliberately:

~~~bash
# Run retaining zero default Docker capabilities
docker run --rm --cap-drop ALL alpine:3.21 id

# Add back only a needed capability after dropping all
docker run --rm --cap-drop ALL --cap-add NET_BIND_SERVICE \
  alpine:3.21 sh -c 'echo "Capability configured"'
~~~

The second example merely shows the syntax: `echo` does not actually need `NET_BIND_SERVICE`. That capability governs binding privileged TCP/UDP ports per kernel policy, though the low-port threshold also depends on kernel settings such as `net.ipv4.ip_unprivileged_port_start` in the specific Linux environment.

| Capability | Related powers | Granting notes |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Bind network ports considered privileged by the system. | Add only if the application truly needs it. |
| `NET_ADMIN` | Broad interface/routing/network configuration operations. | Wide privilege; consider host/external management instead. |
| `SYS_PTRACE` | Certain process tracing/debugging operations. | For controlled diagnostics with extra constraints. |
| `SYS_ADMIN` | Numerous system administration operations. | **Very broad**, not a "small key" to fix a failing command. |
| `MKNOD` | Create device nodes under additional conditions. | Still constrained by device cgroups and kernel checks. |

**Having a capability does not guarantee an action succeeds:** operations can still be blocked by UID/GID, seccomp, LSMs, namespaces, device cgroups, or host policy. On "Operation not permitted", identify which layer actually denied it before adding capabilities.

### Do not equate `--cap-add ALL` with `--privileged`

`--cap-add ALL` adds all capabilities supported by the runtime, whereas `--privileged` relaxes **even more mechanisms**: access to host devices and several isolation/protection policies are loosened as well. Neither is suitable as a default for apps handling untrusted input.

## 5. Seccomp and Mandatory Access Policies

### 5.1. Seccomp filters system calls

Seccomp (secure computing mode, typically via BPF filters) lets the Linux kernel decide whether to permit a system call based on a configured policy. Docker Engine on Linux normally applies a **default seccomp profile** to block unnecessary kernel operations.

You can specify a custom profile:

~~~bash
docker run --rm --security-opt seccomp=/path/to/profile.json \
  alpine:3.21 true
~~~

`/path/to/profile.json` is an illustrative path to a valid seccomp profile matching how Docker CLI/daemon loads profiles. **Do not run verbatim** without a vetted profile file. Allowing only a tiny syscall subset can prevent apps from starting or cause obscure errors because underlying libraries invoke many syscalls.

`--security-opt seccomp=unconfined` disables seccomp filtering for that container and widens the attack surface. Treat it strictly as a controlled diagnostic test, never as a default production "fix."

### 5.2. AppArmor, SELinux, and LSM

**Linux Security Modules (LSM)** enforce additional access policies. On configured hosts:

- **AppArmor** attaches a profile confining process actions; Docker can apply a default profile or a custom installed one.
- **SELinux** applies labels and type enforcement to processes/files, including mounted data when configured appropriately.

They operate **alongside** UID/GID, capabilities, namespaces, and seccomp. A file write may be denied even when UID looks sufficient because of host LSM policies.

Example referencing an AppArmor profile installed on the host:

~~~bash
docker run --rm --security-opt apparmor=my-docker-profile \
  alpine:3.21 true
~~~

`my-docker-profile` is an illustrative name requiring an existing, supported profile. SELinux is not active on every Docker host; mount labeling and related options must match your distribution and infrastructure policies.

### 5.3. `no-new-privileges`: blocking escalation via exec

~~~bash
docker run --rm --security-opt no-new-privileges:true \
  alpine:3.21 id
~~~

This setting tells the kernel not to grant the process or its children additional privileges via `execve`, such as setuid binaries or file capabilities that could otherwise elevate privileges. It **does not strip existing privileges**, turn root into non-root, or replace seccomp/LSM.

A hardened configuration typically **combines** controls: non-root execution, dropped unnecessary capabilities, appropriate seccomp/LSM profiles, `no-new-privileges`, and restricted mounts/devices.

## 6. `--privileged`: Why Convenient Yet Dangerous?

When a container fails due to permission errors, unvetted guides often suggest adding `--privileged`. However, that flag gives the container **very broad privileges**, including numerous Linux capabilities, access to many host devices, and relaxed protections compared to defaults.

**Scenario:** An app needs to read sensors over a USB serial port. Instead of running with `--privileged`, determine:

1. The specific host device (e.g., `/dev/ttyUSB0`) and required driver.
2. Device node permissions and which user/group can access it.
3. Whether mapping **that single device** with `--device` suffices.
4. Whether the container truly needs any extra capability once the right device is mapped.

Only specialized infrastructure workloads (such as tightly controlled host-management containers) ever justify broad privileges. Even then, treat such containers as high-privilege components with matching safeguards.

**Do not assume** every `--privileged` container immediately escapes to the host; the risk is that protective layers are severely weakened, making the impact of an application compromise far more severe.

## 7. Exposing Only the Host Devices the App Actually Needs

Ordinary containers see **a curated set of devices**, not the host's entire `/dev`. When an app needs a camera, USB serial adapter, measurement hardware, or GPU, identify the exact device and supported runtime mechanism.

### 7.1. Linux: mapping via `--device`

Assuming the host has serial device `/dev/ttyUSB0`:

~~~bash
# Example only: run only when this device actually exists on the host
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:rwm \
  --user 10001:10001 \
  my-serial-reader:1.0
~~~

General syntax is `--device=HOST_PATH:CONTAINER_PATH:PERMISSIONS`. `r`, `w`, and `m` correspond to read, write, and device-node creation permissions; actual access remains subject to Unix permissions, Linux capabilities, and kernel/LSM policies.

Here `my-serial-reader:1.0` is a fictional image name. **Running non-root is part of the solution**, yet you must also grant appropriate group/ACL rights so UID 10001 can open the device. Never `chmod 666` host devices broadly just to bypass permission errors.

### 7.2. Device cgroup rules for dynamic devices

When devices appear dynamically with varying major/minor numbers, Docker supports `--device-cgroup-rule` to specify access rules by device type, major, and minor:

~~~bash
# Illustrative syntax: 'c' = character device, 188 is an example ttyUSB major
docker run --rm --device-cgroup-rule='c 188:* rwm' alpine:3.21 true
~~~

**A device cgroup rule does not automatically create the device node inside the container.** You still need a mechanism for the container to see the node (e.g., creating the node appropriately or a configured mount), plus proper UID/GID permissions and security policies. Avoid wildcards broader than actually needed.

### 7.3. GPUs and specialized runtimes

For NVIDIA GPUs on compatible hosts, Docker provides:

~~~bash
# Use only after host drivers and NVIDIA Container Toolkit/runtime are installed
docker run --rm --gpus all COMPATIBLE_CUDA_IMAGE nvidia-smi
~~~

`COMPATIBLE_CUDA_IMAGE` is a placeholder for an image with compatible tools and libraries. `--gpus all` requests GPU allocation via runtime integration, not a guarantee every GPU/host supports it. When an app needs only one device, request the narrowest scope supported by drivers and platform.

If Docker Engine runs inside a VM (like Docker Desktop), device access also depends on **VM device passthrough**, not just Docker flags.

## 8. Bind Mounts, Volumes, and the Docker Socket: Paths to Host Data

### 8.1. Bind mounts can expose or alter host files

With a bind mount, a path on **the machine running the Docker daemon** becomes visible inside the container. Example on a Linux host:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/app-config,dst=/etc/app,readonly \
  alpine:3.21 ls -la /etc/app
~~~

Prerequisite: `/srv/app-config` must exist on the daemon host and Docker must have permission to access it. `readonly` makes the mount **read-only from the container's perspective**, fitting apps that read configuration without writing back to the host.

Mounting `src=/` read-write exposes the entire host root filesystem to container modifications subject to permissions. Restrict bind mounts to **exact required directories**, apply `readonly` whenever possible, and never store host secrets or keys in directories a container does not need to read.

Docker-managed volumes have their own lifecycle independent of containers. Volumes are convenient for persistent app data, yet **do not form a security isolation boundary by themselves**: any container permitted to mount the volume with matching UID/GID can read/write its contents.

### 8.2. The Docker socket is a high-privilege administrative interface

On many Linux hosts, Docker Engine listens on `/var/run/docker.sock`. Bind-mounting this socket into a container lets software inside issue requests to **the host's Docker API** whenever permissions allow accessing the socket.

Configuration pattern to flag during audits (illustrative only; **do not run in real environments**):

~~~text
--mount type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock
~~~

A program allowed to control the Docker daemon can typically create new containers, mount host filesystems, or request broader devices/privileges; thus Docker API access often equates to **high administrative power over the host**. That risk remains even if the current container runs non-root or with `--read-only`.

If a pipeline or application needs to build images, prefer **isolated builders/runners** and scoped endpoints matching organizational policy. Never mount the Docker socket into a web app processing untrusted input merely to "run one Docker command."

### 8.3. Read-only root filesystem and temporary write areas

Docker provides `--read-only` to block writes to the container's root filesystem layer:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 sh -c 'echo ok >/tmp/result; cat /tmp/result'
~~~

Here the program writes to `/tmp` because it is a **deliberately provisioned** tmpfs, while the root filesystem is read-only. `--read-only` does not make every volume, bind mount, tmpfs, or `/dev` resource unwritable; evaluate each mount individually.

Apps often need to write caches, PID files, Unix sockets, or logs to specific paths. Before enabling a read-only root filesystem, inventory exact writable paths and provision bounded volumes/tmpfs rather than reopening the entire filesystem.

## 9. Host Namespaces: Intentional Sharing or Broken Boundaries?

Docker normally isolates namespaces appropriately. Several runtime options allow **sharing host namespaces** for observability or system-level needs.

| Option | Main change | Risks and notes |
| --- | --- | --- |
| `--network=host` | Container uses the host's network namespace on supported platforms. | App can bind ports directly on the host; `-p` mappings do not apply as with bridge networking. |
| `--pid=host` | Container sees the host's PID space. | Can inspect host processes; signaling/access still depends on UID/capabilities/LSM. |
| `--ipc=host` | Shares the host's IPC namespace. | Can access host IPC resources subject to permissions. |
| `--uts=host` | Shares the UTS namespace such as hostname. | Reduces isolation of hostname and related UTS resources. |
| `--userns=host` | Uses the host user namespace per runtime policy. | Can negate user namespace remapping protections for that container. |
| `--cgroupns=host` | Uses the host cgroup namespace. | Alters visibility of the cgroup tree; does not replace system permissions. |

Several options behave or are supported differently on Docker Desktop, Windows containers, and rootless setups. Notably, `--network=host` on Linux gives the container no separate IP, risking port conflicts with host services and losing network-namespace isolation.

### Why visibility does not equal full control

For example, `--pid=host` lets `ps` inside a container list host processes. Sending signals or reading process memory still undergoes permission checks and security protections. Even so, sharing namespaces **widens the interaction surface**, so use them only when a workload genuinely requires it and has been reviewed.

## 10. Resource Limits and File Descriptors Are Also Part of Runtime Hardening

A buggy app can fork endlessly, exhaust RAM, or saturate host CPU. Combine resource caps with access restrictions:

~~~bash
docker run --rm \
  --cpus=0.5 \
  --memory=256m \
  --pids-limit=64 \
  --ulimit nofile=1024:2048 \
  alpine:3.21 sh -c 'ulimit -n; echo "configured"'
~~~

Meaning:

- `--cpus=0.5` requests CPU quota equivalent to roughly half a logical CPU.
- `--memory=256m` sets a cgroup hard memory limit; OOM may occur if exceeded and memory cannot be reclaimed.
- `--pids-limit=64` limits tasks (including threads as counted by the kernel) in the cgroup.
- `--ulimit nofile=1024:2048` configures process-level soft/hard file descriptor limits.

Cgroups and ulimits control **resource consumption**, not secret access, device access, or Docker API calls. An app can still cause logic bugs, hold locks, or make outbound requests even with CPU and RAM capped.

## 11. Practice Lab: Running a Least-Privilege Container

Goal: run a test container with a **non-root UID**, zero extra capabilities, privilege-escalation blocked, a read-only root filesystem, and writes permitted only in `/tmp`. No special hardware or host Docker socket required.

**Prerequisites:** Docker Engine running Linux containers; `alpine:3.21` pullable if absent. Commands use Bash `\` line continuation; in PowerShell, run on one line or use PowerShell line continuation. Run only on a Docker Engine you are authorized to manage.

### Step 1 — Run the test container

~~~bash
docker run -d --name runtime-guard-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  alpine:3.21 sleep 300
~~~

`sleep 300` keeps the container running long enough to inspect. Do not add `--privileged` or privileged mounts in this lab.

### Step 2 — Inspect configuration recorded by Docker

~~~bash
docker ps --filter name=runtime-guard-lab

docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} NetworkMode={{.HostConfig.NetworkMode}} PidsLimit={{.HostConfig.PidsLimit}}' \
  runtime-guard-lab

docker inspect --format \
  'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  runtime-guard-lab
~~~

Output typically shows `User=10001:10001`, `Privileged=false`, `ReadonlyRootfs=true`, `NetworkMode=none`, and `PidsLimit=64`. Docker stores these values in `HostConfig`, though **which controls are enforced by the kernel still depends on host/runtime support**. Verify inside the container when needed.

### Step 3 — Verify restrictions from inside

~~~bash
docker exec runtime-guard-lab sh -c 'id; grep "^Cap" /proc/self/status; echo ok >/tmp/check; cat /tmp/check'
~~~

`id` displays UID/GID; `Cap*` lines in `/proc/self/status` show the process's capability masks in hex. `/tmp` is writable because tmpfs is mounted there.

Try writing to `/etc`:

~~~bash
# "Read-only file system" error is the expected result
docker exec runtime-guard-lab sh -c 'echo invalid >/etc/runtime-guard-test'
~~~

The write must fail because the root filesystem is read-only. Do not change permissions on `/etc` or switch to root to "fix" this error: this failure is intentional policy enforcement.

### Step 4 — Clean up

~~~bash
docker rm -f runtime-guard-lab
~~~

Remove only the lab container. Never run broad cleanup commands like `docker system prune` in shared environments without verifying scope. This lab uses no volumes; data in tmpfs and the container's writable layer disappears when the container is deleted.

## 12. Equivalent Example with Docker Compose

Compose lets you declare runtime restrictions directly in service definitions. Here is an example suitable for lab testing:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "echo started; sleep 300"]
    user: "10001:10001"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    privileged: false
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m
    network_mode: "none"
    pids_limit: 64
    mem_limit: 128m
    restart: "no"
~~~

Assuming the file is saved as `compose.yaml`, run:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml exec worker id
docker compose -f compose.yaml down
~~~

`docker compose config` prints the resolved Compose configuration; `docker inspect` on the created container confirms what Docker Engine received. Supported configuration keys depend on Compose/backend versions; never assume every backend enforces identical policies.

### When a service genuinely needs a device in Compose

A service reading USB serial on a **Linux host that actually has the device** can declare:

~~~yaml
services:
  serial-reader:
    image: my-serial-reader:1.0
    user: "10001:10001"
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:rwm"
    privileged: false
~~~

This is illustrative. Before running, you need a real application image, the device node present on **the Docker daemon host**, matching Unix permissions, and an approved access policy. If group access is needed for the device, consider `group_add` with the actual host GID or appropriate udev/ACL rules; never assume a fixed GID across machines.

## 13. Troubleshooting Access Errors Without Opening Full Privileges

| Symptom | What to check | How to resolve |
| --- | --- | --- |
| Writing a file in container gets `Read-only file system` | `--read-only`, `readonly` mount option, temporary write paths. | Provision **targeted** tmpfs/volume for the path needing writes. |
| Writing a bind mount gets `Permission denied` | Process UID/GID, host ownership/ACLs, user namespace, LSM. | Check `id`, host permissions, mount labels; grant narrow permissions. |
| Privileged network command gets `Operation not permitted` | Linux capabilities, network namespace, seccomp/LSM. | Identify required syscall/operation; add minimal capability only if truly required. |
| `/dev/ttyUSB0` missing inside container | Device not mapped, missing on host, or device renamed. | Verify node on host, `--device`, hotplug handling, drivers. |
| Device exists yet app cannot open it | Node permissions, GID, device cgroup, seccomp, LSM, or driver. | Check each layer rather than jumping to `--privileged`. |
| Docker socket returns `permission denied` | Socket not mounted, UID lacks access, or daemon at another endpoint. | Redesign build/Docker orchestration; avoid exposing socket directly. |
| Container needs `--pid=host` to find processes | Isolated PID namespace; monitoring tool not designed for containers. | Reassess observability needs; consider host-level agent/tooling. |
| App needs to bind port 80 and fails | UID/capability, port already bound, or privileged port threshold. | Inspect logs, `ss` on host if appropriate, map a high port, or grant minimal capability. |
| Container stops from OOM or cannot spawn processes | Memory/PIDs cgroup, `ulimit`, parent cgroup limits. | `docker inspect`, `docker stats`, events, and kernel counters. |
| Policy works locally yet fails on another host | AppArmor/SELinux, kernel, rootless, Docker Desktop VM, different drivers. | Document host prerequisites, compare configs, and test on staging. |

Analysis workflow:

1. **Confirm target Docker Engine**: `docker context show` and `docker info` in multi-environment setups.
2. **Read effective configuration**: `docker inspect CONTAINER`, focusing on `Config.User` and `HostConfig`.
3. **Pinpoint the denied object**: file, device, network, system call, process, or resource limit.
4. **Inspect host policies**: UID/GID, user namespace, cgroups, LSM, device permissions, host mounts, Docker socket, and kernel logs.
5. **Make the smallest change possible** and re-verify both functionality and actual privilege scope.

Useful inspection commands:

~~~bash
docker inspect --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadOnly={{.HostConfig.ReadonlyRootfs}}' container-name
docker inspect --format 'Devices={{json .HostConfig.Devices}}' container-name
docker inspect --format 'Mounts={{json .Mounts}}' container-name
docker inspect --format 'SecurityOpt={{json .HostConfig.SecurityOpt}}' container-name
docker logs --tail 100 container-name
~~~

Inside a running container:

~~~bash
docker exec container-name id
docker exec container-name sh -c 'grep "^Cap" /proc/self/status'
~~~

`container-name` is a placeholder. Not every image includes a shell, `grep`, or diagnostic utilities; with distroless images, use external observability tools or a controlled debug workflow.

## 14. Designing Privilege Configuration Around a Threat Model

Not every service requires the same level of access. The table below is a starting point for analysis, **not a template to apply blindly**:

| Workload | Typically needs | Avoid or scrutinize carefully |
| --- | --- | --- |
| API/web service reading config and calling a database | Non-root user; network access only to dependencies; read-only config; bounded temporary write space. | `--privileged`, bind-mounting host root filesystem, Docker socket. |
| Queue worker | Dedicated user, required networks, volume only if stateful, RAM/PIDs quotas. | Sharing host namespaces without justification, write access to system directories. |
| Serial device reader service | Specific device and GID/ACL permissions; mount exact device. | Exposing entire `/dev` or `--privileged` just to read one device. |
| Host monitoring agent | Only the mounts, namespaces, APIs, and capabilities required for metrics. | Host write access when read-only suffices; unrestricted Docker socket mount. |
| Build/pipeline runner | Isolated builder/runner, per-job credentials, scoped registry access. | Mounting shared host Docker socket into untrusted jobs. |

A minimal configuration typically decides: **which user**, **which capabilities**, **which seccomp and LSM policies**, **which mounts**, **which networks**, **which devices**, and **what resource budgets**. Always verify Docker Engine permissions and host/VM trust boundaries too.

### Practical operational rules

- Pick images with an unprivileged user or apply `--user`; prepare matching file/volume ownership.
- Drop unneeded capabilities and add back only capabilities justified by concrete needs.
- Keep seccomp/LSM protections active; when customizing, test in staging and audit denials.
- Use read-only root filesystems with scoped tmpfs/volumes where supported.
- Minimize bind mounts, prefer read-only, and avoid placing credentials in overly broad paths.
- Expose only specific devices; handle hotplug safely on the host rather than exposing all devices.
- Avoid host namespaces and the Docker socket unless thoroughly reviewed and justified.
- Set CPU, RAM, PIDs, and ulimit bounds fitting actual load.
- Validate configurations on **the target Docker Engine**, as Docker Desktop, rootless setups, and Linux distros differ.

## 15. Reasoning Exercises

**Scenario A.** A container runs with `--user 10001:10001` yet has `/var/run/docker.sock` mounted with permission to connect. Can this container be considered safely confined because it is non-root?

*Hint:* No. Access to the Docker API can permit controlling the Docker daemon and host resources. A non-root identity inside the container does not eliminate administrative control through the socket if the process can use it.

**Scenario B.** An app needs to write temporary files to `/tmp` while the root filesystem is locked with `--read-only`. Which is better: removing `--read-only` or mounting tmpfs on `/tmp`?

*Hint:* Mounting size-bounded tmpfs at only the directory requiring writes preserves the benefits of a read-only root filesystem. Validate actual needs and cap storage size.

**Scenario C.** `/dev/ttyUSB0` was mapped into the container via `--device`, yet user 10001 still gets `Permission denied`. What are possible causes?

*Hint:* UID/GID lacks permission on the device node, missing GID/ACL, LSM, or device policy. Check each layer; `--privileged` is not the first answer.

**Scenario D.** A container has `--cap-drop ALL`. Does that guarantee it cannot read a secret file bind-mounted into the container?

*Hint:* No. File access still depends on UID/GID, mounts, and LSMs. If the file is mounted and the process has read permission, dropping capabilities does not hide the data.

**Scenario E.** A service needs 0.5 CPU and network connectivity to a database. Should `--network=host` be enabled to satisfy the CPU quota?

*Hint:* No. CPU quota is controlled by cgroups (`--cpus=0.5`), whereas network namespaces are an unrelated mechanism. Share host networking only for verified networking requirements.

**Scenario F.** `no-new-privileges` is enabled, yet the app already runs as UID 0 with broad capabilities. Does this option immediately strip all privileges?

*Hint:* No. It prevents gaining *additional* privileges via `execve`; it does not remove existing privileges. Configure UID/GID and capabilities independently.

## 16. Conclusion and Next Docker Topics

In Docker deployments, restricting privileges is a **layered design**: UID/GID and user namespaces govern identity; capabilities and `no-new-privileges` restrict special powers; seccomp/LSM constrain actions; mounts, devices, and networks/namespaces determine reachable host resources; cgroups/ulimits bound consumption.

Start from application needs, grant least privilege, verify results with `docker inspect` and logs, and adjust based on evidence. This approach yields safer container configurations, mitigates Dockerfile/image risks, and keeps services debuggable when running on Docker Engine or Docker Compose.

## Official References

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): overview of isolation boundaries, privileges, and secure operations.
- [Docker Docs — Runtime privilege and Linux capabilities](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities): `--privileged`, `--device`, `--cap-add`, and `--cap-drop`.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): system call filtering and default profile.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): running Docker daemon and containers as a non-root user.
- [Docker Docs — Isolate containers with a user namespace](https://docs.docker.com/engine/security/userns-remap/): mapping container UID/GIDs to the host.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host path semantics and read-only options.
- [Docker Compose file reference — Services](https://docs.docker.com/reference/compose-file/services/): `cap_drop`, `security_opt`, `devices`, `read_only`, and other service attributes.
