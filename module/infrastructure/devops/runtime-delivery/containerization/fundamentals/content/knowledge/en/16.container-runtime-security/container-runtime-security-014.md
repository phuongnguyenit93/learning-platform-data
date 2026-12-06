# Container Runtime Security and Privilege Reduction

## Verifying Actual Security Configuration with Inspect Before Deployment

Compose files, Dockerfiles, and run commands describe intended configuration, yet the created container is the actual object where Docker Engine stores configuration to hand off to the runtime. Before promoting an image to a deployment environment, verify the user, capabilities, privileged mode, security options, namespaces, mounts, and devices on the created container. `docker inspect` exposes the container configuration recorded by the daemon; this output helps catch mismatches between intended and applied configurations.

`docker inspect` does not by itself prove that every protection layer is enforced properly by the kernel. Some fields are declarative configuration, some reflect runtime state, while effective states such as process capabilities, `NoNewPrivs`, seccomp mode, and LSM labels must be checked once the container is running in a test environment. A solid workflow combines checking resolved Compose config, inspecting the created container before starting it, and verifying the actual process in staging prior to promotion.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Checking security settings with `inspect` verifies runtime privilege-reduction layers before release, preventing misconfigurations such as `privileged`, host namespaces, or sensitive bind mounts from reaching production.

### 1. Why Inspect the Created Container Configuration?

A Compose file may declare `user: "10001:10001"`, `read_only: true`, and `cap_drop: ["ALL"]`, yet the running container could have been created from a different file, a different project override, different variable interpolation, or an outdated config version. Reading source files alone does not tell you what values the current container was created with.

Common reasons actual configuration diverges from expectations:

- Compose merges multiple `-f` files in order; later files can override earlier ones.
- Shell environment variables or `.env` alter interpolated values.
- Containers were not recreated after editing YAML.
- Manual `docker run` commands created containers outside the Compose project.
- Deployment pipelines used a different image tag or digest.
- Staging/production overrides added capabilities, mounts, or namespace sharing.
- The daemon has different user namespace, seccomp, AppArmor, or SELinux settings from the developer workstation.

Therefore, pre-deployment checks should answer three questions:

1. Does the declared configuration after merging/interpolation meet policy?
2. Does the container object created by Docker Engine record the intended security attributes?
3. When running on the target host, does the process have the right identity and security state?

### 2. Three-Layer Verification Workflow

```mermaid
flowchart TD
    A[Dockerfile + Compose + deployment inputs] --> B[Compose config validation]
    B --> C{Declared config passes policy?}
    C -->|No| X[Stop pipeline and fix config]
    C -->|Yes| D[Compose create: create container without starting]
    D --> E[docker inspect container object]
    E --> F{User, caps, namespaces, mounts, devices pass?}
    F -->|No| X
    F -->|Yes| G[Run in staging]
    G --> H[Check /proc, LSM, seccomp, and actual mounts]
    H --> I{Runtime enforcement passes?}
    I -->|No| X
    I -->|Yes| J[Allow promote per release process]
```

The first layer checks resolved configuration. The second layer inspects the container object created by the daemon. The third layer requires a running process to verify kernel state. If you only need to check configuration before startup, `docker compose create` creates the container without launching the process; to read `/proc/1/status` or LSM contexts, run the container in a controlled test environment.

### 3. Validating Resolved Compose Configuration

Before creating containers, validate the Compose file:

```bash
# Check syntax and validity without printing configuration
docker compose config --quiet

# List services after parsing
docker compose config --services

# List containers currently belonging to the project
docker compose ps --all
```

`docker compose config` merges Compose files, applies overrides, and interpolates variables. This step is useful for catching YAML errors, missing required variables, and invalid service settings.

`docker compose config` is not safe to print verbatim into public logs. If environment variables hold passwords, tokens, or connection strings, the resolved output may expose those values. In pipelines, prefer `--quiet` for validation; if you must inspect contents, do so in a controlled environment and never store unredacted artifacts/logs.

### 4. Creating Containers to Inspect Before Start

With Compose, `create` creates the container for a service without starting its process:

```bash
docker compose create api

# Retrieve the service's container ID
docker compose ps -aq api
```

Capture the ID into a shell variable and inspect it:

```bash
CID=$(docker compose ps -aq api | head -n 1)
test -n "$CID" || { echo "container api was not created" >&2; exit 1; }

docker inspect "$CID"
```

In automated security checks, avoid printing the entire inspect JSON to logs because the container object may contain sensitive environment variables, commands, or metadata. Use `--format` to extract only the fields under evaluation. If you need to inspect an image without creating a container, `docker image inspect` shows image metadata such as `Config.User`, but image inspect does not replace container inspect because runtime attributes like capabilities, mounts, and namespaces live in the container configuration.

If deployment uses `docker run` instead of Compose, use `docker create` with the exact intended flags and inspect the container ID before starting. Ensure the check command and deployment command use identical parameters; otherwise, inspection results will not represent production configuration.

### 5. Checking User and UID/GID

The `.Config.User` field shows the user configured for the container process. Example:

```bash
docker inspect --format 'ConfiguredUser={{.Config.User}}' "$CID"
```

Expected values might be `10001:10001`, `app`, or a non-root user created in the image. If the value is empty, do not automatically conclude whether the process is root or non-root without checking the image's user configuration:

```bash
IMAGE=$(docker inspect --format '{{.Config.Image}}' "$CID")
docker image inspect --format 'Image={{.Id}} DefaultUser={{.Config.User}} RepoDigests={{json .RepoDigests}}' "$IMAGE"
```

If neither container config nor image default user specifies a user, the process normally runs as UID 0 inside the container. Deployment policies should require an unprivileged user unless an exception is approved.

Do not use `docker inspect` to infer host UIDs solely from `.Config.User`. When user namespace mapping is enabled, container UIDs can map to subordinate UIDs/GIDs on the host. Check `UsernsMode`, daemon settings, and `/proc/<pid>/uid_map` when the container runs.

### 6. Checking Privileged Mode and Linux Capabilities

`HostConfig.Privileged` must be `false` for standard application workloads. Check:

```bash
docker inspect --format \
  'Privileged={{.HostConfig.Privileged}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' \
  "$CID"
```

Least-privilege policies typically require:

- `Privileged=false`.
- Dropping unnecessary capabilities; for example using `cap_drop: ["ALL"]` and adding back only evaluated specific capabilities.
- No `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_SYS_PTRACE`, or other broad capabilities without clear workload justification.
- Every added capability has a documented purpose, owner, and approval.

Compose config example:

```yaml
services:
  api:
    image: example/api:1.0
    user: "10001:10001"
    privileged: false
    cap_drop:
      - ALL
    cap_add: []
```

`CapDrop` and `CapAdd` reflect the container configuration stored by the daemon. To verify effective capabilities of a running process, read `CapEff` in `/proc/<pid>/status` or `/proc/1/status` from inside the container. `docker inspect` alone does not show the final capability bitmask after the kernel applies all policy layers.

### 7. Checking Security Options: no-new-privileges, Seccomp, and LSMs

Inspect configured security options:

```bash
docker inspect --format \
  'SecurityOpt={{json .HostConfig.SecurityOpt}} AppArmor={{.AppArmorProfile}} ProcessLabel={{.ProcessLabel}} MountLabel={{.MountLabel}}' \
  "$CID"
```

Items to review:

- `no-new-privileges:true`: prevents the process from gaining privileges via certain mechanisms when executing other programs.
- `seccomp=...`: system call filtering profile. If no custom profile is declared, Docker on Linux typically applies the default profile unless daemon/runtime settings alter it.
- `apparmor=...`: AppArmor profile if supported by the host and applied by policy.
- SELinux labels: `ProcessLabel` and `MountLabel` can show runtime labels attached to the process/mounts when SELinux is enabled.

Do not interpret `SecurityOpt=[]` as "seccomp disabled." Docker can apply the default seccomp profile without recording an explicit option in the container object. Likewise, AppArmor/SELinux depend on host and runtime; inspect actual profiles/labels and audit logs during staging verification.

Compose example:

```yaml
services:
  api:
    image: example/api:1.0
    security_opt:
      - no-new-privileges:true
      - seccomp=./security/api-seccomp.json
      - apparmor=docker-default
```

Use only custom seccomp profiles tested with the target workload and runtime. AppArmor profile names and availability vary by distro and host configuration; do not assume `docker-default` exists identically on every platform.

### 8. Checking Read-Only Root Filesystem

`HostConfig.ReadonlyRootfs` reflects whether the container's root filesystem is configured as read-only:

```bash
docker inspect --format 'ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' "$CID"
```

For applications capable of running read-only, the expected value is `true`. Paths needing writes should be given dedicated mounts with narrow scope, such as `tmpfs` for `/tmp` or a volume for `/var/lib/app`.

Compose example:

```yaml
services:
  api:
    image: example/api:1.0
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: volume
        source: api-data
        target: /var/lib/api

volumes:
  api-data: {}
```

A read-only root filesystem does not make volumes or `tmpfs` read-only. Inspect each mount separately to confirm only paths needing writes have write permissions.

### 9. Checking Mounts and Detecting Sensitive Host Paths

`docker inspect` provides the actual mount list in `.Mounts`. Important fields include `Type`, `Source`, `Destination`, `Mode`, `RW`, and `Propagation`:

```bash
docker inspect --format '{{range .Mounts}}{{printf "type=%s source=%s destination=%s rw=%v propagation=%s\\n" .Type .Source .Destination .RW .Propagation}}{{end}}' "$CID"
```

Review each mount:

- Is `Source` an approved directory/file?
- Is `Destination` narrow and fit for purpose?
- Is `RW=false` if the application only needs read access?
- Are `/`, `/etc`, `/root`, `/home`, SSH directories, Docker `data-root`, or system directories mounted?
- Is `/var/run/docker.sock` or another administrative socket mounted?
- Does a mount overlay an application directory and obscure necessary files?
- Is the propagation mode broader than needed?

Mounting a rootful Docker socket usually grants extensive control over the Docker daemon and must be treated as host administrative privileges. A read-write bind mount to a sensitive directory can also let a container alter host data even if the container runs as non-root.

To quickly check mounts configured read-write:

```bash
docker inspect --format '{{range .Mounts}}{{if .RW}}{{printf "RW %s -> %s\\n" .Source .Destination}}{{end}}{{end}}' "$CID"
```

An `RW` entry is not automatically an error; application data volumes may require writes. What matters is whether the source, destination, permissions, and purpose belong to an approved allowlist.

### 10. Checking Devices and Device Requests

Ordinary application containers should not be granted host devices without a requirement. Check:

```bash
docker inspect --format \
  'Devices={{json .HostConfig.Devices}} DeviceRequests={{json .HostConfig.DeviceRequests}}' \
  "$CID"
```

`Devices` lists explicit device mappings; `DeviceRequests` is commonly used for device requests like GPUs via runtimes/plugins. Verify each device has the right major/minor numbers, read/write/`mknod` permissions, and purpose. Do not grant all of `/dev` or enable `privileged` to solve device errors.

If a workload needs a GPU, verify device request configuration, runtime/toolkit, and host policy. `docker inspect` shows what the container requests, while actual device availability must be verified in staging with corresponding runtime/vendor tools.

### 11. Checking Namespace Modes and User Namespaces

Important namespace fields in `HostConfig` include:

```bash
docker inspect --format \
  'UsernsMode={{.HostConfig.UsernsMode}} PidMode={{.HostConfig.PidMode}} IpcMode={{.HostConfig.IpcMode}} NetworkMode={{.HostConfig.NetworkMode}} CgroupnsMode={{.HostConfig.CgroupnsMode}}' \
  "$CID"
```

For standard workloads:

- Avoid `PidMode=host` because the container shares the host PID namespace.
- Avoid `IpcMode=host` unless sharing IPC with the host is required.
- Avoid `NetworkMode=host` unless direct use of the host network namespace is required.
- Confirm user namespace mapping per daemon policy; an empty `UsernsMode` does not necessarily mean mapping is off, since the daemon may enable `userns-remap` by default.
- Cgroup namespaces and default modes depend on kernel/runtime; do not infer solely from an empty field.

A container may have `NetworkMode` set to a user-defined bridge network name rather than the string `bridge`. Identify the actual mode and inspect network attachments when needed; do not treat every non-`host` value as identical.

### 12. Checking Image Identity and Default User

Runtime security also depends on the deployed image. Verify the image ID/digest and default user:

```bash
IMAGE=$(docker inspect --format '{{.Image}}' "$CID")
docker image inspect --format \
  'Id={{.Id}} User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} RepoDigests={{json .RepoDigests}}' \
  "$IMAGE"
```

Image ID is a local content identifier; `RepoDigests` helps identify the registry digest if the image was pulled by digest. In production pipelines, pin images by digest or verify signed/attested digests per supply-chain policy. Do not rely solely on mutable tags like `latest`.

Do not print all of `.Config.Env` because image/container metadata can hold sensitive variables. Likewise, do not print command lines containing tokens directly into audit output. If entrypoints/commands carry credentials, migrate them to secret files/providers and avoid verbatim logging.

### 13. Auditing Runtime Configuration with One Selective Inspect Command

You can extract a key set of fields without dumping the entire inspect JSON:

```bash
docker inspect --format '
Name={{.Name}}
Image={{.Config.Image}}
User={{.Config.User}}
Privileged={{.HostConfig.Privileged}}
ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}
CapAdd={{json .HostConfig.CapAdd}}
CapDrop={{json .HostConfig.CapDrop}}
SecurityOpt={{json .HostConfig.SecurityOpt}}
UsernsMode={{.HostConfig.UsernsMode}}
PidMode={{.HostConfig.PidMode}}
IpcMode={{.HostConfig.IpcMode}}
NetworkMode={{.HostConfig.NetworkMode}}
Devices={{json .HostConfig.Devices}}
Mounts={{json .Mounts}}
' "$CID"
```

This is a starting point for operators; for automated auditing, convert output into JSON filtered by an allowlist schema and evaluate it with a policy engine. Avoid exporting `Config.Env`, labels, or full commands if they may contain secrets.

### 14. Example Pre-Deployment Check Policy

A baseline policy for an API service might require:

| Check | Expected Condition | Action on Failure |
|---|---|---|
| User | Non-root explicitly specified | Block release, require UID/GID declaration |
| Privileged | `false` | Block release |
| Capabilities | No capabilities added outside allowlist; unneeded ones dropped | Block or require exception approval |
| No-new-privileges | Enabled | Block or require justification |
| Seccomp | Approved default or custom profile | Block if `unconfined` without exception |
| AppArmor/SELinux | Profile/label per host policy | Warn or block depending on environment |
| Root filesystem | Read-only if supported by workload | Require dedicated writable path mounts |
| Namespaces | No host PID/IPC/network sharing outside allowlist | Block release |
| Mounts | No sensitive host paths/sockets outside allowlist | Block release |
| Devices | Approved devices only | Block release |
| Image | Approved digest | Block release |

Policies should accommodate legitimate exceptions, such as host monitoring agents or network appliances with specialized needs. Exceptions should be scoped to a service, environment, owner, and expiration date; never turn them into module-wide defaults.

### 15. Verifying Actual Configuration Once the Container Runs in Staging

A created-but-unstarted container lets you inspect Docker configuration, yet lacks a PID for reading kernel process state. Once running in staging, retrieve the PID and check:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' "$CID")
test "$PID" -gt 0 || { echo "container is not running" >&2; exit 1; }

# On Linux host: UID/GID, capabilities, no_new_privs, and seccomp mode
grep -E '^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):' "/proc/$PID/status"

# Process UID mapping
cat "/proc/$PID/uid_map"
cat "/proc/$PID/gid_map"

# LSM context if provided by the host
cat "/proc/$PID/attr/current"
```

In `/proc/<pid>/status`, `NoNewPrivs: 1` indicates the `no-new-privileges` flag is enabled for the process; `Seccomp: 2` indicates the process is in seccomp filter mode, though it does not name the profile. `CapEff` is the effective capability bitmask. `/proc/<pid>/attr/current` can show the AppArmor profile or SELinux context depending on the LSM/host.

These commands require appropriate read permissions on the host and must run on the Linux host where the container executes. Docker Desktop runs Linux containers inside a VM; `/proc` on a Windows host does not represent processes inside the Linux VM. In such environments, use supported checks inside the VM/runtime or a Linux staging host.

### 16. Verifying Read-Only Mounts and Actual Filesystem

`ReadonlyRootfs=true` indicates Docker configured the root filesystem as read-only. While the container runs, you can verify mount options inside the mount namespace:

```bash
docker exec api sh -c 'grep -E " / | /app | /tmp " /proc/self/mountinfo'
```

`mountinfo` has a complex format; `ro`/`rw` options appear in both mount options and superblock options fields. Do not grep an arbitrary string and conclude the whole filesystem is read-only. Cross-check `docker inspect .Mounts`, rootfs settings, and the actual mount table.

A controlled file-write test can confirm that paths meant to be immutable truly reject writes. Perform this only in staging and test directories; never create test files or modify data in production without a plan.

### 17. Distinguishing Declarative Config, Daemon Config, and Kernel State

Several fields cannot be interpreted in isolation:

| Layer | Inspection Source | Examples |
|---|---|---|
| Image | `docker image inspect` | Default user, entrypoint, image ID/digest |
| Compose/deployment input | `docker compose config --quiet` and resolved files in a controlled environment | User, `cap_drop`, mounts, `security_opt` |
| Container object | `docker inspect` | `.Config.User`, `.HostConfig.Privileged`, `.Mounts`, namespace modes |
| Daemon/host | `docker info`, daemon config, kernel/LSM state | Rootless, `userns-remap`, default seccomp, AppArmor/SELinux support |
| Process runtime | `/proc/<pid>/status`, `uid_map`, `attr/current` | UID, effective capabilities, `no_new_privs`, seccomp mode, LSM label |

For example, an empty `SecurityOpt` in container inspect does not prove seccomp is disabled, because the daemon may apply a default profile. An empty `UsernsMode` likewise does not prove user namespace remapping is inactive if the daemon enables it by default. Combine container inspect with daemon configuration and process state.

### 18. Storing Audit Results Without Exposing Sensitive Data

Security check results are commonly stored in CI artifacts, tickets, or compliance systems. Store only necessary fields:

- Container/service name, image digest, environment, and timestamp.
- Pass/fail results per policy ID.
- User, privileged state, capability allowlist, security options, and namespace modes.
- Filtered mount list containing type, destination, `RW`, and source classification; mask or normalize sensitive paths if needed.
- Device requests and approved exceptions.
- Docker Engine/Compose versions and host details needed for reproducibility.

Do not store raw `docker inspect` output if `.Config.Env`, commands, labels, or mount sources could contain credentials, tokens, customer data, or sensitive paths. Never log secret values merely to prove a secret was configured; store `present` status, secret references, or version IDs per policy.

### 19. Compose Example with Privilege-Reduction Configuration

The example below illustrates a standard API service running non-root, read-only rootfs, dropped capabilities, and without sharing host namespaces:

```yaml
services:
  api:
    image: registry.example.com/orders/api@sha256:REPLACE_WITH_APPROVED_DIGEST
    user: "10001:10001"
    privileged: false
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=64m
    volumes:
      - type: volume
        source: api-data
        target: /var/lib/api
    ports:
      - "127.0.0.1:8080:8080"
    restart: unless-stopped

volumes:
  api-data: {}
```

The digest in the example is a placeholder and must be replaced with an actual approved digest. The service declares no `network_mode: host`, `pid: host`, `ipc: host`, `devices`, or Docker socket mounts. The writable volume is attached only to the needed data directory. Depending on the application, specific capabilities or other mounts may be required; every exception must be justified and tested.

Create the container and inspect before starting:

```bash
docker compose config --quiet
docker compose create api
CID=$(docker compose ps -aq api | head -n 1)

docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} Readonly={{.HostConfig.ReadonlyRootfs}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}} Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Network={{.HostConfig.NetworkMode}}' \
  "$CID"

docker inspect --format '{{range .Mounts}}{{printf "%s %s -> %s rw=%v\\n" .Type .Source .Destination .RW}}{{end}}' "$CID"
```

If the configuration passes policy, run in staging, verify process state, and test application functionality. Only after confirming image digest, runtime settings, and policy results should the pipeline promote per the release process.

### 20. Common Mistakes When Auditing with Inspect

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Compose file has non-root `user`, yet inspect shows empty user | Stale container or unexpected image default user | Recreate container and inspect image config too |
| `SecurityOpt=[]` interpreted as seccomp disabled | Docker may apply default seccomp without an explicit option | Check daemon defaults and `/proc/<pid>/status` |
| Empty `UsernsMode` interpreted as unremapped | Daemon may enable `userns-remap` by default | Check `docker info`, daemon config, and UID map |
| `CapDrop` missing `ALL` | Compose merge/override dropped policy | Check `docker compose config` and container inspect |
| Mount source unexpectedly points to a host path | Override file or wrong variable interpolation | Audit `.Mounts`, source allowlist, and deployment variables |
| `ReadonlyRootfs=false` despite `read_only` in YAML | Container created from old config or different run command | Recreate and inspect the new container |
| Container unexpectedly `privileged` | Override or deployment parameter enabled privileged | Block release and trace config origin |
| Cannot read `/proc/<pid>` from Windows host | Container runs in Docker Desktop's Linux VM | Inspect from Linux VM/staging host or runtime-supported interface |
| Inspect output leaks credentials | Dumping full JSON or `.Config.Env` | Use allowlisted format templates and redaction |
| Inspect configuration looks right, yet behavior fails | Host policy/runtime/LSM or kernel state differs from expected | Check process state, audit logs, and host configuration |

### 21. Pre-Deployment Checklist

- [ ] `docker compose config --quiet` succeeds with the target environment's exact files and variables.
- [ ] Image is pinned by an approved digest.
- [ ] Container user is a non-root UID/GID per policy.
- [ ] `Privileged=false`.
- [ ] Capabilities include only required rights; unneeded capabilities are dropped.
- [ ] `no-new-privileges` is enabled.
- [ ] Seccomp profile is not set to `unconfined`; default/custom profile is identified.
- [ ] AppArmor/SELinux policies and labels suit the host.
- [ ] Root filesystem is read-only if supported by the workload.
- [ ] Mount source/destination/`RW` are reviewed; no host paths or Docker sockets outside allowlist.
- [ ] `Devices` and `DeviceRequests` include only approved devices.
- [ ] No host PID/IPC/network namespace sharing outside approved exceptions.
- [ ] User namespace/rootless mode is clearly verified from container and daemon.
- [ ] Container object is created and inspected prior to start.
- [ ] Runtime process in staging is checked for UID, capabilities, `no-new-privileges`, seccomp, and LSM state.
- [ ] Audit output contains no environment dumps, tokens, or secrets.
- [ ] Policy results are stored alongside image digest, environment, and check timestamp.

`docker inspect` confirms the configuration Docker Engine stored for the container: user, privileged mode, capabilities, security options, rootfs, namespaces, mounts, and devices. To verify before start, use `docker compose create` and inspect the container object; to confirm kernel enforcement, run in staging and read process state via `/proc` alongside LSM/runtime evidence. Combining resolved Compose configuration, selective inspection, and runtime verification catches mismatches before promotion without leaking secrets into audit logs.
