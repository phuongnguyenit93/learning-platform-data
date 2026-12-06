# Risks of Privileged Mode, Host Namespaces, and Host Device Access

Containers rely on Linux namespaces, cgroups, capabilities, seccomp, and security mechanisms to limit what processes inside can see and do on the host. Three configuration choices that can substantially weaken this boundary are running a container in **privileged** mode, sharing **host namespaces**, and granting access to **host devices**. They frequently appear in workloads needing system administration, host monitoring, GPU access, USB devices, or storage handling, yet can turn an application bug into a host-wide incident.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson explains the privileges granted by `privileged`, host PID/network/IPC/UTS/cgroup/user namespaces, and device mapping, potential attack scenarios, how to inspect configurations, and how to design workloads following the principle of least privilege.

## 1. Container Security Boundaries

A container is not a virtual machine with its own kernel. Containers on the same host normally share the Linux kernel. The runtime creates an isolated process environment through multiple coordinating mechanisms:

- **Namespaces:** restrict views of processes, networking, mounts, IPC, hostnames, users, and cgroups.
- **Cgroups:** group processes and control consumption of CPU, memory, I/O, and certain other resources.
- **Linux capabilities:** divide traditional administrative privileges into smaller permissions.
- **Seccomp:** filters the system calls a process is permitted to invoke.
- **AppArmor/SELinux:** enforces mandatory access control policies when enabled and configured on the host.
- **Filesystem permissions:** controls read, write, and execute rights on files, directories, and device nodes.

These mechanisms form defense in depth. A standard container runs with a restricted set of capabilities, separate namespaces, controlled device access, and appropriate seccomp/LSM policies. Enabling `privileged`, sharing host namespaces, or attaching host devices relaxes one or more isolation layers.

~~~text
Application in container
       |
       +-- namespaces: resource views
       +-- capabilities: kernel privileges
       +-- seccomp / AppArmor / SELinux: syscalls and access
       +-- device policy: permitted devices
       +-- cgroups: resource limits
       |
       v
Linux kernel shared with the host
       |
       v
CPU / memory / filesystem / network / devices
~~~

No single option replaces all the layers above. Risk rises sharply when multiple broad privileges are combined.

## 2. What Does Privileged Mode Change?

Docker enables privileged mode via:

~~~bash
docker run --privileged example/admin-tool:1.0
~~~

A privileged container is granted substantially broader privileges than a standard container. On Linux Docker Engine, this mode typically:

- Grants nearly all Linux capabilities instead of the restricted default subset.
- Permits broad access to host devices instead of the usual device allowlist.
- Relaxes or disables default protection layers such as seccomp and LSM restrictions depending on configuration/runtime.
- Permits operations on certain filesystems or kernel interfaces that containers normally cannot use.
- Increases the ability to mount filesystems, administer networking, observe processes, and affect host resources if corresponding rights are active.

Exact details depend on Docker Engine, container runtime, kernel, and the host's AppArmor/SELinux/seccomp configuration. Therefore, do not assume every host behaves identically; inspect the actual configuration.

Crucially, `privileged` does not merely add one specific capability. It expands numerous privileges simultaneously, making least-privilege scoping difficult. An exploited process inside the container gains extra avenues to probe the kernel, access devices, modify system configs, or attempt breaking out of container boundaries.

## 3. Privileged Does Not Automatically Share Every Host Namespace

`privileged` and host namespaces are two distinct groups of settings:

- **Privileged** expands capabilities, device access, and security restrictions.
- **Host namespaces** make a container share a specific namespace with the host, such as PID or network.

A container can use host networking without enabling `privileged`. Likewise, a privileged container does not necessarily share every host namespace automatically. However, combining both groups dramatically expands the scope of resources a process can see and affect.

Do not use `privileged` as a generic fix for `permission denied` errors. First identify the exact system call, capability, device, or mount being rejected.

## 4. Risks of Sharing the Host PID Namespace

Running a container with the host PID namespace:

~~~bash
docker run --rm --pid=host example/diagnostic:1.0
~~~

The container sees process IDs in the host's PID namespace instead of seeing only processes in its own isolated namespace. This may be required by certain host monitoring tools, but removes process hiding across workloads.

Risks include:

- Tools inside the container can list process names, PIDs, command lines, and partial host process info subject to access permissions.
- Process command lines or environments may inadvertently contain paths, arguments, or sensitive data.
- With suitable permissions such as relevant capabilities and DAC/LSM allowances, a process can send signals, read info, or interact more deeply with host processes.
- Combining host PID with `CAP_SYS_PTRACE` or `privileged` increases the risk of inspecting other processes' memory and activity.
- A buggy or compromised tool can impact processes outside the container.

Host PID does not automatically grant permission to read all memory or kill every process. The kernel still checks credentials, capabilities, `ptrace` access modes, LSMs, and other policies. However, sharing the PID namespace exposes more targets and makes privilege misconfigurations much more dangerous.

If you only need to monitor an application, prefer metrics endpoints, logs, permission-scoped Docker APIs, or narrowly privileged agents. Use host PID only when the tool genuinely needs to observe host processes.

## 5. Risks of Sharing the Host Network Namespace

Running a container with host networking:

~~~bash
docker run --rm --network host example/network-tool:1.0
~~~

The container uses the host's network namespace. On Linux, the container has no separate network stack as in standard bridge networking:

- Interfaces, IP addresses, routes, and certain network settings are shared with the host.
- Processes bind ports directly onto the host's network stack.
- Ports published via `-p` have no effect as in bridge mode and may be ignored.
- Port conflicts between the container and host processes can occur.
- Processes can observe more host network information.

If the container also holds `CAP_NET_ADMIN` or `privileged`, processes may be able to modify host interfaces, routes, firewalls, or network configs subject to permissions and kernel policies. Host network alone does not grant `CAP_NET_ADMIN`, but placing the process in the host network namespace enables additional capabilities to affect the host directly.

For example, a compromised application could open listeners on host addresses, probe services bound only to loopback, or cause port conflicts. With an isolated network namespace, these actions are generally confined to the container's network stack.

Prefer bridge networks, user-defined networks, selective port publishing, or `macvlan`/`ipvlan` when the architecture truly demands dedicated addresses. Use host networking only when technical benefits are clear and host impact has been assessed.

## 6. Risks of Sharing the Host IPC Namespace

Running a container with host IPC:

~~~bash
docker run --rm --ipc=host example/worker:1.0
~~~

The IPC namespace isolates inter-process communication mechanisms such as System V IPC and POSIX message queues. When sharing the host IPC namespace, the container can see or interact with host IPC objects subject to their access permissions.

Risks include:

- Exposing metadata or data in shared memory segments accessible to host processes.
- Affecting shared semaphores or message queues.
- Disrupting other applications if the process has permission to delete or alter IPC objects.
- Creating IPC name or resource collisions.

Host IPC is rarely needed for typical web applications or workers. If IPC must be shared across a group of containers, consider sharing IPC scoped to a project or selected containers instead of using the entire host's IPC namespace.

## 7. Risks of Sharing the Host UTS Namespace

The UTS namespace provides an isolated hostname and domain name for a group of processes. Running:

~~~bash
docker run --rm --uts=host example/diagnostic:1.0
~~~

lets the container see the host's hostname/domain name rather than a distinct identity. This can reveal machine names, naming conventions, or environment details. Changing the hostname inside a shared namespace can also affect other processes if the process holds sufficient privileges.

Most applications only need an isolated hostname or DNS service discovery, not host UTS. Use the container hostname or service names within a Docker network to keep identities separated.

## 8. Risks of Sharing the Host Cgroup Namespace

Docker can run a container in the host's cgroup namespace:

~~~bash
docker run --rm --cgroupns=host example/monitor:1.0
~~~

With a separate cgroup namespace, a process normally sees a constrained view corresponding to the container's cgroup. With the host cgroup namespace, a process can see the broader host cgroup hierarchy.

Risks include:

- Exposing workload structure, service names, and resource hierarchy on the host.
- Administrative tools targeting cgroups outside container scope if corresponding filesystem and kernel permissions exist.
- Combining a writable cgroup filesystem mount with matching capabilities can alter resource limits or affect other workloads.

Sharing the cgroup namespace does not automatically grant write permissions to all cgroups. Actual permissions depend on mounts, ownership, delegation, cgroup controllers, and capabilities. Even so, do not grant the host cgroup namespace to an application just to read a few metrics. Prefer restricted metrics or monitoring interfaces.

## 9. Risks of Using the Host User Namespace

Docker supports the option:

~~~bash
docker run --rm --userns=host example/tool:1.0
~~~

This option instructs the container to use the host's user namespace rather than a remapped user namespace dedicated to the container. If the host uses user namespace remapping, `--userns=host` bypasses it so UID 0 inside the container corresponds directly to host root in terms of UID. That removes an important protection layer when a container process has vulnerabilities.

Distinguish clearly:

- **UID 0 in a container with a separate user namespace:** can map to an unprivileged UID on the host.
- **UID 0 in the host user namespace:** holds root identity in the host's initial user namespace; actual privileges remain constrained by capabilities, seccomp, LSMs, and other layers.
- **Rootless Docker:** daemon and containers run inside an unprivileged user namespace, reducing runtime privileges relative to the host.

Do not enable `userns=host` just to fix volume permissions. Instead, design matching UID/GID ownership, use user namespace remapping, or use rootless mode if the workload is compatible.

## 10. Host Namespaces Do Not Equal Administrative Privileges

Sharing namespaces increases visibility and interaction with resources, but permission to perform actions remains governed by the kernel:

| Shared Namespace | Visible/Shared Resources | Additional Permissions Still Needed |
|---|---|---|
| PID | Host process tree and PIDs | Signals, `ptrace`, `/proc` reads, and process permissions |
| Network | Host interfaces, routes, sockets, and ports | `CAP_NET_ADMIN`, port-binding rights, and policies |
| IPC | Shared memory, semaphores, message queues | DAC, ownership, and IPC permissions |
| UTS | Hostname/domain name | Rights to alter UTS and matching capabilities |
| Cgroup | View of the host cgroup hierarchy | Cgroup write permissions, delegation, and mounts |
| User | Same user namespace as host | UID/GID, capabilities, and permissions in the user namespace |

A configuration might share a namespace yet still disallow administrative operations. Conversely, when namespace sharing is combined with `privileged`, host paths, or sensitive capabilities, the potential impact can be very high.

## 11. What Is Host Device Access?

Linux represents many devices as device nodes in `/dev`. Two main categories:

- **Character devices:** provide byte-stream operations or device interfaces, such as serial devices, terminals, and GPU interfaces.
- **Block devices:** provide block-level access, such as disk drives and certain storage devices.

Each device node has major/minor numbers, owner, group, and permissions. A process needs access permissions on the device node file and must be permitted by kernel/device policies to perform corresponding operations.

Examples:

| Device Node | Common Function | Risk When Granted |
|---|---|---|
| `/dev/sda` | Storage block device | Can directly read/write disk data if permissions allow |
| `/dev/ttyUSB0` | Serial/USB device | Can send commands or read data from attached external hardware |
| `/dev/dri/*` | GPU/DRM interface | Can access GPU resources and driver attack surface |
| `/dev/kvm` | KVM virtualization interface | Can create and control virtualized workloads per granted rights |
| `/dev/fuse` | FUSE filesystem interface | Can create userspace filesystems and expand kernel/userspace surface |
| `/dev/video*` | Video/camera device | Can read image data or camera streams |

Device names and capabilities depend on hardware, drivers, and the host. Not every host has the nodes above.

## 12. Granting a Single Device with --device

Docker can attach a specific device node into a container:

~~~bash
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:r \
  example/serial-reader:1.0
~~~

General syntax:

~~~text
--device=HOST_DEVICE:CONTAINER_DEVICE:PERMISSIONS
~~~

Common access permissions:

- **r:** allows reading.
- **w:** allows writing.
- **m:** allows creating the corresponding device node within supported policy scope.

If permissions are omitted, Docker normally grants read, write, and `mknod` by default for this option. Grant only required permissions. For instance, an application that only reads data from a serial device should not receive write permission if the driver/workflow does not need it.

Example granting read/write access to one device:

~~~bash
docker run --rm \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:rw \
  example/serial-controller:1.0
~~~

`--device` does not make a container privileged. It grants access to a specific device, while capabilities, namespaces, seccomp, and LSMs remain managed separately. Nevertheless, read/write access to a sensitive device can still have severe consequences.

## 13. Device Cgroup Rules and Dynamically Appearing Devices

Some devices are created after a container starts or share a major number across multiple nodes. Docker supports `--device-cgroup-rule` to add rules to the device controller:

~~~bash
docker run -d --name device-agent \
  --device-cgroup-rule='c 188:* rmw' \
  example/device-agent:1.0
~~~

In the example, `c` denotes a character device, `188:*` denotes major 188 with any minor, and `rmw` denotes read, write, and node creation rights. This is a broad rule covering a class of devices; use it only when truly needed and after verifying the major number belongs to the right device type.

A device cgroup rule does not create device nodes automatically, does not attach nodes into the container, and does not grant Unix file permissions. If devices appear dynamically, the runtime or a device-management process must still provision nodes appropriately.

Avoid broad major/minor wildcards when only a single device is needed. Overly broad rules can expose devices created later.

## 14. Risks of Mounting All of /dev

A dangerous way to grant access is bind mounting the host's device directory:

~~~bash
docker run --rm \
  --mount type=bind,source=/dev,target=/dev \
  example/tool:1.0
~~~

Mounting all of `/dev` exposes far more device nodes than the container needs. Combined with file permissions, capabilities, and matching device policies, a compromised process could try accessing disks, input devices, GPUs, kernel devices, or other sensitive interfaces.

Basic nodes such as `/dev/null`, `/dev/zero`, and `/dev/random` are normally provided separately by the runtime. You do not need to mount all of `/dev` just to obtain these standard nodes.

Use `--device` for individual devices and limit `r`, `w`, `m` permissions. For workloads requiring GPUs, follow the corresponding runtime/driver guidance to expose only needed nodes and libraries.

## 15. Block Devices and the Risk of Affecting Host Data

Granting write access to a block device like `/dev/sda` can allow a process to issue operations directly to the storage device. Depending on permissions and exposed interfaces, a process can:

- Read data outside the container's filesystem.
- Overwrite blocks, corrupting partitions or filesystems.
- Bypass application-layer and filesystem-layer controls.
- Access residual data left on the device.

This is a very high-risk permission. Do not grant host block devices to standard applications, even if the application just needs to write files. Use volumes, appropriately permissioned bind mounts, or storage services instead.

If a storage administration workload genuinely requires a device, isolate it on a dedicated host/VM, restrict devices and permissions, use test data, maintain backups, and require operational change approval.

## 16. Device Access Requires Multiple Layers to Permit It

Seeing a device node inside a container does not guarantee the application can use it. Evaluate simultaneously:

1. Is the device node attached or created inside the container?
2. Do the node's owner, group, and mode permit the container user to access it?
3. Does the device cgroup permit the major/minor and `r`/`w`/`m` operation?
4. Do the process's capabilities satisfy driver or system call requirements?
5. Does seccomp block any required system calls?
6. Does AppArmor/SELinux allow accessing the node and issuing the corresponding `ioctl`?
7. Do the driver and hardware support the requested operation?

For example, adding `--device` while running the app under a UID outside the device's group can still yield `Permission denied`. The right fix is aligning group/ownership per policy, not immediately enabling `privileged`.

## 17. Risks of Combining Multiple Broad Privileges

~~~text
Standard container
  |
  +-- restricted capabilities
  +-- isolated namespaces
  +-- seccomp / LSM
  +-- device allowlist
  |
  v
One host namespace shared
  |
  v
Add host device or sensitive capability
  |
  v
Privileged + host namespace + host device
  |
  v
Compromised process has many paths to impact the host
~~~

Examples of risk scenarios:

- Container runs with host PID, holds `CAP_SYS_PTRACE`, and is exploited: an attacker may attempt to inspect or interact with host processes within kernel-permitted limits.
- Container runs with host networking and holds `CAP_NET_ADMIN`: a bug in the app could lead to altering host networking.
- Container is `privileged` with a writable host filesystem mount: an attacker may modify host configs or contents if remaining layers allow.
- Container has write permission to a block device: bugs or malicious commands can destroy data on the device.
- Container has host cgroup namespace and cgroup write permission: a process can alter resource limits or states of other workloads if the hierarchy allows.

These are risk scenarios, not automatic outcomes of every individual flag. Final actions still depend on capabilities, UID mapping, LSMs, device policies, and the kernel.

## 18. Example of a Dangerous Configuration

~~~bash
docker run -d --name system-agent \
  --privileged \
  --pid=host \
  --network=host \
  --ipc=host \
  --cgroupns=host \
  --userns=host \
  --volume /:/host \
  example/system-agent:latest
~~~

This configuration combines `privileged`, multiple host namespaces, the host user namespace, and mounting the entire host filesystem. If a process inside the container is compromised, an attacker gains a massive surface to impact the host. This is not an appropriate default configuration for monitoring agents or production applications.

Mounting `/` to `/host` also creates host filesystem access distinct from sharing mount namespaces. Even one of these broad mechanisms introduces risk; combining all of them drastically degrades isolation.

## 19. Replacing Privileged with Minimal Capabilities

If an application needs a specific kernel privilege, identify the exact capability needed and add only that permission:

~~~bash
docker run --rm \
  --cap-drop=ALL \
  --cap-add=NET_BIND_SERVICE \
  example/web:1.0
~~~

This example drops all default capabilities and adds `NET_BIND_SERVICE` to bind privileged ports within the container's network namespace. This is illustrative only; real applications may require a different set of permissions.

Notable sensitive capabilities:

| Capability | Primary Ability | Notes |
|---|---|---|
| `CAP_SYS_ADMIN` | Many kernel, mount, and namespace admin operations | Very broad; usually requires review as an especially dangerous privilege |
| `CAP_SYS_PTRACE` | `ptrace`/process inspection per policy | Especially sensitive when combined with host PID |
| `CAP_NET_ADMIN` | Administering network interfaces, routes, and firewalls in applicable network namespace | Dangerous when using host networking |
| `CAP_SYS_MODULE` | Loading/unloading kernel modules within kernel-permitted scope | Can affect the entire host |
| `CAP_MKNOD` | Creating device nodes | Still subject to device cgroups and other controls |
| `CAP_DAC_OVERRIDE` | Bypassing certain DAC permission checks | Can expand file read/write reach |

Do not add `CAP_SYS_ADMIN` as a blanket fix for mount or permission errors. Look for a narrower capability or offload privileged tasks to a separate host component with a restricted API.

## 20. Combining no-new-privileges, Seccomp, and LSMs

You can harden containers with options such as:

~~~bash
docker run -d --name api \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --read-only \
  --pids-limit=100 \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --user=10001:10001 \
  example/api:1.0
~~~

Meaning:

- Drop unnecessary capabilities.
- Prevent processes from gaining additional privileges via mechanisms like `setuid`/`setgid` or file capabilities.
- Use a read-only root filesystem.
- Cap the process count.
- Provide a dedicated temporary filesystem for `/tmp`.
- Run as an unprivileged UID/GID.

Keep the default seccomp profile or a narrow app-specific profile. On hosts with AppArmor/SELinux enabled, retain appropriate policies and grant only narrowly scoped exceptions. Do not use `seccomp=unconfined`, `apparmor=unconfined`, or disable SELinux to resolve errors without identifying the root cause.

## 21. Minimal Device Configuration Instead of Privileged

Suppose an application needs to read data from a specific serial device. You can grant only that device and read-only permission:

~~~bash
docker run --rm \
  --user=10001:20 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  --device=/dev/ttyUSB0:/dev/ttyUSB0:r \
  example/serial-reader:1.0
~~~

The example UID/GID should be adjusted to match the actual owner/group of the device on the host. If the app needs writes, grant `rw` after confirming the requirement. Do not grant `m` if the app does not need to create device nodes.

If devices appear dynamically, use a device manager or runtime-supported integration to provide new nodes. Only add device cgroup rules with specific major/minor numbers when needed, avoiding broad wildcards.

## 22. Using User Namespace Remapping or Rootless Mode

User namespaces map UIDs/GIDs inside the container to different UIDs/GIDs on the host. When container root is mapped to an unprivileged UID on the host, certain impacts of a container compromise are constrained.

Docker supports user namespace remapping via daemon config or rootless mode. Consider:

- UID/GID on bind mounts and named volumes.
- Device node access requirements.
- Applications needing to bind low ports or perform kernel operations.
- Storage driver and plugin compatibility.
- Backup/restore procedures preserving ownership.

Rootless mode runs the daemon/containers in an unprivileged user namespace, reducing the daemon's administrative privileges on the host. It does not eliminate all risks and has limitations around networking, storage, cgroups, and devices.

Do not disable user namespaces merely to avoid dealing with permissions. Identify the mapping and configure directory/device permissions properly.

## 23. Least-Privilege Docker Compose Example

A typical API service does not need `privileged` or host namespaces:

~~~yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 100
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - app-net

networks:
  app-net:
    driver: bridge
~~~

If a service genuinely needs a device, declare it specifically:

~~~yaml
services:
  serial-reader:
    image: example/serial-reader:1.0
    user: "10001:20"
    privileged: false
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:r"
~~~

Compose fields and support levels can vary by version/platform. Render the configuration with `docker compose config`, then inspect the actual container to verify privileges, namespaces, and device mappings.

## 24. When Might Host Namespaces or Privileged Mode Be Needed?

Some system workloads have specialized requirements:

| Requirement | Potentially Needed Mechanism | Constraint Approach |
|---|---|---|
| Host process monitoring agent | Host PID or host metrics interface | Enable host PID only if no metrics API fits; drop unneeded capabilities |
| Host network admin tool | Host network and possibly `CAP_NET_ADMIN` | Isolate into a separate admin service, limit rights and runtime |
| App needing a serial device | Specific device | Use `--device` with minimal `r`/`w` rights |
| GPU workload | GPU device nodes and corresponding runtime libraries | Use GPU runtime/toolkit, do not enable `privileged` just to make GPUs work |
| Userspace filesystem tool | `/dev/fuse` and use-case-appropriate capabilities | Grant only the FUSE device and minimal rights |
| Host cgroup inspection tool | May need broader cgroup view | Prefer metrics; grant read-only cgroup namespace/mount only when needed |

When host namespaces or special privileges are unavoidable, isolate the workload on a dedicated host/VM, use trusted images, minimize network exposure, limit execution duration, monitor behavior, and maintain a privilege-revocation process.

## 25. Inspecting Running Container Configuration

Do not read only the Dockerfile or Compose YAML. Inspect the actual configuration Docker created:

~~~bash
docker inspect system-agent
~~~

Fields to inspect in `HostConfig` and container configuration:

| Field | What to Verify |
|---|---|
| `Privileged` | Is privileged mode enabled? |
| `PidMode` | Is the host PID namespace used? |
| `NetworkMode` | Is host networking used? |
| `IpcMode` | Is the host IPC namespace used? |
| `UTSMode` | Is the host UTS namespace used? |
| `CgroupnsMode` | Is the host cgroup namespace used? |
| `UsernsMode` | Is the host user namespace used? |
| `Devices` | Which device nodes are granted? |
| `DeviceCgroupRules` | Are any broad device rules present? |
| `CapAdd` / `CapDrop` | Which capabilities are added/dropped? |
| `SecurityOpt` | Seccomp, AppArmor, SELinux, and `no-new-privileges` |
| `ReadonlyRootfs` | Is the root filesystem read-only? |
| `Binds` / `Mounts` | Which host paths are mounted and are they read-only? |

You can filter selected fields with a Go template:

~~~bash
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} pid={{.HostConfig.PidMode}} network={{.HostConfig.NetworkMode}} ipc={{.HostConfig.IpcMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  system-agent
~~~

Field names and visibility depend on the Docker API version. If a template does not support a field, check the inspect output of your active version. Do not share full inspect outputs publicly if they contain sensitive environment variables or mount paths.

## 26. Checking Processes and Namespaces from the Linux Host

On a Linux host, you can inspect the namespaces of a PID:

~~~bash
readlink /proc/1/ns/pid
readlink /proc/CONTAINER_PID/ns/pid
readlink /proc/CONTAINER_PID/ns/net
readlink /proc/CONTAINER_PID/ns/ipc
~~~

Replace `CONTAINER_PID` with the container's init PID on the host. If the namespace inode matches the corresponding host namespace, the container may be sharing that namespace. Identify the exact PID and namespace, especially when using nested PID namespaces or other container runtimes.

View container processes:

~~~bash
docker top system-agent
~~~

Do not enable host PID just because `docker top` or metrics feel inconvenient. Docker provides multiple observation interfaces without exposing the host's entire process namespace into the container.

## 27. Workflow When an Application Requests Privileged Mode

When a development team requests enabling `privileged`, gather concrete evidence:

1. Identify the failing operation: mount, `ioctl`, port bind, device read, process signal, or which system call.
2. Read errors and kernel/runtime logs to pinpoint the rejecting layer.
3. Check UID/GID, file permissions, device nodes, and mount options.
4. Identify the exact capability or system call genuinely needed.
5. Check seccomp, AppArmor/SELinux, and device cgroup policies.
6. Test adding only that specific capability or device in a lab environment.
7. Confirm the application still works while keeping separate namespaces.
8. Record the minimal configuration in deployment manifests and verify with inspect.
9. Test against realistic workloads, monitor the host, and prepare a rollback plan.

If the requirement still necessitates `privileged`, document the technical rationale, which host resources the workload accesses, the blast radius if compromised, and compensating isolation controls.

## 28. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| App reports `Permission denied` on a device | UID/GID, mode, or LSM denies access | Check owner/group, ACLs, SELinux/AppArmor, and device mapping |
| Device node exists in container, but `open` fails | Device cgroup or another policy blocks it | Check `r`/`w`/`m`, major/minor, and runtime |
| Host network cannot bind port | Port already used by a host process or lacks privilege | Check sockets/ports and bind permissions |
| Cannot see host processes | Container still uses a separate PID namespace | Confirm whether host PID is truly needed or use metrics |
| Host processes visible, but info unreadable | DAC, `ptrace` policy, LSM, or capability limits | Provide a metrics interface or narrowly scoped permissions |
| Enabling `privileged` makes the error vanish | One or more protection layers were blocking it | Find the exact capability, syscall, device, or LSM rule needed |
| GPU does not work | Missing device nodes, drivers/libraries, or runtime integration | Use GPU toolkit/runtime and grant specific devices |
| Container modifies unexpected host files | Writable host bind mount or `privileged` | Narrow mounts, switch to read-only, and reduce privileges |
| Network changes affect the host | Host networking combined with network admin rights | Drop host networking or remove `CAP_NET_ADMIN` |
| YAML looks safe, yet container runs privileged | Override file or runtime option enabled broad privileges | Render Compose and inspect the final container |

## 29. Pre-Deployment Security Checklist

Before placing containers on a shared host, confirm:

- `privileged` is not enabled without a concrete technical requirement.
- Host PID, network, IPC, UTS, cgroup, or user namespaces are not shared by default.
- Entire host `/dev` or `/` is not mounted.
- Only genuinely required device nodes and minimal `r`/`w`/`m` permissions are granted.
- Write permissions to host block devices are not granted to ordinary applications.
- Capabilities are dropped first, then only required privileges are added.
- `no-new-privileges` is enabled if compatible.
- Seccomp and AppArmor/SELinux remain appropriately applied.
- Root filesystem is read-only when allowed by the application.
- Applications run under an unprivileged UID/GID.
- User namespace remapping or rootless mode is considered.
- Host path mounts are narrowed and read-only where possible.
- Port and network exposure are restricted.
- Device cgroup rules do not use overly broad wildcards.
- `docker inspect` has been verified after deployment.
- Behavioral monitoring, logging, and privilege revocation procedures exist.
- High-privilege workloads are isolated on dedicated hosts/VMs when appropriate.

## Conclusion

Privileged mode, host namespaces, and host device access can all substantially reduce container isolation boundaries. `privileged` expands capabilities, device access, and relaxes protection layers; host PID/network/IPC/UTS/cgroup/user namespaces let processes see or share host resources; and device mapping can grant direct access to hardware or storage. These permissions do not automatically equate to full host root in every configuration, yet when combined with capabilities, host paths, and application bugs, consequences can spill outside the container. Identify exact requirements, grant only minimal capabilities or devices, keep namespaces isolated whenever possible, verify configurations with `docker inspect`, and isolate workloads that genuinely require special privileges.
