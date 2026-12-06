# Risks of Mounting the Docker Socket or Sensitive Host Paths

Bind mounts let a container access a file or directory located on the host. This mechanism is useful when an application needs to read configurations, write data, or use a Unix socket to communicate with an external service. However, mounting administrative paths such as the Docker socket, container runtime sockets, the host's root directory, directories holding credentials, or system filesystems can erase much of the isolation boundary a container provides.

In particular, access to the Docker socket of a rootful daemon is typically equivalent to very high administrative privileges on the host. A client can call the Docker API to create and control containers and instruct the daemon to mount host paths. Mounting the socket with a read-only option does not turn the API into a read-only interface: a process can still connect to the socket and send any request permitted by the daemon. Likewise, mounting a host directory in read-only mode can still expose sensitive data that the containerized application has no business knowing.

In the **Container Runtime Security and Privilege Reduction** chapter, learners explore how to limit privileges, control mounts, and shrink a workload's attack surface. This content belongs to the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, where learners practice building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle.

## 1. Bind Mounts Expand Container Access Scope

A container has its own filesystem built from image layers and writable layers. When bind-mounting a host path into a container, the runtime makes the host object appear at a location inside the container's filesystem.

Example of a read-only configuration:

~~~bash
docker run --rm \
  --mount type=bind,src=/srv/orders/config,dst=/etc/orders,readonly \
  example/orders-api:1.0
~~~

The application sees the contents of `/srv/orders/config` at `/etc/orders`. A read-only mount prevents write operations through that mount from a standard container, yet the process can still read any file permitted by Unix permissions and security policies. If the source directory contains tokens, private keys, or config files with passwords, that data can still be read and exfiltrated over another network channel.

Bind mounts can also open a write path onto the host if declared writable. When a container has write access to a host directory, the application can modify, create, or delete files within the bounds of the mount and filesystem permissions. Mounting a broad directory such as `/etc`, `/root`, or all of `/` can affect host configurations, credentials, and stability.

### 1.1. Scope of Access Granted by a Mount

Evaluating a mount requires answering four questions:

- **Source:** which path on the host is being exposed into the container?
- **Destination:** which processes inside the container can access that path?
- **Mode:** does the mount permit reading, writing, or special operations?
- **Contents:** what files, sockets, devices, submounts, or credentials reside inside the source?

The destination name inside the container does not reduce the sensitivity of the source. Mounting `/root/.ssh` to `/tmp/keys` still grants read access to the host's SSH keys if permissions allow.

### 1.2. Read-Only Does Not Mean Secret Confidentiality

Read-only protects the source's integrity against writes via that mount; it does not provide confidentiality. A compromised process can still read data and send its contents over the network if granted read permissions and network connectivity.

Conversely, a writable mount can let a compromised process alter configs or replace executables on the host. Therefore, you must restrict both the source scope and access mode; simply adding `readonly` is insufficient if the source contains data that should never be exposed to the workload.

## 2. What Is the Docker Socket?

Docker Engine typically exposes the Docker API over a Unix domain socket. On many rootful Linux installations, the common path is `/var/run/docker.sock`, often symlinked to `/run/docker.sock`. Clients such as the Docker CLI connect to this socket to send requests managing images, containers, networks, volumes, and other resources.

A socket is not an ordinary data file. It is the communication endpoint for a running administrative service. A process with permission to connect to the socket can invoke endpoints permitted by the daemon, within the daemon's privileges and authorization configuration.

Inspect the socket on the host:

~~~bash
stat -c '%A %U:%G %n' /var/run/docker.sock
~~~

On common rootful setups, the socket is typically owned by `root` and the `docker` group, with group permissions allowing connections. Exact configuration depends on the distribution and how Docker was installed.

### 2.1. Why Can Socket Access Equal Root?

A rootful Docker daemon normally holds host administrative privileges to create namespaces, mount filesystems, configure networking, and manage containers. Anyone authorized to send administrative requests to the daemon can instruct the daemon to perform actions under its own privileges.

A client granted Docker API access can:

- List, create, stop, and remove containers.
- Create or modify networks and volumes.
- Request new containers with elevated privileges or special configurations.
- Instruct the daemon to bind mount host paths into a container.
- Access host data or resources managed by the daemon.

Therefore, mounting the Docker socket into an untrusted application turns that application into a controller of the Docker daemon. If the daemon runs rootful, the risk extends to the entire host.

### 2.2. The docker Group Carries Very High Privileges

In standard rootful Docker setups, members of the `docker` group can connect to the daemon's socket. Because the daemon holds root privileges, membership in this group is generally treated as equivalent to root administrative privileges on the host from a security standpoint.

Do not add users or service accounts to the `docker` group merely to avoid typing `sudo`. Grant Docker daemon access the same way you grant host administrative access: with approval, clear justification, identity controls, and auditing.

### 2.3. The Docker Socket Inside Containers

Some monitoring tools, dashboards, automation tools, or CI runners mount the host socket to control Docker:

~~~yaml
services:
  automation:
    image: example/automation:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

The `automation` container can use the host daemon's Docker API. This is a powerful administrative capability, not merely read-only status access. If the application, a plugin, or a user of the application is compromised, an attacker can exploit the granted API access.

Use this pattern only when the functionality genuinely requires controlling the daemon and the workload is trusted at the level of a Docker host administrator. Do not mount the socket into ordinary web applications, apps handling user-supplied code, or containers running untrusted tasks.

## 3. Mounting the Socket Readonly Does Not Make the API Read-Only

A common misconception is adding the `:ro` suffix or `read_only` attribute to the Docker socket and assuming the container can only read information. A read-only mount applies to filesystem operations on the mount point. It is not an HTTP/API filter and does not inspect Docker API methods or endpoints.

Example:

~~~yaml
services:
  monitor:
    image: example/docker-monitor:1.0
    volumes:
      - type: bind
        source: /var/run/docker.sock
        target: /var/run/docker.sock
        read_only: true
~~~

The `read_only` attribute can stop the container from replacing or deleting the socket path through the mount. However, the process can still open a Unix socket connection and send requests to the daemon if socket permissions allow. It can invoke any API operation permitted by the daemon, including operations that mutate resources.

To restrict the API, you need a separate API control layer such as an authorization plugin or a proxy with an allowlist of permitted endpoints and methods. Even a path-filtering proxy must be evaluated carefully: endpoints that look read-only may return sensitive data, and permitted administrative endpoints may open paths to stronger operations.

### 3.1. Distinguishing Filesystem Permissions from Protocol Permissions

| Configuration | What It Controls | What It Does Not Guarantee |
|---|---|---|
| Read-only bind mount | Writing/deleting/altering the mount point via the filesystem mount | Does not restrict API requests over the Unix socket |
| Socket permissions | Who can connect to the socket per OS permissions | Does not restrict endpoints after connecting |
| API authorization | Which endpoints or operations a client can invoke | Does not replace protecting host paths and the daemon |
| Allowlisting API proxy | Forwards a selected set of requests | Not automatically safe if the allowlist is too broad or the proxy is compromised |

### 3.2. When Observing Docker Is Needed, Expose a Narrow Interface

If a service only needs to display container counts or metrics, consider:

- Using a dedicated exporter that collects only the needed metrics.
- Placing an API proxy with a minimal endpoint allowlist and testing every request.
- Collecting metrics from a host-level agent and forwarding them to a monitoring system.
- Using filtered logs, event streams, or telemetry instead of granting daemon control.
- Separating administrative components from user-facing applications.

A socket proxy does not automatically make the Docker API safe. Evaluate who can call the proxy, which endpoints are exposed, what information is returned, and whether permitted requests can lead to higher privileges.

## 4. Common Sensitive Host Paths

The Docker socket is not the only dangerous path. The following paths often hold high-sensitivity data or administrative interfaces:

| Host Path | Risk When Mounted into a Container |
|---|---|
| `/` | Can expose or allow modifying nearly the entire host filesystem depending on mount mode |
| `/etc` | System configurations, network info, service accounts, and certain credentials |
| `/root` | SSH keys, shell history, administrative configs, and root's private files |
| `/home` | User data, SSH keys, tokens, and personal files |
| `/var/run` or `/run` | Unix sockets, PID files, and service administrative interfaces |
| `/var/lib/docker` | Docker Engine metadata, layers, volumes, and internal data |
| `/run/containerd/containerd.sock` | containerd administrative API on containerd hosts |
| `/run/crio/crio.sock` | CRI-O administrative API on CRI-O hosts |
| `/proc` | Process and kernel info; contents depend on namespaces/mounts |
| `/sys` | Device/kernel/cgroup info and certain control interfaces |
| `/dev` | Device nodes that can allow hardware or kernel interface interaction |
| `/var/lib/kubelet` | Data and configs related to Kubernetes workloads on the node |
| Cloud/CI credential directories | Tokens, keys, or auth info that can grant access to external systems |

This list does not cover every environment. An application directory can also be sensitive if it holds production config files, signing keys, database backups, or tokens.

### 4.1. Mounting the Entire Root Filesystem

Mounting the host's root filesystem into a container creates a very broad access scope. If writable, processes can alter host files within mount and kernel permissions. If read-only, processes can still read accessible configurations, user data, keys, and credentials.

Do not bind mount the host root just so a container can read a few pieces of information. Identify the minimal file or directory required, create a narrow data interface, and mount it individually.

### 4.2. Mounting /proc and /sys

`/proc` and `/sys` are special filesystems exposing process, kernel, device, and cgroup information. Containers usually receive `proc`/`sys` mounts configured for their namespaces. Directly mounting the host's trees into a container can leak process info or kernel interfaces beyond what is needed.

Some files under `/sys` allow altering system state if permissions permit. Writing to them can affect the host or devices. Do not mount all of `/proc` or `/sys` from the host into a container just to read a single metric; prefer APIs or metric exporters.

### 4.3. Mounting /dev and Devices

Device nodes allow processes to interact with devices or drivers. Exposing a device may be required for GPUs, accelerators, or specific hardware, but should use runtime-supported device requests and minimal permissions. Do not mount all of `/dev` or run `privileged` just to make one device appear.

Device control requires coordinating device cgroups, Unix permissions, capabilities, and drivers. Even a single device exposed to a container can carry kernel or firmware attack surface.

## 5. Other Runtime Sockets Are Also Administrative Interfaces

Hosts may run containerd, CRI-O, or other runtimes. Their sockets expose APIs for managing containers, tasks, images, or sandboxes. Mounting these sockets into workloads can grant high-level runtime control.

Common socket examples:

- `/run/containerd/containerd.sock`
- `/var/run/containerd/containerd.sock`
- `/var/run/crio/crio.sock`
- Kubernetes CRI or runtime sockets depending on node configuration

Exact names and locations depend on the distribution and runtime config. Inventory all mounted Unix sockets, not just literal `docker.sock` strings.

### 5.1. Why Should Runtime Sockets Not Be Given to App Workloads?

An application workload normally only needs to serve requests or process data. It has no need to spawn container tasks, pull images, alter the runtime, or access metadata of other workloads. Granting a runtime socket inflates the application's privileges far beyond its business function.

If a controller must manage the runtime, isolate it into a dedicated administrative component, authenticate clients, restrict the API, and retain audit logs. Do not share administrative sockets with containers receiving untrusted inputs.

## 6. Risks by Mount Mode

### 6.1. Writable Bind Mounts

Writable bind mounts let containers write to host sources when filesystem permissions and security policies allow. Consequences can include:

- Altering host or other service configurations.
- Overwriting executables, scripts, or files later executed by the host.
- Deleting data or corrupting files.
- Inserting content into directories trusted by other systems.
- Writing new credentials or altering configs to maintain persistence.

Restrict writable mounts to the exact data directories the application must write to. Do not mount `/etc`, `/usr`, `/bin`, `/root`, or host root as writable for ordinary applications.

### 6.2. Read-Only Bind Mounts

Read-only mounts prevent writes through the mount when the container lacks special privileges to alter mounts. However, data can still be read; processes can copy contents out over the network or into logs. Source directories containing submounts must also have their recursive mount behavior and per-submount states checked.

On Linux, Docker's `bind-recursive=readonly` option requires kernel support for recursive read-only mounts, typically kernel 5.12 or newer. Actual behavior and support must be verified on the target runtime. Do not assume a read-only parent mount always makes every submount read-only across all kernels.

### 6.3. Mounting Single Files

Mounting a single config file can be narrower than mounting a whole directory. Still, if the file holds passwords or tokens, the application remains permitted to read the contents. Mounting a file read-only does not stop a process from exfiltrating secrets. Provision secrets per service, restrict read permissions, and rotate credentials.

### 6.4. Mount Propagation

Bind mounts can use propagation modes such as `private`, `rprivate`, `shared`, `rshared`, `slave`, or `rslave`. Propagation governs whether mount/unmount events propagate across mount namespaces. Using broad sharing modes can alter visible mounts between the host and containers.

Most applications do not need special mount propagation. Keep the runtime's suitable default; use `shared`/`slave` only with an explicit requirement such as a mount manager or storage plugin, after assessing propagation direction and mount privileges.

## 7. Relationship with Privileged, Capabilities, and Namespaces

Sensitive bind mounts become even riskier when combined with broad runtime privileges:

- `--privileged` grants significantly more privileges and devices than a standard container.
- `CAP_SYS_ADMIN` covers numerous kernel and mount admin operations with a very broad privilege surface.
- `--pid=host` shares the PID namespace with the host, widening process observation.
- `--network=host` shares the host network namespace in Linux host mode.
- User namespace remapping or rootless mode can reduce the impact of some root rights inside a container, but does not make exposing a rootful Docker socket safe.
- Mounting the Docker socket allows calling the daemon API; capabilities inside the container do not filter the daemon's API.

Do not use `--privileged` to resolve `permission denied` errors before understanding exactly which permission is missing. Prefer running as an unprivileged user, dropping unnecessary capabilities, and granting a specific device or mount if supported by the runtime.

### 7.1. Container Root Is Not Always Host Root

With user namespace remapping or rootless containers, UID 0 inside the container can map to an unprivileged UID on the host. This reduces certain impacts of gaining root inside the container.

However, if the container is given the socket of a rootful daemon, the client can still send requests to a daemon holding host privileges. The client process's user namespace does not turn the Docker API into a restricted API. Rootless Docker limits the daemon's scope to the user running it, yet anyone controlling that daemon can still access data and processes within that user's scope.

### 7.2. Docker Daemon Privileges and Multi-Tenancy

On a shared host, anyone with control over the Docker daemon can affect containers belonging to other groups. Do not treat project names, container users, or separate networks as tenant boundaries if they still share the same administrative daemon.

For untrusted workloads or tenants with differing trust levels, consider separate daemons, dedicated VMs, ephemeral runners, or specialized sandboxing platforms.

## 8. Principles for Designing Secure Mounts

A secure mount starts from the application's requirements:

1. Identify the exact files or directories the application genuinely needs.
2. Use a dedicated source; do not mount an entire parent directory unnecessarily.
3. Choose `readonly` if the application only reads.
4. Grant writable access only to data directories the application must write to.
5. Do not mount administrative sockets into workloads that do not need to control the runtime.
6. Check source contents for secrets, symlinks, or submounts.
7. Run the application with an unprivileged UID/GID and minimal read permissions.
8. Drop unneeded capabilities, enable `no-new-privileges`, and apply suitable seccomp/AppArmor/SELinux policies.
9. Set the root filesystem to `readonly` if supported by the application, then provision narrow `tmpfs`/volumes for required write locations.
10. Inspect actual mounts after container creation.

### 8.1. Narrow Config Mount Example

~~~bash
docker run -d \
  --name orders-api \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/orders/prod-config,dst=/etc/orders,readonly \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  example/orders-api:1.0
~~~

This example grants neither the Docker socket nor host root paths. The application only reads the selected config directory, has a read-only root filesystem, and uses `/tmp` as a private temp area. Ensure UID 10001 can read the files; if the application needs persistent writes, provide a named volume or dedicated bind mount for that exact data directory.

### 8.2. Mounting a Writable Data Directory

~~~bash
docker run -d \
  --name report-worker \
  --user 10001:10001 \
  --read-only \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --mount type=bind,src=/srv/reports/output,dst=/var/lib/reports \
  example/report-worker:1.0
~~~

In this example, only the output directory is granted write access. The operator must create the source directory, assign appropriate ownership or ACLs, and confirm the application does not write to other host paths.

## 9. Managing the Docker Socket Safely

Prefer not giving the host socket to containers at all. If there is a genuine administrative requirement, isolate that function into a trusted component and constrain its privileges.

### 9.1. Do Not Mount the Socket If Only Metrics Are Needed

If the goal is monitoring:

- Use an exporter publishing only required metrics.
- Collect metrics from a host agent or monitoring system.
- Do not let a public web UI hold the administrative socket.
- Restrict access to metrics endpoints and scrub sensitive data.

### 9.2. Use an Allowlisting API Proxy When the Socket Cannot Be Avoided

A proxy can permit only selected endpoints, such as a subset of status-listing requests. However, check:

- Allowed endpoints and HTTP methods.
- Whether request bodies can create resources or mutate state.
- Whether responses leak environment variables, commands, mount paths, or sensitive metadata.
- Whether a client can craft paths or parameters to bypass the proxy's allowlist.
- How broad the proxy's own access to the underlying socket is.
- Who can call the proxy, plus authentication and auditing.

Do not deploy a proxy with broad API access and rely solely on a "read-only" label in the service name. Test the allowlist with forbidden requests and verify the daemon never receives them.

### 9.3. Rootless Docker

Rootless Docker runs the daemon and containers under an unprivileged user, reducing blast radius if the daemon or a container is compromised compared to a rootful daemon. The rootless socket normally resides under the user's runtime directory, such as `/run/user/UID/docker.sock`.

Rootless does not eliminate all risks:

- The daemon still holds privileges within the scope of its owning user.
- Data in the user's home directory and user credentials remain exposed if accessible.
- Access to the rootless socket still allows controlling that daemon.
- Some network, storage, or device features may differ from rootful mode.

Use a dedicated user for the rootless daemon, minimize data stored in its home directory, and do not expose the socket to untrusted workloads.

### 9.4. Remote Docker API

Do not expose the Docker API over unencrypted or unauthenticated TCP. TCP port 2375 is commonly used for non-TLS APIs; if exposed to a network, clients can gain administrative daemon privileges without proper protection.

If remote daemon control is required, prefer Docker contexts over SSH or TLS APIs with securely managed client certificates. Restrict network reachability, authenticate identities, retain audit logs, and avoid sharing private keys across workloads.

## 10. Protecting Sensitive Host Paths

### 10.1. Do Not Mount a Broad Directory to Fetch One File

If an application needs only a CA certificate, mount that exact certificate file or a directory containing only chosen public CAs. Do not mount all of `/etc/ssl` or `/etc` if the application does not need everything inside.

If timezone info is needed, provide only the specific file or image mechanism. If DNS configuration is needed, use the runtime's resolver mechanisms rather than mounting all of `/etc`.

### 10.2. Credentials and Private Keys

Do not mount all of `/root/.ssh`, an operator's home directory, or cloud credential directories into containers. Provision exact secrets to the exact service using a secret manager, Compose secrets, or a narrow file mount with restricted read permissions.

Private keys require dedicated ownership, modes, and lifecycles. Do not permit containers to overwrite host keys; do not share a single administrative key across multiple workloads. Track where secrets are mounted and revoke credentials when no longer needed by the workload.

### 10.3. Runtime Data and Docker Storage

Do not mount `/var/lib/docker` or containerd's data directory into applications. These are internal runtime areas; direct modifications can corrupt metadata, layers, snapshots, or volumes. For backups or inspection, use runtime-supported tools and APIs.

### 10.4. Symlinks, Submounts, and Dynamically Computed Paths

A source path may contain symlinks or nested mount points. If a pipeline builds mount paths from external inputs, canonicalize and verify that the path falls inside an allowed directory before invoking Docker. Never concatenate paths from untrusted data and mount them straight onto the host.

Inspect:

~~~bash
realpath /srv/orders/config
findmnt -R /srv/orders/config
~~~

Verify the canonical path, owner, permissions, and any submounts. If you need to ensure an entire mount tree is read-only, check recursive readonly support on the target kernel/runtime.

## 11. Inventorying Mounts and Sockets in Containers

Check actual configuration with Docker inspect:

~~~bash
docker inspect -f '{{range .Mounts}}{{println .Type .Source "->" .Destination "RW=" .RW}}{{end}}' orders-api
~~~

This command prints mount type, host source, container destination, and the `RW` flag. Read every line to identify sockets or sensitive host paths.

View declared binds:

~~~bash
docker inspect -f '{{json .HostConfig.Binds}}' orders-api
~~~

View capabilities and `privileged`:

~~~bash
docker inspect -f 'privileged={{.HostConfig.Privileged}} capAdd={{json .HostConfig.CapAdd}} capDrop={{json .HostConfig.CapDrop}}' orders-api
~~~

View security options:

~~~bash
docker inspect -f '{{json .HostConfig.SecurityOpt}}' orders-api
~~~

Inside a Linux container, inspect the mount table:

~~~bash
cat /proc/self/mountinfo
~~~

Not every image has `findmnt` or shell utilities. You can collect metadata from the host via the Docker CLI without installing tools into images.

### 11.1. Finding Risky Mounts in Compose

When reviewing Compose files or deployment configs, watch for patterns requiring explanation:

~~~text
/var/run/docker.sock
/run/containerd/containerd.sock
/run/crio/crio.sock
/:/host
/etc:/host-etc
/root
/home
/var/lib/docker
/proc
/sys
/dev
privileged: true
network_mode: host
pid: host
~~~

This is a list of review signals, not an automatic verdict that every configuration is wrong. For example, an infrastructure agent might need a specific device or the host PID namespace; in that case, document the purpose, minimal privileges, and compensating isolation measures.

### 11.2. Identifying Who Has Socket Permissions

On a Linux host:

~~~bash
stat -c '%A %U:%G %n' /var/run/docker.sock
getent group docker
~~~

Check members of the `docker` group and any service accounts able to access the socket. If the socket is bind-mounted into a container, check UID/GID inside the container and actual access rights. Never change the socket mode to `0666` to fix permission denied.

## 12. Docker Compose: Configurations Requiring Review

An ordinary service should not mount the Docker socket:

~~~yaml
services:
  api:
    image: example/orders-api:1.0
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: bind
        source: ./config
        target: /etc/orders
        read_only: true
        bind:
          create_host_path: false
~~~

This example provides a narrow config mount, read-only root filesystem, and reduced privileges. Confirm the application can run as UID 10001, configs are readable, and required write directories are provisioned separately.

A configuration needing thorough review:

~~~yaml
services:
  controller:
    image: example/controller:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - /:/host
    privileged: true
~~~

This configuration simultaneously grants the Docker API, the host root filesystem, and `privileged` rights. Its impact goes far beyond a normal application and lets the `controller` component control the daemon and access broad host data. Do not deploy such a configuration without a threat model, dedicated isolation controls, and explicit administrative approval.

## 13. Mount Review Workflow

When encountering a bind mount or socket mount, walk through these steps:

1. Identify the service and function requiring the mount.
2. Verify the canonical source path on the host.
3. Inventory sensitive contents in the source, as well as symlinks/submounts.
4. Determine whether the service needs read, write, or only socket communication.
5. For sockets, identify which APIs the client can invoke and the target daemon's privileges.
6. Narrow sources and targets; remove unnecessary mounts.
7. Switch to `readonly` if only reading is needed, while still evaluating data exposure risks.
8. Use a secret manager or secret mount instead of mounting home/credential directories.
9. Check user, group, capabilities, `privileged`, namespaces, and security profiles.
10. Check mount propagation and recursive submounts if applicable.
11. Verify with `docker inspect` after deployment.
12. Document owner, purpose, expiration, and revocation procedure for the mount privilege.

## 14. Risk Scenarios and Mitigations

| Scenario | Impact | Mitigation |
|---|---|---|
| Web app mounts Docker socket | Web vulnerability becomes daemon control | Remove socket; use narrow API/metrics |
| CI runners share a rootful socket | Untrusted pipelines can affect host or other jobs | Ephemeral runners, dedicated daemons, or isolated builders |
| Mount `/root/.ssh` readonly | SSH secrets can be read and exfiltrated | Do not mount; provision dedicated keys via secret mechanism |
| Mount `/etc` writable | Host configuration can be altered | Do not mount; provide only needed config files as readonly |
| Mount `/var/lib/docker` | Exposes and risks corrupting internal runtime data | Use official APIs and backup tools |
| Mount host `/proc` or `/sys` | Leaks process/kernel info or exposes control interfaces | Use default namespaces and exporters |
| Broad `/dev` mount | Opens access to devices and drivers | Grant only specific devices with minimal rights |
| Overly broad socket proxy | Proxy becomes a path to control the daemon | Narrow allowlist, auth, auditing, and endpoint testing |
| Rootless with broad home mount | Data of user owning daemon remains exposed | Dedicated user, minimal home, and narrow mounts |

## 15. Misconfigurations and Signals to Investigate

| Signal | Question to Ask |
|---|---|
| Container has `/var/run/docker.sock` | Does the app truly need to control Docker? Who can send requests to it? |
| Socket mounted `:ro` | Is a read-only filesystem mount being confused with a read-only API? |
| Container runs `privileged` | Which function needs this? Can a specific device/capability replace it? |
| Mount `/:/host` | Why is the entire root filesystem needed? Can a narrower file or directory be given? |
| Mount `/root` or `/home` | Are credentials or personal data exposed? |
| Mount containerd/CRI socket | Does the workload have rights to create or manage other workloads? |
| Writable mount to `/etc` or `/usr` | Which host configs or executables can the container alter? |
| Docker TCP socket open on host | Are TLS, authentication, firewalls, and network restrictions in place? |
| Unexplained `docker` group members | Why does that account need privileges equivalent to daemon administration? |

## 16. Pre-Release Security Checklist

- Do not mount the Docker socket into ordinary application workloads.
- Every mounted runtime socket has a documented owner, purpose, and API scope.
- Do not treat `:ro` on the Docker socket as a read-only API filter.
- Do not expose the Docker API over unauthenticated or unencrypted TCP.
- Do not mount the root filesystem, home, credentials, or broad system directories without an approved requirement.
- Each bind mount exposes only the exact file/directory required.
- Use read-only mounts when the workload does not need writes; separately assess read/exposure risk.
- Restrict writable mounts to the exact data directory.
- Check symlinks, submounts, and mount propagation.
- Run containers as an unprivileged user whenever possible.
- Drop capabilities maximally; use `privileged` only with special justification.
- Enable `no-new-privileges` and appropriate security profiles.
- Consider rootless daemons or dedicated daemons for workloads needing runtime privileges.
- Manage the `docker` group and socket access like host administrative privileges.
- Confirm via `docker inspect` that actual mounts match the reviewed configuration.
- Maintain audit logs, privilege revocation workflows, and periodic reviews.

## 17. Concluding Principles

Mounting the Docker socket can grant a container control over the Docker daemon; with a rootful daemon, that privilege is typically equivalent to very high administrative rights on the host. Adding `readonly` on the mount point does not make the Docker API read-only. To restrict operations, you must use authorization or a tightly designed and tested API proxy, while preferring not to grant the socket at all if an application only needs metrics or status.

Mounting sensitive host paths also weakens isolation. Read-only mounts can still expose credentials and data; writable mounts can permit altering host configs or files. Provision only the minimal files/directories needed, manage secrets separately, inspect sockets, symlinks, and submounts, run containers with minimal user and capability privileges, and verify runtime configuration with `docker inspect`.

Project names, isolated networks, or container names do not replace Docker daemon privilege boundaries. For untrusted workloads, use isolated daemons/runners or dedicated VMs and avoid sharing host administrative interfaces.
