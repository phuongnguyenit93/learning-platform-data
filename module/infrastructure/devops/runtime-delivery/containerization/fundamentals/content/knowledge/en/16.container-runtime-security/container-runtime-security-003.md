# User Namespaces and Rootless Runtimes in the Privilege-Reduction Model

In the **Container Runtime Security and Privilege Reduction** chapter, this lesson explains how Linux user namespaces map UIDs/GIDs inside a container to different identities on the host, while distinguishing user namespace remapping from a rootless runtime. Both mechanisms reduce the privileges a container process holds on the host, but they shift privilege boundaries at different layers.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and distinguish containers from virtual machines. Learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. User namespaces and rootless runtimes add a privilege-reduction layer for containers, limiting the consequences when an application or process inside a container is exploited.

## 1. Why Reduce Container Privileges?

Linux containers share the kernel with the host. Processes inside a container are real Linux processes, isolated by namespaces and resource-limited by cgroups. A container is not a virtual machine with its own kernel.

In a traditional Docker setup, the daemon typically runs with root privileges on the host. A process inside a container can run with UID 0 inside the container. Even though namespaces, capabilities, seccomp, and other mechanisms limit privileges, letting container processes hold broad privileges increases the consequences if configurations are loosened or the runtime has a vulnerability.

Two mechanisms to distinguish:

- **User namespace remapping:** maps UIDs/GIDs inside the container to an unprivileged UID/GID range on the host. The Docker daemon may still run as root.
- **Rootless runtime:** the daemon and containers run under a regular user account, inside a user namespace. No root daemon is required to manage rootless containers.

Both mechanisms use user namespaces, but reduce privileges at different layers. Rootless mode typically includes user namespace mapping for workloads; Docker's `userns-remap` primarily maps container identities while the daemon remains a privileged process.

## 2. User Namespaces in Linux

A user namespace is a Linux namespace that provides an isolated scope for user identities and capabilities. A process can have UID 0 inside its user namespace, yet that UID is not necessarily UID 0 in the host's initial user namespace.

For example, a process may see:

```text
uid=0(root) gid=0(root)
```

inside the container, while the host maps that UID 0 to UID 231072 or another unprivileged UID. Therefore, the name `root` inside a container does not automatically mean the process is root on the host.

### 2.1. UID/GID Mapping

Linux represents UID mappings in `/proc/<pid>/uid_map` and GID mappings in `/proc/<pid>/gid_map`. Each line has three columns:

```text
inside_start outside_start length
```

- `inside_start`: starting UID/GID inside the process's user namespace.
- `outside_start`: corresponding UID/GID in the parent user namespace.
- `length`: number of consecutive IDs mapped.

For example, a container using `userns-remap` might have the mapping:

```text
         0     231072      65536
```

This means UID 0 inside the container maps to UID 231072 on the host; UID 1 maps to 231073, and so on across a range of 65536 IDs. GIDs have a similar mapping if corresponding subordinate GIDs are configured.

Actual mappings depend on the daemon configuration, account, and subordinate ID ranges. Do not use the example numbers to infer host UIDs on an arbitrary machine.

### 2.2. Capabilities Are Scoped to the Namespace

Linux capabilities split traditional root privileges into smaller permissions, such as `CAP_NET_BIND_SERVICE`, `CAP_CHOWN`, or `CAP_SYS_ADMIN`. A user namespace creates a scope within which a process can hold capabilities over resources belonging to that namespace.

A process holding `CAP_SYS_ADMIN` in a child user namespace does not thereby possess equivalent administrative privileges in the host's initial user namespace. Operations affecting host-wide resources still require appropriate privileges in the parent namespace and must pass other security checks.

User namespaces narrow the scope of privileges; they do not replace seccomp, Linux capabilities, LSMs like AppArmor/SELinux, or kernel protections.

## 3. Distinguishing Three Commonly Confused Concepts

### 3.1. Running Applications as a Non-Root User

A Dockerfile can set:

```dockerfile
FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
USER app
CMD ["./server"]
```

Or at runtime:

```bash
docker run --rm --user 10001:10001 example/api:1.0
```

`USER` and `--user` select the UID/GID of the process inside the container. They reduce the application's privileges at the process identity level. Without user namespace mapping, UID 0 inside the container can still correspond to UID 0 on the host for certain access paths and kernel operations, even if capabilities and other mechanisms impose restrictions.

### 3.2. Userns-remap

`userns-remap` maps the UIDs/GIDs of container processes to a subordinate ID range on the host. The Docker daemon still runs as root, but UID 0 inside the container is mapped to an unprivileged host UID.

### 3.3. Rootless Runtime

A rootless runtime runs the daemon under a non-root account. Both the daemon and containers reside in a user namespace created by that account. A process with UID 0 inside a container maps back to the rootless user's UID on the host, while other UIDs are typically mapped into a subordinate ID range.

| Mechanism | UID 0 in Container | Docker Daemon | Primary Privilege-Reduction Scope |
|---|---|---|---|
| `USER`/`--user` only | Process does not run as UID 0 inside; mapping depends on runtime config | Usually runs as root in traditional setups | Process identity inside the container |
| `userns-remap` | Maps to subordinate UID on the host | Can still run as root | Identity and capabilities within the container's user namespace |
| Rootless runtime | Maps to the rootless user's UID and subordinate IDs | Runs under an unprivileged account | Both daemon and workloads without requiring a root daemon |

These mechanisms can be combined. For example, a rootless runtime can still run applications under a non-root UID inside the container to further reduce process privileges.

## 4. Subordinate UID/GID Ranges

Linux uses subordinate UID/GID ranges to map multiple IDs inside a namespace to unprivileged IDs on the host. On many distributions, this information is stored in:

```text
/etc/subuid
/etc/subgid
```

Illustrative example:

```text
dockremap:231072:65536
alice:100000:65536
```

Each line has the format `account_name:start_ID:ID_count`. The `dockremap` line may be used for Docker's `userns-remap`; the `alice` line may grant subordinate IDs for user `alice`'s rootless runtime.

Do not share the same subordinate range across unrelated accounts or services if they require independent mapping boundaries. Administrators must allocate non-overlapping ranges and ensure `newuidmap`/`newgidmap` are installed and properly configured when required by the runtime.

### 4.1. Checking Subordinate Ranges

```bash
grep '^alice:' /etc/subuid
grep '^alice:' /etc/subgid
```

Replace `alice` with the actual rootless account. If no matching entry exists, rootless setup may fail to create multi-UID/GID mappings or report an error. Adding ranges typically requires host administrative privileges.

### 4.2. Checking a Process's Mapping

Inside a container:

```bash
id
cat /proc/self/uid_map
cat /proc/self/gid_map
```

On the host, you can find the container's PID and inspect the process's mapping:

```bash
docker inspect --format '{{.State.Pid}}' my-container
```

After retrieving the actual PID:

```bash
cat /proc/<PID>/uid_map
cat /proc/<PID>/gid_map
```

The `/proc/<PID>` path must be on the host running the corresponding Docker daemon. With Docker Desktop, Linux containers run inside a Linux VM; the VM's PIDs and procfs do not necessarily appear in the Windows/macOS host's procfs.

## 5. Enabling userns-remap in Docker Engine

`userns-remap` is suitable when an organization wants to keep a rootful Docker daemon while mapping container UIDs/GIDs to a subordinate ID range.

### 5.1. Daemon Configuration

On a Linux host, an administrator can configure `/etc/docker/daemon.json`:

```json
{
  "userns-remap": "default"
}
```

The value `default` instructs Docker to use the default remap account and matching subordinate ranges, usually the `dockremap` account. You can also specify a user/group that has been configured with subordinate IDs.

If `daemon.json` already contains other settings, merge the new property into the existing JSON rather than overwriting the entire file. After making changes, restart the Docker daemon according to host administration procedures.

### 5.2. Verifying After Enabling

```bash
docker info --format '{{json .SecurityOptions}}'
```

Inspect the output for information related to user namespace remapping. You can verify further using the container's `uid_map`/`gid_map`.

### 5.3. Impact on Data and Volumes

When `userns-remap` is enabled, UIDs/GIDs inside containers are mapped to subordinate IDs on the host. Consequently:

- Bind mounts may be inaccessible if host owner/mode/ACLs do not permit the mapped UID.
- Files created in volumes may show their owner as a subordinate UID on the host.
- Applications needing to write to host paths must be granted permissions matching the mapping.
- Existing Docker data may not be directly usable as before after changing the configuration; plan for backup, migration, and recreation.
- Some containers needing access to devices or special host paths may be incompatible.

Do not resolve permission errors by running `chmod 777` on entire directories. Identify the UID/GID mapping, owner, group, and required ACLs, then grant minimal permissions.

## 6. How Does a Rootless Runtime Work?

In rootless mode, the Docker daemon runs under a regular user account. The runtime creates a user namespace and other required namespaces to manage containers without needing the daemon to hold UID 0 in the host's initial user namespace.

An illustrative rootless mapping when the host account has UID 1000 and a subordinate range starting at 100000 might look like:

```text
         0       1000          1
         1     100000      65536
```

Interpretation:

- UID 0 inside the container maps to UID 1000 of the user running the rootless daemon.
- UIDs 1 through 65536 inside the container map into the subordinate range on the host.
- GIDs are mapped similarly if a subordinate GID range is configured.

This is a common example mapping, not a fixed value. Read the actual `uid_map` and `gid_map` in your deployment environment.

### 6.1. Common Components

A rootless Docker deployment may use:

- `dockerd-rootless.sh` to launch the daemon inside a user namespace.
- `newuidmap` and `newgidmap` to set up multi-range UID/GID mappings.
- `RootlessKit` to support certain namespace and networking functions.
- `slirp4netns` or `pasta` as the user-mode networking backend depending on configuration.
- `fuse-overlayfs` or a kernel-supported storage driver for image/container filesystems.
- A systemd user service to manage the daemon in the user session.

Not every system uses the exact same combination. The Docker Engine, kernel, distribution, and installation packages determine the available backends.

## 7. Setting Up Rootless Docker on Linux

Rootless mode requires appropriate prerequisites on the host. Before installation, check:

- The account running the daemon is non-root.
- The kernel allows unprivileged user namespaces.
- Subordinate UID/GID ranges exist in `/etc/subuid` and `/etc/subgid`.
- `newuidmap` and `newgidmap` utilities are present when required by the configuration.
- Docker Engine's rootless extras are installed.
- Suitable network and storage backends exist for the kernel/distribution.

### 7.1. Running the Setup Tool

In a Docker Engine environment with rootless extras installed, the user can run:

```bash
dockerd-rootless-setuptool.sh install
```

The setup tool checks prerequisites and creates the rootless daemon configuration for the current account. If subordinate ranges or helpers are missing, address them according to the messages and host administration policy.

### 7.2. Starting the User Service and Selecting the Context

On systems using a systemd user service:

```bash
systemctl --user start docker
docker context use rootless
```

If the daemon needs to keep running after the user logs out, an administrator can enable lingering for the account per system policy:

```bash
sudo loginctl enable-linger "$USER"
```

Not every distribution uses systemd or the same socket path. Use the endpoint information provided by the rootless setup tool. Docker CLI typically uses a separate context to connect to the rootless daemon; confirm the active context before running administrative commands.

### 7.3. Confirming You Are Using the Rootless Daemon

```bash
docker context ls
docker info
```

In `docker info`, verify that `Security Options` includes `rootless`. Check the active socket/context to avoid accidentally operating on a rootful daemon.

The rootless daemon typically places its socket under the user's runtime directory, such as `/run/user/<UID>/docker.sock`. The actual path depends on configuration and login environment.

## 8. Security Boundaries of a Rootless Runtime

Rootless mode reduces the privileges of both the daemon and containers relative to the host. If a container process is exploited, an attacker does not automatically gain host root privileges just because the process has UID 0 inside the container.

However, rootless does not mean containers are completely incapable of affecting the host. The daemon runs under a specific account and can access files, sockets, credentials, and resources permitted to that account. If a workload is compromised, an attacker can act within the privileges of the rootless account and any additional permissions granted.

For instance, if the user running rootless has read access to a home directory containing SSH keys or cloud credentials, a container with that directory mounted can read that data. A rootless daemon does not automatically prevent granting sensitive bind mounts.

Important principles:

- Do not mount home directories, the SSH agent, cloud credentials, or the Docker socket into containers unless required.
- Do not grant `--privileged` as a workaround for permission errors.
- Restrict capabilities and use `no-new-privileges` when appropriate.
- Keep seccomp, AppArmor/SELinux, and other kernel mechanisms enabled per policy.
- Run applications under an unprivileged UID/GID inside the container when possible.
- Protect the rootless Docker socket; access to the socket equates to controlling that user's containers.
- Keep the kernel, Docker Engine, and rootless helpers updated.

## 9. Network, Port, and Device Limitations

A rootless runtime cannot perform all network operations like a rootful daemon. Because the daemon lacks administrative privileges over the host's initial network namespace, rootless networking typically uses user-mode networking and port forwarding.

### 9.1. Port Publishing

You can publish container ports to the host:

```bash
docker run -d \
  --name web-rootless \
  -p 8080:80 \
  nginx:alpine
```

RootlessKit or the corresponding backend forwards connections from host port 8080 to port 80 inside the container. This differs from rootful Docker directly configuring a host bridge/NAT.

Privileged ports below 1024 are typically restricted for unprivileged users. If an application needs to expose port 80 or 443, you can use a rootful reverse proxy in front, publish a higher port, or configure the host according to policy to allow binding unprivileged ports. Do not assume a rootless daemon can bind every host port.

### 9.2. Network Drivers and Performance

Some network drivers or advanced features may be unsupported in rootless mode, or behave differently due to the user-mode networking layer. Overlay networking and features relying on kernel/host privileges must be checked against the version and platform. Network performance may differ from rootful mode due to the extra forwarding layer.

### 9.3. Devices and Kernel Features

Access to host devices, mounting special filesystems, manipulating kernel modules, or using capabilities requiring privileges in the initial user namespace are typically restricted. Rootless is not suitable for every workload requiring special devices or host administrative privileges.

## 10. Cgroups and Resource Limits in Rootless Mode

A rootless daemon can enforce CPU, memory, and PID limits when the kernel uses cgroup v2 and the cgroup management system supports proper delegation, typically via systemd. On some cgroup v1 configurations or hosts that do not delegate controllers to user sessions, certain resource limits may be unsupported or unenforced.

Checking:

```bash
docker info --format 'CgroupVersion={{.CgroupVersion}} CgroupDriver={{.CgroupDriver}}'
```

Then verify the container's configuration:

```bash
docker run -d --name limited-app --memory=256m --cpus=1.0 alpine:3.21 sleep infinity
docker inspect limited-app --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}'
```

Values in `docker inspect` show the configuration Docker received; inspect cgroup files or runtime metrics to confirm the kernel actually enforces them. Do not conclude resource isolation is working simply because `docker run` returned no error.

## 11. Storage, Volumes, and File Access Permissions

User namespace mapping affects file permissions on the host. When a container writes to a bind mount, internal UIDs/GIDs can be mapped to subordinate UIDs/GIDs or the rootless user's UID on the host.

For example, a container writing a file as internal UID 0 may create a file on the host owned by UID 1000 (the rootless owner) or a subordinate UID depending on the mapping. Other host users may not be able to read the file if DAC permissions do not allow it.

Items to verify:

- UID/GID inside the container via `id`.
- UID/GID mappings via `uid_map` and `gid_map`.
- Owner and mode of the host directory via `stat` or `ls -ln`.
- The user the application runs as inside the container.
- The storage driver and how Docker Desktop shares files if running on Windows/macOS.

Do not use `chmod 777` to solve every issue. It is better to design host directories with appropriate groups/ACLs, choose a stable application UID/GID, and mount only the exact paths required.

Named volumes in rootless mode typically reside under a data area managed by the rootless user. Do not directly edit Docker's internal directories without an explicit procedure; use volume backup/restore and the Docker CLI to manage data.

## 12. Comparing userns-remap and Rootless Runtime

| Criterion | userns-remap | Rootless Runtime |
|---|---|---|
| Docker daemon | Rootful, typically runs under host UID 0 | Runs under a regular user account |
| UID 0 in container | Maps into a subordinate UID range | Maps to the rootless user's UID; other IDs use subordinate ranges |
| Daemon privilege reduction | No | Yes |
| Container process privilege reduction | Yes, via user namespace mapping | Yes, via user namespace mapping |
| Setup | Daemon configuration and subordinate ranges | Requires rootless setup, helpers, and user service/context |
| Bind mounts | Must account for UID/GID remapping | Must account for rootless account permissions and mapping |
| Network | Can use the standard rootful network stack | Typically uses user-mode networking/port forwarding |
| Cgroups | Rootful daemon can manage host controllers | Resource limits depend on cgroup delegation, typically needing cgroup v2/systemd |
| Device/host integration | Broader support possible, requires secure configuration | Some privileged operations are restricted |
| Suitable use case | Wanting to reduce container privileges in a rootful daemon environment | Wanting neither daemon nor workloads to require host root privileges |

Neither option eliminates the need for other security configurations. Evaluate networking, storage, device, resource control, and host administration model requirements.

## 13. Combining Rootless with Application Privilege Reduction

A rootless daemon reduces runtime privileges on the host; applications should still run under a dedicated UID/GID inside the container.

Example Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 app.jar /app/app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Running the image using the rootless Docker context:

```bash
docker context use rootless
docker run -d \
  --name orders-api \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  -p 8080:8080 \
  example/orders-api:1.0
```

This example combines multiple privilege-reduction layers: a rootless daemon, process UID 10001, read-only root filesystem, `tmpfs` for `/tmp`, dropped capabilities, and preventing privilege escalation via setuid executables. Options must be tested with the application because some runtimes or libraries may need to write to other directories or require specific capabilities.

## 14. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Rootless setup reports missing subordinate IDs | Missing or invalid ranges in `/etc/subuid`, `/etc/subgid` | Request non-overlapping ranges from an admin; check `newuidmap`/`newgidmap` |
| `newuidmap` or `newgidmap` fails | Missing helpers, improper permissions/setuid, or mapping exceeds granted range | Check helper packages and distribution subordinate range configuration |
| Docker CLI connects to the wrong daemon | Using the rootful context instead of rootless | Check `docker context ls` and select the rootless context |
| Cannot bind port 80/443 | Rootless user lacks privilege to bind privileged ports | Use a higher port/reverse proxy or configure host per policy |
| Container cannot access bind mount | UID/GID mapping mismatches host owner/mode/ACLs | Read `uid_map`, `gid_map`, check `stat`, and grant minimal permissions |
| `--memory` or `--cpus` not applied | Cgroup v1 or missing cgroup delegation | Check cgroup version/driver, systemd user delegation, and cgroup files |
| Slow networking or unsupported driver | Rootless user-mode networking limitations | Check RootlessKit/slirp4netns/pasta backend and driver requirements |
| Cannot access host device | Lacks privilege in initial user namespace or unsupported device | Re-evaluate requirement; use appropriate runtime/host integration with restricted permissions |
| Files in volume have large UID owner on host | Subordinate UID/GID mapping | Cross-reference `uid_map`/`gid_map`; do not arbitrarily `chown` entire volume data |
| Rootless container still reads sensitive user files | Rootless account can read files or mount granted too broadly | Narrow bind mounts, protect credentials, and run daemon under a dedicated account |

## 15. Lab: Observing UID Mapping

Perform on a Linux lab configured with rootless Docker. Do not modify subordinate ranges on production hosts without a plan and administrative privileges.

### 15.1. Confirm Context and Daemon

```bash
docker context ls
docker info
```

Select the `rootless` context and confirm `Security Options` indicates rootless.

### 15.2. Run a Container to Inspect UID/GID

```bash
docker run --rm alpine:3.21 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Record the UID/GID inside the container and the three columns of each mapping. Compare with the rootless user's UID and subordinate ranges allocated on the host.

### 15.3. Compare Root Process and Unprivileged Process

Run the default container:

```bash
docker run --rm alpine:3.21 id
```

Run the container with an unprivileged UID:

```bash
docker run --rm --user 10001:10001 alpine:3.21 id
```

Both commands show different internal UIDs. Even though UID 0 in the first command maps to an unprivileged UID on the host in rootless mode, running the application as UID 10001 still reduces application privileges inside the container.

### 15.4. Observe Bind Mount Permissions

Create a lab directory owned by the current account, mount it into a container, and try writing:

```bash
mkdir -p "$HOME/rootless-lab"
docker run --rm \
  --mount type=bind,src="$HOME/rootless-lab",dst=/data \
  alpine:3.21 sh -c 'id; touch /data/from-container.txt'
ls -ln "$HOME/rootless-lab"
```

Observe the numeric owner of the file on the host and compare it against the UID mapping. The result depends on the rootless mapping and the process UID inside the container.

### 15.5. Clean Up

```bash
rm -rf "$HOME/rootless-lab"
```

Delete only the lab directory you created. Do not delete the rootless Docker data directory or subordinate ID ranges when cleaning up the exercise.

## 16. Secure Deployment Principles

- Distinguish process user, `userns-remap`, and rootless daemon; each mechanism reduces privileges at a different layer.
- Use dedicated, non-overlapping subordinate UID/GID ranges across accounts or runtimes.
- Inspect `uid_map` and `gid_map` rather than guessing host identity from the `root` name inside a container.
- Consider rootless mode for workloads that do not require host administrative privileges.
- Keep Docker socket access minimal; the socket grants control over the corresponding daemon.
- Mount only required host directories and control owner, group, and ACLs.
- Do not grant `--privileged` or host devices without a clear requirement and security review.
- Use minimal capabilities, seccomp, AppArmor/SELinux, and `no-new-privileges` as needed.
- Verify networking, ports, storage driver, and cgroup delegation before choosing rootless for production.
- Monitor resource limits from actual cgroups rather than relying solely on CLI configuration.
- Keep the kernel, Docker Engine, RootlessKit, and related helpers updated.

## 17. Conclusion

User namespaces allow UIDs/GIDs inside a container to map to different identities on the host. `userns-remap` reduces container process privileges using subordinate IDs while the Docker daemon can still run as root. Rootless runtimes put both the daemon and containers into a model that does not require a root daemon, typically relying on user namespaces, subordinate ID ranges, and helpers for networking/storage.

Rootless does not eliminate all risks: the daemon still holds the privileges of the account owning it, bind mounts can expose that account's data, and certain network, device, or cgroup features depend on the kernel/host. Combining user namespaces with unprivileged process UIDs, minimal capabilities, seccomp/LSMs, controlled mounts, and cgroup verification helps shrink the blast radius when a container is compromised.
