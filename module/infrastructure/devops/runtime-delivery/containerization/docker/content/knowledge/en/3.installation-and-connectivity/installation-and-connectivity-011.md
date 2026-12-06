# Distinguishing CLI Configuration, Daemon Configuration, and Application Configuration

## 1. Why Separate the Three Configuration Layers?

`docker run -e APP_MODE=staging nginx:alpine` is typed in a terminal, yet `APP_MODE` is not a setting of the Docker CLI program. The CLI simply accepts commands and dispatches requests; the Docker daemon manages the Engine; the container receives environment variables; and the application inside the container decides how to use that value.

Confusing configuration layers causes many common pitfalls: switching Docker contexts yet wondering why the app still connects to the wrong database; editing `daemon.json` and expecting existing containers to pick up new env vars; changing `.env` while a running process keeps configuration locked in when its container was created; or setting proxy variables inside a container and wondering why the Engine fails to pull images.

In the **Installation and Connectivity** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module, this lesson builds the foundation for operating Docker Engine, images, containers, networks, volumes, Dockerfiles, BuildKit, and Compose, while supporting resource optimization, supply chain security, and deployment troubleshooting.

After this lesson, learners will be able to:

- Identify **who reads**, **where it is read from**, **what scope it applies to**, and **when it takes effect** for any Docker setting.
- Distinguish `~/.docker/config.json` and Docker contexts from `daemon.json`, `compose.yaml`, Dockerfiles, and application config files.
- Use inspection commands for CLI, Engine, and containers to pinpoint the exact layer experiencing an issue.
- Explain the difference between environment variables for the CLI process, the daemon, and the application.
- Apply configuration changes safely and reproducibly across development, testing, and production.

## 2. The Three-Layer Model

```mermaid
flowchart TB
    U["User or CI"] --> CLI["Docker CLI / plugins"]
    CLICFG["CLI: flags, context, DOCKER_HOST, DOCKER_CONFIG, config.json"] --> CLI
    CLI -->|"Docker Engine API"| D["Docker daemon (dockerd)"]
    DCFG["Daemon: daemon.json, service flags, daemon environment"] --> D
    D -->|"Creates / manages"| C["Container and runtime config"]
    APP["Dockerfile ENV, -e, --env-file, Compose, app config, secrets"] --> C
    C --> PROC["Application process"]
    D --> R["Networks / volumes / logging / image management"]
```

Each component has distinct responsibilities:

| Criterion | CLI configuration | Daemon configuration | Application / container configuration |
| --- | --- | --- | --- |
| Who reads it? | `docker` process or CLI plugins | `dockerd` process on the Engine server | Runtime on container creation and/or application process |
| Purpose? | Choose endpoint, context, client auth, output formatting | Engine defaults and operational policies | Workload launch, env vars, files, networks/mounts, program arguments |
| Where is it located? | Machine running CLI, user profile, or shell session | Machine running the daemon/Engine | Deployment files, images, and container/app configs |
| Examples | `docker --context staging ps`, `DOCKER_HOST` | `/etc/docker/daemon.json`, Docker systemd config | `docker run -e`, `compose.yaml`, `ENV`, `config.yaml` file |
| How to check | `docker context show`, `docker context ls` | `docker info`, service status/logs | `docker inspect`, `docker compose config`, app logs and behavior |
| When do changes apply? | Usually on subsequent CLI commands | Once daemon loads config (may need reload/restart) | Usually when recreating containers or when the app reads/reloads config |

**One CLI command can carry arguments belonging to a different layer.** In `docker run --memory 512m -e APP_MODE=prod ...`, the CLI forwards resource limits and environment variables into a container-creation request. It does not edit CLI config files or change daemon-wide defaults.

**One CLI machine can control multiple Engines**, including remote Engines. With Docker Desktop, the Engine runs inside a Desktop-managed environment; Linux daemon config paths do not necessarily sit on the host OS running your terminal.

## 3. Docker CLI Configuration

### 3.1 CLI Is a Client Program

The Docker CLI parses commands, picks an endpoint, and calls the Docker Engine API. It does not run containers directly or manage daemon storage files. These two commands answer different questions:

```bash
docker --version
docker version
```

`docker --version` confirms the CLI is present and prints the **client** version even without a reachable daemon. `docker version` reports both **Client** and **Server** when communication with the Engine succeeds. Seeing Client without Server means you must check connectivity, access permissions, or daemon status.

### 3.2 Sources of CLI Configuration

| Source | Examples | Effect |
| --- | --- | --- |
| Command-line flags | `docker --context staging ps` | Selects Engine for that specific command |
| CLI environment variables | `DOCKER_HOST`, `DOCKER_CONTEXT` | Selects endpoint or context when running commands |
| Config directory var/flag | `DOCKER_CONFIG` or `docker --config ...` | Selects where the CLI reads user configuration |
| Docker context | `default`, `desktop-linux`, or custom contexts | Bundles endpoint and connection settings to an Engine |
| Client config file | `~/.docker/config.json` | Customizes CLI behavior, credential helpers, output formats |
| CLI plugins | `docker compose`, `docker buildx` | Have additional project files and plugin/builder configs |

On Windows, the default location corresponds to `%USERPROFILE%\.docker\config.json`. On Linux and macOS, it is typically `~/.docker/config.json`. Context definitions live in separate subdirectories under the Docker config folder; do not assume all settings reside in a single JSON file.

Example of **a single key** in client config to customize container listing format:

```json
{
  "psFormat": "table {{.ID}}\t{{.Names}}\t{{.Status}}"
}
```

This `config.json` snippet illustrates syntax and must not overwrite your real config: keep existing keys intact, especially credential helpers and context data. `psFormat` is a CLI-side display setting and does not alter how the Engine stores containers.

### 3.3 Checking Docker Context

```bash
docker context ls
docker context show
docker context inspect default
```

- `docker context ls` lists contexts and marks the active one.
- `docker context show` prints the active context name.
- `docker context inspect default` describes the `default` context; substitute another name to inspect a different target endpoint. Output may contain connection details that should not be shared publicly.

For example, if provisioned with a `staging` context:

```bash
docker --context staging ps
```

This sends requests to the **Engine targeted by the staging context**. It does not alter `APP_MODE` or make an app automatically connect to a staging database. `DOCKER_HOST`, `DOCKER_CONTEXT`, and CLI flags all influence endpoint selection; avoid conflicting overrides and verify output before running mutating commands. Do not combine `--host` and `--context` in the same command.

### 3.4 Registry Credentials Are Not Daemon Access Rights

`docker login` authenticates against a **container registry**. The CLI can use a credential helper/store to save secrets securely. Without a proper credential helper, some credentials may reside in `config.json` in reversibly encoded form rather than secure standalone storage.

Logging in to a registry does not prove the daemon is reachable; conversely, `docker ps` working does not mean you have permission to pull every private image. Separate **the CLI user**, **Docker API access rights**, and **registry accounts**.

## 4. Docker Daemon Configuration

### 4.1 Where Does the Daemon Read Configuration?

`dockerd` is the **Engine server** service process. It typically reads settings from a JSON config file, service startup flags, and daemon process environment variables.

| Environment | Common config location / mechanism |
| --- | --- |
| Rootful Linux Engine | `/etc/docker/daemon.json` |
| Rootless Linux Engine | Usually `~/.config/docker/daemon.json` under the daemon account, honoring `XDG_CONFIG_HOME` if set |
| Windows Server Docker Engine | Usually `C:\ProgramData\docker\config\daemon.json` |
| Docker Desktop | Engine settings via the Desktop UI and Desktop-managed mechanisms, depending on version |

If a CLI on your laptop controls a remote daemon on a server over SSH, editing `/etc/docker/daemon.json` on your **laptop** will not change the server's daemon. Confirm the exact target host and service manager before editing.

### 4.2 Example Default Logging Configuration

Sample `daemon.json` snippet for the `json-file` logging driver:

```json
{
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  }
}
```

Meaning:

- `log-driver` sets the default logging driver for **newly created containers**.
- `max-size` caps each log file's size before rotation per the driver.
- `max-file` sets how many rotated log files are retained.
- Values inside `log-opts` in JSON are **strings**, even when they look numeric.

This illustrates syntax only, not an instruction to overwrite an existing `daemon.json`. Containers created before the daemon applied new logging defaults generally **retain** their original logging driver and options.

After editing daemon configuration, some settings can be reloaded while others require a daemon restart depending on the key and Docker version. Validate the config and avoid conflicts with `dockerd` startup flags: specifying the same option in both JSON and CLI flags can prevent the daemon from starting.

### 4.3 Checking Daemon State and Defaults

```bash
docker info
docker info --format '{{.LoggingDriver}}'
docker version
```

`docker info` returns data from the **Engine currently selected by the CLI**, even if remote. `LoggingDriver` shows the daemon's reported default driver, while individual containers may override logging settings.

On a Linux host with systemd managing Docker Engine as a service:

```bash
systemctl status docker
```

This checks the **local Linux host service**; it does not query a remote daemon that the CLI happens to target. This command does not apply directly on Windows/macOS running Docker Desktop.

### 4.4 What Typically Belongs to the Daemon?

| Category | Examples | Effect |
| --- | --- | --- |
| Default logging | `log-driver`, `log-opts` | Logging rules for newly created containers |
| Engine networking | Default address pools, bridge, and supported DNS options | How the Engine provisions networks |
| Registries | Mirrors, proxies, or supported TLS trust settings | How the daemon communicates with image sources |
| Engine storage | Data root and selected storage options | Where the daemon manages images/metadata and container filesystems |
| API listeners | Sockets, TLS, listen options | How clients are allowed to reach the daemon |
| Daemon execution mode | Rootless/rootful and service unit settings | Engine privileges and operational model |

Not all container resource limits are declared in `daemon.json`. Flags like `--memory` or CPU limits are typically **per-workload settings** passed at container creation time and enforced by the daemon/runtime.

## 5. Application and Container Configuration

### 5.1 Runtime Environment Variables

The command below launches a temporary Alpine container and passes an environment variable **into the container**:

```bash
docker run --rm --name config-demo-011 -e APP_MODE=staging alpine:3.21 printenv APP_MODE
```

Expected output:

```text
staging
```

`-e APP_MODE=staging` does not alter `DOCKER_CONTEXT`, `DOCKER_HOST`, or `dockerd`'s process environment. It is a **container creation parameter**, even though invoked via the CLI. `--rm` removes the container once the process exits; the pulled Alpine image remains cached in the Engine.

### 5.2 Dockerfile `ARG` and `ENV`

An illustrative Dockerfile:

```dockerfile
FROM alpine:3.21
ARG BUILD_VARIANT=standard
ENV APP_MODE=production
CMD ["printenv", "APP_MODE"]
```

- `ARG BUILD_VARIANT` is a build-time argument used while building the image; it does not persist automatically into the runtime environment.
- `ENV APP_MODE=production` is persisted as a **default value inside the image**, inherited by containers created from it.
- `docker run -e APP_MODE=staging image-name` overrides the default `ENV` value when **creating the container**.
- `ARG` and `ENV` are unsuitable for passwords or tokens. With BuildKit, use secret mounts or SSH mounts for build steps needing secret access.

Rebuilding an image after editing a Dockerfile does not cause already-running containers to adopt the new image or `ENV`. Deploying the change requires updating the image and **recreating containers** via an appropriate deployment workflow.

### 5.3 Compose Is a CLI Tool; `compose.yaml` Describes the Workload

`docker compose` is a client-side plugin that reads a model from `compose.yaml` and calls the Docker API to create containers, networks, and volumes. Keys like `environment`, `command`, `ports`, and `volumes` describe **application runtime configuration**, not `dockerd` daemon settings.

Example `compose.yaml`:

```yaml
services:
  demo:
    image: alpine:3.21
    command: ["printenv", "APP_MODE"]
    environment:
      APP_MODE: ${APP_MODE:-development}
```

`.env` file in the same project:

```dotenv
APP_MODE=staging
```

Inspect the resolved model and run the task:

```bash
docker compose config
docker compose run --rm demo
docker compose down
```

Without a higher-precedence override, Compose interpolates `APP_MODE` from `.env` as `staging`. The container receives that variable because the service explicitly declares it under `environment`. `docker compose run --rm demo` prints `staging` and removes the temporary container.

**Three easily confused concepts:**

1. Compose's **`.env` file** primarily supplies variables for **model interpolation**. Defining a variable in `.env` does not inject it automatically into every container.
2. A service's **`env_file:`** attribute injects variables from the specified file into the **container's environment**.
3. A service's **`environment:`** attribute declares variables directly in the service definition; when the same key appears in both `environment` and `env_file`, `environment` generally takes precedence under Compose rules.

Environment variables in the shell invoking Compose can also take precedence over `.env` during interpolation. Consequently, the same `compose.yaml` can resolve differently in CI vs. on a laptop. `docker compose config` is handy for inspecting the resolved model, yet its output may expose sensitive values—never post it to public logs.

### 5.4 Application Config Files and Bind Mounts

Applications can also read their own YAML/JSON config files, secrets, or command-line flags. For example, if a Linux host already holds `/srv/myapp/config.yaml`, you can mount it read-only into a container:

```bash
docker run --rm --mount type=bind,src=/srv/myapp/config.yaml,dst=/app/config.yaml,readonly my-app-image:1.0
```

`my-app-image:1.0` is an illustrative image name; running it requires an actual matching image and app. The bind mount source path lives on **the host running the daemon**, not automatically on the laptop running the CLI. Read-only mode prevents the container from modifying the file, though it does not replace proper secret protection.

If the application reads its config file only once at startup, editing the host file does not guarantee the app notices the change. The app may need a reload signal, restart, or container recreation depending on what it supports.

### 5.5 Environment Variables, Config Files, and Secrets Differ

Environment variables are convenient for non-sensitive settings, yet they can surface in inspect output, logs, crash reports, or monitoring tools if mishandled. Secrets should be delivered through supported secret mechanisms with strict read permissions. Never consider `-e PASSWORD=...` secure merely because the value is absent from source code.

Container attributes such as networks, mounts, CPU/RAM limits, and published ports are likewise **workload settings**, enforced by the Engine when creating/running the container. Application-internal settings, such as a database hostname or the port the app listens on, must be understood and applied by the application itself.

## 6. Effective Scope and Precedence

The three layers do not share a single global precedence order because each answers a different question:

- CLI answers: **"Which Engine receives the request?"**
- Daemon answers: **"How does the Engine operate?"**
- Container/app answers: **"With what configuration does this workload run?"**

Within each layer, multiple sources can override one another:

| Scenario | Controlling source | Result |
| --- | --- | --- |
| Default context is `dev`, command passes `--context staging` | Command-line CLI flag | Request goes to the declared staging Engine |
| Shell has `DOCKER_HOST` or `DOCKER_CONTEXT` set | Environment variables and CLI flags per endpoint selection rules | May target a different endpoint than the saved default context |
| Daemon sets default log driver; container sets `--log-driver` | Container creation flag vs. daemon default | Container gets its own log driver |
| Dockerfile sets `ENV APP_MODE=production`, `docker run -e APP_MODE=staging` | Runtime value at container creation | App sees `staging` |
| Compose uses `environment: APP_MODE: ${APP_MODE}` and `.env` | Compose interpolation, then container creation | Interpolated value reaches the container |
| App listens on port 8080; Docker publishes `-p 9090:8080` | App config and host port mapping independently | Container listens on 8080; host exposes 9090 where networking permits |

### 6.1 When Do Changes Take Effect?

| Change | Typically takes effect when |
| --- | --- |
| `docker context use ...` | Subsequent CLI commands, unless overridden by higher-priority sources |
| `~/.docker/config.json` | New CLI invocations reading the relevant settings |
| `daemon.json` | Daemon loads config via reload/restart as supported by the key and version |
| Daemon default logging | Containers created **after** config applies; existing containers keep prior settings |
| `-e` or `--env-file` in `docker run` | Creating a **new container** with the new values |
| `compose.yaml` or `.env` | Compose reapplies the model and recreates containers as needed |
| Dockerfile `ENV` | Building a new image, then deploying a new container from it |
| Bind-mounted config file | Contents inside container reflect changes; app pickup depends on reload/restart behavior |

`docker restart <container>` only restarts **the existing container**; it does not load a new set of `docker run -e` flags. Changing `ENV` or container creation settings typically requires replacing the container with a newly created one. Similarly, Docker Compose recreates service containers when declared config changes and you apply it.

## 7. A Classic Pitfall: Proxies

Proxies illustrate the independence of the three layers clearly.

| Setting | Who applies it? | Effect |
| --- | --- | --- |
| `HTTP_PROXY` / `HTTPS_PROXY` set for `dockerd` via supported mechanism | Daemon | Daemon uses proxy for outbound calls, such as contacting registries |
| Proxy configured for builder per driver and settings | Builder/BuildKit | Build steps or source fetches can use the provided proxy |
| `proxies` section in `~/.docker/config.json` | Docker CLI injects settings for containers/builds | Supplies proxy vars to containers/builds; **does not** set daemon proxy |
| `docker run -e HTTP_PROXY=...` | Processes inside the container | Affects only programs inside that container honoring those env vars |
| Proxy vars in the terminal running CLI | Client programs supporting those vars | Separate scope from both daemon and app |

If `docker pull` fails because the daemon cannot reach a registry, adding `HTTP_PROXY` to the **application container** does not fix the pull process's network path. Conversely, if an app inside a container cannot call an external API, the daemon may still pull images fine—inspect proxy config at the app layer.

How daemon and builder proxies are declared varies by version, OS, and driver. Identify **which process opens the network connection** before editing settings.

## 8. Practice: Inspecting All Three Scopes Without Editing the Daemon

Prerequisites: Docker CLI installed, access to a test Engine, and ability to pull `alpine:3.21` if not cached. These commands only read state or run temporary auto-removed containers; they do not require editing `daemon.json`.

### Step 1 — Inspect CLI Config and Connectivity

```bash
docker --version
docker context ls
docker context show
docker version
```

Record the context name, expected endpoint, and Client/Server status. If Server errors, resolve connectivity or daemon permissions before attempting to run containers.

### Step 2 — Inspect the Target Daemon

```bash
docker info
docker info --format '{{.LoggingDriver}}'
```

This comes from the **Engine selected by the CLI**. If targeting a remote Engine, it does not inspect your laptop's local daemon.

### Step 3 — Application Config Run #1

```bash
docker run --rm -e APP_MODE=practice alpine:3.21 printenv APP_MODE
```

Expected output: `practice`.

### Step 4 — Change Only Application Config

```bash
docker run --rm -e APP_MODE=review alpine:3.21 printenv APP_MODE
docker context show
docker info --format '{{.LoggingDriver}}'
```

Expected first output: `review`. Context and Engine logging driver do not change just because you changed an environment variable in a new container.

### Step 5 — Prediction Question

If a running container already has `APP_MODE=practice` and you run `docker restart` without recreating the container, will it pick up `APP_MODE=review`? **No.** Restart reuses the configuration of the already-created container. Changing runtime environment requires recreating the container with the new configuration.

## 9. Diagnosing Errors by Configuration Layer

| Symptom | Where to check first | How to isolate |
| --- | --- | --- |
| `docker` command missing | CLI | Check installation and `PATH` |
| `docker --version` works, `docker ps` fails to connect | Endpoint/daemon/permissions | `docker context show`, `docker version`, target daemon status |
| `docker ps` shows containers from the "wrong host" | CLI | Check context, `DOCKER_HOST`, `DOCKER_CONTEXT`, and flags |
| `docker login` succeeds, private image pull fails | Registry/daemon/builder | Check registry identity, image name, and network path from the puller |
| Editing `daemon.json` breaks daemon startup | Daemon | Check JSON syntax, duplicate flags, service logs, and option support |
| Changing default logging leaves old containers unchanged | Daemon and container config | Check `HostConfig.LogConfig` in `docker inspect`; evaluate recreation |
| Editing `.env`/Compose leaves app using old variables | Compose/container | `docker compose config`, confirm service container was recreated |
| Container calls DB on `localhost` and fails | App/network | `localhost` inside a container is the container itself; check DNS/service name and network |
| Pull fails when proxy is only set via `docker run -e` | Daemon/builder | Check proxy settings of the process performing the pull |
| Editing bind-mounted file leaves app using stale values | Application | Check whether app supports hot reload or needs restart, plus mount path/read rights |
| CI behaves differently from laptop using the same `compose.yaml` | CLI/Compose/daemon | Compare context, builder, shell env, `.env`, and secrets supplied to workload |

Practical diagnostic checklist:

1. **Which Engine is the CLI targeting?** Run `docker context show`, `docker version`.
2. **Is that daemon responsive?** Run `docker info`; if it fails, check permissions, endpoint, and service status.
3. **What config did the container actually receive?** Check `Config`, `HostConfig`, `Mounts`, and `NetworkSettings` in `docker inspect <container>`. Never expose env vars holding secrets.
4. **Where does the application read its config?** Cross-check env vars, files, secrets, CLI flags, and the app's own precedence order.
5. **Which component needs reloading or recreating?** Switching contexts, editing the daemon, rebuilding images, or updating Compose each imply different actions.

## 10. Security and Configuration Governance

**CLI:** protect user config directories, SSH keys, and credential stores/helpers. Docker API access must be controlled separately; on a rootful daemon, Docker socket access can equate to very high host privilege.

**Daemon:** manage `daemon.json` and service settings through change control and validate before restarting; avoid unauthenticated/unencrypted TCP APIs or arbitrary socket permissions. Prefer SSH or properly verified TLS for remote access.

**Application:** version-control non-sensitive configs in Compose and repositories; supply secrets via supported secret managers. Avoid committing `.env` files containing passwords, baking secrets into Dockerfile `ARG`/`ENV`, or leaking secrets into logs or build caches. Use read-only mounts for static configs where practical and guard host file permissions.

**Deployment:** configurations must be reproducible through images, Compose/pipelines, and configuration management. Never treat manual edits inside a running container as a durable configuration source.

### Choosing the Right Configuration Layer

| Need | Layer to modify |
| --- | --- |
| Switch from dev Engine to staging | CLI context/endpoint |
| Change how `docker ps` formats output | CLI config or flag |
| Default logging for new containers | Daemon |
| Where Engine stores images and data | Daemon/storage and migration procedure |
| `APP_MODE=production` for a service | Container/app configuration |
| Database address used by the app | App configuration and appropriate network |
| Mount a config file for the app | Container/Compose configuration |
| Configure proxy for daemon image pulls | Daemon and registry connectivity |
| Configure proxy during image build steps | Builder/BuildKit/build args |
| Authenticate to a registry from the CLI | CLI credential helper and registry auth |

## 11. Self-Check Questions

1. **Does switching context from dev to staging automatically change `APP_MODE`?** No. Context selects the Engine; the app gets its own config when the container is created.
2. **What does `docker --version` succeeding while `docker ps` fails prove?** The CLI is present, while Engine connectivity or API permissions are not established.
3. **Does `~/.docker/config.json` replace `daemon.json`?** No. Two different processes read them, potentially on two different machines.
4. **Does changing `ENV` in a Dockerfile and rebuilding make existing containers pick up the new value?** No; you must deploy the new image and recreate containers to change image/runtime settings.
5. **Do variables in Compose's `.env` automatically enter every container?** No. They primarily drive interpolation; the service definition must pass them into the container when needed.
6. **Does setting proxy variables in `docker run -e` help the daemon pull images?** No. Those variables apply to the container's process, not the daemon's environment.
7. **Does changing the daemon's default logging driver switch existing running containers?** Generally no. Existing containers keep the config fixed at creation time.
8. **If an app fails to connect to its database, what should you fix?** Check database address config, credentials/secrets, networking, and how the app loads config—do not assume the CLI or `daemon.json` is at fault.
9. **Why shouldn't you post full `docker compose config` or `docker inspect` output to public channels?** Output can expose environment variables, connection strings, or sensitive secrets.

**Key takeaway:** **CLI** determines how requests are sent and which Engine receives them; **daemon** determines how the Engine operates; **container/app config** defines the workload. Whenever changing a setting, ask **who reads the value, where it is read from, when it takes effect, and which component must be reloaded or recreated**.
