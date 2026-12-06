# Role of WSL 2 or a Virtual Machine When Running Linux Containers

When running `docker run nginx` on Windows or macOS, a Linux container normally works as expected even though the host OS **does not use the Linux kernel as its primary kernel**. This can create the misconception that containers carry a complete operating system inside them. In reality, **Linux containers require a running Linux kernel**; on Windows and macOS, Docker typically supplies that kernel via **WSL 2 or a virtual machine (VM)**.

In the **Installation and Connectivity** chapter, understanding the role of WSL 2 and VMs helps you pick the right Docker installation method, identify where Docker Engine actually runs, reason about networking, ports, file access permissions, and resources, and troubleshoot deployment issues. It also underpins upcoming lessons on images, Dockerfiles, BuildKit, Compose, networks, volumes, and supply chain security controls.

## 1. Why Do Linux Containers Need a Linux Kernel?

Docker involves two concepts that must be kept distinct:

- An **image** contains the filesystem, libraries, application, and metadata needed to create a container. A Linux image may include user-space components such as Alpine, Debian, or Ubuntu, but **it is not a virtual machine with its own Linux kernel**.
- A **container** is one or more processes managed by the Linux kernel using isolation mechanisms such as **namespaces** (isolating process views, networking, mounts, etc.) and **cgroups** (metering and limiting resources). Multiple Linux containers on the same Docker host typically **share the same Linux kernel**.

A process inside a Linux container invokes Linux system calls and relies on capabilities provided by the Linux kernel. The Windows kernel does not directly provide an equivalent Linux environment for running standard Linux containers with Docker Engine.

Therefore, when a user's machine runs Windows or macOS, the standard deployment pattern places Docker Engine inside a **virtualized Linux environment**. Containers are created inside that environment and share its Linux kernel.

| Component | What does it do? | Does it contain its own Linux kernel? |
|---|---|---|
| Linux image | Provides filesystem, programs, and image configuration | No |
| Linux container | Runs application processes isolated by the Linux kernel | No; shares the runtime environment's kernel |
| Docker Engine | Receives requests to create, run, and manage images/containers/networks/volumes | Does not replace the kernel; needs a Linux environment for Linux containers |
| WSL 2 | Provides a Linux environment and Linux kernel inside a Windows-managed lightweight VM | Has a Linux kernel serving the WSL 2 environment |
| Linux virtual machine | Runs a Linux OS on a virtualization layer | Has the kernel of the Linux OS inside the VM |

**Technical takeaway:** WSL 2 also uses virtual machine technology. Referring to "WSL 2 or a VM" in Docker contexts usually distinguishes the **WSL 2 backend** from a **traditional VM backend like Hyper-V** or a Docker Desktop-managed VM—not that WSL 2 runs Linux containers directly on the Windows kernel.

## 2. Path from CLI to a Linux Container

Suppose Docker Desktop on Windows is configured with the WSL 2 backend:

~~~mermaid
flowchart TB
    subgraph HOST["Windows machine"]
      PS["PowerShell / Windows Terminal<br/>docker CLI"]
      DISTRO["Ubuntu on WSL 2<br/>docker CLI (with integration enabled)"]
      WINNET["Browser / service on Windows<br/>localhost:8080"]
      subgraph WSL["WSL 2 environment / Linux kernel in VM"]
        ENGINE["Docker Engine managed by Docker Desktop"]
        subgraph CNT["Linux containers"]
          NGINX["Nginx :80"]
          REDIS["Redis :6379"]
        end
        VOL["Docker networks and named volumes"]
      end
    end

    PS -->|"Docker API"| ENGINE
    DISTRO -->|"Docker API via integration"| ENGINE
    ENGINE -->|"Creates/manages"| CNT
    CNT --- VOL
    WINNET -->|"Port publish: 8080 → 80"| NGINX
~~~

The diagram illustrates **logical relationships**; the Docker API transport and port forwarding are implemented by Docker Desktop/WSL 2 via version-appropriate integration mechanisms, not necessarily a direct TCP connection from Windows into the container.

A command typically follows this path:

1. The user types `docker run ...` in **PowerShell** or in an **Ubuntu on WSL 2** distro with Docker Desktop integration enabled.
2. The **Docker CLI** sends the request to the **Docker Engine** selected by the current Docker context and connection settings.
3. Docker Engine invokes container runtime components to create the container inside the **Linux environment** running the Engine.
4. Application processes inside the container use **that environment's Linux kernel**. Networking, volumes, and cgroup limits are likewise orchestrated on the Linux side.
5. If `-p 127.0.0.1:8080:80` is passed, Docker Desktop coordinates port publishing so Windows can reach Nginx listening on port 80 inside the container.

A crucial point: **the CLI may reside on Windows, Ubuntu, or macOS, while the Engine and containers reside in the Linux VM**. Where you type the command does not determine where the container runs; the **connected Docker context/endpoint** decides which Docker Engine processes the command.

### 2.1. Is a Container a VM?

No. A VM has virtual hardware, a guest OS, and its own kernel. A typical Linux container is a set of isolated processes sharing an **existing kernel**. Running 10 containers in Docker Desktop on WSL 2 **does not mean creating 10 separate Linux VMs**.

There are two isolation boundaries to remember:

- **VM/WSL 2** creates an environment containing the Linux kernel, separating it from the Windows/macOS host.
- **Containers** isolate processes from one another inside the Linux environment, though they still share that Linux kernel.

Containers therefore do not provide the same full isolation properties as separate VMs; security must evaluate process privileges inside the container, Docker Engine, and the VM.

## 3. Common Docker Execution Models

| Machine in use | Where do Linux containers run? | Role of WSL 2 / VM | Practical notes |
|---|---|---|---|
| **Linux + standard Docker Engine** | Directly on the host's Linux kernel | Usually **no extra VM needed** | Engine and containers use the host Linux kernel; Docker Desktop on Linux is a separate case that may use a VM |
| **Windows + Docker Desktop (WSL 2 backend)** | Inside the Docker Desktop-managed Linux environment on WSL 2 | WSL 2 supplies the Linux kernel via a lightweight VM | Common setup on Windows with WSL 2 support |
| **Windows + Docker Desktop (Hyper-V backend)** | Inside a Hyper-V/Docker Desktop-managed Linux VM | Hyper-V provides the Linux VM | Availability depends on Windows edition, Docker Desktop, and configuration |
| **Windows + self-installed Docker Engine in a WSL 2 distro** | Inside the WSL 2 Linux distro | WSL 2 provides the Linux kernel | This is a **separate Engine** if `dockerd` is actually installed and run in the distro; requires independent management |
| **macOS + Docker Desktop** | Inside a Docker Desktop-managed Linux VM | VM provides the Linux kernel | macOS lacks WSL 2; virtualization backend is managed by Docker Desktop |
| **Linux VM on any OS** | Inside that VM's Linux guest | VM runs the Linux guest and Docker Engine | Useful on virtual servers, labs, or hypervisor environments |

Docker can run **Windows containers** in the corresponding Windows mode. Those use Windows mechanisms and the Windows kernel; that is a **different mode from the Linux containers** discussed here. Switching container modes or switching Docker contexts changes which images/containers are visible and which images can run.

### 3.1. How Are WSL 2 and Hyper-V Related?

WSL 2 runs a real Linux kernel inside a lightweight VM managed by Windows and tightly integrated with Windows command-line tools, filesystems, and networking. Hyper-V is also a Microsoft virtualization technology, though how Docker Desktop structures the VM and integrates user distros differs from the WSL 2 backend.

With **Docker Desktop + WSL 2**, you do not need to install a separate Docker Engine inside Ubuntu to use Docker. Docker Desktop provides the Engine in its managed backend and can **integrate the Docker CLI with the Ubuntu distro**. Ubuntu is where you work with source code, shells, and Linux tools; it does not need to host Docker Desktop's `dockerd` process.

Conversely, if you **manually install and start `dockerd` inside Ubuntu**, it can act as an independent Engine separate from Docker Desktop. Having two Engines leads to different sets of images, containers, and volumes depending on which Engine receives the command. This is a common reason learners encounter "containers visible in PowerShell but missing in Ubuntu."

### 3.2. Does a VM Change Docker Commands?

Most operations stay identical: `docker pull`, `docker build`, `docker run`, and `docker compose up` still talk to Docker Engine. However, when Engine runs in a VM, you must also keep in mind:

- **Bind mount paths** must be translated/shared between the host and the Linux environment.
- **Named volume data** usually lives inside the Linux storage space managed by Engine/Desktop.
- **Published ports** must traverse the connection mechanism from host to VM/container.
- **CPU, RAM, and disk** used by containers are bounded by both the VM and physical host hardware.
- **Filesystem permissions** follow Linux semantics on the container side, which can differ from Windows/macOS permissions.

This is why knowledge of WSL 2/VMs directly affects BuildKit, Compose, build times, I/O performance, and operational troubleshooting.

## 4. Checking WSL 2 Before Running Docker on Windows

This section applies to **Windows using Docker Desktop with the WSL 2 backend**. Run `wsl ...` commands in **PowerShell or Windows Terminal on the Windows side**, not in the Linux shell inside Ubuntu. Some installation steps may require admin privileges, Internet access, and a Windows restart.

### 4.1. Confirming the Virtualization Platform

The machine must meet the WSL 2/Docker Desktop requirements for its Windows edition; CPU virtualization must be supported and enabled if required by the system. Check:

~~~powershell
wsl --status
wsl --list --verbose
~~~

Listing distros shows the WSL version in the `VERSION` column. For the Linux distro used in exercises, the expected value is `2`.

Illustrative example:

~~~text
  NAME      STATE           VERSION
* Ubuntu    Running         2
~~~

Actual distro names and Running/Stopped states may differ.

If WSL is not installed yet and the machine supports automatic installation, you can install it via:

~~~powershell
wsl --install -d Ubuntu
~~~

This command may require a reboot and completing Ubuntu user account setup. When WSL is present but its kernel/components need updating, run:

~~~powershell
wsl --update
~~~

If Ubuntu is installed but still on WSL 1, verify the exact distro name with `wsl --list --verbose` before converting:

~~~powershell
wsl --set-version Ubuntu 2
~~~

**Having a separate Ubuntu distro is not strictly required for Docker Desktop to run Linux containers on WSL 2**. An Ubuntu distro is useful for working in a Linux shell and keeping source code on a Linux filesystem. On some setups, the WSL list also contains internal distros managed by Docker Desktop; do not modify or delete those internal distros to "clean up" WSL without understanding the impact.

### 4.2. Configuring Docker Desktop and WSL Integration

After installing Docker Desktop for your Windows version, verify the relevant settings:

1. Select **Linux containers** (if Docker Desktop offers switching between Windows and Linux containers).
2. In **Settings > General**, enable **WSL 2 based engine** when this option is present and appropriate for the system.
3. In **Settings > Resources > WSL Integration**, enable integration for the Ubuntu distro you plan to use, if that settings page is available.
4. Apply changes and ensure Docker Desktop/Engine is running.

UI paths may change across Docker Desktop versions and backend modes. A more reliable verification criterion than button placement is that **the Docker CLI successfully connects to a Linux-type Engine**.

### 4.3. Verifying Which Engine the Docker CLI Talks To

Open PowerShell:

~~~powershell
docker version
docker context ls
docker info
~~~

Then open Ubuntu in WSL 2 if Docker Desktop integration is enabled:

~~~bash
docker version
docker context ls
docker info
~~~

What to check:

- `docker version` displays both **Client** and **Server**. Seeing Client while Server errors means the CLI is not connected to the right Engine.
- `docker context ls` lists Docker contexts and marks the active one (`*`). Docker Desktop with a Linux backend often shows a context like `desktop-linux`, though exact names depend on configuration.
- In `docker info`, the **OSType** field for an Engine running Linux containers is `linux`. Query it concisely with:

~~~bash
docker info --format '{{.OSType}}'
~~~

Expected output when connected to the right Linux Engine:

~~~text
linux
~~~

Run the same command in both PowerShell and Ubuntu. If both CLIs connect to the **same Docker Engine**, they see the exact same containers and images managed by that Engine. If they differ, check Docker contexts and endpoints; never assume all terminal windows automatically point to the same daemon.

> **Note:** The `DOCKER_HOST` environment variable, if set, can cause the Docker CLI to use an endpoint other than the expected context. During diagnosis, inspect both contexts and Docker-related environment variables.

## 5. Practice: Running a Linux Container from Windows

The goal is to prove that **the CLI runs on Windows**, while the process inside the container uses the **Linux kernel**.

In PowerShell, run:

~~~powershell
docker run --rm alpine:3.21 uname -s
~~~

Expected output:

~~~text
Linux
~~~

`uname -s` runs **inside the container** to query the OS/kernel visible to the process. Seeing a Windows machine in the terminal while the command outputs `Linux` provides clear evidence of the Linux kernel environment behind the Docker CLI. `--rm` automatically deletes the container upon completion, while the pulled image may remain cached.

Next, start Nginx:

~~~powershell
docker run -d --name linux-web-lab -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker port linux-web-lab
curl.exe http://127.0.0.1:8080/
~~~

Explanation:

- `-d` runs Nginx in the background inside a Linux container.
- `-p 127.0.0.1:8080:80` publishes **container port 80** to **port 8080 on the host loopback**.
- `curl.exe` in PowerShell sends an HTTP request from Windows, while the response is served by Nginx inside the Linux container.
- `docker port` shows the actual port mapping.

If Docker Desktop integration is enabled for Ubuntu, open an Ubuntu terminal and run:

~~~bash
docker ps
docker logs --tail 20 linux-web-lab
curl -I http://127.0.0.1:8080/
~~~

Depending on WSL networking mode, localhost forwarding, and Docker Desktop's network integration, accessing the port from Ubuntu may have distinct conditions. If `docker ps` in Ubuntu still sees `linux-web-lab`, that proves Ubuntu's CLI reaches the Engine managing the container; **HTTP reachability over localhost is a separate network check**. You can check `docker logs` to see whether Nginx served the request.

Stop and clean up the test container from PowerShell or from Ubuntu connected to the same Engine:

~~~bash
docker rm -f linux-web-lab
~~~

**Self-explanation:** Why does a Windows terminal running a Docker command return `Linux` from `uname -s` inside the container? Which component receives the Docker API call? What roles do the Windows kernel, the WSL 2 kernel, and the Linux container play in this flow?

## 6. Three Commonly Confused Connection Layers

In a setup spanning Windows, WSL 2, VMs, and containers, "cannot connect" can indicate very different faults.

### 6.1. CLI → Docker Engine Connection

This is the connection **for managing Docker**. Examples:

~~~bash
docker ps
docker image ls
docker compose ls
~~~

If these commands report they cannot connect to the daemon, do not debug the web app yet: check whether Docker Desktop is running, the Docker CLI is available in the terminal, the context/endpoint is right, and WSL integration is enabled for the distro.

When using the **Docker Desktop WSL 2 backend**, running `sudo systemctl start docker` inside Ubuntu is not the right fix for the Desktop-managed Engine. That command only applies if you **deliberately installed a separate Docker Engine inside Ubuntu** and configured the distro with an appropriate service manager.

### 6.2. Host/VM → Published Container Port Connection

This is the connection **to the application**. Example:

~~~bash
docker run -d --name port-demo -p 127.0.0.1:8080:80 nginx:alpine
~~~

Keep three distinct address concepts separate:

| Address / location | Meaning |
|---|---|
| `127.0.0.1` **on Windows** | Loopback of the Windows host, where Docker Desktop can publish application ports |
| `127.0.0.1` **inside container** | Loopback of **that specific container** |
| Container IP / network | Container address on a Docker network, typically a managed internal address that can change |

In `-p 127.0.0.1:8080:80`, `127.0.0.1:8080` specifies the **host-side published address/port**, while `80` is the port inside the container. If the app inside the container only binds to the container's loopback instead of an address able to accept connections from outside its network namespace, port mapping may not work as expected. Nginx in the example image is already configured to listen appropriately.

Publishing with `-p 8080:80` does not restrict the host address like the `127.0.0.1` example; depending on defaults, it can cause the service to listen on external interfaces. In learning environments or when LAN access is not needed, **binding to 127.0.0.1** limits network exposure.

WSL 2 networking modes (such as NAT or mirrored where supported), firewalls, VPNs, and Docker Desktop port publishing can all affect reachability from Windows/WSL/LAN. **Do not hardcode dynamic WSL 2 or container IPs as fixed addresses in application configs**.

Clean up after testing:

~~~bash
docker rm -f port-demo
~~~

### 6.3. Container ↔ Container Connection

This is connectivity between **application services** on a Docker network. When two containers share the same **user-defined Docker network**, they can generally resolve each other via DNS using container/service names.

Example:

~~~bash
docker network create service-lab
docker run -d --name cache-lab --network service-lab redis:7-alpine
docker run --rm --network service-lab redis:7-alpine redis-cli -h cache-lab ping
~~~

Expected output:

~~~text
PONG
~~~

Redis does not need port 6379 published to Windows for a client container on the same network to reach Redis. In multi-service apps using **Docker Compose**, Compose typically creates a default network and provides DNS by **service name**, such as `redis` or `db`.

Clean up lab resources:

~~~bash
docker rm -f cache-lab
docker network rm service-lab
~~~

**Rule of thumb:** "CLI cannot manage containers" is a **CLI → Engine** issue; "browser cannot open web app" is a **host → application port** issue; "app cannot call Redis" is a **container → container** issue. Each has different checks and fixes.

## 7. Files, Volumes, and Data Storage Location When Docker Runs in a VM

Because the Engine lives in a Linux VM/WSL backend, Docker's storage location may **differ from where your terminal is open**.

### 7.1. Image Layers, Container Filesystem, and Named Volumes

- **Image layers** and container writable layers are managed by Docker Engine inside the Engine's Linux storage area.
- **Named volumes** are also managed by Docker Engine. Volumes can outlive deleted containers, decoupling application data from container lifecycles.
- **Bind mounts** attach a host file/directory path into a container; with Docker Desktop, this may involve file sharing and host ↔ VM path translation.

Test a named volume to observe the difference:

~~~bash
docker volume create kernel-lab-data
docker run --rm -v kernel-lab-data:/data alpine:3.21 sh -c "echo persisted > /data/example.txt"
docker run --rm -v kernel-lab-data:/data alpine:3.21 cat /data/example.txt
~~~

Expected output is `persisted`. The first container was removed right after writing, yet the volume persisted so the second container could read the data.

If this is only test data and no longer needed:

~~~bash
docker volume rm kernel-lab-data
~~~

Do not manually edit contents inside Docker Desktop/VM internal system directories using Windows or macOS file managers. Use volume mounts, Docker commands, and proper backup tools. **Named volumes do not replace backups**: resetting Docker Desktop, removing a volume, or VM storage corruption can still cause data loss.

### 7.2. Why Does Source Code Location Affect Build Performance?

Suppose you use WSL 2 Ubuntu as your development environment:

- Source code at `~/projects/my-app` resides on the **Linux filesystem** of the WSL 2 distro.
- Source code at `/mnt/c/Users/...` is accessed from Ubuntu through the integration layer to the Windows filesystem.

For workloads with **many small files**, such as `npm install`, large build contexts, dependency scanning, or heavy file I/O, performance is generally better when source code and working data sit directly inside the WSL 2 distro's Linux filesystem, close to Linux tooling. Actual differences depend on WSL/Docker versions and project type.

A common workflow is keeping repositories in Ubuntu's `~/projects` and opening them from Windows with a WSL-aware editor. With **Docker Desktop WSL integration**, the CLI in Ubuntu can build images from that folder without copying code to the C drive.

With bind mounts on Docker Desktop, verify **which side interprets the path** and the level of file sharing. For example, this syntax runs from a Linux shell in WSL with Docker integration:

~~~bash
docker run --rm -v "$PWD":/workspace -w /workspace alpine:3.21 ls -la
~~~

`"$PWD"` is expanded by the Linux shell to the current directory path. Depending on the shell and OS, passing paths for the same idea from PowerShell or macOS differs. In Dockerfiles, watch out for permissions, executable bits, and line endings (`LF`/`CRLF`) because build steps execute in a Linux environment.

**BuildKit connection:** During `docker build`, the Docker CLI/builder grabs the build context, executes Dockerfile steps in an environment with Linux capabilities, and produces image layers. Slow file sharing, oversized build contexts, or improper permissions can all slow down or break builds; `.dockerignore` and clean source organization reduce this overhead.

## 8. CPU, RAM, Disk, and Security Boundaries

### 8.1. Remember There Are Two Resource Tiers

On Windows/macOS using a Linux VM, **containers cannot exceed what the VM/backend can obtain**, and the VM itself is bounded by physical host hardware. Individual containers can also have their own resource limits (cgroups) inside the Linux environment.

Example declaration in `compose.yaml`:

~~~yaml
services:
  app:
    image: nginx:alpine
    mem_limit: 256m
    cpus: 0.5
~~~

This is an example for *one service* illustrating container limits, not a setting to copy blindly to every app. Observe resource usage with:

~~~bash
docker stats --no-stream
docker info
~~~

For WSL 2, Windows provides mechanisms to configure WSL VM resources. `%UserProfile%\.wslconfig` on the **Windows side** can configure system-wide WSL 2 limits, for example:

~~~ini
[wsl2]
memory=6GB
processors=4
swap=2GB
~~~

This is **only an illustrative configuration**; pick values based on actual machine RAM/CPU and workload requirements. Changing certain WSL settings may require `wsl --shutdown` followed by restarting WSL/Docker Desktop; that command **stops all running WSL distros and can interrupt containers/workloads**, so run it only after stopping active work. For Docker Desktop with the Hyper-V backend, VM resource configuration may live in Docker Desktop's Resource settings instead of `.wslconfig`.

Images, containers, and volumes also consume host disk space through Docker/VM storage. When the disk fills up, builds and applications can fail even when the container's mounted filesystem still looks normal internally. Inspect usage before deleting data:

~~~bash
docker system df
docker volume ls
docker image ls
~~~

Do not delete all images, volumes, or reset Docker Desktop data without first identifying what must be preserved.

### 8.2. A VM Does Not Automatically Make Every Container Safe

While a VM establishes a boundary between the Windows/macOS host and the Linux kernel, **all Linux containers under the same Engine still share that Linux kernel**. If a container runs with excessive privileges, mounts the Docker socket, or exposes unnecessary services, risk increases.

Principles to apply during learning and deployment:

1. **Trust images:** prefer images from verifiable sources, use explicit versions/digests at release; scan for vulnerabilities and check dependencies/SBOMs in the build pipeline.
2. **Reduce privileges:** use non-root users where feasible, drop capabilities, and avoid `--privileged` or mounting the Docker socket unless truly required.
3. **Protect administrative endpoints:** access to Docker Engine is effectively high-level administrative control over the Docker environment. Never expose the Docker API/daemon to untrusted networks.
4. **Minimize network exposure:** publish only necessary ports; data services like Redis should stay on internal application networks.
5. **Isolate data:** avoid sharing sensitive host folders into containers; manage secrets with proper mechanisms rather than baking them into images; perform backups and test restores.
6. **Keep systems updated:** maintain Docker Desktop, WSL/Linux kernel components, base images, and runtimes on a tested update schedule.

Docker Desktop, WSL, and VMs supply the Linux execution layer; these controls remain necessary to protect the supply chain and runtime operations.

## 9. Installation and Connectivity Troubleshooting Table

| Symptom | Possibilities to check | Checks and resolution |
|---|---|---|
| `wsl` unavailable or no WSL 2 distro | Windows/WSL not installed or unsupported; CPU virtualization or required features off | In **PowerShell**: `wsl --status`, `wsl --list --verbose`; check current Windows and Docker Desktop requirements |
| Ubuntu shows VERSION 1 | Distro is not on WSL 2 yet | Run `wsl --set-version <DistroName> 2` with exact distro name; check WSL 2 requirements |
| `docker: command not found` in Ubuntu | CLI not exposed to distro, or Docker Desktop integration off | Verify Docker Desktop is installed and **WSL Integration** is enabled for that distro |
| `Cannot connect to the Docker daemon` | Docker Desktop/Engine stopped; wrong context or `DOCKER_HOST`; broken integration | `docker version`, `docker context ls`, `docker info`; start/check the appropriate Engine |
| PowerShell sees containers, Ubuntu does not | Two CLIs are targeting different Engines/contexts/endpoints | Compare `docker context ls`, `docker info`, and `DOCKER_HOST` in each terminal; check for a separate Engine in WSL |
| `docker info` shows OSType windows when trying Linux images | Pointing to Windows Engine / Windows containers mode | Switch to Linux containers/Linux backend if supported, verify `OSType: linux` |
| `docker ps` succeeds but `localhost:8080` fails | App not running/ready, port not published properly, port conflict, firewall, or forwarding | `docker ps`, `docker port <name>`, `docker logs <name>`; check host port and app port |
| Web app works from Windows but unreachable from other hosts | Bound to `127.0.0.1`, firewall, NAT/host network, or network policy | Confirm access requirements, bind only appropriate interfaces, and add security controls |
| Builds are very slow with code on `/mnt/c` | Cross-filesystem access cost from Linux tools to Windows, oversized build context | Compare build speed with repo on WSL Linux filesystem; use `.dockerignore`, caching, and measure again |
| Permission errors or `/bin/sh^M` script error | Permission/executable bit or line-ending differences between Windows and Linux | Check file permissions, shebang, LF/CRLF, and mount/build context handling |
| Container runs out of memory or build gets killed | Container/VM/WSL limits or host memory pressure | `docker stats`, `docker info`; inspect cgroups, WSL/VM resources, and process logs |
| Data lost after reset or volume deletion | Data was stored only in writable layer, volume deleted, or Docker storage reset | Verify mounts, persistence mechanism, and backups; restore from tested backup |

**Short diagnostic sequence:** confirm whether the terminal runs on **Windows or Linux** → check if **CLI reaches Engine** → confirm **Linux or Windows Engine** → check **container running/healthy** → check **ports/network** → check **files, volumes, and resources**. Once one step passes, move to the next instead of changing multiple settings at random.

## 10. Comprehensive Practice and Self-Assessment

Complete this exercise on a Windows machine with WSL 2 and Docker Desktop WSL backend, or adapt the CLI/VM steps to your macOS or Linux setup.

**Scenario:** You receive a containerized web application project. On Windows, Docker commands work in PowerShell, yet a colleague wants to develop from WSL 2 Ubuntu. The project requires web access via localhost, a volume for data persistence, and the ability to build images from source inside WSL.

Evidence to gather:

| Step | Action to take | Result you must be able to explain |
|---|---|---|
| 1 | Run `wsl --status`, `wsl --list --verbose` in PowerShell | Which distro is on WSL 2? Where is the Linux kernel provided? |
| 2 | Run `docker version`, `docker context ls`, `docker info --format '{{.OSType}}'` from PowerShell | Which Engine is the CLI connected to? Is it running Linux containers? |
| 3 | Repeat the checks from WSL Ubuntu if integrated | Do both CLIs see the same containers/images? If not, why? |
| 4 | Run `docker run --rm alpine:3.21 uname -s` | Why does the command output `Linux` on a Windows machine? |
| 5 | Run Nginx with `-p 127.0.0.1:8080:80` and request it from Windows | Which layers does the HTTP request traverse? Where is `127.0.0.1`? |
| 6 | Write and read data via a named volume from two different containers | Within which Engine/VM does the data reside, and why does it persist? |
| 7 | Place source on the WSL Linux filesystem and test a bind mount or simple Dockerfile build | Path, permission, and performance differences compared to `/mnt/c` |
| 8 | Run `docker stats --no-stream` and `docker system df` | How do containers, the VM, and the host divide resource responsibilities? |

Three end-of-lesson self-check questions:

1. **Is WSL 2 a virtual machine?** Yes: WSL 2 runs a Linux kernel inside a Windows-managed VM. Calling it the "WSL 2 backend" highlights the integration style and Linux environment management, not the absence of virtualization.
2. **Why shouldn't you install a separate Docker Engine in Ubuntu when Docker Desktop WSL integration is enabled?** Because Ubuntu's CLI can use the Docker Desktop-managed Engine directly. Adding a separate Engine is only warranted when intentionally needed and with daemon/context management clearly controlled.
3. **Why can't a container see Windows' `localhost` as its own `localhost`?** Because a container has its own network namespace; `localhost` inside a container points to the container itself. Docker port publishing, networks, DNS, and VM/WSL forwarding provide deliberate communication paths.

When you can explain **where the Docker CLI is, where the Engine is, which Linux kernel serves the container, and which boundaries requests/files/volumes cross**, you have mastered the installation and connectivity foundation. From there, deploying images, building with Dockerfiles/BuildKit, orchestrating services with Compose, setting resource limits, and troubleshooting will follow a clear technical model rather than trial-and-error commands.
