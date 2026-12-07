# Configuring Volumes, Sockets, and Host Access Permissions

## 1. Learning Objectives

The Datadog Agent running inside a container still has to read several sources outside the container to observe the host and other workloads. A path existing on the host does not guarantee it appears inside the Agent. A mounted socket does not guarantee the process has permission to connect. Nor does a read-only mount automatically make the protocol behind a socket read-only.

Good configuration starts with the feature to collect, identifies the data source, and grants the right permissions to the right component. This keeps data accurate and makes troubleshooting easier when part of metrics, logs, or traces goes missing.

After this lesson, you will be able to:

- Distinguish bind mounts, volumes, namespaces, filesystem permissions, and API permissions.
- Map host source → container path → consuming component.
- Separate the runtime socket from APM/DogStatsD sockets and determine connection direction.
- Check UID/GID, directory permissions, cgroup/proc visibility, and platform policies.
- Spot path errors, sockets without listeners, read-only issues, or mounts masking existing data.
- Verify configuration in a lab without blindly widening permissions.

Examples focus on Linux Docker Engine. Windows named pipes, rootless runtimes, Kubernetes, Docker Desktop, and managed platforms require dedicated compatibility approaches. Verify configuration against your actual Agent/runtime/version.

## 2. Work from capability to required permissions

```mermaid
flowchart LR
    A[Feature to observe] --> B[Data source or endpoint]
    B --> C[Appropriate mount and namespace]
    C --> D[Process permissions and platform policy]
    D --> E[Component collecting or receiving data]
    E --> F[Evidence of accurate data]
```

Examples:

| Goal | Source or endpoint to identify |
|---|---|
| Container inventory/metadata | Runtime API or platform mechanism |
| Container CPU/memory | Runtime/kernel/cgroup per integration |
| Process/host visibility | Proc view and namespaces per required capability |
| File-based logs | Real log path, symlinks, and read permissions |
| Traces via UDS | Trace receiver socket created by the Agent |
| DogStatsD via UDS | Metrics receiver socket created by the corresponding component |
| Advanced kernel/network features | Dedicated component, kernel support, and permissions per feature |

Not every row needs to be enabled. Choose the features first, then document why each mount or permission exists.

## 3. Bind mounts, volumes, and namespaces

| Concept | Role | What it does not solve by itself |
|---|---|---|
| Bind mount | Exposes a file/directory from the daemon host into the container | Does not grant UID/GID or API authorization |
| Docker volume | Provides runtime-managed storage | Is not automatically the host proc/cgroup contents to read |
| PID namespace | Scope of visible processes | Does not replace required mounts or read permissions |
| Cgroup namespace/view | Scope of visible cgroup hierarchy | Does not guarantee data from all controllers |
| Network namespace | Scope of interfaces, routes, and listeners | Does not replace shared-filesystem UDS paths |

Bind sources belong to the machine running the Docker daemon. If a Docker CLI on a laptop connects to a remote daemon, the source path is not taken from the laptop's filesystem. Mounts can also hide content already built into the image at the target path. [Docker Bind Mounts](https://docs.docker.com/engine/storage/bind-mounts/).

Therefore, "mount succeeded" only verifies part of the configuration. You still must ensure the source is the right object and the process reads it under the right namespace.

## 4. Mount table for baseline container metrics

In a containerized Agent model on Linux Docker Engine, you typically verify the following sources:

| Source on lab host | Target in Agent | Purpose |
|---|---|---|
| `/var/run/docker.sock` | `/var/run/docker.sock` | Connect to Docker runtime per deployment setup |
| `/proc` | `/host/proc` | Host proc view for configured collection capabilities |
| `/sys/fs/cgroup` | `/host/sys/fs/cgroup` | Cgroup view for container resources |

Standard Linux installs also use host PID/cgroup namespaces per the guide. Mount paths and flags must go together with the topology rather than copying isolated lines. [Datadog Docker Agent](https://docs.datadoghq.com/containers/docker/).

Other runtimes may use different endpoints. Do not create a file named `docker.sock` just to make a Docker config look valid on a containerd-only host.

If the Agent sees containers yet lacks usage, the runtime API may be working while proc/cgroup visibility is incomplete. If only the Agent's own metrics appear, check the host view and process scope being read.

## 5. Lab example with explicit sources

Assume the lab selected a compatible Agent image in `DD_AGENT_IMAGE`; `DD_API_KEY` and `DD_SITE` are supplied to the execution environment via configuration management. Never write key values into source code or logs.

```sh
docker run --detach \
  --name dd-agent-hostlab \
  --env DD_SITE \
  --env DD_API_KEY \
  --pid=host \
  --cgroupns=host \
  --mount type=bind,source=/proc,target=/host/proc,readonly \
  --mount type=bind,source=/sys/fs/cgroup,target=/host/sys/fs/cgroup,readonly \
  --mount type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock,readonly \
  "$DD_AGENT_IMAGE"
```

This is a baseline example for rootful Linux Docker labs without enabling all logs/APM or kernel probe features. If a managed Agent already exists on the host, extend the clearly owned installation rather than creating a duplicate collector.

Use existing sources of the correct type. A typo can turn an intended socket path into a directory under certain mount syntaxes. Never create an empty source just to bypass errors: locate the runtime's real endpoint.

For controlled operations, record the chosen image version or digest along with active flags and mounts. A mutable image tag can change behavior even when config files remain unchanged.

## 6. What does a read-only mount mean?

A read-only bind mount restricts filesystem writes through that mount according to platform semantics. It does not automatically restrict commands sent over a Unix domain socket.

For instance, a process able to connect to the Docker socket still interacts with the Docker API according to daemon/authorization permissions. A `:ro` mount does not mean the process can only call read APIs. Datadog highlights this distinction in its guide on [Docker socket access](https://docs.datadoghq.com/security/default_rules/j9z-sms-f3m/).

Therefore, distinguish:

```text
Permission to modify mounted files or directories.
Permission to connect to the socket.
Permission to execute protocol operations behind the socket.
```

If an architecture uses a proxy or API-restriction mechanism, verify it allows all operations the Agent truly needs while protecting the endpoint as designed. Do not assume any proxy labeled read-only is automatically compatible with every integration.

Application containers sending traces do not need the runtime management socket merely because the Agent uses it to collect metadata.

## 7. UID, GID, and directory permissions

Mounting does not change file ownership. A process still has a UID, primary group, and supplementary groups mapped per runtime/user namespace.

When encountering permission denied, check:

- Actual UID/GID of the accessing process.
- UID/GID and mode of the source, socket, or file.
- Execute/traverse permissions on every parent directory.
- ACLs or additional policies if present.
- User namespace/rootless mappings.
- Which groups the process actually holds at startup.

Identical group names on host and container do not guarantee the same numeric GID. Adding a group name inside the image does not prove the process holds the host socket's numeric group ID.

Do not fix this with `chmod` opening directories/sockets to everyone. Choose appropriate group permissions or deployment mechanisms and verify with the actual process. A setup that works after switching everything to root does not explain which permissions were actually needed.

Nor should you assume UID 0 inside every container always holds full host privileges. User namespaces, capabilities, and system policies can alter the outcome.

## 8. System and platform policies

Even when Unix modes appear sufficient, SELinux, AppArmor, seccomp, capabilities, mount policies, or orchestrator policies can affect operations.

The way to investigate is finding the denied operation and which component needs to perform it. For instance, reading a host file, accessing a socket, or using a kernel capability are separate requirements.

Do not disable all security controls or broadly relabel system directories as a default troubleshooting step. Use platform guidelines and supported installation methods to adjust the exact scope.

In Kubernetes, RBAC for reading metadata via the API differs from filesystem permissions for reading `hostPath`. A ServiceAccount allowed to list Pods does not automatically allow a container to read host cgroups. Conversely, a populated `hostPath` mount does not grant Kubernetes API query permissions.

If the platform disallows host access, pick a supported integration path and document coverage limits. Never try to fake a full host using empty paths.

## 9. Proc and cgroup: the right path is not enough

A `/host/proc` target must actually contain the expected host view. The cgroup view must match the cgroup version and how the runtime lays out containers.

Questions to answer:

```text
Does the source belong to the right node?
Does the Agent see host PID/cgroup per the chosen topology?
Are cgroup v1/v2 and required controllers available?
Are read permissions restricted on a subtree?
Can container identity be correlated with metric sources?
```

Do not add a cgroup v1 mount using familiar folder names on a v2 host and assume data is complete. Do not compare an Agent inside a VM against a physical host if they do not share the same scope.

Some metrics may not apply to the current controller or OS. Missing metrics should be classified as unsupported, lacking permissions, no activity, or delayed data—not every case is fixed by adding mounts.

## 10. Runtime socket and APM socket are two different endpoints

| Socket | Server side | Typical client side | Purpose |
|---|---|---|---|
| Docker/runtime API | Runtime daemon | Agent or authorized client | Runtime metadata and API operations |
| APM UDS | Agent Trace Agent per config | Application tracer | Sending traces |
| DogStatsD UDS | Agent DogStatsD component | Application client | Sending metrics/events per supported protocol |

Ending in `.socket` or `.sock` does not make them equivalent. Never point `DD_TRACE_AGENT_URL` at the Docker socket. Never mount the Docker socket into an application container just so it can send metrics/traces.

For APM UDS, the Agent must create/listen on the endpoint, and the application must see the same socket via shared filesystem and hold connect permissions. For TCP, you instead need a listener, network route, and endpoint config; a UDS mount will not fix a broken TCP path the tracer is still using.

## 11. Example sharing an APM socket directory

Assume the lab host has `/run/datadog-lab` prepared with appropriate permissions for Agent and application. These fragments describe only the APM piece and must be merged into a proper environment setup.

Agent side:

```yaml
environment:
  DD_APM_ENABLED: "true"
  DD_APM_RECEIVER_SOCKET: /var/run/datadog/apm.socket
volumes:
  - type: bind
    source: /run/datadog-lab
    target: /var/run/datadog
```

Application side using a tracer supporting the corresponding config:

```yaml
environment:
  DD_TRACE_AGENT_URL: unix:///var/run/datadog/apm.socket
volumes:
  - type: bind
    source: /run/datadog-lab
    target: /var/run/datadog
    read_only: true
```

The Agent needs permission to create and manage the socket inside the directory. The application needs permission to connect to the socket per ownership/mode/policy; a read-only mount does not grant connect permissions by itself. Verify this mechanism on your running runtime. Datadog UDS config is documented at [Tracing Docker Applications](https://docs.datadoghq.com/containers/docker/apm/).

Do not expose a host port for UDS just to make a socket work. If choosing TCP instead, design the listener and dedicated network according to that path's requirements.

## 12. Mount a directory or mount a single socket file?

An Agent-created socket has a lifecycle: created, closed, and potentially recreated when the Agent restarts. Bind-mounting a single socket file directly can retain a reference to the old inode/object in some setups, leaving clients unable to see the new endpoint as expected.

Sharing the parent directory holding the socket lets both sides see the new file by path, while requiring management of directory permissions and which sockets reside inside. Do not share a broader directory than necessary merely for convenience.

Verifying after an Agent restart is part of the lab:

```text
Can the Agent recreate the listener?
Does the application see the current endpoint?
Does the client retry/reconnect as supported?
Are there permission errors due to new ownership/mode?
```

Do not treat `ls` showing a socket file as proof a process is listening. A leftover path may be a stale endpoint or belong to a different namespace.

## 13. File-based logs need exact sources and symlinks

Collecting container logs from files requires the Agent to see the real log path. On Linux Docker, standard paths typically involve `/var/lib/docker/containers`, though data root and logging drivers may differ.

Datadog documents mounting the container logs area for file-based collection; applications writing custom log files must place them where the Agent can access them. [Docker Log Collection](https://docs.datadoghq.com/containers/docker/log/).

Check:

- Does the application write to stdout/stderr or a dedicated file?
- Which logging driver does the runtime use?
- Where is the source actually located on the host?
- Do files rotate or go through symlinks?
- Does the symlink target still lie within paths visible to the Agent?
- Does the Agent have permission to read new files after rotation?

Do not mount the entire host root to solve an unlocated log path. Nor should you assume mounting a single file is always sufficient when applications rotate logs by renaming and creating new files.

Mounting lets the Agent see files, yet you still need Logs Agent config, source selection, and parsers. Working metrics do not automatically prove logs are enabled.

## 14. Read-only root filesystem and Agent write paths

A read-only container root filesystem differs from read-only host mounts. The Agent still has write needs for processed configs, runtime state, sockets, or diagnostics depending on deployment.

Datadog documentation identifies paths such as `/etc/datadog-agent`, `/opt/datadog-agent/run`, and `/var/run/datadog` in ROFS designs, along with log/tmp paths as needed. Use supported writable volumes rather than just enabling read-only rootfs and ignoring errors. [Agent with Read-Only Root Filesystem](https://docs.datadoghq.com/containers/guide/readonly-root-filesystem/).

Mounting an empty config directory over a path pre-populated in the image can mask default checks. Prepare contents or initialization per design; do not assume "Agent started" means every default check remains intact.

Log-tailing state or buffers must also be understood before swapping volumes. Deleting state "to clean up" can change re-reading behavior or lose tracking offsets depending on source mechanics.

## 15. Features requiring extra privileges

Certain process, kernel, or network observability capabilities have dedicated components and permissions. Do not treat baseline container metrics config as sufficient for all of them.

Build a requirement sheet:

```text
Specific feature:
Component required to run:
Supported OS/kernel/runtime:
Additional capability, mount, or namespace needed:
Verification source and version:
Output evidence:
How to remove extra privileges when unused:
```

Enabling `privileged` may let a test bypass limits without revealing minimum requirements. It also cannot fix a wrong endpoint, missing feature, or kernel incompatibility.

Follow the guide for the exact feature and environment. If an auxiliary component fails to run, do not open permissions on all application containers; identify which process actually performs the operation.

## 16. Rootless, containerd, Windows, and Docker Desktop

These environments must not reuse the rootful Linux template verbatim:

| Environment | What to verify |
|---|---|
| Rootless/user namespace | Per-user socket, UID mapping, permissions, and cgroup coverage |
| containerd | Corresponding endpoint and integration, do not assume a Docker daemon |
| Windows containers | Named pipes, host paths, isolation mode, and Agent support |
| Docker Desktop | Which VM/WSL layer runs daemon and containers, how bind sources are exposed |
| Kubernetes | HostPath/node access, RBAC, security context, and chart/operator rollout |
| Managed/serverless platforms | Whether host mounts are allowed and which alternative integrations apply |

Do not hardcode a socket path found on a laptop across all nodes. A path that exists yet belongs to another runtime can still return the wrong workload list.

Document data limitations when a platform restricts access. A lower-privilege collection path can still satisfy specific goals, provided you verify remaining capabilities rather than calling it equivalent to a full host Agent.

## 17. Inspecting sources, targets, and permissions with read commands

A few read commands can assist a Linux Docker lab when the tools are available:

```sh
stat -c '%F %u %g %a %n' /var/run/docker.sock

docker inspect --format '{{json .Mounts}}' dd-agent-hostlab

docker exec dd-agent-hostlab id

docker exec dd-agent-hostlab agent status
```

Outputs should answer:

- Is the source a socket or a directory/other file?
- Do effective source/target and read-only flags match the plan?
- Which UID/GID does the running process or command have? Do actual subcomponents differ?
- Do relevant checks or receivers report specific errors?

Running `id` inside an exec session only proves context for that command; you still need to know the user of the actual Agent component. Do not assume all subprocesses run with identical permissions without checking.

Avoid printing full `docker inspect` or environment dumps when you only need mounts, as secrets could leak. Source path details should also be shared only within the needed investigation scope.

## 18. Categorizing error messages

| Symptom | Hypothesis to check |
|---|---|
| No such file or directory | Wrong target/path, source unmounted, socket not created yet |
| Source is directory instead of socket | Typo or mount syntax created a folder; wrong runtime endpoint |
| Permission denied | UID/GID, parent directories, ACL, or policy |
| Connection refused | Path exists but no listener serving at that time, or wrong endpoint |
| Read-only file system | Component needs to write state/socket on a non-writable path |
| Inventory exists but usage missing | Runtime access works, proc/cgroup or integration still missing |
| Metrics exist but no traces | Receiver/tracer/socket path is a separate channel |
| Worked before restart, failed after | Socket recreated, ownership changed, stale file mount, or reconnect |
| Checks vanished after config mount | Mount masked default image content or config not loaded |
| Only one node fails | Source paths, GID, runtime, or policies differ between nodes |

One error message can have multiple causes. Locate the last step with verified evidence and test the next step—never change path, permissions, image, and endpoint simultaneously.

## 19. Scenario: socket exists but Agent cannot connect

The host has `/var/run/docker.sock`; the Agent sees the path of the same name yet reports permission denied. An operator wants to open socket mode to all users.

Step-by-step investigation may reveal the socket's numeric GID differs from groups held by the Agent process, or a platform policy blocks the call. Merely seeing the path resolves neither layer.

The right approach is verifying the actual process, source, and environment-supported permission mechanism. If using supplementary groups, attach the exact numeric GID in deployment config and verify after startup rather than merely creating a group with the same name inside the image.

After fixing, verify the required API calls along with expected metadata/metrics. A single successful runtime ping does not prove all collection operations or cgroup visibility are complete.

## 20. Scenario: APM lost after Agent restart

Traces succeeded over UDS during the first run. After an Agent restart, the application fails to connect even though the socket path still appears to exist.

Layers to inspect:

1. Did the Agent recreate the current listener without directory write errors?
2. Do Agent and app actually share the same backing directory?
3. Was a single socket file from the old lifetime bind-mounted directly?
4. Do ownership/mode of the new socket allow the app process to connect?
5. Is the tracer still using the UDS URL or did another config source switch it to TCP?
6. Did the client attempt to reconnect and send data to the current instance?

Do not manually delete the socket while producers are still running as a gamble. Fix source/target, lifecycle, or permissions via supported mechanisms, then verify with a lab request.

## 21. Capability-by-capability lab practice

Use a lab host or isolated environment, synthetic data, and defined permission boundaries.

A sequence:

1. Record runtime, cgroup, Agent version, and intended mounts/permissions.
2. Enable baseline container metrics; verify inventory and usage of two containers.
3. Document sources/targets along with process identity to explain why data is readable.
4. If APM UDS is in scope, add the socket directory per separate config and send a request.
5. Verify the listener, received trace, and that the app needs no runtime management socket.
6. Restart the Agent per lab plan; confirm the socket recreates and the submission path recovers.
7. If file logs are in scope, add the exact lab log source and collection config; test bounded rotation.
8. Document which mount/permission serves each capability; remove unused lab parts per environment policy.

Do not use a production host to test an overly broad permission and see if it works. The lab goal is explaining every requirement and piece of evidence, not making everything run under maximum privileges.

## 22. Host access contract template

```text
Capability and required data:
OS / runtime / cgroup / Agent version:
Host/container/node topology:

Per source:
Host source or platform endpoint:
Target inside container:
Type (file/directory/socket):
Creator/listener side:
Reader/connector side:
Read-only or read-write mount and reason:
Relevant namespaces:
Required UID/GID/groups/policy:
Config key referencing target:

Verification:
Source is right type and on right node:
Mount active:
Actual process permissions:
Check/receiver/listener operating:
Data received in Datadog:
Restart/rotation/lifecycle:
Unconfirmed limitations or capabilities:

Operations:
Configuration management source:
Where secrets are provisioned, without values:
Permission/mount changes and rollback plan:
Scope to clean up after lab:
```

This template helps operators know why every path is present. It also prevents adding permissions to patch a bug that actually lies in endpoint configuration or lifecycle.

## 23. Self-check questions

1. Does a bind mount automatically grant UID/GID permissions to a process?
2. Does a bind source belong to the machine running Docker CLI or the Docker daemon?
3. What effect can mounting an empty directory over Agent config have?
4. Does a read-only Docker socket mount restrict all API calls to read-only?
5. Why does numeric GID matter more than merely having identical group names?
6. Does Kubernetes RBAC replace `hostPath` filesystem permissions?
7. Do the runtime socket and APM socket serve the same purpose?
8. Why does an app sending traces not need the Docker management socket mounted?
9. How does mounting a socket directory handle lifecycle differently from mounting a socket file?
10. Is seeing a socket file sufficient proof that a listener is active?
11. How must an Agent read-only root filesystem pair with writable paths?
12. When container usage is missing while inventory exists, which sources should you check next?

Tie every mount, socket, and permission to a specific capability, then verify with the real process and ingested data. When host sources, container targets, namespaces, UID/GID, and lifecycles are clear, you can observe infrastructure with Datadog while keeping access configuration scoped and diagnosable.