# Choosing a Rootful or Rootless Environment for Practice

## Context and Objectives

When preparing a machine for learning and practicing containers, an important decision is whether to run the container engine in **rootful** or **rootless** mode. The two modes differ in the privileges of the container management process on the host. This difference directly affects isolation level, filesystem, network, and device access, the ability to apply resource limits, and how learners troubleshoot issues.

In rootful mode, the engine or runtime is launched with host administrative privileges, typically the root account. In rootless mode, a regular user launches and manages the engine/containers within the privilege scope of that user account. Rootless uses user namespaces alongside kernel mechanisms and helper tools to map identities inside the container to unprivileged UIDs/GIDs on the host.

This lesson belongs to the **Preparing the Environment and Working with the Container Engine** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles.

After this lesson, learners will be able to:

- Explain rootful and rootless based on engine/runtime privileges on the host.
- Describe how user namespaces map UIDs/GIDs in a rootless environment.
- Compare the security benefits, compatibility, and operational limits of both modes.
- Check whether the current engine is running rootful or rootless.
- Choose the appropriate mode for hands-on labs, development machines, and test environments.
- Recognize common issues involving ports, volumes, ownership, networking, and cgroups.

## What Are Rootful and Rootless?

### Rootful

**Rootful** is the mode in which the container management process holds root privileges on the host. Common examples are Docker Engine running the `dockerd` daemon as root, or a user invoking Podman with `sudo`.

In the rootful Docker Engine model, the Docker CLI typically sends requests to the daemon via a Unix socket. Anyone with access to the Docker socket can instruct the daemon to mount the host filesystem, create containers with broad privileges, or control system resources. Because the daemon holds root privileges, Docker socket access usually equates to administrative privilege on the machine.

Rootful does not mean every process inside a container holds full root privileges on the host by default. The runtime still applies namespaces, capabilities, seccomp, cgroups, and security settings. However, rootful containers usually have more direct UID mapping; if permissions are configured too broadly or a runtime/kernel vulnerability is exploited, the impact on the host can be more severe.

### Rootless

**Rootless** is the mode in which a regular user launches and manages the engine/containers without needing a management daemon running as root on the host. Docker Rootless Mode runs both the daemon and containers inside the user's user namespace. Podman supports running rootless containers directly under a user account; Podman does not require a persistent daemon in typical local usage.

Rootless relies on Linux **user namespaces** to map identities. Inside a container, a process may carry UID 0 and see itself as root, yet that UID is mapped to an unprivileged UID on the host. Consequently, root privilege inside a rootless container does not automatically become root privilege on the host machine.

For example, a user namespace can map UID 0 inside the container to the host user's UID, while other UIDs/GIDs map into a subordinate UID/GID range allocated to that account. Exact mapping depends on configuration and tooling.

Remember that rootless lowers the maximum privilege an engine/container can exercise on the host. It does not replace every other security layer, nor does it eliminate vulnerabilities in the kernel, runtime, application, or image.

## User Namespaces and UID/GID Mapping

A user namespace gives a process an isolated view of user IDs and group IDs. A process can hold administrative privileges inside the namespace while having only an unprivileged identity in the parent namespace.

In many rootless configurations on Linux:

- The host user has a real UID/GID, such as UID 1000.
- Subordinate ID configuration files, typically `/etc/subuid` and `/etc/subgid`, allocate an additional UID/GID range for the user.
- Utilities such as `newuidmap` and `newgidmap` help set up multi-ID mappings.
- The runtime creates a user namespace and maps container UIDs/GIDs to the IDs allocated on the host.

Illustrative example:

    Host
    UID 1000: user dev
    UID 100000-165535: subordinate range allocated to dev
                 |
                 | user namespace mapping
                 v
    Container
    UID 0: root inside the container
    UID 1, 2, ...: other users inside the container

This diagram is illustrative only; actual ID ranges are configured by the system. Do not arbitrarily assign a range already allocated to another user or service.

This mapping affects file ownership. A file created by UID 0 inside a rootless container may appear on the host owned by the user's UID or a subordinate UID depending on how mapping is configured. When bind mounting a host directory, the application may encounter permission errors if the UID/GID inside the container is incompatible with that directory's permissions.

Some tools support options to customize user namespace mapping or keep the caller's UID, which should be chosen according to lab requirements. Do not resolve ownership errors by granting wide write permissions across the entire filesystem.

### Rootless vs. userns-remap

Docker can run a rootful daemon with user namespace remapping enabled. In that setup, the daemon still runs as root on the host, while container process UIDs/GIDs are mapped to unprivileged IDs.

The two mechanisms share a similar goal at the identity-mapping layer, but differ in daemon privileges:

| Mechanism | Daemon/engine privilege on host | Container user mapping |
|---|---|---|
| Default rootful Docker | Root | Usually direct mapping unless `userns-remap` is enabled |
| Rootful Docker + `userns-remap` | Root | Container UIDs/GIDs are mapped to an unprivileged ID range |
| Docker Rootless Mode | Regular user | Uses user namespaces to map UIDs/GIDs |
| Rootless Podman | Regular user | Uses user namespaces and subordinate IDs when needed |

Therefore, merely seeing a container with a user namespace is not enough to conclude the engine is running rootless. Check the privileges of the engine process and the mode reported by the tool.

## Comparing Rootful and Rootless

| Criterion | Rootful | Rootless |
|---|---|---|
| Engine privilege on host | Typically root or granted administrative privilege | Regular user |
| Blast radius if engine is compromised | Can affect the entire server | More bounded within user privileges, though kernel risks remain |
| Access to host devices and resources | More flexible; administrative privileges can be granted | Restricted by user privileges and mapping mechanisms |
| Ports below 1024 | Can bind per standard system privileges | Typically requires special configuration or using high ports |
| Networking | Can use bridge and host networking with system privileges | Typically uses user-mode networking such as pasta or slirp4netns depending on tool/config |
| Volumes and file ownership | Easier to match host permissions if engine runs as root; still requires proper setup | More prone to UID/GID mapping and bind mount permission issues |
| Cgroups | Broader management if permitted by host | Depends on cgroup v2, systemd, and user delegation |
| Privileged devices and kernel operations | Better suited when labs require host privileges | Many operations are restricted or unsupported |
| Setup requirements | Needs administrative privileges to install/configure engine | Needs user namespaces and system support prerequisites |
| Suitable environment | Host administration, networking, storage, or device labs | Daily learning, application development, and workloads needing minimal host privilege |

Rootless is usually a good choice for starting container practice on a personal Linux machine because it bounds the engine's privileges to the user account. Rootful remains necessary for certain labs on host administration or features requiring special privileges. When using rootful, work inside a virtual machine or lab node that can be restored.

## Prerequisites for Running Rootless

Rootless capability depends on OS, kernel, distribution, and engine version. On Linux, common prerequisites include:

1. **User namespaces permitted by the kernel and system.** Some servers or CI environments restrict unprivileged user namespaces due to security policy.
2. **Subordinate UIDs/GIDs.** The account needs ID ranges in `/etc/subuid` and `/etc/subgid` if the runtime configuration requires multiple IDs to map users inside containers.
3. **ID mapping utilities.** Some setups require `newuidmap` and `newgidmap`.
4. **Cgroup delegation.** To manage resource limits from rootless containers, the host typically needs cgroup v2 and proper delegation configured for user sessions.
5. **Network helpers.** Podman may use `pasta` or `slirp4netns` for rootless networking, depending on version and configuration. Docker Rootless Mode also uses user-mode networking.
6. **Suitable storage driver.** OverlayFS may be supported directly depending on the kernel; in some environments `fuse-overlayfs` or another suitable driver is needed.
7. **Login session and user services.** Background persistence after logout depends on systemd user services and lingering.

Not every system requires the exact same set of packages or configurations. Consult documentation for your distribution and installed Docker/Podman version before changing host settings. If user namespaces are disabled by organizational policy, ask an administrator to evaluate rather than enabling them on a shared machine.

### Checking Basic Prerequisites on Linux

The following commands inspect the account and several settings:

    # Current UID and GID
    id

    # Check subordinate ID ranges for the current user
    grep "^$(id -un):" /etc/subuid
    grep "^$(id -un):" /etc/subgid

    # Check kernel and cgroup
    uname -r
    stat -fc %T /sys/fs/cgroup

If `/etc/subuid` or `/etc/subgid` has no range for the account, rootless setups that require subordinate IDs may be affected. Do not manually add or edit ranges on a shared machine without administrator approval.

## Choosing Rootless with Podman

Podman supports rootless mode per user account. When a user runs `podman` commands without `sudo`, Podman typically operates against that user's own image and container store.

Check the mode:

    # View rootless status
    podman info --format '{{.Host.Security.Rootless}}'

    # View general info
    podman info

The formatted output may be `true` or `false` depending on version and configuration. Running with `sudo` uses the rootful context and root's storage.

Try running a simple container:

    # Run the id command inside a container and then remove the container
    podman run --rm docker.io/library/alpine:3.20 id

You may see the UID inside the container is 0 if the image runs as root by default. In rootless mode, this UID is mapped inside a user namespace; it does not mean the process is root on the host.

Try running a web server and mapping a high port:

    podman run -d --name web-lab -p 8080:80 docker.io/library/nginx:alpine

    # Check container and port mapping
    podman ps
    podman port web-lab

    # Stop and remove the container after practice
    podman rm -f web-lab

Host port 8080 is forwarded to port 80 inside the container. Using a high port avoids the privileged port-binding requirement typically enforced below port 1024 in rootless networking.

### Practicing Bind Mounts and File Permissions

Create a directory in the user's workspace and mount it into a container:

    mkdir -p site
    printf 'Hello from a rootless container\n' > site/index.html

    podman run -d --name web-lab -p 8080:80 \
      -v "$PWD/site:/usr/share/nginx/html:ro" \
      docker.io/library/nginx:alpine

The web app only reads content from the `site` directory. If the container cannot read the files, inspect the directory permissions on the host, the UID/GID used by the container process, and the user namespace mapping mechanism.

On Linux hosts with SELinux enabled, Podman may need appropriate volume labels. Depending on the case, `:Z` applies a private label for the container, while `:z` applies a shared label. Apply this only to lab data directories; never relabel system directories or data outside the practice scope.

Finish by stopping the container if it runs in the background:

    podman rm -f web-lab

If running in the foreground, press `Ctrl+C` in that terminal.

## Choosing Rootless with Docker

Traditional Docker Engine usually runs the `dockerd` daemon as root. **Docker Rootless Mode** allows users to run the daemon inside a user namespace without needing a rootful daemon.

Once Rootless Mode is installed and configured following your distribution's guide, inspect the context and status:

    # List Docker contexts
    docker context ls

    # View security options reported by the daemon
    docker info --format '{{json .SecurityOptions}}'

In security options, rootless setup is typically indicated by a `rootless` entry. Check the current context to ensure the CLI is connected to the intended daemon; a Docker CLI can talk to either a rootful or rootless daemon depending on context.

Some systems install Docker Rootless Mode using Docker's rootless toolkit and manage the daemon via a systemd user service. Exact installation commands depend on distribution and version. Do not copy privileged installation commands from another environment without verifying their source and corresponding documentation.

### Caution Regarding Docker Socket Access

In typical rootful Docker setups, users with access to the daemon socket can control the daemon with root privileges. Adding a user to the `docker` group therefore usually grants machine-administrative equivalent privileges. Do not treat `docker` group membership as ordinary container user access.

On shared learning machines, establish clear rules on who may access the daemon, who may run rootful containers, and who is responsible for managing images, volumes, and host data.

## Choosing Rootful for Labs Requiring Host Privileges

Rootful is appropriate when a lesson requires observing or directly interacting with resources a regular user cannot control, such as:

- Inspecting host-level bridge networks, routes, firewalls, or network configurations.
- Practicing binding low ports or working with network namespaces requiring administrative privileges.
- Attaching devices or accessing host-protected hardware resources.
- Observing host-wide cgroups and systemd configuration.
- Testing mount or filesystem setups requiring administrative privileges.
- Learning how an engine daemon is installed and managed as a system service.

With Podman, you can test rootful by running commands as root:

    sudo podman info --format '{{.Host.Security.Rootless}}'

    # Run a container in the rootful store
    sudo podman run --rm docker.io/library/alpine:3.20 id

`sudo podman` uses root's configuration and storage. Images pulled into a user's rootless store may not appear in the rootful store, and vice versa. If you need images in both contexts, pull separately or distribute via a registry.

With rootful Docker Engine, the daemon is typically managed by a system service. On systemd-based systems, administrators can check service status:

    sudo systemctl status docker

Learners should not run containers with `--privileged` or mount the entire host filesystem just to make an example work. Grant only the minimum capabilities, devices, volumes, and permissions needed for the lab objective. When a lesson requires elevated privileges, use a dedicated VM with snapshots so it can be restored.

## Common Rootless Limitations and Issues

### Unable to Bind Low Ports

On Linux, binding ports below 1024 usually requires special privileges or matching kernel configuration. Rootless networking typically solves this by publishing a high port on the host, such as 8080, and forwarding it to port 80 inside the container.

When learning HTTP servers, `8080:80` is usually sufficient. Only configure permission to bind low ports when a lab truly requires it and the administrator understands the impact.

### Unable to Read or Write Bind Mounts

Rootless uses UID/GID mapping, so UIDs inside the container may not match UIDs on the host. Check:

- Host user's UID/GID.
- The user running the application inside the container.
- Subordinate UID/GID ranges and user namespace mapping.
- Read/write permissions on the host directory.
- SELinux labels if SELinux is enabled on the host.

Prefer creating a dedicated data directory for the lab and granting appropriate permissions to it. Avoid running `chmod 777` across entire projects or system directories to mask ownership issues.

### Unable to Apply Resource Limits

The ability to limit CPU and memory in rootless mode depends on cgroup v2, enabled controllers, and user delegation. If the host does not delegate the required controllers, some resource options may be ignored or fail with errors.

Check cgroup information from `podman info` or `docker info` and compare against host configuration. For labs focused on studying machine-level cgroups, use a rootful lab machine with administrative privileges.

### Unable to Access Host Devices or Kernel Features

A rootless container generally cannot arbitrarily access host devices, load kernel modules, alter global firewalls, or perform operations requiring capabilities unavailable in a user namespace. This is an intentional privilege restriction.

If a lab requires devices or kernel privileges, use a dedicated VM or rootful lab node, grant the needed permissions narrowly, and revoke them after practice.

### Networking Differs from Rootful Bridge

Rootless networking may use a user-mode network stack such as `pasta` or `slirp4netns` to forward traffic. This can introduce differences in performance, source IP addresses seen from the host, multicast, inbound connections, or certain protocols.

When a lesson focuses on container networking concepts, rootless remains helpful. When practicing host bridges, routing, and firewalls, rootful inside a VM is generally better suited.

### Storage and Drivers Differ

Rootless storage usually resides in the user's data directory and may use a different driver from rootful depending on kernel, filesystem, and tool version. If OverlayFS does not work directly, the tool may need `fuse-overlayfs` or another mechanism.

Do not assume rootful and rootless share the same image and container storage. Check the graph root path and storage info from your tool's `info` command.

## Which Mode Should You Choose for Each Practice Goal?

| Learning objective | Recommended starting mode | Reason |
|---|---|---|
| Pulling images, running containers, and viewing logs | Rootless | Sufficient for typical app operations while limiting host privileges |
| Building images and running apps locally | Rootless if the builder supports it | Reduces the need for admin privileges on personal machines |
| Practicing bind mounts and volumes | Rootless first, rootful when comparing | Helps observe UID/GID mapping and file permission effects |
| Publishing web services on high ports | Rootless | Usually works well with mappings like `8080:80` |
| Practicing low ports, host bridges, routing, and firewalls | Rootful in a VM | Requires host network admin privileges |
| Studying host-level cgroups and systemd | Rootful in a VM | Allows observing and modifying host config safely |
| Accessing special devices or kernel features | Rootful in an isolated lab | Rootless restricts device access and kernel operations |
| Running daily dev workloads on a Linux laptop | Rootless | Shrinks blast radius if a container or daemon has an issue |

A practical learning path is to start with rootless to get familiar with images, containers, port mapping, logs, and volumes. Then use a dedicated rootful VM to observe operations requiring host privileges. Comparing the same lab in both modes helps learners understand why a command works in rootful yet fails or behaves differently in rootless.

## Preparing a Recoverable Lab Environment

Before practicing, clarify whether the engine runs directly on a Linux machine, inside a VM, or inside a desktop environment backed by a Linux VM. On Windows or macOS, Docker Desktop typically runs the engine inside a Linux VM; user privileges on the desktop OS do not automatically describe the rootful/rootless mode of the Linux daemon inside.

A learning environment should have:

1. A regular user account for rootless practice.
2. An engine supporting rootless and the required kernel prerequisites.
3. A separate VM for practicing rootful or host-privileged operations.
4. A dedicated workspace directory for source code and bind mounts.
5. A public registry or lab registry for pulling/pushing images.
6. VM snapshots or recovery mechanisms before labs altering networking, storage, or system permissions.

If using a shared server, do not enable user namespaces, edit subordinate IDs, cgroup delegation, firewalls, or system services without administrator authorization.

### Pre-Lab Checklist

- Identify the current user and account privileges.
- Identify which context/daemon the Docker CLI connects to, or which user Podman runs under.
- Check the rootless status reported by the engine.
- Check the storage path and storage driver type.
- Check the network backend and port publishing capability.
- Check the cgroup version and ability to enforce resource limits.
- Check permissions on the bind mount directory.
- Confirm the VM or test environment is recoverable if the lesson requires rootful privileges.

## Hands-On Lab: Comparing Rootless and Rootful

The goal is to run the same image in both contexts and observe the differences.

**Part A — Rootless with Podman**

    # Run under user account without sudo
    id
    podman info --format '{{.Host.Security.Rootless}}'

    # Run a container and observe the UID inside
    podman run --rm docker.io/library/alpine:3.20 id

    # Publish a high port on the host
    podman run -d --name web-rootless -p 8080:80 docker.io/library/nginx:alpine
    podman port web-rootless
    curl http://localhost:8080
    podman rm -f web-rootless

**Part B — Rootful with Podman**

    # Switch to rootful context via sudo
    sudo podman info --format '{{.Host.Security.Rootless}}'

    # Run the same image in the rootful store
    sudo podman run --rm docker.io/library/alpine:3.20 id

    # View images in the rootful store
    sudo podman images

Note that root's image store and the user's image store are separate. Needing to pull the image again in the other context is normal behavior.

**Part C — Comparing Results**

Record:

- The rootless value reported by the tool in each context.
- The UID/GID inside the container and its corresponding identity on the host.
- The storage path of each context.
- Port publishing and bind mount access behavior.
- Behavior when applying CPU/memory limits.
- Operations requiring host privileges that rootless does not permit.

There is no need to enable `--privileged` for this basic comparison lab. If you want to test features requiring elevated privileges, create a separate lab on a snapshot-backed VM and grant only the specific privileges needed.

## Key Takeaways

Rootful describes an engine/runtime with administrative privileges on the host; rootless describes an engine/containers managed within a regular user's privilege scope, usually via user namespaces and UID/GID mapping. Rootless reduces the blast radius if the engine or a container is exploited, though it still shares the kernel and requires other security layers.

For general development practice, rootless is a suitable starting point on Linux if fully supported by the system. Rootful is useful for lessons requiring network, storage, cgroups, device, or host configuration operations; perform those inside a recoverable VM. Check mode, context, storage, volume permissions, and networking before each lab so you accurately understand the environment you are using.
