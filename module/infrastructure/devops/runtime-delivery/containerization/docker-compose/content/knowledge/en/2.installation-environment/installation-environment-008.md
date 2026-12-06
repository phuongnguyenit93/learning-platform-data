# Verifying Supported Features by Compose Version and Platform

## Lesson Objectives

After this lesson, you will be able to:

- Accurately identify the **Docker Compose CLI plugin** version, Docker CLI/Engine version, and the platform where the application actually runs.
- Distinguish between a feature **existing in the Compose Specification**, **being recognized by the Compose CLI**, and **working in the current runtime environment**.
- Look up minimum version requirements for features such as `include`, `develop.watch`, advanced `depends_on`, `healthcheck.start_interval`, and GPUs.
- Verify compatibility using `docker compose config`, command help/documentation, and a minimal multi-container test.
- Build a compatibility matrix for developer machines and CI runners to prevent errors that only surface at deployment time.

This lesson belongs to the **Installation and Environment** chapter of the **DEVOPS_DOCKER_COMPOSE** module. In this module, you use Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, and healthchecks; build reproducible development or integration-test stacks; and manage dependencies, secrets, persistent data, and troubleshooting. All of those capabilities depend simultaneously on **the Compose version running** and **the characteristics of the connected Docker platform**.

## 1. Why Can the Same `compose.yaml` Behave Differently?

Suppose one teammate uses the latest Docker Desktop on macOS, while CI runs Docker Engine on a Linux machine with an older Compose plugin. Both can run `docker compose version`, yet CI fails when reading the `develop` attribute or does not recognize a newer CLI flag.

To find the cause, identify **five layers**:

| Layer | What to verify | Why does it matter? |
| --- | --- | --- |
| **Compose CLI plugin** | `docker compose version` | Determines which commands and Compose attributes the CLI version understands. |
| **Compose Specification** | `compose.yaml` property documentation | Describes the common configuration model; the specification evolves continuously without a single fixed YAML version number for all features. |
| **Docker Engine/API** | `docker version`, `docker info` | Determines whether the daemon supports the corresponding container, network, volume, cgroup, GPU, or resource operations. |
| **Execution environment** | Docker Desktop, native Linux, WSL 2, container mode, and Docker context | Affects bind mounts, host paths, networking, secrets, and device access. |
| **Image OS/architecture** | Linux/Windows containers; amd64/arm64 | Images, healthcheck commands, and binaries inside containers must match the execution environment's OS/CPU. |

**Three distinct conclusions** must be recorded separately:

1. **CLI supported**: the plugin version is new enough and includes the required command or attribute.
2. **Valid configuration**: `docker compose config` parses, interpolates, and normalizes the files.
3. **Feature works at runtime**: Docker Engine, OS, hardware, network, and images satisfy the requirements during actual `up`.

Passing level 1 or 2 **does not automatically** prove level 3.

## 2. Gathering Version and Platform Details

Open the terminal you will use to deploy the stack. Run sequentially:

```bash
# Compose CLI plugin
docker compose version
docker compose version --short

# Docker CLI and Engine: inspect both Client and Server
docker --version
docker version

# Which context/daemon is connected?
docker context show
docker info
```

`docker compose version --short` returns a clean version string for documentation. Illustrative example:

```text
$ docker compose version
Docker Compose version v5.x.y

$ docker context show
desktop-linux
```

This output illustrates formatting only; **your version or context does not need to match the example**. In particular, never infer the Docker Engine version from the Compose version alone.

To print the OS type and architecture of the **connected Docker daemon**, run:

```bash
docker info --format '{{.OSType}}/{{.Architecture}}'
```

For example `linux/x86_64` or `linux/aarch64`, depending on the Engine. This command queries the **daemon**, so it requires a running Docker Engine and reachable context; it does not necessarily describe the physical OS/CPU of your laptop. On Windows or macOS with Docker Desktop, the daemon typically runs inside a Linux VM, so the host and daemon can have different environments.

Check the **host** OS architecture when cross-referencing binaries/images:

- Linux/macOS: `uname -m`.
- PowerShell on Windows: `$env:PROCESSOR_ARCHITECTURE`.
- If running inside WSL 2, `uname -m` reflects the Linux/WSL environment; still check `docker info` for the actual daemon.

### 2.1. Minimum details to record per environment

| Item | Example value |
| --- | --- |
| Machine/runner | `dev-windows-wsl2` or `ci-linux-amd64` |
| Docker CLI | Output from `docker --version` |
| Compose plugin | Output from `docker compose version --short` |
| Docker Engine | **Server** section of `docker version` |
| Context | Output of `docker context show` |
| Daemon OS/architecture | Output of `docker info --format ...` |
| Features required | `develop.watch`, `depends_on.condition`, `secrets`, etc. |
| Verification result | `CLI: PASS` / `config: PASS` / `runtime: PASS` or specific error |

Do not record a single generic “Docker version” and treat it as interchangeable for the Compose plugin or Docker Engine: those are three components with separate release lifecycles.

## 3. Understanding Compose Versions and the Compose Specification

### 3.1. `docker compose`, `docker-compose`, and Compose generations

- **Legacy Compose v1**: typically invoked as `docker-compose` (with a hyphen); used v2.x/v3.x file formats.
- **Modern Compose v2 and Compose v5**: invoked as `docker compose` via the Docker CLI, following the **Compose Specification**. Per Docker documentation, Compose v5 was released in 2025, preserves functional compatibility with v2, and adds a Go SDK.
- Having `docker-compose --version` **does not mean** the machine has the `docker compose` plugin; this lesson specifically checks the two-word syntax.

### 3.2. Do not use `version:` to “enable” features

Older examples often wrote:

```yaml
version: "3.8"
services:
  api:
    image: nginx:alpine
```

With modern Compose, top-level `version` is **obsolete**: it exists only for informational/backward-compatibility purposes and may emit a warning. Compose parses the file according to the **current plugin's** capabilities rather than switching to an older parser just because `version: "3.8"` is present. Write instead:

```yaml
services:
  api:
    image: nginx:alpine
```

**Counterexample:** adding `version: "3.8"` will **not make an older Compose understand** the newer `develop.watch` attribute. The proper approach is to check the documented version requirement and upgrade the CLI or choose a compatible alternative.

Sources: [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/) and [History and development of Docker Compose](https://docs.docker.com/compose/intro/history/).

## 4. Verifying Version Requirements per Feature

The table below lists **examples of published minimum versions in Docker documentation** for specific properties/commands, not an exhaustive list of all features. The 2.x milestones remain relevant when reading docs on Compose v5: verify compatibility against current documentation rather than assuming major version “5” makes every feature work on every platform.

| Feature | Published minimum Compose requirement | Use case |
| --- | --- | --- |
| `depends_on.<service>.restart: true` | **2.17.0** | Restart a dependent service after an explicit dependency update/restart through Compose. |
| `depends_on.<service>.required: false` | **2.20.0** | Optional dependency that does not force the stack to fail if unavailable. |
| `healthcheck.start_interval` | **2.20.2** | Configure a separate healthcheck polling interval during startup. |
| Top-level `include` | **2.20.3** | Compose modular/sub-project Compose files together. |
| `develop` and Compose Watch | **2.22.0** | Watch source code to sync/rebuild during development. |
| `gpus` on a service | **2.30.0** | Request GPU devices for a container (also depends on GPU/driver/runtime). |
| `post_start` / `pre_stop` | **2.30.0** | Run lifecycle hooks tied to service start/stop. |
| `provider` on a service | **2.36.0** | Delegate service lifecycle to an external provider. |
| `pre_start` | **5.3.0** | Define initialization steps before the service container starts. |

Verification sources per item:

- [Compose services reference](https://docs.docker.com/reference/compose-file/services/) and [Workload specification: `depends_on`, `healthcheck`](https://docs.docker.com/reference/compose-file/workload-spec/).
- [Include how-to](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/).
- [Compose Watch how-to](https://docs.docker.com/compose/how-tos/file-watch).
- [Container specification: `gpus`](https://docs.docker.com/reference/compose-file/container-spec/).
- [Lifecycle hooks how-to](https://docs.docker.com/compose/how-tos/lifecycle/).

**Note:** `depends_on.condition: service_healthy` and `healthcheck` can be used to wait for dependency readiness. Do not infer that they were only introduced alongside `depends_on.restart` or `healthcheck.start_interval`: the rows in the table refer to those **exact sub-properties** with listed minimums. Check requirements per specific property rather than applying one number to all of `depends_on` or `healthcheck`.

### 4.1. Workflow for looking up a new feature

Suppose the team wants to use `develop.watch` for an API service:

1. Write down the exact syntax needed, e.g., `services.api.develop.watch`.
2. Open the [Compose file reference](https://docs.docker.com/reference/compose-file/) or the [Compose Watch](https://docs.docker.com/compose/how-tos/file-watch) guide to look for the **Requires** section.
3. Run `docker compose version --short` on **the machine that will execute the command**, not relying on the version on another laptop.
4. Run `docker compose watch --help` to confirm the command exists and check which flags are actually provided.
5. Create a configuration file with the desired attribute and validate with `docker compose config -q`.
6. If the project requires the feature at runtime, run a small test on the exact target OS/Engine/CPU before adding it to the main stack.

`watch --help` succeeding only confirms the command exists. Watch also depends on filesystem behavior, container write permissions, build context, and an application able to reload appropriately.

## 5. Checking Configuration Parsing Before Launch

In the directory containing `compose.yaml`, run:

```bash
# Parse, interpolate variables, normalize file, and validate configuration
docker compose config

# Return exit code only: 0 is valid, non-zero is error
docker compose config --quiet

# Services and profiles recognized by Compose
docker compose config --services
docker compose config --profiles

# When inspecting the merged/interpolated model
docker compose config --format json
```

If using multiple files or files at other paths, pass them explicitly:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

The order of `-f` matters because later files can override or extend earlier ones. Use the exact **combination of files, environment variables, profiles, and working directory** used by CI/the project. If the file requires an unset interpolation variable or a missing `env_file`, fix the environment configuration before concluding a feature is unsupported.

### 5.1. Three limitations of `docker compose config`

- The command validates **syntax and how Compose interprets the configuration**. It does not guarantee Docker Engine, networks, drivers, or GPUs on the target machine will support it.
- An attribute accepted by the parser does not mean every backend implements identical behavior. For instance, `deploy` resource settings and device support must be verified separately at runtime.
- `config` can print interpolated environment values. **Do not post raw output containing passwords, tokens, or sensitive data to public logs.** Prefer `--quiet` in automated checks.

If Compose warns about an unrecognized property, check the exact plugin version and feature documentation. Do not try adding a different `version:` key to bypass warnings.

### 5.2. Testing profile behavior

Test file:

```yaml
services:
  api:
    image: nginx:alpine

  debug:
    image: busybox:1.36
    command: ["sh", "-c", "echo debugging"]
    profiles: ["debug"]
```

Commands:

```bash
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --services
```

Expected: the `debug` profile is recognized; when the profile is enabled, the `debug` service is included in the active configuration alongside `api`. You can inspect the normalized output without starting containers. At runtime, you must pass `--profile debug` or the equivalent environment variable.

## 6. Cross-Checking Features Against the Platform

### 6.1. Environment checklist table

| Environment | Common issues | How to verify |
| --- | --- | --- |
| **Native Linux Engine** | Docker socket permissions, cgroups, host filesystem, bind mount permissions. | `docker info`; verify mounts/UID and directory permissions with a test container. |
| **Docker Desktop on macOS** | Linux daemon runs in a VM; host paths and arm64/amd64 architectures affect bind mounts and images. | `docker info`; check folder sharing and architecture of images to run. |
| **Docker Desktop on Windows + WSL 2** | Commands run from PowerShell vs. WSL have different PATH/context/working directories; Windows vs. Linux paths differ. | Check `docker compose version` and `docker context show` in the **exact terminal** you plan to run the project in. |
| **Windows containers** | Certain Linux-container features are unavailable, including file-mounted Compose secrets. | Inspect `docker info` for `OSType`; read feature-specific limitations. |
| **CI runner or remote Docker context** | Compose CLI on the runner and target daemon may differ in version, OS, or architecture; daemon-side bind mounts may not see runner files. | Record both CLI and Engine versions plus context; test with the real runner/daemon. |
| **GPU-equipped hosts** | `gpus` is valid in Compose, yet the host lacks a GPU, drivers, or compatible container runtime. | Cross-check `docker info`, drivers/runtime, and run a GPU test container per vendor docs. |

### 6.2. Important platform limitation examples

**Network.** Within a Compose project, services typically reach each other by **service name** on a shared network, e.g., `db:5432`. When a container needs to reach a service running on the host machine, Docker Desktop provides the special DNS name `host.docker.internal`. On native Linux Engine, availability and setup for this name may differ. `network_mode: host` also behaves differently across OSes, backends, and Docker Desktop settings; check current documentation rather than inferring from a successful file parse. See [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/networking-how-tos/).

**Volumes/bind mounts.** Docker-managed named volumes are generally suited for persistent data, whereas bind mounts use paths from a filesystem accessible to the daemon. On Docker Desktop, VM file sharing and keeping source code inside WSL can affect performance and permissions. A valid config file pointing to a directory missing on the daemon side will still fail at runtime.

**Secrets.** Compose can provision secrets to a service as files under `/run/secrets/<name>` on Linux containers. Per Docker Docs, this mechanism **only supports Linux containers**, because Windows containers do not support the single-file bind mount Compose uses for secrets. Do not assume `secrets` works with Windows containers simply because the YAML validates. Additionally, `secrets.<name>.environment` in Compose is not equivalent to `docker stack deploy` capabilities. See [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/).

**Image architecture.** A sufficiently new Compose CLI does not turn an image built only for `linux/amd64` into a native `linux/arm64` image. Check image manifests/architectures and emulation policies if your project uses Apple silicon or ARM64 runners.

**Healthcheck.** Compose/Engine may support `healthcheck`, yet check commands like `curl`, `wget`, or `pg_isready` must exist **inside the image**; valid YAML alone does not ensure a container becomes `healthy`.

## 7. Practice: Testing Dependencies and Healthchecks on a Real Runtime

Create an isolated test directory, then create `compose.yaml`:

```yaml
services:
  redis:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo redis-is-healthy; sleep 120"]
    depends_on:
      redis:
        condition: service_healthy
```

This example checks three conditions: Compose parses `depends_on.condition`; the Engine manages a container with a healthcheck; and `worker` is created/started only after `redis` becomes healthy. It uses Linux images and requires a Docker Engine capable of running Linux containers.

### Step 1: test the parser (no container execution needed)

```bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
```

Expected: no errors, returning `redis` and `worker` when listing services. If this fails, fix YAML syntax, property names, and Compose version first.

### Step 2: test on the Engine (may pull images from registry)

```bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs worker
```

Observe `redis` transitioning to `healthy` and `worker` logs containing `redis-is-healthy`. If container creation fails, use `docker version` / `docker info` and inspect registry access, image architecture, daemon permissions, and healthcheck logs. After 120 seconds, `worker` may exit normally because `sleep` finishes; this does not indicate a Compose error.

### Step 3: clean up the test stack

```bash
docker compose -f compose.yaml down
```

This stops and removes the test project's containers and network. The example **does not declare a named volume**, so no volume data cleanup is required. In real projects, avoid casually running `down -v` because it can delete persistent data.

### 7.1. Adding newer-version features

You can extend this with `develop.watch` when the team needs continuous source syncing, or `include` to combine multiple Compose files. For each choice, confirm the minimum version in section 4, run `config`, and test on the target environment. Avoid introducing multiple new attributes at once in an initial test, as that makes it harder to distinguish parser errors from runtime failures.

## 8. Checks Before Adopting Compose in CI

In CI, record three steps as **separate** outcomes:

1. **Fingerprint**: log Docker CLI, Compose plugin, Docker Engine, context, OS, and architecture versions in technical logs.
2. **Static validation**: run `docker compose -f compose.yaml -f compose.ci.yaml config --quiet` with the exact environment variables and CI files used; omit `-f compose.ci.yaml` if no override file is used.
3. **Integration smoke test**: on a runner with an Engine and appropriate permissions, start a minimal stack, verify health/logs, and clean up with `docker compose down`.

General command sequence for a runner with Docker available:

```bash
docker compose version --short
docker version
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'

docker compose -f compose.yaml config --quiet
```

Only after configuration validation passes should another job attempt `up` and verify behavior. For stacks depending on secrets, internal networks, or databases, the job must supply dedicated test resources; a wrong context or missing secret is not evidence that the Compose CLI lacks a feature.

Your project docs can state a requirement like “Compose plugin 2.22.0 or compatible newer version” if using Compose Watch. However, when an organization uses Compose v5, validate version policies against current releases using proper semver/format-aware version comparisons; **never compare version strings lexically** like `"2.9" > "2.22"` to determine support.

## 9. Common Reasoning Pitfalls

| Observation | Wrong conclusion | Correct conclusion |
| --- | --- | --- |
| `docker --version` prints a version | “The machine has all Compose features.” | Check `docker compose version` separately. |
| `docker compose version` succeeds | “Docker Engine is ready and any stack will run.” | Check `docker info` and test runtime when needed. |
| YAML has `version: "3.8"` | “Compose will unlock the full 3.8 file format.” | The `version` field is obsolete; parser capability depends on the plugin. |
| `docker compose config -q` returns 0 | “GPUs, secrets, mounts, and networks will definitely run.” | That only validates the config model; test on the target backend/OS. |
| Stack runs on a developer laptop | “The CI runner supports it too.” | Compare CI's Compose, Engine, context, OS, CPU, and resources. |
| Container started successfully | “The dependency is ready to serve requests.” | Use a proper healthcheck and `depends_on.condition: service_healthy` when readiness is needed. |
| Docker Desktop and Linux are both Docker | “Host paths, networking, and secrets behave identically.” | Check host/daemon/container OS limitations. |
| `watch` command exists | “Hot reload will work for every image.” | Also verify build context, watch rules, filesystem, and container write permissions. |

## 10. Self-Assessment Exercise

**Scenario:** A team wants to deploy a stack with an API, Redis, a database, an internal network, and a named volume. They plan to use `depends_on.condition: service_healthy`, `healthcheck.start_interval`, file-based secrets, and Compose Watch. Development uses Docker Desktop on Windows/WSL 2; CI runs Linux Engine with no GPU.

Complete the following tasks:

1. Record the Compose, Docker CLI, Engine, context, and daemon architecture details across **both** environments.
2. Look up the specific version requirements for `healthcheck.start_interval` and `develop.watch`; fill in a table of “feature / minimum version / actual version / conclusion”.
3. Verify whether file-based secrets fit the **container OS** the stack will run on.
4. Run `docker compose config --quiet` to validate files after merging overrides and interpolating variables, avoiding printing sensitive data to shared logs.
5. Run the test from section 7 to distinguish a configuration that parses cleanly from an operational stack.
6. Propose a course of action if the Compose plugin in CI is older than required: upgrade the plugin/runner or adjust the configuration to use supported features.

**Passing criteria:** You provide well-founded conclusions at **all three levels**—CLI, configuration, and runtime—while clearly stating the environment, reference sources, and scenarios requiring live testing. Merely stating “new/old Docker” without identifying the exact Compose CLI and daemon in use is insufficient.

## References

- [Docker Compose file reference](https://docs.docker.com/reference/compose-file/) — Compose Specification properties.
- [History and development of Docker Compose](https://docs.docker.com/compose/intro/history/) — history of Compose v1, v2, v5, and file formats.
- [Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/) — why `version` is obsolete.
- [docker compose version](https://docs.docker.com/reference/cli/docker/compose/version/) — plugin version and `--short` flag.
- [docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — syntax validation, interpolation, merging, services/profiles.
- [Workload specification](https://docs.docker.com/reference/compose-file/workload-spec/) — `depends_on` and `healthcheck`.
- [Compose Watch](https://docs.docker.com/compose/how-tos/file-watch) — Compose requirements and filesystem/container conditions.
- [Include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/) — splitting Compose files and required versions.
- [Manage secrets securely in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/) — platform limitations for Compose secrets.
- [Docker Desktop networking](https://docs.docker.com/desktop/features/networking/networking-how-tos/) — networking differences and special DNS names on Desktop.
