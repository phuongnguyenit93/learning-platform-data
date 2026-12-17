# Permissions for Devices, User Groups, and the Docker Socket

A container process holds more than ordinary file read/write permissions. It can also interact with **devices** under `/dev`, belong to one or more **Linux user groups**, and occasionally receive access to the **Unix socket controlling the container runtime**. These three capabilities may represent legitimate operational needs, yet they also create paths for an app to affect the kernel, physical devices, or other workloads on the same host.

This lesson belongs to the **Linux Privileges** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module addresses container security across the full build, distribution, and workload execution lifecycle—covering image design, vulnerability scanning, SBOM, registry protection, Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. Here, the focus is **identifying and limiting privileges for devices, groups, and the Docker socket** at runtime, building threat models and verifiable controls from there.

**Guiding Principle:** grant a workload only the devices, groups, and control APIs its function genuinely requires. Running under a non-root UID or inside a separate mount namespace **does not guarantee** that the Docker socket, devices, or host data are isolated.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain device nodes, major/minor numbers, `/dev` permissions, and the difference between a device file's presence and ability to use the device.
2. Distinguish access controls across UID/GID, supplementary groups, Linux capabilities, device cgroups, LSM (SELinux/AppArmor), seccomp, mounts, and user namespaces.
3. Evaluate the impact of `--device`, `--device-cgroup-rule`, `--privileged`, `--group-add`, and related Docker configurations.
4. Understand permissions on `/var/run/docker.sock`, the significance of the `docker` group, and why mounting the socket into a container can grant host administration powers.
5. Design Pods/Kubernetes under least privilege for groups, volumes, and devices; distinguish device plugins from hostPath and Docker sockets.
6. Perform **read-only** observations to build a privilege and trust-boundary inventory; prioritize appropriate preventive, monitoring, and response measures.

## 1. Threat Modeling: Three Critical Privilege-Expansion Paths

Consider a `media-worker` app running in a container. It processes video files, occasionally uses a GPU, and writes outputs to a shared volume. Wanting to "just get it working," a deployment team might consider adding a group ID, attaching a device, or mounting the Docker socket to spawn child containers. These three choices have **vastly different impacts**:

| Granted Permission | What Can the Workload Do? | Boundary That Could Be Crossed | Question Before Granting |
| --- | --- | --- | --- |
| A supplementary group | Access files/devices permitted to that group | Process identity → shared data or interfaces | **What other assets** does that group own? |
| A specific device node | Invoke driver/device operations per permissions and policy | Container → kernel or hardware interface | Can the exact device and operations be scoped? |
| Docker daemon socket | Send API requests to the Docker daemon if socket and API permit | Container/process → privileges of the host-managing daemon | Is the entire container-management API truly needed? |

Permissions granted to an application must be assessed against **actual operational scope**. A group for a test data volume may be low-sensitivity; a group with write access to a host management daemon socket can lead to extensive privileges.

### 1.1. Distinguishing Key Concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Device node** | Special file in the filesystem acting as entry point to a kernel driver | `/dev/null`, `/dev/tty`, `/dev/fuse` |
| **DAC (discretionary access control)** | File permission checks via owner, group, mode/ACLs | Node `crw-rw---- root video` |
| **Device cgroup** | Kernel policy allowing or denying device operations by major/minor/type | Container allowed only to open assigned devices |
| **Linux capability** | Granular special kernel privilege of a process | `CAP_MKNOD`, `CAP_SYS_ADMIN` |
| **Supplementary groups** | Additional GIDs of a process beyond primary GID | Process is a member of group `video` |
| **Unix domain socket** | Local IPC endpoint for processes to exchange messages | `/var/run/docker.sock` |
| **Container daemon/API** | Service managing images, containers, networks, mounts | Docker Engine API |
| **Trust boundary** | Point where privilege scope or administrative authority shifts | Application → Docker daemon → host |

### 1.2. General Access Paths

~~~mermaid
flowchart LR
    APP["Process in container"]
    ID["UID/GID + supplementary groups"]
    DEV["Device node: /dev/..."]
    KERNEL["Kernel driver / device"]
    SOCK["Docker Unix socket"]
    DAEMON["Docker daemon on host"]
    HOST["Host filesystem, containers, networks"]
    APP --> ID
    ID -->|"DAC + ACL"| DEV
    DEV -->|"device cgroup + LSM + driver"| KERNEL
    APP -->|"socket permission"| SOCK
    SOCK -->|"Docker API"| DAEMON
    DAEMON -->|"management service privileges"| HOST
~~~

This diagram shows **conditions to inspect**, not a claim every process has reachability. For example, seeing `/var/run/docker.sock` is insufficient if the process lacks connect permission; conversely, permission to connect to a rootful daemon must never be dismissed as "just writing to one file."

## 2. Linux Devices Under `/dev`

On Linux, many devices are represented as **special files** under `/dev`. When an app opens a device node, the kernel routes operations to the corresponding driver or device handler; it is not an ordinary data file.

### 2.1. Character Devices, Block Devices, and Major/Minor Numbers

- **Character device** (`c` in `ls -l`): reads/writes or exchanges with a device interface via streams or ioctls, e.g., terminals, pseudo-devices, some GPU interfaces.
- **Block device** (`b`): block storage interface, typically disks or partitions; direct write rights can affect data integrity.
- **Major number:** identifies the kernel-managed driver or device class.
- **Minor number:** distinguishes sub-objects/instances within a driver.

**Illustrative** example—do not assume identical output on every machine:

~~~text
crw-rw-rw- 1 root root  1, 3 /dev/null
crw-rw---- 1 root video 81, 0 /dev/video0
brw-rw---- 1 root disk   8, 0 /dev/sda
~~~

The first column `c`/`b` denotes node type; `1, 3` or `81, 0` are major/minor pairs; owner and group participate in DAC checks. In container/Kubernetes environments, actual device nodes, owners, and modes may differ. Never assume video or block disk devices exist on lab nodes.

### 2.2. Devices Carry Different Security Implications

| Device Path/Group | Typical Purpose | Key Considerations |
| --- | --- | --- |
| `/dev/null`, `/dev/zero`, `/dev/random`, `/dev/urandom` | Standard process interfaces | Usually provided by runtime; still verify mount settings and runtime limits |
| `/dev/tty`, `/dev/pts/*` | Terminal/PTY | Interactive terminal/session access can be sensitive per permissions, namespaces, and TTY config |
| `/dev/video*`, `/dev/snd/*` | Camera, video/audio | Can capture sensor data; grant only to workloads requiring it |
| `/dev/dri/*`, vendor GPU devices | GPU acceleration, graphics/ML | Hardware/drivers may be shared; inspect isolation, device plugins, and drivers |
| `/dev/fuse` | Userspace filesystem | Requires appropriate runtime config and rights; expands kernel/filesystem surface |
| `/dev/net/tun` | TUN/TAP interface | Used by specialized networking apps; check capabilities and network policies |
| `/dev/kvm` | Hardware virtualization support | Exposes KVM interface; grant strictly to vetted virtualization/sandbox workloads |
| `/dev/sd*`, `/dev/nvme*`, `/dev/mapper/*` | Block storage | Raw block writes can destroy data or affect other workloads |
| Vendor/node-agent device nodes | Infrastructure management | Impact scope can extend far beyond a single app |

This list is an **inventory reference**, not a recommendation to mount everything into containers. For real devices, verify owners, readable/writable data, concurrency rules, sharing potential, driver security, and revocation procedures.

### 2.3. Having a Device File Does Not Mean You Can Use the Device

Device access sits at the intersection of multiple checks:

1. **Path/mount:** does the device node appear in the mount namespace? Is it a real device, bind mount, or dummy/missing file?
2. **DAC/ACL:** do UID, primary GID, supplementary groups, and ACLs permit open/read/write?
3. **Device access policy:** do the cgroup device controller and runtime allow/deny lists permit the type/major/minor and operation?
4. **Capabilities and kernel:** certain `ioctl`/device admin calls may require capabilities or driver-specific conditions.
5. **LSM/seccomp:** SELinux, AppArmor, seccomp, or other safety layers can restrict rights, syscalls, or contexts.
6. **Driver and environment:** is the device present, supported, active, and properly allocated?

For example, a process in group `video` may still fail to read `/dev/video0` if the container lacks the device node, device policy blocks it, or the driver enforces extra checks. Conversely, allowing a device cgroup rule does not automatically create the file under `/dev` or bypass DAC checks.

### 2.4. Permission to Create Nodes Differs from Permission to Use Nodes

`mknod` or its syscall creates a **device node entry** of a given type and major/minor if kernel and policy allow. `CAP_MKNOD` governs node creation, yet **creating a node does not mean accessing the driver succeeds**: device cgroups, mode bits, LSM, drivers, and user namespaces can still deny usage. `CAP_SYS_ADMIN` has a very broad scope across kernel admin, mounts, and other features; never grant it just to "fix a device permission error" without understanding the root cause.

**Investigation rule:** "permission denied" when opening `/dev/...` must never be fixed reflexively with `--privileged` or `chmod 666`. Identify **which layer denied it** first.

## 3. Device Cgroups, Privileges, and Real-World Limits

### 3.1. Device Controller in cgroup v1 and v2

On cgroup v1, the **devices controller** exposes interfaces such as `devices.list`, `devices.allow`, and `devices.deny` to enforce device access policies by type and major/minor. Symbols `a`, `b`, `c` represent types, while `r`/`w`/`m` denote read/write/mknod in the policy. Effective enforcement requires inspecting the hierarchy and runtime.

On cgroup v2, device access control typically relies on **cgroup device BPF** programs (`BPF_CGROUP_DEVICE`) attached to the cgroup, rather than expecting v1 files like `devices.allow`/`devices.deny`. Operators must never conclude "v2 has no device policy" simply because v1 files are absent. Observation and control mechanisms depend on the kernel, runtime, BPF permissions, and node tooling.

**Do not confuse cgroup namespaces with device cgroups:** cgroup namespaces affect visibility of cgroup paths, whereas device policies are kernel-enforced controls on relevant operations.

### 3.2. `--device` in Docker

The Docker option `--device=<host-device>[:<container-device>][:<permissions>]` exposes a single device to a container; `permissions` normally combines `r`, `w`, `m` as supported by the runtime. When specified, Docker typically sets up the device node/mapping along with the corresponding device policy.

**Configuration illustration only**—requires a real camera device, operational permission, and compatible app to run:

~~~bash
docker run --rm \
  --device=/dev/video0:/dev/video0:r \
  --cap-drop=ALL \
  example.invalid/training/camera-reader:demo
~~~

This example targets only the named camera device, not all host devices. The image name uses a reserved invalid domain and is not pullable. For specific devices, reading/writing and `ioctl` calls may need different permissions; `r` in a device rule does not override driver checks, so some calls may fail. Use verified image sources in actual practice.

**Principle:** grant by **managed device path or device identity**, avoid mounting all of `/dev`; set minimal permissions matching function while verifying DAC, groups, and LSM.

### 3.3. `--device-cgroup-rule`

`--device-cgroup-rule` declares a device access rule at the type/major/minor and access-mode level to handle dynamic devices; this rule **does not create device nodes or bind-mount devices into the container**. Actual devices must still be exposed/observed properly. Use it only for hotplug scenarios or clear requirements with an owner tracking device attachments.

An overly broad rule allowing wide major/minor ranges and `rwm` permissions can expand the attack surface even if the container does not currently see every node. When configs or host devices change, previously granted permissions can take effect unexpectedly.

### 3.4. `--privileged` Alters Much More Than Device Rights

In rootful Docker, `--privileged` does not simply "make the GPU work." It drastically expands container privileges, typically granting all capabilities, broadening device access, and relaxing runtime/LSM protections in engine- and platform-dependent ways. Consequently, it can erase core container isolation assumptions and raise node impact risk.

For workloads needing a specific device, investigate:

- Can the device be granted via `--device` or an appropriate runtime/orchestrator mechanism?
- Can a narrow group or file permission suffice instead of root/privileged?
- Can a maintained, controlled device plugin or driver/container toolkit be used?
- Can compatible seccomp/AppArmor/SELinux profiles remain active while limiting privileges?
- Can the workload sit on a dedicated node pool if the device/driver carries a large attack surface?

Do not assume "not privileged" automatically means completely safe: mounted runtime sockets, sensitive device nodes, special capabilities, or strong credentials can still expand privileges.

## 4. Privilege Control Layers: UID/GID, Capabilities, LSM, and User Namespaces

A process carries several distinct identity attributes. To analyze permissions, inspect **effective UID/GID**, **supplementary groups**, **capabilities**, **user namespace mappings**, and policies applied to devices/resources rather than just `id` or usernames.

| Layer | Controls | Its Limitation |
| --- | --- | --- |
| **UID/GID + DAC** | File/socket/device permissions via owner, group, mode bits, and ACLs | Does not stop processes holding other rights or granted APIs |
| **Supplementary groups** | Adds GIDs to satisfy group checks on files/sockets | One GID may grant access to unintended extra files |
| **Linux capabilities** | Granular kernel privileges for processes | A broad capability like `CAP_SYS_ADMIN` carries major impact; never grant by habit |
| **User namespace** | Maps UID/GID between container and outside | Does not protect granted daemon sockets/APIs or mounted data |
| **Device cgroup** | Checks device type/major/minor and operations | Does not replace file permissions, driver checks, or non-device APIs |
| **SELinux/AppArmor** | Mandatory Access Control via labels/profiles | Must be properly enforced; does not replace resource isolation |
| **Seccomp** | Restricts system calls | Does not limit powers of allowed syscalls or socket APIs |
| **Mount namespace & read-only** | Mount visibility and write restrictions along paths | A bind mount or socket can still expose host assets |

### 4.1. A Non-Root Container Can Still Access Devices

Suppose a process runs as UID `10001`, primary GID `10001`, supplementary GID `44`, while a device node has owner `root`, group GID `44`, mode `0660`. The process **can pass group DAC checks** for read/write if not blocked by device cgroups, LSM, or the driver.

This is intentional when an app needs a device. However, if GID 44 also owns other host nodes or mounted volumes, the supplementary group may widen access beyond what deployers expected.

### 4.2. Identify by **Numeric GID**, Not Just Group Name

Names like `video`, `render`, `dialout`, or `docker` have no single guaranteed GID across all hosts/images. The kernel primarily checks **numeric IDs** and associated rights, not string group names.

Example:

- Host has a socket owned by numeric GID `998` named `docker`.
- Image/container maps the name `docker` to GID `999`.
- Adding group name `docker` inside the container may **fail to match the mounted socket's GID**.

Conversely, adding a numeric GID matching the socket **can inadvertently grant full daemon powers**, even if the container's group name differs. Check the **group of the actual mounted file** and the impact of those rights before changing configurations.

## 5. User Groups: Primary Group, Supplementary Groups, and Implicit Rights

In Linux, every process has real/effective/saved UIDs and GIDs plus a list of **supplementary groups**. Filesystem checks use effective identities and relevant groups per kernel semantics. `/etc/passwd` and `/etc/group` map numeric IDs to human-readable names; the kernel does not need either file to know a process's UID/GID.

### 5.1. Example `id` Output

This is **hypothetical** output:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),44(video),2000(data)
~~~

Explanation:

- UID `10001` is the process's user identity in the current view.
- GID `10001` is the primary group.
- GID `44` and `2000` are supplementary groups (`id` output often repeats the primary group inside `groups`).
- Access to a device node owned by group `44` can be checked against this GID; cgroup/LSM controls still apply.
- Write access to a volume owned by GID `2000` can be granted if file/directory mode/ACLs allow; matching GID alone **does not** make a `0755` directory group-writable.

**Separate group purposes:** group `data` should only grant intended data rights; never assign a Docker-daemon-control group or `disk` group to an app that only writes reports.

### 5.2. How Docker Selects Groups for a Process

Relevant flags and settings:

| Docker | Effect | What Must Be Verified |
| --- | --- | --- |
| `USER` in Dockerfile | Default UID/GID of process in image | Numeric value/runtime mapping and filesystem rights |
| `docker run --user UID:GID` | Selects UID/primary GID at launch | Are supplementary groups needed for mounted data? |
| `docker run --group-add GID` | Adds a GID to the container process | Does GID match mount/device source without unintended exposure? |
| `--userns` or daemon userns remapping | Adjusts identity mapping between container and host | Impact on bind mounts/device rights and compatibility |
| Rootless Docker | Daemon and components run under an unprivileged host account | Still holds access to data/resources owned by that user |

Example **group configuration for a shared volume in a lab**, granting no access to the runtime socket:

~~~bash
docker run --rm \
  --user 10001:10001 \
  --group-add 2000 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/lab-reports,dst=/reports,readonly \
  alpine:3.21 \
  id
~~~

This is an **illustrative command**; `/srv/lab-reports` must exist and be authorized, and the image must come from a trusted source. Because the mount is read-only, this example checks identity and read scope only, not write permissions. Even if GID `2000` lacks a name in the image's `/etc/group`, the process can still carry that numeric GID. Do not modify chmod or group ownership of real host directories to test.

### 5.3. Kubernetes: `runAsGroup`, `supplementalGroups`, and `fsGroup`

Kubernetes provides several security context fields at Pod and container levels:

- **`runAsUser`:** container process UID; **`runAsNonRoot`** requires not running as root per Kubernetes/runtime checks.
- **`runAsGroup`:** process primary GID when configured, overriding image/runtime defaults.
- **`supplementalGroups`:** additional GIDs allowed for Pods/containers per Kubernetes rules.
- **`fsGroup`:** supplementary group linked to filesystem access on certain volumes; kubelet/CSI may adjust ownership or modes depending on volume type and support.
- **`fsGroupChangePolicy`:** tunes conditions for changing ownership/permissions on supported volumes; does not behave identically across all volume types/CSIs.
- **`supplementalGroupsPolicy`:** where supported by the cluster, policies like `Strict` prevent unintended merging of groups from the image's `/etc/group`; verify cluster version, feature support, and node/runtime behavior.

**Easy-to-miss detail:** in some Kubernetes setups, a process's supplementary groups may include groups declared in the image's `/etc/group` via default merging. That can create unexpected volume access if files on the volume share that numeric GID. When data boundaries are strict, inspect the process's actual IDs and consider cluster-supported strict group policies.

### 5.4. User Namespaces Alter How UID/GID Are Viewed

A process showing `uid=0` inside a container **is not necessarily** UID 0 on the host when a user namespace maps container root to an unprivileged host UID. Verify with `/proc/self/uid_map` and `gid_map`. However:

1. Access to bind-mounted files/devices can depend on the mapped external IDs and source modes/ACLs.
2. Belonging to a supplementary group in the container does not guarantee matching group rights on every host device.
3. User namespaces do not turn a rootful Docker daemon API into a user-namespace-scoped API; the daemon's privileges when serving requests remain separate.
4. A rootless workload can still harm files or secrets accessible to the user running the daemon.

**Rule:** never use `chmod 777` or `chmod 666` on sockets/devices to "bypass ID issues"; design clear ownership/groups, remapping, device allocation, and policies.

## 6. Docker Socket: From IPC Access to Host Administration Rights

Docker Engine typically exposes the **Unix domain socket** `/var/run/docker.sock` on Linux when the daemon is configured for that endpoint. The socket accepts HTTP API requests over Unix sockets—such as listing containers, managing images, creating containers, mounting volumes, or configuring networks. Depending on the system, `/var/run/docker.sock` may symlink elsewhere such as `/run/docker.sock`.

### 6.1. A Unix Socket Is Not a Normal Data File

The Docker socket may show metadata like:

~~~text
srw-rw---- 1 root docker 0 ... /var/run/docker.sock
~~~

The `s` indicates a socket. On Linux, **connecting** to a pathname Unix stream socket typically checks write permission on the socket inode and traverse permission on parent directories, plus applicable LSM/ACL checks. The `rw` mode bits on the socket do **not** separate "read-only Docker API" from "write Docker API."

Crucially: **an accepted connection can send diverse HTTP requests to the Docker daemon**. Only the Docker API/daemon or an authorization plugin decides which requests are allowed.

### 6.2. Why Does the `docker` Group Carry High Risk?

On a **standard rootful Docker daemon**, anyone able to reach the Docker API can usually control features executed by the daemon with elevated host privileges. Because Docker manages containers, mounts, and host resources, membership in a socket-access group is widely treated as **very high host administrative privilege—effectively equivalent to root in practice**.

This does not mean **every Docker CLI command runs as root immediately**, rather that someone sending powerful admin requests to the daemon generally has a path to impact the host unless dedicated restrictions block them.

Contexts to distinguish:

| Context | Privileges Obtainable via Socket/API | Notes |
| --- | --- | --- |
| **Rootful Docker daemon** | Manages resources controlled by the rootful daemon; typically very broad | `docker` group membership or API access must be treated as high privilege |
| **Rootless Docker daemon** | Daemon runs under an unprivileged host account; impact bounded by account and rootless limits | Can still read/modify user data and affect workloads on the same daemon |
| **Remote Docker daemon via SSH/TLS** | Privileges depend on target daemon and authn/authz | Encrypted transport **does not** make the API least-privilege |
| **API proxy/authorization plugin** | Can filter endpoints/methods per enforced policy | Must verify all APIs, bypasses, auth info, and admin scope |
| **Container accessing host socket** | Can act on host daemon even if container process is non-root | Container → daemon boundary differs from normal file permissions |

### 6.3. Read-Only Bind Mounting a Socket Does Not Make the API Read-Only

This is a widespread misconception. Mounting `/var/run/docker.sock` into a container with `:ro` or `readOnly: true` restricts filesystem writes through the mount, **not the Docker API protocol**. If a process can connect to the socket, it can still send control requests accepted by the daemon/API.

Thus, the claim:

> "The Docker socket is mounted `:ro`, so the app can only view containers."

is **false** for standard rootful Docker daemons. Restricting API actions requires a verified authorization/proxy mechanism—or better, **not granting daemon access at all** when unnecessary.

### 6.4. Conditional Attack Path

~~~mermaid
flowchart TD
    A["Compromised app / container"]
    B{"Is Docker socket/API reachable?"}
    C["No path to daemon"]
    D{"Does daemon accept admin rights?"}
    E["API denies out-of-scope actions"]
    F["Can manipulate daemon-managed resources"]
    G["Impact on containers, mounts, host, or data"]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F --> G
~~~

Conditions to verify in a real system: is the socket mounted; what UID/GID/ACLs does the process hold; is the daemon rootful or rootless; does the network/IPC path permit connection; does authorization restrict commands; and what assets does the daemon manage? **You do not need to run harmful operations to assess risk**: configurations, permissions, and API docs suffice to establish whether a path exists.

### 6.5. Docker Socket in CI/CD

Container build pipelines frequently build/push images, so CI systems are sometimes handed the Docker daemon socket. If a pipeline executes code from untrusted pull requests alongside rootful daemon access, that is a critical risk boundary: build scripts can acquire privileges far exceeding "building one image."

Inventory:

- Who can edit workflows and scripts executed on runners?
- Are runners long-lived shared machines or ephemeral per-job? Are untrusted builds separated from release pipelines?
- Do registry tokens, signing keys, cloud credentials, and other jobs' data share the same environment?
- Do runners mount the host Docker socket, run privileged, or connect remotely to a rootful daemon?
- Does CI need every Docker API endpoint, or only a least-privilege build service?
- Do generated artifacts carry SBOM/provenance, scans, and verification gates before deploy?

**Priority surface reduction:** isolate runners and release rights; run builds inside isolated environments with strict policies; avoid mounting host sockets when viable; issue short-lived, repository-scoped registry tokens; restrict untrusted PR flows; verify artifact provenance at deployment.

### 6.6. TCP Docker API and Client Credentials

The Docker daemon can expose a TCP endpoint or remote access via SSH/TLS. An unprotected/unauthenticated TCP endpoint is a critical risk exposing administrative APIs. Conversely, **TLS/mTLS protects the channel and authenticates clients**, yet does not restrict endpoints per client; a valid client cert may still carry broad daemon admin powers.

Use secured protocols, network/ACL controls, and focus on **actual daemon API privileges**. Never expose Docker daemons publicly to the Internet, avoid untested socket proxies, and never embed client private keys or auth vars in images, logs, or shared SBOMs.

### 6.7. Avoid Dangerous "Permission Fixes"

| Commonly Suggested Action | Why Risky | Alternative to Consider |
| --- | --- | --- |
| `chmod 666 /var/run/docker.sock` | Opens daemon connection to any local user with path access | Verify need, narrow admin group, keep socket out of apps |
| Add all users to `docker` group | Grants daemon management API to many principals | Dedicated admin identities, audit membership changes |
| Mount socket into all CI jobs | Job scripts can control daemon and host assets | Isolate runners, sandbox jobs, use scoped build services |
| Set `:ro` and assume safe | Socket still accepts admin requests over the protocol | Remove socket or enforce genuine API authorization |
| Run `--privileged` for group/device errors | Expands many unneeded privileges | Pinpoint exact DAC, device cgroup, driver, capabilities |
| Bake Docker user or host tokens into image | Release/admin rights can be copied via registry | Provision short-lived runtime identities, never bake in |

## 7. Alternatives to the Docker Socket for Apps and CI

Deciding whether a socket is needed starts from the **actual task**:

| Need | Preferred Approach | Scope to Control |
| --- | --- | --- |
| App needs status of **its own Pod** | Health endpoints, downward API, dedicated telemetry | No full Docker daemon rights needed |
| Operator needs to create/update Kubernetes workloads | Kubernetes API with minimal ServiceAccount/RBAC and admission | Permissions by resource, verb, namespace, and controller |
| CI needs to build images | Isolated builder service with rootless/sandboxing where appropriate | Runner rights, build secrets, caches, registry push |
| CI needs to push images | Registry token scoped strictly to `push` on target repo | Token scope, expiry, audits, and tag policies |
| App needs GPU/camera | Device plugins, CDI, or environment-managed device allocation | Device identity, file perms, drivers, node pools |
| Container needs partial Docker metadata | Purpose-built intermediate API with verified authorization | Block dangerous endpoints; test every API path |
| System agent truly needs Docker management | Run as infra component on dedicated nodes under policy | Approvals, audits, privilege caps, response plan |

No single technology fits every environment. For instance, **rootless Docker** narrows daemon privileges on the host, yet an untrusted app still should not manage sibling containers on the same daemon if it only needs its own status.

In clusters running containerd or CRI-O, Kubernetes does not need a Docker socket to run workloads. **Never assume `/var/run/docker.sock` exists on every Kubernetes node.** Conversely, other CRI/runtime sockets (such as containerd management endpoints) can also carry broad privileges and require identical trust-boundary protection.

## 8. Designing Device and Group Permissions in Kubernetes

Kubernetes offers several resource-granting mechanisms for Pods: `securityContext`, volume mounts, device plugins or managed device frameworks, ServiceAccounts, and admission policies. Each solves a different problem. **Docker CLI flags do not map one-to-one into YAML.**

### 8.1. Pod Privileges Differ from Node Privileges

In Kubernetes, a Pod is not normally permitted to call the Docker Engine API to spawn containers. Kubelet communicates with the container runtime via CRI under node governance. Users authorized to create/edit Pods or DaemonSets can indirectly influence runtime resource allocation; evaluate **RBAC + admission + workload configs** alongside in-container process permissions.

**Three core questions:**

1. **Who** can request a Pod using devices, hostPath, host namespaces, or privileged mode?
2. **What** blocks non-compliant requests before creation (Pod Security Admission/policy engines and node limits)?
3. **Which node** enforces and provides those rights (device drivers, runtime, device plugins, UID/GID mapping, SELinux/AppArmor)?

A Kubernetes namespace is an API organizational/management boundary; it does not stop a Pod allowed to mount a host socket or block device from impacting the node.

### 8.2. Device Plugins and Device Allocation Mechanisms

For GPUs and specialized hardware, Kubernetes provides the **device plugin framework**, letting vendors/operators register devices with kubelet and advertise extended resources such as `nvidia.com/gpu` when installed. The scheduler uses resource requests to place Pods; kubelet/drivers/runtime attach devices to containers. Mechanisms like CDI (Container Device Interface) or Dynamic Resource Allocation may also appear depending on Kubernetes version, plugins, and config.

**Hypothetical Pod snippet**—works only if nodes run matching plugins/drivers and cluster support:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-worker-example
  namespace: lab
spec:
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.test/training/gpu-worker:demo
      resources:
        limits:
          nvidia.com/gpu: 1
          cpu: "1"
          memory: 1Gi
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
~~~

**Note:** this illustrates **resource declaration**, not a production-ready manifest. GPU allocation can require specific runtime configs, drivers, and occasionally adjusted security contexts/profiles; do not assume `capabilities.drop: ["ALL"]` works with every GPU stack. Verify **exactly which devices are exposed**, rootless/userns compatibility, workload protections, GPU sharing, and sensitive data handled.

Compared to mounting all of `/dev` or using `privileged: true`, managed device allocation tracks and bounds allocated hardware much better. **Device plugins do not prove drivers or firmware are bug-free**; still manage node patches and segregate workloads by trust tier.

### 8.3. A Normal Pod Needing a Data Group, Not the Docker Socket

The manifest below illustrates a workload reading/writing temporary data via `emptyDir` with explicit UID/GID. **Image and namespace are fictional**; substitute trusted artifacts and verify real volume permissions on deployment.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: report-worker-example
  namespace: lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    supplementalGroups:
      - 2000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: registry.example.test/training/report-worker:demo
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 256Mi
  volumes:
    - name: work
      emptyDir: {}
~~~

Meaning:

- Process runs with deliberate UID/GID; GID `2000` exists solely for owner-permitted data. If the app needs no such group, remove both `supplementalGroups` and `fsGroup`.
- `fsGroup` can assist volume permissions per volume type semantics, driver, and applied policies. **Do not claim** every volume or file automatically becomes writable by UID 10001; check actual owner/mode/ACLs.
- Rootfs is read-only while `/work` is a writable mount per permissions; resource limits do not turn a volume into a secure vault.
- **No** hostPath, Docker socket, privileged mode, or host namespaces appear in the template.
- Isolate Pod API rights: `automountServiceAccountToken: false` fits apps needing no Kubernetes API calls; it does not replace controls on independently mounted secrets.

**Pre-production checks:** image exists with approved digest; app needs no other write paths; `fsGroup` works on chosen storage; Pod Security Standards allow all fields; data retention and logs contain no PII.

### 8.4. Anti-Pattern: hostPath Docker Socket in a Pod

The YAML below is solely for **spotting a risky config during review**, never a recommended deployment:

~~~yaml
# ANTI-PATTERN — example for manifest review analysis.
volumes:
  - name: docker-engine
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: untrusted-app
    image: registry.example.test/training/app:demo
    volumeMounts:
      - name: docker-engine
        mountPath: /var/run/docker.sock
        readOnly: true
~~~

Problem: if the socket exists on the node, admission permits the Pod, and the process can connect, the app can send Docker API requests to the daemon. Depending on daemon and authorization, impact can escape the Pod; `readOnly: true` **does not restrict HTTP methods inside the socket**.

Adding a group ID so the process can connect further illustrates the granted power. Instead of "making docker commands work," ask which exact operation the app needs and whether a narrower controller/API can handle it. In clusters using containerd/CRI-O, the Docker socket may be absent, yet mounting another runtime's socket is equally unsafe.

### 8.5. Pod Security Standards, Admission, and RBAC

Kubernetes Pod Security Standards define tiers like *Privileged*, *Baseline*, and *Restricted*. For standard application workloads, stricter policies block `privileged`, kernel powers, host namespaces, or hostPath depending on tier and standard version. Special needs—such as node management agents—require **approved exceptions**, scoped to dedicated node pools and monitored.

In multi-team/multi-tenant clusters, control simultaneously:

1. **RBAC:** who can create/edit Pods, Deployments, DaemonSets, privileged workloads, and admission configs.
2. **Admission:** block unauthorized hostPath/socket mounts, restrict privileged, devices, and unusual capabilities; ensure enforcement covers target namespaces/workloads.
3. **Device assignment:** allocate hardware via approved plugins/drivers, keeping node resource inventories.
4. **Workload identity:** restrict ServiceAccounts, preventing Pods from holding unneeded high-privilege tokens/configs.
5. **Node isolation:** segregate node pools for trusted/privileged hardware workloads; avoid co-locating untrusted workloads within large blast radii.
6. **Auditing:** log changes to hostPath, device resource requests, supplementary groups, privileged flags, and policy exceptions.

**Limitations:** Pod Security Admission does not automatically guard every socket, every group mapping, or every desired operator policy; pair it with custom policies and actual enforcement tests. Never treat a namespace label or "reviewed" YAML as sufficient proof.

## 9. Observing Real Permissions Without Creating New Privileges

Practice prioritizes **reading existing state**. Never probe Docker daemon operations, mount devices into new Pods, alter file permissions, or run commands affecting hosts.

### 9.1. Inspecting Container Process Identity

Inside a lab container with a shell and basic utilities:

~~~sh
# UID/GID and supplementary groups from current perspective.
id

# Kernel data on UIDs, GIDs, groups, and capabilities.
grep -E '^(Name|Pid|Uid|Gid|Groups|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' \
  /proc/self/status

# UID/GID mappings when user namespaces are supported.
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

**How to read:** `id` lists group names if `/etc/group` maps them; `Groups:` in `/proc/self/status` lists numeric GIDs of the inspected process. `CapEff` is a bitmask requiring decoding per kernel capability definitions. `NoNewPrivs: 1` does not erase existing rights; `Seccomp: 2` indicates filter mode without showing which syscalls are blocked.

For real apps, `/proc/self` describes **the process running the inspection command**, which may differ from the main app process. To inspect the main process, check `/proc/1/status` if it is genuinely the workload's PID 1 and readable. Never mistake a debug container's output for the app container's permissions.

### 9.2. Inspecting Device Node Metadata Without Opening Sensitive Devices

~~~sh
# List standard nodes commonly present in Linux containers.
ls -l /dev/null /dev/zero /dev/urandom 2>/dev/null

# Show type, mode, owner, and major/minor (hex) if stat supports it.
stat -c '%F | mode=%a | owner=%u:%g | major=%t minor=%T | %n' \
  /dev/null /dev/urandom 2>/dev/null

# List entries in /dev without opening them to send ioctls.
ls -l /dev 2>/dev/null
~~~

Real GPUs/cameras/disks are unnecessary to learn permission analysis. If `stat` lacks `-c` (e.g., some BusyBox builds), use `ls -l` or equivalents; note the limitation rather than adding privileged utilities to production workloads. **Metadata can expose device names**; store outputs in access-controlled locations.

Recording template:

| Device | Type | Major:Minor | Owner:GID | Mode/ACL | Needed by App? | Policy Beyond DAC |
| --- | --- | --- | --- | --- | --- | --- |
| `/dev/null` | char | Per host/kernel | Actual output | Actual output | Usually yes | Runtime/device policy |
| `/dev/video0` | char if present | Per device | Actual output | Actual output | Camera workloads only | Device cgroup, LSM, driver |
| `/dev/dri/renderD*` | char if present | Per driver | Actual output | Actual output | GPU workloads only | Device plugin/toolkit, cgroup |

Never fabricate data in survey records. Write `not present` if the node does not exist.

### 9.3. Observing the Docker Socket on a Lab Machine

On a **Linux machine with Docker** where you are authorized to inspect metadata:

~~~sh
# Check file type and permissions only; do not connect to daemon.
if [ -S /var/run/docker.sock ]; then
  ls -l /var/run/docker.sock
  stat -c 'mode=%a owner=%u group=%g type=%F' /var/run/docker.sock
else
  echo "Unix socket not found at /var/run/docker.sock"
fi

# Current user identity; do not add user to docker group.
id
~~~

Cross-check the socket's GID against user/process groups. **Do not connect to test or spawn containers to prove administrative rights.** If the socket is absent, the daemon may be stopped, using another endpoint, rootless Docker, containerd/CRI-O, or a different Docker Desktop setup. Never conclude "no runtime socket risk" without knowing the actual management endpoint.

When observing Docker under another user or remote host, verifying actual daemon permissions requires inspecting `DOCKER_HOST`, Docker contexts, and endpoint policies; never print client private keys, tokens, or secret-bearing config files into reports.

### 9.4. Docker Inspect: Select Only Necessary Fields

For a lab container where you **already hold read access to the Docker daemon**, inspect targeted fields instead of dumping full `docker inspect`:

~~~sh
# Replace lab container name per authorized environment.
docker inspect CONTAINER_LAB \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}}'

docker inspect CONTAINER_LAB \
  --format 'GroupAdd={{json .HostConfig.GroupAdd}}'

docker inspect CONTAINER_LAB \
  --format 'Devices={{json .HostConfig.Devices}}'

docker inspect CONTAINER_LAB \
  --format 'DeviceRequests={{json .HostConfig.DeviceRequests}}'
~~~

These commands are **read-only against daemon state**, though permission to reach the daemon itself can be highly privileged. If your user lacks access, **never add yourself to the `docker` group or run `sudo` just to complete an exercise**. Ask an authorized operator for sanitized metadata or practice on a personal lab VM.

Full `docker inspect` output can contain environment variables, mount paths, and sensitive settings. Fetch only needed fields and redact metadata per policy before sharing.

### 9.5. Kubernetes: Inspecting Authorized Pod Metadata

In a `lab` namespace with read permissions:

~~~sh
# Check Pod names, nodes, and container images before targeting.
kubectl -n lab get pods -o wide

# Pod-level group/UID fields of an existing Pod.
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{.spec.securityContext.runAsUser}{"\n"}{.spec.securityContext.runAsGroup}{"\n"}{.spec.securityContext.supplementalGroups}{"\n"}{.spec.securityContext.fsGroup}{"\n"}'

# Volumes: list only names and hostPath paths (if present).
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.hostPath.path}{"\n"}{end}'

# Inspect privilege flags (empty output does not automatically mean false).
kubectl -n lab get pod POD_LAB \
  -o jsonpath='{range .spec.containers[*]}{.name}{" privileged="}{.securityContext.privileged}{" allowEscalation="}{.securityContext.allowPrivilegeEscalation}{"\n"}{end}'
~~~

`POD_LAB` is a placeholder; replace with a real authorized Pod name. Output shows declared fields **on the running/admitted resource**, which still does not prove actual IDs, groups, plugin-allocated devices, or real file permissions. When needed, cross-check runtime/kernel telemetry from authorized agents; never try bypassing RBAC.

For containers lacking shells or `id`, never alter production images just to observe; rely on CRI/kubelet data, metrics, events, or spin up an equivalent lab Pod per standard workflows.

## 10. Four Threat Scenarios Across Devices, Groups, and Sockets

The scenarios below are **conditional hypotheses** for threat modeling. They do not describe an already-compromised system and do not ask learners to perform attacks. For each scenario, verify **entry points, preconditions, privileges, assets, and mitigations**.

### 10.1. Scenario A — Workload Granted Daemon-Control Group

**Context:** a report-processing app runs non-root. To "fix permission denied" on the socket, a deployer adds a supplementary GID matching the group owning `/var/run/docker.sock` and mounts the socket into the container.

- **Entry point:** app or dependency flaw allowing unauthorized command execution in the process.
- **Preconditions:** host socket exists, is mounted into the container, process has connect permissions, and daemon accepts high-privilege requests.
- **Impacted assets:** Docker daemon, images/containers/networks, mounts, and data manageable by the rootful daemon on the host.
- **Evidence to inspect:** Pod spec/Docker config, process numeric GIDs, socket owner/mode/ACL, daemon endpoint, rootful/rootless mode, and authorization.
- **Priority control:** **remove socket mount** from the app; use a dedicated API or narrowly scoped controller; restrict groups to data needs; monitor Pod/CI changes.

Here, running non-root helps yet **does not remove API privileges granted through the socket**. The root cause is assigning rights across the wrong trust boundary.

### 10.2. Scenario B — Block Device Granted Too Broadly

**Context:** a backup tool needs data via a storage API, yet the Pod is handed the node's raw block device with write access; file group aligns and policy allows device operations.

- **Entry point:** buggy backup process or unauthorized use of an operator account.
- **Preconditions:** exact device node exposed, write/driver rights present, and data on the device is not isolated from other workloads.
- **Consequences:** raw block data alteration, filesystem corruption, or impacting data outside the app's scope.
- **Evidence:** Pod spec, `volumeDevices`/device assignments, device major/minor, mode/ACL, controller policy, physical device, and data ownership.
- **Controls:** replace with least-privilege volume/backup APIs where possible, enforce read-only at the right layer, partition devices/nodes, require exception approvals, and monitor anomalous I/O.

**Do not conclude** every block device causes an incident. Risk depends on assets residing on the device, permission scope, and actual data paths.

### 10.3. Scenario C — GPU Workload Uses More Groups/Devices Than Needed

**Context:** an inference service needs one GPU. For quick deployment, initial config mounts all of `/dev` or runs `privileged` instead of allocating only the GPU via a managed mechanism.

- **Entry point:** inference API accepts untrusted input or model-parsing code has a vulnerability.
- **Preconditions:** device access beyond the GPU is opened, driver/kernel exposes surface, and the process can invoke it.
- **Consequences:** escapes intended GPU resource scope, affecting the node or other devices per granted rights.
- **Evidence:** resource requests, device plugin, `/dev` entries, GIDs, capabilities, cgroup device policies, security context, and driver patch status.
- **Controls:** allocate only the needed GPU, verify plugins/toolkits, isolate node pools, drop privileged/unneeded groups, harden runtime, monitor processes/devices.

GPUs can involve complex runtime stacks. Do not blindly strip permissions and break the workload; test drivers and policies on lab nodes before rolling into production.

### 10.4. Scenario D — CI Runner Mounts Docker Socket and Processes Untrusted Code

**Context:** a shared CI runner mounts a rootful Docker socket to build images. Pull requests from diverse sources trigger build scripts in the same environment holding daemon access.

- **Entry point:** build code/scripts from unapproved sources.
- **Preconditions:** job can run code, reach the Docker daemon, and the daemon can touch runner/host or sibling-job assets.
- **Consequences:** compromises build environment, release credentials, artifacts, and software supply chain.
- **Evidence:** workflow trigger permissions, runner isolation, mounts/sockets, token scopes, job permissions, daemon logs, and release steps.
- **Controls:** separate untrusted builds from releases, ephemeral/properly isolated runners, narrow-privilege builders, minimal registry tokens, image signing/verification, auditing.

This scenario connects Linux permissions to **supply-chain security**: excessive privileges during build can corrupt images/registries, affecting runtime later if deployment pipelines trust those artifacts.

## 11. Prioritizing Risk by Boundaries and Blast Radius

Never slap a single **"high risk" label on every mount/device**. Evaluate exact conditions:

| Criterion | Question |
| --- | --- |
| **Reachability** | Do app/CI endpoints accept input from the Internet, vendors, or unapproved users? |
| **Privilege level** | Read-only access to one device/file, or control over container/host management APIs? |
| **Blast radius** | Affects one process, one volume, multiple Pods, the entire node, or production CI/registry? |
| **Constraining controls** | Have DAC, supplementary GIDs, device cgroups, LSM, seccomp, and authorization been verified? |
| **Detection/recovery** | Are daemon connections/edits, Pod changes, group rights, and devices audited? Can nodes be replaced/credentials rotated? |
| **Source trust** | Who built/released images and dependencies? Are SBOM, scanning, provenance, and release approvals in place? |

**Illustrative** prioritization examples:

| Situation | Review Priority | Reason |
| --- | --- | --- |
| Public API Pod has access to rootful Docker socket | **Critical** | Connects app vulnerabilities directly to host management powers |
| CI runs untrusted code with strong Docker daemon token/access | **Critical** | Build rights become system-modification and release-artifact powers |
| Pod holds read-write raw block device unnecessarily | **High** | Can corrupt host data/devices if access conditions align |
| GPU workload uses only device plugin, needed group, and dedicated node pool | **Contextual** | Still verify drivers and threat model, yet blast radius is narrowed |
| App uses dedicated group only to read a public-data volume | **Monitor** | May be reasonable; verify data/ACLs and ownership |

Actual priority also depends on data classification, environment, exploitability, and organizational policy. Device access on an isolated lab node obviously carries different consequences from the same access on a multi-tenant production node.

## 12. Runtime Monitoring and Incident Response for Devices/Sockets

### 12.1. Events Worth Tracking

- New Pod/DaemonSet/Job mounting `/var/run/docker.sock` or a CRI/runtime socket, especially in app namespaces.
- Image/Deployment suddenly adding `privileged: true`, `hostPath`, device mounts, or numerous supplementary groups.
- A build runner with daemon control rights triggered by unapproved workflows.
- Docker daemon or runtime spawning/deleting containers, changing mounts, altering networks, or executing admin actions outside approved pipelines.
- App process unusually opening sensitive devices, shifting device-access patterns, or anomalous GPU/driver activity.
- Mode, owner/GID, or ACL changes on the Docker socket or device nodes—especially broadening access to many users.
- RBAC/admission events attempting to bypass Pod Security exemptions or schedule Pods onto privileged node pools.
- Data exfiltration or improper secret access indicators paired with device/API paths.

**Detection limits:** socket opens or `ioctl` calls are not attacks by themselves; many admin agents, CSI/GPU plugins, and valid workloads need special interfaces. Cross-check **owner, workload identity, image digest, node, timestamp, change ticket, and API action**.

### 12.2. Impact-Based Response Workflow

1. **Scope:** identify workload, namespace/node, socket or device, daemon mode (rootful/rootless), group/process rights, and assets managed by the daemon/driver.
2. **Preserve evidence:** save deployed manifests, admission/audit logs, CI/registry events, daemon/runtime logs, and process/file/network telemetry per policy; avoid exposing secret contents.
3. **Block privilege expansion:** coordinate with ops to stop unnecessary socket/device exposure, restrict CI/token powers, and isolate nodes/workloads when credible indicators justify and service impact permits.
4. **Assess blast radius:** check whether any images/containers/volumes were altered, credentials exposed, or sibling Pods/CI systems touched within the daemon's reach.
5. **Recover:** rotate/revoke credentials as needed, deploy verified images, rebuild runners or nodes if trust is lost, verify data/registry integrity, and restore per runbooks.
6. **Verify prevention:** admission denies unauthorized socket mounts, runtime strips unneeded devices, audits capture changes, and CI removes out-of-process high-privilege paths.
7. **Update threat model:** document why permissions were granted, accountable teams, lessons learned, and automated checks to prevent recurrence.

**Avoid hasty actions:** never arbitrarily chmod the Docker socket, detach devices serving real workloads, delete containers/volumes, replace nodes without data plans, or purge logs prematurely. Such actions can cause outages or destroy evidence.

### 12.3. Why Revoking a Group Alone May Be Insufficient

If a process already holds an open file descriptor or socket connection prior to a permission change, tightening the file mode/group afterward **does not guarantee existing connections immediately terminate**. Likewise, removing a socket mount from a new manifest does not prove old containers have been replaced.

During incident response, verify **running state and active sessions/connections**, coordinate stopping/redeploying workloads or rotating runtimes/nodes per procedures. For exposed credentials, manage the full key/token lifecycle rather than just editing group IDs.

## 13. Case Study Exercise: Reviewing Permissions of a Video-Processing Service

**Hypothetical context:** the DevSecOps team must review workload `media-worker` in namespace `lab`. The app ingests video files, uses GPU processing, and writes results to a volume. CI builds and pushes the image to a registry. Operators propose four quick fixes for permission errors:

| Proposal | Initial Intent | What Needs Checking |
| --- | --- | --- |
| **A.** Add `privileged: true` to Pod | Make GPU driver work right away | Are all kernel/device rights needed; what is the driver/plugin actually missing? |
| **B.** Mount `/var/run/docker.sock` with `readOnly: true` | Let app "check containers" | Why must the app call Docker daemon; does the API carry high powers? |
| **C.** Add supplementary GID `2000` | Let app write reports volume | Does GID match real owner/ACLs; what else shares that group? |
| **D.** Request one GPU via device plugin resource, minimal UID/GID | Grant only the device the app needs | Are plugin/nodes verified and compatible with policies? |

### 13.1. Tasks

1. **Classify:** which proposal grants broad kernel/device powers, which grants daemon API access, which adds only a numeric group, and which uses a managed device allocation mechanism?
2. **Formulate hypotheses:** write two statements following *"If [Condition A] and [Condition B], then [Impact on Asset]"*.
3. **Collect evidence:** pick at least six fields: Pod security context, process group IDs, volume owner/mode, actual device requests, daemon type and socket rights, admission/exception policies.
4. **Propose design:** retain rights genuinely required for GPU and volume; avoid attaching the daemon socket to the app where possible.
5. **Hand off:** produce a permissions table with owners and post-change verification steps.

### 13.2. Sample Permission Inventory Table

| ID | Asset/Interface | Principal | Current Permission | Valid Need | Boundary & Impact | Control/Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| PL-01 | GPU device | `media-worker` | Unverified | One GPU for video processing | Container → driver/node | Device plugin, node inventory, runtime metadata |
| PL-02 | Volume `/reports` | UID `10001`, GID `2000` | Unverified | Write outputs | Pod → storage backend | Owner/ACL, `fsGroup`, audits |
| PL-03 | Docker daemon socket | `media-worker` | Should not grant without need | Unproven need | Pod → host daemon | Do not mount socket; review YAML |
| PL-04 | CI build rights | Pipeline identity | Unverified | Build/push image | CI → registry/runtime | Runner isolation, registry rights, provenance |
| PL-05 | Pod creation privilege | Ops team | Unverified | Deploy and update app | Kubernetes API → node | RBAC/admission and audits |

Never mark "secure" just because a manifest sets `runAsNonRoot: true`. Inspect **supplementary groups, device assignments, sockets, privileges, CNI, and app data** against the real architecture.

### 13.3. Analysis Hints

- **Proposal A:** treat as a very broad privilege request. If a suitable device plugin exists, this is rarely preferred. Diagnose the driver error first.
- **Proposal B:** fails to achieve a "read-only API" over the Docker socket. For status checks, use health/metrics or a verified narrow API; keep host sockets away.
- **Proposal C:** may be sensible if strictly for the volume; verify numeric GID, volume ownership, mappings, and other assets sharing that group. Granting a GID does not guarantee mode/ACL permits writing.
- **Proposal D:** the priority approach to evaluate when plugins, drivers, policies, and hardware support it; test on lab nodes and observe real permissions rather than trusting YAML alone.

**Passing criteria:** distinguish file permissions, device rights, and Docker API powers; state at least one condition enabling each risk path; never suggest bulk host permission edits; include verification evidence and accountable owners.

## 14. Common Mistakes

| False Claim | Accurate Explanation |
| --- | --- |
| "A non-root container cannot affect the host." | Rights can come from groups, socket mounts, devices, ServiceAccounts, APIs, or other misconfigs. |
| "Just `chmod 666` the device/socket to fix the error." | Opens access to many processes; find the denying layer and grant least privilege. |
| "The image has a `docker` group, so the container holds host Docker rights." | Numeric GID, socket/API connect rights, and real endpoints matter; group names alone grant nothing. |
| "Mounting Docker socket `:ro` limits the client to listing containers." | Read-only mounts do not block HTTP API calls over the socket. |
| "`CAP_MKNOD` grants access to every device." | Creating a node differs from driver permissions; device cgroup/DAC/LSM can still deny access. |
| "No `devices.allow` on cgroup v2 means no device policy exists." | v2 can enforce device access via cgroup device BPF. |
| "`--privileged` only enables one device." | It typically expands capabilities, device access, and other runtime protections. |
| "Adding group `video` is enough for a camera." | Needs matching numeric GID, device node, policy, driver, mount, and process permissions. |
| "`fsGroup` always makes every volume writable." | Ownership handling varies by volume/CSI type, mode, and policy. |
| "Using a device plugin means the driver has no risk." | Plugins manage allocation; drivers/kernels/firmware still need hardening and monitoring. |
| "Rootless Docker means zero risk." | It reduces host daemon privileges, yet the API still controls assets owned by the daemon user. |
| "Host lacks Docker socket, so no dangerous runtime socket exists." | containerd/CRI-O or other management services expose their own endpoints. |
| "Pod Security Admission checks all groups and APIs." | Policy scope depends on tier/version; extra admission and runtime checks may be needed. |
| "Image scanning alone catches over-broad group/socket rights." | Image scans do not replace checking runtime configs, Pods, host mounts, and API rights. |

## 15. Self-Check Questions with Explanations

**1. Why does seeing a device node under `/dev` not prove a process can use the device?**  
Because DAC/ACL checks by UID/GID, device cgroups, LSM, capabilities, driver rules, and device state still apply. The mount namespace only determines which paths appear.

**2. What are major/minor numbers used for?**  
They tell the kernel which driver class and device instance correspond to a device node; they do not grant process permissions.

**3. A UID 10001 process holds a supplementary GID matching a device node with mode `0660`. Is that enough to open the device?**  
It may pass group DAC checks, yet it still must satisfy device cgroup policies, LSM, driver checks/state, and actual presence of the device node.

**4. What is the difference between `--device` and `--privileged`?**  
`--device` targets a specific device and scoped rights; `--privileged` expands numerous privileges and relaxes protections with a vastly wider scope.

**5. Why is adding a user to the `docker` group commonly treated like granting root on a rootful Docker host?**  
Because a rootful Docker daemon accepts requests to manage containers, mounts, and host resources; a client with broad API access can instruct the daemon far beyond normal app rights.

**6. A Docker socket is bind-mounted `readOnly: true`. Can a client send a request to create a container?**  
Yes, if it can connect and the daemon/authorization allows it. A read-only mount option does not restrict HTTP methods.

**7. Can you deduce the socket's GID solely from the group name `docker` inside the image's `/etc/group`?**  
No. Check the numeric GID on the actual socket file alongside process group lists and ID mappings if user namespaces apply.

**8. Does `fsGroup: 2000` guarantee every PVC is writable?**  
No. It depends on the driver/storage, volume ownership policy, mode/ACLs, and actual rights; verify on the provisioned volume.

**9. What should be prioritized when an application needs a GPU?**  
Verify actual device requirements, driver/plugin, permissions/identity, node placement, and managed device allocation; avoid privileged or full hostPath unless strictly necessary.

**10. Why does CI with a Docker socket require threat modeling both images and registries?**  
Untrusted build code can gain broad daemon/runner privileges, compromising release secrets or artifacts; if unverified artifacts are deployed, build compromise propagates to runtime.

**11. After tightening Docker socket permissions, can you be sure all connected clients immediately lost access?**  
No. Existing open file descriptors/connections can persist; inspect active sessions, running containers, and apply procedural revocation.

**12. Can two containers in different namespaces share a GPU or access the same volume?**  
Yes, if granted the same device/data source by runtime and policies. Separate namespaces do not create independent copies of hardware or volumes.

## 16. DevSecOps Container Security Adoption Checklist

Before running a workload or approving a privilege change, verify:

- **Assets and needs:** inventory needed devices, volumes, runtime APIs, and data; assign owners and functional justification.
- **Actual identity:** know UID, primary GID, supplementary groups, user namespace mappings, and any groups reaching external resources.
- **Device rights:** record device type/major/minor, mode, ACLs, mount paths, device cgroup policy, drivers, and related capabilities.
- **Privileges:** workloads do not receive `privileged` or `CAP_SYS_ADMIN` out of habit; exceptions carry approvals and expirations.
- **Docker socket:** never mount host sockets into apps/untrusted CI; never use `docker` group access as a generic fix for permission errors.
- **Daemon/rootless:** identify rootful/rootless daemon, endpoints, authorization, remote TLS/SSH, and manageable asset scope.
- **Kubernetes:** use managed device plugins/drivers where suitable; check Pod specs, admission, RBAC, node pools, and real volume permissions.
- **Supply chain:** CI runners are properly isolated, registry push rights minimal, images carry provenance/SBOM/scans and are verified pre-deploy.
- **Visibility:** monitor group changes, sockets/hostPath, privileged flags, device requests, daemon and runtime behavior; keep secrets out of logs.
- **Recovery:** maintain runbooks scoping daemon/nodes, revoking credentials, verifying images/containers/volumes, and redeploying trusted environments.
- **Evidence:** base conclusions on running configurations, kernel/daemon data, and enforced policies; separate observations from assumptions.

### Core Takeaway

**User groups determine part of file, device, and socket permissions; device cgroups/drivers and kernel controls govern part of device access; the Docker socket can serve as a gateway to host administration APIs.** These three factors operate across different boundaries and must be evaluated together.

When hitting `permission denied`, the right question is never "how do I enable privileged?", but rather: *"Which exact permission does the process lack, what asset is granted, what else does that permission unlock, and how can we narrow the scope?"* Answering with metadata, policies, and authorized lab tests lets DevSecOps teams preserve application functionality without needlessly expanding the attack surface of containers, registries, runtimes, and hosts.
