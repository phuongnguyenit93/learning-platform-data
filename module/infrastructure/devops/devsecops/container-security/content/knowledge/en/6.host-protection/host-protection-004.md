# Docker Group Membership and Socket Access Permissions

The Docker CLI is a client that sends requests to Docker Engine; the **Docker daemon** is the service that actually manages containers, images, networks, volumes, and many host resources. On Linux, a common setup uses the Unix domain socket `/var/run/docker.sock` for CLI-to-daemon communication. Users may be granted socket access via owner, group, mode, or ACLs. When the daemon runs as root, Docker API access typically permits operations with very broad impact on the host. Therefore, **membership in the `docker` group must be treated as a high-privilege administrative identity**, not a routine convenience group.

This lesson belongs to the **Host Protection** chapter of **DEVSECOPS_CONTAINER_SECURITY**. The module develops container security thinking across build, distribution, and workload execution: image design, vulnerability scanning, SBOMs, registry protection, Linux privilege minimization, secrets management, Pod/Kubernetes policies, runtime monitoring, and incident response. Here the focus is understanding the relationship among **Unix groups, socket permissions, the Docker API, and host privileges**, spotting risks in CI/CD and Kubernetes, and choosing least-privilege architectures.

> Hands-on scope: prioritize reading metadata, configurations, and audit records in authorized environments. Do not attempt test connections to prove daemon control, launch privileged containers, mount the host filesystem, or alter socket permissions on production systems. Examples use common Linux paths; socket paths and authentication mechanisms vary across distros, rootless Docker, Docker Desktop, and remote endpoints.

## Learning Objectives

After this lesson, learners can:

1. Distinguish the Docker CLI, Docker Engine API, daemon, and Unix domain socket; explain how filesystem permissions govern connection ability.
2. Read the owner, numeric GID, mode, and ACLs of `docker.sock`; analyze primary/supplementary groups and when processes acquire group memberships.
3. Explain why access to a rootful Docker daemon generally equates to very high host administrative privilege, and contrast that with rootless Docker and user namespace remapping.
4. Identify socket privileges granted indirectly via bind mounts, `--group-add`, CI runners, Pod `hostPath`, or remote Docker APIs.
5. Evaluate the limits of `readOnly` mounts, socket proxies, TLS/mTLS, and Docker authorization plugins.
6. Design alternatives replacing the Docker socket with narrow APIs, isolated builders, or dedicated agents; build inspection, monitoring, and incident response checklists.

## 1. Docker CLI, Daemon, API, and Socket Are Distinct Components

### 1.1. Role of Each Component

| Component | Function | Security Boundary |
| --- | --- | --- |
| **Docker CLI** (`docker`) | Reads user commands and sends requests to the selected Docker endpoint | The CLI caller needs access to the endpoint; the CLI does not restrict daemon privileges |
| **Docker Engine API** | HTTP API managing containers, images, volumes, networks, exec, events, etc. | Requests are processed by the daemon and any authorization mechanism |
| **Docker daemon** (`dockerd`) | Service managing runtime state and requests; typically high-privilege in rootful setups | Daemon privileges can impact host resources |
| **Unix domain socket** | Local IPC channel, commonly `/var/run/docker.sock` or `/run/docker.sock` | Socket access can grant the ability to submit API requests |
| **Container runtime** | Creates/runs containers per daemon configuration | Runtime/CRI and nodes are infrastructure assets requiring protection |
| **Docker context / endpoint** | Selects local or remote daemon via socket, SSH, or TCP/TLS | CLI commands may control a completely different host than the local terminal |

Typical flow diagram:

~~~mermaid
flowchart LR
    USER["User / CI process"]
    CLI["Docker CLI"]
    SOCK["Unix socket /var/run/docker.sock"]
    API["Docker Engine API"]
    D["dockerd (rootful daemon)"]
    R["Runtime / containerd"]
    HOST["Host resources: mounts, devices, network, processes"]
    USER --> CLI
    CLI --> SOCK
    SOCK --> API
    API --> D
    D --> R
    D --> HOST
~~~

The CLI is just a client; privileges are not determined solely by which subcommand a user types. If the CLI can send management requests to a rootful daemon, the daemon executes them within **the daemon's own privilege scope**. This explains why a non-root process can still cause massive impact if granted control over the daemon.

### 1.2. Unix Domain Sockets Differ from TCP Ports

A Unix domain socket is typically a filesystem pathname observable with `ls -l`/`stat`. Clients connect to the socket rather than opening a TCP port. On Linux, connecting to a pathname socket depends on permissions on the socket itself, traverse permissions on parent directories, ACLs/LSMs, and other system controls.

The Docker daemon can also be accessed via remote endpoints, for example:

- Local Unix socket: `unix:///var/run/docker.sock`.
- SSH context: CLI connects over SSH to a server and uses the daemon there.
- TCP/TLS endpoint: client connects over the network to a configured API.

**Never assume** `docker` commands always target the local daemon. Docker contexts, `DOCKER_HOST`, and client configs can point elsewhere. Someone outside the local `docker` group may still hold remote daemon admin access via SSH or TLS certificates; conversely, a local group member may be targeting a remote context.

## 2. The `docker` Group and Unix Socket Permissions

### 2.1. Socket Owner, Group, and Mode

On some rootful Docker Engine Linux setups, the socket appears as:

~~~text
srw-rw---- 1 root docker 0 ... /var/run/docker.sock
~~~

Explanation:

- Leading `s` denotes a Unix socket.
- Owner is the numeric UID resolved as `root` in this example.
- Group is the GID resolved as `docker`.
- Mode `660` (read/write for owner and group, none for others) is a common default.

This is an **example**, not a guarantee that every system uses this exact owner/group/mode. Docker may run rootless, via different packaging, socket activation, or with permissions customized by systemd/operators. Always inspect live metadata.

For pathname sockets on Linux, connecting to a stream socket normally requires write permission on the socket; reaching the pathname also requires traverse (`x`) permission on parent directories. ACLs, SELinux/AppArmor, and other auth layers may impose further restrictions. File mode bits alone do not capture every authorization layer.

### 2.2. Why Does `docker` Group Membership Carry High Privilege?

In a standard rootful deployment:

1. The daemon runs as root or with very broad host privileges.
2. Members of the `docker` group are permitted by owner/group/mode to connect to the socket.
3. Connecting allows sending requests to the Docker Engine API.
4. The API provides operations to manage containers and daemon-controlled resources.
5. Because the daemon holds high privileges, a client can request actions impacting host filesystems, processes, networks, or workloads within whatever API and policy allow.

Consequently, **rootful Docker daemon access is generally considered equivalent to host root/administrator privilege in risk terms**. Do not grant `docker` group membership to developers, CI jobs, or apps merely because they need to run a simple Docker command.

This does not mean `docker ps` modifies the host directly. The security point is that an API-authorized principal has access to a broad set of management operations; relying on intent ("I only run read commands") provides no enforced boundary.

### 2.3. The `docker` Group Is Not a Read-Only API Role

The `docker` group normally participates only in deciding who can open a connection to the socket. It creates no differentiation by endpoint or HTTP method. Once connected, the daemon API handles any request permitted by the daemon and any authorization layer.

Thus:

- `docker ps` is a read request; it does not prove the group is read-only.
- `docker inspect` can expose environment variables, mount paths, configurations, and sensitive container details.
- `docker logs` can contain tokens, personal data, or operational secrets if applications log improperly.
- Mutating requests can create, alter, or delete resources with daemon privileges.

An **API proxy or authorization plugin** can filter requests if configured properly, but group permissions alone have no "read-only Docker group" feature.

### 2.4. Adding a User to the Group Is an Administrative Privilege Grant

On Linux, adding a user to a group alters system privilege identities. That is a sensitive change and is not required in this lesson's labs. When reviewing requests, treat "add user to the `docker` group so they don't need `sudo`" as a **request for daemon administrative privileges**, requiring an owner, approval, and clear business justification.

`sudo docker ...` does not reduce risk either if the CLI still drives a rootful daemon. Anyone permitted to run Docker via `sudo` generally gains a high-privilege control path over the daemon. Evaluate such `sudo` rights like host root administration, not merely running a single harmless binary.

## 3. Numeric GIDs, Supplementary Groups, and When Membership Takes Effect

### 3.1. The Kernel Checks Numeric IDs, Not Group Names

Linux checks permissions using numeric UIDs/GIDs and related credentials. The group name `docker` is a human-readable label in `/etc/group` or directory services. Example:

| Location | Group Name | Numeric GID |
| --- | --- | ---: |
| Host | `docker` | 998 |
| Container image | `docker` | 999 |
| Container process | Supplementary group | 998 |

If the host socket has GID 998, defining a group named `docker` with GID 999 inside the image grants no matching access. Conversely, a process carrying numeric GID 998 can pass group DAC checks for that socket if mode/ACLs allow, even if the container has no group named `docker`.

### 3.2. Primary Group and Supplementary Groups

A process has a primary GID and a list of supplementary GIDs. Running `id` in a container might output:

~~~text
uid=10001(app) gid=10001(app) groups=10001(app),998(docker),2000(reports)
~~~

If `docker.sock` belongs to GID 998 and group mode allows write/connect, GID 998 can satisfy socket access checks. Still verify:

- The socket is actually mounted or visible in the process's namespace.
- Parent directory traverse permissions and ACLs.
- User namespace mappings and how the runtime passes group credentials.
- LSM policies and other controls.
- Whether the daemon is rootful or rootless, and which endpoint is targeted.

### 3.3. Membership Changes Do Not Update Already-Running Processes

A process's group list is normally initialized at process/session creation. When an administrator changes membership in the group/directory database, already-running processes **do not automatically gain or lose supplementary GIDs immediately**. Manage session/service/container lifecycles appropriately and verify live process credentials.

Likewise, removing a user from a group does not necessarily terminate an already-open socket connection. Pathname permissions and live process/connection states are evaluated at different points; revocation requires identifying active sessions, processes, and connections and terminating them safely.

### 3.4. A `docker` Group Inside a Container Grants No Automatic Host Access

Putting the name `docker` in an image's `/etc/group` grants no access to the host socket by itself. A mounted socket or configured endpoint plus matching numeric GID/ACLs is required. Conversely, mounting the host socket into a container alongside a matching supplementary GID can grant daemon control even for a non-root process.

**Review rule:** check the numeric GID of the host socket and the numeric supplementary groups of the process; never compare group names in a Dockerfile alone.

## 4. Mounting the Docker Socket into a Container: Opening the Host Boundary

### 4.1. Socket Bind Mounts

Some containers or CI jobs mount the host socket to the same path inside the container, creating an external communication channel to the daemon. The snippet below is strictly for **review recognition**, not a permission grant guide:

~~~yaml
volumes:
  - name: docker-socket
    hostPath:
      path: /var/run/docker.sock
      type: Socket
containers:
  - name: app
    volumeMounts:
      - name: docker-socket
        mountPath: /var/run/docker.sock
        readOnly: true
~~~

If the socket exists on the node and the process has permission to connect, the container can send requests to the daemon. Impact depends on daemon mode and authorization. On Kubernetes using `containerd`/`CRI-O`, the Docker socket may not exist; other CRI/runtime sockets are equally sensitive administrative interfaces requiring protection.

### 4.2. `readOnly: true` Does Not Make the Docker API Read-Only

This is a common misconception: `readOnly: true` on a `volumeMount` governs filesystem writes through that mount, **not the HTTP API operations accepted by the daemon**. A client can still connect to the Unix socket and transmit state-changing requests over the protocol if connection is permitted.

To enforce narrow API rights, use an authorization/proxy layer verified across endpoints, methods, and API variants—or remove the socket altogether if unnecessary. Never accept a read-only bind mount as proof a container can only list containers.

### 4.3. A Docker Socket Is Not a Configuration File

Configuration files are opened to read static values; a Unix socket is a **two-way IPC channel to a live service**. When exposed, a process can send any protocol request the daemon accepts. Therefore:

- Never bake sockets into images via `COPY`; sockets are runtime resources.
- Never mount sockets into web apps or workers that do not need daemon management.
- Never add the socket's group GID just to work around unrelated file permission errors.
- Never rely on `:ro` as an API authorization control.
- Never let CI run untrusted code in environments holding rootful daemon access.

### 4.4. Other Runtime Sockets Are Also Sensitive

On modern Kubernetes, the runtime may be `containerd` or `CRI-O`. CRI, `containerd`, or node management sockets can permit container/runtime operations depending on configuration. Absence of a Docker socket **does not mean** the node lacks sensitive runtime interfaces.

Do not mount paths like `/run/containerd/containerd.sock` or kubelet sockets into regular workloads. Actual privileges depend on daemon, API, socket ACLs, and node configuration; protect them as infrastructure administrative interfaces.

## 5. Comparing Rootful, Rootless, and User Namespace Remapping

Not every Docker daemon runs as root. Before evaluating group/socket rights, identify **which daemon is controlled and under what identity it runs**.

### 5.1. Rootful Docker

In standard rootful deployments, `dockerd` runs as root on the host. The socket may be `root:docker` with mode `0660`. Socket access lets clients submit API requests executed with the daemon's privileges, making `docker` group membership very high-privilege.

This setup has a wide blast radius: the daemon manages containers, mounts, networks, images, and allowed host resources. A client does not need UID 0 on the host itself if it can instruct a privileged daemon to act on its behalf.

### 5.2. Rootless Docker

In **rootless mode**, the daemon and containers run under an unprivileged user using user namespaces and system helpers. The socket typically sits under the user's runtime directory, such as `$XDG_RUNTIME_DIR/docker.sock` or `/run/user/<uid>/docker.sock`.

Rootless reduces host blast radius compared to rootful, yet risks remain:

- Clients with daemon access still control all containers, images, volumes, and networks owned by that daemon.
- The daemon can read/write data owned by or accessible to that user.
- Credentials, source code, SSH agents, cloud tokens, or registry configs of that user may fall within scope.
- Networking, device access, storage, port binding, and resource controls have platform-specific differences/limits compared to rootful.
- Never share a user's rootless socket with untrusted workloads.

**Conclusion:** rootless reduces daemon privileges on the host; it does not turn the Docker API into a read-only or single-container API.

### 5.3. User Namespace Remapping Differs from Rootless

Docker can run a rootful daemon with user namespace remapping to map container UIDs/GIDs to an unprivileged host ID range. This mitigates root-in-container impact on the host. However:

- The daemon itself remains rootful and manages host resources.
- Docker socket access remains daemon API access, not constrained inside the container's user namespace.
- Bind mounts, volumes, devices, and file ownership must be checked under actual ID mappings.
- Not all images, volume drivers, or apps are compatible with remapping.

| Attribute | Default Rootful | Rootful + `userns-remap` | Rootless |
| --- | --- | --- | --- |
| Daemon identity | Typically root | Typically root | Unprivileged user |
| Root inside container | May map to host root by default | Mapped to unprivileged host UID/GID range | Confined to daemon user's user namespace |
| Socket/API privilege | Controls rootful daemon | Still controls rootful daemon | Controls daemon within user scope |
| Host risk scope | Very broad | Daemon stays high-privilege; better container isolation on some paths | Narrowed to user privileges, still sensitive |
| Compatibility | Broad | Must verify mounts/storage | Some features require special setup |

### 5.4. Identifying the Active Daemon

Indicative signals (not conclusive alone):

- A socket path under `/run/user/<uid>/` suggests rootless.
- `docker info` can display security options or rootless status; run only when authorized.
- systemd user services and process ownership help identify the daemon on the node.
- Docker contexts and `DOCKER_HOST` show which endpoint the client targets.

Never conclude from socket path alone. Symlinks, proxies, socket activation, or custom configurations may be present. If unauthorized to inspect daemon state, mark it unverified and request redacted metadata from the infrastructure owner.

## 6. Remote Docker API: TLS Client Authentication Does Not Limit Permissions Automatically

### 6.1. TCP Endpoints Need Protection

Docker daemons can expose APIs over TCP if configured. An unauthenticated or untrusted-network-exposed endpoint hands daemon control to callers. **Never expose an unprotected Docker API to the Internet** or shared networks.

TLS/mTLS encrypts transit and authenticates client/server per config. Yet a client certificate may represent an identity with broad API privileges. Check:

- Which interface the endpoint binds to; which sources firewalls/security groups allow.
- To whom client certificates/keys are issued, where they are stored, and their lifecycle/revocation.
- Whether an authorization plugin or filtering proxy sits in front of the daemon.
- Whether connection logs, identities, and API requests are protected.
- Whether remote TCP access is truly needed instead of controlled SSH/contexts.

**TLS protects the channel; it does not make a client read-only.** If the client holds daemon admin rights, a secure TLS tunnel simply delivers those admin requests safely.

### 6.2. Docker Contexts and Environment Variables

The Docker CLI picks endpoints via context or environment settings. Investigators must confirm whether they are checking a **local or remote daemon** before interpreting group memberships. A terminal's context may point to a build, staging, or production host.

Read-only metadata check in authorized environments:

~~~sh
docker context ls
docker context show
~~~

Context listings can include internal hostnames, addresses, or paths. Redact sensitive endpoints and credentials before sharing output. Avoid printing the full Docker config directory without inspecting contents first, as files may hold credential helper metadata or access details.

### 6.3. SSH Transport

The Docker CLI can connect to remote daemons over SSH. This leverages SSH authentication and Unix permissions of the target host user; it does not add fine-grained API authorization. If the SSH user can control a rootful Docker daemon on the target, risk remains very high.

Secure administration separates:

- Who can log into the node/host via SSH?
- Is the SSH user in the `docker` group or granted `sudo` over the daemon?
- Are SSH keys shared across multiple people or CI jobs?
- Are MFA, expiration, auditing, rotation/revocation, and source restrictions enforced?

## 7. Why Socket Proxies and Read-Only API Access Must Be Verified

### 7.1. A Proxy Is Not Automatically Safe

A proxy between client and Docker socket can allow or deny specific HTTP endpoints. Useful when an app needs a tiny API subset, yet the proxy becomes a **new security boundary**. Evaluate:

1. Which endpoints and HTTP methods are allowed?
2. Are sub-endpoints, API versions, aliases, or equivalent requests overlooked?
3. Can allowed read endpoints leak environment variables, logs, host paths, image metadata, or sensitive data?
4. Can clients reach the underlying native socket through another path?
5. Does the proxy authenticate clients, restrict networks, audit, and receive security patches?
6. When the proxy crashes or restarts, does it fail closed or accidentally expose direct access?

A "read-only" label in a product name or config is insufficient. Test the **actual API allowlist** and inspect payloads returned by permitted endpoints.

### 7.2. Docker Authorization Plugins

Docker Engine supports authorization plugins to approve/deny API requests per policy. This can restrict actions requested by clients, but evaluate:

- Is the plugin configured for the right daemon and all access paths?
- Does policy cover required endpoints, API versions, and methods?
- If the plugin fails or times out, how does the daemon behave?
- Who can modify the plugin, policy, daemon config, or restart the service?
- Do logs capture sufficient investigative detail without storing raw secrets?

A plugin does not make granting `docker` group membership a low-risk default. If an app needs no daemon access, **not granting the socket** remains the simplest, lowest-surface control.

### 7.3. Do Not Confuse Read-Only Filesystem with Read-Only API

Three distinct layers solve three distinct problems:

| Configuration | Effect | Does Not Guarantee |
| --- | --- | --- |
| Socket bind mount `:ro` | Limits filesystem writes through that mount | Does not block HTTP API methods |
| User in socket group | Permits socket connection via permissions/ACLs | Does not scope APIs by endpoint |
| API proxy/authorization policy | Can filter requests per rules | Does not prevent proxy bypass or sensitive read disclosures |

Access can be considered privilege-scoped only when **every path to the daemon** is controlled and verified.

## 8. CI/CD: The Docker Socket Is an Infrastructure Credential

CI runners build images, run tests, and push artifacts. If a runner mounts a host rootful socket, job scripts gain daemon control. Because jobs run code from repositories, dependencies, or pull requests, the boundary between **untrusted source code** and **host-admin daemons** must be carefully examined.

### 8.1. Typical Risk Chain

~~~mermaid
flowchart TD
    SRC["Pull request / source / dependency"]
    CI["CI runner executes build scripts"]
    SOCK["Host Docker socket"]
    DAEMON["Rootful Docker daemon"]
    CREDS["Runner credentials / workspace / cache"]
    IMG["Image created or modified"]
    REG["Registry / release"]
    DEPLOY["Production deployment"]
    SRC --> CI
    CI --> SOCK
    SOCK --> DAEMON
    DAEMON --> CREDS
    CI --> IMG
    IMG --> REG
    REG --> DEPLOY
~~~

This diagram shows the risk path **when a runner gets the socket and untrusted code can run in the same environment**. It does not claim every CI runner holds this access. Verify runner type, user, daemon, tokens, network, and pipeline artifact approval gates.

### 8.2. CI Review Questions

- Do runners share hosts/daemons across multiple repositories or tenants?
- Can fork pull requests run scripts with the same privileges and secrets as release pipelines?
- Is the Docker socket mounted into job containers or runner services?
- Do runners execute privileged or share host workspaces/caches?
- Are registry tokens scoped to a single repository or entire namespaces?
- Are signing/provenance keys, cloud credentials, and deploy tokens present in the same job?
- Do artifacts undergo SBOM, scanning, provenance, and signature/digest checks before deployment?
- Are runners destroyed or recreated after jobs to prevent cross-run data/credential persistence?

### 8.3. CI Risk Mitigations

1. Separate **untrusted builds** (PRs, forks, experiments) from **release/publish**.
2. Prefer dedicated builders with explicit isolation, minimal host rights, and no rootful socket shared with untrusted jobs.
3. If using BuildKit or other build services, inspect privilege models, secret mounts, caching, networking, and job isolation; never assume "rootless" alone suffices.
4. Use ephemeral or tenant-isolated runners where appropriate; restrict workspace, cache, and Docker daemon access.
5. Separate registry tokens, signing identities, and deploy credentials; scope tokens per repository with short lifetimes.
6. Protect artifact provenance: SBOM, vulnerability scanning, provenance/attestation, and verification at release/deploy.
7. Monitor changes to runner configs, socket mounts, privileged modes, and daemon admin rights.

**Key takeaway:** A Docker socket is not a harmless build utility; it can act as a high-privilege infrastructure credential. Protect it like an administrative secret, even though it is a socket file.

## 9. Kubernetes and Node Runtime Sockets

### 9.1. The Docker Socket Is Not Required by Kubernetes

Kubernetes uses the Container Runtime Interface (CRI) so kubelet can talk to runtimes. Modern clusters typically use `containerd` or `CRI-O`; hosts do not run Docker Engine/`docker.sock` by default. Docker Engine is no longer a standard direct runtime in modern Kubernetes, though Docker tools and workflows may still build images.

Two rules follow:

- Never mount the Docker socket into Pods merely because "Kubernetes runs containers."
- Never casually swap the Docker socket for a CRI/`containerd` socket; runtime sockets can also grant infrastructure admin control.

### 9.2. Socket `hostPath` Is a Privileged Exception

A Pod declaring `hostPath` pointing to a node socket opens a path from the container to an external daemon. In Kubernetes, permission to create/edit Pods with sensitive `hostPath` mounts is itself high-privilege; anyone able to modify Pod specs can ask kubelet to attach node resources to workloads.

When reviewing:

1. Check volume source and type, not just container `mountPath`.
2. Verify which nodes have the socket, which daemon owns it, and its permissions.
3. Check process UID/GID, supplementary groups, and LSM settings.
4. Confirm whether the workload actually needs this API; if so, which request scope is required?
5. Check Pod Security Admission, supplemental admission policies, RBAC, and exceptions.
6. Record owner, node pool, audit trail, and exception expiration.

### 9.3. Pod Security Standards and Admission

Pod Security Standards define levels such as Privileged, Baseline, and Restricted with varying restrictions. Baseline/Restricted block many forms of host namespaces, `hostPath`, and privileges; exact scope must be checked against your cluster's standard version and admission setup. Never assume a namespace label enforces checks without distinguishing `enforce`, `warn`, and `audit`.

Supplemental admission policies can reject:

- `hostPath` pointing to Docker/CRI/runtime sockets;
- privileged containers or non-allowlisted capabilities;
- Pods with unapproved host namespaces;
- application-namespace containers mounting node management sockets;
- workloads failing platform seccomp/LSM baselines.

RBAC must restrict who can create/modify Pods, DaemonSets, StatefulSets, Jobs, and policies. If a user cannot read a socket directly yet can deploy a Pod mounting the socket with matching GIDs, they can still bridge into the daemon. Control **workload specification rights**, not solely host file permissions.

### 9.4. Alternatives for Workloads Controlling Kubernetes

If an app needs to create or observe Kubernetes workloads, using the Kubernetes API with a ServiceAccount and least-privilege RBAC is usually far better than mounting a Docker socket. Constrain:

- Target namespaces and resource types.
- Required verbs (`get`/`list`/`watch`/`create`/`update`/`delete`); never grant `*` by default.
- Specific resource names or scopes where supported.
- Token audience, expiration, and rotation.
- Admission policies, auditing, and network paths to the API server.

A dedicated controller can expose a narrower interface to applications. Never grant `cluster-admin` to a service merely to read status of a few Pods.

## 10. Replacing the Docker Socket with Narrowly Scoped Interfaces

Before mounting a socket, document the exact **business task**. "Needs Docker" is rarely specific enough to justify daemon rights.

| Need | Options to Evaluate | Controls to Retain |
| --- | --- | --- |
| App needs its own status | Health endpoints, metrics, or downward API | Export only needed data; no daemon API needed |
| Controller creates/edits Kubernetes resources | Kubernetes API with scoped ServiceAccount/RBAC | Namespace, resource, verb, admission, and audit |
| CI needs to build images | Appropriate dedicated builder/BuildKit or isolated build service | Job isolation, build secrets, cache, network, provenance |
| CI needs to push images | Registry credential scoped to assigned repository | Short-lived tokens, narrow scope, audit, tag policies |
| Agent monitors runtime | Read-limited telemetry/agent outputting filtered data | No daemon control privileges if only observing |
| App needs one specific admin action | Intermediary API/controller providing that exact action | Caller authentication, input validation, authorization, audit |
| Node agent genuinely manages runtime | Specialized infrastructure component on appropriate node pools | Approved privileges, hardening, monitoring, recovery plan |

### 10.1. Dedicated Builders Are Not Automatically Safe

Build tools may operate in daemon, daemonless, rootless, or remote-service models. Compare **kernel privileges**, handling of build contexts, caches, secrets, networking, mounts, and inter-job isolation. A builder without a Docker socket may still hold workspace write rights, access tokens, or fetch untrusted dependencies.

### 10.2. Intermediary APIs Need Real Authorization

If an app needs to "restart a workload" or "read container status," an intermediary API should:

- Authenticate each caller and bind to a specific identity.
- Expose only required actions; never expose a generic pass-through proxy.
- Validate namespace/resource/owner and input parameters.
- Audit who requested what target, outcome, and timestamp.
- Never return environments, secrets, sensitive logs, or host configs unless needed.
- Enforce rate limits, timeouts, error handling, and revocation workflows.

A proxy allowing every Docker API endpoint except a few blocklisted ones is usually much harder to audit than a service exposing a fixed set of business actions.

## 11. Read-Only Observation of Socket Permissions and Membership

The goal of hands-on inspection is gathering evidence on **who can access the socket, which daemon owns it, and which paths grant privileges**, without sending administrative API requests. Perform only on lab machines or authorized hosts.

### 11.1. Check Socket Existence and Metadata

~~~sh
SOCKET=/var/run/docker.sock

if [ -S "$SOCKET" ]; then
  echo "Unix socket found"
  ls -l "$SOCKET"
  stat -c 'type=%F mode=%a uid=%u gid=%g path=%n' "$SOCKET"
else
  echo "No socket at the common rootful path"
fi
~~~

**How to interpret:**

- `-S` checks whether the path is a Unix socket per shell support; makes no daemon connection.
- `stat` shows numeric UID/GID and mode at read time.
- Absence may mean the endpoint is elsewhere, the daemon is stopped, or the host uses rootless/remote/another runtime.
- If symlinks or ACLs exist, check the real target and effective permissions rather than relying on filename alone.

### 11.2. Check Traverse Permissions and ACLs

On Linux with corresponding tools:

~~~sh
# Check permissions of parent directories and the socket itself.
namei -l /var/run/docker.sock

# Inspect ACLs if tool is installed and readable.
getfacl -p /var/run/docker.sock
~~~

`namei` catches a parent directory blocking traversal even when the socket has group permissions. `getfacl` reveals extended permissions beyond standard mode bits; even without custom entries, output clarifies default/mask settings. Do not modify ACLs during lab observation.

### 11.3. Inspect Process and Group Identity

~~~sh
# Current user and supplementary groups in current session.
id

# Look up numeric GID if group database defines the name.
getent group docker

# Inspect groups in /proc for a PID you are authorized to read.
grep -E '^(Uid|Gid|Groups):' /proc/$$/status
~~~

**What to compare:** numeric GID of the socket vs. primary/supplementary GIDs of the acting process. The name `docker` in an image does not replace this numeric comparison. If the process is a systemd service, CI runner, or container, `id` in the investigator's terminal is not necessarily that process's identity; gather metadata for the target PID/service/container via authorized sources.

### 11.4. Check Client Endpoints Without Sending Admin Requests

~~~sh
# List and show active Docker context.
docker context ls
docker context show

# Only detect whether endpoint variable is set, without printing its value.
if [ -n "$DOCKER_HOST" ]; then
  echo "DOCKER_HOST is set"
else
  echo "DOCKER_HOST is not set"
fi
~~~

Context commands inspect client configs without creating or deleting resources. Endpoints can reveal internal machine names; redact before sharing. Avoid printing the entire Docker config folder uninspected, as files may hold credential helper metadata or access details.

When authorized and needing daemon mode verification, the infrastructure owner can provide redacted output from Docker info/service metadata. Learners **do not need** to run `docker run` or invoke APIs to prove group privilege.

### 11.5. Sample Inventory Table

| Field | Example Data | Question |
| --- | --- | --- |
| Endpoint | Unix path, SSH context, or TCP/TLS host | Which daemon does the CLI control? |
| Daemon identity | UID/process owner and rootful/rootless | How far do daemon host privileges reach? |
| Socket type/path | Unix socket, symlink, runtime socket | Where is the real socket, and is it Pod-mounted? |
| Owner/mode | Numeric UID/GID, mode bits | Which principals can connect? |
| ACL/parent permissions | ACLs and traverse path | Are there extra permission paths? |
| Process identity | UID/GID/Groups | Does the live process carry a matching GID? |
| Group membership | Users, services, runners, containers | Who has group access, why, and until when? |
| API authorization | Plugin/proxy or equivalent mechanism | Are method/endpoint limits verified? |
| Network exposure | Interface, firewall, TLS, SSH | Is remote access enabled and for which callers? |
| Workload mounts | Docker/Pod volume specs | Which containers/CI jobs mount the socket? |
| Audit | Group changes, socket access, daemon events | Can actions be traced to actors? |

Never fabricate values in real reports. Record `does not exist`, `not permitted to read`, or `unverified` where accurate.

## 12. Risk Modeling and Scenario Examples

### 12.1. Scenario A — Developer Added to the `docker` Group

**Context:** A developer needs to run containers on a Linux machine. To skip approvals, operations adds the user to the `docker` group on a host with a rootful daemon.

- **Entry point:** compromised developer account or malicious user-executed code.
- **Condition:** user can connect to the rootful daemon socket; daemon lacks narrow authorization scoping.
- **Assets:** filesystems, workloads, images, networks, volumes, and secrets managed by the daemon.
- **Evidence:** socket mode/GID, group membership, daemon identity, Docker context, audit logs.
- **Controls:** do not grant group access by habit; use isolated dev environments, dedicated daemons/runners, or purpose-built APIs.

### 12.2. Scenario B — Pull Request CI Job Shares the Docker Socket

**Context:** CI runs build scripts from a pull request while the runner mounts a rootful Docker socket and holds registry credentials.

- **Entry point:** untrusted source code, dependencies, or build scripts.
- **Condition:** job executes code and calls the daemon; credentials or other workspaces share the blast radius.
- **Assets:** runner host, registry tokens, signing identities, caches, and release artifacts.
- **Evidence:** workflow permissions, runner labels, mounts/sockets, group/process identities, token scopes, and audits.
- **Controls:** separate PRs from releases, isolated builders, ephemeral runners, narrow tokens, provenance/SBOM, and artifact verification.

### 12.3. Scenario C — Pod Mounts the Node Socket

**Context:** An application Pod declares `hostPath` to `/var/run/docker.sock`, and its process is given a GID matching the socket's group.

- **Entry point:** application vulnerability or abused workload identity.
- **Condition:** node runs rootful Docker daemon, socket is mounted, process can connect, and API accepts requests.
- **Assets:** daemon, node, and co-located workloads.
- **Evidence:** Pod spec, node runtime, socket owner/mode, process `Groups`, admission/RBAC, and audit logs.
- **Controls:** block socket `hostPath` in application namespaces, use CRI/intermediary APIs as needed, restrict Pod creation rights, and monitor exceptions.

### 12.4. Scenario D — Socket Proxy Filters Only Part of the API

**Context:** An organization deploys a proxy labeled "read-only," yet the endpoint allowlist was never thoroughly reviewed.

- **Entry point:** application can send requests to the proxy.
- **Condition:** proxy permits sensitive endpoints or leaves an alternate path to the native socket.
- **Assets:** container metadata, logs, environment variables, mount paths, or daemon actions depending on endpoints.
- **Evidence:** proxy config/version, request logs, network paths, allowlists, and proxy process privileges.
- **Controls:** design narrow APIs, allowlist endpoints/methods, authenticate callers, block native socket access, test bypasses, and review response payloads.

### 12.5. Prioritization

| Scenario | Review Priority | Rationale |
| --- | --- | --- |
| Public app Pod mounting node rootful socket | **Critical** | Direct bridge from app flaw to host-admin daemon |
| CI processing untrusted code with shared rootful daemon | **Critical** | Build code can compromise runner host and supply chain |
| Developer granted `docker` group on production host | **High** | Broad daemon admin rights requiring business verification and audit |
| Socket proxy with clear allowlist, tests, and full audit | **Contextual** | Check bypass paths, sensitive read endpoints, and API updates |
| Dedicated rootless daemon per single ephemeral user/runner | **Contextual** | Limits host scope, yet user data/credentials still need protection |

These are illustrative examples. Actual priority depends on host sensitivity, shared workload count, exposure level, daemon privileges, and recovery capability.

## 13. Permission Lifecycle Management and Monitoring

Group memberships, socket mounts, and remote endpoints often outlive their original intent. Temporary debugging access becomes permanent without an owner, expiration date, and revocation step. Secure governance requires **justified grants, verified effectiveness, change monitoring, and verified revocation**.

### 13.1. Before Granting Access

1. Define the exact task the user/service must perform.
2. Check for lower-privilege alternatives: narrow Kubernetes APIs, dedicated builders, metadata agents, isolated dev environments.
3. Identify rootful/rootless mode, host/endpoint, and data/workloads within daemon scope.
4. Record principal, approving owner, scope, expiration, and justification.
5. Define audit logging, anomaly detection, and revocation procedures.

### 13.2. While Access Is Active

- Monitor `docker` group membership changes and Docker-related `sudo` rules.
- Monitor socket owner, GID, mode, ACLs, and symlinks.
- Monitor containers/Pods/CI jobs mounting Docker or CRI sockets.
- Monitor Docker contexts, remote endpoints, TCP/TLS listeners, and issued/revoked client certs.
- Review unusual administrative requests, network/volume edits, privileged containers, and host mounts.
- Ensure daemon/CI logs can correlate principals, pipelines, requests, and artifacts.

Not every daemon logs full audits for every API request. If logging is insufficient, record that gap in the threat model and add appropriate telemetry or a proxy; never assume operational daemon logs equal full security auditing.

### 13.3. Revoking Access

When a user/service no longer needs access:

1. Remove privileges at the identity/group/ACL source and check numeric GID/ACLs on the socket.
2. Stop or recreate sessions/services/containers carrying stale credentials per plan; group database changes do not update live processes.
3. Verify no containers/Pods/runners still bind-mount the socket or hold open daemon connections.
4. Revoke SSH keys, TLS client certificates, tokens, or remote credentials issued for the endpoint.
5. Verify endpoint/proxy/daemon policies and audits post-change.
6. Update permission inventories and close exceptions with the owner.

Changing socket mode does not necessarily sever already-established connections. When abuse is suspected, inspect existing sessions/connections, running containers, and other principal rights; dropping group membership alone does not prove risk is eliminated.

### 13.4. Signals Requiring Investigation

- New user/service added to the `docker` group without a change record.
- Socket owner/group/mode shifted to broader access, e.g., allowing extra users to connect.
- New app Pod or CI job mounts a Docker/CRI socket.
- Untrusted pull-request runner granted a rootful daemon or release credentials.
- Docker daemon opens a TCP listener outside approved management networks or alters client certificates.
- New context/endpoint points to a production host without a clear owner.
- Daemon logs/telemetry show container, volume, network, or admin changes outside deploy windows.
- Proxy authorization policy changed, turned allow-all, or stopped auditing.

Individual signals may stem from valid operations. Correlate actor, ticket, pipeline, node, timestamp, workload, and API scope before concluding.

## 14. Responding to Suspected Docker Socket or Group Abuse

### 14.1. Response Objectives

When an unauthorized or inappropriate principal holds rootful daemon access, assume blast radius can extend beyond that principal's container. Determine **which daemons, hosts, resources, and credentials** may have been affected—never inspect only the suspicious application.

### 14.2. Response Sequence

1. **Scope:** identify the user/service/runner, endpoint, daemon identity, host, timestamps, socket path, and workloads with access.
2. **Preserve evidence:** save socket/group/ACL metadata, Pod/runner specs, daemon logs/events, CI audits, registry events, image digests, network telemetry, and host changes per policy.
3. **Block new access:** coordinate with owners to revoke group/ACL/token/certificate rights, close remote endpoints, or remove unauthorized socket mounts; address active sessions/connections.
4. **Assess daemon actions:** check new or modified containers/images/volumes/networks, host mounts, system files, credentials, and neighboring workloads.
5. **Assess supply chain:** if CI/runners were impacted, check pushed images, tags/digests, SBOM/provenance, signing identities, and downstream deployments.
6. **Recover:** rotate potentially exposed credentials; rebuild runners/nodes from trusted sources if host trust is compromised; redeploy verified images and verify data integrity.
7. **Verify:** confirm socket access is removed from unneeded workloads, group/remote access is audited, auditing works, and admission prevents recurrence.
8. **Update threat model:** record root cause, privilege path, affected assets, owner, remediation timing, and preventive controls.

### 14.3. When Must a Host Be Treated as Potentially Untrusted?

If a rootful daemon executed unintended actions or was controlled by an untrusted principal, do not assume the host filesystem, workloads, or credentials remain intact. Depending on evidence, the organization may need to isolate the node, replace it from a clean golden image, rotate secrets/keys, audit the registry, and inspect other hosts/workloads sharing credentials.

**Never arbitrarily** restart the Docker daemon, delete containers/volumes, change socket modes, or clear logs without an IR plan. Such steps disrupt workloads and destroy evidence. Node isolation or replacement must coordinate with operations and service availability requirements.

## 15. Common Misconceptions

| Incorrect Claim | Accurate Explanation |
| --- | --- |
| "The `docker` group just lets you run the CLI without `sudo`." | On rootful daemons, the group grants broad API rights and is treated as very high host privilege. |
| "The `docker` group is a read-only role." | The group only gates socket connection; it does not restrict endpoints or HTTP methods. |
| "Having a `docker` group name inside the image is enough." | The kernel checks numeric GIDs/credentials; compare socket GID and process GIDs. |
| "A non-root process cannot control a rootful daemon." | If the process can connect to the socket/API, the daemon executes requests with daemon privileges. |
| "Mounting the socket read-only makes the API read-only." | Read-only filesystem mounts do not restrict protocol/API operations. |
| "A socket is just a file, so `chmod` is enough." | A socket is an IPC channel to a privileged service; mode/ACLs are only part of authorization. |
| "A local Docker context always targets the local daemon." | Context/`DOCKER_HOST` can target SSH or remote TCP/TLS endpoints. |
| "TLS means the client lacks high privileges." | TLS authenticates and encrypts the channel; API privileges still depend on daemon and authorization. |
| "Rootless Docker eliminates all risk." | It narrows host privileges of the daemon, yet still controls that user's data and workloads. |
| "`userns-remap` makes the `docker` group insensitive." | The daemon remains rootful on the host; socket access remains daemon API access. |
| "Without `docker.sock`, other runtime sockets are safe." | CRI/`containerd`/kubelet sockets are also sensitive administrative interfaces. |
| "Kubernetes RBAC automatically restricts the Docker socket." | RBAC governs the Kubernetes API; daemon sockets are a separate interface requiring `hostPath`/runtime controls. |
| "Docker daemon logs capture every API request." | Audit detail depends on setup; verify coverage and add telemetry where missing. |
| "Removing a user from the group revokes everything immediately." | Existing processes/sessions and open socket connections may persist; verify and terminate thoroughly. |

## 16. Review Questions with Explanations

**1. How do the Docker CLI and Docker daemon differ?**  
The CLI is a client sending requests; the daemon is the service performing container and resource management. API privileges are governed at the endpoint/daemon and authorization layers, not solely by command names.

**2. Why is the `docker` group on a rootful host considered high-privilege?**  
Membership normally allows connecting to the Docker socket, enabling API requests to a root-running daemon that can manage host resources within its permissions.

**3. What does socket mode `0660` mean?**  
This example grants owner and group read/write access and grants others nothing. On Linux Unix stream sockets, write permission generally relates to connection ability; also inspect parent directories, ACLs, LSMs, and live configuration.

**4. Why does numeric GID matter more than group name?**  
The kernel checks numeric UIDs/GIDs. Group names in an image are display mappings; if the numeric GID does not match the socket's group owner, matching by name grants no access.

**5. Does an already-running process automatically pick up a new group after the group database changes?**  
No. Credentials/group lists are generally assigned at process/session creation; manage session/service/container lifecycles and inspect live process credentials.

**6. Does mounting the Docker socket with `readOnly: true` block create/modify API requests?**  
No. It does not convert the Docker API into a read-only protocol. Remove the socket or use a verified narrow authorization/proxy layer.

**7. How does rootless Docker differ from `userns-remap`?**  
Rootless runs the daemon as an unprivileged user; `userns-remap` typically keeps the daemon rootful while mapping container UIDs/GIDs to another host ID range. Rootful socket access remains highly sensitive.

**8. Does TLS/mTLS restrict Docker API permissions automatically?**  
No. TLS protects and authenticates the connection; authorization is needed to constrain requests and principals.

**9. Why shouldn't you mount a CRI/`containerd` socket instead of the Docker socket?**  
Runtime sockets are infrastructure management interfaces capable of controlling containers/nodes. Swapping endpoints does not remove privilege risks.

**10. What can a CI job from a pull request impact when using a rootful Docker socket?**  
Depending on runner/daemon, the job can impact the runner host, workspace, cache, credentials, and artifacts. Separate untrusted code from releases and isolate builders.

**11. If an app needs to read Pod status, what is usually better than a socket?**  
The Kubernetes API with a ServiceAccount and least-privilege RBAC, or a dedicated API/metrics feed providing only needed data.

**12. After revoking group membership, what else must be verified?**  
Old processes/sessions, running containers, socket mounts, open connections, ACLs, remote credentials, and audits; changing the group database does not terminate every active path.

## 17. Docker Socket and Host Protection Checklist

Before approving any user, service, Pod, or CI runner to access a Docker daemon, confirm:

- **Endpoint:** identified exact local/remote daemon, rootful/rootless mode, context, SSH/TLS, and real socket path.
- **Owner/group:** recorded numeric UID/GID, mode, ACLs, parent directories, symlinks, and socket activation setup.
- **Principal:** know the user/service/runner, primary GID, supplementary groups, `sudo`, and running process identity.
- **Justification:** specific task, owner, and expiration; evaluated narrower APIs or daemonless options.
- **Socket mounts:** no Docker/CRI sockets mounted in apps or untrusted jobs; admission blocks unauthorized `hostPath`/sockets.
- **Authorization:** if using a proxy/plugin, endpoint/method allowlists reviewed, bypasses tested, proxy hardened and audited.
- **Remote access:** no unauthenticated APIs; TLS/SSH, firewalls, certificate/key lifecycles, and daemon privileges controlled.
- **Rootless/remapping:** models properly distinguished; evaluated that daemon user's data/credentials remain exposed.
- **CI/CD:** PRs separated from releases, runners isolated, registry/signing/deploy tokens separated, SBOM/provenance and artifacts verified.
- **Kubernetes:** ServiceAccount/RBAC API preferred for workloads; `hostPath`, runtime sockets, and Pod creation rights restricted.
- **Monitoring:** group changes, socket permissions/mounts, daemon endpoints, API activity, and policy drift monitored.
- **Recovery:** procedures exist to revoke access, check open sessions/sockets, rotate credentials, rebuild hosts/runners when needed, and re-verify.

### Conclusion

**The `docker` group governs connection permission, while the Docker daemon executes actions using its own privileges.** On a rootful daemon, socket access can thus equate to very high host administrative privilege. Numeric GIDs, ACLs, socket mounts, Docker contexts, rootless mode, and remote credentials all shape the effective privilege path.

In DevSecOps, effective defense means withholding daemon sockets from workloads that do not need them; using narrowly scoped APIs/services, separating untrusted CI from releases, treating membership as administrative privilege, controlling Kubernetes runtime sockets/`hostPath`, and maintaining auditing and incident response. **Record access as safe only after identifying the principal, endpoint, API scope, affected hosts, and evidence that controls are actively enforced.**