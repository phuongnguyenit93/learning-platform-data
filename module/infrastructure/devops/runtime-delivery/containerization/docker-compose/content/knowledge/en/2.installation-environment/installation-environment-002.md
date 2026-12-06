# Installing the Compose CLI Plugin and Verifying with `docker compose version`

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish between Docker Engine, Docker CLI, and the Docker Compose CLI plugin.
- Choose the appropriate Compose installation method for Windows, macOS, or your Linux distribution.
- Verify that Docker recognizes Compose using `docker compose version`, read the output, and determine when the installation is successful.
- Troubleshoot common errors: missing plugin, missing Docker package repository, wrong executable architecture, or Docker Engine not running.

This is the preparation step for the **DEVOPS_DOCKER_COMPOSE** module. In this module, you will use Docker Compose to declare and run multi-container applications with services, networks, volumes, environment variables, and healthchecks; then build reproducible development/testing stacks and handle dependencies, secrets, persistent data, and operational issues. Because every subsequent operation uses `docker compose ...`, verifying the right CLI from the start prevents confusion during hands-on work.

## 1. Understanding the Components to Install

| Component | Role | Common verification command |
| --- | --- | --- |
| **Docker Engine** | Runs and manages containers, images, networks, and volumes via the Docker daemon. | `docker info` (requires a daemon connection). |
| **Docker CLI** | The `docker` program you type in the terminal to communicate with Docker Engine. | `docker --version`. |
| **Docker Compose CLI plugin** | Adds the `docker compose` command group to the Docker CLI to manage multi-service applications described in `compose.yaml`. | `docker compose version`. |
| **Docker Desktop** | Installer for Windows, macOS, and Linux workstations; already includes Docker CLI, Engine, and Compose. | Start Docker Desktop, then run the corresponding verification commands. |

Modern Compose is invoked using **two separate words**:

```bash
docker compose version
```

The `docker-compose` command (with a hyphen) may point to an older standalone version or a compatibility mechanism in some installations. Having `docker-compose --version` work is **not enough to prove** that the Docker CLI recognizes the `compose` plugin. In this course, use the `docker compose` syntax.

An important point: **`docker compose version` checks the CLI/plugin and typically does not require a running Docker daemon**. By contrast, to create or run containers with `docker compose up`, you need a running Docker Engine and an account with permission to access the daemon.

## 2. Checking the Environment Before Installing

Open the appropriate terminal: PowerShell/Windows Terminal on Windows, Terminal on macOS, or Bash terminal on Linux.

```bash
docker --version
docker compose version
```

Interpreting the output:

1. If both commands return valid versions, the Compose CLI plugin is ready; you can proceed to section **5. Verification and Practical Testing**.
2. If `docker` is not recognized, you need to install Docker CLI or Docker Desktop first.
3. If `docker --version` works but `docker compose version` reports that the `compose` command does not exist, install or fix the Compose CLI plugin using one of the methods below.

The commands in these examples do not require a fixed Compose version number: the displayed version depends on the release timing and installation channel. For personal learning machines, prefer the officially distributed stable version; for CI or team environments, standardize the version according to project policy.

## 3. Windows and macOS: Using Docker Desktop

**Docker Desktop already bundles Compose**, so you normally **do not have to download a separate Compose executable** on Windows or macOS.

1. Visit the [official Docker Desktop installation page](https://docs.docker.com/desktop/) and select the installer for your OS and machine architecture.
2. Run the installation wizard. On Windows, follow any WSL 2/virtualization requirements prompted by the installer; on macOS, choose the correct build for Apple silicon or Intel.
3. **Start Docker Desktop** and wait until the application reports that Docker Engine is ready.
4. Open a **new terminal** to pick up the updated environment variables and command path, then run:

```powershell
docker --version
docker compose version
docker info
```

`docker compose version` confirms the plugin is recognized. `docker info` additionally verifies that the CLI can connect to Docker Engine in preparation for running multi-container applications.

If Windows uses WSL 2, distinguish where commands run: PowerShell on Windows and the Linux distribution's terminal inside WSL are **two different shell environments**. When running Docker from WSL, verify that Docker Desktop has WSL integration enabled for that distribution per the [Docker Desktop WSL guide](https://docs.docker.com/desktop/features/wsl/).

On Linux desktop, Docker Desktop is also an option that includes Compose. However, for Linux servers or terminal-only VMs, the package-based installation below is usually more appropriate.

## 4. Linux: Installing the Docker Compose CLI Plugin via Package

This section is for Linux systems that already have **Docker Engine and Docker CLI**. If those two components are not installed yet, follow the [Docker Engine installation guide for your distribution](https://docs.docker.com/engine/install/) first. The `docker-compose-plugin` packages below are provided through **Docker's official package repository**; if the machine only has the OS default repositories, the install command may report that the package cannot be found.

### 4.1. Ubuntu and Debian

After configuring the Docker repository for your distribution:

```bash
sudo apt-get update
sudo apt-get install docker-compose-plugin
```

Verify immediately after installation:

```bash
docker compose version
```

Under normal circumstances, `sudo` is not required for `docker compose version`. Installing the package with `sudo` and running the plugin as a regular user are two separate operations.

### 4.2. Fedora, RHEL, and RPM-Based Distributions

After configuring the official Docker repository for your distribution:

```bash
sudo dnf install docker-compose-plugin
docker compose version
```

On systems using `yum` instead of `dnf`, you can use:

```bash
sudo yum install docker-compose-plugin
docker compose version
```

Package manager names and repository setup depend on the operating system; do not substitute Ubuntu/Debian commands with RPM commands or vice versa.

### 4.3. When Manual Installation on Linux Is Needed

If a machine cannot use the Docker repository, you can install the plugin into the directory searched by the Docker CLI. This approach requires managing updates manually, so prefer **packages** whenever possible.

Example for **Linux x86_64**, using a specific version chosen from [Docker Compose Releases](https://github.com/docker/compose/releases):

```bash
# Replace vX.Y.Z with an actual release tag, for example v5.6.0.
COMPOSE_VERSION="vX.Y.Z"
DOCKER_CONFIG="${DOCKER_CONFIG:-$HOME/.docker}"
mkdir -p "$DOCKER_CONFIG/cli-plugins"

curl -fSL \
  "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
  -o "$DOCKER_CONFIG/cli-plugins/docker-compose"

chmod +x "$DOCKER_CONFIG/cli-plugins/docker-compose"
docker compose version
```

Notes when performing this:

- **You must replace** `vX.Y.Z` with an existing release tag before running; this string is a placeholder, not a usable version. Verify the download source and release checksum/signature when required by environment policy.
- Check the architecture using `uname -m`. For ARM64 machines, select the matching release asset, such as `docker-compose-linux-aarch64`; do not use an x86_64 binary on ARM64.
- The path `$HOME/.docker/cli-plugins/docker-compose` installs only for the current user (unless `DOCKER_CONFIG` is set differently). For a shared system-wide installation on Linux, Docker documentation recommends `/usr/local/lib/docker/cli-plugins` with appropriate permissions.
- Later, you will need to update the binary manually when upgrading Compose; manual installations do not auto-update through `apt`, `dnf`, or Docker Desktop.

Do not place the Compose plugin at `/usr/local/bin/docker-compose` and assume `docker compose` will work: that path is typically associated with a **standalone** installation, not how the Docker CLI discovers plugins.

## 5. Verification and Practical Testing

### 5.1. Evidence of Successful Installation

In the terminal you use for practice, run:

```bash
docker compose version
```

Example output (format illustration only; actual version numbers may differ):

```text
Docker Compose version v5.x.y
```

If the command exits with code `0` and prints the Compose version information, **the Docker CLI recognizes and can invoke the Compose plugin**. You do not need the exact version number shown in the example to meet the lesson objective.

You can also view the command group and options:

```bash
docker compose --help
```

This confirms the terminal is using the `docker compose` syntax and shows upcoming commands such as `config`, `up`, `ps`, `logs`, and `down`.

### 5.2. Distinguishing Plugin Checks from Daemon Checks

```bash
docker --version
docker compose version
docker info
```

| Command | What does it check? | Requires running daemon? |
| --- | --- | --- |
| `docker --version` | Docker CLI can run. | No. |
| `docker compose version` | Docker CLI finds and executes the Compose plugin. | Usually no. |
| `docker info` | CLI can communicate with the current Docker Engine/context. | Yes. |

Therefore, if `docker compose version` succeeds while `docker info` returns `Cannot connect to the Docker daemon`, **the Compose installation check has passed**, though the system is **not yet ready to run containers**. Start Docker Desktop or inspect the Docker Engine service on Linux.

### 5.3. Testing with a Minimal Compose File (Optional)

Create a dedicated test directory, then create a `compose.yaml` file with:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "8080:80"
```

Open a terminal in that exact directory and run:

```bash
docker compose config
```

This command parses and normalizes the configuration, verifying that the CLI can process a Compose file **without starting any containers**. Once Docker Engine is ready, if you want to test further, you can run:

```bash
docker compose up -d
docker compose ps
docker compose down
```

`up -d` requires access to Docker Engine, may pull the image over the network, and requires port `8080` to be free of other applications. The `down` command cleans up the container and network created by the test stack. You do not need to run this optional extension to prove that **the Compose CLI plugin is installed**.

## 6. Common Troubleshooting

| Symptom | Possible cause | How to check and resolve |
| --- | --- | --- |
| `docker: 'compose' is not a docker command` or message that `compose` is not recognized | Plugin not installed; Docker CLI does not see the plugin; terminal is using a different Docker CLI than expected. | Run `docker --version`; install the plugin properly; open a new terminal; check plugin location or Docker Desktop. |
| `docker: command not found` (Linux/macOS), or PowerShell reports `docker` is not recognized | Docker CLI is not installed or not in `PATH`. | Install Docker CLI/Docker Desktop; restart terminal; check the `docker` executable path. |
| `Unable to locate package docker-compose-plugin` or `No match for argument` | Official Docker repository not configured or package metadata not updated. | Configure the Docker repository for your distribution; update the package index and reinstall. |
| `permission denied` when running a manually installed plugin | File lacks execute permission or access is restricted. | Check file permissions; run `chmod +x` on the binary in `cli-plugins`; verify location and ownership. |
| `exec format error` when using a manually installed plugin | Downloaded binary for the wrong architecture/OS. | Run `uname -m`, download the matching release asset, and reinstall. |
| `docker compose version` works but `docker compose up` reports no connection to Docker daemon | Engine is not running, wrong Docker context, or account lacks socket permissions. | Check `docker info`, `docker context ls`; start Docker Desktop/Engine and resolve Docker access permissions per machine administration guidelines. |
| `docker-compose --version` works but `docker compose version` fails | Standalone binary/alias exists, but Docker CLI does not see the Compose plugin. | Install the Compose CLI plugin properly; re-verify using the two-word syntax `docker compose version`. |

On Linux, if installed manually under a user account, `sudo docker compose version` may see a **different** plugin set than `docker compose version`, because `sudo` typically uses root's configuration directory. Verify using the exact same user account and terminal you intend to use.

If you suspect multiple Compose versions coexist, on some Docker CLI versions you can inspect the recognized plugin path with:

```bash
docker info --format '{{range .ClientInfo.Plugins}}{{if eq .Name "compose"}}{{.Path}}{{end}}{{end}}'
```

This command queries Docker information and may not work when disconnected from the daemon; use `docker compose version` as the primary criterion for this lesson.

## 7. Self-Check Practice

**Scenario:** The DevOps team is preparing a development machine to run a stack with an API, database, and supporting services using a `compose.yaml` file. Before receiving the project source code, you need to confirm the machine has an appropriate Compose CLI plugin.

1. Identify your operating system and appropriate installation method: Docker Desktop, Linux Docker package, or manual installation only if truly required.
2. Run `docker --version` and record the output.
3. Run `docker compose version`; record the **exact command**, **displayed version**, and whether it succeeded or failed.
4. Run `docker info` to **additionally** verify Docker Engine connectivity; distinguish this result from the plugin installation result.
5. Optionally, create the sample `compose.yaml` from section 5.3 and validate syntax with `docker compose config`.

**Completion criteria:** You can invoke `docker compose version` and receive a valid Compose version line. If the daemon cannot be reached yet, record the Engine issue separately; do not treat it as evidence that plugin installation failed.

**Review questions:** Why does `docker --version` succeeding not prove that Compose is installed? Why can `docker compose version` succeed while `docker compose up` fails? Answer by specifying the exact component each command checks.

## References

- [Docker Docs — Overview of installing Docker Compose](https://docs.docker.com/compose/install/): choosing an installation method by OS and distinguishing plugin vs. standalone.
- [Docker Docs — Install the Docker Compose plugin](https://docs.docker.com/compose/install/linux/): package and manual installation on Linux, plus verification commands.
- [Docker Docs — Install Docker Engine](https://docs.docker.com/engine/install/): setting up Docker Engine, Docker CLI, and official repositories per distribution.
- [Docker Compose — GitHub Releases](https://github.com/docker/compose/releases): looking up official versions and release binaries when manual installation is unavoidable.
