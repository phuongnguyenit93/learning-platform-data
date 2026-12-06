# User Namespaces and UID/GID Mapping Between Containers and the Host

A Linux user namespace creates a separate user and group identifier scope for processes. A process can see UID 0 and hold administrative privileges inside its user namespace while running under an unprivileged UID on the host. The UID/GID mapping mechanism connects identities inside the namespace to identities in the parent namespace, typically the host's initial user namespace.

This is an important isolation layer for containers. In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, and managing networking, storage, resources, security, and deployment lifecycles. User namespaces explain why root privileges inside a container do not necessarily mean root privileges on the host, and why file ownership on volumes can differ between the two environments.

## 1. What Problem Do User Namespaces Solve?

On Linux, every process has a UID and GID used in resource access permission checks. In the traditional model, UID 0 is root and carries special privileges across the system. If a container directly shares the same identifier space as the host, a process running as UID 0 inside the container could also be UID 0 on the host unless other mechanisms restrict its privileges.

A user namespace creates a separate identifier space. UIDs and GIDs inside the child namespace are mapped to UIDs/GIDs in the parent namespace. As a result, a container can run processes as UID 0 inside while the host sees those processes under a different UID, usually an unprivileged UID.

Conceptual example:

~~~text
Inside container (child user namespace)     On host (parent namespace)
UID 0  ---------------------------------->  UID 100000
UID 1  ---------------------------------->  UID 100001
UID 2  ---------------------------------->  UID 100002
...
~~~

The mapping in this example shows that UID 0 inside the container corresponds to UID 100000 on the host. The number 100000 is illustrative only; actual systems use ranges allocated or configured by an administrator.

User namespaces also scope Linux capabilities. A process can hold capabilities inside a child user namespace without holding the corresponding capabilities in the parent namespace. Consequently, administrative privileges in the child namespace are restricted to the resources and namespaces it manages; they do not automatically become host administrative privileges.

## 2. UIDs, GIDs, and the Three Columns in uid_map/gid_map

UID (User Identifier) identifies a user; GID (Group Identifier) identifies a group. The kernel uses these numeric values in many permission checks. User and group names shown by commands such as `id` are looked up from system name databases, whereas the kernel primarily processes numeric identifiers.

Each user namespace has two key files in procfs:

- **/proc/<pid>/uid_map** describes the process's UID mapping.
- **/proc/<pid>/gid_map** describes the process's GID mapping.

Each line in a map has three columns:

~~~text
ID_inside_namespace  ID_in_parent_namespace  range_length
~~~

Example:

~~~text
0 100000 65536
~~~

This line means:

- UID 0 inside the child namespace maps to UID 100000 in the parent namespace.
- UID 1 inside the child namespace maps to UID 100001.
- Continues sequentially up to UID 65535 inside, corresponding to UID 165535 outside.
- Length 65536 is the count of IDs in the range, not the ending UID.

The same rules apply to GIDs in `gid_map`. Each map can have multiple lines to map non-contiguous ranges. Ranges must not overlap according to kernel rules; an unmapped ID cannot be translated into a valid host ID through that map.

Values in the second column are expressed relative to the parent namespace of the namespace being examined. For a direct child namespace of the host, the parent namespace is normally the initial user namespace. For nested namespaces, this column refers to the immediate parent namespace, not necessarily the initial host namespace.

### 2.1. Reading the Current Process's Maps

You can view the mappings of the current shell with:

~~~bash
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
id
~~~

The `/proc/self` path points to the process running the read command. If the shell is inside a new user namespace, the map contents show how internal identities connect to the parent namespace. The `setgroups` file may show whether syscalls that alter supplementary groups are allowed or denied in that namespace.

When investigating a container, you can read the maps from a process inside the container or from the host via the corresponding PID. Keep in mind that procfs visibility and read permissions depend on mount namespaces, procfs, and the observer's privileges.

### 2.2. Unmapped IDs

A namespace does not necessarily map every possible UID/GID. If a process or file uses an ID missing from the map, the kernel cannot represent that ID as a corresponding ID in the observed namespace. Some tools display an overflow UID/GID value, typically 65534, though exact display behavior depends on configuration and context.

This can cause confusion when checking file ownership. A file can have a valid numeric UID on the host that has no mapping in the container namespace, so the owner name inside the container may appear as `nobody` or an overflow value. This does not necessarily mean the file is corrupted; the ID may simply fall outside the mapped range.

## 3. User Namespaces and Capabilities

Linux capabilities split traditional root administrative power into smaller privileges, such as managing networking, mounting filesystems, changing ownership, or managing processes. User namespaces scope several capabilities to the namespace rather than applying them system-wide.

A process can hold capabilities inside the user namespace it belongs to. Those capabilities can permit managing child namespaces or resources owned by that user namespace, depending on the operation type and kernel constraints. They do not inherently grant privileges over resources owned by the parent namespace.

For example, a process with UID 0 in a child user namespace may hold a full capability set inside that child namespace. However, that process still cannot arbitrarily modify host files owned by UID 0 or perform arbitrary host administrative operations. Operations requiring privileges in the initial user namespace must still pass permission checks in that scope.

User namespaces are one layer in a defense-in-depth model. They do not replace configuring seccomp, Linux capabilities, LSMs like AppArmor/SELinux, resource limits via cgroups, and mount management. A container with a user namespace still needs other security boundaries suited to its workload.

## 4. How Docker Maps UIDs/GIDs

Docker has two models commonly discussed when talking about user namespaces: user namespace remapping on a rootful daemon and Docker rootless mode. Both use identity mapping, yet where the daemon runs and the privilege scope differ.

### 4.1. User Namespace Remapping on a Rootful Daemon

In user namespace remapping mode, the Docker daemon still runs with root privileges on the host, while container processes are mapped to an unprivileged UID/GID range. Consequently, UID 0 inside the container no longer corresponds to UID 0 on the host.

Administrators can configure remapping in the daemon configuration file, for example:

~~~json
{
  "userns-remap": "default"
}
~~~

With the value `default`, Docker usually uses a dedicated remap account such as `dockremap` and the subordinate UID/GID ranges declared for that account. Exact configuration and how Docker prepares data directories depend on version and system setup.

The `/etc/subuid` and `/etc/subgid` files typically hold authorized ID ranges. A line has the format:

~~~text
account_name:starting_UID:count
~~~

Illustrative example:

~~~text
dockremap:231072:65536
~~~

This line grants a range of 65536 UIDs starting at 231072 to the `dockremap` account. `/etc/subgid` declares a similar GID range. Docker can use these ranges to build mappings for containers. Do not copy example values onto a host without verifying which ranges are already allocated and unused by other accounts.

In an illustrative map, a container can have UIDs 0..65535 mapped to host UIDs 231072..296607. UID 0 inside the container is therefore not UID 0 on the host.

When enabling remapping on a daemon with existing workloads, plan carefully for data and storage. Ownership of Docker directories, volumes, and bind mounts may need adjustment; some storage drivers or features have compatibility restrictions. Changing daemon settings also typically requires restarting the service and can affect running containers. Test, back up, and schedule maintenance before applying.

### 4.2. Docker Rootless Mode

In rootless mode, both the Docker daemon and containers run under an unprivileged user account. User namespaces allow the daemon and containers to use UID 0 inside the namespace without needing the daemon to run as host root.

A common mapping pattern in rootless mode is:

| ID Inside Container | ID on Host | Meaning |
|---|---:|---|
| UID 0 | UID of the user running Docker, e.g., 1000 | Internal root maps to the host user |
| UID 1..65536 | Subordinate UID range, e.g., 100000..165535 | Additional IDs map into the allocated range |
| GID 0 | GID of the user running Docker, e.g., 1000 | Internal root group maps to the host group |
| GID 1..65536 | Corresponding subordinate GID range | Additional groups map into the allocated range |

The values in the table are illustrative only. Actual ID counts and ranges depend on `/etc/subuid`, `/etc/subgid`, runtime configuration, and software versions. Some implementations may split the map into multiple segments.

Rootless mode helps limit the blast radius if the daemon or a container is compromised: the daemon's maximum privileges are bounded by the host account that launched it. Even so, a process controlling the daemon can still read or modify data accessible to that user, consume that user's resources, and affect other workloads running under the same daemon. Rootless does not eliminate the need to protect sockets, secrets, volumes, and data.

### 4.3. Comparing userns-remap and Rootless

| Aspect | User Namespace Remapping | Rootless Docker |
|---|---|---|
| Daemon privileges | Daemon still runs as root on the host | Daemon runs under an unprivileged user |
| Container mapping | Container UID/GIDs map to an unprivileged range | Container UID/GIDs map to the user and that user's subordinate range |
| Privilege reduction scope | Reduces privileges of container processes relative to the host | Reduces privileges of both daemon and containers |
| Administration | Daemon config and dedicated remap ranges | User config, subordinate IDs, and rootless services |
| Impact on resources | Requires reviewing ownership of Docker data root, volumes, and bind mounts | Daemon resources sit within the rootless user's scope; data permissions still require attention |

Both models can reduce risk, yet do not replace API access controls, workload isolation, kernel updates, and other security configurations. When selecting a model, review requirements for networking, storage, cgroups, privileged ports, and existing workloads.

## 5. How Does UID/GID Mapping Affect the Filesystem?

The kernel checks file permissions based on numeric UIDs/GIDs. When a container accesses a file on a bind mount or volume, ownership is interpreted through the process's user namespace. A file owned by UID 1000 on the host may appear under a different ID inside the container if the map specifies so; conversely, UID 0 inside the container may be seen by the host as a subordinate UID or the rootless user's UID.

This affects:

- **Files created from a container:** the host may display the owner as a subordinate UID instead of UID 0.
- **Bind mounts:** processes inside the container can access files only according to host permissions and how IDs are mapped; seeing UID 0 inside the container does not automatically bypass host permissions.
- **Volumes:** older data may carry ownership from a previous map; changing remapping can render existing data inaccessible to new containers.
- **Chown:** requests to change ownership to an unmapped UID/GID can fail or yield unexpected results.
- **ACLs and file capabilities:** this metadata is also affected by permissions and namespace scope; verify behavior on the specific filesystem and kernel.

Example: a container uses the map **0 231072 65536**. When a process inside creates a file as UID 0, the host sees the file owned by UID 231072. If an administrator inspects the file with **ls -ln**, this number is expected according to the map.

### 5.1. Bind Mount and Permission Example

Suppose the host directory `/srv/app-data` is owned by UID/GID 1000:1000 and mounted at `/data` inside the container. If the container's user namespace does not map UID/GID 1000 appropriately, the process may fail to write data even if it appears as root inside the container.

When encountering errors, inspect both sides:

~~~bash
# On host
stat -c '%u:%g %a %n' /srv/app-data

# Inside container
id
stat -c '%u:%g %a %n' /data
cat /proc/self/uid_map
cat /proc/self/gid_map
~~~

The results help identify numeric ownership, modes, and active mappings. Do not resolve errors by immediately granting world-writable permissions or recursively changing ownership. First determine which UID/GID the application actually runs as, the container's map, and the data-sharing policy.

### 5.2. Choosing an Application UID Inside a Container

An image can declare a non-root user via the `USER` instruction in a Dockerfile, or a specific user can be chosen when running the container. This reduces the privileges of the application process inside the container.

However, selecting a UID via `USER` or `--user` is different from enabling user namespaces. `USER` selects the process identity within the container environment; a user namespace determines how that identity maps to the parent namespace. The two mechanisms can be combined:

- User namespaces limit the container's identity and capability scope relative to the host.
- Non-root application UID/GID reduces process privileges inside the container.
- Filesystem, volume, and bind mount permissions must be configured so the application UID/GID can access the right data.

If an image runs the application as UID 10001, ensure application and data directories have suitable permissions for that UID. Do not assume UID 10001 inside the container is also UID 10001 on the host when remapping is active.

## 6. How to Create and Observe User Namespaces on Linux

On Linux systems supporting user namespaces and permitting the current user to create unprivileged namespaces, the `unshare` tool can demonstrate mapping the current user to root inside a new namespace:

~~~bash
unshare --user --map-root-user sh
~~~

Inside the new shell, run:

~~~bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
cat /proc/self/setgroups
~~~

The `--map-root-user` flag instructs the tool to map the current user to UID 0 inside the new user namespace. Exact GID results and `setgroups` status depend on how `util-linux` and the kernel configure the namespace. Always read the actual maps rather than inferring solely from the command line.

When exiting the namespace shell, you return to the original environment:

~~~bash
exit
~~~

If the command fails, the cause may be that the kernel or distribution disables unprivileged user namespaces, enforces namespace count limits, lacks tool features, or applies runtime security policies. In nested containers, the outer runtime may also disallow creating new user namespaces.

## 7. Mapping Workflow and Kernel Constraints

A process creating a new user namespace starts with incomplete maps. The process or a sufficiently privileged helper must write `uid_map` and `gid_map` before desired IDs can be fully used.

To set up maps, the kernel enforces constraints to prevent a process from arbitrarily claiming any UID/GID in the parent namespace:

- The process writing the map must meet capability requirements in the parent user namespace and process-relationship rules.
- For unprivileged users, helpers such as `newuidmap` and `newgidmap` can verify authorized ID ranges and write the map on the process's behalf.
- Subordinate UID/GID ranges are normally declared in `/etc/subuid` and `/etc/subgid`; each account should be granted non-overlapping ranges per system policy.
- Writing `gid_map` from an unprivileged process normally requires writing `deny` to `/proc/<pid>/setgroups` first. Once `deny` is written, processes in that user namespace cannot use the `setgroups()` syscall to alter supplementary groups.

Example of helpers that may be invoked by namespace creation tools:

~~~bash
newuidmap <pid> <inside-id> <outside-id> <count>
newgidmap <pid> <inside-id> <outside-id> <count>
~~~

This is general syntax to explain the helper's role; values must match an active process and granted ID ranges. Do not run commands with arbitrary PIDs or ranges. Container management tools typically configure maps and invoke helpers automatically when needed.

### 7.1. Subordinate UIDs/GIDs Are Not Login Accounts

Subordinate ID ranges are host IDs authorized for user namespace mapping. They do not need to correspond to named users/groups or login-capable accounts. Their purpose is to provide enough numeric identifiers so multiple users inside containers can be mapped without creating tens of thousands of host accounts.

Example:

~~~text
# /etc/subuid
alice:100000:65536

# /etc/subgid
alice:100000:65536
~~~

This example grants user `alice` one UID range and one GID range starting at 100000, each of length 65536. In real deployments, verify that ranges are uniquely allocated, helpers have appropriate permissions, and the runtime uses the intended account.

## 8. Common Error Scenarios

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| Cannot create user namespace | Kernel or system policy blocks unprivileged namespaces | Check kernel policy, namespace limits, and outer runtime |
| `newuidmap` or `newgidmap` fails | Missing helper, helper lacks required privileges, or range not allocated | Check helper installation and `/etc/subuid`, `/etc/subgid` |
| Cannot write `gid_map` | `setgroups` not handled or kernel conditions not met | Check `/proc/<pid>/setgroups` and process privileges |
| Container root cannot write bind mount | Host and container UID/GID do not match map or file permissions forbid it | Compare `stat`, `id`, `uid_map`, and `gid_map` |
| File shows owner 65534 or `nobody` | File ID has no mapping in the observed namespace | Check maps and numeric ownership on the host |
| After enabling remap, old volumes are inaccessible | Data ownership does not match the new map range | Review numeric owners, storage driver, and data migration plan |
| Rootless daemon fails to start | Missing subordinate IDs, user namespace config, cgroup, or runtime prerequisites | Check rootless service logs and user configuration |

Do not resolve mapping errors by running all containers with `--privileged` or disabling user namespaces. Those workarounds weaken the isolation boundary the system is designed to enforce. Investigate the root cause in maps, ownership, and kernel requirements first.

## 9. Practice: Inspecting a Container with a User Namespace

An exercise you can run on a test Linux host:

1. Record your host account's UID/GID using `id`.
2. Check your Docker context and determine whether the daemon runs rootful or rootless.
3. If configured, run a test container and read `uid_map` and `gid_map` from a process inside the container.
4. Create a test file in a mounted data directory; check its numeric owner from inside the container and on the host.
5. Match the owner against each line of the map to identify which container ID corresponds to which host ID.
6. Try running the application under a non-root UID and verify data directory access permissions.
7. Record results before altering remapping configurations or subordinate ID ranges.

Example inspection command inside a running container:

~~~bash
docker exec container-name sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map; stat -c "%u:%g %n" /data'
~~~

On the host, check the file created in the bind-mounted directory with `stat -c '%u:%g %n'`. Comparing both outputs shows how the host and container view the same object across two different identifier spaces. The `/data` path in the example must exist and be mounted into the container.

## 10. Design and Operational Principles

When deploying containers, treat UID/GID as part of the contract between image, runtime, host, and storage. Choose application UIDs intentionally, allocate subordinate IDs according to policy, enable user namespaces where appropriate, and verify volume ownership before deployment.

A sound configuration should satisfy the following:

- UID 0 inside the container maps to an unprivileged ID on the host when using remapping or rootless mode.
- Subordinate UID/GID ranges are centrally managed, non-overlapping, and granted only to accounts that need them.
- Application processes run under the minimum required UID/GID.
- Bind mounts and volumes have ownership, modes, and ACLs compatible with the active mapping.
- Backup, restore, and data migration workflows understand numeric IDs on the host.
- Capabilities, seccomp, AppArmor/SELinux, namespaces, and cgroups are configured as coordinated protection layers.
- Changes to user namespace remapping are tested beforehand with a plan for existing data.

User namespaces separate identities and capability scopes between containers and the host. UID/GID mapping explains why root inside a container can appear as a subordinate UID on the host, while helping diagnose ownership issues on bind mounts and volumes. By understanding maps, subordinate ID ranges, and kernel constraints, operators can deploy containers with least privilege and better protect the host.
