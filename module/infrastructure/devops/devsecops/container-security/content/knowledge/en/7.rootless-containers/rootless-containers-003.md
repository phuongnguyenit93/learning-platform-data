# Subordinate UID/GID Mapping and Host Permissions

## 1. Why Do Rootless Containers Need Identity Mapping?

Linux containers share the kernel with the host. If a process inside a container holds UID 0, that **does not necessarily** mean the process holds UID 0 in the host's identity space. A Linux **user namespace** lets a process see a set of UIDs/GIDs distinct from those in the parent namespace. This is the foundation of many **rootless container** mechanisms: a regular host user can operate part of the container environment without a root-owned daemon and without automatically granting full host privileges to the application.

For example, user `alice` has UID 1000 on the host. Inside a user namespace, a process may see itself as `root` (UID 0), yet the kernel maps that identity to host UID 1000. Other UIDs, such as the application's UID 10001 inside the container, may map to a **subordinate UID** allocated to `alice`, such as UID 241072 on the host.

Without understanding this mapping, operations teams easily:

- Assume `root` inside a container is always root on the host.
- Assume `USER 10001` in an image guarantees the host does not see that UID.
- Use `chmod 777` or run containers with high privileges when a bind mount returns `Permission denied`.
- Allocate overlapping subordinate UID/GID ranges to multiple users or services.
- Set wrong file permissions, ACLs, or secret permissions on shared volumes.
- Confuse a rootless daemon, user-namespace remapping, and running an application as non-root.

In the **Running Rootless** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module, this lesson focuses on **subordinate UID, GID mapping, and host permissions**: how the kernel interprets identities, how rootless runtimes use allocated identities, how to verify filesystem/mount boundaries, and what controls are required across image design, registries, Kubernetes workloads, runtime monitoring, and incident response.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish rootless container engines, user namespaces, subordinate IDs, and non-root processes.
2. Read `/etc/subuid`, `/etc/subgid`, `/proc/<pid>/uid_map`, and `/proc/<pid>/gid_map`.
3. Calculate host UID/GIDs from container identity maps using concrete numerical examples.
4. Explain the role of `newuidmap`/`newgidmap` and the restrictions against unprivileged map writes.
5. Analyze DAC/ACL permissions, volume bind mounts, shared storage, idmapped mounts, and file ownership.
6. Inspect rootless Docker/Podman setups in read-only mode and run labs inside isolated temporary directories.
7. Build a threat model, deployment checklist, and troubleshooting workflow for host-side UID/GID errors.

## 2. Distinguishing Four Easily Confused Concepts

| Concept | What Changes? | What Is **Not** Guaranteed? |
|---|---|---|
| **Non-root application** (`USER 10001`, `runAsUser`) | Process uses a non-zero UID **in the namespace where it runs** | Does not automatically create a user namespace or remap host UIDs |
| **User namespace** | Creates UID/GID and capability scopes relative to the parent namespace | Does not automatically limit CPU/RAM, egress, secrets, mounts, or all syscalls |
| **Subordinate UID/GID allocation** | Defines ID ranges outside the host that a user is allowed to request for mapping | Does not automatically create namespaces, grant filesystem access, or start containers |
| **Rootless container engine** | Daemon/container management flow runs under a non-root host account using user namespaces and related mechanisms | Does not turn workloads into VMs or render every operation or mount harmless |

There is also **Docker `userns-remap`**: the Docker daemon may still run with root privileges, while the UID/GIDs of container processes map to a different ID range on the host. This mechanism **differs** from Docker Rootless mode, where both the daemon and containers operate with regular user privileges per design and support conditions.

Comparison examples:

| Deployment | Docker/Podman daemon or management tool | Container UID 0 seen from host | Notes |
|---|---|---|---|
| Rootful container, no remap | Has host privileges | Usually UID 0 on host | Still subject to namespaces, capabilities, seccomp, LSM, and runtime config |
| Rootful daemon + `userns-remap` | Daemon remains privileged | A remapped unprivileged UID | Better protection for container processes, yet the daemon remains a privileged asset |
| Rootless engine (common setup) | Regular user, non-root | Typically maps to the UID of the user running the engine | Other UIDs may map into the subordinate range |
| Non-root in container **without** user namespace | Depends on engine | Container UID is usually the exact same numeric UID in the host namespace | Non-root does not imply remapping |

Do not treat the table as a promise that every version/runtime uses the exact same map. A rootless engine may choose another mapping or use options such as `--userns=keep-id` in Podman. **The decisive evidence is always the actual UID/GID map** and permissions of the running process.

## 3. How Do User Namespaces Work?

### 3.1. Process View and Kernel View

A Linux user namespace gives a process an identity set and capability scope within its own namespace. Kernel APIs check permissions based on:

- Process UID/GID per the mapping across namespaces.
- Permissions of the object, filesystem, ACLs, and relevant mounts.
- Capabilities within the **user namespace owning the resource** or appropriate kernel context.
- Other policies such as seccomp, AppArmor/SELinux, device access, and LSMs.

**UID 0 inside a separate user namespace does not automatically possess `CAP_SYS_ADMIN` or root privileges of the host's initial user namespace.** Certain capabilities can be exercised on resources owned by that user namespace; many host operations remain denied.

### 3.2. Visualizing Two Identity Spaces

~~~mermaid
flowchart LR
    A["Host user alice<br/>UID 1000 / GID 1000"] --> E["Rootless engine / user namespace"]
    S["Host subordinate IDs<br/>UID 231072..296607<br/>GID 231072..296607"] --> E
    E --> C["Container"]
    C --> R["Container UID 0<br/>→ host UID 1000"]
    C --> N["Container UID 10001<br/>→ host UID 241072"]
    C --> G["Container GID 10001<br/>→ host GID 241072"]
    H["Host UID 0"] -.->|"Not in example mapping"| E
~~~

Suppose a user namespace has the map:

~~~text
container ID  host/parent ID  count
0             1000            1
1             231072          65536
~~~

The first row maps solely container UID 0 to host UID 1000. The second row maps:

- Container UID 1 → host UID 231072.
- Container UID 10001 → host UID 241072.
- Container UID 65536 → host UID 296607.

The number 241072 comes from calculating `231072 + (10001 - 1)`. The 65,536-ID range from 231072 through 296607 is **inclusive**.

**Note on nested namespaces:** the "outside" field in `uid_map` identifies the **direct parent namespace**, not necessarily an ID in the host's initial user namespace. If multiple levels of user namespaces exist, chain the mappings across each level before drawing conclusions about the host ID.

### 3.3. What Does Unmapped Mean?

If no line in the map covers a UID/GID, the kernel cannot translate that ID in the corresponding direction. When observing ownership from another namespace, an **overflow ID** (commonly shown as 65534, though configurable) may appear in place of the unmapped ID. A syscall requiring an unmapped ID may also fail depending on the operation.

Consequently, `ls -ln` inside a container showing UID 65534 does not prove the file actually belongs to user `nobody` on the host. Compare the mapping against actual host ownership and mount semantics.

## 4. What Are Subordinate UID/GIDs?

**Subordinate user/group IDs** are managed ID ranges that an account can use in user namespace mappings. On many Linux distributions, allocation info lives in:

- `/etc/subuid` — ranges of subordinate **user IDs**.
- `/etc/subgid` — ranges of subordinate **group IDs**.

Illustrative example:

~~~text
# /etc/subuid
alice:231072:65536
bob:296608:65536

# /etc/subgid
alice:231072:65536
bob:296608:65536
~~~

Each line follows the form:

~~~text
owner:start_id:count
~~~

Wait — let's make sure the code fence matches VI exactly (`~~~text` ... `~~~`). Let's ensure clean `~~~text` fence! No stray backticks! Let's double check line 125-127 of VI:
125: ~~~text
126: owner:start_id:count
127: ~~~
Good! Let's make sure we write clean `~~~text`!

In the example above, `alice` is allocated 65,536 UIDs starting from 231072 and 65,536 GIDs starting from 231072. `bob` uses a separate, non-overlapping range. **UID and GID are two distinct numbering spaces**, so identical numeric values in the two files do not turn a UID into a GID.

Files may contain multiple lines for one owner; lookup mechanisms can depend on system configuration/identity sources. Check organizational policy and platform account management tools rather than assuming every host has a single range per user.

### 4.1. A Subordinate ID Allocation Is Not a Root Account

The range 231072–296607 consists of **numeric IDs on the host**, not tens of thousands of password-authenticated login users, nor do they hold special privileges just for being called subordinate. In host filesystem checks, they remain regular UIDs/GIDs used by the kernel to evaluate permissions and ownership.

A file on the host owned by UID 241072 can belong to a process running as container UID 10001 per the example mapping. On the host, `ls -ln` displays numeric owner 241072; inside the container, given matching mount and user namespace, the file can appear as UID 10001.

### 4.2. Why Manage Ranges and Prevent Overlap?

If multiple services receive overlapping subordinate ranges, processes designed in separate trust domains could map to the exact same host UID/GID. This complicates filesystem permission boundaries, audit attribution, and shared data handling.

Allocation principles:

1. Allocate ranges from a trusted administrative source with clear inventory and ownership.
2. Avoid overlapping ranges across principals according to organizational isolation policies.
3. Avoid overlapping with real UID/GIDs used for other services, data, or accounts on the host.
4. Allocate enough IDs for the chosen workload and runtime; do not open endlessly wide ranges just to fix errors.
5. Document lifecycle procedures when creating/deleting/migrating users, especially volume data carrying old owner IDs.
6. In multi-host environments, establish an ID consistency strategy if sharing storage; numeric ranges on host A do not automatically match host B.

Some Docker Rootless guides use **at least 65,536 subordinate UIDs and GIDs** for typical setups. Specific requirements must be verified against the engine, version, and configuration method; do not enforce this threshold as a universal rule for every user namespace or runtime.

### 4.3. Reading Configuration Without Modifying the Host

On an authorized Linux lab host:

~~~bash
id
id -u
id -g

# View only lines for the currently logged-in account:
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
~~~

If no matching line appears, the account may lack allocated subordinate ranges or the system uses another management source. Do not manually create/edit `/etc/subuid` and `/etc/subgid` on production nodes without administrative authority and provisioning procedures.

## 5. Decoding `uid_map` and `gid_map` in `/proc`

Key files:

- `/proc/<pid>/uid_map` — UID mapping for the process's user namespace.
- `/proc/<pid>/gid_map` — GID mapping for the process's user namespace.
- `/proc/<pid>/setgroups` — state controlling whether `setgroups(2)` can be called in the user namespace, when present.
- `/proc/<pid>/ns/user` — link representing the process's user namespace.

### 5.1. Three-Column Format

Example:

~~~text
$ cat /proc/self/uid_map
         0       1000          1
         1     231072      65536

$ cat /proc/self/gid_map
         0       1000          1
         1     231072      65536
~~~

The three columns in order are:

1. **Starting ID inside** the current user namespace.
2. **Starting ID outside** (direct parent namespace).
3. **Number of consecutive IDs** in the mapped segment.

For a line `inside_start outside_start length`, when `inside_id` falls within the valid range:

\[
\operatorname{outside\_id}
=\operatorname{outside\_start}
+(\operatorname{inside\_id}-\operatorname{inside\_start})
\]

Subject to:

\[
\operatorname{inside\_start}\le\operatorname{inside\_id}
<\operatorname{inside\_start}+\operatorname{length}
\]

In the example, container UID 10001 belongs to the segment starting at 1, so it maps out to 231072 + 10000 = **241072**. UID 0 belongs to the first line so it maps out to host UID **1000**, not 231071.

Formatting notes: numbers are **decimal values**, rows do not need to be sorted as in the example, and a user namespace can contain multiple non-contiguous segments depending on the configured mapping.

### 5.2. GID Mapping Cannot Be Inferred from UID Mapping

Even when `uid_map` and `gid_map` files look similar, they govern two independent identity spaces. Inside a container, run:

~~~bash
id -u
id -g
id -G
~~~

`id -G` also lists the **supplementary groups** to which the process belongs. This is vital when assessing group permissions on bind mounts. Do not inspect only the UID owner while ignoring GID, mode, ACLs, and supplementary groups.

### 5.3. Role of `/proc/<pid>/setgroups`

Modifying the GID map of an unprivileged user namespace is also tied to safety rules preventing privilege gain through supplementary groups. On Linux, there is a mechanism to set `setgroups` to `deny` in appropriate situations before writing the GID map.

Tools and runtimes typically handle this detail for applications. **Do not manually write to `/proc/<pid>/gid_map` or `setgroups` of production processes** to "fix permissions"; kernel rules are strict and wrong edits can break the environment.

### 5.4. Reading the Namespace Without Guessing from `id`

~~~bash
id
readlink /proc/self/ns/user
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
~~~

The `setgroups` file may be absent or display differently depending on the environment. If `id` prints `uid=0(root)` while `uid_map` maps 0 → 1000, the accurate conclusion is **UID 0 in that namespace corresponds to UID 1000 in the parent namespace**, not root across the entire host.

## 6. `newuidmap`, `newgidmap`, and Controlling Map Creation

An unprivileged process cannot arbitrarily draw mappings to any host UID/GID it likes. The kernel restricts writing mappings; on many distributions, rootless runtimes use two helpers:

- `newuidmap`: assists in setting user ID mappings according to granted permissions.
- `newgidmap`: assists in setting group ID mappings according to granted permissions.

These helpers usually belong to account-management packages (such as shadow utilities) and may be installed with limited privilege mechanisms to execute authorized kernel operations. They verify the mapping against granted permissions and allocated subordinate ranges, rather than allowing callers to map host UID 0 arbitrarily.

### 6.1. Conceptual Sequence of Operations

~~~mermaid
sequenceDiagram
    participant U as Regular host user
    participant R as Rootless runtime
    participant H as newuidmap/newgidmap
    participant K as Linux kernel
    participant F as /etc/subuid and /etc/subgid
    U->>R: Request to run container
    R->>K: Create user namespace
    R->>H: Request setup of suitable mapping
    H->>F: Validate authorized ID ranges
    H->>K: Write mapping per kernel rules
    K-->>R: Namespace has UID/GID map
    R->>K: Initialize process, mounts, network per privileges
    K-->>U: Container runs with limited host privileges
~~~

Simplified diagram. Actual order and tools depend on Docker Rootless, Podman, or other runtimes, kernel, user namespaces, and setup method.

### 6.2. Errors That Should Not Be "Quick-Fixed" with Privileges

| Symptom | Possible Cause | Remediation Approach |
|---|---|---|
| `newuidmap: command not found` | Missing required helper/software | Ask platform team to install via managed package and policy |
| Mapping reports `Operation not permitted` | User namespace restricted, missing subordinate range, helper lacks rights, or invalid rule | Check kernel policy, range config, helpers, and logs |
| Cannot map UIDs inside image | ID range too narrow or incompatible userns config | Assess required ID count, change mapping under governance |
| Group mapping fails | Missing valid `subgid`, `setgroups` rule, or misconfigured helper | Investigate root cause; do not use `chmod 777` to bypass error |
| Host files display unfamiliar UID | File owner is a subordinate ID or unmapped | Cross-check both host and container, inspect mount |

Do not manually tweak setuid bits of `newuidmap`/`newgidmap`, disable userns restrictions, or fall back to `sudo docker` as an uncontrolled escape hatch. Those actions change the security model and require review.

## 7. Host Permissions: Who Can Actually Read, Write, or `chown`?

### 7.1. DAC Permissions Based on Mapped UID/GID

Linux checks filesystem permissions using the kernel identifiers of processes and objects, combined with mode, ACLs, supplementary groups, mount flags, LSMs, and other conditions.

Suppose on the host:

~~~text
Host user alice has UID 1000, GID 1000.
/home/alice/private.txt has owner 1000:1000, mode 0600.
Container UID 0 → host UID 1000.
Container UID 10001 → host UID 241072.
~~~

With a bind mount permitting reads:

- Container process UID 0 can usually read `private.txt` because it maps to **host UID 1000**, the file's owner; still subject to mount and LSM.
- Container process UID 10001 **lacks owner permission** on the host UID 1000 file simply because it runs in the same container. Without group/ACL/other access, reading fails.
- No "host root privilege" is derived from the name `root` inside the container. Access in the example comes from UID 1000 of the host user itself.

This is one reason rootless does not mean "the container cannot read files belonging to the user running the engine". If a user bind-mounts a directory containing source code, credentials, SSH keys, or cloud configs, a rootless container granted access to that mount can operate on files the host user is allowed to access.

### 7.2. File Ownership Viewed from Both Sides

With the example mapping:

| Actual Owner on Host | Owner Seen in Container | Explanation |
|---:|---:|---|
| 1000 | 0 | Direct mapping line 0 → 1000 |
| 231072 | 1 | Start of subordinate range |
| 241072 | 10001 | Container UID 10001 in second range |
| 296607 | 65536 | Last mapped ID in example |
| 0 | May appear as overflow ID | Host root UID is unmapped in sample map |

Display differences also depend on mount idmapping, filesystems, and nested namespaces. Do not treat this table as an assertion about a Podman container using `--userns=keep-id` or every Linux distribution.

### 7.3. `chown` from Inside Does Not Mean `chown` to Host Root

If a container process has appropriate permission to call `chown` on a file, the new owner must be mapped via the user namespace and permitted by the kernel. For example, changing owner to container UID 10001 can make the host see the file owned by UID 241072, **not** 10001 or host root.

However, the right to call `chown` is not automatic: mode, capabilities in the exact user namespace, mount, filesystem/LSM, and actual ownership can still block it. Avoid granting broad `CAP_CHOWN` or running privileged solely to fix volume permission errors.

### 7.4. Numeric Identifiers Do Not Equal Enterprise Identities

The host might lack a username corresponding to UID 241072; `ls -l` may show raw numbers. This is normal when a subordinate UID owns files. To trace ownership, you need the administrative map of user namespaces and subordinate ranges, not just `/etc/passwd`.

In incident response, logs should record **numeric UID/GIDs**, process/container IDs, namespace identifiers, and the actual mapping at collection time. A `root` label inside a container easily misleads analysts about privilege scope.

## 8. Bind Mounts, Named Volumes, and Owner Mismatch Issues

### 8.1. Why Does `Permission denied` Happen?

For instance, an application inside an image uses:

~~~dockerfile
FROM alpine:3.20
RUN addgroup -S app && adduser -S -G app -u 10001 app
USER 10001:10001
WORKDIR /app
CMD ["sh", "-c", "id; sleep 3600"]
~~~

If the runtime maps UID 10001 → host UID 241072, while the bind-mounted directory has host owner UID 1000 and mode `0700`, the container process may fail to access the directory. Replacing `USER 10001` with `USER root` might make permissions work under a specific mapping (since container UID 0 → host UID 1000), yet this **is not the standard solution** for every service.

Better approaches:

1. Grant proper group/ACL permissions to the actual host owner following least privilege.
2. Use a runtime-managed volume and inspect how IDs map on that volume.
3. Use idmapped mounts or supported volume-mapping options after evaluating semantics and permissions.
4. Design consistent non-root workloads and volume ownership from build/deploy onward.
5. Avoid mounting unnecessary home/secret directories; mount strictly the data the application needs.

Never run `chmod -R 777` or blindly `chown -R` on shared data directories or NFS mounts. Those operations widen permissions or break ownership for other workloads.

### 8.2. Bind Mounts vs. Named Volumes

| Mechanism | Characteristics | Risks / Questions |
|---|---|---|
| **Bind mount** | Exposes an existing host path into the container | Do owner/mode/ACL/SELinux and the mapping between both sides align? |
| **Named volume** | Runtime manages storage location and lifecycle | How does the runtime initialize/chown data; is the volume reused across different mappings? |
| **Tmpfs** | Temporary data in memory per mount policy | Capacity, permissions, memory pressure, and data loss on stop |
| **CSI/PVC on Kubernetes** | Storage provisioned by CSI/cluster | `fsGroup`, NFS `root_squash`, SELinux, CSI driver, idmap support |

Do not assume a named volume automatically resolves all UID/GID errors; data created in prior versions or under a changed mapping can still carry old owners.

### 8.3. Idmapped Mounts

Some kernels/filesystems/runtimes support **idmapped mounts**, presenting altered file ownership **on a specific mount** without recursively running `chown` across all inodes. This mechanism can be helpful when combining rootless/userns with volumes.

However:

- Support depends on kernel, filesystem, runtime, and mount type.
- An idmapped mount changes the permission view per mount; it does not mean real IDs on the backing filesystem changed.
- Interactions with SELinux, ACLs, NFS/remote storage, and data-sharing designs must be checked.
- Do not roll out idmapped mounts in production merely because a lab ran; verify threat model and supportability.

### 8.4. Filesystem Support Levels

Rootless runtimes can use OverlayFS when supported by the kernel or mechanisms like `fuse-overlayfs` in some environments. Remote filesystems like NFS may impose specific restrictions on user namespaces, xattrs, ownership, root squashing, and mount operations.

Consequently, an image running smoothly on local ext4/xfs is not guaranteed to behave identically on NFS, CIFS, or CSI volumes. For persistent data, test on the **actual storage type** of the deployment environment.

## 9. Rootless Docker: Verifying Engine and Mapping

### 9.1. Rootless Daemon Differs from Rootful Daemon

Docker Rootless mode operates the Docker daemon and containers under a regular host account per Docker's supported model. In a common setup:

- The user has suitable subordinate UID/GIDs.
- The system has user namespace support and configured helpers.
- The daemon/socket belongs to the user session, not the default rootful daemon.
- Networking, storage, and cgroup management use mechanisms compatible with user permissions.

Docker Rootless mode is not rootful Docker with `userns-remap`, nor is it setting `USER 10001` in a Dockerfile.

### 9.2. Inspection Commands That Do Not Modify the Host

~~~bash
docker context ls
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'

# Read-only check of container info; replace ID with valid lab container:
docker ps
~~~

Some versions report a security option related to `rootless` in `SecurityOptions`. Cross-check the actual context and daemon socket/identity; **do not rely solely on the CLI running without `sudo`** to conclude the daemon is rootless. Users can access a rootful daemon via the `docker` group, and control over a rootful socket typically carries risk equivalent to host administrative privileges.

### 9.3. Reading the Mapping of a Lab Container

Once a **rootless Docker daemon is confirmed**, run a network-isolated test container:

~~~bash
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.20 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

The command only prints process details and makes no host changes beyond the container lifecycle. Docker may need to pull the image through the daemon before running. If the machine lacks a valid rootless environment, **do not switch to sudo/rootful Docker just to match the example output**.

UID 0 → user's host UID along with a subordinate range is one common mapping style; other outputs can result from engine/runtime configuration or nested user namespaces. Record actual output and consult documentation for your version.

### 9.4. Rootless Sockets Remain Sensitive Assets

Rootless Docker typically uses a socket inside the user's runtime directory, e.g., `$XDG_RUNTIME_DIR/docker.sock`; verify exact path and context on the real host.

Whoever controls the engine socket can:

- Create containers/processes with the privileges of the user operating the engine.
- Mount files/directories accessible to that user per engine config.
- Consume CPU/disk/network and potentially read/write data within that user's scope.

This is a significant risk even when not equivalent to host root. Never bind-mount the Docker socket into application containers, expose the Docker API over unauthenticated TCP, or grant socket access to untrusted users.

## 10. Rootless Podman: Mappings Can Differ from Docker

Podman supports running without root; how services, containers, and mappings are organized depends on rootless options, version, storage driver, and user namespace mode. Reference commands when **Podman is validly installed**:

~~~bash
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
~~~

`podman unshare` executes commands inside the user namespace used by Podman for rootless storage/operations. This is a useful observation point, yet **does not replace reading a specific container's mapping**, especially if the container uses other options.

Lab container check example:

~~~bash
podman run --rm --network none --read-only \
  --cap-drop ALL \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Podman supports namespace modes like `keep-id` or `auto` in certain versions/configurations. These modes can affect the identity seen inside the container and volume permissions. Do not copy Podman flags to Docker or Kubernetes without verifying engine support and equivalent semantics.

### 10.1. When Is `keep-id` Useful?

Some developer workflows want the container process to have UID/GIDs compatible with the host account so it can edit files in a working directory without leaving data owned by unfamiliar subordinate IDs. Podman's `--userns=keep-id` mode can serve this goal under supported conditions.

However:

- Do not assume all UIDs in the container map 1:1.
- Do not use `keep-id` as a way to bypass permission controls on sensitive volumes.
- Verify actual file permissions and mappings via `uid_map`/`gid_map`, rather than inferring from the mode name.

## 11. Lab A — Calculating Mappings from Sample Data

**Objective:** Understand how mapping segments translate UID/GIDs and explain ownership without running a privileged daemon.

### 11.1. Data

Assume host user `alice` has UID/GID 1000; subordinate ranges:

~~~text
/etc/subuid: alice:231072:65536
/etc/subgid: alice:231072:65536
~~~

Hypothetical mapping:

~~~text
uid_map:
0 1000 1
1 231072 65536

gid_map:
0 1000 1
1 231072 65536
~~~

Calculate the host identity for these IDs:

| Container ID | Host ID | Reasoning |
|---:|---:|---|
| 0 | 1000 | Dedicated mapping line |
| 1 | 231072 | Start of subordinate range |
| 100 | 231171 | 231072 + (100 − 1) |
| 10001 | 241072 | 231072 + (10001 − 1) |
| 65536 | 296607 | Last ID in segment |
| 65537 | Unmapped in example | Outside both segments |

Both UID and GID mapping files are identical in the example, yet calculations must be done **separately**. If GID 10001 mapped differently from UID 10001, group/ACL checks on the host would differ too.

### 11.2. Application Exercises

1. Host file `config.yml` has owner `1000:1000` and mode `0600`. Can container process UID/GID 0:0 read it when mounted read-only and permitted by LSM?
2. Can container process UID/GID 10001:10001 read that file with mode `0600`?
3. What numeric host UID can a file successfully created by container UID 10001 in an appropriate volume carry?
4. A host file has owner UID 0, mode `0644`. Can a non-root container process read it via `other` permissions? Can it write to it?
5. Why can't `root` inside a container automatically `chown` a host file owned by UID 0?

**Hints:**

- Question 1: under this mapping, container UID 0 corresponds to host UID 1000, so owner access applies; still depends on mount/LSM.
- Question 2: no, unless an appropriate additional permission mechanism or different mount mapping is present.
- Question 3: typically host UID 241072 per the stated mapping.
- Question 4: `other read` permission may allow reading, but not writing without further privileges.
- Question 5: capabilities/UID 0 are scoped to the user namespace; host UID 0 is unmapped and other permission checks apply.

## 12. Lab B — Safe Observation on a Rootless Runtime

Perform this lab only when a valid rootless Docker or Podman setup exists on a **development/lab Linux machine**, without altering host account policies or using `sudo` to force the engine to run.

### 12.1. Pre-Check the System

Run on the host:

~~~bash
id -u
id -g
grep "^$(id -un):" /etc/subuid
grep "^$(id -un):" /etc/subgid
~~~

Then choose **one** installed and authorized rootless runtime; do not run both Docker and Podman unnecessarily.

For Rootless Docker:

~~~bash
docker info --format '{{json .SecurityOptions}}'
docker run --rm --network none --read-only --cap-drop ALL \
  alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

For Rootless Podman:

~~~bash
podman info --format '{{.Host.Security.Rootless}}'
podman run --rm --network none --read-only --cap-drop ALL \
  docker.io/library/alpine:3.20 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

The Alpine image is an observation example; in organizational environments, use approved images and pin digests in real deployments. These commands require no networking from inside the container, though the engine may contact a registry to pull the image first.

### 12.2. Testing Bind Mounts Using a Non-Sensitive Dummy File

Perform the next steps **solely** on a newly created temporary directory owned by your account. Do not mount all of `$HOME`, `~/.ssh`, the Docker socket, Kubernetes credentials, or secret directories.

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"
printf 'lab-data-only\n' > "$LAB_DIR/note.txt"
chmod 600 "$LAB_DIR/note.txt"
stat -c '%u:%g %a %n' "$LAB_DIR" "$LAB_DIR/note.txt"
~~~

For Rootless Docker:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; ls -ln /work; cat /work/note.txt; cat /proc/self/uid_map'
~~~

If the rootless engine maps container UID 0 → the current host UID, container process UID 0 can usually read the user's mode `0600` host file, provided bind mount and LSM permit it. **Do not generalize this finding to every mapping or storage backend.**

Test using a non-zero UID process, still mounted **read-only**:

~~~bash
docker run --rm --network none --cap-drop ALL \
  --user 10001:10001 \
  --mount "type=bind,src=$LAB_DIR,dst=/work,readonly" \
  alpine:3.20 \
  sh -c 'id; ls -ln /work; cat /work/note.txt; cat /proc/self/uid_map'
~~~

Under the example's mapping and `0700`/`0600` modes, process UID 10001 maps to a subordinate UID distinct from the host owner and **may receive Permission denied**. This is an intentional observation, **not a sign that rootless is broken**. Systems with idmapped mounts, SELinux restrictions, or other mappings will behave differently; record the context.

**If using Podman:** replace `docker run` with the equivalent `podman run` command and mount `-v "$LAB_DIR:/work:ro"` if that is the syntax supported by your version. With SELinux, mount labeling may need different configuration; do not relax SELinux or relabel directories holding real data just to make the lab pass.

### 12.3. Scoped Lab Cleanup

Before deleting, verify the variable still points to the exact directory created by `mktemp`:

~~~bash
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
~~~

Only once confirmed that this is the dedicated temporary lab directory containing solely the dummy file:

~~~bash
rm -f -- "$LAB_DIR/note.txt"
rmdir -- "$LAB_DIR"
~~~

Do not run cleanup commands if `LAB_DIR` is empty, altered, or points elsewhere. In environments holding important data, mount/cleanup actions must be reviewed to guarantee no out-of-lab files are touched.

### 12.4. Observation Report

Record a small table:

| Subject | UID/GID inside container | Corresponding host UID/GID | Readable mode `0600` file? |
|---|---|---|---|
| Rootless runtime and host user | Per `id` | Per host `id` | N/A |
| Default container | Per `id`, `uid_map`, `gid_map` | Calculated from mapping | Record real result |
| Container `--user 10001:10001` | 10001:10001 | Calculated from mapping | Record real result |

Do not substitute example numbers for measured results; conclusions must rest on the runtime you just tested.

## 13. Lab C — Minimal User Namespace Without a Container Engine

When the Linux system permits unprivileged user namespace creation, you can run an **observation-only** command without Docker/Podman:

~~~bash
unshare --user --map-root-user sh -c \
  'id; cat /proc/self/uid_map; cat /proc/self/gid_map; readlink /proc/self/ns/user'
~~~

`--map-root-user` maps the current user to UID/GID 0 inside the new namespace via the mechanism supported by `unshare`, without requiring manual edits to `/etc/subuid`. This is typically a **single-ID mapping**, unlike the multi-subordinate-ID mapping of rootless engines.

If the kernel or policy forbids unprivileged user namespaces, the command may report `Operation not permitted`. Do not disable host kernel/userns policies to force the lab to run. Being denied is itself a learning outcome: namespace creation is governed by system policy.

Do not use this command to manipulate mounts, devices, or host files; the goal is strictly comparing `id` against `uid_map`/`gid_map`.

## 14. Kubernetes: `runAsUser` Does Not Mean Rootless

In Kubernetes, at least three layers determine identity:

1. **Image:** `USER` in the Dockerfile/OCI image metadata.
2. **Pod/Container security context:** `runAsUser`, `runAsGroup`, `runAsNonRoot`, `fsGroup`, and other constraints.
3. **Kubelet/container runtime and host:** user namespace mapping, storage/mount ID mapping, and node deployment model.

Example non-root workload:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: id-observer
  namespace: rootless-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: observer
      image: alpine:3.20
      command: ["/bin/sh", "-c"]
      args:
        - 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; sleep 30'
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
~~~

**This is a non-root Pod, which does not automatically confirm execution in a dedicated user namespace.** If the runtime does not enable user namespaces for the Pod, UID 10001 inside the container usually corresponds to numeric UID 10001 in the host user namespace, rather than a subordinate UID created automatically by this PodSpec.

Kubernetes supports running Pods with user namespaces on versions/platforms meeting prerequisites. Deployments supporting `spec.hostUsers: false` can request a Pod user namespace, though availability depends on **Kubernetes version, feature support, kernel, CRI/runtime, volumes, and node policy**. Do not copy this field onto an unsupported cluster and treat it as enabling a rootless Docker daemon.

Configuration snippet **applicable only after verifying cluster support**:

~~~yaml
spec:
  hostUsers: false
~~~

**A Pod user namespace does not mean kubelet/container runtime daemons run rootless.** A host-managed runtime can still create Pod user namespaces to reduce container privileges. Verify both concepts separately.

### 14.1. `fsGroup` and Volume Permissions

`fsGroup` can assist with group-based permissions on certain volume types, depending on the CSI driver, filesystem, and cluster policy:

~~~yaml
spec:
  securityContext:
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 2000
~~~

This **does not guarantee** all volumes automatically change owner/mode or that every filesystem becomes writable. Some CSI drivers manage permissions independently; remote storage may have `root_squash`, ACLs, or differing ID mappings. If user namespaces are used, ID mapping between the Pod and host/storage must also be evaluated.

Before adding `fsGroup`, ask: what type of volume is it, how are group permissions handled, are there shared secrets/mounts, and who controls file ownership on the backing store?

### 14.2. Diagnosing Inside a Pod

~~~bash
kubectl -n <namespace> exec <pod> -c <container> -- id
kubectl -n <namespace> exec <pod> -c <container> -- cat /proc/self/uid_map
kubectl -n <namespace> exec <pod> -c <container> -- cat /proc/self/gid_map
kubectl -n <namespace> describe pod <pod>
kubectl -n <namespace> get pod <pod> -o yaml
~~~

When inspecting Pod YAML or logs, avoid pasting secrets, tokens, and sensitive env vars into uncontrolled tickets. Cross-check output against node/pod policies and verify backing storage with the platform team if needed.

## 15. Rootless Does Not Replace Other Security Layers

~~~mermaid
flowchart TD
    SRC["Source / CI / SBOM"] --> IMG["Assessed + signed image"]
    IMG --> REG["Registry with permissions and policy"]
    REG --> R["Rootless / user namespace"]
    R --> N["Non-root + capabilities + no_new_privs"]
    R --> F["Host UID/GID mapping + mount permissions"]
    R --> K["Seccomp / AppArmor / SELinux"]
    R --> C["Cgroups + network + secrets policy"]
    N --> O["Runtime monitoring / audit / response"]
    F --> O
    K --> O
    C --> O
~~~

Rootless can reduce the impact of scenarios requiring host root privileges, yet does not automatically prevent:

- Application RCE vulnerabilities.
- Reading secrets mounted/provisioned to the process.
- Unauthorized egress connections or API calls using available credentials.
- Attacks targeting the kernel shared among containers.
- Abuse of the host user's rootless engine socket privileges.
- Resource exhaustion when cgroup, PID, file descriptor, and disk limits are absent.
- Malicious image substitution in the supply chain if registry/CI policies are missing.

**Rootless reduces privileges; it does not create a security boundary equivalent to a VM with an isolated kernel.** When stronger isolation is needed, consider sandboxed runtimes/VM isolation alongside appropriate security policies.

## 16. Threat Modeling: Subordinate IDs and Filesystems

### 16.1. Actors and Assets

Actors may include: an attacker with RCE in a workload, a developer running untrusted images, an internal service with read access to the rootless socket, an operator configuring overlapping ID ranges, or another user on the host.

Assets include: home directory data of the user running the rootless engine, shared volume filesystems, container images and storage, host user privileges, CI/Kubernetes credentials, subordinate ranges, active mappings, and audit trails.

### 16.2. Four Core Scenarios

| Scenario | Preconditions | Potential Impact | Controls |
|---|---|---|---|
| **Bind-mounting sensitive data** | Rootless container mounts a host directory readable by the user | Compromised app can read granted files on the mount | Mount exact directory, read-only where possible, never mount secrets/sockets |
| **Overlapping subordinate ranges** | Two principals administratively mapped to overlapping IDs | Ambiguous ownership and audit boundaries on host | Centralized range management, overlap checks, inventory |
| **Owner mismatch after node migration** | Storage holds files from old subordinate UIDs; new host uses another range | `Permission denied` or mismatched ownership | Consistent ID strategy, planned migration, backups, and testing |
| **Exposed rootless socket** | Untrusted process can control the engine socket | Spawn containers/mount data under host user rights; consume resources | Least-privilege socket permissions, account isolation, never mount socket into apps |

### 16.3. Questions to Answer During Review

1. Which user owns the rootless daemon/socket? Which host directories can that user read?
2. Which UID/GID does the container process run under **inside the namespace**, and how does it map to the host?
3. Are there supplementary groups, ACLs, or idmapped mounts altering effective permissions?
4. Are there unnecessary `hostPath`, socket, or credential bind mounts?
5. Does the subordinate range overlap with any other account/service or workload range?
6. Are mappings consistent across hosts if volumes migrate?
7. Does the rootless engine have suitable cgroups, networking, and storage to curb resource abuse?
8. Can you trace container ID → user namespace → host owner → image digest → CI release?

## 17. Practical Issues: Socket Permissions, Network Ports, and Cgroups

### 17.1. Runtime Socket and API

Risks from a rootful Docker socket are typically severe because controlling a rootful daemon can lead to host privileges. A rootless socket is scoped to the host user yet still needs tight protection. Never make the socket readable by all users, never share it across untrusted apps via a volume, and never treat it as a public API.

### 17.2. Privileged Ports

A rootless network stack may use a proxy/forwarder or alternative networking mechanism. Binding low ports on the host can be restricted depending on kernel sysctls, daemon networking, and appropriate privileges. Inspect the actual architecture rather than enabling `privileged` or changing host-wide sysctls when you only need to expose an app via a reverse proxy.

The application inside the container can listen on port 8080 while an ingress/load balancer handles 80/443. This is usually easier to secure and operate than forcing a rootless runtime to bind privileged host ports directly.

### 17.3. Resource Limits

A rootless engine may depend on **cgroup v2** and systemd delegation or an equivalent mechanism to enforce certain CPU/memory/PID limits. When delegation rights are missing, certain limits fail to take effect as expected even though the container creation command succeeds.

Verify actual limits (e.g., `cpu.max`, `memory.max`, `pids.max` in cgroup v2 when appropriately mounted and authorized) alongside runtime inspect and metrics. Do not assume that because the daemon is rootless, a container cannot overload resources.

## 18. Symptom-Based Diagnosis

| Symptom | Likely Cause | First Check | Preferred Fix |
|---|---|---|---|
| Rootless Docker fails to start | Missing subuid/subgid, helpers, kernel userns, runtime directory | Engine logs, `id`, `/etc/subuid`, `/etc/subgid` | Fix allocation and runtime per platform guide |
| Rootless container runs as UID 0 | Valid root mapping to host user's UID | `uid_map`, `gid_map` | Understand namespace correctly; do not treat as host root |
| UID 10001 cannot read bind mount | Mapped host UID is a subordinate ID distinct from file owner | `stat` on host, `ls -ln`/mapping in container | Appropriate ACL/group/volume idmap; never `chmod 777` |
| File created by container shows host owner 241072 | Mapping UID 10001 → 241072 | `stat -c '%u:%g'` and `uid_map` | Keep mapping consistent, avoid arbitrary range edits |
| `ls` displays owner 65534 | External ID is unmapped | `uid_map`/`gid_map` and host owner | Fix mapping/volume under governance |
| `newgidmap` fails | Missing subgid range, helper, or `setgroups` constraint | Helper error, `/proc/<pid>/setgroups` if applicable | Fix identity configuration; do not disable policy |
| NFS volume ownership error | NFS `root_squash`/ACL/ID mapping/driver | Storage config, actual UID/GIDs | Design backing storage permissions with storage team |
| Rootless container cannot bind host port 80 | Privileged ports/forwarder/sysctl | Network setup, port settings | Reverse proxy / high host port |
| CPU limit not applied | Cgroup delegation/controller unsupported | cgroup v2, runtime status, metrics | Configure delegation or compatible environment |
| SELinux error on mount | Disallowed label/context | AVC audit, runtime mount options | Apply right label/volume; do not disable SELinux |
| K8s Pod `runAsUser` does not remap host UID | Pod not using user namespaces | `hostUsers` support, `uid_map`, node runtime | Use cluster-supported userns feature without guessing |

### 18.1. Investigation Order for `Permission denied`

1. **Identify the operation:** open/read/write/chown/mkdir/exec or network bind?
2. **Read actual IDs:** `id` of the process inside the container, including UID/GID and supplementary groups.
3. **Read mappings:** `uid_map` and `gid_map` of the exact process/namespace.
4. **Read backing host objects:** owner/mode/ACL of the file and every parent directory; not only the final file.
5. **Read mount policy:** ro/rw, filesystem, idmapped mount, NFS, SELinux/AppArmor.
6. **Check capabilities/LSM:** `CapEff`, `NoNewPrivs`, policy denials if any.
7. **Choose minimal change:** appropriate group/ACL, right owner, different volume, or design adjustment.
8. **Verify:** test both allowed paths and actions that should be denied, then save evidence.

Never turn on `privileged`, disable SELinux, or recursively `chown` an entire volume just because the log says `Permission denied`.

## 19. Organizational Operational Lifecycle for Subordinate IDs

### 19.1. Initial Allocation

A standard workflow should include:

- Owner of the host/service account running the rootless engine.
- Environments and host pools permitted for rootless workloads.
- Non-overlapping UID/GID range allocations, searchable inventory, and management tooling.
- Supported volume/backup/snapshot, ACL, and filesystem policies.
- Assessed kernel/userns, runtime/helper configurations.
- Empirical tests using containers running as UID 0 and non-root IDs.

Record mappings alongside data owners; later, when migrating hosts or deleting accounts, teams know who owns files carrying numeric IDs on storage.

### 19.2. Changing ID Ranges

Changing subordinate ranges is not merely editing one line in `/etc/subuid`. Data on volumes or runtime caches may still carry owners from the old range. The workflow should:

1. Inventory containers/volumes and file owners under the old range.
2. Schedule workload downtime or migration aligned with SLOs.
3. Back up data and verify recovery mechanisms.
4. Update mappings using approved administrative tools.
5. **Selectively** migrate ownership, verifying data and ACLs while avoiding out-of-scope impact.
6. Restart the environment and verify new UID/GID mappings.
7. Confirm the app reads/writes properly and no files hold unusually broad permissions.
8. Update inventory, rollback notes, and audit records.

Never automatically run `chown -R` on shared directories or large filesystems in production. It can cause downtime, alter out-of-scope owners, affect snapshots, and create data-exposure risks.

### 19.3. Revoking When a User/Service Is Decommissioned

When retiring a rootless account:

- Identify running daemons, containers, sockets, and sessions.
- Revoke credentials and clean up runtime sockets/data per procedure.
- Determine which volumes and subordinate-owned data need retention or transfer.
- Only reclaim and reuse the range after addressing old data/ownership and required retention periods.
- Preserve prior mapping history for audit/forensic traceability.

Reusing a numeric range for another user while old data remains on disk can create unintended access paths.

## 20. Rootless Monitoring and Incident Response

### 20.1. Signals to Monitor

| Layer | Signal | Purpose |
|---|---|---|
| Host identity | Changes to `/etc/subuid`, `/etc/subgid`, user/group inventory | Detect unauthorized range changes |
| Runtime daemon/socket | Daemon start/stop, socket permissions, connection attempts | Track who can control the engine |
| Container process | UID/GID, userns inode, `uid_map`/`gid_map`, process tree | Correlate internal identity with host |
| File/volume | Ownership range shifts, permission/ACL changes, unexpected mounts | Detect permission tampering or volume drift |
| Security policy | Capabilities, seccomp/LSM denials, privileged flags | Track privilege reduction or relaxation |
| Resources | CPU/RAM/PIDs, disk fill, network connections | Curb resource abuse despite rootless |
| Supply chain | Image digest, provenance, registry pulls, CI records | Verify running artifacts |

### 20.2. When Container Compromise Is Suspected

1. Record timestamp, host user, container ID, user namespace inode, UID/GID maps, image digest, and mounts.
2. Collect logs, process/network telemetry, and file access evidence from independent sources where possible.
3. Check for bind mounts pointing to host user data or credentials.
4. Check whether the rootless engine socket was accessed or exposed.
5. Determine what data the mapped host UID/GID can access, rather than looking solely at `id -u` inside the container.
6. Isolate the workload/host per severity, preserve evidence, and revoke related credentials.
7. Redeploy images from trusted sources, adjusting mount permissions/ID mappings if required.
8. Consider rotating ranges or host users only with a plan for handling volume ownership and recovery.

**Never assume everything is safe simply because it is "rootless".** If a process read tokens owned by the host user, respond to those compromised tokens. If the kernel or runtime may be impacted, follow the appropriate host-compromise runbook.

## 21. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Rootless containers never have root inside." | They can have UID 0 in the namespace, mapped to an unprivileged user on the host. |
| "UID 0 in a container is host root." | False when user namespace remapping is active; check `uid_map`. |
| "`USER 10001` automatically enables user namespaces." | `USER` only picks the process UID; the runtime decides namespace/mapping. |
| "Having `/etc/subuid` automatically remaps containers." | Subordinate ranges are an allocation pool; the engine must actually create and apply the mapping. |
| "Subordinate UIDs are login users." | They are numeric IDs authorized for mapping, not automatically login accounts. |
| "Rootless cannot read the host home directory." | The user running the engine still has permissions on their own files, especially when bind-mounted. |
| "`chmod 777` is the right fix for all volume errors." | Overly broad permissions leak data and do not solve LSM, NFS, idmapping, or read-only mounts. |
| "Changing subuid range does not affect data." | Numeric file owners on volumes may belong to the old range and require migration. |
| "Rootless Docker is the same as Docker `userns-remap`." | Rootless daemon runs without root; a rootful daemon with `userns-remap` remains distinct. |
| "Pod `runAsNonRoot` means kubelet/container runtime is rootless." | These are separate layers; inspect Pod user namespaces and node daemons. |
| "Rootless prevents all container escapes." | Kernel remains shared; risks exist from runtime, LSM, networking, mounts, and images. |
| "All accounts can share one subuid range." | Overlapping ranges can break permission separation and confuse host ownership. |

## 22. Review Questions

**Question 1.** User `alice` has host UID 1000, mapping `0 1000 1` and `1 231072 65536`. Which host UID corresponds to container UID 10001?

**Answer:** `231072 + (10001 - 1) = 241072`.

**Question 2.** Why can container UID 0 read a host file owned by UID 1000 with mode `0600` when bind-mounted, even though the daemon is rootless?

**Answer:** Under the example mapping, container UID 0 corresponds to host UID 1000; read permission can come from that user's owner rights, not host root.

**Question 3.** A container uses `USER 10001` without a user namespace. Which UID does the host normally see for the process?

**Answer:** Usually numeric UID 10001 in the host user namespace, if the runtime does not remap. `USER` does not automatically translate to a subordinate UID.

**Question 4.** When reading `/proc/self/uid_map` of a nested user namespace, is the outside column necessarily the initial host UID?

**Answer:** No. It is the ID in the direct parent namespace; mappings must be composed across levels.

**Question 5.** Does a file showing owner 65534 inside a container prove the host owner is 65534?

**Answer:** No. It may be the overflow ID because the real owner falls outside the mapping; check host `stat` and the mapping.

**Question 6.** What is the proper first step when a non-root process cannot write to a bind mount?

**Answer:** Read the UID/GID map, host owner, mode/ACL, mount policy, and LSM; fix permissions/data within the right scope rather than jumping to `privileged` or `chmod 777`.

**Question 7.** Can a rootless Docker socket be left unprotected since the daemon does not run as root?

**Answer:** No. The socket allows controlling the runtime within the host user's scope and accessing data/credentials accessible to that user.

**Question 8.** Should a recently revoked subordinate UID range be reused immediately if files on a shared volume still carry those UIDs?

**Answer:** No, not before inventorying and handling ownership per procedure, because the new grantee could gain unintended access.

**Question 9.** Does Kubernetes `runAsUser: 10001` guarantee the Pod uses a user namespace or a rootless engine?

**Answer:** No. Inspect user namespace support, Pod spec/runtime, and actual mappings.

**Question 10.** Do rootless containers prevent all kernel bugs or DoS?

**Answer:** No. The kernel remains shared, requiring patching, capabilities, seccomp/LSM, cgroups, networking, mount controls, and monitoring.

## 23. Checklist Before Using Rootless in Real Environments

### Identity and Subordinate Ranges

- [ ] Identify the host account running the daemon and the scope of files accessible to that account.
- [ ] Verify user namespace support, helpers, `/etc/subuid`, and `/etc/subgid` are suitable.
- [ ] Allocate UID/GID ranges with inventory, owner, and overlap-prevention policy.
- [ ] Inspect `uid_map`/`gid_map` of **actual containers**, not merely configuration files.
- [ ] Record mapping rules to support audits and data migrations.

### Filesystem and Permissions

- [ ] Inventory all bind mounts, named volumes, PVCs, home directories, and device mounts.
- [ ] Check owner/mode/ACL/supplementary groups on the host and inside the container.
- [ ] Never mount secrets, the Docker socket, or entire home directories unless truly needed.
- [ ] Prefer read-only for mounts not needing writes; verify LSM/SELinux/AppArmor.
- [ ] Test NFS/CSI/idmapped mounts on the exact target filesystem.
- [ ] Never use `chmod 777` or bulk `chown -R` to mask mapping errors.

### Runtime and DevSecOps

- [ ] Distinguish rootless engine, rootful `userns-remap`, and non-root container processes.
- [ ] Run apps non-root, drop capabilities, and enable `no-new-privileges` where appropriate.
- [ ] Apply seccomp, LSM, CPU/RAM/PID limits, and appropriate egress controls.
- [ ] Protect the rootless socket, API identity, and runtime data directory.
- [ ] Use images from trusted sources, scan/SBOM, sign or verify provenance per policy, and pin digests.
- [ ] Monitor file ownership, UID/GID mapping changes, process execution, and network behavior.
- [ ] On Kubernetes, verify userns/`hostUsers` support separately from `runAsNonRoot`.

### Lifecycle and Response

- [ ] Maintain procedures for provisioning, changing ranges, migrating, and revoking subordinate IDs.
- [ ] Maintain volume backup/recovery, checking ownership after restore and across node moves.
- [ ] Maintain runbooks for `Permission denied`, overflow IDs, helper errors, and rootless socket exposure.
- [ ] During investigations, preserve host user, container ID, image digest, maps, namespace IDs, and mounts.
- [ ] Never treat rootless as complete proof that a workload or host is secure.

## 24. References

Official sources to cross-check against your exact kernel, runtime, and distribution:

1. [Linux man-pages — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespace mechanics, mappings, and capability scope.
2. [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): overview of namespace types and APIs.
3. [Linux man-pages — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): subordinate UID allocation format.
4. [Linux man-pages — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): subordinate GID allocation format.
5. [Linux man-pages — newuidmap(1)](https://man7.org/linux/man-pages/man1/newuidmap.1.html) and [newgidmap(1)](https://man7.org/linux/man-pages/man1/newgidmap.1.html): controlled mapping setup helpers.
6. [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): setup conditions, limitations, and verifying rootless Docker.
7. [Docker Docs — userns-remap](https://docs.docker.com/engine/security/userns-remap/): comparing container ID mapping when the daemon stays rootful.
8. [Podman Docs — podman-unshare](https://docs.podman.io/en/latest/markdown/podman-unshare.1.html): inspecting rootless user namespaces.
9. [Kubernetes Docs — User Namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): Pod user namespace support and environmental conditions.
10. [Kubernetes Docs — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsUser`, `runAsGroup`, `fsGroup`, and related limitations.

## 25. Summary

**Subordinate UID/GIDs are an allocated ID pool for rootless/user-namespace runtimes to map identities — not host root privileges and not automatic volume protection.** What governs access is the process's actual mapping, relationships across namespaces, and permissions on the backing filesystem.

Three things to always remember:

1. **UID 0 in a container can be just UID 1000 on the host.** Read `uid_map`/`gid_map` and distinguish identity spaces.
2. **Rootless does not magically alter filesystem permissions.** If a container mounts host data the engine user is permitted to read, that data remains accessible; conversely, a non-root UID mapped to a subordinate ID may be denied on files owned by host user 1000.
3. **Managing subordinate ranges is a lifecycle and data-security discipline.** Allocate non-overlapping ranges, track real owners, verify backups/migrations, and revoke carefully to prevent data loss or unauthorized access paths.

In DevSecOps container security, combine **user namespace mapping + non-root application + capabilities/LSM/seccomp + mount minimization + resource limits + image provenance + runtime monitoring**. Rootless is a critical layer for reducing privileges, yet only when identity, data, and investigative traceability are managed consistently from host to container.
