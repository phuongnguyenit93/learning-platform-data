# Role of daemon.json and Pre-Change Validation

## 1. Why Can a Small JSON File Affect Many Containers?

Imagine a server running an API, workers, a database, and supporting services with Docker Engine. The operator notices container logs are consuming too much space and wants to change the logging policy. A seemingly simple action is editing `/etc/docker/daemon.json` and restarting the Docker daemon.

However, this change is not equivalent to editing an environment variable for just the API:

- The Docker daemon (`dockerd`) is responsible for managing images, containers, networks, volumes, and many default behaviors across the **entire Engine**.
- A `daemon.json` file can affect how the Engine creates **new containers**, how images are pulled, or where data is stored.
- Changing certain options requires restarting the daemon, which can disrupt container management or impact workloads on the host.
- A syntactically valid JSON file can still contain options unsupported by the current daemon version, conflict with command-line flags, or cause network collisions.
- A wrong change, such as switching `data-root` without a data migration plan, can make the Engine see an empty data directory even though the old data has not been deleted.

Therefore, **pre-change validation** is part of safe operations, not a cosmetic step after editing the file.

```mermaid
flowchart TB
    A["Operator / automation"] --> C["Docker CLI / Docker API"]
    J["daemon.json"] --> D["Docker daemon (dockerd)"]
    F["Flags and service manager"] --> D
    C --> D
    D --> I["Images / storage"]
    D --> N["Networks / ports"]
    D --> V["Volumes"]
    D --> R["Container runtime / logging"]
    P["Compose project"] --> C
    X["Container-specific config"] --> P
```

**Lesson objectives:** Understand what `daemon.json` configures and what it does not; locate the right file across Linux/rootless/Docker Desktop/Windows; read key options; distinguish JSON validation from daemon settings validation; build a preflight–backup–validate–apply–verify–rollback workflow; and practice validating a logging change without disrupting a real Docker host.

## 2. Which Layer Does `daemon.json` Belong to in Docker Architecture?

Docker typically has three configuration layers that are easily confused:

| Layer | What it configures | Examples | Scope of impact |
|---|---|---|---|
| **Docker daemon** | Engine defaults and infrastructure behavior | `/etc/docker/daemon.json`, `dockerd` flags | Can affect many containers, images, and networks on an Engine |
| **Docker client** | How the CLI connects, authenticates, and displays | `~/.docker/config.json`, Docker context | The user/CLI calling the Engine; does not directly define daemon settings |
| **Container/application** | Workload user, ports, memory, env, mounts, healthcheck | Dockerfile, `docker run`, `compose.yaml` | The container/service created with that configuration |

### 2.1. Daemon Config Differs from Client Config

`daemon.json` is read by the **Docker Engine daemon**; `~/.docker/config.json` is used by the **Docker CLI**, typically holding client settings, credential helper configurations, or registry authentication references.

Do not edit `~/.docker/config.json` to configure `data-root` or `dockerd` network pools. Conversely, do not put registry passwords into `daemon.json` as a substitute for safe client credential management.

Docker context determines which Engine the CLI connects to. If a terminal uses a **remote context**, editing `/etc/docker/daemon.json` on your laptop may have no effect on the actual Engine being controlled.

### 2.2. Daemon Config Differs from `compose.yaml`

Docker Compose describes services. For example:

```yaml
services:
  api:
    image: example/api:1.2
    user: "10001:10001"
    ports:
      - "127.0.0.1:8088:8080"
    mem_limit: 512m
    restart: unless-stopped
```

This is a **structural example**, not a runnable image. A service's `user`, `ports`, memory limits, and restart policy **are not keys to put in `daemon.json`**. The daemon can provide certain global defaults, while Compose/containers have their own lifecycle configurations and supported overrides.

### 2.3. Docker Daemon and Compose Have Independent Effects

For example, after changing the daemon's logging defaults:

- **Newly created** containers can receive the new logging driver/options.
- **Existing** containers generally retain the logging config saved at creation time; check each container's `HostConfig.LogConfig`.
- `docker compose restart` only restarts the process inside an existing container and **does not guarantee container recreation** to pick up new logging defaults.
- `docker compose up -d` only recreates when Compose deems it necessary or when requested with appropriate flags; do not assume every container automatically changes logging just because the daemon restarted.

This is a classic example of why **"the daemon applied the config" differs from "all workloads are using the new config."**

## 3. Finding the Right `daemon.json` by Environment

### 3.1. Rootful Docker Engine on Linux

Common default path:

```text
/etc/docker/daemon.json
```

The file may not exist yet when Docker runs entirely on defaults or startup flags. The absence of the file is not necessarily an error.

The Docker daemon also supports `--config-file` to specify another path. Thus you must check **how the daemon is actually started**, rather than just assuming the default file is in effect.

### 3.2. Rootless Docker Engine on Linux

In rootless mode, the config path typically lives in the profile of the user owning the daemon, for example:

```text
~/.config/docker/daemon.json
```

If `XDG_CONFIG_HOME` is set, the location may be `$XDG_CONFIG_HOME/docker/daemon.json`. This file belongs to the **rootless daemon run by that user**, not the rootful service under `/etc/docker`.

A rootless daemon is usually managed by a systemd **user service** or a dedicated startup mechanism. Do not run `sudo systemctl restart docker` out of habit if the Engine in operation is a user's rootless daemon.

### 3.3. Docker Desktop on macOS/Windows

With Docker Desktop running Linux containers, Docker Engine typically runs inside a Linux environment managed by Desktop. Daemon configuration is controlled through **Docker Desktop → Settings → Docker Engine** (menu names may vary by version), which provides a JSON editor UI and its own apply/restart flow.

Do not assume editing `/etc/docker/daemon.json` on the **macOS host OS** or an arbitrary Windows path will configure the Engine inside the Desktop VM. Docker Desktop may also have organization-managed settings/policies where certain options are locked.

If Windows runs **Windows containers** with a properly configured Docker Engine, the daemon configuration path is typically documented at:

```text
C:\ProgramData\docker\config\daemon.json
```

Do not mix Linux container, Windows container, and Windows host semantics. Verify the Engine's `OSType` before applying storage, networking, or logging options.

### 3.4. Quick Reference Table

| Environment | Common location/management method | Key verification |
|---|---|---|
| Linux rootful Engine | `/etc/docker/daemon.json`, systemd or service manager | `docker context show`, `dockerd` flags, `systemctl cat docker` if using systemd |
| Linux rootless Engine | `~/.config/docker/daemon.json` or path per `XDG_CONFIG_HOME` | Check daemon-owning user, user service, context/socket |
| Docker Desktop Linux containers | Settings → Docker Engine screen and Desktop policy | Read Engine settings in Desktop, `docker info` |
| Windows containers / Windows Engine | `C:\ProgramData\docker\config\daemon.json` in supported setups | Check Docker service and Windows Engine config |
| Remote Docker Engine | Configuration file **on the remote daemon host** | `docker context show`, `docker info`, remote host operational access |

**Not every file named `daemon.json` is actually used by the current Engine.** You must verify the right host, right user, right config path, and right service manager.

## 4. JSON Syntax and How the Daemon Reads Configuration

Minimal example configuring rotation for the `json-file` logging driver:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

In this example:

- `log-driver` selects the default logging driver for **new containers** unless overridden.
- `log-opts` sets options for the driver; for Docker, **log option values in JSON must be written as strings**, even when values look like numbers or booleans.
- `"10m"` and `"3"` are **JSON strings**.

### 4.1. Basic JSON Errors

JSON requires:

1. Keys and strings enclosed in **double quotes**.
2. Elements and properties separated by commas in the right places.
3. **No trailing commas** in objects/arrays.
4. **No comments** like `//` or `#` in standard JSON files.
5. Never declaring duplicate keys and assuming the parser will error or prefer the version you want.

**Syntactically invalid** example, for reading only:

```text
{
  "log-driver": "json-file",
  "log-opts": {
    "max-file": "3",
  }
}
```

The comma after `"3"` is a trailing comma, making the JSON invalid. Another error pattern is writing `"max-file": 3`: the JSON **is syntactically valid**, but for Docker's `log-opts`, a numeric value does not match the required string type. Thus you must check both **JSON syntax** and **Docker daemon schema/semantics**.

### 4.2. `daemon.json` and `dockerd` Startup Flags Can Conflict

The Docker daemon accepts configuration from both the file and command-line flags. If the same directive is set in **both places**, the daemon may refuse to start due to duplicate configuration rather than picking one side automatically.

Example likely to cause a conflict:

- The Linux systemd unit starts `dockerd -H fd://`.
- An operator adds `"hosts"` to `daemon.json` to change the socket listener.
- Docker detects `hosts` specified in both the `-H` CLI flag and the JSON file.

**Do not "fix" this by enabling an unencrypted TCP socket.** The Docker API typically carries powerful host-level privileges; opening `tcp://0.0.0.0:2375` without proper authentication/TLS is a serious risk.

Before adding a key like `hosts`, check how Docker is started. If using systemd, you can inspect:

```bash
# READ-ONLY on a Linux host with systemd.
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart
```

Similarly, other options may be set by flags, service overrides, or platform policies. **A valid JSON file does not guarantee the daemon will start when combined with the service manager's configuration.**

## 5. Common Configuration Groups and Risk Levels

| Example group/key | Purpose | What to verify before changing |
|---|---|---|
| `log-driver`, `log-opts` | Default logging for new containers | Which options the driver supports, log rotation, `docker logs` readability needs |
| `data-root` | Path storing Docker Engine state | Disk space, filesystem, permissions, data migration, downtime, backup |
| `storage-driver` | Driver managing image/container layers | Kernel/filesystem compatibility, existing data, migration plan |
| `default-address-pools` | Default subnet allocation pools for some new networks | Overlaps with LAN/VPN/Kubernetes/CI subnets, remaining address capacity |
| `bip` and bridge settings | Adjust default bridge network | Routing/firewall/port publishing and container connectivity |
| `registry-mirrors` | Select registry mirror for supported image pulls | Trust, TLS, availability, cache policy, content identity |
| `insecure-registries` | Allow registries with weaker connection policies | MITM/spoofing risk, controlled security exception |
| `hosts`, TLS options | Define where the Docker API listens | `-H` flag conflicts, authentication, network access control |
| `live-restore` | Reduce container disruption during certain daemon unavailability events | Platform conditions, supported features, does not guarantee zero downtime |
| `debug` or metrics config | Aid Engine observability | Log volume, sensitive metadata, exposed metrics endpoints |
| `userns-remap` | Map container UID/GID via user namespaces | Bind mount/volume permissions, compatibility, impact on old containers |
| `iptables` and firewall-related options | How the Engine manages certain network rules | Port publishing, NAT, routing, and firewall policy |

The list above is not an exhaustive list of all valid keys/values. **Support varies by Docker Engine version, platform, and operating mode**; consult the relevant documentation and verify against the `dockerd` binary in use.

### 5.1. `data-root` Is a High-Impact Choice

Example:

```json
{
  "data-root": "/srv/docker-data"
}
```

This illustrates syntax, **not a requirement to change `data-root` for practice**. Changing `data-root` tells Docker Engine to look up managed data at a different path. If the new directory is empty, the Engine may show no previous images/containers/volumes even though the old data still sits in the old location.

Do not run a plain file copy while the daemon is still writing, do not change the storage driver at the same time, and do not delete `/var/lib/docker` on your own. A data migration process must account for stopping the daemon, consistency, permissions/SELinux, filesystem capabilities, disk space, rollback, and volume handling.

### 5.2. `storage-driver` Is Not a Harmless Optimization

Changing the storage driver can make old image/container layers **no longer visible under the new driver**, or impose distinct filesystem/kernel constraints. If stateful workloads rely on the writable layer instead of managed volumes, the risk is even higher.

For production, treat changing the driver as an **infrastructure migration**: backups, test environment, impact assessment on running containers, prepared rollback, and state recovery plan. Do not bundle a driver change with a small logging update in the same change.

### 5.3. `default-address-pools` Affects New Networks, Not Existing Ones

Example:

```json
{
  "default-address-pools": [
    { "base": "172.30.0.0/16", "size": 24 }
  ]
}
```

This is an **example range**, not a subnet range suitable for every company. A `/16` pool subdivided into `/24` networks can be allocated by the Engine to new user-defined networks under appropriate configurations.

Before using it, verify the range **does not overlap with LAN, VPN, cloud routing, Kubernetes, WSL, or existing networks**. Changing the pool does not automatically re-address existing Docker networks. When old networks need migration, plan to recreate them and re-verify connectivity.

### 5.4. Registry Mirrors and "Insecure Registry" Do Not Mean the Same Thing

`registry-mirrors` can reduce dependency on a single pull path or improve cache performance in supported cases. Mirrors still require proper permissions, TLS, availability, and content integrity mechanisms.

`insecure-registries`, by contrast, is an exception to how Docker connects to registries that can weaken authentication/transport security guarantees. **Do not use `insecure-registries` to "fix" broken TLS certificates in production** when a valid CA/certificate can be configured.

Even when pulling successfully from a mirror, tags remain mutable; to deploy the exact approved artifact, pin digests and verify provenance/signatures through a separate pipeline.

## 6. Pre-Edit Checks: Identify the Right Engine and Baseline State

You should not start directly with `sudo nano /etc/docker/daemon.json`. First answer: **"Which daemon am I editing, what workloads are running, and what is the baseline state?"**

### 6.1. Check Docker Context, Client, and Server

```bash
# Read-only commands; do not modify Engine configuration.
docker context show
docker context ls
docker version
docker info
```

In `docker version`, distinguish Client from Server. If the Server section is missing or `docker info` reports a connection failure, resolve connectivity/context or the currently broken daemon **before editing config**.

Compact output:

```bash
docker info --format \
  'Engine={{.Name}} OS={{.OSType}} Driver={{.Driver}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
```

The output helps identify:

- The Engine/host name the CLI is accessing.
- Whether it is a Linux or Windows container Engine.
- The current storage driver.
- The Docker Root Dir currently used by the daemon.
- The reported default logging driver.

**Do not use `DockerRootDir` to manually edit files inside Docker's data directory.** It only indicates where the daemon manages data; editing Docker metadata directly risks corrupting image/container state.

### 6.2. Build an Impact Inventory Before Restarting

```bash
docker ps -a
docker network ls
docker volume ls
docker system df
```

Depending on the environment, also record:

| Area | Preflight question | Impact to account for |
|---|---|---|
| Production containers | Which containers are running and which services lack replicas? | Downtime may affect users |
| Stateful workloads | Where are databases, volumes, uploads, and active writes located? | Consistency, backup, and recovery |
| Networking | Are there custom bridges, overlays, VPNs, or subnets? | Subnet overlap, lost routing and port publishing |
| Logging | What are the current log driver/options? | Changes to log storage, reading, and disk usage |
| CI/builders | Are builds, pulls, or deployment jobs running? | Jobs may be interrupted if the daemon restarts |
| Registry | Are there custom mirrors/credentials/certificates? | Pulls/builds may fail |
| Remote clients | Are external tools managing the Docker API remotely? | Connection loss during daemon restart |

Part of the inventory lies **outside Docker**, such as load balancers, alert rules, cron/CI, and backup agents. Consult the owners of those systems before changing Engine-wide options.

### 6.3. Determine Where Current Configuration Comes From

On Linux with systemd:

```bash
# READ-ONLY on the host actually running the daemon to be changed.
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart

# Read the config file only if it exists and is at the right path.
sudo cat /etc/docker/daemon.json
```

`systemctl cat docker` shows the main unit and drop-ins; `ExecStart` shows the `dockerd` launch line. Check whether the daemon uses a custom `--config-file`, `-H`, `--data-root`, or other flags that conflict with keys you plan to add to JSON.

Do not edit Docker's unit file/drop-in just to work around a JSON error without understanding the service activation mechanism. On a rootless Engine, inspect the corresponding **user service**; Docker Desktop has a different configuration flow.

## 7. Three Verification Levels: JSON, Daemon Schema, and Effective Configuration

A solid workflow distinguishes three verification levels:

```mermaid
flowchart LR
    J["Candidate JSON file"] --> S{"Valid JSON syntax?"}
    S -->|"No"| E["Fix brackets / commas / types"]
    S -->|"Yes"| V{"dockerd --validate passes?"}
    V -->|"No"| F["Fix option, data type, or version"]
    V -->|"Yes"| P["Assess flags, compatibility, impacts"]
    P --> A["Apply in change window"]
    A --> R{"Docker server and workloads OK?"}
    R -->|"No"| B["Rollback / recovery"]
    R -->|"Yes"| O["Record evidence and monitor"]
```

### 7.1. Level 1 — Syntactically Valid JSON

If `jq` is available:

```bash
# This parses JSON syntax only; it does not check Docker semantics.
jq -e . daemon.lab.json >/dev/null
```

This requires `jq` in the runtime environment. A JSON parser catches missing brackets/commas or invalid comments, **but does not know which Docker keys are supported**.

If `jq` is unavailable, another reliable JSON parser can be used, but visual inspection must never replace Docker daemon schema checks.

### 7.2. Level 2 — Validate with `dockerd` Itself

On a Linux Docker Engine whose binary supports this option:

```bash
# Example validating a separate lab file without affecting the running daemon.
dockerd --validate --config-file ./daemon.lab.json
```

For the live file on an Engine host with appropriate read permissions:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
```

When the installed Docker daemon version supports `--validate`, this mode **checks the config file without starting a new daemon**. Check `dockerd --help` and the documentation for your exact version to confirm flag support. On a Docker Desktop laptop, there may **not be a direct `dockerd` binary** in the host terminal; use the Desktop Engine settings validation/host mechanism instead of installing a second daemon just to test.

Important: `dockerd --validate` checks file validity within the tool's scope, but **does not simulate full runtime state, systemd flags, registry connectivity, collisions with real networks, or storage availability**. A file that passes validation can still cause startup failures in the real environment.

### 7.3. Level 3 — Observe the Engine After Applying

After the configuration is applied through a controlled procedure:

```bash
docker version
docker info --format \
  'Driver={{.Driver}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
docker network ls
docker volume ls
```

You must also test the **specific behavior of the change**, such as creating a new container and checking its logging config, or creating a test network in the expected range. `docker info` succeeding does not prove every new setting is valid for business workloads.

## 8. Non-Disruptive Lab: Prepare a Sample File and Validate First

This lab **does not edit `/etc/docker/daemon.json`**, does not restart the Docker daemon, and does not create or delete containers. It helps learners focus on JSON syntax, option types, and the initial validation workflow.

Prerequisites: a text editor and a `dockerd` binary supporting `--validate` if running the Docker validation step. When only the Docker Desktop CLI is available without a local `dockerd` binary, you can check JSON syntax locally and run the validation step in an authorized Engine administration environment.

### 8.1. Create a Dedicated Lab Directory

```text
daemon-config-lab/
└── daemon.lab.json
```

Contents of `daemon.lab.json`:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

`max-size` is the size threshold per log file per driver option; `max-file` is the number of log files retained when rotation occurs under `json-file` driver semantics.

**`json-file` is chosen in the lab** because its default mechanism is easy to observe on many Engines. In real systems, Docker also supports the `local` logging driver with different storage/rotation behavior. Do not switch drivers just because you saw this example.

### 8.2. Validate the Lab File

Inside `daemon-config-lab`:

```bash
# Optional if jq is installed.
jq -e . daemon.lab.json >/dev/null

# On a Linux host with a compatible dockerd:
dockerd --validate --config-file ./daemon.lab.json
```

The second command does not restart the running daemon. If the binary does not exist, **do not conclude the JSON is invalid**; that is a test-environment issue. If it returns an error, read the exact cause, version, and output before editing the file.

### 8.3. Try a Syntax Error

Copy to a **separate lab file** `daemon.invalid.json` with a trailing comma to observe error reporting:

```text
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
  }
}
```

Because this is **invalid JSON syntax**, the parser or `dockerd --validate` should report an error instead of treating it as an applicable configuration. Do not copy this broken example into a real daemon config file.

### 8.4. Try a Data Type Error

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-file": 3
  }
}
```

This is syntactically valid JSON, but **`max-file` is written as a number**, not a string. Since Docker daemon `log-opts` require string types, this can be rejected during validation. Fix it properly to `"max-file": "3"`; do not bypass checks by removing log rotation altogether without evaluating the impact.

### 8.5. What the Lab Demonstrates

| Result | What you may conclude | What you may NOT conclude yet |
|---|---|---|
| JSON parser succeeds | The JSON structure is parseable | That the daemon accepts all options |
| `dockerd --validate` succeeds | The file is accepted by the current binary within validation scope | That a real restart will cause zero downtime |
| Service manager has no conflicting flags | Reduced conflict risk | That network/storage and dependencies are guaranteed compatible |
| Post-rollout `docker info` matches | The current Engine reports the new configuration | That old containers automatically apply all new defaults |

**Only when all four appropriate check layers pass and a rollback plan exists** should you deploy a change to an Engine serving real workloads.

## 9. Specifically Assessing Logging Default Changes Before Applying

### 9.1. Check the Current Log Driver

```bash
docker info --format 'DefaultLoggingDriver={{.LoggingDriver}}'
```

On an uncustomized Engine, the default logging driver is often `json-file`. However, do not assume every Engine is the same: Docker Desktop, organization-managed infrastructure, and individual containers may be configured differently.

To inspect what driver/options a running container actually uses:

```bash
# Replace REAL_CONTAINER with an existing container name/ID.
docker inspect REAL_CONTAINER \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}'
```

Because `LogConfig` is stored in container configuration, changing the daemon default **does not guarantee** retrofitting existing containers.

### 9.2. Rotation Solves Only Part of Disk Pressure

With `json-file`, if rotation is not configured, logs can grow until storage limits are reached. Adding `max-size` and `max-file` caps the number/size of files managed by the driver per policy, but:

- Historical logs may already be huge, requiring a retention plan and actual inspection.
- Existing containers may retain old logging settings.
- Drivers like `journald`, `fluentd`, `awslogs`, and `local` have different options/behaviors.
- Not every driver supports `docker logs` and rotation in the same way.
- You should never manually delete files inside Docker's internal storage directories to relieve disk pressure.

### 9.3. "Having Logs" Does Not Mean "Storing Logs Safely"

If logs contain secrets, access tokens, or personal data, rotation only caps disk usage; **it does not satisfy security and compliance requirements**. You need log classification, redaction, access control, retention, forwarding to collectors, and backups if required.

In production, monitor metrics on disk usage, log throughput, drops/errors, and shipping latency to your observability backend. Switching from `json-file` to another driver can impact existing log collection pipelines.

## 10. Procedure for Changing `daemon.json` on a Linux Engine with systemd

This is a **controlled runbook for administrators**, not a script to copy and run straight in production. Service-affecting commands are clearly marked; before using them, verify operational policies, granted permissions, and maintenance windows.

```mermaid
flowchart TD
    A["Preflight: right host/context and impact"] --> B["Save original config / create backup"]
    B --> C["Prepare candidate file"]
    C --> D{"Validate JSON and dockerd config?"}
    D -->|"No"| E["Fix candidate, do not restart"]
    E --> C
    D -->|"Yes"| F["Check flags + compatibility"]
    F --> G["Change approval / maintenance window"]
    G --> H["Apply candidate file"]
    H --> I["Restart daemon per runbook"]
    I --> J{"Engine and workloads healthy?"}
    J -->|"No"| K["Roll back config and recover"]
    J -->|"Yes"| L["Record evidence, monitor, and close"]
```

### 10.1. Step 1 — Gather State and Confirm Authorization

```bash
# Read-only; DO NOT restart.
docker context show
docker version
docker info --format \
  'Engine={{.Name}} OS={{.OSType}} Driver={{.Driver}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
docker network ls
docker volume ls
```

Proceed only if the Docker context/host is correct, affected workloads are understood, necessary backups and a rollback plan exist, and daemon restart is authorized. In production, consider draining traffic to another node, pausing CI/build jobs, and notifying service owners.

### 10.2. Step 2 — Back Up the Current Configuration File

On a **Linux rootful Engine actually using `/etc/docker/daemon.json`**:

```bash
# POSIX shell; back up if the file currently exists.
STAMP=$(date +%Y%m%d-%H%M%S)
if [ -f /etc/docker/daemon.json ]; then
  sudo cp -a /etc/docker/daemon.json \
    "/etc/docker/daemon.json.bak.$STAMP"
fi
printf 'Backup stamp: %s\n' "$STAMP"
```

Record the **actual backup path** in the change record; do not rely on a `STAMP` variable from a terminal session that will close. If no file existed initially, record the **"no file existed" state** so rollback restores properly rather than leaving behind a stray config.

Backing up the file alone is insufficient when changing `data-root`, storage driver, or network topology. Those changes require dedicated plans for **data, state, and dependencies**.

Do not copy backups to locations writable by untrusted users, especially if the config holds endpoints or sensitive details. Grant config read access only where needed.

### 10.3. Step 3 — Draft a Separate Candidate Instead of Editing the Live File Directly

Example candidate adjusting only logging:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

If the daemon already has **other settings**, you must **merge them carefully** into the existing JSON; **do not overwrite the whole file with the example above**, as that would wipe out active registry, network, storage, or security configurations.

Create a candidate file such as `/tmp/daemon.json.next` in a trusted workspace and review the diff against the original file. When staging on a shared machine, manage file permissions and security rules carefully. If configuration management/IaC is used, review the change at the source and deploy via that system rather than editing manually and having automation overwrite it.

### 10.4. Step 4 — Validate the Candidate Before Applying

```bash
# If jq is available:
jq -e . /tmp/daemon.json.next >/dev/null

# On a Linux host with dockerd supporting validation:
sudo dockerd --validate --config-file=/tmp/daemon.json.next
```

Next, inspect the actual service manager flags:

```bash
sudo systemctl cat docker
sudo systemctl show docker -p ExecStart
```

Look for directives duplicated between the file and flags like `hosts`/`-H`. Also check IP/VPN addresses and storage if modifying related key groups. **Passing validation does not replace evaluating the real impact of a restart.**

### 10.5. Step 5 — Apply and Restart Inside the Change Window

Only after authorization to modify the daemon config on the right Linux host, follow your organization's file deployment process. An **illustration** staging on the same filesystem then replacing:

```bash
# ENGINE-MODIFYING OPERATION; DO NOT RUN IN A READING LAB.
# Candidate path has been validated and permissions controlled.
sudo install -m 0600 /tmp/daemon.json.next \
  /etc/docker/daemon.json.next
sudo dockerd --validate \
  --config-file=/etc/docker/daemon.json.next
sudo mv /etc/docker/daemon.json.next /etc/docker/daemon.json

# MAY DISRUPT WORKLOADS; execute only inside a change window.
sudo systemctl restart docker
```

`mv` between two names on the same filesystem generally swaps the file without exposing half-written state compared to editing the live file in place. However, **it does not by itself guarantee transactions/rollback, prevent races with configuration management**, or replace approval.

Some daemon options can be **reloaded** via `SIGHUP`/the service manager without a full restart, but **not every `daemon.json` key supports reload**. Consult the hot-reload list for your exact Engine version; until verified, **do not assume `systemctl reload docker` applies all changes**.

Do not run `sudo systemctl restart docker` on a Docker Desktop host or a rootless user service when that is not how the target Engine is managed. Those environments have their own workflows.

### 10.6. Step 6 — Verify After the Daemon Returns

```bash
# On a Linux Engine with systemd:
sudo systemctl is-active docker
sudo systemctl status docker --no-pager

# Via the same recorded Docker context:
docker version
docker info --format \
  'Engine={{.Name}} Root={{.DockerRootDir}} Log={{.LoggingDriver}}'
docker ps -a
```

Check applications further:

- Are containers in the state expected by the change plan?
- Have services configured to auto-restart come back up?
- Are networking, DNS, port publishing, and volume access still working?
- Do Docker pulls/builds connect to the right registries?
- Are log collectors/alert pipelines seeing new events?
- Are there any abnormal CPU/memory/disk spikes or restart counts?

**A daemon reporting `active` while multiple APIs cannot serve traffic is still a failed rollout.** Run appropriate smoke tests or business metrics checks.

### 10.7. Step 7 — Document and Monitor

The change record should contain: timestamp, Engine/version/context, `daemon.json` diff with **sensitive details redacted**, approver, backup path, validation commands and results, before/after service status, any errors encountered, smoke test outcomes, and the decision to keep or roll back the configuration.

When changing logging rotation, monitor disk usage and log collectors **after** creating new containers as well. When changing network pools, test creating a new network in a controlled environment and verify actual routes; existing networks are not migrated automatically.

## 11. Post-Rollout Lab: Proving New Containers Receive the Logging Default

This step applies to **a lab Engine where the operator has already successfully applied the logging configuration**. If you only completed `daemon.lab.json` in Section 8 without modifying a real daemon, the current log driver **will not change on its own**; output will reflect whatever configuration is actually running.

### 11.1. Compare Daemon Default with an Existing Container

```bash
docker info --format 'DefaultLoggingDriver={{.LoggingDriver}}'
docker ps -a

# If you have a container you manage, substitute its real ID:
docker inspect OLD_CONTAINER \
  --format 'Existing={{.HostConfig.LogConfig.Type}} {{json .HostConfig.LogConfig.Config}}'
```

Do not recreate a production database or worker just to check logging defaults. You may need to schedule applying changes per service according to individual rollout lifecycles.

### 11.2. Create a Brand-New Test Container

On the lab Engine, verify that the name `daemon-log-verify-lab` is not already in use:

```bash
docker ps -a --filter name=daemon-log-verify-lab

# Only if the name does not collide with someone else's container.
docker create --name daemon-log-verify-lab \
  alpine:3.20 sh -c 'echo logging-check; sleep 90'

docker inspect daemon-log-verify-lab \
  --format 'Driver={{.HostConfig.LogConfig.Type}} Options={{json .HostConfig.LogConfig.Config}}'

docker start daemon-log-verify-lab
docker logs --tail=5 daemon-log-verify-lab
```

The `alpine:3.20` image may need to be pulled if not in the local store. Inspecting the **new container** provides the relevant evidence that the default logging settings were applied at creation time.

If the daemon uses a driver supporting `docker logs`, you should see `logging-check`. Some logging drivers/collection paths do not support reading via `docker logs` the same way; check driver characteristics instead of concluding the container failed.

### 11.3. Clean Up Only the Lab Container

```bash
# Apply only to the exact container name created by this lab.
docker rm -f daemon-log-verify-lab
```

Do not run `docker system prune`, and do not delete the base image or containers outside the lab. If `max-size`/`max-file` do not match expected values, check the actual daemon config, flags, and container creation timestamp; do not immediately edit files again without evidence.

### 11.4. What Evidence Is Enough?

| Evidence | Assessment |
|---|---|
| `dockerd --validate` passed | Candidate is valid at the daemon check level |
| `docker info` reports desired log driver | Current daemon reports the corresponding logging default |
| **New** container has the right `HostConfig.LogConfig` | New default was actually applied at container creation |
| **Old** container keeps the previous driver | Expected behavior, not a bug |
| Log collector continues ingesting logs | Confirms the observability pipeline still works |

**Only after gathering sufficient matching evidence** should you declare that the logging change has been successfully rolled out to target workloads.

## 12. If the Docker Daemon Fails to Start: Controlled Rollback

If `systemctl restart docker` fails, **do not delete Docker data**, do not run `docker system prune`, and do not reset networks/volumes. First identify the startup error.

### 12.1. View Errors from the Service Manager

```bash
# READ-ONLY on the right Linux host using systemd.
sudo systemctl status docker --no-pager
sudo journalctl -u docker -b -n 100 --no-pager
```

Common errors:

- Invalid JSON syntax or invalid key name/value.
- Specifying the same directive in both the file and `dockerd` flags.
- Missing permissions to access a new `data-root` path.
- Storage driver incompatible with the filesystem.
- Network pool overlapping existing addresses or insufficient subnet range.
- Failure to open socket/listener due to port conflict or bad TLS configuration.

Read the error before performing any data deletion or movement. Logs may contain sensitive paths, hostnames, and metadata; do not share raw logs publicly without reviewing them.

### 12.2. Restore the Exact Original File

If you backed up the file before the change, use the **exact backup path from the change record**. **Template** example—do not run verbatim without replacing the placeholder:

```bash
# Perform only inside an authorized rollback procedure on the right host.
BACKUP=/etc/docker/daemon.json.bak.YYYYMMDD-HHMMSS
sudo cp -a "$BACKUP" /etc/docker/daemon.json
sudo dockerd --validate --config-file=/etc/docker/daemon.json
sudo systemctl restart docker
```

**Do not grab an arbitrary `.bak` file** if multiple backups or parallel automation runs exist. If **no `daemon.json` existed** before the change, rollback may require restoring the no-file state per runbook after confirming no other process/config management system owns the file.

### 12.3. Rolling Back the File Does Not Always Roll Back Data

If you changed `data-root` or the storage driver, started the daemon, and writes occurred, simply restoring the old JSON **does not merge the two data stores**. If you changed network addressing, new networks created under the new config may require separate handling.

Therefore distinguish:

- **Config rollback**: restoring the previous file/options.
- **Service rollback**: restoring the daemon, containers, traffic, and connectivity.
- **Data rollback**: restoring storage state through a consistent plan, with backups/snapshots as needed.

Changes to critical storage/network keys may not have a quick rollback; rehearse in staging and prepare a full recovery plan before the change.

### 12.4. When Should You Halt Rollout Instead of "Trying Restart One More Time"?

Halt/escalate when:

- Validation fails or the true config source is unclear.
- No verified backup exists for a stateful change.
- Production containers lack replicas or the maintenance window is unsuitable.
- There is an uncalculated network conflict with VPN/cloud routing.
- After rollback the daemon still fails to start or Docker Root Dir changed unexpectedly.
- There are signs of filesystem corruption, disk full, or lost volume access.

Retrying restarts without understanding the error can prolong the outage and muddy investigation logs. Prioritize a safe state and an approved recovery runbook.

## 13. Differences When Changing Daemon Config on Rootless, Desktop, and Remote Hosts

Do not apply the `sudo systemctl restart docker` runbook mechanically across all environments.

### 13.1. Rootless Engine on Linux

In rootless mode, the daemon runs under an ordinary user with its own file and service.

```bash
# Observe if the user service is managed by systemd.
systemctl --user status docker --no-pager
systemctl --user cat docker

# Common path; read only if it exists:
cat "$HOME/.config/docker/daemon.json"
```

Once the right rootless daemon is confirmed, a restart inside a change window can follow the user service workflow, such as `systemctl --user restart docker`. This is a **disruptive operation**, not a step to perform during a JSON validation lab.

Do not use `sudo` and accidentally edit rootful `/etc/docker/daemon.json` while the CLI is connected to a rootless Engine. Rootless mode also has distinct constraints around host networking, storage, cgroups, and filesystems; not all rootful options behave identically.

### 13.2. Docker Desktop

For Docker Desktop managing a Linux Engine:

1. Identify the right container mode and Docker context.
2. Open the Docker Engine config section in Desktop according to the current version's UI.
3. Back up the current JSON contents in accordance with organizational policy.
4. Edit the configuration and use Desktop's check/apply feature.
5. Apply/restart only after evaluating running workloads.
6. After Desktop finishes, verify `docker version`, `docker info`, and containers/networks.

Do not create `/etc/docker/daemon.json` on a macOS host and assume it configures the Linux Engine inside the Desktop VM. On enterprise-managed machines, policies may lock certain options or overwrite them automatically.

### 13.3. Remote Engine and Docker Context

```bash
docker context show
docker context ls
docker info --format 'RemoteEngine={{.Name}} Root={{.DockerRootDir}}'
```

If the context points to a remote daemon, the daemon config file lives on the **machine running the daemon**. `docker info` reports the remote server's configuration; it does not mean `/etc/docker/daemon.json` on your laptop is involved.

Do not issue a remote host restart without maintenance approval and an independent administrative access path to recover if the Docker API drops. **Out-of-band access** appropriate to the host's criticality is required.

### 13.4. Windows Engine

Docker running Windows containers has different storage, networking, service management, and file path semantics than Linux containers. The commonly used config path is `C:\ProgramData\docker\config\daemon.json` in supported Windows Engine setups, though you must confirm the exact Windows service and current version.

Linux systemd commands, `SIGTERM`, or `overlay2` cannot be copied verbatim. When modifying Windows Engine configuration, use Windows service management and validation per the appropriate documentation; always back up and ensure admin/rollback access before restarting.

## 14. Troubleshooting: Errors Before and After Editing `daemon.json`

| Symptom | Common cause | Check and remediation |
|---|---|---|
| `dockerd` fails to start after adding JSON | Invalid comma, bracket, or comment | Parse JSON, read daemon error, restore a passing candidate |
| JSON parses, yet `dockerd --validate` fails | Unsupported key, wrong data type, or invalid option | Check binary/version and schema; fix key/value |
| `log-opts.max-file` rejected | Written as number `3` instead of string `"3"` | Change to a JSON string and validate |
| Daemon reports same directive in flags and config | E.g., `-H` in systemd and `hosts` in JSON | Check `systemctl cat docker`/`ExecStart`, avoid duplicates |
| Edited `/etc/docker/daemon.json`, yet `docker info` unchanged | CLI targets remote/rootless/Desktop Engine or file is not the real config path | `docker context show` and check daemon service/config file |
| Daemon restart disrupts many containers | Inappropriate change window/traffic drain | Evaluate workloads, replicas, live-restore limitations, and runbook |
| Changed `log-driver`, yet old containers keep old driver | New defaults apply when creating new containers | `docker inspect .HostConfig.LogConfig`, roll out service recreation properly |
| `docker logs` unreadable after changing driver | Driver/collector lacks the same log-read API support | Check driver capabilities and log pipeline |
| Logs still fill disk after enabling rotation | Old containers kept old options, different log driver, or another disk pressure source | Check individual containers, `docker system df`, metrics, and file retention |
| Changed `data-root` and `docker ps -a` shows no workloads | Engine is looking at the new data directory | Check `DockerRootDir`, do not delete old data, plan rollback |
| Changed storage driver and images/containers "disappeared" | Old image layers are not read the same way by the new driver | Restore config per runbook; plan migration with backups |
| Newly created network has subnet conflict with VPN | Selected address pool overlaps routing outside Docker | Check network inspect/routing; pick a planned pool |
| Existing networks do not adopt the new pool | Pools do not rewrite existing networks | Migrate/recreate networks with control if truly needed |
| Port publishing stops after changing firewall/iptables option | Engine no longer manages NAT/rules as expected | Inspect Engine logs, firewall, and network transitions |
| Image pull via mirror fails | Mirror/TLS/auth/availability issue | Check registry access, certificates, and policy-compliant fallback |
| Adding insecure registry weakens the system | Bypassing TLS/trust checks instead of fixing CA | Use HTTPS and valid CA/certificates wherever possible |
| Docker API unexpectedly opens a network port | `hosts`/TLS options misconfigured | Stop exposing unprotected endpoints; investigate firewall, permissions, and config |
| `dockerd --validate` not found in terminal | Running on Docker Desktop host/CLI-only or another version | Check `dockerd --help` on the real daemon host; use appropriate workflow |
| `docker info` still fails after rollback | Underlying storage, flags, filesystem, or other daemon state issue | `journalctl`/service manager, escalate, do not delete root dir |
| Rootless config edited properly, yet daemon ignores it | Wrong user/XDG path or user service not reloaded/restarted properly | Verify user, config path, context, user service |
| Just-edited config gets overwritten | Managed by IaC/config management or Desktop org settings | Edit at the approved source of truth to prevent manual drift |
| Same file reused on Linux and Windows fails | Platform-incompatible keys/semantics | Separate configs by OS/Engine version and validate independently |
| CI reports daemon up, yet app still fails | Smoke tests, network, logging, or dependent services unverified | Verify readiness, logs, pulls, ports, storage, and business checks |

### 14.1. Categorizing Errors by Timing

**Pre-restart errors:** JSON/parser/schema/flags fail preflight. **Action:** halt the change without disrupting the daemon.

**Daemon restart errors:** systemd/Engine logs show startup failure or socket connection loss. **Action:** use an independent host admin path, read logs, roll back to the exact backup config, and touch storage/network only with evidence.

**Daemon comes up, yet workloads fail:** storage root, network rules, registry, log forwarding, or container lifecycle may differ from expectations. **Action:** check each layer, decide rollback based on impact, and never confuse `systemctl active` with healthy applications.

### 14.2. Diagnostic Flowchart

```mermaid
flowchart TD
    A["Error after editing daemon.json"] --> B{"Docker Server responds?"}
    B -->|"No"| C["Service status + journalctl"]
    C --> D{"JSON/flag/config path error?"}
    D -->|"Yes"| E["Restore backup, validate, restart right daemon"]
    D -->|"Unclear"| F["Escalate: storage/network/system dependencies"]
    B -->|"Yes"| G{"docker info shows expected config?"}
    G -->|"No"| H["Check context, rootless/Desktop, flags, and reload"]
    G -->|"Yes"| I{"New containers use right settings?"}
    I -->|"No"| J["Inspect container config and specific overrides"]
    I -->|"Yes"| K{"Workloads and observability OK?"}
    K -->|"No"| L["Smoke tests, logs, network/storage, rollback"]
    K -->|"Yes"| M["Record evidence, continue monitoring"]
```

## 15. When to Change Daemon Config vs. When to Change Compose?

Changes that look similar may belong to different responsibilities:

| Need | Preferred config point | Why |
|---|---|---|
| Set default logging for **all new containers** on the Engine | `daemon.json` `log-driver`/`log-opts` | Engine-wide default behavior |
| Set log rotation only for the API service | Compose `logging` | Narrow blast radius, avoids affecting other services |
| Limit memory/CPU of one worker | Compose service resource settings/`docker run` | Belongs to a single workload's resources |
| Change web host port | Compose `ports` | No need to modify daemon listeners |
| Change app user/capabilities | Dockerfile `USER`, Compose `user`/`cap_drop` | Container least privilege |
| Edit app environment/secrets | Compose/app config and secret manager | Never put app secrets in `daemon.json` |
| Change default subnet allocation for new networks | `daemon.json` `default-address-pools` | Engine-level network planning |
| Set a specific subnet for one network | Compose network `ipam` or network create command | Local per-project change |
| Move Docker data directory | `daemon.json` `data-root` with migration plan | Engine-wide storage impact |
| Attach a dedicated DB volume | Compose `volumes` or external storage provisioning | Application data lifecycle |
| Adjust DNS for a single container | Compose `dns`/run options as needed | Avoid changing DNS for all workloads unnecessarily |
| Remote Docker API access options | Daemon/service manager config + TLS/identity | Control-plane surface, high risk |

**Rule:** If a problem concerns only one service, first check whether it can be solved at the **service level** instead of setting Engine-wide defaults. Only change daemon-wide config when there is a clear shared operational reason.

### 15.1. Example Service-Specific Compose Logging

```yaml
services:
  api:
    image: example/api:1
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

This is an illustrative snippet. Applying it requires a real image/service and recreating the container via the appropriate Compose workflow; `docker compose config` validates YAML, but does not perform the rollout or verify log driver support.

This localized change can **reduce blast radius** when only the API needs its own policy. However, if all services need the same default rotation, daemon config can still be useful.

## 16. Checklist Before Merging a `daemon.json` Change

1. Have you confirmed the right **Docker context, Engine host, OS, and daemon mode**?
2. Have you verified the actual `daemon.json` path and whether a non-default `--config-file` is used?
3. Have you inspected `dockerd` flags/systemd drop-ins to avoid duplicate directives?
4. Have you read current values via `docker info` and built an inventory of containers/networks/volumes?
5. Could this change be made at the **Compose/container level** instead of across the whole Engine?
6. Is the candidate file **standard JSON**, free of comments, trailing commas, and duplicate keys?
7. Do data types, especially `log-opts` strings, match the Engine version documentation?
8. Have you run a JSON parser and `dockerd --validate` in a supported environment?
9. Have you checked network subnets, registry/TLS, disk, filesystem, and drivers for the modified keys?
10. If changing `data-root`/storage driver, do you have separate backups, a migration plan, and a rehearsal?
11. Have you verified the Docker API is not exposed on an unauthenticated endpoint?
12. Have you recorded the backup path and how to restore the **no-file** state if none existed initially?
13. Do you have approval, a change window, a drain/downtime plan, and out-of-band host access?
14. Do you recognize that `live-restore` or restart policies **do not guarantee zero downtime**?
15. Have you decided between reload and restart based on the **exact supported keys and version**?
16. After the change, do you verify the service manager, `docker info`, and actual container status?
17. For default changes, have you created a **new container** to verify actual options rather than inspecting only old containers?
18. Do you have smoke tests for services, networks, volumes, registry, and the log collector post-rollout?
19. Are metrics/logs monitored with clear rollback criteria if delayed issues appear?
20. Have you updated the source of truth/IaC/runbook and saved evidence of the change?

## 17. Self-Check Questions

1. What is the primary role of `daemon.json` in Docker Engine?
2. Why can editing `daemon.json` affect many containers even when you only intend to change logging?
3. How do `daemon.json`, `~/.docker/config.json`, and `compose.yaml` differ in responsibility layers?
4. What is the usual default daemon config path on rootful Linux?
5. Where can rootless Docker and Docker Desktop manage daemon config?
6. When the Docker CLI connects to a remote context, should you edit the config file on your laptop or on the daemon host?
7. If `daemon.json` does not exist yet, is Docker Engine necessarily broken?
8. Why does `"log-opts": {"max-file": 3}` parse as JSON yet fail as a properly typed Docker configuration?
9. Why does JSON disallow comments and trailing commas?
10. Why can having the same directive in both `daemon.json` and `dockerd` flags prevent the daemon from starting?
11. On Linux systemd, which commands display `ExecStart` and drop-ins for the Docker service?
12. What does `jq` or another JSON parser check? What steps are still missing?
13. What does `dockerd --validate --config-file` prove, and what does it not prove?
14. Why should you save `docker info`, container lists, and network lists before restarting?
15. If you change the default `log-driver`, why can old containers still use the old driver?
16. To verify new logging defaults, why should you inspect a **newly created** container?
17. Does changing `default-address-pools` automatically re-subnet existing networks?
18. If you change `data-root` to an empty directory and `docker ps -a` shows no old containers, does that mean old data was deleted?
19. Why does changing the storage driver require a migration procedure rather than being treated as a simple performance tweak?
20. Why should you avoid enabling an insecure registry or exposing an unprotected Docker TCP API to fix connection errors?
21. Is `systemctl reload docker` guaranteed to apply every daemon config key?
22. If the daemon fails to come up after a restart, where should you read errors before deleting/moving Docker data?
23. Does rolling back the config file automatically roll back data written in a new `data-root`?
24. Why can an Engine reporting `active` still fail rollout success criteria?
25. When should you choose Compose `logging` instead of editing `daemon.json`?
26. Why should Docker Desktop Linux Engine not be configured by guessing file paths on a macOS/Windows host?
27. If JSON is managed by configuration management, why can manual edits on the host be overwritten?
28. What types of evidence are required to confirm a successful logging defaults change?

### Reference Notes

- **Questions 1–3:** `daemon.json` configures the daemon/Engine; client config adjusts the CLI; Compose configures services/containers.
- **Questions 4–7:** Rootful Linux typically uses `/etc/docker/daemon.json`, rootless has user config, Desktop uses the Engine UI; remote contexts point to remote daemons. Without a file, Docker still runs via defaults/flags.
- **Questions 8–13:** JSON syntax differs from the Docker schema. `log-opts` require strings, and duplicate flags can conflict. `jq` checks syntax; `dockerd --validate` checks the file within the binary's scope, without simulating a rollout.
- **Questions 14–17:** Preflight builds a baseline; logging defaults typically apply to new containers; network pools do not rewrite old networks.
- **Questions 18–20:** Changing `data-root` can point the Engine to another data store; storage drivers require migration. Docker API/TLS and registry trust are security boundaries to protect.
- **Questions 21–24:** Not all keys support hot-reload. On restart failure, read service logs, roll back to the right backup, and distinguish config from data. An active Engine does not guarantee healthy workloads.
- **Questions 25–28:** Prefer service-level changes where possible, use the right UI/platform, maintain one source of truth, and verify both the daemon and a new container.

**Conclusion:** `daemon.json` is a critical configuration point for **Docker Engine**, not a file for casually tweaking application-specific parameters. A safe change must begin with identifying the right Engine/config path, reading the baseline and startup flags, assessing blast radius, backing up, validating **JSON syntax + `dockerd --validate`**, applying inside a change window, and verifying both the daemon and workloads. Changes to logging, network pools, registries, storage, or the Docker API have vastly different impact levels; with prepared rollback and post-rollout evidence, operating Docker becomes controllable, traceable, and recoverable rather than relying on trial-and-error in production.
