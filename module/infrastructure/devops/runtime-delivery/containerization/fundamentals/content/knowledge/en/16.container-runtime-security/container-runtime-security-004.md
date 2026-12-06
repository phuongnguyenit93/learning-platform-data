# Network, Storage, and Cgroup Limitations to Verify When Running Rootless

In the **Container Runtime Security and Privilege Reduction** chapter, this lesson focuses on the limitations you need to understand when running containers in rootless mode. Rootless reduces runtime and workload privileges on the host, but it also changes how networks are created, file ownership is mapped, volumes are managed, and resource limits are enforced. Operators must verify the runtime in use, user namespaces, network backend, storage driver, and cgroup delegation before assuming a configuration behaves the same as in rootful mode.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; distinguish containers from virtual machines; and practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Rootless is a way to reduce privileges at the runtime layer; understanding network, storage, and cgroup limitations helps deploy workloads safely while maintaining control over connectivity, data, and resources.

## Learning Objectives

After this lesson, learners can:

- Explain rootless containers and the role of user namespaces.
- Distinguish root privileges inside a container from root privileges on the host.
- Identify common network backends for rootless Docker and rootless Podman.
- Verify port publishing, DNS, outbound connectivity, and the limitations of user-space networking.
- Explain how rootless storage is separated from rootful runtime storage.
- Inspect graph root, volumes, bind mounts, UID/GID mappings, and file access permissions.
- Understand the role of subordinate UIDs/GIDs, `fuse-overlayfs`, and SELinux labels.
- Explain why cgroups v2 and delegation are typically required for rootless resource limits.
- Verify granted controllers, parent cgroup limits, and actual container limits.
- Diagnose network, storage, and resource control issues layer by layer.
- Build a checklist before putting rootless workloads into operation.

## 1. How Does Rootless Change Privilege Boundaries?

In traditional rootful mode, the daemon or runtime typically has administrative privileges on the host. A bug or vulnerability in the daemon can create a path to host root privileges. With rootless, an unprivileged user launches the runtime and manages containers within the scope of that account's privileges.

Rootless typically combines with user namespaces to map identities inside the container to unprivileged UIDs/GIDs on the host. Thus, a process with UID 0 inside the container does not equate to UID 0 on the host.

~~~text
Linux Host
    |
    +-- User account: alice (UID 1000)
          |
          +-- Rootless runtime
                |
                +-- User namespace
                      |
                      +-- UID 0 in container
                      |       |
                      |       +-- mapped to an unprivileged UID on the host
                      |
                      +-- Additional UIDs/GIDs
                              |
                              +-- uses subordinate ID range if configured
~~~

Rootless reduces the impact of many container administrative operations because the runtime lacks arbitrary host-wide privileges. However, processes can still access files, sockets, processes, and resources owned by or granted to the host account. If the runtime or application is compromised, data in the home directory, user credentials, and services accessible to that user remain at risk.

Rootless does not replace other protection layers. You still need to restrict capabilities, use trusted images, protect secrets, patch the kernel/runtime, limit network egress, and monitor workloads.

## 2. User Namespaces and Subordinate UID/GID

A user namespace allows a process to see a separate set of UIDs/GIDs. UID 0 inside the namespace can map to an unprivileged UID outside. To map multiple UIDs/GIDs, runtimes typically use subordinate ID ranges declared for the account.

On many Linux distributions, this information is located in:

~~~bash
cat /etc/subuid
cat /etc/subgid
~~~

Illustrative example:

~~~text
alice:100000:65536
~~~

The line above represents a subordinate ID range for user `alice`. Actual values and ranges are allocated by the system; do not copy this example onto a host without checking conflicts and administrative policies.

You can view the current process's mapping:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

With Podman, you can inspect the namespace mapping created by Podman:

~~~bash
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

This mapping explains why a file owned by UID 1000 on the host may appear with a different UID inside the container, or why container root cannot arbitrarily write to files owned by host root.

If `newuidmap`/`newgidmap` are missing or subordinate IDs are not properly allocated, the runtime may fail to create a full user namespace, or certain ownership and image layer operations may be restricted. Do not manually edit `/etc/subuid` and `/etc/subgid` without administrative rights; ask an administrator to allocate non-overlapping ranges when needed.

## 3. Rootless Networking: Do Not Assume a Linux Bridge Like Rootful

In rootful mode on Linux, the runtime can typically create veth pairs, Linux bridges, IP addresses, and firewall rules directly on the host. A rootless runtime lacks equivalent host network administration privileges, so it usually relies on a user-space networking layer or a helper granted limited privileges.

Common backends:

- Rootless Docker typically uses RootlessKit with backends like `slirp4netns`; capabilities and backends can vary by version, configuration, and platform.
- Rootless Podman can use `pasta` or `slirp4netns` via Podman's network backend, commonly Netavark on modern versions.
- Some setups may provide different connectivity methods, so check runtime info instead of inferring from container names or IPs.

~~~mermaid
flowchart TB
    subgraph HOST["Linux host"]
      U["Unprivileged user account"]
      R["Rootless runtime"]
      H["Network helper / user-space networking"]
      P["Port forwarding"]
      U --> R --> H --> P
      LAN["Host network / LAN / Internet"]
      P <--> LAN
    end
    subgraph CT["Container network namespace"]
      ETH["Container interface and IP"]
      APP["Application"]
      APP --> ETH
    end
    H <--> ETH
~~~

With user-space networking, the packet path may not resemble a rootful bridge. A container can make outbound connections through the helper, yet lack a corresponding veth peer or bridge port to observe as you normally would with rootful Docker.

Therefore, you should not assume:

- Each rootless container has an IP directly reachable by machines on the LAN.
- Interfaces like `docker0` or `br-...` exist on the host.
- Physical interfaces can be attached or host bridges created the rootful way.
- All protocols, multicast, broadcast, or Layer 2 behaviors are supported identically.
- Throughput and latency match a kernel bridge path.

Identify the active backend and test your application's actual protocols.

## 4. Checking the Network Backend and Runtime State

With Docker, view daemon info:

~~~bash
docker info
docker context show
docker info --format '{{json .SecurityOptions}}'
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}} Root={{.DockerRootDir}}'
~~~

In `SecurityOptions`, Docker typically displays a `rootless` indicator when the daemon runs in this mode. `docker context` confirms which daemon the CLI is controlling; if it is a remote daemon, networking and storage belong to the daemon's host.

With Podman:

~~~bash
podman info --debug
podman info --format '{{.Host.Security.Rootless}}'
podman info --format '{{.Host.NetworkBackend}}'
~~~

Field names and format availability may vary by Podman version. If a template lacks a queried field, use `podman info --debug` and read the host, network, store, and cgroup sections. Avoid inferring the backend from a single value unsupported by the current version.

Check networks managed by the runtime:

~~~bash
docker network ls
docker network inspect bridge
~~~

With Podman:

~~~bash
podman network ls
podman network inspect podman
~~~

Inspect results help identify the network driver, subnet, gateway, and endpoints as supported by the backend. A rootless backend may represent or implement connectivity differently from rootful; output does not necessarily list every detail of the user-space helper.

## 5. Port Publishing and Privileged Port Limitations

In rootless networking, the port an application listens on inside the container is typically forwarded via a helper or port driver to a port on the host. Example:

~~~bash
docker run -d \
  --name web-rootless \
  -p 8080:80 \
  nginx:alpine
~~~

With Podman:

~~~bash
podman run -d \
  --name web-rootless \
  -p 8080:80 \
  docker.io/library/nginx:alpine
~~~

Check the mapping:

~~~bash
docker port web-rootless
~~~

Or:

~~~bash
podman port web-rootless
~~~

The published host port is the client access point. A rootless container's internal IP may not be directly routable from the LAN. If external clients need access, verify the bind address, host firewall, port forwarding helper, and network policy.

### Why Can Ports Below 1024 Fail?

On Linux, binding to a port below 1024 normally requires special privileges or an appropriate capability. A rootless account lacks host root privileges, so publishing port 80 or 443 may fail depending on the helper and system configuration.

A simple approach is publishing an unprivileged port like 8080 or 8443 and letting a reverse proxy or load balancer with suitable privileges accept traffic on the public port. Some systems allow changing the unprivileged port threshold via `sysctl`, but this is a host-level change affecting all users. Do not arbitrarily alter `sysctl` on a shared host just so a single rootless container can bind a low port.

### Bind to Loopback or All Interfaces?

Example:

~~~bash
docker run -d -p 127.0.0.1:8080:80 nginx:alpine
~~~

This configuration requests publishing on host loopback in supported environments. It is suitable when a reverse proxy on the same host accesses the service. Publishing on all interfaces can expose the service on the LAN or external networks depending on the firewall.

Always verify the actual bind address using `docker port`/`podman port` and inspect sockets on the host:

~~~bash
ss -lntup
~~~

Do not infer access scope simply from the container running in rootless mode.

## 6. Testing DNS and Connectivity in Rootless Networks

Internal DNS and aliases depend on the runtime, network backend, and version. Docker's user-defined networks can provide embedded DNS for containers on the same network; Podman can also provide a DNS plugin when configured appropriately. However, rootless helpers may have limitations or different resolution behavior.

Check the resolver inside a container:

~~~bash
docker exec web-rootless cat /etc/resolv.conf
~~~

With Podman:

~~~bash
podman exec web-rootless cat /etc/resolv.conf
~~~

If appropriate tools are installed, test name resolution:

~~~bash
getent hosts service-name
nslookup service-name
~~~

Test outbound connectivity to a known endpoint using the exact protocol the application uses:

~~~bash
curl -v --connect-timeout 5 https://example.com/
~~~

Some minimal images do not have `curl`, `dig`, or `getent` installed. You can use an approved temporary diagnostic image attached to the network being tested.

Separate failure layers:

- Hostname does not resolve: check resolver, aliases, network membership, and DNS backend.
- DNS succeeds but TCP times out: check routes, port forwarding, firewall, and destination.
- Connection refused: check the listener and target port.
- TCP succeeds but HTTP fails: check the application, proxy, TLS, and path.
- Only UDP or multicast fails: check user-space backend limitations and protocol requirements.

Do not use `ping` as the sole test. ICMP may be restricted while TCP/HTTP still works.

## 7. Limitations of Rootless Networking vs. Rootful Bridge

| Capability | Typical Rootful Bridge | Rootless User-Space Networking |
|---|---|---|
| Creating veth and bridge on host | Runtime has appropriate privileges to create them | Typically does not create host bridges the rootful way |
| Container IP directly reachable from LAN | Can be configured via routing/bridge | Typically not routable from LAN by default |
| Outbound | Kernel routing/NAT | Typically via user-space helper |
| Inbound | Port publishing via firewall/NAT or proxy | Typically via port forwarding helper |
| Layer 2 broadcast/multicast | Supported per bridge/network policy | May be restricted or vary by backend |
| Performance | Kernel path typically has lower overhead | May add overhead due to helper/user-space |
| Packet inspection | `ip`, `bridge`, `veth`, `nftables` | Requires additional runtime/helper logs and host socket checks |

This table reflects general tendencies, not a contract for every runtime. Backends like `pasta` may differ in behavior and performance from `slirp4netns`. Versions, kernels, and configurations all affect outcomes.

If an application requires specialized Layer 2 protocols, complex multicast, directly routable container addresses, or very high throughput, evaluate the capabilities of the rootless backend before selecting the architecture.

## 8. Rootless Storage: Data Is Stored Within User Scope

Rootless runtimes typically store images, layers, and volumes in a user-owned data area instead of the host's rootful storage. This creates separation between containers managed by the user and containers managed by a rootful daemon.

With rootless Docker, the Docker Root Dir usually resides inside the user's data directory, depending on configuration. You can check:

~~~bash
docker info --format '{{.DockerRootDir}}'
~~~

With Podman, check the store:

~~~bash
podman info --format '{{.Store.GraphRoot}}'
podman info --format '{{.Store.RunRoot}}'
~~~

Fields may vary by version; `podman info --debug` provides fuller details. Volume inspect reveals the runtime mountpoint:

~~~bash
podman volume ls
podman volume inspect app-data
~~~

With Docker:

~~~bash
docker volume ls
docker volume inspect app-data
~~~

Rootless and rootful typically have separate storage. An image or volume created by a rootless runtime does not automatically appear in a rootful daemon's storage, and vice versa. When switching modes, identify which daemon/context and store are active.

Do not directly edit files inside the graph root or internal overlay directories. Use runtime volume, image, export/import, or backup commands to avoid corrupting metadata.

## 9. Storage Drivers and fuse-overlayfs

OverlayFS is a common storage driver for combining image layers and writable layers. Rootless overlay depends on the kernel, user namespace support, and filesystem support. On some systems, the runtime uses `fuse-overlayfs` as a user-space compatibility layer; other setups may support native rootless OverlayFS.

Cases to check:

- Does the kernel support OverlayFS inside user namespaces?
- Can the runtime find `fuse-overlayfs` if needed?
- Does the filesystem hosting the graph root support the required features?
- Are there inode or disk space limits on the home directory?
- Is rootless storage using `overlay`, `fuse-overlayfs`, or `vfs`?
- Are image layers stored in the user's dedicated store?

Podman can show the driver and graph root in `podman info --debug`. `docker info` shows `Storage Driver` and `Docker Root Dir`.

If `vfs` fallback is used, storage can consume much more disk space and layer operations can be slower because it lacks an overlay-equivalent copy-on-write mechanism. This is not necessarily a functional failure, but it impacts performance and capacity.

Rootless storage inside a home directory can also be constrained by user or filesystem quotas. Check disk space and inodes:

~~~bash
df -h
df -i
du -sh "$HOME/.local/share/containers" 2>/dev/null
~~~

The exact path depends on the graph root. Use the value reported by the runtime rather than assuming every system stores data in the same location.

## 10. Bind Mounts and File Ownership in User Namespaces

Bind mounts still point to files or directories on the host. Rootless does not automatically grant read/write access to a container if the host user lacks permissions on the source path.

Example mounting a project directory:

~~~bash
podman run --rm \
  --userns=keep-id \
  -v "$PWD/data:/app/data:Z" \
  docker.io/library/alpine:3.20 \
  sh -c 'id && ls -ld /app/data'
~~~

Podman's `keep-id` option maps the UID/GID of the user invoking Podman so the process inside the container can use the corresponding identity. Exact syntax and behavior depend on version and user namespace configuration.

The `Z` and `z` suffixes relate to SELinux relabeling on supported platforms:

- `Z` typically applies a private label for a single container.
- `z` applies a shared label for multiple containers accessing the same data.
- Do not use relabeling on broad system directories or shared data whose labels must not be changed.
- Apply only when SELinux is enabled and policy requires it.

Check numeric owner/mode on the host and inside the container:

~~~bash
ls -ln ./data
podman exec app ls -ln /app/data
~~~

If the container reports permission denied, check UID/GID mapping, parent directories, ACLs, SELinux labels, and mount options. Do not resolve this by default with `chmod 777` or recursively `chown`ing the entire home directory.

## 11. Volume Management in Rootless Mode

Rootless named volumes are created and managed within the rootless runtime's store. Podman example:

~~~bash
podman volume create app-data
podman volume inspect app-data
~~~

Attaching the volume to a container:

~~~bash
podman run -d \
  --name app \
  -v app-data:/var/lib/app \
  docker.io/library/alpine:3.20 \
  sh -c 'sleep 3600'
~~~

With rootless Docker:

~~~bash
docker volume create app-data
docker volume inspect app-data
docker run -d --name app -v app-data:/var/lib/app alpine:3.20 sleep 3600
~~~

Volumes belong to the runtime/user context executing the command. If you open a terminal as a different user or switch to rootful Docker, the volume may not be found because it resides in a different store.

A rootless volume does not mean data is automatically encrypted. Anyone with access to the host user, backups, or home directory may read the data depending on filesystem permissions. Secrets and sensitive data still need encryption at rest, access control, backups, and proper retention.

## 12. Cgroups and Resource Limits in Rootless Mode

Cgroups control CPU, memory, PIDs, and several other resources. A rootless runtime lacks permission to arbitrarily modify the host's cgroup hierarchy. To enforce limits, the runtime typically requires a subtree delegated to the user/service by systemd or host administration.

Cgroups v2 with systemd delegation is the generally recommended configuration for rootless resource control. On cgroups v1 or when controllers are not delegated, some limits may be unsupported, rejected, or fail to take effect as expected.

Model:

~~~text
Host cgroup hierarchy
    |
    +-- system.slice
    |
    +-- user.slice
          |
          +-- user-1000.slice
                |
                +-- user@1000.service
                      |
                      +-- delegated subtree
                            |
                            +-- rootless runtime
                                  |
                                  +-- container A cgroup
                                  +-- container B cgroup
~~~

The user can manage only the controllers and scope granted. Parent cgroup limits remain in effect; a child cgroup cannot raise its own limits above its parent's.

## 13. Cgroups v2 and Delegation: What to Check?

Cgroups v2 uses a unified hierarchy. Controllers can be enabled and distributed down subtrees according to system policy. A rootless runtime needs delegation rights to manage child cgroups.

Check the cgroup type on the host:

~~~bash
stat -fc %T /sys/fs/cgroup
~~~

`cgroup2fs` typically indicates cgroups v2. Check available controllers at the root hierarchy:

~~~bash
cat /sys/fs/cgroup/cgroup.controllers
cat /sys/fs/cgroup/cgroup.subtree_control
~~~

These two files only reflect the hierarchy level being read. To evaluate a user's permissions, identify the user service's cgroup and inspect controllers in the delegated subtree, not just at the host root.

With the systemd user manager, you can view the control group:

~~~bash
systemctl --user show --property=ControlGroup --value
systemctl --user show --property=Delegate --value
~~~

If the runtime runs in a dedicated user service, check that unit and its `Delegate` setting. Service names differ across Docker, Podman, and installation methods. Do not edit host-level systemd units without first identifying the correct service.

Controller files commonly observed in cgroup v2:

| File | Meaning |
|---|---|
| `cpu.max` | CPU quota/period limit |
| `memory.max` | Memory hard limit |
| `memory.high` | Memory throttling/reclaim threshold |
| `memory.current` | Currently accounted memory |
| `pids.max` | Task/process count limit |
| `cgroup.controllers` | Controllers available in the subtree |
| `cgroup.subtree_control` | Controllers enabled for child cgroups |

Not every file appears in every subtree. Missing controllers or lack of write permissions can prevent the runtime from enforcing the corresponding limits.

## 14. Checking Cgroup Mode and Runtime Resource Control Capability

With Docker:

~~~bash
docker info --format 'CgroupDriver={{.CgroupDriver}} CgroupVersion={{.CgroupVersion}}'
docker info
~~~

Check whether the daemon is rootless and has a suitable cgroup driver. Depending on version, rootless Docker requires cgroups v2 and systemd to manage cgroup resource limits. Without suitable prerequisites, Docker may warn that resource limits are unsupported or not applied.

With Podman:

~~~bash
podman info --debug
~~~

Read the host fields related to cgroup version, cgroup manager, rootless, and OCI runtime. On rootless Podman, cgroups v2 with systemd is typically better supported for resource control. Exact behavior depends on Podman, systemd, the kernel, and user session configuration.

Do not conclude a resource limit is active merely because the `run` command accepts the flag. Verify the container configuration and actual cgroup files.

## 15. Testing CPU, Memory, and PID Limits

Example with rootless Docker:

~~~bash
docker run -d \
  --name limits-test \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 128 \
  alpine:3.20 \
  sleep 3600
~~~

With rootless Podman:

~~~bash
podman run -d \
  --name limits-test \
  --memory 512m \
  --cpus 1.5 \
  --pids-limit 128 \
  docker.io/library/alpine:3.20 \
  sleep 3600
~~~

Check the configuration recorded by the runtime:

~~~bash
docker inspect --format '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}' limits-test
~~~

With Podman:

~~~bash
podman inspect limits-test
~~~

Then inspect the container's actual cgroup and observe behavior under load. If the runtime reports unsupported, controllers are not delegated, or limit files do not change as expected, do not treat those parameters as active guardrails.

Limits in parent cgroups may be lower than the limit declared on the container. The effective budget is governed by every ancestor in the hierarchy and remaining host resources.

## 16. Configuring Resource Limits in Compose Under Rootless Runtimes

A Compose file can specify limits at the service level:

~~~yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 512m
    cpus: 1.5
    pids_limit: 128
~~~

Or use `deploy.resources` depending on Compose version and environment:

~~~yaml
services:
  api:
    image: example/api:1.0
    deploy:
      resources:
        limits:
          memory: 512M
          cpus: "1.5"
~~~

A Compose configuration only expresses deployment intent. The rootless runtime still needs appropriate controllers and delegation to enforce it. After `up`, inspect container settings, cgroup path, `memory.max`, `cpu.max`, and `pids.max` if possible.

Do not use a Compose file to mask the fact that a runtime lacks cgroup delegation support. If the host does not provide controllers, adjust systemd delegation or host policy through administrative procedures, or choose a suitable environment/runtime.

## 17. Permissions and Limits When Accessing Cgroups from a Container

Rootless containers are not granted administrative privileges over host cgroups by default. Mounting the cgroup filesystem inside a container may be restricted or read-only. Seeing certain cgroup files does not mean processes inside the container have permission to modify them.

Do not mount all of `/sys/fs/cgroup` in writable mode just so tools inside a container can alter limits. Doing so can break resource management boundaries and impact other workloads.

To investigate, prefer:

- Using runtime `inspect`/`info` commands.
- Identifying the PID and cgroup path on the host.
- Reading controller files within the permitted subtree.
- Checking systemd delegation and ancestor limits.
- Using a metrics exporter with appropriate read permissions instead of granting broad write access.

## 18. Rootless Does Not Mean Every Resource Can Be Managed

Some resources require host privileges or special capabilities. Rootless can be restricted when:

- Attaching block devices or mounting special filesystems.
- Modifying host network interfaces.
- Creating host-level bridges or firewall rules.
- Binding privileged ports.
- Tuning kernel parameters.
- Accessing unpermitted device nodes.
- Managing cgroups outside the delegated subtree.
- Performing ownership operations beyond the user namespace mapping.

When an application requires such a capability, determine whether it can be replaced with a host service, managed helper, proxy, storage API, or constrained infrastructure configuration. Do not grant full root privileges just because a container command fails.

## 19. Layer-by-Layer Rootless Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Confirm rootless user and runtime"] --> B["Check user namespace and ID mapping"]
    B --> C["Check network backend and port forwarding"]
    C --> D["Check storage graphroot, volumes, and bind permissions"]
    D --> E["Check cgroup v2 and delegation"]
    E --> F["Test a small resource limit"]
    F --> G{"Is limit effective?"}
    G -->|Yes| H["Load test and check headroom"]
    G -->|No| I["Identify missing controller/permission/ancestor limit"]
    I --> J["Adjust host policy or runtime config"]
    J --> F
~~~

An investigation workflow should begin with runtime identity:

1. Confirm whether rootless Docker or rootless Podman is used.
2. Confirm the correct user and daemon/context.
3. Inspect user namespace mapping.
4. Identify the network backend and test DNS, outbound, and inbound ports.
5. Identify graph root, volume mountpoints, and bind mount ownership.
6. Identify cgroup version, manager, and subtree delegation.
7. Test a small limit and read back the cgroup values.
8. Check ancestor limits and logs if the configuration is not applied.
9. Change only the failing component, then repeat the test.

## 20. Common Failure Scenarios

### Rootless Container Cannot Publish a Port

Check port mapping, helper, and host sockets:

~~~bash
docker port web-rootless
ss -lntup
docker logs web-rootless
~~~

With Podman:

~~~bash
podman port web-rootless
podman inspect web-rootless
~~~

Check if the host port is already occupied by another process, whether the bind address exists, and whether the port falls in the privileged range. Try an unused high port to separate privilege errors from application errors.

### Container Has Outbound Access, but Inbound Fails

Check the port forwarding helper, host firewall, bind address, routing from the client, and upstream network policies. Do not assume the rootless container's internal IP is directly routable from the LAN.

### DNS Works with IP, Fails with Name

Check embedded DNS, network aliases, resolver files, and backend. Confirm both containers are on the same network as supported by the runtime model.

### Bind Mount Reports Permission Denied

Check `uid_map`/`gid_map`, owner/mode, ACLs, parent directories, and SELinux labels. With Podman, consider `userns=keep-id` or an appropriate mapping. Do not open up the entire source path with `chmod 777`.

### Volume Disappears When Switching to Rootful

Rootless and rootful use separate stores. Check Docker context, the user running commands, graph root, and `volume inspect` in the correct runtime. Do not manually copy internal storage driver directories to move volumes.

### Image Pull or Unpack Errors in Rootless Mode

Check disk space/inodes, subordinate UIDs/GIDs, storage driver, `fuse-overlayfs`, backing filesystem, and graph root permissions. Read `podman info --debug` or `docker info` to identify the actual driver.

### Docker/Podman Accepts --memory, but Limit Has No Effect

Check cgroups v2, systemd cgroup manager, controller delegation, and ancestor cgroup limits. Read `memory.max`/`memory.high` of the exact container cgroup. Do not rely solely on command flags or Compose configuration.

### CPU Limit Does Not Change Behavior

Check whether the `cpu` controller is enabled in the subtree, whether `cpu.max` has the intended value, and whether the workload is actually CPU-bound. Quota limits do not reduce CPU usage if the workload has not hit the quota.

### PIDs Limit Is Not Enforced

Check the `pids` controller and `pids.max` in the container's cgroup. If the controller is not delegated, the runtime may be unable to enforce the limit.

## 21. Pre-Deployment Checklist for Rootless Workloads

- [ ] Confirm rootless runtime and the host user owning the runtime.
- [ ] Check UID/GID mappings and subordinate ID ranges.
- [ ] Identify the active network backend.
- [ ] Test outbound, DNS, and actual application protocols.
- [ ] Verify port publishing, bind addresses, and host firewall.
- [ ] Do not assume container IPs are directly routable from the LAN.
- [ ] Identify storage graph root and volume store for the correct user.
- [ ] Check storage driver, filesystem, disk space, and inodes.
- [ ] Verify bind mount permissions, UIDs/GIDs, ACLs, and SELinux labels.
- [ ] Use named volumes for data that must persist across container lifecycles.
- [ ] Confirm cgroups v2 and cgroup manager/delegation if resource limits are needed.
- [ ] Verify memory, CPU, and PID controllers in the actual subtree.
- [ ] Read back cgroup limits after creating the container.
- [ ] Identify parent cgroup limits and `user.slice` budgets.
- [ ] Test OOM, port forwarding, and restarts in a lab environment.
- [ ] Document differences between rootless and rootful to avoid wrong operational assumptions.

## Common Misconceptions

### Root in a Rootless Container Is Root on the Host

UID 0 inside the container is mapped through a user namespace to an unprivileged identity on the host. Actual privileges depend on the mapping and the host user's permissions.

### Rootless Always Creates docker0 or a Linux Bridge

Rootless typically uses a user-space network helper. There is not necessarily a host veth/bridge like in rootful bridge networking.

### Having a Container IP Means the LAN Can Reach It Directly

Internal rootless IPs are usually not directly routable from the LAN. Inbound access normally requires port forwarding or an appropriate network architecture.

### Rootless Does Not Need to Worry About Low Ports

Ports below 1024 typically require special privileges on the host. Helpers and system configuration determine publishing capability.

### Rootless Volumes Are the Same as Rootful Volumes

The two modes usually have separate graph roots and volume stores. Changing users or switching daemons can make volumes appear missing.

### A Rootless Container Can Read Any Host File Because It Has Internal Root

Read/write permissions are constrained by UID/GID mappings and the host user's filesystem permissions. Root inside a namespace cannot bypass host permissions.

### Cgroups v2 Always Automatically Enforces All Limits

The runtime requires controllers to be enabled and the subtree delegated. You must read back cgroup files to verify.

### Declaring Limits in Compose Proves Limits Are Active

Compose describes desired configuration. The kernel can only enforce it when the runtime has the required permissions and controllers.

### Rootless Eliminates All Container Escape Risks

Rootless reduces runtime privileges, but still shares the kernel. Kernel, runtime, application, and user data vulnerabilities remain risks that must be managed.

## Self-Check

1. How do rootless containers use user namespaces to map UIDs/GIDs?
2. Why is UID 0 inside a container not equivalent to root on the host?
3. Which network backends can rootless Docker and rootless Podman use?
4. Why should you not assume a rootless container has a host veth and bridge?
5. What limitations apply to port publishing and low ports below 1024?
6. How do you test DNS and outbound connectivity in a rootless network?
7. Why do rootless and rootful have different storage graph roots?
8. How do subordinate UIDs/GIDs affect bind mounts and ownership?
9. When is `fuse-overlayfs` used?
10. What do SELinux `:Z` and `:z` mean when bind mounting with Podman?
11. Why does rootless resource control usually require cgroups v2 and systemd delegation?
12. How do you verify `memory.max`, `cpu.max`, and `pids.max` are actually enforced?
13. If the runtime accepts `--memory` yet the cgroup has no hard limit, which components need inspection?
14. Build a checklist for deploying a rootless API that publishes HTTP, stores uploads in a volume, and limits memory/CPU/PIDs.

By properly identifying the network backend, storage mapping, and cgroup delegation, learners can operate rootless containers with lower privileges while clearly understanding the real limits of connectivity, data, and resources.
