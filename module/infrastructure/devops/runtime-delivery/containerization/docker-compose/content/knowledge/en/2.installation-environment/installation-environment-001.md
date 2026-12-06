# Preparing Docker Engine or Docker Desktop and Verifying the Daemon

> **Chapter:** Installation and Environment  
> **Scope:** Docker Compose — running a multi-container application with services, networks, volumes, environment variables, and healthchecks.

A valid `compose.yaml` file still cannot launch an application if the machine does not have a running Docker Engine. This lesson guides you through choosing the right installation method for your operating system, setting up Docker Compose V2, verifying the connection to the Docker daemon, and distinguishing installation issues from network or permission errors. This is the preparation step before building a reproducible development/integration testing stack.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between Docker Engine, Docker daemon, Docker CLI, Docker Desktop, and Docker Compose.
2. Choose and prepare a Docker environment on Windows, macOS, or Linux.
3. Accurately verify the **client**, **Compose plugin**, **daemon**, and ability to run containers.
4. Diagnose common startup, permission, context, and image pull errors.
5. Run a small Compose test and clean up the created resources.

**Prerequisites:** Permission to install software on the machine, an Internet connection to download installers/images initially, a terminal (PowerShell, Terminal, or Bash), and the ability to use `sudo` if installing Docker Engine on Linux. If using a company machine, your organization's software and administrative policies apply.

## 2. Understanding the Components Before Installing

| Component | Role | How to verify |
|---|---|---|
| **Docker Engine** | Container runtime platform that provides the API and manages images, networks, and volumes. | `docker version` must display the **Server** section. |
| **Docker daemon** (`dockerd`) | Server-side process of Docker Engine that receives requests and manages container resources. | `docker info` returns **Server** information instead of a connection error. |
| **Docker CLI** (`docker`) | Command-line program that sends requests to the Docker API. | `docker --version` only confirms the CLI is installed. |
| **Docker Desktop** | Application for Windows/macOS (and some Linux distributions) that packages the Engine runtime environment with integrated tools. | Desktop reports the Engine is running; `docker info` works. |
| **Docker Compose V2** | CLI plugin that reads `compose.yaml` and coordinates with the Engine to create services, networks, and volumes. | `docker compose version` confirms the plugin; `docker compose ls` requires an Engine connection. |

Basic flow diagram:

```text
Terminal
  |
  +-- docker / docker compose  (client)
            |
            | Docker API over Unix socket, named pipe, or configured endpoint
            v
       Docker daemon (server)
            |
            +-- Containers
            +-- Networks
            +-- Volumes
            +-- Images
```

On **Linux with Docker Engine**, the daemon usually runs as a system service. On **Windows/macOS with Docker Desktop**, Linux containers run in a Linux environment managed by Desktop (typically using WSL 2 on Windows). Therefore, the `systemctl` command used to manage the Linux Engine is **not** how you start Docker Desktop on Windows/macOS.

> **Important distinction:** `docker --version` and `docker compose version` can succeed even when the daemon is stopped. To conclude that Docker is ready to operate a Compose stack, you must verify the **Client → Server** connection path.

## 3. Choosing an Installation Method

| Environment | Recommended option for hands-on exercises | Things to note |
|---|---|---|
| **Windows 10/11 supported by Docker Desktop** | Docker Desktop with the WSL 2 backend; work with **Linux containers**. | Enable virtualization, install/update WSL 2, and select the Linux containers mode. |
| **macOS supported by Docker Desktop** | Docker Desktop matching Apple silicon or Intel architecture. | Launch the Docker Desktop application and wait for the Engine to be ready. |
| **Direct Ubuntu Linux installation** | Docker Engine from the official repository, with `docker-compose-plugin`. | Check systemd, socket permissions, and service startup capability. |
| **Another Linux distribution** | Follow the official Engine documentation for that specific distribution. | Package names and service management commands may differ from Ubuntu. |
| **WSL 2 on Windows already using Docker Desktop** | Enable WSL integration for the distribution in use. | Avoid installing a separate Linux daemon unless intentionally designing a two-Engine environment. |

Check the [Docker Desktop system requirements](https://docs.docker.com/desktop/setup/install/) before downloading the installer, as supported OS versions, CPUs, and virtualization features may change.

## 4. Installing on Windows with Docker Desktop and WSL 2

### Step 1 — Check WSL and virtualization

Open **PowerShell** and run:

```powershell
wsl --status
wsl --list --verbose
```

- For the Linux distribution used as your development environment, the `VERSION` column should be `2`.
- If WSL is not yet installed, see Microsoft's instructions on `wsl --install`; you may need to enable virtualization in BIOS/UEFI and reboot.
- When WSL is already present but on an older version, you can update it with `wsl --update`.
- If you need to switch a distribution to WSL 2, use `wsl --set-version <DistroName> 2` after checking the exact name via `wsl --list --verbose`.

Operations to install WSL or enable Windows features may require running PowerShell with administrator privileges.

### Step 2 — Install and start Docker Desktop

1. Download the appropriate installer from [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
2. During installation, select the **WSL 2** backend when appropriate for your machine configuration.
3. Open **Docker Desktop**, complete the setup screens, and wait until Docker Engine reports that it is running.
4. Select **Linux containers** for the Compose examples in this course.
5. If running Docker commands **inside a WSL terminal**, enable integration for the distribution under **Docker Desktop → Settings → Resources → WSL Integration** (UI location may vary by version).

Open a new terminal (PowerShell or a WSL terminal with integration enabled) and verify:

```powershell
docker --version
docker compose version
docker version
```

Expected: Docker CLI and Compose V2 versions appear, and the `docker version` output shows both **Client** and **Server**. If only **Client** appears with a connection error, check whether Docker Desktop is running and the correct context is selected.

## 5. Installing on macOS with Docker Desktop

1. Identify whether your Mac uses **Apple silicon** or **Intel**, then download the matching build from [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/).
2. Install the application following the installer prompts and launch **Docker Desktop**.
3. Complete any required permission prompts and wait for the Engine to start.
4. Open a new Terminal window and run:

```bash
docker --version
docker compose version
docker version
docker info
```

The first two commands verify the client-side programs. The next two confirm that Terminal can communicate with the Docker Desktop daemon. Do not use `sudo systemctl start docker` on macOS; Docker Desktop manages the application's Engine environment itself.

## 6. Installing Docker Engine on Ubuntu Linux

The commands below apply to **Ubuntu with systemd**, run directly in a Bash terminal. If you are on a Debian/Fedora/RHEL server or a Linux environment without systemd, follow the [Engine installation guide for your distribution](https://docs.docker.com/engine/install/).

### Step 1 — Check and avoid package conflicts

Determine whether the machine already has a Docker installation running for another project:

```bash
command -v docker || true
docker --version
sudo systemctl status docker
```

Some commands may report that Docker is not found, which is normal on a fresh machine. If the machine already has `docker.io`, an older Compose version, or conflicting packages installed, review the list of packages to handle in the official Ubuntu documentation **before making changes**; removing packages on a machine running active workloads can cause disruption. Do not arbitrarily delete data in `/var/lib/docker`.

### Step 2 — Add the official Docker package repository

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

On Ubuntu variants that define `UBUNTU_CODENAME`, Docker may use that variable to determine the suite. On Ubuntu-based derivatives, the derivative's suite codename may differ from upstream Ubuntu: check the [latest Ubuntu installation documentation](https://docs.docker.com/engine/install/ubuntu/) before editing the repository configuration.

### Step 3 — Install Engine, CLI, and Compose V2

```bash
sudo apt-get update
sudo apt-get install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin

sudo systemctl enable --now docker
sudo systemctl is-active docker
```

`systemctl is-active docker` is expected to return `active`. If the service is not running, inspect:

```bash
sudo systemctl status docker --no-pager
sudo journalctl -u docker --no-pager -n 50
```

After installation, verify:

```bash
sudo docker version
sudo docker info
docker compose version
```

`sudo` in the first two commands helps distinguish socket permission errors from a stopped daemon. If you want to invoke `docker` without `sudo`, see the next step.

### Step 4 — Docker permissions for a regular user account

By default, the Docker Engine socket on Linux may allow access only to root or the `docker` group. On a development machine **where granting Docker administrative privileges is permitted** for the current account, you can run:

```bash
sudo usermod -aG docker "$USER"
```

Log out and log back in, or run `newgrp docker` in a new shell, then try `docker info` **without** `sudo`. **Membership in the `docker` group grants very high privileges, equivalent to host-level control**; on shared machines or production environments, consult an administrator instead of granting permissions yourself. Rootless mode is another option, though it has its own setup and daemon management model.

## 7. Layer-by-Layer Verification: CLI → Compose → Daemon → Container

Run the following in the terminal where you plan to run your Compose project:

```bash
docker --version
docker compose version
docker context show
docker context ls
docker version
docker info
docker run --rm hello-world
```

| Test | Expected result | If not met |
|---|---|---|
| `docker --version` | Prints the Docker CLI version. | Install Docker CLI/Desktop or check `PATH`. |
| `docker compose version` | Prints the **Docker Compose V2** version. | Install/update the Compose plugin; use the space-separated `docker compose` syntax. |
| `docker context show`, `docker context ls` | Shows the current context and available endpoints. | Verify that the context points to the intended daemon. |
| `docker version` | Contains both **Client** and **Server** sections. | Daemon is not running, wrong context, or missing connection permissions. |
| `docker info` | Shows **Server** fields, such as container count and storage driver. | Inspect the connection or permission error message. |
| `docker run --rm hello-world` | Prints a message starting with **“Hello from Docker!”** and the container exits. | Distinguish daemon connection errors from registry image pull errors. |

**How to interpret:** Having both Client and Server in `docker version` and a working `docker info` proves that the CLI can communicate with the daemon at the current endpoint. The `hello-world` test additionally verifies pulling an image (if not cached), creating/running a container, and removing the container on exit. Because it may require network access, errors like `pull access denied`, DNS, proxy, or timeout during image pull **do not automatically mean the daemon is broken**.

### What does Docker context mean?

A context stores the endpoint information that the CLI will use. One machine can have multiple contexts (local Engine, Docker Desktop, remote daemon). `docker context show` prints the currently selected context name; `docker context ls` lists contexts with `*` marking the active one.

To switch to a context whose target you have verified:

```bash
docker context use CONTEXT_NAME
```

Replace `CONTEXT_NAME` with the actual name from `docker context ls`. After switching, run `docker info` again. If the `DOCKER_HOST` or `DOCKER_CONTEXT` environment variables are set, they can also affect which endpoint is used; check your shell configuration before concluding a context is broken. Do not switch carelessly to a production or remote context.

## 8. Hands-On Exercise: Verify Compose Can Control the Daemon

Create a dedicated test directory, for example `docker-compose-smoke`, then create a **`compose.yaml`** file with the following contents:

```yaml
name: compose-installation-smoke

services:
  smoke:
    image: hello-world:latest
```

Inside the directory containing the file, run:

```bash
docker compose config --quiet
docker compose up --exit-code-from smoke
docker compose down
```

Explanation:

1. `docker compose config --quiet` validates the syntax and Compose configuration model; this command **does not confirm the daemon is running**.
2. `docker compose up --exit-code-from smoke` instructs the daemon to create and run the `smoke` service. The `hello-world` image prints a confirmation message and exits with code `0`; depending on the environment, Docker will pull the image if it is not yet cached.
3. `docker compose down` cleans up the container and network created by the test project. The downloaded image may remain cached; you do not need to remove it to complete the exercise.

If the test fails at `config`, fix the YAML file. If `config` passes but `up` fails, inspect the corresponding daemon/context/permission or network/registry error. If the daemon runs and `up` exits with code `0`, the environment is ready for more complex Compose examples with multiple services, volumes, and healthchecks.

## 9. Symptom-Based Troubleshooting

| Symptom | Common cause | How to check / resolve |
|---|---|---|
| `docker: command not found` or PowerShell does not recognize the command | CLI is not installed or terminal has not updated `PATH`. | Verify the installation; open a new terminal; check executable paths. |
| `docker compose` does not exist | Missing Compose V2 plugin or using an older Docker installation. | Desktop: update version; Ubuntu Engine: check the `docker-compose-plugin` package. |
| `Cannot connect to the Docker daemon` | Daemon is not running or endpoint/context is incorrect. | Linux: `sudo systemctl status docker`; Desktop: open the app and wait for Engine; check `docker context ls`. |
| `permission denied` accessing `/var/run/docker.sock` | Linux account has not been granted socket permissions. | Try `sudo docker info` to isolate the cause; consider `docker` group access per machine policy. |
| Docker works in PowerShell but fails in WSL | WSL distribution does not have Docker Desktop integration enabled or points to another Engine. | Check `wsl --list --verbose` and **WSL Integration** in Desktop. |
| Commands target an unintended daemon | Context or `DOCKER_HOST`/`DOCKER_CONTEXT` points to another endpoint. | Check the context and environment variables in the active terminal; switch only after confirming the right endpoint. |
| `docker info` succeeds but `hello-world` fails to pull | Network, DNS, proxy, certificate, registry block, or access limit issue. | Check connectivity to Docker Hub/registry and **daemon** proxy configuration; do not rush to reinstall Engine. |
| Linux images do not behave as expected on Windows | Desktop is in Windows containers mode or wrong platform is selected. | Switch to Linux containers for the examples in this lesson. |
| Linux reports an error when running `systemctl` | Machine does not use systemd (some containers/WSL or special distros). | Use the daemon management mechanism appropriate for the environment; if in WSL with Docker Desktop, check integration first. |

### Short diagnostic flow

```text
Does docker --version run?
  |-- No --> Check CLI installation / PATH.
  |
  +-- Yes --> Does docker compose version run?
                |-- No --> Check Compose V2 plugin.
                |
                +-- Yes --> Does docker version show Server?
                              |-- No --> Check daemon, context, permissions.
                              |
                              +-- Yes --> Does docker run --rm hello-world succeed?
                                            |-- No --> Read image/registry/runtime error.
                                            +-- Yes --> Try docker compose up.
```

For deeper investigation on a Linux machine using systemd, inspect service logs via `journalctl -u docker`. On Docker Desktop, use the application's **Troubleshoot/Diagnostics** section. Never expose the Docker API over an unencrypted/unauthenticated TCP port (especially `2375`) just to “fix” a connection error; doing so can grant host control to unauthorized parties.

## 10. Completion Checklist

- [ ] Selected the right Docker Desktop or Docker Engine setup for your environment.
- [ ] `docker --version` and `docker compose version` print versions.
- [ ] `docker version` displays both **Client** and **Server**.
- [ ] `docker info` connects to the daemon successfully in the intended context.
- [ ] `docker run --rm hello-world` works, or any image pull error has been clearly classified.
- [ ] `docker compose config` and `docker compose up` smoke test succeeded; ran `docker compose down`.
- [ ] Know how to check Docker Desktop or the Linux Docker service if the daemon stops running.

**Self-Check Questions**

1. Why can `docker compose version` succeed while `docker compose up` still reports that it cannot connect to the daemon?
2. What type of error does `docker context ls` help diagnose when working across multiple environments?
3. Why is a failure to pull `hello-world` from the registry not enough to conclude that the Docker daemon is not running?
4. On Ubuntu, why should you carefully consider the privileges of the `docker` group before adding a user?

## Official References

- [Docker Engine — Install](https://docs.docker.com/engine/install/)
- [Docker Engine — Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- [Docker Desktop — Install](https://docs.docker.com/desktop/setup/install/)
- [Docker Desktop — Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop — macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Compose — Install](https://docs.docker.com/compose/install/)
- [Docker Engine — Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/)
- [Docker — Contexts](https://docs.docker.com/engine/manage-resources/contexts/)

Commands in this document use **Compose V2** syntax: `docker compose ...`. When upgrading Docker or switching operating systems, always cross-check system requirements and installation commands against the current official documentation.
