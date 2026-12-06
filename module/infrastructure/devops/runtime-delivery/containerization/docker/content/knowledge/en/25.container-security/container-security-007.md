# Risks of `--privileged`, Host Namespaces, and Attaching Host Devices

Docker containers typically share the **Linux kernel** with the machine running Docker Engine (or with Docker Desktop's Linux VM), while using multiple mechanisms to restrict what processes inside can see and do: namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux, user namespaces, filesystem permissions, and device limits.

Options such as `--privileged`, `--pid=host`, `--network=host`, `--ipc=host`, and `--device` are designed for **specialized system requirements**. Misusing them can turn an application bug or vulnerable image into the ability to read host data, interfere with host processes, inspect internal networking, manipulate physical devices, or control the Docker daemon.

The key is not to “ban every special option,” but to **understand precisely which protection layer is relaxed, the remaining scope of impact, and lower-privilege alternatives**. `--network=host` does not automatically make a container root on the host; conversely, mounting the Docker daemon socket into a non-privileged container can still carry massive host-control risk. You must evaluate the **combination of privileges**, never just a single flag.

This lesson belongs to the **Container Security** chapter of the Docker module, tying together Docker Engine architecture, networking, volumes, resource controls, Dockerfile, and Compose. It focuses on threat analysis, comparing privilege mechanisms, and inspecting applied configurations. **The labs run only standard and privilege-reduced containers**—never enabling privileged mode, sharing host namespaces, or passing through real devices.

> **Safety Boundary:** Dangerous examples are explicitly marked **DO NOT RUN** for configuration review recognition, not as privilege-escalation demos. Never test these flags on production Docker hosts. On Docker Desktop, “host” in many contexts primarily means the **Linux VM/daemon**, and physical host reachability depends on platform, version, and configuration.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why a container **is not a virtual machine with an independent kernel**, and how internal root differs from host root under isolation.
2. Specify the exact mechanisms expanded by `--privileged`: capabilities, seccomp, AppArmor/SELinux, host devices, and system mounts.
3. Distinguish `--network=host`, `--pid=host`, `--ipc=host`, `--uts=host`, `--cgroupns=host`, and `--userns=host`.
4. Understand `--device=HOST_PATH:CONTAINER_PATH:PERMISSIONS` including `r`, `w`, `m`, and why granting even a single device requires review.
5. Recognize the impact of mounting `/var/run/docker.sock`, `/`, `/proc`, `/sys`, or `/dev` from the host.
6. Use `docker inspect`, `docker info`, and `docker compose config` to inspect privilege configurations **without attempting exploitation**.
7. Propose **least-privilege** alternatives and build an exception-approval checklist for specialized workloads.

## 2. Which Layers Does Docker Use to Isolate Processes?

A process inside a container still invokes Linux kernel syscalls; Docker relies on multiple concurrent mechanisms to shrink the access surface:

| Protection Layer | Primarily Controlled Scope | Example When Relaxed |
| --- | --- | --- |
| **Namespaces** | View of process IDs, networking, IPC, UTS, cgroups, user IDs, and mount namespace | `--pid=host`, `--network=host`, `--ipc=host` |
| **Linux capabilities** | Splits root rights into kernel task groups that can be granted/dropped independently | `--cap-add=SYS_ADMIN`, `--cap-add=NET_ADMIN` |
| **Seccomp** | Restricts allowed syscall set | `--security-opt seccomp=unconfined` |
| **AppArmor/SELinux** | Mandatory access control via profile/labels where host supports | `--privileged`, unconfined profile, or disabled label |
| **Devices cgroup + device file permissions** | Which devices a container can access or create nodes for | `--device`, `--device-cgroup-rule`, `--privileged` |
| **Filesystem mounts** | Which data/paths appear inside the container and read/write rights | Sensitive host bind mounts, writable rootfs |
| **User namespaces** | Maps container UID/GID to host UID/GID | Disabling remapping on a container with `--userns=host` when applicable |
| **Cgroups** | Limits CPU, memory, PIDs, I/O, and other resources | No limits set or granting host cgroup administration |
| **Docker daemon API** | Who can create containers, mount host paths, alter networks, and manage images | Bind-mounting Docker socket; overly broad `docker` group grants |

```mermaid
flowchart TD
    A["Buggy app / library<br/>inside container"] --> NS["Namespaces<br/>isolate visibility"]
    A --> CAP["Capabilities<br/>limit privileged ops"]
    A --> SYS["Seccomp / AppArmor / SELinux<br/>reduce syscalls and accessible resources"]
    A --> FS["Filesystem / devices / socket<br/>limit reachable objects"]
    NS --> K["Linux kernel and host/VM resources"]
    CAP --> K
    SYS --> K
    FS --> K
    P["privileged / host namespaces / devices"] -. "Expands or bypasses some barriers" .-> K
```

**Each layer solves a different piece.** A container can run as UID 0 in its own namespace yet remain constrained by its capability bounding set, seccomp, AppArmor/SELinux, and device cgroup. Conversely, setting `USER 10001` does not secure a container if it is handed a Docker socket with daemon admin rights.

### 2.1. Do Not Confuse Isolation with Docker Admin Rights

On traditional rootful Docker Engine, anyone permitted to call the Docker daemon API can usually create workloads with host path mounts and custom isolation levels. Permission to run `docker` **must not be treated as a benign non-sensitive group right**. Securing the Docker socket, CI runners, and registry credentials is integral to container security design.

Rootless Docker and user namespace remapping can narrow host-level blast radius, yet **never turn a privileged setup into a harmless one**: you must still audit daemon scope, devices, mounts, networking, and operator rights.

## 3. `--privileged`: Why Is It the Most Dangerous Exception?

Per Docker CLI behavior, `--privileged` grants the container an extremely broad privilege scope, including:

- **All Linux capabilities** instead of the reduced default capability set.
- **Access to all host/daemon environment devices** instead of a narrowly provisioned device list.
- Disabling the **default seccomp profile** and **default AppArmor profile**, as well as disabling SELinux process labeling per Docker's implementation on the target host.
- Mounting certain system filesystems like `/sys` and cgroup mounts **read-write** in supported Docker contexts.

These changes weaken multiple defense layers simultaneously. They **do not necessarily grant absolute power on every OS**: rootless daemons, user namespaces, Docker Desktop's VM, hypervisors, or extra kernel policies may still impose limits. Nevertheless, on a rootful Linux Docker daemon, this is a very high-risk exception approaching direct host-level execution power.

```mermaid
flowchart LR
    NORMAL["Default container<br/>Namespaces + restricted capabilities<br/>Seccomp + LSM + device rules"]
    NORMAL -->|"Add --privileged"| PRIV["Extended-privilege container<br/>All capabilities, host devices<br/>relaxed seccomp/LSM, sysfs/cgroups"]
    PRIV --> RISK["App bug / malicious image<br/>can impact host/VM more broadly"]
    NORMAL -.-> ALT["Replace with specific rights<br/>needed capability or device<br/>with audit and expiry"]
```

### 3.1. A Configuration That Must Be Flagged Red in Review

```yaml
# ILLUSTRATION OF RISKY CONFIG ONLY - DO NOT DEPLOY.
services:
  diagnostic:
    image: example/diagnostic:review-only
    privileged: true
```

You do not need to run this example to recognize the risk. Seeing `privileged: true` is immediate grounds to demand answers: **why are all capabilities and all devices required, for how long, on which host, who approved it, and are lower-privilege alternatives possible?**

**Never enable privileged mode to silence an uninvestigated `Operation not permitted` error.** The cause might be one blocked syscall, file permissions, a missing device mount, userns mapping, or wrong app user. Turning on all privileges may hide the symptom while turning a configuration issue into a security hole.

### 3.2. Excuses Operations Teams Commonly Cite

| Stated Reason | Why Enabling All Privileges Is Overly Broad | Better Approach |
| --- | --- | --- |
| “Need to modify network interfaces” | Needs network management, not every device and every kernel capability | Evaluate a dedicated agent, grant only needed capability, scope network namespace |
| “Need GPU/USB/serial” | Only needs a specific hardware device | Use `--device`, GPU runtime/CDI, or supported device plugins scoped per device |
| “Need host metrics” | Many metrics are accessible via read-only APIs or cgroups | Collect via a controlled host agent or metrics endpoint rather than privileged mode |
| “Need to build images” | Docker builds do not inherently require privileged containers | Use BuildKit/rootless builders/managed build services |
| “Need to debug another container” | Granting whole-host access to inspect one workload is excessive | Authorized `docker logs`, `inspect`, `exec`, or controlled debug images |
| “It's only CI” | CI routinely processes untrusted source code alongside secrets, making it a prime isolation target | Ephemeral isolated runners, build sandbox policies, minimal daemon privileges |

Even when a valid use case exists, **privileges must be a documented exception**, never a default flag across manifests.

## 4. Linux Capabilities and Security Profiles: Stepping Stones Between “None” and “All”

Docker by default retains a subset of capabilities needed for basic operations while dropping many sensitive rights. These flags adjust privileges **by need**:

```text
--cap-drop=ALL               # Drop all capabilities from the container.
--cap-add=NET_BIND_SERVICE  # Illustrates adding one specific capability.
--security-opt no-new-privileges:true
```

These are **option snippets for recognition**, not a mandatory combination for every image. `--cap-drop=ALL` can break apps needing system privileges; test each workload.

| Capability or Policy | Granted / Restricted Ability | Risk When Misgranted |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Allows binding privileged ports when required by kernel | Narrower than `NET_ADMIN`/`SYS_ADMIN`; still verify real need |
| `NET_ADMIN` | Administers network interfaces/routing/firewalls within permitted namespace | If paired with **host network namespace**, impact can hit the host network |
| `SYS_ADMIN` | Very wide kernel admin set, including many mount/admin ops | Especially dangerous combined with host mounts/namespaces |
| `SYS_PTRACE` | Permits certain process inspection/control actions per policy | Risk to process memory/data when sharing PID namespace |
| `SYS_MODULE` | Kernel module operations under suitable conditions | Unsuitable for ordinary business applications |
| `DAC_READ_SEARCH`, `DAC_OVERRIDE` | Relaxes filesystem discretionary access control checks | Amplifies damage if sensitive host paths are mounted |
| Default seccomp | Blocks/restricts many dangerous syscalls | Disabling expands syscalls exploitable by apps/vulnerabilities |
| AppArmor/SELinux | Restricts actions via profiles or labels on supported hosts | Dropping profile/labels removes a substantial barrier |
| `no-new-privileges` | Prevents gaining additional privileges via certain exec paths | **Does not revoke** existing capabilities or isolate the Docker socket |

**Granting a single capability is not automatically safe.** For instance, `NET_ADMIN` inside a private network namespace has a very different blast radius from `NET_ADMIN` when sharing the **host network namespace**. Always evaluate **capabilities + namespaces + filesystem/device access + seccomp/LSM** together.

### 4.1. Should Seccomp, AppArmor, or SELinux Be Disabled for Debugging?

Never make `seccomp=unconfined` or `apparmor=unconfined` your first step. Docker's default seccomp profile blocks syscalls unneeded by most workloads, and LSMs enforce complementary access boundaries.

A sound workflow when an app is blocked:

1. Read the exact error and syscall/resource the app requires.
2. Check kernel, Docker Engine, runtime, and active profile.
3. Evaluate removing that privilege requirement or moving it to a separate host agent/service.
4. If genuinely needed, author a **narrow custom profile**, test in an environment free of sensitive data, and review before granting.
5. Document owner, scope, expiry/review date, and fallback path to the default profile.

**Privilege-reduction policies must be verified against live config and behavior**, not just image names or a “secure” checkbox.

## 5. Host Namespaces: Sharing Individual Views, Not a Global Switch

Linux namespaces stop a default container from directly seeing or affecting resources in other namespaces. Docker allows dropping **specific** boundaries using runtime flags.

| Docker Option | Shared Namespace/Function | Prominent Risk Impact | What Does NOT Happen Automatically |
| --- | --- | --- | --- |
| `--network=host` | Host's network namespace/stack | Reaches host listeners/routes, can bind host ports, increases traffic visibility per rights | Does not automatically grant full host capabilities or root filesystem |
| `--pid=host` | PID namespace | Sees host process IDs; increases metadata collection and signaling/ptrace risk if other rights allow | Does not automatically allow signaling or reading memory of every process |
| `--ipc=host` | IPC namespace | IPC objects and shared memory in the namespace may be exposed/affected per permissions | Does not bypass POSIX permissions or capability checks |
| `--uts=host` | UTS namespace | Shares hostname/domain name; with capabilities, can alter host-namespace names | Does not expose host filesystem/network/PIDs |
| `--cgroupns=host` | Cgroup namespace | Exposes host cgroup paths/layout; higher risk if combined with writable cgroup mounts/capabilities | Does not automatically grant write access to all cgroups |
| `--userns=host` | User namespace | On daemons using userns remapping, bypasses safe UID/GID remapping for that container | Does not remove seccomp/LSM/device restrictions |

**Host namespaces do not equal host root.** Yet every removed boundary exposes more data and objects to the process. Paired with matching capabilities, file permissions, or host mounts, impact can escalate sharply.

### 5.1. `--network=host`: Losing an Isolated Network Namespace

In host networking mode:

- The container uses the corresponding host network stack; on Linux Engine, it receives no separate IP on the user-defined bridge.
- `-p`, `--publish`, and `-P` **have no effect**, and Docker warns that published ports are ignored.
- A server binding `0.0.0.0:8080` can directly claim host port 8080 if free and allowed by policy.
- `localhost` inside a container sharing this namespace has a different meaning from normal bridge containers; reaching host-local services becomes an exposure point to control.
- Compose's default bridge service-name DNS (like `PROJECT_default`) does not apply if a service uses `network_mode: host`.

```mermaid
flowchart LR
    subgraph HOST["Host network namespace (Linux Engine)"]
      H["Host services<br/>127.0.0.1:PORT"]
      C["Container using host network<br/>no separate bridge endpoint"]
      P["Host ports and interfaces"]
      H --- C
      C --- P
    end
    BR["Normal bridge container<br/>isolated network namespace"] -. "Via routing/publishing/policy" .-> HOST
```

Security-wise, this flag **does not automatically grant `CAP_NET_ADMIN`**. Yet if a container uses both `--network=host` and network admin rights, network operations can affect the host's network stack. It can also reach services bound solely to host loopback that were never meant for application containers.

**Platform differences:** Host networking on Linux Engine differs from Docker Desktop: Docker Desktop supports it only conditionally per version/feature with network-layer limitations. Rootless mode also varies by version and RootlessKit. Read documentation for **your exact daemon/platform** before assuming a port or interface is genuinely shared.

### 5.2. `--pid=host`: Seeing Host Processes Does Not Mean Controlling All of Them

A container sharing the PID namespace sees host process IDs. Even so, `kill`, `ptrace`, and `/proc/<pid>` access remain governed by UID, capabilities, LSMs, and kernel policies.

Risks to evaluate:

- Harvesting process names, command-line arguments, or metadata that may leak secrets, depending on `/proc` permissions.
- Accidentally acting on wrong processes if an app/script confuses host PIDs.
- Amplified impact when combined with `SYS_PTRACE`, `SYS_ADMIN`, matching root privileges, or host `/proc` mounts.
- Harder incident triage when workload and system processes share the same PID namespace.

If the goal is merely observing CPU/RAM/container processes, prefer the Docker API, metrics exporters, cgroups, or monitoring tools with **scoped read-only permissions**.

### 5.3. `--ipc=host`: Shared Memory and IPC Objects

The IPC namespace covers System V IPC and namespaced shared-memory mechanisms. With `--ipc=host`, the workload can inspect or interact with IPC objects in the host namespace **when permission checks permit**.

Risks include shared-memory data leakage, key/identifier collisions, IPC resource tampering, and heightened risk with capabilities like `IPC_OWNER`. When two containers simply need data exchange, prefer sockets/network APIs or **container-specific** IPC sharing rather than bringing in the entire host IPC namespace.

### 5.4. `--uts=host`, `--cgroupns=host`, and `--userns=host`

`--uts=host` lets a container share the host's UTS hostname/domainname. That alone does not grant permission to change the host's name; changes remain kernel-checked. Yet paired with suitable capabilities, an unintended program could alter names shared across the host.

`--cgroupns=host` affects visibility of cgroup paths; paired with writable cgroup mounts, impact can extend beyond the container. **Distinguish visibility from writability**: seeing cgroup paths does not mean permission to change other services' limits.

`--userns=host` requires special scrutiny when the Docker daemon runs `userns-remap`: it can disable remapping that container's root to an unprivileged host UID. **Rootless Docker** differs from a rootful daemon with `userns-remap`; never apply one generic “host root” conclusion across platforms.

## 6. `--device`: Granting Only Needed Devices Still Requires Sensitive Review

Docker lets you pass a host device into a container without turning on `--privileged` for everything. Common syntax:

```text
--device=HOST_DEVICE:CONTAINER_DEVICE:PERMISSIONS

PERMISSIONS characters:
  r = read
  w = write
  m = mknod (create device node)

If PERMISSIONS is omitted, Docker typically grants rwm.
```

These are **permissions in the device access policy**, not a stamp saying “the device is safe.” Actual device access also depends on device node permissions, capabilities, user/group, kernel drivers, device interface behavior, and host device management.

### 6.1. Even One Device Can Open a Path to Sensitive Resources

| Illustrative Device Type | Common Legitimate Need | Risk to Review |
| --- | --- | --- |
| `/dev/ttyUSB0` | Reader / serial device | Issuing hardware control commands, reading sensor data or hardware config |
| `/dev/dri/renderD128` | Graphics/compute acceleration on matching devices | Driver attack surface, GPU data isolation, device permissions |
| `/dev/kvm` | Controlled VM-creating workloads | Expanded interaction with kernel virtualization interfaces |
| Block devices like `/dev/sdX` | Specialized storage administration | **Extremely dangerous**: raw read/write access to host data/partitions |
| Dynamically assigned device groups | USB/hotplug devices | Class/major/minor rules may cover more devices than intended |

Even `:r` (**read-only** at the device cgroup) can cause **data leakage** if the device carries sensitive data. Conversely, `:w` on control devices can alter hardware state. Never expose block devices containing host data to normal application containers.

### 6.2. Reviewable Configuration Example (Do Not Run)

```yaml
# CONFIGURATION EXAMPLE FOR REVIEW ONLY, DO NOT UP.
services:
  sensor-reader:
    image: example/sensor-reader:review-only
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:r"
```

Before approving `devices` in a real project, confirm:

1. Does the device match the exact serial/path/identity intended? Names like `/dev/ttyUSB0` can shift across reboots/replugs.
2. Does the app truly need only `r`, or does the protocol require bidirectional I/O? Overly narrow rights break the app; overly broad rights let the device be mutated unexpectedly.
3. Is there an alternative via a **host agent/serial gateway** exposing a narrow API instead of direct device passthrough?
4. Are device node owner/group permissions managed via host/udev policy? Avoid solving this with `--privileged`.
5. Does the device expose personal data, key material, firmware update interfaces, or operational disruption risks?
6. Are tenant/host boundaries, auditing, hotplug policies, rollback, and post-task revocation defined?

### 6.3. `--device-cgroup-rule` and Broad `/dev` Access

`--device-cgroup-rule` creates device access rules by type/major/minor, useful for dynamically created devices. However, if a pattern spans a wide class of devices, **its scope can be far broader than an explicit `--device`**.

Similarly, bind-mounting the entire host `/dev` into a container to “avoid listing individual devices” **is not a safe default**. A file/device-node bind mount and a device cgroup allowance are distinct layers; mounting `/dev` does not automatically grant all device permissions in the kernel. Yet exposing device nodes alongside capabilities and other rights still significantly expands the attack surface.

For GPUs, depending on runtime/platform, use `--gpus`, CDI/device plugins, or supported Compose capabilities. Review device counts, runtime capabilities, and job isolation; **`--gpus all` is not always least privilege**.

## 7. Docker Socket and Host Mounts: High-Risk Paths Even Without `--privileged`

Another high-risk pattern is granting an app access to the **Docker daemon socket**, typically `/var/run/docker.sock` on Linux. On a rootful Docker daemon, this API can create containers, mount host filesystems, and manage workloads, volumes, and networks. If an untrusted process can use the socket, **impact can approach full daemon/host control**.

```text
# FOR ANTI-PATTERN RECOGNITION IN REVIEW ONLY:
# NEVER MOUNT THE DOCKER SOCKET INTO WEB APPLICATIONS.
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

**Crucially:** changing the mount to `:/var/run/docker.sock:ro` **does not make the Docker API read-only**. A Unix socket still accepts API protocol requests as long as the process can connect and the daemon accepts them. Read-only bind mounts restrict filesystem operations on the mount path, **not HTTP/API method permissions**.

| Host Mount / Channel | Primary Risk | Principle |
| --- | --- | --- |
| `/var/run/docker.sock` | Control over Docker daemon; spawning broad-privilege workloads/mounts | Never mount into apps not needing daemon admin |
| `/:/host` | Exposes host filesystem, especially if writable | Never mount the host root into ordinary workloads |
| Host `/proc` | Exposes process/kernel metadata; impact depends on perms/caps | Use narrow metrics APIs; avoid mounting unnecessarily |
| Host `/sys` | Exposes sysfs, potentially kernel/device controls if writable | Mount only specific paths, read-only if sufficient, review drivers |
| Host `/dev` | Exposes device nodes, hardware, and device cgroup concerns | Grant exact devices via dedicated mechanisms |
| Host credentials or config dirs | Leaks secrets, SSH keys, cloud credentials | Use scoped secrets/APIs; never mount home/root dirs |

**`read_only: true` on the container root filesystem does not block writes to a writable bind mount**. Likewise, `no-new-privileges` does not stop an app from using the Docker socket if it already has permission to connect to it.

### 7.1. Pitfalls with Automated Agents, CI, and Untrusted Compose Files

A Compose file pulled from a repository/PR is **privileged input**: `privileged`, `devices`, `volumes`, `network_mode: host`, `pid: host`, or an unfamiliar image can alter execution privileges. Reviewers must inspect the **merged/interpolated Compose model**, not merely the base YAML file.

For CI running untrusted branch code, never attach a high-privilege daemon socket or production secrets to the runner merely for build convenience. Use build sandboxes/isolated runners, strict permission policies, and artifact provenance. **A compromised pipeline can cause host damage even inside a non-root container** if privileged sockets/credentials were handed over.

## 8. Threat Matrix: Which Privilege Combinations Escalate Risk?

| Configuration / Combination | Potentially Affected Assets | Attention Level | Conditions / Notes |
| --- | --- | --- | --- |
| Default container, no host mounts | Workload/container resources | Still requires control | Shared kernel and app bugs remain possible |
| `--privileged` | Host/VM devices, kernel-facing interfaces, processes/resources | **Very high** | Multiple isolation layers relaxed simultaneously |
| `--network=host` | Host network stack, ports, localhost services | High depending on service surface | Does not grant host root; jumps if `NET_ADMIN` added |
| `--pid=host` | Process metadata and process interaction if other rights allow | High on hosts with sensitive data | Signaling/ptrace still subject to access checks |
| `--ipc=host` | IPC/shared memory objects | Depends on data/permissions | Easy to overlook in reviews |
| `--device` on host block device | Host data/partitions | **Very high** | Even read access can leak contents |
| `--device` for serial/GPU | Firmware, sensor/GPU runtime | Depends on device and driver | Requires host/udev and isolation policies |
| Accessible Docker socket | Docker daemon and other workloads | **Very high** on rootful daemon | Sensitive even without `--privileged` |
| `--pid=host` + `SYS_PTRACE` | Process memory/debug surfaces | Very high if permissions align | LSM/UID can still constrain |
| `--network=host` + `NET_ADMIN` | Host network configuration | Very high if runtime permits | Combination amplifies impact beyond either flag alone |
| Writable host root bind + matching UID/caps | Host files and secrets | Very high | Does not require privileged |
| `--userns=host` when daemon has `userns-remap` | Reduces UID/GID isolation | High per process/mount rights | Distinct from rootless daemon |

Assess along **image/code trust**, **granted privileges**, **reachable host assets**, **lifetime**, and **monitoring/revocation capability**. Two containers with the exact same flag carry vastly different risks if one sits on an isolated dev laptop and the other sits on a multi-tenant host holding production credentials.

## 9. Safe Lab: Observing Defaults vs. Least Privilege

**Objective:** Inspect Docker/namespace/capability state of a standard container versus a privilege-reduced container, **without running `--privileged`, without `host` namespaces, without passing `--device`, and without mounting the Docker socket**.

The lab uses two BusyBox containers prefixed `sec-lab-` to avoid colliding with real resources. Run only on an authorized lab Docker daemon.

### 9.1. Inspect Daemon and Environment Before Creating Containers

```bash
docker version
docker context show
docker info --format 'CgroupVersion={{.CgroupVersion}} SecurityOptions={{json .SecurityOptions}}'

# Are lab names already in use?
docker ps -a --filter name=sec-lab-
docker network ls --filter name=sec-lab-
```

`docker context show` helps prevent accidentally targeting a remote or production daemon. `.SecurityOptions` indicates whether the host reports seccomp, AppArmor, SELinux, userns/rootless, or other policies. **Do not assume from output alone that every mechanism is flawlessly enforced**; still inspect kernel and runtime policies.

If lab names collide with someone else's objects, **rename them consistently across all commands**—never delete containers/networks you do not own.

### 9.2. Run a Default Container

```bash
docker run -d --name sec-lab-default busybox:1.36 sleep 3600

docker inspect --format \
  'name={{.Name}} privileged={{.HostConfig.Privileged}} net={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}}' \
  sec-lab-default

docker exec sec-lab-default sh -c \
  'id; grep -E "^(CapEff|CapPrm|CapBnd|NoNewPrivs):" /proc/self/status'
```

The default container **is not privileged**. On a rootful Linux Engine, BusyBox typically runs as UID 0 *inside the container* with a restricted capability set. `CapEff`, `CapPrm`, and `CapBnd` in `/proc/self/status` display capability bitmasks for the current process, **not a named list of host permissions**.

**Never try accessing sensitive files or running destructive operations to prove missing privileges.** Inspecting configuration with `docker inspect` and reading process state is sufficient.

### 9.3. Run a Lower-Privilege Container

Create a dedicated internal user-defined bridge network for the lab:

```bash
docker network create --driver bridge --internal sec-lab-private

docker run -d --name sec-lab-hardened \
  --network sec-lab-private \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 sleep 3600
```

Purpose of each flag:

| Flag | Restriction/Assumption | Note |
| --- | --- | --- |
| `--network sec-lab-private` | Attaches to a dedicated managed bridge network | `--internal` restricts external routing from this network; not a complete firewall |
| `--user 10001:10001` | Avoids running process as container root UID | Requires matching image/file permissions |
| `--read-only` | Read-only root filesystem | Does not make other bind/volume mounts read-only |
| `--tmpfs /tmp:...` | Dedicated size-bounded scratch space | Tmpfs is memory-backed; data is lost on stop |
| `--cap-drop ALL` | Drops capabilities | Can break specialized services |
| `no-new-privileges:true` | Prevents kernel-supported exec privilege escalation | Does not revoke pre-existing privileges |
| `--pids-limit 64` | Caps task count via pids controller | Do not blindly apply 64 to multithreaded JVMs/services |
| `--memory 128m` | Caps cgroup memory where supported | Not guaranteed sufficient for every workload |

**This configuration fits a simple `sleep` process.** A real app may need sockets, caches, init processes, DNS, or different file permissions; hardening must be tested for functionality, performance, and lifecycle rather than copied blindly.

### 9.4. Read Privilege Configs from Docker Inspect

```bash
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} net={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  sec-lab-hardened

docker inspect --format '{{json .HostConfig.Devices}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.CapAdd}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.CapDrop}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.SecurityOpt}}' sec-lab-hardened
docker inspect --format '{{json .Mounts}}' sec-lab-hardened
```

Expected: `Privileged=false`, no host devices explicitly declared in `.HostConfig.Devices`, `CapDrop` containing `ALL`, `no-new-privileges` present, and a tmpfs mount. Some fields may appear as `null`, empty, or defaults depending on API/Engine. **Never treat an absent field as complete safety**; cross-check Compose/Docker CLI, daemon security, and live mounts/capabilities.

### 9.5. Observe Process and Filesystem with Harmless Probes

```bash
docker exec sec-lab-hardened sh -c \
  'id; grep -E "^(CapEff|CapPrm|CapBnd|NoNewPrivs):" /proc/self/status'

docker exec sec-lab-hardened sh -c \
  'echo temporary-ok > /tmp/check.txt && cat /tmp/check.txt'

# Attempt a harmless new file write into the read-only root filesystem.
docker exec sec-lab-hardened sh -c \
  'if touch /etc/sec-lab-write-test 2>/dev/null; then echo "unexpected-write"; else echo "read-only-rootfs-works"; fi'
```

Expected: writing in `/tmp` succeeds due to the writable tmpfs; creating a new file in `/etc` fails due to read-only rootfs and non-root permissions. **Never delete real security files, read secrets, or probe host devices.**

### 9.6. Inspect Network Namespace Without Sharing Host Namespace

```bash
docker exec sec-lab-default readlink /proc/self/ns/net
docker exec sec-lab-hardened readlink /proc/self/ns/net
docker exec sec-lab-hardened readlink /proc/self/ns/pid

docker network inspect sec-lab-private
```

`readlink` typically returns namespace identifiers like `net:[NNNN]`. Separately created containers show distinct namespace IDs. This confirms isolation at an informational level, **not proof against all kernel vulnerabilities**. On Docker Desktop, identifiers belong to the Linux VM, not the Windows/macOS kernel.

### 9.7. Clean Up Lab Resources

```bash
docker rm -f sec-lab-default sec-lab-hardened
docker network rm sec-lab-private
```

Remove **only the objects you created**. Never run `docker system prune`, remove another project's containers/networks, or escalate Docker rights just to clean up.

## 10. Docker Compose: Audit Manifests Before Running `up`

Compose supports equivalent privileged declarations to the CLI: `privileged`, `pid`, `network_mode`, `ipc`, `uts`, `userns_mode`, `devices`, `cap_add`/`cap_drop`, `security_opt`, and `volumes`.

A manifest **solely for reviewing dangerous configurations**:

```yaml
# DO NOT RUN, DO NOT ATTACH REAL DEVICES:
services:
  risky-maintenance:
    image: example/maintenance:review-only
    privileged: true
    pid: host
    network_mode: host
    ipc: host
    # Adding host paths/devices here compounds risk further.
```

You do not need to run `docker compose up` to catch flags requiring approval. A review workflow should run `docker compose config` on trusted files and **inspect fields after Compose merge/interpolation**, paying attention to env vars, overrides, and file-referencing fields.

### 10.1. Reduced-Privilege Compose Template for a Simple Service

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,noexec,size=16m,mode=1777
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 128m
    networks:
      - task_net

networks:
  task_net:
    driver: bridge
    internal: true
```

This sample omits `privileged`, `pid: host`, `network_mode: host`, `ipc: host`, `devices`, and Docker socket mounts. `worker` merely runs `sleep`; **it does not represent a complete production app**.

Inside the directory holding this Compose file for practice:

```bash
docker compose -p sec-lab-compose config
docker compose -p sec-lab-compose up -d
docker compose -p sec-lab-compose ps

# Verify live state once the container exists.
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} pid={{.HostConfig.PidMode}} net={{.HostConfig.NetworkMode}}' \
  "$(docker compose -p sec-lab-compose ps -q worker)"

docker compose -p sec-lab-compose down
```

Use a dedicated project name; never pass `down -v` or `--remove-orphans` on shared hosts. **When moving to a real image**, test file permissions, DNS, certificates, outbound needs, startup/healthchecks, and shutdown. Not every app works under `cap_drop: [ALL]` or `read_only: true` unmodified.

### 10.2. Security Reviews Must Inspect Overrides and Merged Configs

Within a single project, multiple Compose files can override/merge settings. For example:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

This is **illustrative syntax**—run only if both files genuinely belong to your project. Never assume the base file looks “safe” so the merged result is safe; an override can inject `privileged: true`, `devices`, or a Docker socket mount. **Only run configs from trusted sources**; even Compose's config-parsing step can read host files via file-referencing directives.

## 11. Least-Privilege Alternatives by Use Case

| Real Requirement | Do Not Default To | Lower-Privilege Approach |
| --- | --- | --- |
| Ordinary web/API app | `--privileged`, `--network=host` | User-defined bridge, publish only needed ports, auth/TLS, non-root |
| HTTP service needing port 80/443 | Full privileged to bind low port | Reverse proxy/ingress or high container port; evaluate minimal capability only if needed |
| Collecting CPU/memory metrics | `--pid=host` + `--privileged` | Metrics API, scoped exporter, managed host agent |
| Network troubleshooting | `--network=host` and `NET_ADMIN` by default | Test from the target container network, `docker network inspect`, scoped debug sidecar |
| Host firewall manipulation | Putting normal app in host network + `NET_ADMIN` | Dedicated host service, clear role/policy, change review |
| Accessing one USB/serial device | `--privileged` or mounting all of `/dev` | Specify exact device and permissions; consider a host gateway API |
| GPU/accelerator | Granting all devices reflexively | GPU runtime/CDI/device plugin with approved GPU/instance |
| Workload sharing data | Mounting `/:/host` writable | Named volumes, bind-mount exact needed folder, `:ro` where possible |
| CI building images | Attaching rootful Docker socket to untrusted jobs | Isolated runners, managed rootless BuildKit/builders, provenance |
| Process debugging | `--pid=host` + `SYS_PTRACE` for all jobs | `docker logs/inspect/exec`, workload-scoped profiling, time-limited access |
| Container needing config files | Host root bind or secrets baked in image | Compose configs/secrets with narrow read permissions |

No single configuration fits every app. **Minimal sufficient privilege, verified by testing with clear expiration** is the target.

### 11.1. When Is an Exception Acceptable?

For instance, a node-management agent may need host namespace visibility, a virtualization workload may need `/dev/kvm`, or a hardware vendor may require specific driver access. A valid exception needs at least:

1. **Purpose:** which capability is impossible under default policy?
2. **Exact privileges:** which exact namespace/device/capability/path is required?
3. **Involved assets:** which secrets, devices, processes, networks, or data volumes could be impacted?
4. **Deployment bounds:** dedicated nodes only, isolated accounts/runners, expiration, and matching monitoring.
5. **Evidence:** minimal-privilege test results, security review, and vendor documentation.
6. **Revocation/rollback:** who is authorized to revoke the exception, swap images, rotate credentials, or isolate nodes?

Without an owner and expiry/review date, a temporary debug exception easily persists as a privileged production configuration for years.

## 12. Observing and Inspecting an Existing Container (Read-Only)

Before changing configurations, gather evidence from the **right Docker daemon** and **right container**. Only run inspect commands on workloads you are authorized to examine.

```bash
docker context show
docker ps -a

# Replace CONTAINER_NAME with the container under inspection.
docker inspect --format \
  'privileged={{.HostConfig.Privileged}}' CONTAINER_NAME

docker inspect --format \
  'network={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}} uts={{.HostConfig.UTSMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  CONTAINER_NAME

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security={{json .HostConfig.SecurityOpt}}' \
  CONTAINER_NAME

docker inspect --format '{{json .HostConfig.Devices}}' CONTAINER_NAME
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

**Interpreting output:**

- `privileged=true` signals an exception requiring strict review.
- `NetworkMode=host`, `PidMode=host`, `IpcMode=host` reveal shared namespaces; empty fields can indicate defaults.
- `Devices` lists explicitly declared device mappings; **never rely on this array alone** when `Privileged=true`.
- `Mounts` must be audited for **Source → Destination → RW**; watch for Docker sockets, host root/sys/proc/dev paths, or sensitive data.
- `CapAdd`, `CapDrop`, `SecurityOpt` show requested settings; combine with actual process capabilities, LSM policy, and daemon environment.
- For Compose-managed containers, compare against `docker compose config`; manual runtime changes do not update manifests.

**Never paste secrets from inspect into public logs.** `docker inspect` can reveal environment variables, mount sources, labels, and sensitive config data. Extract only fields needed for security review.

## 13. Troubleshooting: Do Not Fix Errors with Privileged Reflexively

| Symptom | Possibilities to Check | Safe Direction |
| --- | --- | --- |
| `Operation not permitted` running app | Missing capability, seccomp/LSM, UID permissions, or incompatible syscall | Identify syscall/resource, apply narrow rights or redesign |
| `Permission denied` on device | Device node perms/group, device cgroup, or SELinux/AppArmor | Target exact device, check host udev/policy; avoid privileged |
| `/dev/ttyUSB0` not found | Device absent on **daemon host/VM**, wrong path, or hotplug | Verify hardware on target host, device identity, runtime support |
| Used `:r` yet app still fails | App needs write/ioctl/driver access | Review real protocol; do not blindly grant `rwm` |
| `-p` fails to publish under host networking | `--network=host` ignores publish | Use bridge + `-p` or redesign host networking |
| Enabled `--pid=host` yet still cannot read other processes | User/ptrace permissions, proc mounts, kernel policy/LSM | Use host monitoring API or scoped debug access |
| `--ipc=host` causes IPC collisions | Shared keys/objects, permissions, or cleanup scope | Isolate IPC or share explicitly per container |
| `--cgroupns=host` yet cannot edit limits | Read-only cgroup mount or missing capability/parent access | Never enable privileged; adjust limits via Docker/host admin |
| Docker socket mounted `:ro` yet still risky | Socket is an API endpoint, not a config file | Remove socket; use policy-enforcing API proxy or isolated runner |
| Non-root container cannot write `/tmp` | Read-only rootfs, tmpfs/mode, or ownership | Grant tmpfs/writable volume at exact path; do not switch to root |
| `--cap-drop ALL` breaks workload | App requires a specific capability | Measure and add only needed capability; review namespace interactions |
| Host namespace behaves unexpectedly on Docker Desktop | Linux VM, opt-in feature, RootlessKit, Engine version | Consult platform/daemon-specific Docker docs |
| Image compromised even without privileged | Secrets, writable bind mounts, network/API access still exploitable | Defense in depth; privilege reduction still critical |
| CI runner holds overly broad Docker rights | CI has Docker socket/daemon creds alongside untrusted PRs | Isolated runners, least privilege, separate secrets/prod |
| Compose looks safe yet runtime is privileged | Override file, config interpolation, or manual run divergence | Check merged `docker compose config` and `docker inspect` |

### 13.1. Layered Investigation Workflow

```mermaid
flowchart TD
    A["Workload requests high privileges / errors out"] --> B["Select right daemon/context<br/>and identify container"]
    B --> C["Inspect namespaces, capabilities,<br/>security profile, mounts, devices"]
    C --> D{"Are current privileges actually insufficient?"}
    D -->|"No"| E["Investigate app, drivers,<br/>filesystem, platform mismatch"]
    D -->|"Yes"| F{"Is a lower-privilege API/agent possible?"}
    F -->|"Yes"| G["Offload privilege to dedicated service<br/>or eliminate requirement"]
    F -->|"No"| H["Grant narrowest possible privilege,<br/>review and test"]
    H --> I["Audit, monitoring,<br/>expiry and rollback"]
    E --> I
    G --> I
```

**Never try proving an error by tampering with host processes, block devices, host firewalls, or the Docker socket.** Most questions can be answered from config/inspect, vendor docs, and functional testing in an isolated environment.

## 14. Rootful, Rootless, and Docker Desktop: Limits of Conclusions

| Environment | What Changes | Accurate Understanding |
| --- | --- | --- |
| Rootful Linux Docker Engine | Daemon runs as root; containers use host Linux kernel | `--privileged`, Docker socket, and host devices are highly sensitive exceptions |
| Rootful + `userns-remap` | Container root maps to unprivileged host UID/GID | `--userns=host` can disable part of that container's isolation |
| Docker Rootless mode | Daemon and containers run inside an unprivileged user's user namespace | Kernel/device privileges are bounded by host user, yet user's data/resources remain at risk |
| Docker Desktop macOS/Windows | Linux containers run inside Linux VM/WSL/backend | “Host network/host devices” must be understood via Desktop abstractions, not assumed to be physical OS devices/kernel |
| Remote Docker context | CLI on laptop, daemon on another machine | `--device` and bind host paths reference the daemon host, not your laptop |
| Orchestrator/managed platform | Custom admission policies, security contexts, and device plugins | Review platform-specific controls; do not assume all Compose fields are supported |

**Rootless is not a silver bullet for security.** It reduces blast radius in several scenarios, yet does not replace evaluating images, networking, devices, secrets, volumes, and Docker API access controls.

When writing operational documentation, specify **Docker Engine version, rootful/rootless mode, cgroup version, host OS, Docker Desktop backend, and enabled security options**. The exact same flag can behave differently across runtimes.

## 15. Security Review Checklist Before Approving a Container

| Question to Answer | Desired Security Standard |
| --- | --- |
| Is `privileged: true` or `--privileged` used? | **No** by default; exceptions require owner/approval/expiry |
| Are host network/PID/IPC/UTS/cgroup/user namespaces used? | Share only genuinely needed namespaces backed by a threat model |
| Are host devices attached? | Explicit device list, minimal r/w/m permissions, driver governance |
| Is the Docker socket mounted? | **Do not mount into normal apps**; isolate daemon admin channels |
| Are sensitive bind mounts present? | Sources inventoried; avoid mounting host root/sys/proc/dev unnecessarily |
| Which UID runs the container? | Non-root wherever feasible; host mount rights controlled |
| Were capabilities reviewed? | Drop unused; never grant `SYS_ADMIN`/`NET_ADMIN`/`SYS_PTRACE` out of habit |
| Are seccomp/AppArmor/SELinux disabled? | Retain default profiles/labels absent verified justification |
| Can the root filesystem be read-only? | Use `read_only` with narrow writable paths suited to the app |
| Is network exposure minimal? | User-defined networks, only needed ports, policies/auth/TLS |
| Are memory/PIDs/CPU bounded? | Tested resource budgets that avoid false OOMs when hardened |
| Was the final Compose model inspected? | Reviewed `docker compose config`; never trust unmerged files blindly |
| Was the live container inspected? | `docker inspect` matches manifest intent |
| Are CI and image sources trusted? | Scanning/SBOM/provenance; never expose secrets/daemon to untrusted PRs |
| Are privilege revocation and monitoring in place? | Audit logs, owner, expiry, clear escalation/rollback |

### 15.1. Exception Approval Questions Template

A concise, evidence-based change request should answer:

1. Which **exact syscall, capability, namespace, or device** does the workload need?
2. Why cannot that functionality be provided via a lower-privilege service/API?
3. Does the container execute untrusted code, hold secrets, or reach sensitive workloads?
4. Which host is affected, and what is the blast radius to other tenants if compromised?
5. In which environment were minimal-privilege tests run, and what were the results?
6. Who owns periodic re-review of this grant and when will it expire?

If these questions cannot be answered, `--privileged` is not a valid “fix for running the container.”

## 16. Applied Exercises and Conceptual Questions

### 16.1. Safe Exercises

1. Build a comparison table of a default Docker container vs. `--privileged` across capabilities, seccomp, AppArmor/SELinux, host devices, and `/sys` **based solely on documentation**, without running privileged.
2. Inspect a sample Compose manifest and locate `privileged`, `pid`, `network_mode`, `ipc`, `devices`, `volumes`, and `security_opt`.
3. Run the lab in Section 9, comparing `id`, `CapEff`, `NoNewPrivs`, mounts, and networking between default and hardened containers.
4. Verify `--read-only` blocks creating a file in `/etc` while tmpfs `/tmp` stays writable, then clean up only the two lab containers/network.
5. Explain why `--network=host` disables `-p` and why it **does not grant host root**.
6. Suppose an app needs USB serial access: design a narrow-API host gateway alternative vs. passing `/dev/ttyUSB0` directly. Compare auditability and blast radius.
7. Write a security review for a CI job building images, contrasting mounting the Docker socket with rootless/isolated builders; propose separating secrets from untrusted source code.
8. Create a Compose manifest for a non-root worker with `cap_drop: [ALL]`, `read_only`, tmpfs, and memory/PIDs limits; validate with `docker compose config` before `up`.
9. Evaluate a hypothetical `--pid=host` monitoring exception: identify what data is genuinely needed and propose a metrics API alternative.
10. Threat-model a container holding both the Docker socket and a writable host bind mount; list steps to reduce privileges **without touching the socket or host files**.

### 16.2. Conceptual Questions

1. Why is a normal container running root UID 0 not equivalent to unrestricted root on the host?
2. Which defense layers beyond Linux capabilities does `--privileged` relax?
3. Why does `no-new-privileges` not eliminate the risk of a container with Docker socket access?
4. Does `--network=host` automatically grant `NET_ADMIN` or `SYS_ADMIN`? How does combining it with `NET_ADMIN` change impact?
5. Does `--pid=host` automatically allow reading memory and sending SIGKILL to every host process? Why?
6. Which resources does `--ipc=host` affect, and why do permission checks still matter?
7. How must `--userns=host` be evaluated on a daemon with `userns-remap` enabled?
8. Is `--device=/dev/ttyUSB0:...:r` always harmless? Why can read access still leak data?
9. When is `--device-cgroup-rule` riskier than specifying an explicit device?
10. Why does mounting `/var/run/docker.sock` with `:ro` **not make the Docker API read-only**?
11. Does `read_only: true` turn writable bind mounts read-only?
12. Why must a PR modifying Compose with `privileged`/`devices` be reviewed like code capable of altering host privileges?
13. How do Rootless Docker and `userns-remap` fundamentally differ in Docker daemon privileges?
14. Does Docker Desktop's Linux VM allow applying native Linux host-networking assumptions unchanged to Windows/macOS?
15. If an app reports `Operation not permitted`, which layers should you check before considering adding a capability?
16. Why must security be assessed across the **combination of privileges and reachable resources**, never a single flag?

## 17. Summary: Principle of Least Privilege for Docker

| Decision | Default Choice | Expand Only When |
| --- | --- | --- |
| Privilege | **Not privileged** | Special need with review/owner/expiry and no viable alternative |
| Process user | Non-root wherever feasible | Proven need, never “root for convenience” |
| Capabilities | Drop unused capabilities; avoid broad rights | Evidence of specific syscall/feature need |
| Namespaces | Isolated container namespaces | One namespace must be shared with threat-model sign-off |
| Devices | No host devices attached | Approved exact device/path/permissions only |
| Docker socket | Do not mount into apps | Daemon admin separated and controlled through another channel |
| Filesystem | Read-only rootfs, narrow writable paths | Clearly defined app write requirements |
| Network | User-defined bridge, publish only needed ports | Sound technical justification for host networking |
| Seccomp/LSM | Retain default/hardened profiles | Tested minimal custom policy |
| Monitoring | Inspect/logs/metrics from authorized channels | Dedicated, approved host-level agent |

**Conclusion:** `--privileged`, host namespace sharing, and device attachment are not harmless “compatibility flags”; they reshape container **trust boundaries**. Sustainable operations **start from defaults, demand proof of need, grant the narrowest privilege, verify live runtime state, and revoke exceptions when no longer needed**.

## References

- [Docker CLI — docker container run: privileged and devices](https://docs.docker.com/reference/cli/docker/container/run/): `--privileged` scope, capabilities, seccomp/AppArmor/SELinux, `--device`, and device cgroup rules.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): configuring capabilities, runtime privilege, and devices.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): `--network=host`, ignored published ports, Docker Desktop limitations.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): security layers and isolation mechanisms.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default seccomp and why not to disable arbitrarily.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): AppArmor policies and relation to privileged mode.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): root UID remapping and `userns=host`.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): running daemon/containers non-root and limitations.
- [Docker Docs — Protect Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): governing Docker API/daemon access.
- [Docker Compose — Trust model](https://docs.docker.com/compose/trust-model/): risks of running Compose files from untrusted sources.
- [Docker Compose — Container specification](https://docs.docker.com/reference/compose-file/container-spec/): `privileged`, `devices`, `pid`, `ipc`, `cap_drop`, and `security_opt`.
- [Docker Compose — Services specification](https://docs.docker.com/reference/compose-file/services/): service model, network mode, and privileges to review.
