# System Prerequisites for Rootless and User Namespaces

## Lesson Objectives and Scope

In the **Running Rootless** chapter of the `DEVSECOPS_CONTAINER_SECURITY` module, this lesson covers the prerequisites required **at the OS, kernel, user account, container runtime, filesystem, networking, and resource manager levels** before deploying rootless containers reliably. The focus is on **Linux user namespaces** and how tools like rootless Docker Engine, rootless Podman, and Kubernetes support or use this mechanism under **distinct models**.

The module addresses container security across the entire lifecycle: image design, building and vulnerability/SBOM checking, registry distribution, Linux privilege restriction, secrets protection, Pod/Kubernetes policy, runtime monitoring, and incident response. **Running rootless is a privilege-reduction measure when a container process or daemon is compromised, not a certification that the image or workload is safe.**

After this lesson, learners will be able to:

1. Distinguish **non-root containers**, **rootless container engines**, **rootful engines with `userns-remap`**, and **Kubernetes Pods using user namespaces**.
2. Explain the meaning of UID/GID mapping via `uid_map`/`gid_map`, subordinate IDs in `/etc/subuid` and `/etc/subgid`, and the `newuidmap`/`newgidmap` helpers.
3. Check kernel and Linux distribution policy readiness for unprivileged user namespaces, including cases restricted by LSM/sysctl or virtualization environments.
4. Evaluate cgroups v2, user-level systemd, delegation, session/lingering, rootless networking, and storage driver prerequisites.
5. Plan a rootless Docker or equivalent deployment, verify the **daemon is genuinely rootless**, and distinguish lab results from production readiness.
6. Recognize practical limitations around network ports, host bind-mount write permissions, overlay filesystems, devices, storage, and Kubernetes runtime/CSI integration.
7. Build a positive/negative test matrix, configuration troubleshooting workflow, and operational evidence for ongoing hardening, monitoring, and response.

> **Principle:** Do not fix rootless errors by enabling `--privileged`, adding users to the rootful daemon's `docker` group, opening host-wide write permissions, or disabling user namespace protections. Identify the **missing system prerequisite** and remediate within the appropriate scope and authority.

## 1. First, Distinguish the Four "Non-Root" Models

The terms "non-root", "rootless", and "user namespace" are often used interchangeably, yet they describe **different privilege layers**.

| Model | Under what identity does the daemon/runtime run? | What UID does the app process see? | Protection goal | Limitations |
| --- | --- | --- | --- | --- |
| **Non-root container** | May still be a **rootful** Docker daemon | E.g., UID `10001` inside container | Avoid granting UID 0 to the application | Does not reduce daemon privileges; does not prove user namespaces are used |
| **Rootless Docker Engine** | `dockerd` and managed containers run in an unprivileged user context, combined with user namespaces | May see UID 0 **inside** the container | Reduce privileges of both daemon and containers against the host | Features, host rights, and protection still depend on kernel, runtime, mounts, and UID mapping |
| **Rootful Docker + `userns-remap`** | `dockerd` still runs as **root** on host | Container UID 0 maps to an unprivileged UID on host in most cases | Reduce container process impact on host via ID mapping | Does not reduce privileges of the rootful daemon itself; exceptions and mounts need review |
| **Kubernetes Pod user namespaces** | Kubelet/CRI usually remain node-management services with their own privileges | Pod UID/GID mapped per runtime-supported mechanism | Separate Pod process identity from host UID/GID | **Does not mean** all of Kubernetes/container runtime runs rootless |

Another variant is **rootless Podman**, which generally runs containers managed by a regular user without requiring a long-lived central daemon like the Docker Engine model. Although the control architecture differs, it still requires kernel user namespaces, ID mapping mechanisms, and suitable filesystem/network prerequisites. Do not assume rootless Docker commands and features apply verbatim to Podman.

### 1.1. Scenario Question

An API deploys with `USER 10001` in its Dockerfile and `runAsNonRoot: true` in its Pod, yet the Docker daemon on the host runs as `root` and the client has access to `/var/run/docker.sock`. **The application is non-root, while the daemon is not rootless.** If an actor gains control over the rootful daemon via the socket, having a non-root image is insufficient to restrict Docker Engine API operations.

Conversely, a container created with rootless Docker Engine may show `uid=0(root)` when running `id` **inside the container**, yet that UID 0 is typically **mapped** to an unprivileged UID on the host. Inspect `uid_map`/`gid_map` and actual permissions to explain this; do not conclude it is host root.

### 1.2. Privilege Boundary Diagram

```mermaid
flowchart LR
    ADMIN[Unprivileged Linux user] --> ENGINE[Rootless engine / per-user service]
    ENGINE --> USERNS[Separate user namespace]
    USERNS --> PROC[Process in container sees UID 0 or app UID]
    PROC -->|UID/GID mapping| HOSTUID[Unprivileged UID/GID on host]
    PROC --> KERNEL[Shared kernel]
    KERNEL --> DAC[File permissions + capabilities + LSM + seccomp]
    HOSTUID --> DAC
    DAC --> RESOURCE[Host files / devices / network]
```

The diagram illustrates the goal of rootless: **container-side root UID does not equal host-wide root UID**. Yet rootless **still shares the kernel** and still requires evaluating kernel attack paths, the host account, bind mounts, the engine socket, and secrets.

## 2. How Do Linux User Namespaces Work?

### 2.1. Two Identity Spaces: Container and Host

A user namespace allows a process to see a set of UIDs/GIDs **different from the identifiers in the parent namespace**. The kernel exposes the mapping via files such as `/proc/<pid>/uid_map` and `/proc/<pid>/gid_map`. Privileges and capabilities are evaluated relative to the relevant user namespace; `CAP_SYS_ADMIN` inside a user namespace is not equivalent to having `CAP_SYS_ADMIN` in the host's initial user namespace.

An illustrative UID mapping example for a rootless process, **not mandatory values for every runtime**:

```text
          inside UID    parent/host UID    count
uid_map:         0              1001         1
                 1            200000     65536

Container UID 0  -> host UID 1001 (user owning the engine)
Container UID 1  -> host UID 200000
Container UID 2  -> host UID 200001
...
```

This example uses two non-overlapping ranges to visualize the principle, **not a fixed mapping formula**. Range order, specific UIDs, and ID counts can vary across Docker, Podman, runtimes, nested user namespaces, or OS configurations. A `uid_map` record has three columns: **starting UID in namespace, starting UID in parent namespace, range length**; only equate with "host UID" when the parent namespace is the appropriate host user namespace.

For `gid_map`, the same mechanism applies to groups. If a UID/GID falls outside the mapped set, file ownership operations, `chown`, or volume access may fail or appear as an overflow ID depending on context. A rootless container does not automatically gain the right to `chown` arbitrary files belonging to other users on the host.

### 2.2. User Namespaces vs. Mount, PID, Network, and Cgroup Namespaces

| Mechanism | What does it isolate? | Why must rootless still consider it? |
| --- | --- | --- |
| **User namespace** | UID/GID mapping and scope of many capabilities | Core of host privilege reduction, but does not create an independent kernel |
| **Mount namespace** | View of the mount tree and filesystem | Host bind mounts can expose sensitive data of the **host user itself** into the container |
| **PID namespace** | Process/PID tree | Rootless does not guarantee Pods/containers do not share PIDs with other processes |
| **Network namespace** | Interfaces, routes, ports, network stack | Rootless often needs user-mode networking, port forwarding, or restricted network privileges |
| **Cgroup namespace/cgroup v2** | View of cgroup hierarchy and delegated resource controls | CPU/RAM/PID limits still depend on the user service's cgroup management permissions |

**Important:** User namespaces prevent processes from reading/modifying arbitrary host objects if UID mapping is well-designed, but are not an absolute barrier against all kernel vulnerabilities. Some kernel attack surface arises from allowing unprivileged users to create new namespaces; this must be balanced against rootless benefits, hardening policies, and kernel patching.

### 2.3. Root Inside a Namespace Is Not Host Root

Suppose a process has UID 0 and `CAP_CHOWN` in its own namespace. When operating on a bind mount containing files owned by the host user, the outcome depends on UID/GID mapping, DAC/LSM, mount options, and filesystem permissions. If a file on the host is owned by host `root` and denies access to the mapped user, root **inside the namespace** does not automatically become `root` on the host to bypass that check.

Some operations are allowed by the kernel within the namespace owned by the user; operations on devices, mounts, networks, or objects in the host initial user namespace still require privileges **in the namespace owning the resource**. Therefore, analyze each capability's scope rather than concluding "rootless = zero capabilities" or "root in container = host-wide root".

## 3. Kernel and Linux Distribution Policy Prerequisites

This is the **first checkpoint**: if user namespaces are disallowed by the kernel/runtime/host policy, installing a rootless engine cannot fix the underlying prerequisite by itself.

### 3.1. Kernel Must Support User Namespaces

The Linux kernel and build/distribution options must support user namespaces, along with the namespace/mount/cgroup mechanisms required by the engine. On some systems, policy **blocks unprivileged user namespace creation** even if the kernel contains the code. Restrictions can come from sysctl, AppArmor/LSM, container-in-container policies, vendor configurations, or the runtime environment.

| Condition | How to Inspect | What if Unmet? |
| --- | --- | --- |
| User namespaces available in kernel | Kernel config/distribution docs; test creating an **unprivileged** namespace in an authorized lab | Rootless processes cannot create necessary namespaces |
| Policy permits **unprivileged** user namespaces | Check distro sysctls, LSM profiles, and actual errors; some distros restrict via AppArmor | May fail with `Operation not permitted` despite kernel support |
| Available user namespace quota | `user.max_user_namespaces` where present | May fail when hitting quota/config allowing very few namespaces |
| Kernel/runtime has needed storage/network features | Check OverlayFS/FUSE, user-mode networking, CRI or container engine version | Rootless may run with a slower driver or lack needed features |
| UID/GID mapping support | Kernel user namespaces, `uid_map`/`gid_map`, appropriate helpers | Cannot establish desired user/group mappings |

**There is no single sysctl shared across all distributions.** For example, `kernel.unprivileged_userns_clone` appears on some Debian/Ubuntu systems or patched kernels, while other systems **do not have** this sysctl. Newer Ubuntu releases may apply additional **AppArmor** restrictions on unprivileged user namespaces per profile, so toggling one sysctl may be insufficient. Read kernel/LSM messages and deployed vendor policies.

### 3.2. Read-Only Inspection Commands

Run on a Linux host **authorized for assessment**, without modifying sysctls or policies:

```bash
# View kernel and architecture; do not rely solely on version string to conclude support.
uname -r
uname -m

# Some distributions provide sysctls limiting user namespaces.
sysctl user.max_user_namespaces 2>/dev/null || true
sysctl kernel.unprivileged_userns_clone 2>/dev/null || true

# View namespace attached to shell process and current ID mapping.
readlink /proc/self/ns/user
cat /proc/self/uid_map
cat /proc/self/gid_map

# Check whether the unshare tool is available.
command -v unshare || true
```

`/proc/self/uid_map` of a **normal host shell** may show the initial user namespace mapping; it does not prove a rootless engine is operational. A `sysctl` returning > 0 is only a signal and does not guarantee LSM policy won't block it. When `sysctl` reports a missing key, evaluate the actual OS; do not treat it as an error and invent a sysctl.

### 3.3. Testing User Namespace Creation in the Lab

A quick useful test when permitted by the environment:

```bash
# Run only under a regular account, in an approved lab.
# -U: user namespace; -r: map current user to UID 0 inside.
unshare --user --map-root-user id
```

**Expected:** On success, `id` may print `uid=0` inside the **new user namespace**. This does not mean the process just received host UID 0. If the command reports `Operation not permitted`, inspect kernel config, user namespace policy, LSM, outer environment seccomp (e.g., nested container), namespace quota, and the `unshare` tool. Even a successful test **is insufficient** to confirm subordinate UID/GID mappings, cgroup delegation, storage, and networking are ready for the engine.

Do not disable kernel/LSM protections wholesale just to force the test to pass. Any host policy change requires an accountable operator, threat model, and approval because some environments intentionally restrict user namespaces to reduce kernel attack surface.

## 4. Subordinate UID/GID: Identifier Ranges for User Namespaces

### 4.1. Why Do Rootless Engines Typically Need `/etc/subuid` and `/etc/subgid`?

A regular Linux user only owns their own UID/GID. Containers often need to represent multiple users inside, such as `root`, `nobody`, `app`, `postgres`. When creating a user namespace, the runtime needs a **pool of IDs in the parent namespace** to map multiple internal UID/GIDs without colliding with other users' host identities.

Linux supports allocating **subordinate UID/GID ranges** to an account. In common administrative models, `/etc/subuid` and `/etc/subgid` describe ranges delegated to each user. **Hypothetical** example:

```text
# Example /etc/subuid content
deploybot:200000:65536

# Example /etc/subgid content
deploybot:200000:65536
```

The common format is `user:start-ID:ID-count`. The line above allocates `65536` subordinate IDs starting at `200000` for user `deploybot` in the respective UID/GID space. **UID and GID ranges are separate**; they do not need to start at the same number, though they must be allocated and controlled consistently. This is not the learner's real host configuration.

For rootless Docker Engine per standard setup docs, a user typically needs **at least 65,536 subordinate UIDs and 65,536 subordinate GIDs**. Other engines/mapping methods may have different specific requirements; always cross-check with your version and tool preflight checks.

### 4.2. Avoiding Overlapping Ranges or Accidental Host Privileges

| Rule | Why It Matters | How to Verify |
| --- | --- | --- |
| Allocate UID/GID ranges to the exact **user owning the rootless engine** | Helper tools must verify which IDs the user is authorized to map | Compare login account, `/etc/subuid`, and `/etc/subgid` entries |
| Do not share/overlap ranges across accounts unless intentionally designed | Can cause file ownership conflicts, muddle isolation and multi-engine ops | Use centralized account management, check full range during allocation |
| Do not arbitrarily pick UID/GIDs belonging to critical users/daemons as subordinate ranges | Increases risk of unintended resource access via mapping/ownership | Review host identity policy and ID registry |
| Sufficient range width per runtime requirements | Cannot represent image UID/GIDs or runtime fails | Check runtime messages and active `uid_map`/`gid_map` |
| Maintain stable mapping during data migration | Files on disk may carry numeric owner IDs from the old mapping | Plan backup, restore, migration, and permission tests |

Changing a user's subordinate ID range **after images/volumes already exist** can leave files owned by old numeric IDs. Do not edit `/etc/subuid` or `/etc/subgid` in production expecting all containers to keep working automatically. Account for storage migration, container downtime, and consistency across hosts.

### 4.3. The `newuidmap` and `newgidmap` Helpers

Some rootless engines use the `newuidmap` and `newgidmap` helper programs to set multi-line UID/GID mappings that a regular user cannot write directly. They are typically shipped via distribution packages related to **shadow/subuid** or **uidmap** and carry distribution-specific privilege/control mechanisms. These are limited-purpose helpers and **do not mean the entire daemon runs as root**.

In the standard model, helpers validate the ID ranges allocated to the user before establishing the mapping. Some systems support alternative mechanisms or release policies; do not arbitrarily assign SUID permissions to files or replace helper binaries with unapproved downloads.

**Read-only** commands:

```bash
# Identify the host user who will own the rootless engine.
id
id -u
id -un

# Locate helpers available on PATH.
command -v newuidmap || true
command -v newgidmap || true

# View subordinate ID ranges for the current user.
grep -F "$(id -un):" /etc/subuid /etc/subgid 2>/dev/null || true
```

If an organization uses nsswitch/subid via a directory service or custom setup, local files may **not reflect all identity sources**; verify via the actual management mechanism. `grep` only shows written entries, not whether mapping helpers work inside user namespaces or whether conflicts exist with other users.

### 4.4. Diagnosing UID/GID Mapping Errors

| Error or Symptom | Possible Cause | Controlled Remediation |
| --- | --- | --- |
| Rootless installer reports missing `/etc/subuid` or `/etc/subgid` | User has no allocated range or range is too narrow | Admin allocates non-overlapping range per policy; rerun preflight |
| `newuidmap`/`newgidmap`: not found | Missing helper package or incorrect PATH | Install from approved repository/OS package; verify package integrity |
| `newuidmap` returns permission error | Misconfigured helper or range, userns/LSM/`no_new_privs` restriction | Inspect kernel mechanism, UID mapping, and logs; do not enable general privileged mode |
| `chown`/image extract fails | Target UID/GID unmapped or filesystem lacks needed operation support | Review ID range, storage driver, volume owner, and image contents |
| Host files show unfamiliar numeric owners | Namespace IDs mapped to subordinate IDs on the host | Use `uid_map`/`gid_map` to explain; do not `chown -R` indiscriminately |
| Changing user/mapping makes data unreadable | Host filesystem retains numeric owners from old mapping | Plan volume conversion/restore with permission tests |

## 5. Supporting System Components for a Rootless Engine

### 5.1. Checking Engine and Component Versions by Distribution Method

Rootless capability depends on **container engine, rootless helpers, networking driver, storage driver, distro, and kernel**. With rootless Docker Engine, operators may encounter components such as **RootlessKit** (setting up user/network spaces and runtime utilities), `slirp4netns` (user-mode networking), `pasta` (a networking option on some platforms), and `fuse-overlayfs` (a storage option supporting overlay via FUSE). **Not every release requires all of these simultaneously**; actual installation must follow recommendations for the deployed engine/version and OS packages.

| Component | Role | Conditional Question |
| --- | --- | --- |
| **Kernel user namespaces** | Foundation for separating UID/GIDs and certain privileges | Permitted by kernel/LSM policy for regular users? |
| **Subuid/subgid + mapping helpers** | Allocate ID ranges and establish needed mappings | Does the engine user have suitable ranges and helpers? |
| **RootlessKit or engine-equivalent solution** | Initialize/maintain rootless environment and auxiliary services | Does version support current kernel/engine? |
| **User-mode networking** | Provide network connectivity and port forwarding without root host network ops | Is `slirp4netns`/driver available; do DNS/IPv6/port modes meet needs? |
| **Storage driver** | Store and layer image/container filesystems | Is rootless OverlayFS, `fuse-overlayfs`, or another driver supported? |
| **Systemd user service** (if used) | Manage daemon lifecycle per user | Are `systemctl --user`, `XDG_RUNTIME_DIR`, user manager, and lingering appropriate? |
| **Cgroup v2 + delegation** | Enforce CPU/memory/pids resource limits per user permissions | Does the user service actually have control over needed controllers? |
| **Seccomp/LSM** | Maintain additional syscall/access barriers | Are profiles rootless-compatible and enforced by the runtime? |

### 5.2. Environments Unsuitable for Rootless

Some systems have kernels that are too old, filesystems lacking appropriate overlay support, blocked user namespace policies, missing rootless helper packages, or run inside a provider-restricted VM/container blocking namespace creation. In such cases, evaluate risk-based options: **upgrading the OS/kernel or choosing another environment** is usually better than disabling host protections wholesale.

Do not assume rootless **strictly requires** one single kernel version for every feature. For instance, rootless OverlayFS and idmapped mounts have specific version/patch and filesystem conditions; `fuse-overlayfs` can serve as an alternative on supported systems. Cross-reference the runtime's support matrix against the actual kernel/OS and run tests.

### 5.3. User Namespaces in Nested Container/CI Environments

When a rootless engine runs **inside a container** or CI runner, it is also subject to the **parent container's** policies. The outer Pod/container may block `unshare`, `clone`, mount/FUSE devices, `/proc` mapping, cgroup delegation, or required capabilities/syscalls. A failed `unshare` test in CI **is not enough** to conclude the host kernel lacks user namespace support.

Trust boundaries must be documented at two layers: host → runner container and runner container → child rootless engine. Do not use `--privileged` on multi-tenant runners or mount the rootful daemon socket just to "make rootless work"; doing so can nullify most intended benefits. If image builds are needed in CI, consider platform-supported rootless builders, isolated runners, and separate evaluation workflows.

## 6. Cgroups v2, Systemd User Session, and Lifecycle Conditions

### 6.1. A Rootless Daemon Does Not Automatically Control All Cgroups

**Cgroups** are a resource-management mechanism, distinct from user namespaces. A rootless daemon can run containers yet still lack permission to configure certain CPU/RAM/PID limits if the OS **has not delegated controllers** to the user service. With rootless Docker, support for resource-limiting options generally depends on **cgroup v2 + systemd** and delegated controllers; in non-compliant environments, certain flags may be ignored or the engine may warn of restrictions, depending on version.

This matters for both **security and stability**: if memory/pids limits are not enforced, a buggy or abused application can consume more user/node resources than intended. Rootless privilege reduction does not automatically create resource limits.

### 6.2. Inspecting System Cgroups

```bash
# cgroup2fs typically indicates cgroup v2 unified hierarchy.
stat -fc %T /sys/fs/cgroup

# Read controllers exposed by the system; contents depend on node.
cat /sys/fs/cgroup/cgroup.controllers 2>/dev/null || true

# Check user manager if environment uses systemd.
systemctl --user status 2>/dev/null || true

# Check user session info, if loginctl is present.
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

`cgroup2fs` signals the machine uses cgroup v2 at the inspected path, but **does not prove controllers have been delegated to the user**. Confirm by reading how the cgroup hierarchy is managed, checking engine info (`docker info` once installed), and **testing CPU/RAM/PID limits on a lab workload**. A `--memory` flag appearing in a command does not mean the kernel enforced it if the engine warns it is unsupported.

### 6.3. `systemctl --user`, `XDG_RUNTIME_DIR`, and Linger

On systemd systems, a rootless daemon can run as a **user-level service**. Sockets and transient state typically attach to `XDG_RUNTIME_DIR` (e.g., `/run/user/<UID>`), while image/data roots live in the user's data directory. The systemd user manager and runtime directory follow login session lifecycles; logging out may stop the service unless proper persistence is configured.

```bash
# Read-only status of the current user.
printf 'UID=%s\nUSER=%s\nXDG_RUNTIME_DIR=%s\n' \
  "$(id -u)" "$(id -un)" "${XDG_RUNTIME_DIR:-UNSET}"

systemctl --user status docker 2>/dev/null || true
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

On some systemd environments, **`loginctl enable-linger <user>`** (executed by an administrator authorized for account management) allows the user manager to stay running after logout and start at boot per policy. This is a **host-level operational/security change**, not a mandatory flag for all rootless tools or non-systemd init systems; review resource ownership, service lifecycle, and user privileges before enabling.

Errors such as `Failed to connect to bus`, missing `XDG_RUNTIME_DIR`, or a non-running user manager can occur when using `sudo su`/`su` without creating a proper user session, inside minimal CI sessions, or in environments lacking systemd user services. **Do not fix this by running a rootless daemon from a root shell**; use a supported login session/user service workflow or platform equivalent startup mechanism.

## 7. Filesystem, Image Storage, and Bind Mount Conditions

### 7.1. Rootless Engine Requires a User-Manageable Data Root

Rootless engines typically store image layers, metadata, and writable container layers in a **user-owned data directory**. For rootless Docker on Linux, the default location is usually under `$HOME/.local/share/docker` (affected by `XDG_DATA_HOME` or engine config). Do not confuse this with the rootful daemon's `/var/lib/docker`: these are **two separate storage environments**.

Evaluate the storage location before installation:

- Does the user have permission to create/write files, perform ownership operations under UID mapping, and sufficient disk quota?
- Does the filesystem support **the engine's chosen driver** and semantics required for image layers?
- Is the home directory on NFS or a shared filesystem restricted for user namespaces/overlay/ownership?
- Are secure backup/restore mechanisms in place for image metadata and **volumes holding persistent data**?
- Are there disk encryption policies, inode/disk quotas, logging, and cache cleanup to prevent exhaustion?

**NFS/network home shares require special scrutiny:** some engines, notably rootless Docker, **do not support placing data-root on NFS** in standard operation. Even if a home directory is readable/writable, that filesystem may not support user namespace mappings, OverlayFS, or required ownership operations. Prefer local storage supported by runtime docs or design a dedicated data-root partition.

### 7.2. OverlayFS, `fuse-overlayfs`, `vfs`, and Idmapped Mounts

| Mechanism | Meaning | When Suitable | Limitations |
| --- | --- | --- | --- |
| **OverlayFS/`overlay2`** | Kernel-level layered filesystem | Rootless if supported by kernel and filesystem/distribution | Rootless overlay requires specific kernel/patch, backing filesystem, and runtime conditions; do not infer from `uname -r` alone |
| **`fuse-overlayfs`** | Overlay implementation via FUSE, usable for rootless | Environments unable to use native kernel overlay yet | Depends on `/dev/fuse`, helper, FUSE policy, and performance; not always installed by default |
| **`vfs`** | Simpler layer-copying driver | Compatibility/investigation option on some systems | Can consume significant disk space and I/O; evaluate before production |
| **Idmapped mounts** | Allows different UID/GID interpretation on a mount per kernel/filesystem support | Improves file ownership handling in user namespace environments when supported by runtime | Does not apply to all filesystems, volumes, kernels, or CSI drivers |

On common Linux systems, native OverlayFS inside user namespaces typically needs a sufficiently recent kernel (e.g., broad support emerged around kernel 5.11 or distributions with backported patches); `fuse-overlayfs` can be used on other supported systems. **This is directional guidance, not an absolute version rule:** check engine release notes, mount filesystem, FUSE availability, and the driver actually used by the daemon.

If the runtime unexpectedly falls back to `vfs`, workloads might run but image builds/pulls will be slow, disk-heavy, and cause operational incidents. Running a single container successfully **does not prove storage is production-ready**; test image sizes, build speeds, cleanup behavior, and disk usage under load.

### 7.3. Bind Mounts and File Permissions: The Most Common Error Source

Suppose a rootless engine owned by host user `deploybot` needs to mount `/srv/reports` into a container. Rootless does not grant that user permission to read host files restricted to UID 0 or another account. Read/write access inside depends on:

1. Host filesystem permissions and ACLs.
2. Container/user namespace UID/GID mapping.
3. Permissions of the host user owning the rootless daemon.
4. SELinux/AppArmor policies, mount flags, and idmapped mount support if present.
5. Container process permissions (`USER`, `--user`, Kubernetes `runAsUser` depending on platform).

```text
Host: /srv/reports owned by root:root, mode 0700
  |
  +-- Rootless engine run by deploybot (host UID 1001)
        |
        +-- Container process sees uid=0 inside namespace
              |
              +-- Still CANNOT read host root:root mode 0700 files
```

**Do not fix this with `chmod -R 777` or `chown -R` across production data to a random subordinate UID.** The right approach is identifying who needs access, using an approved managed volume or narrowly scoped ACL/ownership, and testing read/write on dummy data under the real mapping.

### 7.4. Read-Only Filesystem Checks

```bash
# Identify where the home directory resides and its filesystem type (if findmnt exists).
findmnt -T "$HOME" 2>/dev/null || true

# Check disk space and inodes at home; modifies no data.
df -h "$HOME"
df -i "$HOME"

# Read-only permissions and owner of a hypothetical data-root directory.
ls -ld "$HOME" "$HOME/.local" "$HOME/.local/share" 2>/dev/null || true

# Check whether fuse-overlayfs is installed; does not infer active driver.
command -v fuse-overlayfs || true
```

`findmnt` or `fuse-overlayfs` may not be installed; that is an inventory finding, not automatically an error. Once the engine runs, inspect the **effective storage driver** and test pull/build/write operations on the actual target filesystem.

## 8. Networking Conditions: User-Mode Networking and Port Restrictions

### 8.1. Why Doesn't Rootless Configure Networking Like a Rootful Daemon?

Creating bridges on the host, managing iptables/nftables in the host network namespace, or binding privileged ports can require privileges regular users lack. Rootless engines therefore commonly use **user-mode networking or RootlessKit/engine-specific mechanisms** to connect containers to the network, NAT, and port forwarding. Rootless Docker and rootless Podman may use different backends; do not extrapolate commands from one product to the other.

```mermaid
flowchart LR
    CLIENT[HTTP client] --> HOSTPORT[Host port forwarded by rootless port driver]
    HOSTPORT --> USERNET[RootlessKit / user-mode network]
    USERNET --> APP[App inside container]
    APP --> USERNET
    USERNET --> EGRESS[DNS / outbound network per host policy]
```

Each layer introduces points to verify: is source IP preserved, does DNS work, are IPv6/UDP supported as required, how is performance under load, how do firewall rules and flow visibility behave, and how are services on host/loopback reached?

### 8.2. Low Ports and Bind Privileges

On Linux, binding **ports below `net.ipv4.ip_unprivileged_port_start`** may require corresponding privileges in the relevant network namespace; typically ports like 80/443 are considered privileged by default. A rootless daemon may fail to publish port 80 directly on the host via standard forwarding if required privileges are absent.

Preferred design options:

1. **Application/container uses unprivileged ports**, such as 8080/8443.
2. **Platform-managed reverse proxy/Ingress** accepts 80/443 and forwards to an allowed rootless port.
3. For very specific needs, evaluate narrowly scoped bind privileges for a port helper or sysctl adjustment **by an administrator**; understand the impact on other applications and apply only under approved exceptions.

Do not lower `net.ipv4.ip_unprivileged_port_start` host-wide or assign capabilities to arbitrary binaries solely because rootless port forwarding reports `permission denied`. A host-level sysctl or file capability change can widen scope beyond the intended workload and must be reviewed as a **host security change**.

### 8.3. `--network=host` and the Meaning of "Host"

In some rootless Docker models using RootlessKit, `--network=host` may refer to the **network namespace used by the daemon/rootless environment**, **not necessarily the Linux host's initial network namespace** as learners expect from rootful Docker. In other engines, semantics may differ. Therefore:

- Do not assume every rootless container with `--network=host` can reach host `127.0.0.1` like a rootful process.
- Do not assume Kubernetes NetworkPolicy applies identically if workloads use a rootless engine outside Kubernetes.
- Measure **from both the container and the host**, in the exact runtime/network backend, checking IPv4/IPv6, port listeners, and DNS.

If an application depends on host IP/ports, redesign endpoint discovery or explicit proxying instead of enabling privileged mode to "act like rootful". For exposing services to the Internet, rootless does not replace application TLS, ingress policies, firewalls, or rate limiting.

### 8.4. Minimum Network Measurements

| Test | Expected Result | Why Needed |
| --- | --- | --- |
| Container resolves DNS of permitted service | Succeeds via proper resolver | User-mode DNS may differ from host/default network |
| Container calls approved HTTPS endpoint | Succeeds, certificate verified | Rootless does not automatically ensure TLS or network access policy |
| Reverse proxy → rootless app port 8080 | Returns expected content/health check | Verifies actual port publishing |
| Network outside allowlist → host admin service | Denied | Prevents mistaking rootless networking for a firewall |
| High concurrency, large payloads | Meets latency/error budget | Userspace networking/port forwarding can add overhead |
| Server logs record expected client IP | Verified with specific backend | Some port drivers alter the source IP seen by the app |
| Service restart/login/logout or reboot | Connectivity recovers per SLA | Network helpers and user daemons have distinct lifecycles |

## 9. Deploying Rootless Docker Engine in an Approved Lab Environment

### 9.1. What to Verify Before Starting

Choose a **dedicated Linux lab machine or VM**, with no production workloads and no untrusted shared runners. Prepare a regular user with supported home directory/storage; valid subordinate UID/GID ranges; helpers; kernel permitting user namespaces; matching version of the rootless engine package; and systemd user manager if managing the service via systemd.

**Do not use `sudo` to turn rootless engine installation into a rootful daemon**, and do not delete existing packages/rootful Docker actively used on the host. On hosts having both rootful and rootless daemons, verify the CLI context/socket before every command because they manage **two separate sets of containers and images**.

### 9.2. Reference Procedure

Docker provides a rootless setup tool on supported distributions, commonly named `dockerd-rootless-setuptool.sh`. The following syntax is for reference **after the corresponding package has been installed from a trusted source**, and after the admin has granted subordinate IDs/host permissions:

```bash
# First check tool presence under the regular account.
id -u
command -v dockerd-rootless-setuptool.sh || true
command -v newuidmap || true
command -v newgidmap || true

# ONLY IN AN AUTHORIZED LAB, under a regular account,
# after all prerequisites are confirmed:
dockerd-rootless-setuptool.sh install
```

The `install` command **modifies user-level configuration** and may create user services/contexts depending on version; do not run it merely as a read-only check and do not run it on unapproved production hosts. If packages are missing or the OS is incompatible, follow distribution/runtime guidance rather than downloading and running unverified scripts.

On systems where the systemd user service was created successfully, user management commands may be:

```bash
# Run only in the lab environment after successful rootless setup.
systemctl --user status docker

# When operationally required to allow the user service to auto-start with user manager:
systemctl --user enable --now docker
```

Whether the service stays running across logout/reboot depends on the user manager and linger policy discussed earlier. `systemctl --user` manages **user services**; do not confuse it with `sudo systemctl ... docker`, which manages the system-wide daemon.

### 9.3. Verifying the Correct Docker Socket and Context

Rootless Docker typically listens on a socket such as `/run/user/<UID>/docker.sock`, unlike rootful `/var/run/docker.sock`. The setup tool in some versions creates a Docker context named `rootless`, though **do not assume it exists on every installation**. Check first:

```bash
# List Docker contexts available to the current user.
docker context ls

# If the rootless context was created by setup, inspect explicitly.
docker --context rootless info

# Alternative if the rootless socket is at a confirmed location:
docker -H "unix:///run/user/$(id -u)/docker.sock" info
```

In `docker info` output, inspect **Security Options** for the `rootless` indicator, **Docker Root Dir**, storage driver, cgroup driver/controllers, and context/daemon endpoint. Do not conclude rootless solely from `docker version` succeeding, as that command may be talking to the system rootful daemon or another context. **Do not switch the default context without documenting why**, since creating/deleting containers on the wrong daemon can break workflows.

Machine-readable inspection commands:

```bash
# You can replace --context rootless with the corresponding verified socket.
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Inspect endpoint of an existing Docker context in the lab environment.
docker context inspect rootless
```

If `docker context inspect rootless` reports the context does not exist, that is a finding to investigate, not a reason to connect to `/var/run/docker.sock` and report rootless complete. If `docker info` warns that **cgroup-related settings are not supported**, record it and test resource enforcement rather than ignoring it.

### 9.4. Checking Actual UID Mapping, Not Just Context Name

In a test image containing `id`, `cat`, and matching CPU architecture, you can run inside the confirmed lab rootless Docker:

```bash
# Run ONLY on the rootless engine in the LAB; replace image with an approved digest.
docker --context rootless run --rm \
  registry.example.com/security-lab/id-tools:approved \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Expected output is the **internal** UID/GID and mapping showing the corresponding namespace. If `id` prints `uid=0`, cross-check `uid_map` against the host user and subordinate ranges rather than calling it host root. If the image lacks a shell/`cat` (e.g., distroless), use an approved official test image or authorized runtime observability; do not enable privileged mode to read processes.

**Stronger rootless evidence than a single `id` line:** engine process/daemon identity, socket endpoint, `docker info` SecurityOptions, in-process UID/GID mapping, storage driver, cgroup behavior, and appropriate functional tests.

## 10. Rootless Podman and Other Runtimes: Same Principles, Different Workflows

Podman can run rootless containers under a control model different from Docker Engine. Some releases use network backends like `slirp4netns` or `pasta` and storage like native overlay/FUSE depending on kernel support and config. Therefore, user namespaces, subuid/subgid, rootless networking, cgroup delegation, and filesystems remain **essential prerequisites to evaluate**, but **never use `dockerd-rootless-setuptool.sh` to install Podman**.

### 10.1. Checking Rootless Podman Behavior

In a Linux lab environment **where Podman is installed from an approved package**, you can run:

```bash
# Check the Linux host identity of the user running the command.
id -u

# View runtime information running under the current user.
podman info

# If the Podman version supports this field, inspect rootless via format.
podman info --format '{{.Host.Security.Rootless}}'

# List containers belonging to the current user; does not claim visibility into other users' containers.
podman ps -a
```

Formatting flags depend on the Podman version; if unsupported, read `podman info` and accompanying docs. Do not run `sudo podman` and treat its output as representing the current rootless user. Some rootless Podman setups use `systemd --user`/Quadlet or user-level socket services; those also require identity, runtime directory, and linger management following the same principles.

### 10.2. Rootless Podman Does Not Eliminate Bind Mount and Socket Risks

Anyone controlling rootless Podman can read/write data accessible to **that host user**, depending on mounts and permissions. If the user holds SSH credentials, registry tokens, cloud CLI configs, or secrets in their home directory, bind-mounting those areas into a container can expose credentials if the application is exploited. Rootless design should combine **dedicated service accounts, avoiding mounting the entire `$HOME`, and excluding unrelated secrets from containers**.

## 11. Kubernetes: Pod User Namespaces Are Not Rootless Kubelet

### 11.1. The Concept of `hostUsers: false`

Kubernetes has a mechanism supporting **Pod user namespaces** via the `spec.hostUsers` field in suitable platform versions/configurations. When `hostUsers: false`, the intended meaning is that the Pod uses a **separate user namespace** rather than directly sharing the host's user namespace. Internal UID/GIDs are mapped by the container runtime per platform policy.

```yaml
# DIRECTIONAL EXAMPLE ONLY; check Kubernetes version,
# CRI, kernel, volume/CSI, and admission policy before applying.
apiVersion: v1
kind: Pod
metadata:
  name: userns-demo
  namespace: security-lab
spec:
  hostUsers: false
  hostPID: false
  hostIPC: false
  hostNetwork: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: registry.example.com/security-lab/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

The `hostUsers: false` field **does not prove kubelet, CRI runtime, or host daemons run rootless**. Nodes may still be managed by high-privilege system services. This is a **layer isolating Pod process identity**; it complements `runAsNonRoot`, seccomp, capabilities, LSM, and PSS without replacing them.

### 11.2. Cluster Compatibility Prerequisites

| Layer | Condition to Verify | Consequence When Incompatible |
| --- | --- | --- |
| **Kubernetes API/kubelet version** | Field support and user namespaces feature status; admission policy allows declaration | Field may be rejected, feature disabled, or lack expected semantics |
| **CRI/runtime** | Runtime (containerd/CRI-O and underlying OCI runtime) supports Pod user namespace/ID mappings | Pod fails during sandbox/container creation |
| **Linux kernel + FS** | User namespaces and appropriate mount/ID mapping mechanisms | File access/volume mounts fail despite valid PodSpec |
| **Volumes/CSI** | Do volume plugins and filesystems support the requested Pod user namespace mode? | Incompatible mount, mis-translated file owners, or Pod rejected |
| **Pod feature combinations** | Are host namespaces, hostPath, privileged, and specific options compatible with this version? | Combinations may be disallowed or break isolation goals |
| **Security/observability policy** | PSA, admission webhooks, SELinux/AppArmor, logging, and tracing understand the new UID mapping | False alerts, policy rejections, or missing audit trails |

**There is no guarantee that "all modern Kubernetes clusters support it"** without verifying the API server, kubelet, container runtime, kernel, feature-gates, and volume types. Stability status (*alpha/beta/stable*) of the feature and supported combinations can change across versions; operational docs must lock down exact versions and compatibility matrices.

### 11.3. File Ownership When a Pod Uses a User Namespace

A Pod workload may see UID `10001` inside the container while the underlying host volume holds a different numeric UID per ID mapping. When CSI volumes, local volumes, `emptyDir`, or filesystems enforce specific ownership/SELinux mechanisms, inspect how the runtime and kubelet handle them. Do not run `chown -R 10001` on the host because the ID inside the Pod **does not necessarily match** the ID on the host.

`fsGroup`, volume ownership, idmapped mounts, and `runAsUser` address **different aspects**; a configuration using `fsGroup` still needs testing on the exact volume type and CSI version. In environments with PVCs holding real data, back up and test restore before switching UID mappings.

### 11.4. Restricting Host Namespace Sharing and Mounts

When adopting Pod user namespaces, combinations that expand host privileges must be strictly evaluated. Sharing host PID/IPC/network or sensitive `hostPath`s may conflict with feature requirements/limits in the active version, or weaken isolation goals. Rely on API/CRI validation and **positive/negative tests** for the target cluster.

The baseline principle remains unchanged: standard applications should use `hostPID: false`, `hostIPC: false`, `hostNetwork: false`, `privileged: false`, avoid `hostPath`/sockets, run non-root, and retain seccomp/LSM. **Do not enable `hostUsers: false` to legitimize a Pod requesting `privileged` and full host access.**

### 11.5. Inspecting PodSpec and Execution Status

**Read-only** commands on a cluster learners are authorized to view:

```bash
# Read actual configuration, events, and the node where the Pod is scheduled.
kubectl -n security-lab get pod userns-demo -o yaml
kubectl -n security-lab describe pod userns-demo
kubectl -n security-lab get events --sort-by=.lastTimestamp

# View template and running Pods of a managed workload.
kubectl -n security-lab get deployment <deployment-name> -o yaml
kubectl -n security-lab get pods -o wide
```

When a Pod fails to start, read the **exact reason**: unsupported API field, admission rejection, runtime userns sandbox failure, volume ID mapping, or image error. Do not look solely at `Pending` status and conclude the kernel lacks support. Even a `Running` Pod does not prove UID mapping is right on the node; runtime/process evidence and proper volume tests are needed.

## 12. What Risks Does Rootless Reduce, and What Does It Not?

### 12.1. Conditional Security Benefits

In the traditional rootful Docker model, the daemon wields extensive privileges to manage images/containers, mounts, and resources. A rootless daemon shifts control operations to an unprivileged account with user namespaces, making it **harder for an actor compromising the daemon or process to gain host root directly from that daemon's privileges**. This is a major improvement for developer environments, build runners, and suitably designed applications.

However, an actor compromising the rootless user can still access **data and credentials belonging to that user**, manage that engine's containers/images/volumes, disrupt resources allocated to the user, and exploit other vulnerabilities if present. Do not share the same rootless user across untrusted applications at different trust levels merely because "both are non-root".

### 12.2. Threat and Condition Matrix

| Threat | What Rootless Can Reduce | What Rootless Does Not Automatically Handle | Controls Still Needed |
| --- | --- | --- | --- |
| Application process RCE | No automatic host root via UID mapping | Actor still holds namespace UID/permissions, app secrets, and network access | Patching, non-root, capabilities, seccomp/LSM, RBAC/network |
| Exposed Docker Engine API | Rootless daemon has narrower host privileges than rootful daemon | Client can still manipulate all engine containers and user data | Socket/TLS/SSH protection, authz, auditing, account separation |
| Container secret exposure | Reduces certain host manipulation paths if permissions isolated properly | Mounted/env/token secrets remain readable by authorized processes | Secret manager, token scoping, rotation, no excess mounts |
| Kernel/runtime vulnerability | Some attack paths needing host root/capabilities disappear | Kernel remains shared; user namespaces introduce their own attack surface | Patching, LSM/seccomp, node hardening, runtime updates |
| Misconfigured Docker/Podman volume permissions | Reduces risk of accidentally writing host root resources outside mapping | Mounting directories owned by the user can still cause data loss | Narrow volume/ACL scope, backups, read-only where appropriate |
| Resource abuse | Does not grant full host privileges for controlling the engine | Without cgroup delegation, resource limits may not enforce | Cgroup v2, systemd delegation, limits, and runtime monitoring |
| CI credential exposure | Does not grant build code host root by default via rootless daemon | Runner user may still hold over-privileged registry/SSH/cloud tokens | Runner isolation, secret hygiene, scoped identities |
| Network attack/exfiltration | Rootless networking may restrict certain host operations | Outbound connections can still proceed per user/container network rights | Egress controls, DNS/TLS authn, logs, and network policies |

### 12.3. Bounded Scenario Modeling

**T-ROOTLESS-01 — CI build runner:** A malicious dependency runs inside a build job capable of calling the runner user's Docker API. If it hits a rootful daemon/socket, impact can reach the rootful host. If it hits an isolated rootless daemon, the actor is typically limited to the runner user/namespace; however, **registry push tokens and runner user artifacts remain at risk**. Hence the design needs a rootless builder **and** removal of release credentials from untrusted jobs.

**T-ROOTLESS-02 — Host volume:** A rootless service bind-mounts the daemon user's entire `$HOME`. An actor exploits RCE in the app and reads credentials from the mounted directory. Rootless does not block this because the host user **already had permission to read those files**. The solution is mounting only required paths, assigning dedicated accounts, scoping secrets, and using read-only mounts where suitable.

**T-ROOTLESS-03 — Kernel attack surface:** A distro allows unprivileged user namespaces; an actor who is already a local unprivileged user or has a process foothold attempts to exploit a namespace-related kernel vulnerability. Rootless does not eliminate this risk; the host needs kernel updates, restricted untrusted execution, and LSM/seccomp where feasible. **Do not infer from user namespace presence that a machine definitely contains a specific vulnerability.**

**T-ROOTLESS-04 — Unenforced cgroup limits:** A rootless batch worker hits a bug causing excessive process spawning. If user-level cgroups lack the `pids` controller or effective limits, impact can spill over to other processes under the same user or node. Verify limits are actually enforced, not merely declared on the command line.

```mermaid
flowchart TD
    A[Foothold: app vulnerability or CI job] --> B{Is engine genuinely rootless?}
    B -->|No| C[Assess rootful daemon/socket privileges]
    B -->|Yes| D[Bounded by UID/GID mapping + host user]
    D --> E{Other mounts/credentials/kernel rights present?}
    E -->|Yes| F[Risk to user data, resources, kernel, network]
    E -->|No or restricted| G[Reduced blast radius, not zero]
    C --> H[Node and workloads may be impacted per actual privileges]
    F --> I[Verify permissions, enforce policies, logs]
    G --> I
```

**Key takeaway:** Never use rootless as a reason to skip image signing, SBOMs, container scanning, supply-chain reviews, Pod Security Standards, or runtime monitoring. These layers address distinct attack vectors and must work together in `DEVSECOPS_CONTAINER_SECURITY`.

## 13. Pre-Deployment Readiness Assessment Matrix

To avoid debates over "kernel is new enough so it works", check across **independent layers**. Each item must carry evidence labeled `PASS`, `FAIL`, `INCONCLUSIVE`, or `NOT_APPLICABLE`; never mark `PASS` merely because a default value was observed.

| ID | Condition / Objective | Verification Method | Required Outcome Before Rollout |
| --- | --- | --- | --- |
| `PRE-01` | Kernel and policy allow unprivileged user namespaces | Kernel/distribution info, `unshare --user --map-root-user id` in lab, LSM logs | Namespace created under regular user, policy approved |
| `PRE-02` | Subordinate UID/GID ranges properly allocated | `/etc/subuid`, `/etc/subgid` or real identity source, conflict review | Sufficient range, no unintended overlap |
| `PRE-03` | Valid mapping helpers | `command -v newuidmap newgidmap`, runtime startup | Helpers match version/permissions, no mapping errors |
| `PRE-04` | Engine/runtime supports rootless and target OS | Engine/CRI version, installer preflight, package integrity | Compatible support matrix, no untrusted scripts installed |
| `PRE-05` | Cgroups v2/delegation meets limits | `stat -fc %T /sys/fs/cgroup`, cgroup controllers, runtime info, limit tests | CPU/memory/pids enforced or approved exception |
| `PRE-06` | User manager and socket lifecycle operational | `systemctl --user`, `XDG_RUNTIME_DIR`, linger policy if needed | Service runs/restarts/reboots per requirements |
| `PRE-07` | Supported storage driver and filesystem | `findmnt`, Docker/Podman info, pull/build, disk quota test | Right driver, no ownership/layer errors, adequate performance |
| `PRE-08` | Valid bind mounts and volume ownership | UID map, host ACL/LSM, read/write test on dummy data | No overly broad host permissions needed; data backup/restore works |
| `PRE-09` | Correct networking/DNS/port forwarding | DNS, TLS, reverse proxy, egress, and load tests | Service on right port, latency/SLO and network ACLs proven |
| `PRE-10` | Rootless actually selected | `docker info` SecurityOptions, socket, engine process identity, UID map | Not accidentally connected to rootful Docker context |
| `PRE-11` | Credentials and socket protected | Service user home, socket permissions, SSH/registry token review | No shared secrets or unnecessary home/socket mounts |
| `PRE-12` | Kernel/engine/runtime patched and monitored | Patch policy, image trust, SecOps coverage, runtime alerts | Rootless acts as **one layer** in defense in depth |
| `PRE-13` | Recovery plan tested | Service lifecycle, storage restore, profile rollback | Owner, timeline, and executable recovery steps |

**Status classification:**

- `PASS`: check has evidence on the target engine/kernel/filesystem/node group.
- `FAIL`: required condition unmet or negative test shows unintended privileges are reachable.
- `INCONCLUSIVE`: missing info, unauthorized to test, or result fails to prove the target boundary.
- `NOT_APPLICABLE`: condition **justifiably** does not apply, e.g., not using systemd user services; alternative operational method must be documented.

**Without `PASS` on `PRE-10`, do not claim the system runs rootless**, even if the application's `runAsNonRoot` is set. **Without `PASS` on `PRE-05`, do not promise cgroup resource limits are enforced**, even if containers start.

## 14. Positive and Negative Verification in a Rootless Lab

### 14.1. Minimum Test Plan

| Test ID | Positive Test (Must Succeed) | Negative Test (Must Be Restricted) | Layer Proven |
| --- | --- | --- | --- |
| `T-USERNS` | Regular user creates namespace and sees mapped IDs | No host root privileges merely because `id` in namespace is UID 0 | Kernel user namespace and UID mapping |
| `T-ENGINE` | Rootless Docker context connects to user-level daemon | Rootful context/socket unusable by rootless jobs | Daemon identity and endpoint |
| `T-UIDMAP` | Test image `id` and `uid_map` match expected mapping | Container cannot read/write host data outside user permissions | UID/GID mapping and host DAC/LSM |
| `T-STORAGE` | Pull image, write valid volume, restart, read data | Test root-owned file does not become writable via rootless | Storage + bind mount permissions |
| `T-RESOURCE` | `--memory`, `--pids-limit` applied and normal app runs | Exceeding limit in safe test is bounded by cgroup | Cgroup v2/delegation and enforcement |
| `T-NETWORK` | App exposed via unprivileged port; DNS/TLS work | Targets outside allowlist or unauthorized host ports do not open | Rootless networking and firewall |
| `T-SESSION` | Engine recovers as required after logout/reboot | User service does not accidentally alter system rootful daemon | User-level service and lifecycle |
| `T-CI` | Trusted job uses right builder and scoped registry credential | Untrusted PR job lacks production sockets/credentials | Build isolation and identity |
| `T-K8S-USERNS` | Pod `hostUsers: false` runs with compatible volume on supported cluster | Policy-violating/unsupported Pod userns combo rejected for right reason | Kubernetes API/CRI/kernel compatibility |

A negative test is only `PASS` if **the target is blocked by the intended mechanism**: e.g., failing to read a host file **due to DAC/LSM under valid UID mapping**, rather than because the file did not exist in the volume; or a Pod rejected due to unsupported `hostUsers`, not because of a wrong placeholder image digest. Record the exact enforcement point.

### 14.2. Lab Example Checking Mapping and Host Permissions with a Dummy File

In a **dedicated lab machine**, the admin can prepare two test assets containing no real data: a directory writable by `deploybot` and a root-owned directory with restricted permissions. The rootless container mounts only the allowed area, **never mounting production `/etc`, `$HOME`, or `/var/run/docker.sock`**.

Logical workflow:

1. Verify user `deploybot` has subordinate IDs and the rootless engine actually runs under that user.
2. Using an approved test image, run a container with **`deploybot`'s own test volume**.
3. Read `id`, `/proc/self/uid_map`, `/proc/self/gid_map`; write a test file into the valid volume.
4. Check on the host that the new file appears with the expected mapped numeric owner.
5. For the host-permission negative test, use a **pre-created dummy root-owned resource** from the admin and attempt only an authorized benign read; prove user namespaces do not grant host root access.
6. Remove test workloads, clean test artifacts **solely inside the lab directory**, save results, and leave other host data untouched.

This is a boundary verification exercise; there is no need to build or run a container escape exploit. Never use `chmod 777` or `chown -R` to force a negative test into succeeding.

### 14.3. Resource Testing with Cgroups

If supported by the engine/cgroup v2, design a **strictly bounded and brief** test using an approved container to observe memory/cpu/pid controls. Record `docker info` cgroup driver, limit parameters, observed resource usage, and limit events; verify limits operate according to parameters the engine actually supports.

Do not run fork bombs, fill disks, or intentionally OOM production nodes to "prove security". Use an SRE-approved test workload with a small resource budget and clear timeout in a lab VM. A test exceeding a limit while the container keeps running **does not automatically prove a cgroup bypass**: inspect controller delegation, runtime reporting, and measurements.

### 14.4. Proving Genuine Rootless Connectivity

On a successfully configured Docker lab, collect output from non-destructive checks:

```bash
# Check operating user, context, and rootless security info.
id -u
docker context ls
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Read-only check of user service status, if managed by systemd.
systemctl --user status docker 2>/dev/null || true
```

If the `rootless` context is absent, use the verified rootless engine endpoint (e.g., Unix socket in `XDG_RUNTIME_DIR`) or verify the installation first; never switch to a rootful context and mark `T-ENGINE=PASS`. The commands above supply only **partial evidence** and must be cross-checked against engine user identity and UID mappings.

### 14.5. Sample Verification Record Template

```yaml
# Illustrative verification record, NOT a Kubernetes resource.
verification_id: ROOTLESS-LAB-EXAMPLE-01
owner: platform-security
environment: security-lab
host: REPLACE_WITH_APPROVED_LAB_HOST
host_user: deploybot
uid: REPLACE_WITH_OBSERVED_HOST_UID
kernel_version: REPLACE_WITH_OBSERVED_VERSION
engine: docker-rootless
engine_version: REPLACE_WITH_OBSERVED_VERSION
architecture: REPLACE_WITH_OBSERVED_ARCH
subuid_range: REPLACE_WITH_APPROVED_RANGE
subgid_range: REPLACE_WITH_APPROVED_RANGE
docker_context: rootless
engine_socket: REPLACE_WITH_VERIFIED_USER_SOCKET
storage_driver: REPLACE_WITH_OBSERVED_DRIVER
cgroup_mode: REPLACE_WITH_OBSERVED_CGROUP_MODE
network_backend: REPLACE_WITH_OBSERVED_BACKEND
tests:
  - id: T-USERNS
    expected: PASS
    observed: NOT_RUN
  - id: T-STORAGE
    expected: PASS
    observed: NOT_RUN
  - id: T-NETWORK
    expected: PASS
    observed: NOT_RUN
  - id: T-RESOURCE
    expected: PASS
    observed: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

`NOT_RUN` and `INCONCLUSIVE` are intentional: **never declare PASS before running the tests**. Records should tie results to image digest, engine/kernel versions, storage driver, and timestamp; avoid storing Docker/registry tokens, SSH private keys, or secrets in records.

## 15. Troubleshooting Common Failures by Missing Prerequisites

### 15.1. Incident Matrix

| Symptom | **Possible** Cause | Verification Step | Controlled Remediation |
| --- | --- | --- | --- |
| `unshare`: `Operation not permitted` | Userns blocked by sysctl/LSM/seccomp, unprivileged nested runner, namespace quota | Kernel/LSM logs, policy, run from lab user session | Use supported host/runtime or change policy via review; avoid wholesale privileged |
| `newuidmap`: `command not found` | Missing mapping helper package | Check package/path on host | Install signed package from approved distro repository |
| `uid_map`/`gid_map` mapping failure | Missing subuid/subgid, insufficient range, unprivileged helper, or blocked by policy | User identity, ranges, helper logs | Admin allocates valid non-overlapping ranges; avoid arbitrary manual edits |
| `dockerd-rootless-setuptool.sh` missing | Rootless extras not installed or different distro packaging | Engine package inventory/version | Install supported rootless bundle from trusted source |
| `systemctl --user`: `Failed to connect to bus` | Missing user manager/session, invalid `XDG_RUNTIME_DIR` | `loginctl`, user session, environment | Use standard login session or suitable service manager; do not run under root shell |
| Daemon stops on logout | User service lifecycle/lingering unmet | `loginctl show-user`, systemd user unit | Review and enable linger by authorized admin if daemon must persist after logout |
| CLI still sees old rootful containers | Docker context/`DOCKER_HOST` points to wrong socket | `docker context ls`, `docker info`, socket path | Explicitly target rootless context; avoid destructive commands |
| Overlay or FUSE mount error | Kernel/FS lacks rootless overlay, missing `fuse-overlayfs`, or `/dev/fuse` restricted | Storage driver, kernel/mount logs, `findmnt` | Select supported driver, local filesystem, controlled upgrade |
| Image unpack `chown` failure | Unmapped UID/GID, too narrow subordinate range, or unsupported filesystem | Image file owners, mapping, runtime error | Fix mapping/driver or compatible image; test backup/restore |
| `permission denied` on host volume | Host ACL/SELinux/user mapping denies access | `id`, `uid_map`, host file owner/ACL, LSM logs | Narrow-scope mount, legitimate permissions, never `chmod 777` |
| Publishing port 80/443 fails | Low port requires privilege or incompatible driver/network mapping | `sysctl`/port helper logs, app port, firewall | Use reverse proxy/port 8080; approve narrow privilege solution if needed |
| Different DNS/IPv6 or source IP | Userspace network backend and port forwarding alter semantics | Network backend, lab packet/flow test | Select supported backend, update proxy/service config with tests |
| `--memory`/`--cpus` ineffective | Cgroups v2 or delegation/controllers not ready | `docker info`, cgroup v2 tree, limit test | Enable properly scoped delegation or choose compatible host |
| Pod `hostUsers: false` fails to create | Unsupported API/CRI/kernel/volume or policy rejection | Pod events, kubelet/CRI logs, feature status | Choose supported node/runtime/version, fix PodSpec/volumes |
| Runtime telemetry shows unfamiliar numeric UIDs | Numeric ID mapping differs from host UID | `/proc/<pid>/uid_map`, audit pipeline identity model | Translate/record both inside UID and host UID in logs |

**Do not lump every `EPERM` error into "kernel lacks rootless support".** The same error code can come from DAC, SELinux/AppArmor, seccomp, missing capabilities, blocked userns, cgroup quotas, or filesystem permissions. Triage must record **command, user, environment, engine, version, path, and conditions** before applying a fix.

### 15.2. Distinguishing User Namespace Failures from Application Errors

If the rootless daemon starts yet a Java container fails to access a config file, it may be a **volume ownership/permissions** issue rather than broken user namespaces. If the container runs but cannot reach a database, check DNS/network backend, firewall, and authn; do not adjust subordinate IDs just because a network connection failed.

If the host uses cgroup v1 and the engine warns memory limits are ignored, **the rootless engine may still start containers**, yet readiness for production workloads needing resource isolation is unmet. Record the result in matrix `PRE-05` and choose an appropriate infrastructure option instead of hiding the warning.

## 16. Designing Rootless Deployment and Operations in Production

### 16.1. Select Suitable Workloads Before Replacing the Entire Platform

Rootless is often attractive for **development environments, build workers, batch tasks, and application services without special device/host privilege requirements**. Certain node observation agents, network plugins, or device drivers needing specialized kernel/network/host mounts may not be fully compatible; in those cases, design a **separate least-privilege infrastructure component** rather than loosening restrictions across all workloads.

| Workload Type | Evaluation Direction | Additional Risks to Address |
| --- | --- | --- |
| Business API | Usually suitable with standard images, volumes, and ports | Non-root app, secret scope, egress, cgroups, and SLO |
| CI build worker | Suitable where builder/runtime/rootless are supported | Untrusted PR jobs, registry credentials, cache trust, runner isolation |
| Database or stateful service | Can work with supported storage/permissions | Persistent UID mapping, volume consistency, backup/restore, and performance |
| Exporter/monitoring agent | Check which metrics/APIs require host access | Do not add privileged, host mounts, or rootful socket to work around limits |
| CNI/storage/kernel driver | Often requires specialized host/hardware privileges | Separate control plane, narrow agent design, admission, and audit |
| User development desktop | Can reduce reliance on rootful daemon | Home secrets, socket permissions, quotas, and user service lifecycle |

### 16.2. Conditions for Node Pools / Rootless Runners

Before scaling a rootless engine, standardize through reviewed infrastructure configuration:

1. **OS/kernel baseline:** version, patch level, userns/LSM policy, trusted package repositories.
2. **Identity:** dedicated service user, non-overlapping subordinate ID ranges, account lifecycle/rotation, and home directory permissions.
3. **Engine:** version, rootless setup, user-level service, socket endpoint, storage driver, and update policy.
4. **Networking:** port forwarding/proxy, DNS, IPv4/IPv6, firewall, source IP logging, network SLO.
5. **Resources:** cgroup v2, controller delegation, tested CPU/RAM/PID limits.
6. **Storage:** supported local filesystem, data root, quotas/cleanup, volume owner/mapping, backup/restore.
7. **Supply chain:** trusted registry, image digest, SBOM/scan/provenance, protection of pull/push credentials and signing keys.
8. **Runtime controls:** non-root app where possible, narrow capabilities, seccomp, AppArmor/SELinux, avoid sensitive bind mounts.
9. **Observability:** daemon/user-service logs, socket access inventory, resource pressure, mapping failures, and runtime alerts.
10. **Incident response:** plans to isolate users/runners, revoke registry/CI keys, restore images/volumes, and reimage nodes upon evidence of host compromise.

A dedicated rootless node pool lowers rootful daemon abuse risks for suitable workloads, yet **boundaries between tenants/users remain necessary**. Do not place data or secrets of different trust domains under the same user account if an actor from one workload could read data of another.

### 16.3. Migration Workflow from Rootful to Rootless Docker

This **is not simply changing a socket path**. Containers, images, volumes, networks, and data roots of the two daemons can differ; ownership and drivers require controlled conversion.

```mermaid
flowchart TD
    A[Inventory rootful workloads and volumes] --> B[Evaluate userns/kernel/cgroup/network/storage]
    B --> C[Prepare user, subordinate IDs, lab rootless engine]
    C --> D[Functional + security tests, backup/restore]
    D --> E{Meets functionality and permissions?}
    E -->|Not yet| F[Fix architecture/permissions in staging]
    F --> D
    E -->|Yes| G[Canary non-critical workload/runner]
    G --> H[Compare data, SLO, logging, socket permissions]
    H --> I{Passes guardrails?}
    I -->|No| J[Controlled rollback]
    I -->|Yes| K[Gradually migrate and retire unnecessary rootful paths]
```

Pre-migration tasks:

- **Inventory:** containers/processes, image digests, volumes, host mounts, network ports, credentials/secrets, cgroup limits, image users/groups, backup jobs.
- **Data:** identify filesystem ownership, backup snapshot/restore tests, data migration maintaining consistency; avoid copying raw image stores/volumes and randomly altering owners.
- **Networking:** map ports, reverse proxies, hostname/service discovery, TLS/ingress, firewalls; measure latency before/after.
- **Recoverability:** keep a plan to switch workloads back **without overwriting newer data**; for stateful apps, define clear cutover and rollback strategies.
- **CI/deploy:** switch contexts/sockets per environment, revoke unused rootful credentials, and prevent pipelines from silently falling back to the rootful daemon when rootless fails.
- **Operations:** verify the rootless service starts after reboot, logs are collected, and teams distinguish user-level from system Docker daemons.

### 16.4. Do Not Extend Trust Through the Rootless Engine API

A rootless Docker socket still grants **full management rights over that user engine's containers/volumes/images** per daemon capabilities. Attaching a rootless socket to a public web app allows an attacker with RCE to affect every workload and piece of data under that user. Rootless reduces host privileges; **it does not turn an administrative socket into a read-only API**.

Accordingly, remote access rules remain: do not expose daemon TCP APIs unnecessarily; use SSH/mTLS and policies when required; issue identities, keys, and permissions per workflow; restrict network sources; audit and monitor for leaked keys. Never let an untrusted PR builder use a release job's rootless daemon holding signing keys or registry push tokens.

### 16.5. Operational Metrics Worth Tracking

| Metric | Meaning | Avoiding Misinterpretation |
| --- | --- | --- |
| % of workloads with **verified** rootless engine | Scope of daemon privilege reduction | Do not count a `runAsNonRoot` Pod as rootless Docker if the daemon is still rootful |
| % of nodes passing userns/subuid/subgid preflight | OS/identity readiness | Passing an `unshare` command does not prove networking/storage are ready |
| % of workers with **enforced** memory/pids limits | Real resource control | Do not calculate solely from config flags without runtime testing |
| Count of UID/GID mapping, storage, port-forwarding errors | Migration operational risk | Distinguish filesystem errors from userns/kernel errors |
| Count of users/sockets able to access the engine | Administrative surface | Rootless user sockets still hold broad rights over the user's assets |
| Count of active rootful/privileged exceptions | Residual risk and privilege-reduction plan | Must carry owner, justification, expiry, and guardrails |
| Recovery time after reboot/restore | Reliability of user-level service and storage | Must be tested on real topology, not just laptop startup |

## 17. Capstone Exercise: Assessing a Host for Rootless Docker

### 17.1. Scenario

A DevSecOps team wants to migrate image build worker `builder-a` from a rootful Docker daemon to rootless. The worker runs under account `buildrunner`, executes Go and Node.js build jobs, and pushes scanned/SBOM-verified images to a private registry. The pipeline runs both PRs from external contributors and trusted release jobs.

The operations team has **incomplete assumed information**:

| ID | Provided Information | Missing Data |
| --- | --- | --- |
| `A1` | OS is Linux; kernel is new enough per admin | Are user namespaces restricted by AppArmor/sysctl? |
| `A2` | `/etc/subuid` has `buildrunner:300000:65536` | Does `/etc/subgid` have a valid range, and is there overlap? |
| `A3` | Helper `newuidmap` is on PATH | Are `newgidmap` and helper permissions valid? |
| `A4` | User's home sits on NFS | Can rootless Docker data root work? Is local disk available? |
| `A5` | Host uses cgroup v2 | Have necessary controllers been delegated to the user service? |
| `A6` | Port 80 is managed by a rootful reverse proxy | Does a rootless build worker actually need to publish port 80? |
| `A7` | Some jobs mount `$HOME/.docker` for registry credentials | Can PR jobs read release credentials? |
| `A8` | Team wants to run rootless Docker as a user service | Have `XDG_RUNTIME_DIR`/linger after reboot been verified? |
| `A9` | One Docker CLI test succeeded | Did the test use the rootless context/socket or accidentally `/var/run/docker.sock`? |

**Requirement:** Do not modify the production host immediately. Learners must evaluate conditions, identify blockers, propose a viable architecture, and design tests on an equivalent lab VM/runner. The provided rows do not prove the system **is already rootless**.

### 17.2. Tasks

1. Distinguish a **rootless daemon**, a rootful engine with `userns-remap`, and a `USER 10001` container. Explain why one does not substitute for the other two.
2. Write read-only check commands for user namespaces, user ID, subordinate UID/GIDs, helpers, home filesystem, cgroup v2, user service, and Docker context.
3. Build a **preflight table** for `A1`–`A9`, filling in `PASS`, `FAIL`, or `INCONCLUSIVE` based **strictly on the given facts**; do not conclude `A1=PASS` from kernel version alone.
4. Propose placing the data root on a **supported local filesystem** instead of NFS home if the current runtime lacks support; specify file permissions, quotas, and backup/restore.
5. Design a user-level service plan with clear startup/reboot/linger behavior; never run the daemon inside a root shell or reattach the rootful socket to turn tests green.
6. Design CI isolation for untrusted PR jobs: they must not see release registry credentials, signing keys, or manipulate the trusted release daemon.
7. Draft a test plan including **positive** tests for userns/mapping, storage, networking, and cgroup limits, and **negative** tests for host-file permissions, wrong context/socket, and out-of-scope registry credential access.
8. Propose runtime monitoring, socket auditing, detection of `docker context` pointing to the wrong daemon, and recovery steps if the rootless service fails after reboot.
9. Write an exception record if a function strictly requires a rootful daemon: job scope, identity, node isolation, owner, expiry, compensating controls, and retirement roadmap.
10. Define go/no-go criteria for canary and full migration; specify a rollback plan avoiding data loss or unintended privilege escalation.

### 17.3. Reference Analysis Guide

| Situation | Reasonable Conclusion from Input | Next Decision / Verification |
| --- | --- | --- |
| Only know kernel is "new enough" | `INCONCLUSIVE`: no userns/LSM policy test yet | Run approved `unshare` under actual user and inspect policies |
| Have `/etc/subuid` but `/etc/subgid` unclear | `INCONCLUSIVE`: both UID **and** GID mapping unproven | Check both sources, helpers, and overlaps |
| Home on NFS | **Risk/blocker needing immediate verification** for rootless Docker data root | Select supported local storage and test image pull/build, backups |
| Cgroup v2 present | `INCONCLUSIVE` for enforcement | Check systemd delegation and resource tests |
| Port 80 managed by rootful reverse proxy | No obvious reason for a rootless builder to bind 80 | Keep reverse proxy/service separation if app publishing needed |
| PR jobs use `$HOME/.docker` | Risk of leaking registry credentials via mount permissions | Separate user/runner/cache, use narrow-scoped tokens and secret injection for trusted jobs only |
| `docker version` succeeds | Cannot conclude rootless | Verify Docker socket/context, SecurityOptions, and daemon identity |

### 17.4. Suggested Acceptance Criteria

```gherkin
Feature: Rootless build worker readiness

Scenario: Approved worker runs with the intended rootless engine
  Given an unprivileged buildrunner with approved subordinate ID ranges
  And a supported local storage driver and delegated cgroup controllers
  When the approved rootless service starts in the lab
  Then Docker CLI selects the expected user-owned socket
  And runtime inspection confirms rootless mode and user namespace mapping
  And image build, registry pull and approved publish workflow work correctly

Scenario: Untrusted CI job cannot control release host or use release secrets
  Given a pull request job with untrusted code
  When that job runs in an isolated runner environment
  Then it cannot access the production Docker socket or daemon credentials
  And it cannot read the release registry token or image signing key
  And attempts outside its permission scope are denied with evidence
```

**Do not use Gherkin as execution evidence:** A scenario may only be marked `PASS` after running against the actual environment, policy, and identity; if unauthorized to test, mark `NOT_RUN`/`INCONCLUSIVE` with owner and target completion date.

### 17.5. Grading Rubric

| Criterion | Meets Expectations When |
| --- | --- |
| Understands user namespaces | Correctly explains UID/GID mapping and host root vs. container root differences |
| Identifies full prerequisites | Covers kernel, LSM, subordinate IDs/helpers, cgroups, systemd, storage, networking |
| Distinguishes models | Does not confuse rootless Docker with non-root apps, `userns-remap`, or Pod `hostUsers: false` |
| Secures CI | Does not grant rootful socket/release registry secrets to untrusted jobs |
| Bidirectional verification | Includes positive + negative tests, expected/observed, and proper evidence |
| Deployment decision | States valid blockers, alternatives, canary/rollback, and owner |
| Operations | Includes logging, identity rotation, user service recovery, and patching |

## 18. Common Pitfalls and Misconceptions

| Misconception | Why Wrong / Insufficient | Correct Thinking or Test |
| --- | --- | --- |
| "Dockerfile has `USER 10001`, meaning the daemon is rootless." | App UID differs from host engine UID | Inspect engine process, socket, and `docker info` rootless indicator |
| "`id` inside container outputs `root`, meaning host root." | UID 0 may be mapped by user namespace to an unprivileged host UID | Read `uid_map`/`gid_map` inside the exact process namespace |
| "`userns-remap` stops `dockerd` from running as root." | It only maps container processes; daemon can remain rootful | Check daemon account and runtime mode separately |
| "New kernel means user namespaces are definitely enabled." | Distro policy/LSM/sysctl/parent-container may block them | Run valid preflight and read logs/policies |
| "Having `/etc/subuid` is enough." | Also need subgid, helpers, non-overlapping ranges, and mapping behavior | Check actual UID and GID mappings |
| "Subordinate IDs can overlap for easier backups." | Numeric ownership and isolation can collide | Audit range allocations and plan migrations |
| "`uid=0` in user namespace allows reading host `/root`." | Host DAC/LSM and UID mapping still restrict access | Test host permissions on dummy resources without touching real data |
| "Rootless always enforces cgroup limits like rootful." | Cgroup v2/controllers must be delegated to the user service | Resource test + engine info, not just manifests/flags |
| "Every rootless backend must use `slirp4netns` and `fuse-overlayfs`." | Storage/network backends depend on kernel, distro, runtime, and version | Cross-check active driver and support matrix |
| "Rootless containers automatically bind host port 80." | Privileged ports/forwarding have conditions | Use unprivileged ports and reverse proxy |
| "`--network=host` in rootless always matches rootful." | Some setups use RootlessKit's network namespace | Test reachability/namespace on the exact backend |
| "Since it's rootless, the admin socket isn't a worry." | Clients with engine access can modify all assets of the engine user | Protect socket/SSH/TLS, enforce authorization and auditing |
| "`hostUsers: false` makes the whole Kubernetes cluster rootless." | It is only a Pod-level user namespace option where supported | Inspect API/CRI/kubelet architecture and UID mapping |
| "Pod user namespaces always support all PVCs/hostPaths." | Volumes/CSI, kernel, and version have compatibility requirements | Test specific plugins and filesystems before migration |
| "Rootless reduces privileges so we can skip seccomp, image scans, and RBAC." | Those controls protect distinct surfaces | Defense in depth with image trust, UIDs, LSM, secrets, network |
| "Rootless runs, therefore it's production-ready." | Still need SLO, storage, cgroup limits, reboot lifecycle, backup, audit | Readiness matrix, canary, and evidence-backed rollback |
| "Permission error? Add user to `docker` group." | Rootful daemon's `docker` group grants extensive host privileges | Fix the exact userns/FS/LSM condition without widening privileges |

## 19. Rootless and User Namespace Deployment Checklist

- [ ] Target model identified: rootless Docker Engine, rootless Podman, Docker `userns-remap`, Kubernetes Pod userns, or non-root process only.
- [ ] Dedicated threat model for host user, daemon socket, container workload, kernel, secrets, and network.
- [ ] Kernel, distro, LSM, and policy genuinely permit unprivileged user namespaces on target nodes; tested with a regular account in lab.
- [ ] `/etc/subuid`, `/etc/subgid`, or equivalent identity backend allocated to the right user, wide enough, without unintended overlap.
- [ ] `newuidmap`/`newgidmap` or required engine mechanism present and managed by trusted OS packages/policies.
- [ ] Actual `uid_map`/`gid_map` matches architecture; understood why internal UID 0 does not mean host root.
- [ ] Rootless engine/runtime version supports the OS/kernel and helpers in the environment, including nested CI if applicable.
- [ ] Cgroup v2 and user-level controller delegation verified; memory/CPU/pids limits **actually enforced** or explicit exception recorded.
- [ ] User-level service and `XDG_RUNTIME_DIR` functional; logout/reboot/linger behavior tested per SLA requirements.
- [ ] Data root placed on supported filesystem with suitable storage driver, quotas, backup/restore, and proper permissions.
- [ ] Never mount entire `$HOME`, rootful Docker socket, or host secrets into app containers just to run rootless.
- [ ] Rootless network backend, DNS, IPv4/IPv6, port forwarding, source IP, and SLO tested on target environment.
- [ ] Low ports served via reverse proxy/gateway or narrow exception; do not tweak global sysctls needlessly to evade permission errors.
- [ ] CLI, context, and socket verified to target the **actual rootless daemon**; never mark PASS based solely on `docker version`.
- [ ] Kubernetes `hostUsers: false` (if used) has an API/kubelet/CRI/kernel/CSI support matrix, volume tests, and dedicated admission policy.
- [ ] Workloads still use non-root where suitable, minimal capabilities, seccomp/LSM, restricted host namespaces/mounts, RBAC, and network policies per platform.
- [ ] Untrusted CI jobs lack release secrets, production daemon sockets, or SSH/admin keys; build and release identities separated.
- [ ] Images pinned by digest with appropriate scan/SBOM/provenance/trust policy, and restricted registry credentials.
- [ ] Positive tests for userns, build/pull, volume, resources, network, lifecycle; negative tests for host files, sockets, secrets, and out-of-scope actions.
- [ ] Verification records contain engine/kernel/version, host user, mapping, backend, `expected`/`observed`, owner, and evidence; no private keys stored.
- [ ] Canary, rollback/restore, and UID-mapping data migration procedures ready; never `chown -R` real data without a plan.
- [ ] Monitoring tracks daemon/user service, UID mapping failures, storage pressure, cgroup limits, socket access, image drift, and kernel/engine updates.
- [ ] Rootful/privileged exceptions have defined scope, owner, expiry, compensating controls, and retirement plan.
- [ ] OS/kernel/runtime updates, filesystem changes, user policy edits, or new releases re-trigger rootless readiness review.

## Conclusion

**Rootless and Linux user namespaces only deliver value when system prerequisites are met and empirically verified.** The foundation comprises kernel/policy permitting user namespaces, subordinate UID/GID ranges and mapping helpers, a supported engine/runtime, compatible storage drivers, rootless networking, cgroup v2/delegation, and user service lifecycle management. A running daemon or a container printing `uid=0` **is not enough** to claim mappings and resource controls are working properly.

In `DEVSECOPS_CONTAINER_SECURITY`, the proper choice is **reducing host privileges without sacrificing observability and recoverability**, distinguishing rootless engines from `userns-remap` and non-root workloads, refusing privileged/rootful socket shortcuts, and testing both functionality and intended denials. Rootless does not eliminate kernel attack surface, secrets exposure, registry/CI risks, or API authorization; it must combine with **image trust, seccomp/LSM, RBAC, networking, credential lifecycle, resource limits, and runtime incident response**. A trustworthy rootless system is one with an **owner, documented support conditions, verified test results, a rollback plan, and a re-evaluation schedule tied to host/runtime changes**.
