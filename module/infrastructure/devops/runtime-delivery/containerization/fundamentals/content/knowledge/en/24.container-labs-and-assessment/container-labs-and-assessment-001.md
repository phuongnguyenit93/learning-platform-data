# Lab Comparing Processes, Namespaces, and Data Between Two Containers Using the Same Image

> **Chapter:** Comprehensive Hands-On Labs and Fundamental Competency Assessment

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; and practice building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. This lab enables direct observation of what is shared and what is isolated when two containers are created from the same image.

Two containers created from the same image share the same initial base filesystem and the same packaged programs, but each container typically has its own process namespace, mount namespace, network namespace, and writable layer. Both still share the host's Linux kernel. If the same named volume is attached to both containers, data in the volume can be shared even though processes and namespaces remain independent.

This lab creates two containers from the same Alpine image, compares their image ID, PID, hostname, namespaces, and filesystem; and then examines how a named volume changes the scope of data sharing. The steps use the Docker CLI and can run on Linux, macOS, or Windows with Docker Desktop. Some host-level namespace observations apply directly only when Docker Engine runs on a Linux host.

## 1. Learning Objectives

After completing this lab, learners will be able to:

- Create two independent containers from the same image and verify that they use the same image ID.
- Observe each container's process list and PID namespace.
- Distinguish PIDs inside a container from PIDs on the host.
- Compare namespaces such as PID, mount, network, UTS, and IPC.
- Explain why two containers share the kernel yet have separate views of processes and the filesystem.
- Observe each container's separate writable layer.
- Prove that a file in container A's writable layer does not automatically appear in container B.
- Attach the same named volume to two containers and verify that data is shared.
- Clean up lab resources without accidentally deleting other data.

## 2. Conceptual Model Before Starting the Lab

An image is an immutable filesystem and metadata template used to create containers. When creating a container, the runtime combines the image layers with a separate writable layer dedicated to that container. The container is also configured with namespaces to provide an isolated view of processes, networking, hostname, mounts, and related resources.

Overview diagram:

```mermaid
flowchart TB
    subgraph HOST["Linux host"]
      K["Shared Linux kernel"]
      subgraph A["Container A"]
        PA["Process tree A"]
        NA["PID / mount / net / UTS namespaces A"]
        WA["Writable layer A"]
      end
      subgraph B["Container B"]
        PB["Process tree B"]
        NB["PID / mount / net / UTS namespaces B"]
        WB["Writable layer B"]
      end
      IMG["Shared read-only base image layers"]
      VOL["Shared named volume when mounted"]
      K --- A
      K --- B
      IMG --> WA
      IMG --> WB
      A --- VOL
      B --- VOL
    end
```

The diagram highlights two key points:

1. **Same image does not mean same container.** Two containers have separate writable layers and process trees, and typically separate namespaces.
2. **Data can be shared intentionally.** When both mount the same volume or bind mount, both containers can access the same storage area.

A container is not a virtual machine with its own kernel. Namespaces provide an isolated view for processes; cgroups manage and limit resources; and a container's filesystem is composed of image layers, its writable layer, and any configured mounts.

## 3. Preparing the Lab Environment

Requirements:

- A running Docker Engine or Docker Desktop instance.
- Ability to run Docker CLI commands.
- Permissions to create containers and named volumes.
- Bash, PowerShell, or a terminal that supports Docker commands.
- Do not use container or volume names belonging to other workloads.

Example using the Alpine image:

```bash
docker pull alpine:3.20
docker image inspect --format '{{.Id}}' alpine:3.20
```

Record the returned image ID. Both containers in the lab must use the same image reference and the same image ID at creation time.

A tag like `alpine:3.20` can be updated over time. For reproducible labs or tightly controlled environments, record the image digest used. This lab favors short, easy-to-observe commands; in release environments, pin digests according to project policy.

Check the Docker daemon:

```bash
docker version
docker info
```

If the Docker daemon is not running, resolve the Engine/Desktop state before continuing. No additional tools need to be installed into the image for basic observation because Alpine includes the required BusyBox commands.

## 4. Creating Two Containers from the Same Image

Create two background containers with different hostnames for easy identification:

```bash
docker run -d \
  --name ns-lab-a \
  --hostname app-a \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'

docker run -d \
  --name ns-lab-b \
  --hostname app-b \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

The commands create two containers with:

- The same image: `alpine:3.20`.
- The same startup command: a shell loop running `sleep`.
- Different container names: `ns-lab-a` and `ns-lab-b`.
- Different hostnames: `app-a` and `app-b`.
- Different container IDs and process trees.

Verify:

```bash
docker ps --filter name=ns-lab
docker inspect --format 'Name={{.Name}} ImageID={{.Image}} HostPID={{.State.Pid}} Hostname={{.Config.Hostname}}' ns-lab-a ns-lab-b
```

The `ImageID` field in the `inspect` output must be identical. The `HostPID` field is usually different because each container has its own init process on the host. The hostnames differ because they were set individually when creating each container.

If the two containers do not share the same `ImageID`, check whether the tag was pulled or updated between creations. For the lab, you can use the recorded image ID as the input when creating containers to avoid tag changes between steps.

## 5. Comparing Processes Inside Both Containers

Open container A's process list:

```bash
docker exec ns-lab-a ps
```

Do the same for container B:

```bash
docker exec ns-lab-b ps
```

In each container, the main startup process typically has PID 1. However, PID 1 in A and PID 1 in B are two different processes. Each container has its own process tree and sees PIDs within its own PID namespace.

To observe this more clearly, spawn an additional process only inside container A:

```bash
docker exec -d ns-lab-a sleep 300
```

Check both containers:

```bash
docker exec ns-lab-a ps
docker exec ns-lab-b ps
```

Container A will show the new `sleep` process. Container B does not see that process in its process list. Both containers are still running the same image; the difference comes from their process trees and PID namespaces.

Processes launched via `docker exec` also belong to the specified container's namespaces. It does not create a new container and does not modify the image.

### 5.1. PID Inside the Container vs. PID on the Host

The Linux host has an external view of PID namespaces. The host PID of a container's init process typically differs from the PID that the container sees internally.

Get the host PIDs:

```bash
docker inspect --format '{{.State.Pid}}' ns-lab-a
docker inspect --format '{{.State.Pid}}' ns-lab-b
```

On a Linux host, you can assign them to variables and inspect the processes:

```bash
PID_A=$(docker inspect --format '{{.State.Pid}}' ns-lab-a)
PID_B=$(docker inspect --format '{{.State.Pid}}' ns-lab-b)

ps -o pid,ppid,comm -p "$PID_A","$PID_B"
```

The PID returned by `inspect` is the host PID of the container's init process in a Docker Engine environment. Inside the container, the init process usually sees itself as PID 1. On the host, that process has its own PID in the host PID namespace.

You can use `docker top` to view a container's processes from the Docker daemon:

```bash
docker top ns-lab-a
docker top ns-lab-b
```

`docker top` output generally displays PIDs from the daemon's host perspective. Columns and formatting may vary depending on the operating system.

On Docker Desktop, the daemon runs inside a Linux VM. The PID obtained from `inspect` belongs to the Linux VM environment and is not necessarily a PID you can look up directly on the Windows host. In that case, use `docker exec`, `docker top`, and namespace observation inside the container to compare.

## 6. Observing the PID Namespace

Namespaces are a Linux kernel mechanism that creates an isolated view for a group of processes. The PID namespace controls which PIDs processes see and how processes are organized in the process tree.

Run inside A:

```bash
docker exec ns-lab-a sh -c 'readlink /proc/1/ns/pid; cat /proc/1/status | grep NSpid'
```

Run inside B:

```bash
docker exec ns-lab-b sh -c 'readlink /proc/1/ns/pid; cat /proc/1/status | grep NSpid'
```

The `readlink` output typically looks like:

```text
pid:[402653xxxx]
```

The namespace inode numbers in the two containers are typically different, indicating two separate PID namespaces. Exact values depend on the host and run and should not be compared against a fixed example.

`NSpid` in `/proc` provides PID information across namespace levels if the kernel and procfs location expose this field. On the host, this line may show multiple PID levels; inside a container, the view typically displays only the PID in the current namespace.

### 6.1. Why Is PID 1 Special?

The first process in a PID namespace acts as the namespace's init process. It is responsible for handling signals and reaping terminated child processes (reaping zombies). If the main application does not handle this role properly, the container can accumulate zombie processes or react unexpectedly when receiving `SIGTERM`.

In the lab, the startup shell command keeps the container running. In real applications, choose an appropriate entrypoint and init process, and ensure the application handles stop signals properly.

### 6.2. A PID Namespace Does Not Create a Separate Kernel

Two containers have different PID namespaces but still share the host's Linux kernel. The kernel manages all processes; namespaces adjust how each process sees PIDs and the process tree.

Therefore:

- The host or a process with appropriate privileges can observe processes across multiple containers.
- Container A does not by default see container B's processes through a normal process list.
- Containers can share a PID namespace if explicitly configured.
- `/proc` access permissions and capabilities still affect process visibility.

## 7. Comparing Other Namespaces

Beyond the PID namespace, Docker can create other namespaces for a container. Check from inside A:

```bash
docker exec ns-lab-a sh -c '
for ns in pid mnt net uts ipc cgroup; do
  if [ -e "/proc/1/ns/$ns" ]; then
    printf "%s: " "$ns"
    readlink "/proc/1/ns/$ns"
  fi
done'
```

Check similarly inside B:

```bash
docker exec ns-lab-b sh -c '
for ns in pid mnt net uts ipc cgroup; do
  if [ -e "/proc/1/ns/$ns" ]; then
    printf "%s: " "$ns"
    readlink "/proc/1/ns/$ns"
  fi
done'
```

Common namespace types:

| Namespace | Isolated Resource | What Is Observed in the Lab |
|---|---|---|
| PID | Process IDs and process tree | Separate PID 1 and process list |
| Mount | Mount table and filesystem view | Different namespace inode; container's own root filesystem |
| Network | Network interfaces, routes, socket namespace | Different namespace inode and network configuration |
| UTS | Hostname and domain name | `app-a` vs. `app-b` |
| IPC | System V IPC and POSIX message queue namespace | Different namespace inode |
| Cgroup | View of cgroup hierarchy | Namespace inode if supported by the kernel |
| User | UID/GID mapping and user namespace privileges | Depends on daemon configuration and `userns-remap` |

Not every Docker daemon enables a separate user namespace for each container. If user namespaces are not configured, UIDs inside the container may be mapped directly according to the daemon's default behavior. Do not infer a separate user namespace solely from containers having different users.

### 7.1. UTS Namespace and Hostname

A was created with hostname `app-a` and B with `app-b`. Check:

```bash
docker exec ns-lab-a hostname
docker exec ns-lab-b hostname
```

The hostnames differ even though the image is identical. The UTS namespace allows a container to have its own hostname without changing the hostname of the host or other containers.

If configured with `--uts=host`, a container can share the UTS namespace with the host. In that case, behavior and the ability to change the hostname depend on privileges and configuration.

### 7.2. Network Namespace

In the default bridge configuration, each container typically has its own network namespace with its own interfaces and IP address. Check:

```bash
docker inspect --format '{{range .NetworkSettings.Networks}}{{.NetworkID}} {{.IPAddress}}{{end}}' ns-lab-a
docker inspect --format '{{range .NetworkSettings.Networks}}{{.NetworkID}} {{.IPAddress}}{{end}}' ns-lab-b
```

IP addresses are typically different when two containers are connected to the same default bridge network. The network namespace separates interfaces, routes, and socket tables; Docker networking connects these namespaces via a bridge or the corresponding driver.

You can observe interfaces from inside a container:

```bash
docker exec ns-lab-a cat /proc/net/dev
docker exec ns-lab-b cat /proc/net/dev
```

If using `--network host` on Linux or `--network container:<name>`, the network view can be shared as configured. This is an exception to keep in mind when comparing namespaces.

### 7.3. Mount Namespace

The mount namespace isolates the mount table and how processes see filesystem mounts. Each container has a root filesystem built from image layers, its writable layer, and additional mounts.

Two containers with the same image see the same base content yet have separate mount namespaces. When mounting a volume or bind mount, only the container configured with that mount has that path, unless the same volume is mounted into another container.

### 7.4. IPC Namespace

The IPC namespace separates IPC objects such as System V IPC and POSIX message queues within kernel support limits. Separate namespaces prevent applications from inadvertently sharing certain IPC objects.

Docker can share an IPC namespace with settings such as `--ipc=container:<name>` or use host IPC in certain scenarios. In such cases, the default boundary changes.

## 8. Comparing the Filesystem and Writable Layer

Two containers created from the same image share the same base filesystem content. However, each container has its own writable layer to store changes that are not inside a volume or bind mount.

Write a file only in A:

```bash
docker exec ns-lab-a sh -c 'echo "file created in A" > /tmp/marker-a.txt'
```

Check A:

```bash
docker exec ns-lab-a cat /tmp/marker-a.txt
```

Check B:

```bash
docker exec ns-lab-b sh -c 'if [ -f /tmp/marker-a.txt ]; then cat /tmp/marker-a.txt; else echo "marker-a.txt is absent"; fi'
```

B does not see the file written in A's writable layer. Write a separate file in B:

```bash
docker exec ns-lab-b sh -c 'echo "file created in B" > /tmp/marker-b.txt'
docker exec ns-lab-b cat /tmp/marker-b.txt
```

A does not see B's `marker-b.txt` file:

```bash
docker exec ns-lab-a sh -c 'if [ -f /tmp/marker-b.txt ]; then cat /tmp/marker-b.txt; else echo "marker-b.txt is absent"; fi'
```

The results show that writable layers are isolated per container. Both can still read identical base files, for example:

```bash
docker exec ns-lab-a cat /etc/alpine-release
docker exec ns-lab-b cat /etc/alpine-release
```

The release file contents are identical because they are provided by the same image.

### 8.1. Observing Changes with `docker diff`

Docker provides the `diff` command to inspect changes in a container's writable layer:

```bash
docker diff ns-lab-a
docker diff ns-lab-b
```

`marker-a.txt` appears in A's list of changes; `marker-b.txt` appears in B's list of changes. Exact markers and lists depend on container state.

`docker diff` is not a tool for comparing all data mounted from volumes or bind mounts. It focuses on changes in the container's filesystem layer. Data written to a volume is not treated as a change in the container's writable layer.

### 8.2. Data in the Writable Layer Is Ephemeral

When a container is removed, its writable layer is also discarded. Creating a new container from the same image does not restore files written to the old container's writable layer.

For example, after checking the data in A:

```bash
docker rm -f ns-lab-a
```

Recreate A from the same image:

```bash
docker run -d \
  --name ns-lab-a \
  --hostname app-a \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Check the file:

```bash
docker exec ns-lab-a sh -c 'if [ -f /tmp/marker-a.txt ]; then cat /tmp/marker-a.txt; else echo "marker-a.txt is absent after recreate"; fi'
```

The file is gone because the new container has a new writable layer. If data needs to survive a recreate, store it in a named volume or an appropriate persistent storage system.

## 9. Sharing Data with a Named Volume

A named volume is storage managed by Docker with a lifecycle independent of a container's writable layer. When two containers mount the same volume at the same or different paths, they can read and write the same data.

Create a volume for the lab:

```bash
docker volume create ns-lab-shared
```

Create two new containers using the same image and the same volume:

```bash
docker run -d \
  --name data-lab-a \
  --hostname data-a \
  --mount type=volume,source=ns-lab-shared,target=/shared \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'

docker run -d \
  --name data-lab-b \
  --hostname data-b \
  --mount type=volume,source=ns-lab-shared,target=/shared \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Write a file from A:

```bash
docker exec data-lab-a sh -c 'echo "shared data written by A" > /shared/message.txt'
```

Read from B:

```bash
docker exec data-lab-b cat /shared/message.txt
```

B sees the content written by A. Append from B:

```bash
docker exec data-lab-b sh -c 'echo "second line written by B" >> /shared/message.txt'
docker exec data-lab-a cat /shared/message.txt
```

A also sees the new content. Both containers still have separate PID namespaces and writable layers; only the `/shared` mount point references the same volume.

### 9.1. A Shared Volume Is Not Shared Process Memory

A named volume shares filesystem data. It does not make two containers see each other's processes, nor does it automatically share heap memory or in-process variables.

Types of sharing to distinguish:

- **Sharing image layers:** two containers use the same immutable base content.
- **Sharing a volume:** two containers access the same mounted storage area.
- **Sharing a PID namespace:** two containers can see each other's processes if configured to share the PID namespace.
- **Sharing a network namespace:** two containers share interfaces, IPs, routes, and the port namespace if configured.
- **Sharing an IPC namespace:** two containers can access certain shared IPC objects within the namespace.
- **Sharing the kernel:** all containers on the same Docker host use the host's kernel.

Do not conflate these concepts. A container can share a volume without sharing PIDs, or share a PID namespace while still having a separate root filesystem.

### 9.2. Concurrent Access and Data Consistency

When two processes write to the same file in a volume, overwrites, race conditions, or inconsistent data can occur. Docker volume mounts do not automatically provide application locks or data transactions.

If multiple containers access data concurrently:

- Design clear ownership and write permission rules.
- Use file locks or appropriate synchronization mechanisms when needed.
- For databases, use a supported database engine and concurrency model; do not let multiple processes arbitrarily write directly to data files.
- Check UID/GID and permissions on the volume.
- Define backup, restore, and retention policies.

## 10. Comparing Mounts and Container Configuration with `inspect`

Inspect each container's mounts:

```bash
docker inspect --format '{{json .Mounts}}' data-lab-a
docker inspect --format '{{json .Mounts}}' data-lab-b
```

Both outputs should show the same volume name `ns-lab-shared`, even though the container IDs differ.

You can inspect the volume:

```bash
docker volume inspect ns-lab-shared
```

`docker inspect` verifies the configuration actually applied by the Docker daemon. Do not rely solely on a Compose file or the commands you typed; check the actual state of the container.

Compare container A/B configurations:

```bash
docker inspect --format 'Name={{.Name}} Image={{.Image}} PID={{.State.Pid}} NetworkMode={{.HostConfig.NetworkMode}} IPCMode={{.HostConfig.IpcMode}}' ns-lab-a ns-lab-b
```

The configuration fields show the image ID, host init PID, and several namespace/network modes applied by Docker. Fields may vary depending on the daemon and version.

## 11. Observing Namespaces from a Linux Host

This section applies to Docker Engine running directly on a Linux host. Get the host PID of the init process:

```bash
PID_A=$(docker inspect --format '{{.State.Pid}}' ns-lab-a)
PID_B=$(docker inspect --format '{{.State.Pid}}' ns-lab-b)
```

Compare namespace inodes:

```bash
for ns in pid mnt net uts ipc cgroup; do
  printf '%s A=' "$ns"
  readlink "/proc/$PID_A/ns/$ns"
  printf '%s B=' "$ns"
  readlink "/proc/$PID_B/ns/$ns"
done
```

Under default configuration, the PID, mount, network, UTS, and IPC namespaces typically differ between two containers. The cgroup namespace may depend on the kernel, daemon, and runtime configuration. Do not assume all namespaces are always separate in every execution mode.

You can use `lsns` to list namespaces:

```bash
lsns -p "$PID_A"
lsns -p "$PID_B"
```

Use `nsenter` to run a command inside a container's namespaces from the host:

```bash
sudo nsenter -t "$PID_A" -p -m -n -u -- ps
```

`nsenter` requires appropriate privileges and host tools. This command is only for observation in the lab; it does not modify the container's namespaces or configuration. On Docker Desktop, PIDs belong to the Linux VM and cannot be used directly from the Windows host as on a native Linux Engine.

## 12. Experimenting with Intentional PID Namespace Sharing

By default, two containers have separate PID namespaces. Docker lets you create a container that uses another container's PID namespace via `--pid=container:<name>`.

For example, create a sidecar container sharing B's PID namespace:

```bash
docker run -d \
  --name pid-lab-sidecar \
  --pid=container:ns-lab-b \
  alpine:3.20 \
  sh -c 'while true; do sleep 3600; done'
```

Check the process lists of B and the sidecar:

```bash
docker exec ns-lab-b ps
docker exec pid-lab-sidecar ps
```

Both containers can see processes belonging to the shared PID namespace. The process tree and PID view are shared across that namespace, while the root filesystem and writable layer do not automatically become one.

This experiment shows that namespace sharing is an intentional configuration. It does not turn two containers into a single container; other boundaries still depend on configuration.

Remove the sidecar after testing:

```bash
docker rm -f pid-lab-sidecar
```

Do not share a PID namespace merely for debugging convenience if the workload does not require it. Process visibility can increase interaction between containers and must be evaluated alongside privileges, capabilities, and security policies.

## 13. Summary Table of Observations

Fill in the actual results from your environment in the table below:

| Comparison | Container A | Container B | Conclusion |
|---|---|---|---|
| Image ID | Record `inspect` value | Record `inspect` value | Must be identical |
| Container ID | Separate ID | Separate ID | Different |
| Internal init PID | Usually 1 | Usually 1 | Same PID number, different process |
| Host init PID | Host PID A | Host PID B | Different |
| Process list | Contains A's processes | Contains B's processes | Isolated by PID namespace |
| PID namespace inode | Value A | Value B | Different under default configuration |
| Hostname | `app-a` | `app-b` | Different due to UTS namespace/config |
| Network namespace | Value A | Value B | Usually different in default bridge |
| Marker file in writable layer | File created by A | Cannot see A's file | Separate writable layers |
| File in shared named volume | Readable | Readable | Data is shared |

Specific values such as namespace inodes, host PIDs, and IP addresses change across runs. The goal is to compare same/different relationships, not to memorize example numbers.

## 14. Post-Lab Analysis Questions

1. Why do two containers have the same image ID yet different container IDs?
2. Why do both containers see their init process as PID 1, even though it is not the same process?
3. Does the `sleep` process created in A appear in B's process list? Why or why not?
4. Do different PID namespaces mean the two containers use different kernels?
5. Why can the hostnames `app-a` and `app-b` differ despite using the same image?
6. Why does a file created in A's `/tmp` not appear in B?
7. When does a file created inside a container persist after the container is recreated?
8. What changes when the same named volume is mounted into both A and B?
9. Does a shared volume make two containers see each other's processes or memory?
10. If configured with `--pid=container:ns-lab-b`, how does the sidecar's process list change?
11. What risks arise when two applications concurrently write to the same file on a volume?
12. On Docker Desktop, why might the host PID from `inspect` not be lookup-able in Windows?

## 15. Extended Scenarios

### 15.1. Using the Same Image with Different Commands

Create two containers from the same image while passing different commands:

```bash
docker run --rm alpine:3.20 uname -a
docker run --rm alpine:3.20 cat /etc/alpine-release
```

An image provides the filesystem and default metadata. The command specified at container creation determines the process executed. Using the same image does not mandate the same command, environment, hostname, network, or mounts.

### 15.2. Using the Same Image with Different Environments

```bash
docker run --rm --name env-a -e APP_MODE=blue alpine:3.20 sh -c 'echo "$APP_MODE"'
docker run --rm --name env-b -e APP_MODE=green alpine:3.20 sh -c 'echo "$APP_MODE"'
```

Two containers use the same image yet receive separate configurations. One container's environment does not automatically change the other container's environment.

### 15.3. Using the Same Image with a Shared Network Namespace

You can create a sidecar that uses the main container's network namespace:

```bash
docker run -d --name net-main alpine:3.20 sh -c 'while true; do sleep 3600; done'
docker run --rm --network container:net-main alpine:3.20 cat /proc/net/dev
```

The second container uses `net-main`'s network namespace. Because they share the same network namespace, two processes cannot bind independently to the same address/port as in separate namespaces; the port space is shared.

Remove the main container after testing:

```bash
docker rm -f net-main
```

### 15.4. Distinguishing Image Layers from the Writable Layer

Image layers form an immutable base that is shared when the storage driver supports layer sharing. The writable layer is the per-container write area. Having the same image ID does not mean two containers write into the same mutable filesystem.

When a container modifies a file at an unmounted path, the change resides in that container's writable layer. When writing to a volume, data belongs to the volume and can exist independently of the container. When writing to a bind mount, data belongs to the mounted host path.

## 16. Reasons Lab Results May Differ from Expectations

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Two containers do not have the same `ImageID` | Tag changed or one container used a different image | `docker inspect` `Image` and `image inspect` |
| B sees A's processes | PID namespace is shared or process runs with special privileges | Check `HostConfig.PidMode` and namespace inode |
| Two containers have the same hostname | Separate hostname not set or UTS namespace shared | `docker inspect` `Config.Hostname` and UTS mode |
| IP or network view does not differ | Using host network or sharing network namespace | Check `NetworkMode` and network namespace inode |
| Marker file appears in both | Both containers mount the same volume/bind mount at that path | `docker inspect` `Mounts` |
| File disappears after recreate | File resided only in the writable layer | Check mount targets and `docker diff` |
| PID does not exist on Windows | Docker daemon runs inside Desktop's Linux VM | Use `docker exec`/`top` or inspect inside the VM |
| Namespace path does not exist | Kernel/runtime does not expose that namespace type or procfs is restricted | Check kernel and access permissions |

If results differ from expectations, inspect the actual runtime configuration using `inspect` before concluding that namespace mechanisms behave differently.

## 17. Lab Safety and Boundaries

This lab only creates Alpine containers, temporary files inside containers, and one dedicated named volume. Do not mount real application data directories or production volumes.

Notes:

- Do not use `--privileged` for this lab.
- Do not mount the entire host root filesystem into a container.
- Do not run containers with host PID/network namespaces unless specifically studying that configuration in a controlled environment.
- Do not write test data to production volumes.
- Do not share `ns-lab-*` or `ns-lab-shared` names with other workloads.
- Do not delete a volume without confirming the exact name and verifying no data needs to be kept.
- Do not run infinite CPU-consuming processes; the lab uses `sleep` to keep containers running.
- Use least-privilege permissions needed for host observation commands.

Namespaces establish isolation boundaries but do not replace all security measures. They must be combined with user mapping, capabilities, seccomp, LSM, cgroups, filesystem permissions, and proper network configuration.

## 18. Cleaning Up Lab Resources

After completing the comparisons, remove only the containers created for the lab:

```bash
docker rm -f ns-lab-a ns-lab-b data-lab-a data-lab-b
```

Remove the lab's named volume after confirming no data needs to be kept:

```bash
docker volume rm ns-lab-shared
```

Verify:

```bash
docker ps -a --filter name=ns-lab
docker ps -a --filter name=data-lab
docker volume ls --filter name=ns-lab-shared
```

The final check commands should show no remaining lab containers or volumes. If a container was already removed during the recreate step, `docker rm` may report that the name was not found; check the status and proceed only with remaining resources.

Do not use `docker system prune --volumes` to clean up the lab because that command can delete resources not belonging to this lab.

## 19. Completion Criteria and Assessment

Learners complete the lab when they can provide evidence and explain:

- [ ] Both containers were created from the same image ID.
- [ ] Container IDs and host init PIDs are different.
- [ ] Each container sees the process list within its own PID namespace.
- [ ] A process created exclusively in A does not appear in B under default configuration.
- [ ] PID namespace inodes differ under default configuration.
- [ ] Hostnames of the two containers differ.
- [ ] Network namespace and mount namespace are observed and explained according to daemon configuration.
- [ ] A file written to A's writable layer does not appear in B.
- [ ] A file written to B's writable layer does not appear in A.
- [ ] Both containers can read the file in the shared named volume.
- [ ] The learner can explain that volume sharing does not equate to PID/network namespace sharing.
- [ ] Lab resources are cleaned up within the proper scope.

Suggested grading rubric:

| Level | Demonstrated Competency |
|---|---|
| Basic | Creates two containers from the same image and verifies the image ID |
| Pass | Compares processes, hostnames, namespaces, and writable layers |
| Good | Explains host/container PIDs, volume sharing, and namespace exceptions |
| Proficient | Analyzes `inspect` output, identifies namespace-sharing configurations, and proposes an appropriate storage design |

## 20. Conclusion

Two containers created from the same image share the base image content, yet have separate container identities, process trees, and writable layers. Namespaces such as PID, mount, network, UTS, and IPC create isolated views; both containers still share the host's kernel. Therefore, using the same image does not mean two containers share processes or data written to their writable layers.

Named volumes provide an intentional data-sharing mechanism. When the same volume is mounted into two containers, data written from one container can be read by the other, while PID namespaces and other boundaries remain independent. Understanding the scope of image layers, writable layers, namespaces, and volumes helps design secure containers, predict data lifecycles accurately, and diagnose runtime behavior precisely.
