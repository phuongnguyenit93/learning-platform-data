# Inspecting Applied Configuration with docker inspect

When a container behaves unexpectedly, the first question is usually: **what configuration is Docker Engine actually running that container with?** A Compose file, Dockerfile, or `docker run` command reflects intended configuration; `docker inspect` returns the metadata the Docker daemon stores for the created object. This lets operators verify environment variables, images, startup commands, CPU/RAM limits, port mappings, networks, mounts, security privileges, restart policies, and container state.

This lesson belongs to the **Runtime Configuration** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It is a foundational skill for reconciling runtime requirements against reality across Docker Engine, Dockerfile, BuildKit, Compose, networking, volumes, resource controls, and deployment troubleshooting. Remember that **`inspect` shows configuration and state from Docker Engine's perspective at query time**; for some properties, confirming actual enforcement requires inspecting processes, the host, cgroups, or network paths.

## 1. What Is `docker inspect` Used For?

Basic command:

```bash
docker inspect CONTAINER_NAME_OR_ID
```

By default, the CLI returns a **JSON array** containing detailed metadata for one or more Docker objects—containers, images, networks, volumes, and several other types. If names collide across object types, object resolution can be ambiguous; when inspecting runtime configuration, prefer:

```bash
docker container inspect CONTAINER_NAME
# Or specify type explicitly with the general command:
docker inspect --type container CONTAINER_NAME
```

`docker inspect` **reads metadata** and never starts, stops, or alters a container. To run it, the Docker CLI must reach the target daemon with sufficient permissions. If your Docker context points to another host, the data you read comes from **that host's daemon**, not necessarily Docker Engine on your local machine.

### 1.1. How does "applied" differ from "declared"?

| Information source | What does it tell you? | Limits to understand |
| --- | --- | --- |
| `Dockerfile` | Default configuration baked into the image: `ENV`, `WORKDIR`, `USER`, `CMD`, `ENTRYPOINT`, `EXPOSE`, etc. | Container creation flags can override defaults; Dockerfile reveals nothing about host settings |
| `compose.yaml` / `docker compose config` | Desired configuration after Compose parses YAML, interpolates variables, and merges files | Does not prove an existing container was recreated with the new settings |
| `docker run ...` | Options sent to the daemon when creating the container | The command actually executed may differ from docs or current scripts |
| `docker container inspect` | Container metadata recorded by the daemon: creation/runtime config, mounts, networks, state | Not complete proof of kernel enforcement, app behavior, or external systems |
| `docker exec`, host/cgroup checks, network probes | Live observation of running processes and actual behavior | Checks must match the issue, permissions, and timing |

For example, a team updates `mem_limit` in Compose without redeploying. The YAML shows the new value, while the existing container still retains its initial settings. Running `docker inspect` against the running container catches this discrepancy.

## 2. Important JSON Field Groups

Container inspect output can span hundreds of lines. The table below maps where to look instead of reading the entire JSON top to bottom.

| Field or group | Typical contents | Used to verify |
| --- | --- | --- |
| `.Id`, `.Name`, `.Created` | Container ID, name, and creation timestamp | Correct instance, whether recreated after deployment |
| `.Image` | Image ID referenced by the container | Actual artifact used to create the container |
| `.Config.Image` | Image name/tag string recorded at creation | Intended reference, which may be a mutable tag over time |
| `.Config.Env` | List of environment variables at container creation | Startup values, missing vars, or wrong overrides |
| `.Config.Entrypoint`, `.Config.Cmd`, `.Config.WorkingDir`, `.Config.User` | Default process and user configuration | Startup command, working directory, user setting |
| `.Config.Labels` | Tool- or user-attached metadata | Compose service, release version, operational labels |
| `.HostConfig` | Host-applied constraints: resources, restarts, security, port bindings, etc. | RAM, CPU, PIDs, privileges, root filesystem mode, and policies |
| `.Mounts` | Effective mounts from the daemon's perspective | Volume/bind/tmpfs, source, destination, and read-only status |
| `.NetworkSettings` | Networks, IP, gateway, published ports | Which networks the container joined, actual host ports |
| `.State` | Running, status, PID, exit code, timestamps, health, OOM | Lifecycle and observed state |
| `.LogPath`, `.HostConfig.LogConfig` | Log location or logging config depending on driver | Troubleshooting logging setup; does not replace `docker logs` |

Exact field names can vary by Docker Engine version and object type. Never assume **image** JSON structure matches **container** JSON structure: for instance, images do not have `.HostConfig` or `.NetworkSettings` in the way a created container does.

### 2.1. How configuration is assembled

```mermaid
flowchart TD
    A["Image and default metadata<br/>CMD, ENV, USER, EXPOSE"] --> C["Create container"]
    B["docker run arguments<br/>or Compose model"] --> C
    C --> D["Docker Engine stores container metadata"]
    D --> E["docker container inspect"]
    E --> F["Config: image, env, command, user"]
    E --> G["HostConfig: limits, restart, security, port"]
    E --> H["Mounts and NetworkSettings"]
    E --> I["State: lifecycle, health, exit"]
    G --> J["Verify on host / kernel when needed"]
    H --> J
    I --> J
```

Do not interpret the diagram as simple mechanical field addition. Docker also applies defaults, values inherited from the image, daemon configuration, and runtime mechanics. `inspect` shows the configuration stored by the daemon for that object after creation or supported updates.

## 3. Lab: Creating a Container with Easily Inspectable Settings

Examples use an active Docker Engine, a Bash/WSL/Linux terminal, and container management permissions. The names below are for lab practice; choose different names if your machine already uses them.

### Step 1. Create a volume and run an Nginx container

```bash
docker volume create inspect-lab-data

docker run -d \
  --name inspect-lab \
  --restart unless-stopped \
  --memory 256m \
  --cpus 0.5 \
  --pids-limit 64 \
  --env APP_MODE=training \
  --label purpose=inspect-lab \
  --mount type=volume,source=inspect-lab-data,target=/data \
  -p 127.0.0.1:8088:80 \
  nginx:stable-alpine
```

Options chosen for self-verification:

- `--name inspect-lab`: container name.
- `--restart unless-stopped`: automatic restart policy per Docker rules.
- `--memory 256m`: hard memory limit requested from Docker.
- `--cpus 0.5`: CPU limit equivalent to half a logical CPU via daemon/runtime quota controls.
- `--pids-limit 64`: task/process limit via the pids controller.
- `--env APP_MODE=training`: environment variable placed into container config.
- `--label purpose=inspect-lab`: identifying label.
- `--mount ...`: attaches named volume at `/data`.
- `-p 127.0.0.1:8088:80`: publishes container port 80/tcp to host IPv4 loopback port 8088.
- `nginx:stable-alpine`: image used at creation; the tag may be updated in the registry in the future.

If the system fully supports cgroup limits and port 8088 is free, Docker creates the container and prints its ID. Once Nginx is ready, test:

```bash
docker ps --filter "name=inspect-lab"
curl -I http://127.0.0.1:8088
```

This lab does not require Nginx to do anything with `APP_MODE`; its purpose is to show the value recorded in `.Config.Env`. A successful HTTP response only indicates a service responds on the published port—**it does not prove every resource limit is actively enforced**.

### Step 2. Verify target container and daemon

```bash
docker context show
docker container ls -a --filter "name=inspect-lab"
docker container inspect inspect-lab
```

If you use multiple Docker contexts (local, rootless, SSH, or Docker Desktop), check the context first. `docker container inspect` reads configurations of both running and stopped containers, provided the container has not been deleted.

## 4. Extracting Specific Fields with `--format`

Printing full JSON is valuable for deep investigation, yet operations usually need just a few fields. Docker supports **Go templates** via `--format` (short flag `-f`).

Basic syntax:

```bash
docker container inspect --format '{{.Name}}' inspect-lab
docker container inspect --format '{{.State.Status}}' inspect-lab
docker container inspect --format '{{.Config.Image}}' inspect-lab
```

In Bash-like shells, **single quotes** preserve `{{...}}` for the Docker CLI to evaluate. In PowerShell, CMD, or other shells, quoting/escaping differs; test shell-appropriate syntax before putting these commands into cross-platform scripts.

### 4.1. Core configuration inspection commands

```bash
# Right container and image?
docker container inspect -f 'Name={{.Name}} ImageID={{.Image}}' inspect-lab
docker container inspect -f 'ImageRef={{.Config.Image}}' inspect-lab

# Lifecycle
docker container inspect -f 'Status={{.State.Status}} Running={{.State.Running}}' inspect-lab

# Restart policy
docker container inspect -f 'Restart={{.HostConfig.RestartPolicy.Name}}' inspect-lab

# Resource limits (units explained below)
docker container inspect -f 'MemoryBytes={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' inspect-lab

# Label set by run command
docker container inspect -f 'Purpose={{index .Config.Labels "purpose"}}' inspect-lab

# Mounts, networks, and ports
docker container inspect -f '{{json .Mounts}}' inspect-lab
docker container inspect -f '{{json .NetworkSettings.Networks}}' inspect-lab
docker container inspect -f '{{json .NetworkSettings.Ports}}' inspect-lab
```

The `json` function serializes a map or slice onto a single JSON line for readability or piping downstream. `index` looks up a map key, useful for labels or network names containing dots or hyphens where dot notation fails.

**Verify templates before automating:** if a key is missing, output may be empty, `<no value>`, or a template error depending on the expression. Never assume an empty output always means Docker applied an intended default.

### 4.2. Parsing JSON with structured tools instead of line matching

On machines with `jq`:

```bash
docker container inspect inspect-lab \
  | jq '.[0] | {name: .Name, image: .Image, state: .State.Status, memory: .HostConfig.Memory, mounts: .Mounts}'
```

`docker container inspect` outputs a JSON array, so `.[0]` selects the first element when inspecting one container. With multiple containers, iterate over elements and retain each name/ID. Never parse JSON by running `grep` for a word and guessing structure, because identical field names can appear at multiple paths.

## 5. Checking Process and Environment Configuration

`.Config` reflects settings stored at container creation, combining inherited image defaults and runtime overrides.

| Field | What question to ask? | How to cross-check |
| --- | --- | --- |
| `.Config.Image` | Which image name/tag was the container created from? | Compare with image reference in pipeline or Compose |
| `.Image` | What was the actual image ID at creation time? | Compare image IDs; avoid relying solely on mutable tags |
| `.Config.Entrypoint` | Which main program is configured? | Compare with Dockerfile and `--entrypoint` if used |
| `.Config.Cmd` | What are the default or overridden command/arguments? | Compare with actual command passed at container creation |
| `.Config.WorkingDir` | What is the default working directory? | Compare with `WORKDIR` and `-w` flag |
| `.Config.User` | Which user did Docker configure for the process? | Compare with `USER` and `--user`; check live UID/GID inside container |
| `.Config.Env` | Which environment variables were declared at creation? | Compare against expected key/value list |
| `.Config.Labels` | Which service/stack/release does the container belong to? | Check labels from Compose/CI |

Relatively safe commands for console output:

```bash
docker container inspect -f 'User={{.Config.User}} WorkDir={{.Config.WorkingDir}}' inspect-lab
docker container inspect -f 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}' inspect-lab
docker container inspect -f 'Purpose={{index .Config.Labels "purpose"}}' inspect-lab
```

In the Nginx image, `User` may be an empty string, meaning Docker uses the corresponding default (typically root inside the container), while Nginx worker processes may drop privileges to another user themselves. Thus `.Config.User` **does not prove all processes run under one single UID**. When needed, inspect with `docker top inspect-lab` or check inside the container if the image supports it.

### 5.1. Environment variables may contain secrets

`.Config.Env` is an array of `KEY=VALUE` strings. For example, `APP_MODE=training` appears in the container config. You can read it via:

```bash
docker container inspect -f '{{range .Config.Env}}{{println .}}{{end}}' inspect-lab
```

**Never dump all environment variables to CI logs, tickets, or chat channels if a container holds secrets.** Many systems pass tokens, passwords, or connection strings via environment variables; `docker inspect` exposes those values. When checking a single non-sensitive key, filter appropriately and avoid publishing raw outputs. In production, deliver secrets via dedicated secret mechanisms, restrict who can read Docker API metadata, and enforce log redaction rules.

`.Config.Env` reflects **environment settings stored by Docker**, not necessarily the final environment of every process: an entrypoint script or application can edit, unset, or add variables at runtime. Docker cannot infer private per-process variables from `inspect` alone.

## 6. Inspecting Resources, Restart Policies, and Security Constraints

### 6.1. CPU, RAM, and PID limits

On the lab container:

```bash
docker container inspect -f \
  'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} Pids={{.HostConfig.PidsLimit}}' \
  inspect-lab
```

Field meanings:

- `.HostConfig.Memory`: configured hard memory limit in **bytes**. `256m` in the Docker CLI typically becomes `268435456` bytes (256 MiB). `0` generally means no hard limit set via this field.
- `.HostConfig.NanoCpus`: CPU quota in units of **billionths of a CPU**. `--cpus 0.5` is typically stored as `500000000`. Some setups use `CpuQuota`/`CpuPeriod`, `CpuShares`, or other CPU controls; inspect the fields corresponding to the configured mode.
- `.HostConfig.PidsLimit`: task/process limit configured for Docker. Negative numbers, `0`, or `null` carry distinct meanings depending on the field, API version, and platform; verify against documentation rather than assuming any particular value always means "unlimited."
- `.HostConfig.MemorySwap`: combined memory + swap limit per Docker rules; do not confuse it with swap-only bytes.

To inspect other CPU fields:

```bash
docker container inspect -f \
  'CpuQuota={{.HostConfig.CpuQuota}} CpuPeriod={{.HostConfig.CpuPeriod}} CpuShares={{.HostConfig.CpuShares}} MemorySwap={{.HostConfig.MemorySwap}}' \
  inspect-lab
```

`inspect` reports values **recorded by the daemon**, whereas actual hard-limit enforcement depends on cgroup support, runtime privileges, and host configuration. If you suspect limits are ignored or unenforced by the kernel, inspect live resource usage and cgroups on the host/VM alongside daemon events and logs. `docker stats` shows live utilization, **not a substitute** for configured limits.

### 6.2. Restart policy

```bash
docker container inspect -f '{{json .HostConfig.RestartPolicy}}' inspect-lab
docker container inspect -f 'RestartCount={{.RestartCount}}' inspect-lab
```

`unless-stopped` appears in `.HostConfig.RestartPolicy.Name`. `.RestartCount` reveals whether a container has restarted repeatedly; if the count rises, inspect `docker logs`, `docker events`, healthchecks, and exit codes. Restart policies **do not guarantee the app is ready**, nor do they replace readiness/health probes.

### 6.3. User, privileges, and root filesystem

Important fields:

```bash
docker container inspect -f 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' inspect-lab
docker container inspect -f 'CapAdd={{json .HostConfig.CapAdd}} CapDrop={{json .HostConfig.CapDrop}}' inspect-lab
docker container inspect -f 'SecurityOpt={{json .HostConfig.SecurityOpt}}' inspect-lab
```

- `Privileged` indicates whether the container was created in privileged mode in Docker configuration.
- `ReadonlyRootfs` reflects the read-only root filesystem option. Individual mounts can still be writable if their mount configuration allows it.
- `CapAdd`/`CapDrop` and `SecurityOpt` reflect runtime privilege and security adjustments.
- `User` in `.Config` is only the default process user; effective privileges also depend on UID/GID, Linux capabilities, user namespaces, host mounts, and kernel policies.

**Never conclude a container is "safe" solely because `Privileged=false`.** Check Docker socket access, sensitive mounts, namespaces, user, capabilities, security policies, and environment settings. Even `ReadonlyRootfs=true` does not make volumes, bind mounts, or tmpfs read-only.

## 7. Inspecting Networking, Port Mappings, and Mounts

### 7.1. `EXPOSE`, PortBindings, and Ports differ

Commonly confused fields:

| Field | Meaning | Example to remember |
| --- | --- | --- |
| `.Config.ExposedPorts` | Ports declared in image/container metadata | Having `80/tcp` does not mean the host published the port |
| `.HostConfig.PortBindings` | Host-to-container port mapping requested at create/run | `80/tcp` → `127.0.0.1:8088` |
| `.NetworkSettings.Ports` | Actual port mappings recorded by Docker Engine | Used to verify assigned host ports, especially with `-p 0:80` / dynamic ports |
| `.NetworkSettings.Networks` | Networks the container is attached to, with IPs, gateways, and endpoints | Locate exact network, IP, gateway, and endpoint |

Examples:

```bash
docker container inspect -f 'Exposed={{json .Config.ExposedPorts}}' inspect-lab
docker container inspect -f 'Bindings={{json .HostConfig.PortBindings}}' inspect-lab
docker container inspect -f 'Published={{json .NetworkSettings.Ports}}' inspect-lab
docker container inspect -f 'Networks={{json .NetworkSettings.Networks}}' inspect-lab
docker port inspect-lab
```

In this lab, the goal is a binding of `80/tcp` on host `127.0.0.1:8088`. Seeing `0.0.0.0` or `::` on other machines indicates a wider listen scope than expected, requiring review of firewalls, NAT, Docker Desktop, and network policy. **Having a port mapping does not guarantee the app is listening or external requests can traverse the path**; check the process and test real connectivity.

IP addresses in `.NetworkSettings.Networks` can change when containers are recreated or network attachments change. In Compose, services should connect via service names/DNS where appropriate rather than hardcoding container IPs.

### 7.2. Volumes, bind mounts, and tmpfs

```bash
docker container inspect -f '{{json .Mounts}}' inspect-lab
docker container inspect -f 'Binds={{json .HostConfig.Binds}}' inspect-lab
docker volume inspect inspect-lab-data
```

Each entry in `.Mounts` typically includes:

| Field | Meaning |
| --- | --- |
| `Type` | `volume`, `bind`, `tmpfs`, or another supported mount type |
| `Name` | Volume name when applicable for named volumes |
| `Source` | Source path or Docker-managed storage location from the daemon's view |
| `Destination` | Mount target path **inside the container** |
| `RW` | Boolean showing whether the mount is writable under current configuration |
| `Propagation` | Mount propagation setting where applicable |

In the lab, you will see volume `inspect-lab-data` mounted at `/data`. `.HostConfig.Binds` reflects bind/`-v` syntax declarations and may be empty when mounts use `--mount`. Therefore, to answer **which mounts a container currently has**, read `.Mounts` first; when investigating original options or details, check `.HostConfig.Mounts` and related fields too.

Files in a mounted directory can mask underlying image contents. Data written into a volume does not reside in the container's standard writable layer; when the container is removed, named volumes normally persist. `docker inspect` reveals storage paths, yet **does not verify that data is backed up or synchronized properly**.

### 7.3. Distinguishing read-only rootfs from read-only mounts

A container can use `--read-only` to prevent writes to its root filesystem while mounting a writable volume at `/data`. Conversely, a container with a default writable root filesystem can attach a specific bind mount with `readonly`.

To verify properly, inspect **both**:

```bash
docker container inspect -f 'RootFSReadOnly={{.HostConfig.ReadonlyRootfs}}' inspect-lab
docker container inspect -f '{{json .Mounts}}' inspect-lab
```

Then, if verifying live write permissions, test safely on a dedicated test path. Never run write tests against paths containing secrets or production data.

## 8. Inspecting Lifecycle, Healthchecks, and Execution Results

Stored configuration does not mean a container is operating reliably. `.State` is where lifecycle troubleshooting begins.

```bash
docker container inspect -f \
  'Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' \
  inspect-lab

docker container inspect -f \
  'StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}}' \
  inspect-lab
```

- `Status`: typically `created`, `running`, `exited`, `restarting`, or equivalent.
- `Running`: boolean indicating whether the daemon considers the container running.
- `ExitCode`: meaningful as the run outcome once the main process finishes. **Do not treat ExitCode 0 while a container is still running as proof a job succeeded.**
- `OOMKilled`: daemon-recorded OOM kill indicator where tracked by Docker. Exit code `137` can have multiple causes and is insufficient by itself to prove OOM.
- `StartedAt`/`FinishedAt`: useful for checking runtime duration and restarts; "zero time" values appear when an event has not occurred yet.

Read healthcheck state without assuming every image configures healthchecks:

```bash
docker container inspect -f \
  '{{if .State.Health}}Health={{.State.Health.Status}}{{else}}Health=not-configured{{end}}' \
  inspect-lab
```

A container can be `running` with health `unhealthy`; conversely, `docker inspect` never executes HTTP or database readiness tests itself. To diagnose why an app fails, inspect `docker logs`, healthcheck output, events, and service probes. Health status exists only when configured on the image or container.

## 9. Comparing Compose Configuration Against Live Containers

In multi-service deployments, Compose represents the intended configuration, while containers created by Docker Engine are the objects to verify.

Minimal `compose.yaml` example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8090:80"
    environment:
      APP_MODE: "compose-demo"
    restart: unless-stopped
    mem_limit: 256m
    pids_limit: 64
    labels:
      team: "platform"
```

After running `docker compose up -d` in the directory containing the file, check:

```bash
docker compose config
docker compose ps
docker compose ps -q web
```

`docker compose config` outputs the resolved Compose model. `docker compose ps -q web` prints container ID(s) for service `web`; with multiple replicas, multiple IDs appear. To inspect each container, pass specific IDs to `inspect`:

```bash
container_id=$(docker compose ps -q web | head -n 1)
docker container inspect -f 'Name={{.Name}} Image={{.Config.Image}} Memory={{.HostConfig.Memory}}' "$container_id"
docker container inspect -f '{{json .NetworkSettings.Ports}}' "$container_id"
```

This snippet grabs **the first replica for illustration**; in multi-replica deployments, iterate and verify **every** container, as replicas might have been created at different times or with different settings. `head` and variable assignment use Bash/Linux/WSL syntax.

### Why does "drift" occur?

- Compose file was edited without recreating containers afterward.
- Deployment targeted a different Docker context or Compose project than intended.
- Environment variable interpolation differed across workstation, CI runner, and deployment host.
- Containers were created manually with CLI flags or extra overrides.
- An image tag was repushed while existing containers still run the old image ID.
- Supported runtime updates such as `docker update` changed settings not reflected in Compose files.

Useful reconciliation steps:

1. Verify **project and context** via `docker context show`, `docker compose ls`, and `docker compose ps`.
2. Capture intended configuration with `docker compose config` (output may contain sensitive data).
3. Fetch exact service/replica IDs via `docker compose ps -q`.
4. Inspect `.Image`, `.Config.Image`, `.HostConfig`, `.Mounts`, `.NetworkSettings`, and `.State` as needed.
5. Redeploy only after understanding the differences, rollout plan, and impact on data and traffic.

`docker inspect` cannot tell you **who** edited a config file, which **commit** introduced a change, or **why** drift happened. Combine labels, CI/CD logs, Git history, and deployment tracking.

## 10. Limits, Safety, and Writing Audit Reports

### 10.1. What cannot be concluded from `inspect` alone

**Metadata is not a complete measurement.** For example:

- `.HostConfig.Memory=268435456` shows the limit recorded by Docker; proving kernel enforcement requires inspecting cgroups and host config if in doubt.
- `.NetworkSettings.Ports` showing a binding does not prove firewalls, routing, or the app actually allow traffic through.
- `.Config.Env` does not prove the live environment of every process or that the app uses the values properly.
- `.State.Running=true` does not mean the service is ready; run health/readiness checks and functional tests.
- `.Config.User` does not prove all child processes use that UID or that privilege escalation is absent.
- `.Mounts` shows mount configuration, not that backups exist, data is synced, or every subpath has valid permissions.
- `.Config.Image` is the reference string at creation, often a tag; tracing exact artifacts requires checking image ID/digest and release metadata.

### 10.2. Avoid exposing sensitive configuration

`docker inspect` JSON can contain environment variables, labels, mount paths, network metadata, and details valuable to an attacker. Several fields may hold **passwords, tokens, or internal endpoints** if passed in configuration.

When sharing incident reports, extract **only needed fields**, redact sensitive data, and avoid pasting full raw JSON into public trackers. Rootful Docker daemon/socket access also carries host-level administrative power; restrict it to people and systems that genuinely need it.

Example of a compact, lower-sensitivity output query:

```bash
docker container inspect -f \
  'Name={{.Name}} ImageID={{.Image}} Status={{.State.Status}} Restart={{.HostConfig.RestartPolicy.Name}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  inspect-lab
```

In audit scripts, enforce proper error handling: if `docker inspect` returns a non-zero exit status or cannot find the container, never fall back to default values and report "PASS." When checking multiple containers, loop explicitly by ID to avoid mixing data across services.

### 10.3. Checklist before confirming applied configuration

| Question | Where to verify |
| --- | --- |
| Are we checking the right container and daemon? | Context, `.Id`, `.Name`, project labels |
| Is it the exact released image? | `.Image` and pipeline build/digest records |
| Are command, user, and environment variables right? | `.Config.Entrypoint`, `.Config.Cmd`, `.Config.User`, required env keys |
| Did the daemon record resource and restart policies? | `.HostConfig.Memory`, CPU, PIDs, `.HostConfig.RestartPolicy` |
| Are ports published to the intended host IP/port? | `.NetworkSettings.Ports`, `docker port`, network probes |
| Are volumes mounted at the right path with right permissions? | `.Mounts`, `docker volume inspect`, live permission checks |
| Are there unintended security flags? | `.HostConfig.Privileged`, `.HostConfig.ReadonlyRootfs`, capabilities, security opts |
| Is the container running and serving normally? | `.State`, healthcheck, logs, and functional checks |

## 11. Troubleshooting Common Issues

| Symptom | Related possibilities | How to verify |
| --- | --- | --- |
| `docker inspect` says `No such object` | Wrong name/ID, deleted, wrong context | `docker context show`, `docker ps -a`, use exact container ID |
| Huge JSON makes objects hard to tell apart | Inspected wrong image/network/volume or multiple objects | `docker container inspect`, `--type container`, `--format` |
| Memory shows `0` even though config specifies `256m` | Old container, wrong deploy, or limit not sent as assumed | Check `docker compose config`, ID, `.HostConfig.Memory` |
| Port appears in `ExposedPorts` yet unreachable from host | `EXPOSE` is declarative only; port not published or service not listening | `.NetworkSettings.Ports`, `docker port`, connection probe |
| `PortBindings` present yet no response from service | App unready, crashed, bound wrong interface/port, or firewall | `.State`, logs, healthcheck, live connection test |
| `.HostConfig.Binds` empty despite mounted volume | Mount created with `--mount` or another syntax | Check `.Mounts` and `.HostConfig.Mounts` |
| Edited Compose yet `inspect` still shows old values | Container not recreated or belongs to another project/context | Compare `Created`, service ID, Compose project |
| `Health` empty or missing | Container/image has no healthcheck configured | Check `.Config.Healthcheck`; never assume "healthy" |
| `.Config.User` is an empty string | No explicit user override in config | Check image default and live process UID |
| ExitCode `0` while server is still running | Container has not exited; exit code is not a final outcome yet | Inspect `.State.Status`, `.State.Running` |
| Output differs between two inspections | Restart, runtime update, or network/mount/lifecycle action | Record timestamps, container ID, `docker events`, deployment history |

### Self-Check Questions

1. **Does `mem_limit: 256m` in Compose prove the container is capped at 256 MiB?** Not yet. Verify the specific container with `docker inspect`, then verify cgroup enforcement if needed.
2. **Why inspect both `.Config.Image` and `.Image`?** `.Config.Image` records the referenced name/tag; `.Image` records the actual image ID used at creation.
3. **`ExposedPorts` lists `80/tcp`, yet `NetworkSettings.Ports` shows no host binding. Is the port published?** You cannot conclude it is published; inspect actual bindings.
4. **Does `ReadonlyRootfs=true` mean volume mounts are also read-only?** No. Check `.Mounts[].RW` and permissions at the mount path.
5. **If `.Config.Env` contains a token, should you paste the full JSON into a public ticket?** No. Extract only necessary fields and protect sensitive data.
6. **Should a container that is `running` yet `unhealthy` be considered ready to serve?** No; inspect health/probes and actual service behavior.
7. **If `docker inspect` cannot find a container, should a script return PASS using defaults?** No. Treat it as a lookup failure or wrong target object.

### Cleaning Up the Lab Environment

Once finished inspecting the two resources created in Section 3:

```bash
docker rm -f inspect-lab
docker volume rm inspect-lab-data
```

`docker rm -f` stops and deletes the container; the second command removes the named volume. **Never run the volume removal command if important data was placed into that volume.** If matching names already existed before this lab, do not run cleanup against those pre-existing objects.

## References

- [Docker Docs – docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): querying Docker metadata and formatting output.
- [Docker Docs – docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): container-specific fields.
- [Docker Docs – docker run](https://docs.docker.com/reference/cli/docker/container/run/): process settings and limits at creation time.
- [Docker Docs – Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU, RAM, and resource limits.
- [Docker Docs – Docker Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): inspecting Compose configurations and services.

**Mental model:** `docker inspect` is **the configuration and state record held by Docker Engine**. Confirm the target daemon/container, pick the right field group (`Config`, `HostConfig`, `Mounts`, `NetworkSettings`, or `State`) for your question, compare against intended configuration, and verify live enforcement via processes, cgroups, volumes, or network probes when necessary. Doing so uncovers deployment drift without confusing metadata with actual application execution.
