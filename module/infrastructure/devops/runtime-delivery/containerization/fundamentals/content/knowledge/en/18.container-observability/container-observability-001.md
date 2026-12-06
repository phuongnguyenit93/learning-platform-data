# Observing Operational State, Logs, and Traces

## Reading Container Configuration and State with `docker inspect`

`docker inspect` is a command used to read the metadata and state stored by the Docker Engine for an object such as a container, image, network, or volume. For a container, this command shows the image used, command, user, environment, host configuration, mounts, network attachments, process state, health check, and various other runtime details. It is a useful starting point when a container is not running as expected or when you need to verify configuration before or after a deployment.

The inspect output is a snapshot of the object at the time of the query. It helps answer what configuration the container was created with and what state Docker currently records; it does not replace application logs, real-time resource metrics, kernel logs, or direct process inspection. A container may have the right configuration while the application still fails, or a Compose file may have been updated while the running container has not yet been recreated, so inspect still displays the old configuration.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. Reading `inspect` properly helps identify which container is running, how it is configured, which mounts and networks are attached, why the process exited, and which tool to use for the next observation step.

### 1. Basic Syntax

General command:

```bash
docker inspect [OPTIONS] NAME|ID [NAME|ID...]
```

Example of reading information for a container:

```bash
docker inspect orders-api
```

You can use a container ID instead of a name. To avoid matching the wrong object when an environment has multiple resource types with the same name, specify the type:

```bash
docker inspect --type container orders-api
docker inspect --type image example/orders-api:1.0
docker inspect --type network app-net
docker inspect --type volume orders-data
```

Without specifying `--type`, Docker attempts to find an object matching the name or ID. When writing audit scripts, you should specify the object type to keep the command explicit and avoid unexpected results.

`docker inspect` typically returns a JSON array, even when querying a single object. You can use the full JSON for interactive investigation, or `--format` to extract only the fields you need.

### 2. Selecting the Container to Inspect

With Docker Compose, first list the services and containers:

```bash
docker compose ps --all
```

Get the container ID of a service:

```bash
docker compose ps -q api
```

If a service has multiple replicas or containers, the command may return multiple IDs. You can inspect each ID:

```bash
docker inspect $(docker compose ps -q api)
```

In production scripts, handle the case where the service has no containers yet and avoid assuming there is only a single ID. On PowerShell, you can capture the list of IDs into an array and pass the elements to `docker inspect` instead of using Bash command substitution syntax.

For exited containers, you can still inspect them as long as the object has not been removed. This is an important point when investigating crashes: `docker ps` by default only lists running containers, whereas `docker ps -a` or `docker compose ps --all` displays stopped containers as well.

### 3. Reading Full JSON and Object Structure

Example:

```bash
docker inspect --type container orders-api
```

A container object has many field groups. Commonly inspected groups include:

| Group | Representative Fields | Used to Answer |
|---|---|---|
| Identity | `Id`, `Name`, `Created` | Which container is it, what is its name, and when was it created? |
| Image and process config | `Config.Image`, `Config.User`, `Config.Entrypoint`, `Config.Cmd`, `Config.WorkingDir` | Which image and command is the container using? |
| Environment and metadata | `Config.Env`, `Config.Labels` | What environment configuration and labels does the container receive? |
| Host configuration | `HostConfig.RestartPolicy`, `HostConfig.Memory`, `HostConfig.NanoCpus`, `HostConfig.Privileged` | What runtime policies were requested? |
| Runtime state | `State.Status`, `State.ExitCode`, `State.OOMKilled`, `State.Health` | What state is the container in, and how did the previous run end? |
| Mounts | `Mounts` | Which filesystems are mounted into the container? |
| Network | `NetworkSettings.Networks`, `NetworkSettings.Ports` | What IP, networks, and port mappings does the container have? |
| Storage | `GraphDriver`, `SizeRw`, `SizeRootFs` | Which storage driver is in use, and how much space does the writable layer consume? |

You do not need to memorize the entire schema. Start from the operational question and pick the relevant field group, because the full output is very long and may contain sensitive information.

### 4. Using `--format` to Extract Specific Fields

`--format` accepts a Go template. Examples:

```bash
# Name and ID
docker inspect --format 'Name={{.Name}} ID={{.Id}}' orders-api

# Image and user
docker inspect --format 'Image={{.Config.Image}} User={{.Config.User}}' orders-api

# State
docker inspect --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}}' orders-api

# Restart count
docker inspect --format 'RestartCount={{.RestartCount}}' orders-api
```

Fields in the template are case-sensitive and must match the object structure. If a template accesses a nonexistent field or uses the wrong type, Docker may return an error when rendering. When building scripts, test the template against a sample container on the same Engine version before applying it broadly.

You can use the `json` function to serialize a field or nested object:

```bash
docker inspect --format '{{json .State}}' orders-api
docker inspect --format '{{json .NetworkSettings.Networks}}' orders-api
```

`json` preserves structure so other tools can parse it. However, serialize only the required field groups; do not dump the entire object or environment into uncontrolled logs.

### 5. Checking Identity and Creation Timestamp

Basic identification fields:

```bash
docker inspect --format \
  'Name={{.Name}} ID={{.Id}} Created={{.Created}}' \
  orders-api
```

- `Id` is the full container ID.
- `Name` usually has a leading `/` in inspect output.
- `Created` is when the container object was created, not when the process started running.
- `State.StartedAt` and `State.FinishedAt` record the most recent start and finish timestamps according to runtime state.

A recreated container receives a new ID and creation timestamp, even if the service name remains unchanged. When comparing before and after a deployment, record the ID, image ID/digest, and timestamps to avoid confusing an old container with a new one.

### 6. Reading Image, Command, and User

The `.Config` group describes process configuration and metadata inherited or overridden when creating the container:

```bash
docker inspect --format \
  'Image={{.Config.Image}} User={{.Config.User}} Workdir={{.Config.WorkingDir}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' \
  orders-api
```

Key fields:

- `Config.Image`: the image reference used when creating the container.
- `Config.User`: the default user/group for processes in the container; may be empty if inherited from the image or runtime default.
- `Config.WorkingDir`: working directory.
- `Config.Entrypoint`: executable and entrypoint arguments.
- `Config.Cmd`: default command/arguments or arguments passed when creating the container.
- `Config.Tty` and `Config.OpenStdin`: terminal and stdin settings.
- `Config.StopSignal`: the signal Docker sends when stopping the container, if configured.

If `.Config.User` is empty, check the default user in the image:

```bash
IMAGE_ID=$(docker inspect --format '{{.Image}}' orders-api)
docker image inspect --format 'ImageId={{.Id}} DefaultUser={{.Config.User}}' "$IMAGE_ID"
```

If neither container config nor image config specifies a user, the process typically runs as UID 0 inside the container. You should also inspect user namespace mapping to understand how that UID maps onto the host.

Do not log `Entrypoint`, `Cmd`, or the full `Config` if deployments might pass credentials via command-line arguments. Process arguments can also be read via process inspection by anyone with host privileges.

### 7. Environment and Labels: Useful but Potentially Sensitive

`Config.Env` lists the environment variables configured for the container. Technically, it can be retrieved with:

```bash
docker inspect --format '{{json .Config.Env}}' orders-api
```

However, do not run this command in CI logs, shared terminals, or audit reports if the environment contains passwords, API tokens, private endpoints, or connection strings. Users with Docker daemon access can generally inspect container metadata; environment variables are not a secure secret store.

To verify a non-sensitive variable, filter for the specific key in a controlled environment or have the application report whether configuration is present or missing. Do not print secret values to prove they exist. You can record `configured=true`, a secret reference name, or a version ID per policy.

Labels often contain metadata such as owner, component, version, commit, or environment:

```bash
docker inspect --format '{{json .Config.Labels}}' orders-api
```

Labels are useful for inventory and automation, but they are not a place to store passwords, tokens, or confidential data. Labels may also contain internal paths or details; output only the labels you need.

### 8. Reading Container State in `.State`

The `.State` field is essential when investigating container lifecycle:

```bash
docker inspect --format \
  'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} Restarting={{.State.Restarting}} Dead={{.State.Dead}} ExitCode={{.State.ExitCode}} Error={{.State.Error}}' \
  orders-api
```

Common statuses:

| `State.Status` | General Meaning |
|---|---|
| `created` | Container object has been created, but the process has not started yet |
| `running` | Main process is running |
| `paused` | Processes in the container are frozen by the pause mechanism |
| `restarting` | Runtime is performing a restart according to policy |
| `exited` | Process has terminated |
| `dead` | Container is in a severe error state during management |

Booleans such as `Running`, `Paused`, and `Restarting` help scripts check specific states. Do not rely solely on the status name if you need to distinguish between a normal exit, a killed process, and an active restart.

### 9. Exit Code, Error, and Finish Timestamps

Retrieve information from the most recent run:

```bash
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} Error={{.State.Error}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  orders-api
```

`ExitCode` is the exit code of the main process from its most recent run. Common conventions:

- `0`: the process exited successfully according to application convention.
- Non-zero: the process reported an error or exited due to an abnormal condition.
- `137`: typically indicates the process received `SIGKILL` (128 + 9), though this alone does not prove OOM as the cause.
- `143`: typically indicates the process received `SIGTERM` (128 + 15), commonly seen during a requested stop.

The `Error` field may contain runtime error details encountered while creating or starting the container. `StartedAt` and `FinishedAt` help correlate with application, daemon, and kernel logs. Zero timestamps or unset values must be interpreted in light of the container's state; a container that has never started will not have valid run timestamps.

### 10. Checking OOM and Restart Count

To check for OOM indicators:

```bash
docker inspect --format \
  'OOMKilled={{.State.OOMKilled}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}' \
  orders-api
```

`OOMKilled=true` indicates the runtime recorded an OOM kill, but it is not enough to distinguish a memory cgroup OOM from a global host OOM. Correlate with memory cgroup counters, kernel logs, and host memory pressure.

`RestartCount` is the number of times Docker recorded that the container restarted. If this value keeps rising, inspect logs and process state:

```bash
docker logs --tail=200 orders-api
docker events --since 30m --filter container=orders-api
```

An increasing restart count may occur because the process exited and the restart policy triggered; it does not by itself tell you whether the cause was an application bug, OOM, a dependency failure, or an operational action. Combine `ExitCode`, `OOMKilled`, `Error`, logs, and events to build a timeline.

### 11. Checking Health Checks

If the image or container has a health check configured, `.State.Health` contains the status and most recent probe history:

```bash
docker inspect --format \
  '{{if .State.Health}}Health={{.State.Health.Status}} FailingStreak={{.State.Health.FailingStreak}}{{else}}Health=not-configured{{end}}' \
  orders-api
```

Health status commonly takes the values `starting`, `healthy`, or `unhealthy`. You can read the most recent probe entries:

```bash
docker inspect --format \
  '{{if .State.Health}}{{range .State.Health.Log}}{{println .Start .End .ExitCode .Output}}{{end}}{{end}}' \
  orders-api
```

Health check output can contain URLs, headers, response bodies, or sensitive details if the probe script is not written carefully. Design health checks to return minimal information and avoid logging secrets.

`unhealthy` does not mean the container has stopped. Docker Engine records the health status, but the restart policy does not by default restart a container solely because its health check fails while the main process remains alive. Distinguish health status from process status and orchestrator recovery mechanisms.

### 12. Checking Restart Policy

The restart policy is stored in `.HostConfig.RestartPolicy`:

```bash
docker inspect --format \
  'Policy={{.HostConfig.RestartPolicy.Name}} MaxRetry={{.HostConfig.RestartPolicy.MaximumRetryCount}} RestartCount={{.RestartCount}}' \
  orders-api
```

Common policies are `no`, `always`, `unless-stopped`, and `on-failure`; `MaximumRetryCount` applies to `on-failure` when a retry limit is set. Distinguish the Docker container restart policy from `deploy.restart_policy` in Swarm/Deploy specifications.

Inspect shows the policy of the created container object, not the latest contents of the Compose file. If you just edited the YAML without recreating the container, inspect may still report the old policy.

### 13. Checking Resource Limits in HostConfig

`HostConfig` holds many runtime settings applied when the container was created, including memory, CPU, PID, and restart policy:

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} MemoryReservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} PidsLimit={{.HostConfig.PidsLimit}}' \
  orders-api
```

Numbers are generally represented in low-level units:

- `Memory` and `MemoryReservation` are typically in bytes.
- `NanoCpus` represents CPU in nano-CPUs; `1000000000` equals one CPU.
- `CpuQuota` and `CpuPeriod` define CPU limits via quota/period when configured.
- `PidsLimit` is the task/process limit if set.

A value of `0` usually indicates no limit was set through that specific field, though you should check related fields and the actual cgroup configuration. CPU limits can be expressed through multiple mechanisms; do not look at a single field and assume it represents the entire quota.

Inspect shows configuration, whereas `docker stats` shows resource usage at observation time. The two answer different questions.

### 14. Checking Security Settings

Useful fields when auditing security configuration:

```bash
docker inspect --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  orders-api
```

You can also check namespace modes:

```bash
docker inspect --format \
  'Userns={{.HostConfig.UsernsMode}} Pid={{.HostConfig.PidMode}} Ipc={{.HostConfig.IpcMode}} Network={{.HostConfig.NetworkMode}} Cgroupns={{.HostConfig.CgroupnsMode}}' \
  orders-api
```

For typical application workloads, review `Privileged=false`, a non-root user, minimal capabilities, `ReadonlyRootfs=true` where supported, `no-new-privileges`, and appropriate security profiles. Avoid host PID/IPC/network namespaces unless there is an approved reason.

Some empty values do not mean protection is disabled. For example, Docker on Linux may apply a default seccomp profile without recording an explicit option in `SecurityOpt`. User namespace remapping may also be configured by default at the daemon level even when a container's `UsernsMode` is empty. Cross-check `docker info`, daemon configuration, and process state when drawing conclusions.

### 15. Checking Mounts and Storage

`Mounts` lists the filesystems attached to the container:

```bash
docker inspect --format \
  '{{range .Mounts}}{{printf "Type=%s Source=%s Destination=%s RW=%v\\n" .Type .Source .Destination .RW}}{{end}}' \
  orders-api
```

Fields commonly inspected:

- `Type`: typically `bind`, `volume`, or `tmpfs`.
- `Source`: host path or source volume name/path.
- `Destination`: path inside the container.
- `RW`: whether the mount is writable.
- `Propagation`: mount propagation mode for bind mounts where applicable.
- `Name` and `Driver`: volume metadata when the mount type is `volume`.

Review source and destination paths to catch misconfigured mounts, overly broad mounts, or sensitive host paths. Mounting a directory over a path that already has content in the image shadows the image content at that mount point; this can cause the application to report missing files after deployment.

To view the storage driver and layer metadata:

```bash
docker inspect --format '{{json .GraphDriver}}' orders-api
```

`GraphDriver` depends on the storage driver and Docker version. Do not write scripts that depend on specific internal overlay filesystem paths without an explicit requirement; use the Docker volume/bind mount interfaces to manage data.

### 16. Checking Writable Layer Size

The `--size` option asks Docker to compute size information for the container:

```bash
docker inspect --size --format \
  'Name={{.Name}} SizeRw={{.SizeRw}} SizeRootFs={{.SizeRootFs}}' \
  orders-api
```

- `SizeRw`: amount of data written into the container's writable layer.
- `SizeRootFs`: total root filesystem size reported as calculated by Docker, generally including image contents and the writable layer.

These numbers do not represent total volume or bind mount usage. Data written to volumes or bind mounts resides outside the container's writable layer. Size calculation can take noticeably longer than a regular inspect depending on the storage driver and file count; use it only when needed.

### 17. Checking Networks and Port Mappings

`NetworkSettings` provides current networking details:

```bash
docker inspect --format \
  'Ports={{json .NetworkSettings.Ports}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

In `.NetworkSettings.Networks`, you can see the network name, IP address, gateway, endpoint ID, and related metadata. `.NetworkSettings.Ports` shows port bindings between the container and host when published.

Example of retrieving IPv4 addresses across networks:

```bash
docker inspect --format \
  '{{range $name, $network := .NetworkSettings.Networks}}{{printf "%s IP=%s Gateway=%s\\n" $name $network.IPAddress $network.Gateway}}{{end}}' \
  orders-api
```

Do not assume a container always keeps a fixed IP. The IP can change when the container is recreated or when the network is rebuilt. On user-defined networks, services should generally communicate via DNS or service names rather than hard-coded IPs.

For a more readable view of port mappings, use:

```bash
docker port orders-api
```

`docker inspect` shows the created mapping configuration; it does not prove that external firewalls, routers, or security groups allow clients to connect successfully.

### 18. Checking Network Mode and DNS

The network mode is located in `.HostConfig.NetworkMode`; actual network attachments are in `.NetworkSettings.Networks`:

```bash
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

Common cases:

- `bridge` or a user-defined bridge name: the container has its own network namespace and attaches to a bridge network.
- `host`: the container shares the host's network namespace on supported platforms.
- `none`: no standard network attachment.
- `container:<id>`: shares the network namespace with another container.
- Networks created by Compose typically have a project/network name; the mode string is not necessarily `bridge`.

Inspect shows stored network attachments and DNS configuration, but it does not test whether DNS resolution actually succeeds at that moment. To verify name resolution, use tools inside the container or a diagnostic container on the same network.

### 19. Checking Exposed Ports and Published Ports

Distinguish `ExposedPorts` metadata from host port mappings:

```bash
docker inspect --format \
  'Exposed={{json .Config.ExposedPorts}} Bindings={{json .HostConfig.PortBindings}} RuntimePorts={{json .NetworkSettings.Ports}}' \
  orders-api
```

- `Config.ExposedPorts` reflects port metadata declared in the image or container config; it does not open a host port by itself.
- `HostConfig.PortBindings` records the host bindings requested when creating the container.
- `NetworkSettings.Ports` reflects the port mappings in current network settings.

If a container has no published host port, a service can still be reached from other containers on the same network using the container port. Not every port needs to be published to the host.

### 20. Checking Processes with `docker top`

`docker inspect` does not list the full running process tree. Use `docker top` to view processes inside the container:

```bash
docker top orders-api
```

You can pass `ps` format flags depending on the operating system:

```bash
docker top orders-api -eo pid,ppid,user,args
```

`docker top` typically displays host PIDs and process details from the host perspective, whereas `docker exec ... ps` (if the image includes `ps`) sees the container's environment. Minimal images may lack `ps`; in those cases, use `docker top` or host observation tools.

Do not treat `docker top` as a replacement for `inspect`: one describes live processes, while the other describes the container's object configuration and state.

### 21. Combining Inspect with Logs, Events, and Stats

Each tool answers a different question:

| Tool | Primary Question |
|---|---|
| `docker inspect` | With what configuration was the container created, and what state does Docker record? |
| `docker logs` | What messages did the process write to stdout/stderr? |
| `docker events` | What events did the Docker daemon record over time? |
| `docker stats` | How much CPU, memory, network, and block I/O is the container using? |
| `docker top` | Which processes are currently running inside the container? |
| `docker compose ps` | What state are the services/containers in a Compose project in? |

Example investigation workflow:

```bash
# 1. Find the container even if it has stopped
docker ps -a --filter name=orders-api

# 2. Read relevant state and configuration
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Image={{.Config.Image}}' \
  orders-api

# 3. Read process logs
docker logs --timestamps --tail=200 orders-api

# 4. Check events around the incident time
docker events --since 30m --filter container=orders-api

# 5. If the container is running, check usage and processes
docker stats --no-stream orders-api
docker top orders-api
```

Combining timestamps from `inspect` with logs and events helps build an accurate timeline. Once a container is removed, `inspect` can no longer access the object; you must rely on stored logs/events, orchestrator metadata, or centralized observability systems.

### 22. Using `--filter` and `--type` Appropriately

`docker inspect` provides `--type` to restrict object types; filtering a list of containers is normally done first with `docker ps`, then passing the IDs into `inspect`:

```bash
docker ps -aq --filter status=exited
docker inspect --type container $(docker ps -aq --filter status=exited)
```

The commands above illustrate fetching exited containers and inspecting them. In scripts, handle an empty list before invoking `inspect` to avoid passing no arguments.

Do not confuse `docker inspect --type` with `docker ps` label/name filters. `inspect` reads already selected objects; `ps --filter` selects containers by condition.

### 23. Reading Inspect Output in Scripts and Automation

For automation, prefer a stable output format and extract only the required fields:

```bash
docker inspect --format \
  '{{.Id}}|{{.Name}}|{{.State.Status}}|{{.State.ExitCode}}|{{.RestartCount}}|{{.Config.Image}}' \
  orders-api
```

If you need JSON for a pipeline:

```bash
docker inspect --format \
  '{{json .State}}' \
  orders-api
```

Considerations:

- Check the Docker CLI exit code; a missing object or unreachable daemon must be treated as an error.
- Do not assume optional fields are always present; use `if` in Go templates or validate JSON in downstream processing.
- When inspecting multiple containers, keep each result tied to its ID/name so states are never mismatched.
- Do not use human-readable formatted output as a long-term API schema when JSON and a parser can be used.
- Do not log environment variables, secrets, command-line credentials, or entire objects into CI logs.
- Set appropriate timeouts and Docker daemon access permissions for the pipeline.

Example conditional template for health:

```bash
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  orders-api
```

### 24. Protecting Sensitive Data During Inspection

Anyone with access to the Docker daemon can read extensive container metadata. `docker inspect` can expose:

- Passwords, API tokens, or connection strings in `Config.Env`.
- Credentials mistakenly passed in `Entrypoint` or `Cmd`.
- Internal hostnames, IPs, mount paths, and volume names.
- Labels or metadata containing customer or project identifiers.
- Sensitive host paths and directory layouts.

Operational principles:

1. Grant Docker socket/daemon permissions according to least privilege; controlling a rootful daemon often equates to broad host administrative power.
2. Use `--format` to output only the required fields.
3. Do not dump full `inspect` output into CI logs, tickets, or public chats.
4. Do not pass secrets via command-line arguments or environment variables if a suitable secret file or secret provider mechanism is available.
5. Redact sensitive data before saving audit artifacts.
6. Restrict read permissions and retention periods on artifacts.

To confirm a secret was provided, record a status such as `configured=true`, a secret reference, or a version ID; do not print the secret value.

### 25. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| `docker inspect` shows everything happening in real time | It is an object snapshot; live process metrics require `stats`, `top`, or other tools |
| Editing the Compose file automatically updates `inspect` | Running containers keep their creation-time config; recreate them to apply changes |
| `Config.ExposedPorts` means a host port is open | Expose is metadata; host publishing lives in port bindings and network settings |
| `OOMKilled=true` proves the container exceeded its memory limit | Correlate cgroup counters and kernel logs to distinguish memcg OOM from global OOM |
| `ExitCode=137` always means OOM | It indicates `SIGKILL`, which can happen for several reasons |
| `SecurityOpt=[]` means seccomp is disabled | The runtime may apply a default seccomp profile |
| `SizeRw` includes volumes | `SizeRw` is the writable layer only, not volume or bind mount data |
| A container without an IP has no networking | `host`/`none` network modes or unattached states appear differently; check both `HostConfig` and `NetworkSettings` |
| Inspect output can be shared freely | Environment, command, mount paths, and labels may contain sensitive data |

### 26. Practical Workflow: Checking a Failing Container

Suppose service `orders-api` is not receiving requests after the latest deployment. You can investigate in sequence:

**Step 1 — Identify the container and its state.**

```bash
docker ps -a --filter name=orders-api
docker inspect --format \
  'ID={{.Id}} Created={{.Created}} Status={{.State.Status}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}} Exit={{.State.ExitCode}}' \
  orders-api
```

**Step 2 — Verify the image and command.**

```bash
docker inspect --format \
  'Image={{.Config.Image}} User={{.Config.User}} Workdir={{.Config.WorkingDir}}' \
  orders-api
```

**Step 3 — Check networking and port mappings.**

```bash
docker inspect --format \
  'NetworkMode={{.HostConfig.NetworkMode}} Ports={{json .NetworkSettings.Ports}} Networks={{json .NetworkSettings.Networks}}' \
  orders-api
```

**Step 4 — Check mounts.**

```bash
docker inspect --format \
  '{{range .Mounts}}{{printf "%s %s -> %s rw=%v\\n" .Type .Source .Destination .RW}}{{end}}' \
  orders-api
```

**Step 5 — Check resources and restarts.**

```bash
docker inspect --format \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}} Restart={{.HostConfig.RestartPolicy.Name}} Count={{.RestartCount}} OOM={{.State.OOMKilled}}' \
  orders-api
```

**Step 6 — Read logs and events around the timestamp.**

```bash
docker logs --timestamps --tail=200 orders-api
docker events --since 30m --filter container=orders-api
```

After collecting the data, compare the configuration against the deployed Compose/image version. If the container is using stale configuration, identify the required change and recreate it following the release procedure. If the configuration is correct, proceed to inspect processes, dependencies, networking, resource metrics, and application logs.

### 27. Checklist When Reading `docker inspect`

- [ ] Select the right container by name or ID; check stopped containers as well.
- [ ] Record `Id`, `Created`, image ID/digest, and run timestamps.
- [ ] Check `.Config.Image`, `.Config.User`, `Entrypoint`, `Cmd`, and `WorkingDir`.
- [ ] Do not dump `.Config.Env` or commands that may contain secrets.
- [ ] Check `.State.Status`, `ExitCode`, `Error`, `OOMKilled`, `StartedAt`, and `FinishedAt`.
- [ ] Check `RestartCount` and `RestartPolicy`.
- [ ] Check health status if a health check is configured.
- [ ] Cross-check memory/CPU/PID settings in `.HostConfig`.
- [ ] Review `Privileged`, capabilities, security options, and namespace modes.
- [ ] Verify every mount's source, destination, RW mode, and device requests.
- [ ] Check network mode, IP attachments, and port bindings.
- [ ] Use `docker stats`, `logs`, `events`, and `top` for their respective runtime questions.
- [ ] Use `--format` or filtered JSON for audit records; do not share full inspect output.
- [ ] After editing Compose, confirm the container was recreated via its new ID/Created timestamp and re-inspect.

`docker inspect` is the tool for reading the configuration and state stored by the Docker Engine for a container. Start with the ID/name and the relevant field groups: `.Config` for image and process metadata, `.HostConfig` for runtime policies, `.State` for lifecycle state, `.Mounts` for filesystems, and `.NetworkSettings` for networking. Use `--format` for selective extraction, then combine `logs`, `events`, `stats`, and `top` to understand what actually happened. By inspecting the right object at the right time while protecting sensitive fields, `inspect` helps systematically diagnose misconfigurations, container restarts, mount errors, or networking issues.
