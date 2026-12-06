# Container Ecosystem Architecture and OCI Standards

## OCI Runtime Specification and Container Process Configuration

The OCI Runtime Specification (OCI Runtime Spec) defines the contract between a container management tool and the low-level runtime responsible for creating, starting, monitoring, and terminating a container. This contract describes the bundle, the `config.json` configuration file, the process to run, the root filesystem, isolation settings, and resources. Thanks to a shared standard, tools that generate bundles and compatible runtimes can interoperate without depending on a single vendor's proprietary interface.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. The OCI Runtime Spec connects those pieces at runtime: it specifies how the runtime sets up the container environment and process. Understanding this configuration clarifies exactly which user, command, environment variables, filesystem, and resource limits an application will run with.

### 1. Where Does the OCI Runtime Spec Fit in the OCI Ecosystem?

The Open Container Initiative (OCI) maintains open specifications to standardize key parts of the container ecosystem. Three commonly referenced specifications address distinct layers of work:

| Specification | Primary Scope | Question Answered |
|---|---|---|
| OCI Image Specification | Image structure, manifest, config, and layers | How is an image packaged and described? |
| OCI Distribution Specification | Protocol for distributing images via registries | How do clients exchange manifests and blobs with a registry? |
| OCI Runtime Specification | Bundle and runtime behavior when creating, running, and terminating containers | How must the runtime set up the container and process? |

A typical workflow starts by building an image per the Image Spec and pushing it to a registry per the Distribution Spec. A high-level tool such as a container engine or workload manager pulls the image, prepares the root filesystem, accepts deployment configuration, and generates an OCI bundle. An OCI-compatible runtime reads the bundle and executes the container lifecycle.

`runc` is an example of a low-level runtime implementing the OCI Runtime Spec. High-level tools such as Docker Engine, `containerd`, or CRI-O handle additional responsibilities like image management, workload lifecycle, networking, storage, and platform integration. Depending on the architecture, they may invoke the runtime directly or through a shim layer. The OCI Runtime Spec does not mandate a specific CLI, nor does it define how registries, schedulers, or network plugins work as a whole.

### 2. Bundle: The Runtime's Input

According to the OCI Runtime Spec, a *runtime bundle* is a directory containing at least the `config.json` file and the container's root filesystem. Illustrative structure:

```text
api-bundle/
├── config.json
└── rootfs/
    ├── app/
    │   └── api
    ├── etc/
    ├── proc/
    ├── dev/
    └── usr/
```

`rootfs` holds the filesystem tree seen by the container process after the runtime sets up the root filesystem. This directory is typically created from image layers. `config.json` describes the specification version, process, root filesystem, mounts, hostname, and platform-dependent settings. `root.path` is resolved relative to the bundle if a relative path is used, so the runtime must be invoked with the proper bundle.

These two components have distinct roles:

- `rootfs` provides the program, libraries, default configuration files, and directories used by the process.
- `config.json` instructs the runtime on how to assemble the execution environment from `rootfs` and how to launch the process.

The runtime does not necessarily pull images from a registry or unpack layers itself. That is normally the job of the engine or image management component before calling the runtime. Therefore, a bundle must point to an already prepared `rootfs` and must contain the mount points required by the configuration.

### 3. Process Configuration in `config.json`

The `process` field describes the program the runtime must run and that program's environment. Common fields include:

| Field | Meaning | Configuration Notes |
|---|---|---|
| `terminal` | Whether to allocate a pseudo-terminal for the process | Background services usually do not need a terminal; interactive shells may need one |
| `user` | UID, GID, and additional groups for the process | Prefer a non-root account and ensure appropriate read/write permissions in rootfs |
| `args` | Argument array passed to the program; the first element is the executable | Use array form to avoid depending on shell string parsing |
| `env` | List of environment variables formatted as `KEY=VALUE` | Do not bake static secrets into images or publicly stored config files |
| `cwd` | Current working directory | Directory must exist and be accessible inside rootfs |
| `capabilities` | Linux capabilities granted to the process | Grant only the privileges genuinely needed |
| `rlimits` | Process resource limits via the rlimit mechanism | Choose values suitable for open files, process counts, and workload |
| `noNewPrivileges` | Prevents the process from gaining additional privileges across subsequent executions | Should generally be enabled if the application is compatible |

The example below illustrates the core configuration for an API running with UID/GID 10001 in `/app`. This is a simplified educational configuration; a real bundle must also ensure appropriate `rootfs`, mount points, devices, permissions, and platform settings.

```json
{
  "ociVersion": "1.0.2",
  "process": {
    "terminal": false,
    "user": {
      "uid": 10001,
      "gid": 10001,
      "additionalGids": []
    },
    "args": ["/app/api", "--port", "8080"],
    "env": [
      "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
      "APP_ENV=production"
    ],
    "cwd": "/app",
    "noNewPrivileges": true,
    "capabilities": {
      "bounding": [],
      "effective": [],
      "inheritable": [],
      "permitted": [],
      "ambient": []
    },
    "rlimits": [
      {
        "type": "RLIMIT_NOFILE",
        "hard": 1024,
        "soft": 1024
      }
    ]
  },
  "root": {
    "path": "rootfs",
    "readonly": true
  },
  "hostname": "api-container",
  "mounts": [
    {
      "destination": "/proc",
      "type": "proc",
      "source": "proc",
      "options": ["nosuid", "noexec", "nodev"]
    },
    {
      "destination": "/dev",
      "type": "tmpfs",
      "source": "tmpfs",
      "options": ["nosuid", "strictatime", "mode=755", "size=65536k"]
    }
  ],
  "linux": {
    "namespaces": [
      { "type": "pid" },
      { "type": "network" },
      { "type": "ipc" },
      { "type": "uts" },
      { "type": "mount" },
      { "type": "cgroup" }
    ],
    "resources": {
      "memory": { "limit": 268435456 },
      "cpu": { "shares": 512 },
      "pids": { "limit": 128 }
    },
    "maskedPaths": ["/proc/kcore", "/proc/keys"],
    "readonlyPaths": ["/proc/sys", "/proc/sysrq-trigger"]
  }
}
```

Several points to read carefully in the example:

- `ociVersion` declares the Runtime Spec version used by the bundle. The version must be supported by the runtime; do not copy a version value blindly without checking the target runtime.
- `args` is an argument array for process execution. If a shell is needed, declare the shell and commands as separate arguments; the runtime does not interpret `args` as a shell command string by default.
- `env` is the environment the process receives on startup. Sensitive values should be supplied via secret mechanisms or controlled deployment environments.
- `root.readonly` requests the root filesystem in read-only mode. Applications that need to write data must have dedicated writable mounts for those exact paths.
- The `/proc` and `/dev` mounts are part of the filesystem environment. Target mount points must exist in `rootfs`, and depending on the workload, additional devices or mounts may be needed.
- Empty capability arrays indicate the example grants no extra Linux capabilities to the process. If an application requires a specific privilege, add only the needed capability and review all sets: bounding, effective, permitted, inheritable, and ambient.
- `resources` configures Linux platform resource limits. The values in the example are illustrative; measure load and verify how the runtime maps them to cgroups on the host.

### 4. Process Isolation Using Namespaces

The `linux.namespaces` section specifies which namespaces the runtime must create or join for the container. A namespace provides an isolated view of a kernel resource group. Common types include:

| Namespace | Isolated Scope | Impact on Process |
|---|---|---|
| `pid` | Process ID space | Processes in the container have their own PID tree; the first process typically sees itself as PID 1 |
| `network` | Network devices, addresses, routes, and network namespace sockets | Container can have its own network stack; another component must configure interfaces and connectivity |
| `mount` | Mount point list | Container has its own mount tree per runtime configuration |
| `uts` | Hostname and domain name | Allows setting a dedicated hostname for the container |
| `ipc` | System V IPC and POSIX message queues | Reduces IPC sharing outside the configured scope |
| `user` | UID/GID mapping between inside and outside the namespace | Can let a process appear as UID 0 inside while mapping to an unprivileged UID on the host |
| `cgroup` | View of the cgroup hierarchy | Process sees a cgroup view according to the configured namespace |
| `time` | Certain kernel clocks | Allows configuring a separate time view in supported scenarios |

Not every container needs to create its own namespace of every type. If a namespace is omitted, behavior depends on defaults and how the runtime invokes the OS; inspect the full config and runtime documentation to know which resources the container shares with the host or other containers. Sharing a namespace can be intentional—such as sharing a network namespace across related containers—but reduces isolation in that scope.

With user namespaces, the `uidMappings` and `gidMappings` fields in the Linux configuration map IDs inside the container to IDs on the host. This technique supports rootless containers and reduces process privileges as seen from the host. Usage must be compatible with the kernel, runtime, subordinate UID/GID allocations, and filesystem permissions.

Namespaces create boundaries around resource visibility, but do not set CPU or memory limits on their own. That is the job of cgroups and related resource settings.

### 5. Resource Limits Using cgroups

The OCI Runtime Spec describes resource requirements under `linux.resources`. The runtime translates these values into cgroup configurations appropriate for the host system. Common limit groups include:

- **CPU:** `shares` expresses relative weight when workloads contend for CPU; `quota` and `period` can cap CPU time within a period. Relative weight is not a guaranteed fixed amount of CPU.
- **Memory:** `limit` sets the memory threshold. If the container exceeds it, the kernel may invoke out-of-memory handling and terminate processes according to system policy.
- **PIDs:** `limit` caps the number of processes or tasks a workload can create, helping contain runaway process creation bugs.
- **Block I/O:** Per-device I/O limits or weights can be configured when supported by the runtime and kernel.
- **HugeTLB and other resources:** Can be configured when applications and platforms have specific needs.

The example in `config.json` sets a memory limit of roughly 256 MiB, CPU shares of 512, and a maximum of 128 PIDs. CPU shares are a relative weight, so you cannot conclude the container is allocated half a CPU from this value alone. Limits should be designed based on load metrics, burst patterns, and latency requirements.

If the memory limit is set too low, the application may be OOM-killed even while the host still has free memory. If CPU quota is too tight, processes can experience throttling and increased latency. A PID limit that is too low can prevent workers or subprocesses from starting. Therefore, resource configuration should be paired with metrics, alerting, and load testing.

### 6. Mounts, Filesystems, and Security Boundaries

`mounts` describes filesystems to attach into the container. Each entry typically has `destination`, `type`, `source`, and `options`. The runtime uses these details to establish mounts inside the mount namespace.

Mount options can substantially alter process privileges:

- `ro` makes the mount read-only; `rw` allows writes if the underlying filesystem and permissions permit.
- `nosuid` prevents set-user-ID/set-group-ID bits from taking effect through the mount.
- `nodev` prevents interpreting special device files on the mount as device nodes.
- `noexec` blocks executing files directly from the mount under Linux mount semantics.
- `rbind` mounts submounts inside a bind mount using recursive bind semantics.

Avoid bind-mounting entire sensitive host directories into a container. Expose only required paths, restrict write access, and prefer read-only mounts. For the root filesystem, read-only mode curbs unexpected modifications; temporary, cache, or persistent data directories should be provided via dedicated mounts with clear storage policies.

The `maskedPaths` and `readonlyPaths` fields in the Linux section hide or mark read-only certain sensitive paths inside `rootfs`. This configuration complements namespaces and mounts; it does not replace running as a low-privilege user, restricting capabilities, seccomp, and access control mechanisms like SELinux or AppArmor where supported by the platform.

### 7. Container Lifecycle per the Runtime

The OCI Runtime Spec defines lifecycle operations so tools invoking a runtime can manage containers in a clear sequence. With a runtime like `runc`, common commands correspond to these phases:

1. **Prepare bundle:** the engine prepares `rootfs` and `config.json` in a bundle directory.
2. **Create:** the runtime creates container state, sets up required resources, and prepares the process without starting the application process yet.
3. **Start:** the runtime starts the process declared in `process.args`.
4. **State:** tools can query container state to see whether it is created, running, or stopped.
5. **Kill:** sends a signal to the container process, such as `TERM`, requesting graceful termination; stronger signals can be used if necessary.
6. **Delete:** deletes the container's runtime state after the process has exited and cleanup conditions are satisfied.

Example of manual operations with `runc` assuming the bundle is prepared and `config.json` is valid:

```bash
cd api-bundle

# Create the container without starting the application process yet
sudo runc create api-01

# Inspect container state
sudo runc state api-01

# Start the process in process.args
sudo runc start api-01

# Request graceful application termination
sudo runc kill api-01 TERM

# Delete runtime state after the container has stopped
sudo runc delete api-01
```

In real environments, an engine normally manages these steps on the operator's behalf. Avoid deleting state while a container is still running; handle processes and resources in lifecycle order. Exact commands and flags may vary by runtime version, since the OCI Runtime Spec defines standard behavior rather than mandating a single CLI.

### 8. Hooks and Integration with Container Management Tools

The Runtime Spec supports hooks so management components can perform actions at specific lifecycle milestones. Milestones can include `createRuntime`, `createContainer`, `startContainer`, `poststart`, and `poststop`; some legacy configurations also include `prestart`. A hook declares the program to invoke along with arguments, environment, and related details per the specification version's schema.

Hooks can be used for system integration or auxiliary tasks in controlled environments. Because hooks run programs in the host/runtime context, executable paths, access permissions, and config contents must be trusted. A failing hook can break lifecycle operations or leave state requiring cleanup; do not use hooks to replace dedicated networking, storage, or configuration management interfaces.

An engine typically receives requests from a CLI, API, or orchestrator, then prepares the bundle and invokes the runtime. Depending on the platform, a network plugin may create veth pairs, configure bridges, assign IP addresses, and set up routes after the network namespace is created. The Runtime Spec provides integration points and describes namespaces, without dictating cluster-wide IP allocation or network policies.

### 9. From Deployment Requirements to Process Configuration

When designing `config.json`, translate application requirements into concrete fields. For example, for a background API:

| Requirement | Configuration Decision |
|---|---|
| Run API on port 8080 | `process.args` includes the command and `--port 8080` arguments |
| No interactive terminal needed | Set `process.terminal` to `false` |
| Do not run as root | Set an application UID/GID in `process.user`, prepare matching permissions in `rootfs` |
| Read-only application binaries | Use a read-only root filesystem and separate mounts for writable data |
| No extra kernel privileges needed | Keep `process.capabilities` sets minimal |
| Prevent self-privilege escalation | Enable `process.noNewPrivileges` if compatible |
| Separate process and network views | Configure `pid` and `network` namespaces per deployment architecture |
| Limit memory and process count | Set `linux.resources.memory` and `linux.resources.pids` |
| Collect logs via platform | Log to stdout/stderr or integrate per engine and platform conventions |

The container's main process must handle stop signals properly. On Linux, the first process in a PID namespace typically receives PID 1 and is responsible for signal handling and reaping exited child processes. If an application uses a shell wrapper or spawns multiple child processes, ensure signals are forwarded and zombie processes are reaped; a lightweight init process can be used when a workload needs that behavior. Service applications should generally run in the foreground so the runtime and engine track process state accurately.

### 10. Common Configuration Errors

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Runtime cannot read bundle | Runtime invoked in wrong directory or missing `config.json` | Check bundle path, read permissions, and directory layout |
| Executable not found | Wrong `process.args[0]` or missing file in `rootfs` | Check path inside `rootfs`, execute permissions, and dynamic libraries |
| Process fails to start | `cwd` does not exist, UID/GID lacks permissions, or missing env | Check `cwd`, `user`, `env`, and filesystem permissions |
| Application cannot write data | Root filesystem or mount is read-only | Provide a writable mount for the specific data directory and verify owner/group |
| Cannot bind or open port | Network namespace unconfigured, port unpublished, or missing required capability | Check network namespace, engine network settings, and low-port bind privileges |
| Container killed for out of memory | Memory limit too low or application memory spike | Inspect metrics, kernel logs, and adjust limits after testing |
| Does not stop cleanly | PID 1 ignores signals or wrapper does not forward signals | Check entrypoint, signal handling, and graceful shutdown timeout |
| Runtime rejects configuration | Unsupported `ociVersion` or config field | Cross-check schema/Runtime Spec version implemented by the runtime |

When troubleshooting, separate configuration parsing errors from process startup errors and post-startup runtime errors. Inspect runtime error messages, container state, process logs, and host events to pinpoint the failing stage.

### 11. Principles for Secure and Operable Configuration

- Declare an `ociVersion` matching the deployed runtime version; manage `config.json` as part of deployment artifacts and review changes under control.
- Run processes with an unprivileged UID/GID, grant minimal capabilities, and enable `noNewPrivileges` when supported by the application.
- Bind-mount only required paths; use read-only `rootfs` and separate data mounts with least privilege.
- Configure namespaces to isolate processes, networking, mounts, and required resources; consider user namespaces for rootless models.
- Set cgroup limits from real measurements, monitor CPU, memory, PIDs, and I/O, and test behavior when limits are reached.
- Never embed passwords, tokens, or private keys in images or configs stored in source repositories; inject secrets via secured deployment mechanisms.
- Ensure the main process runs in the foreground, handles stop signals, and reaps child processes properly.
- Rely on logs, metrics, health checks, and runtime state for diagnostics rather than manual filesystem access to ephemeral containers.

The OCI Runtime Spec establishes a standard interface for turning deployment descriptions into concrete execution environments. By reading `config.json`, bundles, and the runtime lifecycle, operators can trace from application requirements straight to the actual process, filesystem, namespaces, resource limits, and security policies enforced on a container.
