# Container Runtime Security and Privilege Reduction

## Distinguishing Root Inside a Container from Host Privileges

A process may display `uid=0(root)` when running inside a container, but that does not mean it holds full administrative privileges on the Docker host. Containers share the kernel with the host while being constrained by user namespaces (if enabled), other namespaces, Linux capabilities, seccomp, AppArmor/SELinux, and runtime configurations. The actual privilege level depends on how the container was created and which host resources it is permitted to access.

In a standard Docker setup without user namespaces enabled, UID 0 inside a container can map directly to UID 0 on the host. However, Docker normally drops many Linux capabilities and applies other isolation layers, so root inside a container does not automatically possess all the privileges of host root. When `userns-remap` is enabled or rootless Docker is used, UID 0 inside the container is mapped to an unprivileged UID on the host, creating an important additional security boundary.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Distinguishing root identity inside a container from privileges on the host helps design appropriate users, capabilities, mounts, and runtime policies, reducing impact when an application is compromised.

### 1. UID 0 Only Means Root Within the User Namespace Scope

On Linux, a process's identity is represented by UID and GID. Inside a user namespace, UID 0 is treated as root for operations permitted by the namespace and kernel. However, a user namespace can map internal UIDs to different UIDs in the parent namespace.

For example, a process inside a container sees:

```bash
id
```

```text
uid=0(root) gid=0(root) groups=0(root)
```

This output only describes the identity visible to the process inside the container. To know the corresponding UID on the host, you must check the UID mapping and user namespace configuration. You cannot infer host privileges solely from `uid=0(root)`.

Linux provides several distinct isolation scopes:

- **User namespace:** isolates and maps UIDs/GIDs, and defines the scope of capabilities.
- **Mount namespace:** provides a separate view of the mount tree and filesystem.
- **PID namespace:** provides an isolated PID space for processes inside the container.
- **Network namespace:** isolates network interfaces, routes, firewalls, and sockets.
- **IPC namespace:** isolates certain inter-process communication mechanisms.
- **UTS namespace:** isolates hostname and domain name.
- **Cgroup namespace:** provides an isolated view of the cgroup hierarchy.

Namespaces create isolated views and resource scopes, but do not create a separate kernel like virtual machines do. Final access checks are still performed by the host kernel.

### 2. Default Container Root vs. Host Root

In standard rootful Docker, if user namespace remapping is not enabled, container UID 0 typically maps to UID 0 on the host. Therefore, you should not interpret container root as always being an unprivileged host UID.

However, container processes are typically constrained by:

- A reduced default set of Linux capabilities.
- A seccomp profile restricting certain system calls.
- AppArmor or SELinux policies if enabled on the host and applied by the runtime.
- Namespaces separating PIDs, mounts, networking, IPC, and UTS.
- Cgroups limiting CPU, memory, PIDs, and other controllers.
- Filesystems, devices, and sockets accessible only if mounted or explicitly granted.

Root on the host runs in the initial user namespace and normally holds system-wide administrative privileges: managing host processes, mounting filesystems, modifying networking, loading kernel modules, managing devices, and configuring security. Container root does not inherently possess those privileges, even though the numeric UID may be 0 on both sides.

| Attribute | Default Docker Container Root | Host Root |
|---|---|---|
| Displayed UID | Typically `0` | `0` |
| User namespace | Usually uses initial user namespace if remap/rootless is not enabled | Initial user namespace |
| Capabilities | Usually only a reduced default subset | Can hold full administrative privileges |
| PID visibility | Usually sees only PIDs in the container's PID namespace | Can see host processes based on access privileges |
| Mount view | Separate mount namespace, with granted mounts | Manages the host's mount namespace |
| Network | Separate network namespace by default | Manages the host's network stack |
| Device access | Only devices permitted by the runtime | Can manage host devices |
| Impact | Usually limited to the container and granted resources, though host risk remains | Can affect the entire system |

This is a general comparison. Containers using `--privileged`, host namespaces, sensitive bind mounts, or the Docker socket can significantly weaken the boundary.

### 3. User Namespaces and UID/GID Mapping

User namespaces allow UIDs/GIDs inside a namespace to map to a different ID range in the parent namespace. Illustrative mapping:

| UID in Container | UID on Host | Meaning |
|---:|---:|---|
| `0` | `231072` | Root inside the container maps to an unprivileged UID on the host |
| `1` | `231073` | UID 1 inside the container maps to the next UID |
| `2` | `231074` | UID 2 inside the container maps to the next UID |
| ... | ... | ... |
| `65535` | `296607` | Last ID in the illustrative 65,536-UID range |

The actual mapping is determined by the runtime and subordinate UID/GID configuration. The numbers above are examples only, not fixed defaults across all Docker hosts.

In `/proc/self/uid_map`, each line has three columns:

```text
         inside-UID   outside-UID   length
```

Example:

```text
0 231072 65536
```

This means UIDs `0` through `65535` inside the user namespace map to UIDs `231072` through `296607` in the parent namespace. GIDs are mapped similarly via `/proc/self/gid_map`.

Checking inside the container:

```bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
```

When user namespace mapping is enabled, a process can be root inside the container without holding corresponding root privileges on the host. Bind-mounted files may display unexpected numeric UIDs/GIDs; account for the mapping when designing file and directory ownership.

### 4. Docker userns-remap

Rootful Docker Engine can use `userns-remap` to run containers in a user namespace mapped to subordinate UIDs/GIDs on the host. The configuration typically uses the `dockremap` account or a specified account, with ID ranges declared in `/etc/subuid` and `/etc/subgid`.

Illustrative configuration in `/etc/docker/daemon.json`:

```json
{
  "userns-remap": "default"
}
```

Docker uses subordinate ID ranges according to the system configuration. Check `/etc/subuid`, `/etc/subgid`, and the documentation for your Docker version to know the actual mapping.

Consequences when remapping is enabled:

- UID 0 in the container maps to an unprivileged subordinate UID on the host.
- Containers cannot easily access host files owned by root or other users directly if the mapped identity lacks permission.
- Data in Docker `data-root` may be stored with remapped ownership.
- Bind mounts require owner/permission adjustments matching the mapped UID/GID.
- Workloads needing device access, special filesystems, or host mounts may need additional configuration or be incompatible.

Do not run `chown -R` across the entire Docker `data-root` directory to fix permission errors. Incorrect ownership changes can prevent the Docker daemon from starting or corrupt data. Identify the mapping, mount type, and specific path before adjusting anything.

### 5. How Rootless Docker Differs from userns-remap

Both modes use user namespaces, but their protection boundaries differ:

| Characteristic | userns-remap | Rootless Docker |
|---|---|---|
| Docker daemon | Usually still runs with root privileges on the host | Runs under an unprivileged user account |
| Container UID 0 | Maps to subordinate UID/GID | Maps inside a user namespace owned by the rootless daemon process |
| Privilege-reduction scope | Reduces container privileges relative to the host | Reduces privileges of both the daemon and containers relative to the host |
| Configuration | `userns-remap` and subordinate IDs | Rootless setup, user namespaces, and corresponding runtime/network helpers |
| Impact if daemon is compromised | Root daemon remains a major risk on the host | Daemon is bounded by the privileges of the user running it, though it can still harm that user's data |

Rootless does not mean a container cannot run a process with UID 0 inside its namespace. It means that UID 0 is mapped to an unprivileged identity on the host, and the Docker daemon also does not require system-wide root privileges.

Checking rootless Docker:

```bash
docker info --format '{{json .SecurityOptions}}'
docker info | grep -i rootless
```

Rootless has limitations depending on the kernel, cgroup delegation, network drivers, and host configuration. For example, binding ports below 1024, accessing devices, or managing certain network types may require extra setup. Evaluate actual workloads before migrating environments.

### 6. Linux Capabilities: Root Does Not Mean All Privileges

Linux capabilities split traditional administrative privileges into smaller groups. A process with UID 0 that lacks a given capability can still be denied an operation. Docker by default drops many dangerous capabilities and retains a limited set so standard applications function.

Notable capabilities:

| Capability | Typical Ability | Risk if Granted Broadly |
|---|---|---|
| `CAP_SYS_ADMIN` | Many kernel, mount, and namespace admin operations | Very broad; can severely weaken container boundaries |
| `CAP_SYS_MODULE` | Loading/unloading kernel modules within allowed scope | Can affect the host kernel |
| `CAP_SYS_PTRACE` | Tracing/inspecting processes within privilege scope | Can read or control other processes if other checks permit |
| `CAP_NET_ADMIN` | Modifying network configurations | Can alter the network namespace or host config if sharing network namespace |
| `CAP_NET_RAW` | Creating raw/packet sockets | Enables certain low-level network operations |
| `CAP_DAC_OVERRIDE` | Bypassing certain DAC file permission checks | Can read/write files not permitted to normal UIDs/GIDs |
| `CAP_CHOWN` | Changing file owner/group | Can alter ownership on mounted writable filesystems |
| `CAP_MKNOD` | Creating special files | Combined with device access, can expand the attack surface |
| `CAP_SYS_CHROOT` | Changing a process's root directory | Can assist certain sensitive filesystem operations |

Inspecting a process's capabilities:

```bash
grep '^Cap' /proc/self/status
```

Fields like `CapInh`, `CapPrm`, `CapEff`, `CapBnd`, and `CapAmb` represent capability sets by process state. Use `capsh --decode` on systems with the tool installed to decode bitmasks.

Do not grant `CAP_SYS_ADMIN` just to get a command inside a container running. Identify the specific system call or operation needing permission, then grant the narrowest capability if truly required.

### 7. `--privileged` Alters the Security Boundary

Running a container with:

```bash
docker run --privileged image:tag
```

grants the container far broader privileges than the default configuration. Depending on the runtime and platform, privileged mode can grant nearly all Linux capabilities, relax device cgroups, allow access to many host devices, and alter security constraints such as seccomp or LSM profiles.

A privileged container still runs within some separate namespaces depending on configuration, but constraints are substantially loosened. Do not treat it as "safe because it still has a container ID." A vulnerability in a privileged process can create a path to affect the kernel, devices, or host resources.

If a workload requires a special ability, prefer:

1. Identifying the exact operation needed.
2. Granting a specific capability with `--cap-add` instead of `--privileged`.
3. Mapping only the exact device needed with `--device`.
4. Keeping seccomp and AppArmor/SELinux policies if compatible.
5. Avoiding host PID/network namespaces unless clearly required.
6. Running with an unprivileged UID/GID if supported by the application.

### 8. Namespaces Isolate Views, Not Replace Access Controls

Namespaces give container processes an isolated view of certain resources, but not every operation inside a namespace is harmless to the host. Isolation strength depends on which namespaces are created, which capabilities are retained, and which host resources are exposed into the container.

For example:

- A separate PID namespace prevents container processes from seeing all host processes by default.
- `--pid=host` shares the host PID namespace, letting the container see host processes subject to permissions and other controls.
- A separate network namespace isolates interfaces and routes; `--network=host` uses the host network namespace, so operations with appropriate network capabilities can affect host networking.
- A separate mount namespace isolates the mount view; bind mounting host `/` into the container brings the host filesystem tree back into reach.
- A separate IPC namespace isolates certain IPC objects; `--ipc=host` shares the host IPC namespace.

Host namespace options should be viewed as expanding access privileges, not merely as performance optimizations. Enable namespace sharing only when the workload genuinely needs it and risks have been assessed.

### 9. Bind Mounts and the Docker Socket Can Grant Extensive Host Privileges

Even when a container runs with a non-zero UID, a writable bind mount to a sensitive host directory can allow modifying host data within the mount's permissions. For example, mounting `/etc`, an SSH directory, Docker `data-root`, or system directories into a container can expose or alter host configurations.

Mounting the Docker socket is especially dangerous:

```bash
docker run -v /var/run/docker.sock:/var/run/docker.sock image:tag
```

A rootful Docker daemon normally holds very high privileges on the host. Anyone able to call the API via the socket can create new containers in privileged mode, mount the host filesystem, or control other workloads. Therefore, Docker socket access is often nearly equivalent to host administrative privileges, even if the calling process does not have UID 0.

Principles:

- Do not mount the Docker socket into regular applications.
- If automation needs to control Docker, use a mechanism with authorization/proxying and restricted action scope; do not assume Unix sockets inherently provide RBAC.
- Do not mount a sensitive host directory if only a single config file is needed; mount read-only whenever possible.
- Inspect the source and target of every bind mount in Compose/`docker run`.
- Separate daemon access permissions from registry image pull/push permissions.

### 10. Device Access and Host Filesystems

Containers are not allowed to access all host devices by default. Docker manages the device list and device cgroup policy. The `--device` option exposes a specific device into the container; `--privileged` can expand device access significantly.

Example granting a specific device:

```bash
docker run --rm \
  --device=/dev/video0:/dev/video0:r \
  camera-app:1.0
```

Grant only read permission in the example if the application does not need writes. Verify major/minor numbers, permissions, and required capabilities. Do not grant all of `/dev` or privileged mode just because one device fails to work.

Similarly, bind mounting a host filesystem makes files available in the container but does not automatically change UID mapping. Read/write access remains governed by DAC permissions, ACLs, mount options, LSM policies, and user namespace mapping.

### 11. Seccomp, AppArmor, and SELinux Complement UID/Capabilities

Reducing UID and capabilities is one defense layer; the runtime can also restrict system calls and resource access behaviors:

- **Seccomp:** filters system calls a process is allowed to make. Docker normally applies a default profile on Linux unless disabled.
- **AppArmor:** assigns profiles controlling file access, capabilities, and certain process behaviors.
- **SELinux:** uses labels and mandatory access control policies to govern object access.
- **No-new-privileges:** prevents processes from gaining additional privileges via mechanisms such as setuid/setgid executables or file capabilities on exec.
- **Read-only root filesystem:** reduces the ability to write modifications to the container's base filesystem.

Example:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  my-company/api:1.0
```

The application must support running with the specified UID/GID and not writing to read-only paths. If writing logs/cache is needed, mount dedicated directories with minimal permissions. `--cap-drop ALL` can break an application or entrypoint if it genuinely needs a capability; add back only specific capabilities after confirming the need.

Specific seccomp/LSM profiles depend on the host. Do not disable all protection layers to fix a permission error without identifying the root cause.

### 12. Running Applications as a Non-Root User

Create a dedicated user in the image and use that user to run the application:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app app

COPY --chown=app:app app.jar /app/app.jar
USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

With an Alpine base image, commands for creating users/groups differ, such as `addgroup -S` and `adduser -S`. Use the exact packages/tools present in the base image.

The `USER` directive sets the default user for subsequent `RUN` instructions and the default process when the container runs, unless overridden at runtime by `--user` or equivalent settings. `USER 10001:10001` reduces the application's DAC privileges; it does not enable `userns-remap` on its own and does not replace capability/seccomp/LSM policies.

Verification:

```bash
docker run --rm my-company/api:1.0 id
```

If the application needs to write to a data directory, create the directory and set ownership at build time or mount a volume with matching UID/GID. Do not run the application as root just to bypass ownership errors.

### 13. Example of UID Mapping and Bind Mount File Permissions

Suppose a container runs with UID `10001`, and the host bind-mounts `/srv/app-data` to `/app/data`. The kernel checks permissions based on the mapped identity and file permissions on the host.

In an unremapped setup, UID 10001 in the container typically corresponds to UID 10001 on the host. With `userns-remap`, UID 10001 may map to a different subordinate UID. Thus, a file owned by `10001:10001` on the host is not necessarily treated as owned by user `10001` inside the container when mappings differ.

Diagnosing permissions:

```bash
# Inside the container
id
stat -c '%u:%g %a %n' /app/data
cat /proc/self/uid_map
cat /proc/self/gid_map

# On the host
stat -c '%u:%g %a %n' /srv/app-data
```

Do not default to `chmod 777`. Identify the mapping, owner, group, ACLs, and required permissions; then grant narrow permissions to the exact UID/GID or group. With `userns-remap`, align ownership to the subordinate ID or use appropriately managed Docker volumes.

### 14. Inspecting Container Identity and Security Options

Useful commands:

```bash
# User inside the container
docker exec app id

# Process UID/GID mapping and capabilities
docker exec app sh -c 'cat /proc/self/uid_map; cat /proc/self/gid_map; grep "^Cap" /proc/self/status'

# User, privileged, capabilities, and namespace mode configuration
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Userns={{.HostConfig.UsernsMode}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}}' \
  app

# Daemon security options
docker info --format '{{json .SecurityOptions}}'
```

On the host, retrieve the container's init PID and inspect process UID/capabilities:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' app)
grep -E '^(Uid|Gid|Cap|NoNewPrivs):' "/proc/$PID/status"
cat "/proc/$PID/uid_map"
```

Fields in `/proc/<pid>/status` describe that specific process. `CapEff` is the effective capability bitmask; decode it against Linux capability definitions. Do not only look at Compose configs while ignoring the state of the created container.

### 15. Kubernetes: Root in Containers and securityContext

Kubernetes lets you declare UID/GID and security constraints in `securityContext`. Example:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: example/api:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`runAsNonRoot` requires the runtime to verify the process does not run as UID 0. `runAsUser`/`runAsGroup` set process identity; `allowPrivilegeEscalation: false` restricts privilege escalation; `capabilities.drop: ["ALL"]` removes granted capabilities; `readOnlyRootFilesystem` makes the root filesystem read-only; `RuntimeDefault` requests the runtime's default seccomp profile.

These fields do not automatically prove user namespaces are enabled. User namespace support in Kubernetes depends on version, runtime, and cluster configuration. Distinguish `runAsUser` (choosing a UID inside the container) from user namespace mapping (mapping UIDs between namespaces and the host).

### 16. Configurations That Weaken Container Boundaries

| Configuration | Why It Is Risky | Mitigation |
|---|---|---|
| `--privileged` | Grants many capabilities/devices and relaxes policies | Avoid; grant specific capabilities/devices instead |
| Mounting Docker socket | Can control a rootful daemon and create high-privilege containers | Do not mount; use an API/proxy with narrow authorization |
| `--pid=host` | Exposes host processes and expands interaction potential | Use a separate PID namespace |
| `--network=host` | Shares the host network stack | Use bridge or isolated networks |
| Bind mounting `/` or `/etc` | Exposes sensitive host filesystems into the container | Mount only the exact needed path, read-only if possible |
| `CAP_SYS_ADMIN` | Very broad capability | Identify the exact operation and avoid granting unless mandatory |
| `CAP_SYS_MODULE` | Can manipulate kernel modules | Do not grant to application workloads |
| `seccomp=unconfined` | Disables default system call filtering | Keep the default profile or use a minimal custom profile |
| Unnecessary UID 0 | Increases impact of application bugs and file permissions | Use a dedicated, non-root UID/GID |

An individual setting does not always lead to a host compromise, but combining multiple broad permissions makes boundaries harder to defend. Evaluate capabilities, namespaces, mounts, devices, daemon APIs, and LSM policies as a combined whole.

### 17. Least-Privilege Design Principles

When deploying containers, apply these principles:

1. Run processes under a non-root UID/GID if supported by the application.
2. Enable `userns-remap` or rootless mode when suited to operational requirements.
3. Keep default capabilities or drop all and add back only capabilities proven necessary.
4. Do not use `--privileged` as a quick permission fix.
5. Keep seccomp and AppArmor/SELinux policies; avoid `unconfined` without justification.
6. Enable `no-new-privileges` to restrict privilege escalation via exec.
7. Use a read-only root filesystem and mount only required writable directories.
8. Do not share host PID/network/IPC namespaces unless explicitly required.
9. Do not mount the Docker socket, host root filesystem, or unnecessary devices.
10. Verify UID mapping, ownership, and container security options after deployment.

### 18. Common Misconceptions

| Misconception | Reality |
|---|---|
| `id` showing `uid=0` means the container has host root | Must check user namespace mapping, capabilities, and granted resources |
| Containers always map root to an unprivileged host UID by default | Rootful Docker without `userns-remap` typically maps UID 0 directly; rootless/remap changes the mapping |
| Running non-root is enough to protect a container | Namespaces, capabilities, seccomp, LSMs, mounts, and daemon access policies are still required |
| `--privileged` only allows adding a few devices | It relaxes many security constraints and grants very broad privileges |
| Container root can always mount host filesystems | Requires appropriate capabilities, namespaces, and kernel checks; policies may block it |
| The Docker socket is just an ordinary Unix file | Access to a rootful daemon API often equates to extensive host control |
| `runAsUser: 10001` enables user namespaces | This only sets the UID inside the container; UID mapping is a separate mechanism |
| `--read-only` makes all container data immutable | Granted volume/tmpfs mounts can still be written to if configured to allow writes |

### 19. Checklist for Evaluating a Container's Privileges

- [ ] Identify which UID/GID the container runs as using `id` and `docker inspect`.
- [ ] Check `/proc/self/uid_map` and `/proc/self/gid_map` to verify mappings.
- [ ] Identify whether Docker is rootful, `userns-remap`, or rootless.
- [ ] Check `Privileged`, added/dropped capabilities, and `NoNewPrivs`.
- [ ] Confirm whether PID, network, IPC, and mount namespaces are shared with the host.
- [ ] Review bind mounts, the Docker socket, and granted devices.
- [ ] Retain appropriate seccomp and AppArmor/SELinux policies.
- [ ] Run non-root and with a read-only root filesystem if supported by the application.
- [ ] Verify host file ownership when user namespace mapping is active.
- [ ] Cross-check declared configuration against the actual runtime container after deployment.

Root inside a container is the identity seen inside the container; privileges on the host depend on UID/GID mapping, user namespaces, capabilities, other namespaces, security policies, and mounted/granted host resources. In default rootful Docker, UID 0 inside the container can map directly to UID 0 on the host while still being constrained by multiple protection layers. `userns-remap` and rootless mode add mapping to unprivileged UIDs; running non-root, dropping capabilities, keeping seccomp/LSMs, and avoiding privileged mode, host namespaces, or the Docker socket substantially narrow the impact when an application is compromised.
