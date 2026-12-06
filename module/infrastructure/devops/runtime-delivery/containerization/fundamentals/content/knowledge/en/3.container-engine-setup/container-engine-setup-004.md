# Role of WSL 2 in the Docker Desktop Environment on Windows

In the **Preparing the Environment and Working with the Container Engine** chapter, WSL 2 is the foundational layer that enables Docker Desktop to run Linux containers on Windows. WSL 2 provides a Linux environment with a real kernel inside a lightweight virtual machine managed by Windows. Docker Desktop uses this environment to run Docker Engine, while developers can interact from PowerShell, Windows Terminal, or Linux distributions with WSL integration enabled.

This is foundational knowledge for **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**. Understanding the role of WSL 2 lets learners clearly distinguish the Windows host, the Linux environment, Docker Engine, and containers; enabling proper environment setup, source code and data organization, networking, resource limits, and troubleshooting when developing containerized applications on Windows.

## 1. What Is WSL 2?

**Windows Subsystem for Linux (WSL)** allows running a Linux environment on Windows without users having to manually manage a separate Linux computer. WSL has two main generations:

- **WSL 1** translates Linux system calls to interact with the Windows kernel. It does not run an actual Linux kernel.
- **WSL 2** runs a real Linux kernel inside a lightweight virtual machine managed by Windows. The kernel is updated through the WSL update mechanism.

This distinction matters for Linux containers. Docker requires Linux kernel capabilities such as namespaces, cgroups, filesystems, and the network stack to create and isolate containers. WSL 2 provides a compatible kernel environment for Docker Desktop to run Linux containers on Windows machines.

WSL 2 still uses virtualization technology. The convenience is that Windows manages the underlying virtual machine, filesystem integration, networking, and development tooling; users do not need to install and maintain a full Linux VM as with traditional virtualization solutions.

WSL 2 and Docker Engine have distinct responsibilities:

- WSL 2 provides the Linux kernel and Linux runtime environment.
- Docker Engine manages images, containers, networks, volumes, and container lifecycles.
- Docker Desktop installs, configures, and connects Docker components on Windows with the Linux backend.
- Linux distributions such as Ubuntu serve as workspaces where users can open terminals and run shells, Git, compilers, and development tools.

Therefore, installing WSL 2 alone does not mean you have Docker Engine. Docker Desktop or an appropriate Docker Engine installation is still required to create and manage containers.

## 2. Docker Desktop Architecture When Using WSL 2

When the WSL 2 backend is enabled, Docker Desktop uses a Linux environment managed by Docker Desktop itself to run Docker Engine. User Linux distributions can have WSL Integration enabled to access that Docker Engine.

High-level diagram:

~~~text
Windows host
  |
  +-- PowerShell / Windows Terminal
  |       |
  |       +-- Docker CLI
  |
  +-- Docker Desktop
          |
          +-- WSL 2 backend
                  |
                  +-- Linux kernel in lightweight VM
                  |
                  +-- Linux environment managed by Docker Desktop
                          |
                          +-- Docker Engine
                                  |
                                  +-- Images and container layers
                                  +-- Networks and volumes
                                  +-- Linux containers

User's Ubuntu / Debian / WSL distro
  |
  +-- Shell, Git, compiler, editor, and development apps
  |
  +-- WSL Integration
          |
          +-- Docker CLI and connection to Docker Desktop's Docker Engine
~~~

It is important to understand one key point: Docker Desktop's Docker Engine does not necessarily run inside the Ubuntu distribution where the user opens a terminal. Docker Desktop manages its own backend Linux environment; WSL Integration connects selected distros to that engine.

A command like the following can be run from PowerShell or from a WSL distro with integration enabled:

~~~bash
docker version
~~~

The output contains Client and Server sections. Client is the command-line tool invoked by the user; Server reflects the Docker Engine serving the request. If only Client appears and Server cannot be reached, check Docker Desktop, the backend, and the Docker context.

### 2.1. Processing Flow When Running a Container

When a user runs:

~~~bash
docker run --rm hello-world
~~~

the high-level processing flow is as follows:

1. The Docker CLI receives the command and sends a request to Docker Engine.
2. Docker Engine checks local images; if absent, the engine pulls the image from the registry.
3. The engine prepares the image layers and a writable layer for the container.
4. The engine instructs the runtime to create the container process inside the Linux environment.
5. The WSL 2 Linux kernel provides the process, network, mount isolation, and resource limit mechanisms needed.
6. The container runs, returns output to the terminal, and is removed after the process finishes because of the **--rm** option.

Linux containers share the Linux kernel in the WSL 2 environment. Each container has its own configured filesystem, network namespace, and process view, rather than having its own dedicated kernel like an independent virtual machine.

## 3. Why Does Docker Desktop Use WSL 2?

WSL 2 enables Docker Desktop to provide a suitable Linux environment for Linux containers on Windows. Key benefits include:

**Linux kernel compatibility.** Docker can use required Linux kernel features for containers instead of emulating all Linux behavior through a compatibility layer like WSL 1.

**Integration with Windows development tools.** Users can open projects with a Windows editor, work in a Linux shell, and invoke the Docker CLI from both environments when integration is configured.

**Reduced VM administration.** Windows and Docker Desktop manage the virtualization backend. Users do not need to manually create, install an OS, configure virtual NICs, and maintain a separate Linux VM just to run Docker.

**Closer parity with Linux deployment targets.** When the target platform is Linux, building and running containers on a Linux kernel helps catch differences in packages, file permissions, shells, filesystems, and process behavior early.

**Support for multi-service workflows.** Docker Compose can start APIs, databases, caches, and message brokers within the same development environment. WSL 2 supplies the Linux foundation for those containers to run.

WSL 2 does not turn containers into virtual machines. Linux containers still share the Linux backend environment's kernel, whereas each virtual machine has its own kernel and operating system. WSL 2 provides an underlying VM layer for Docker Desktop's entire Linux container environment.

## 4. WSL Integration and Linux Distributions

WSL can install multiple Linux distributions, such as Ubuntu or Debian. Docker Desktop lets you enable integration per distro. When enabled, terminals inside the distro can use the Docker CLI and connect to the Docker Engine managed by Docker Desktop.

The typical setup workflow includes:

1. Install and start WSL 2 on Windows.
2. Install Docker Desktop and select WSL 2 as the backend for Linux containers.
3. Launch Docker Desktop and wait for the engine to become ready.
4. Open Docker Desktop Settings and go to Resources, WSL Integration.
5. Enable integration for the distros you need, such as Ubuntu.
6. Close and reopen the distro terminal, then verify with **docker version**.

The names and locations of some Settings items may vary by Docker Desktop version. Look for WSL Integration under the Resources section when configuring.

You can check WSL status from PowerShell:

~~~powershell
wsl --status
wsl --list --verbose
~~~

The output of **wsl --list --verbose** displays installed distros and their WSL versions. A distro must run on Version 2 to use the WSL 2 environment. If a distro is using Version 1, you can convert it with:

~~~powershell
wsl --set-version Ubuntu 2
~~~

Replace **Ubuntu** with the exact distro name shown in your machine's list. Conversion may take time depending on filesystem size.

To update the WSL kernel and components:

~~~powershell
wsl --update
~~~

After changing WSL settings or when the backend hangs, you can shut down running WSL instances:

~~~powershell
wsl --shutdown
~~~

This command stops all active WSL distros. Save work inside Linux terminals and applications before running it. Afterward, reopen Docker Desktop and the desired distros.

### 4.1. Do Not Arbitrarily Install Two Independent Docker Engines

When WSL Integration is enabled, Docker Desktop provides the ability to call its engine from the distro. Installing another standalone Docker Engine inside the same distro can create two daemons, two image stores, and two different socket configurations. When that happens, the **docker** command may connect to the wrong engine or behave inconsistently.

In a Docker Desktop environment, choose one engine to manage containers and use WSL Integration so distros access that engine. Only install a separate Docker Engine inside a distro when there is a clear architectural requirement and you actively manage service, socket, context, storage, and daemon lifecycle conflicts.

## 5. Source Code and Filesystems: Where Should Projects Live?

WSL 2 has a separate Linux filesystem for each distro. Windows can access this filesystem via the WSL network path, and the distro can access Windows drives via mounts like **/mnt/c**.

Both approaches are useful, but source code placement affects performance when containers access files via bind mounts.

For Linux projects built or run in Linux containers, it is usually best to place source code inside the Linux filesystem, for example:

~~~bash
mkdir -p ~/projects/catalog-api
cd ~/projects/catalog-api
~~~

If source code resides on a Windows drive, such as **C:\Users\dev\projects\catalog-api**, the distro typically accesses it via a path like **/mnt/c/Users/dev/projects/catalog-api**. This is convenient when Windows tools need direct access, but I/O operations with many small files can be slower when bind mounted into Linux containers. File-change watchers may also behave differently compared to a Linux filesystem.

Practical recommendations:

- Place source code in **/home/<user>** or an equivalent Linux directory when most builds and runs happen in Linux containers.
- Use an editor that supports opening projects inside WSL, so the editor works directly against the Linux filesystem.
- Keep files that must be shared with Windows in an appropriate location, but avoid copying the entire project back and forth between the two filesystems on every build.
- Do not change file permissions or ownership en masse to work around mount errors; check the container's runtime user and the permissions of the specific directory.
- Use **.dockerignore** to exclude build directories, caches, local dependencies, and files that do not need to be sent into the build context.

Example .dockerignore:

~~~text
.git
node_modules
target
build
dist
.env
*.log
~~~

What to exclude depends on the project's language and structure. Do not include files containing passwords or tokens in the build context if the Dockerfile does not need them.

## 6. WSL 2, Images, Containers, and Docker Data

Docker Desktop stores images, writable layers, and volume data in its managed storage area on the backend. This storage area is managed separately from the filesystem of the distro where users write source code.

This has several consequences:

- Deleting a container does not automatically delete its image or named volumes.
- Unregistering or deleting an Ubuntu distro does not necessarily delete Docker data managed by Docker Desktop.
- Deleting or resetting Docker Desktop data can remove containers, images, and volumes stored in Docker Desktop's data area.
- Data in a distro's directories and data in Docker named volumes have separate lifecycles.

For data that needs to persist across container recreation, use a named volume or an external storage service instead of writing to the writable layer. For example:

~~~bash
docker volume create pgdata
docker run -d \
  --name postgres-dev \
  -e POSTGRES_PASSWORD=dev-password \
  -v pgdata:/var/lib/postgresql/data \
  -p 5432:5432 \
  postgres:17
~~~

The **pgdata** named volume is managed by Docker and exists independently of the **postgres-dev** container. If the container is removed and recreated with the same volume, the database can reuse the previous data. In this learning example, the password is passed directly to illustrate syntax; do not use this practice for production credentials or commit passwords to repositories.

You can inspect Docker storage resources with:

~~~bash
docker volume ls
docker system df
~~~

A named volume is not a backup. Data can still be lost due to accidental deletion, storage corruption, or logic errors. For important data, back up to an independent location and test restores periodically.

Docker Desktop may allow changing the disk image location in Settings. Moving or backing up Docker's data area should follow the procedure for your Docker Desktop version; do not copy or edit virtual disk files while the backend is running.

## 7. Networking Between Windows, WSL 2, and Containers

Docker Desktop manages container networking and port forwarding so applications on Windows can reach services inside containers. Developers generally do not need to look up the WSL 2 VM's IP address manually.

Example of running a web server in a container:

~~~bash
docker run --rm -d --name web-demo -p 8080:80 nginx
~~~

The **-p 8080:80** option publishes port 80 inside the container to port 8080 on the host. You can open a browser on Windows and visit:

~~~text
http://localhost:8080
~~~

After testing:

~~~bash
docker stop web-demo
~~~

A container may need to connect to a service running on the Windows host. With Docker Desktop, the hostname **host.docker.internal** is commonly used for containers to reach the host. For example, if a development service on Windows listens on port 9000, an application inside a container can attempt to connect to **host.docker.internal:9000**, provided the firewall and service allow the connection.

Key points to remember:

- Containers on the same Docker network can communicate by service name or container name per the network's DNS configuration.
- From the Windows host, use the published port to reach container services.
- From inside a container, do not assume **localhost** refers to the Windows host; **localhost** inside a container is that container itself.
- Do not depend on internal WSL 2 IP addresses because those addresses can change after restarts.
- If a port is already in use by another application, Docker may fail to publish the port. Choose another host port or stop the conflicting service.

## 8. CPU, Memory, and WSL 2 Resources

WSL 2 runs in a lightweight virtual machine and consumes resources from the Windows machine. Docker containers consume CPU, memory, disk space, and I/O through the Linux backend environment. When running multiple containers, databases, or large image builds, setting resource limits helps keep the development machine stable.

Depending on Windows and Docker Desktop versions, WSL 2 resources can be tuned using a **.wslconfig** file in the Windows user profile directory. For example:

~~~ini
[wsl2]
memory=8GB
processors=4
swap=2GB
~~~

This is only an illustrative configuration. Choose limits suited to your machine's RAM, CPU, and needs. Setting limits too low can cause builds to fail or databases to be killed due to out-of-memory errors; allocating too much to WSL 2 can starve Windows and other applications.

After editing WSL 2 settings, shut down WSL instances so the configuration applies on the next startup:

~~~powershell
wsl --shutdown
~~~

Then restart Docker Desktop and the required distros. Some settings in Docker Desktop may depend on backend and version; check current documentation and Settings UI before changing machine-level configurations.

In addition to WSL 2 limits, you should still set CPU and memory limits for individual containers when appropriate. For example:

~~~bash
docker run --rm --memory=512m --cpus=1 nginx
~~~

This command limits the container to 512 MiB of memory and at most one CPU via Docker's mechanism. Container limits and total WSL 2 limits address two different scopes: one controls each workload, while the other caps the resources of the Linux backend environment.

## 9. Does WSL 2 Replace Windows Containers?

Docker Desktop's WSL 2 backend primarily serves **Linux containers** on Windows. Linux containers use the Linux kernel provided by the WSL 2 backend.

**Windows containers** require the Windows kernel and a Windows container–compatible environment. Docker Desktop includes a mode switch between Linux containers and Windows containers on supported versions and configurations. Switching modes changes which type of image can run; a Linux image like **nginx:latest** cannot run directly as a Windows container merely because Docker Desktop is open on Windows.

Select the container type based on the target operating system:

| Need | Suitable environment |
|---|---|
| Developing Linux APIs, Linux web servers, Linux databases | Docker Desktop with WSL 2 backend |
| Testing Linux images before deploying to Linux servers | Docker Desktop with WSL 2 backend |
| Running apps dependent on Windows APIs or Windows base images | Windows containers on a supported Windows environment |
| Developing Linux command-line tools and builds | WSL 2 distro, optionally with Docker Desktop WSL Integration enabled |

WSL 2 does not turn Windows into Linux, nor does it make Windows containers run on a Linux kernel. It provides a Linux backend for running Linux workloads.

## 10. Security When Integrating Docker Desktop with WSL 2

WSL 2 provides a convenient Linux environment, but it does not replace container security principles. Users must manage access permissions to Docker Engine, WSL distros, the Windows filesystem, and data mounted into containers.

Principles to follow:

- Enable WSL Integration only for distros you need and trust.
- Understand that anyone with control over Docker Engine can create containers that mount the host filesystem and access data permitted to the account.
- Do not mount entire drives or personal directories into a container if the application only needs a subdirectory.
- Do not store passwords, tokens, or private keys in Dockerfiles, image layers, committed configuration files, or command history.
- Use non-root users inside containers when supported by the application; control read and write permissions on volumes.
- Use images from clear sources, update base images, and scan for vulnerabilities according to project procedures.
- Do not treat WSL 2 or containers as a security boundary replacing Windows accounts, firewalls, and machine data-protection policies.

Because Linux containers share the backend's kernel, vulnerabilities in the kernel or Docker configuration can have an impact broader than a single container. Keep Windows, WSL, Docker Desktop, and base images updated according to organizational maintenance policies.

## 11. Troubleshooting Procedure for Common Issues

When Docker Desktop fails to run or a WSL distro cannot connect to Docker Engine, check layer by layer.

### 11.1. Verify WSL 2 Is Working

In PowerShell:

~~~powershell
wsl --status
wsl --list --verbose
~~~

Confirm the required distro is on Version 2. If WSL needs updating:

~~~powershell
wsl --update
~~~

If a distro is still on Version 1 and needs converting to Version 2:

~~~powershell
wsl --set-version Ubuntu 2
~~~

### 11.2. Verify Docker Desktop and the Engine

Open Docker Desktop, wait for the engine to become ready, then run:

~~~bash
docker version
docker info
docker run --rm hello-world
~~~

If **docker version** shows only Client information or reports a Server connection error, verify that Docker Desktop is started and using the right backend. If multiple Docker contexts exist, inspect the active context:

~~~bash
docker context ls
~~~

### 11.3. Verify Distro Integration

If the **docker** command is missing in the Ubuntu terminal or cannot reach the engine:

1. Check that Docker Desktop is running.
2. Open Settings, go to Resources, then WSL Integration.
3. Confirm integration is enabled for the distro in use.
4. Close the distro terminal and reopen it.
5. Run **docker version** again.

Do not rush to install another daemon inside the distro when the cause may simply be that WSL Integration is disabled.

### 11.4. Restart the WSL Backend

If Docker Desktop or a distro hangs, save your work and run from PowerShell:

~~~powershell
wsl --shutdown
~~~

Reopen Docker Desktop, wait for the engine to become ready, and reopen the distro. If the issue persists, record the error message along with Windows, WSL, and Docker Desktop versions to check against the corresponding support documentation.

### 11.5. Addressing Slow Builds or Bind Mounts

If builds or tests are slow when the project resides on a Windows drive, try placing a working copy in the distro's Linux filesystem, such as **~/projects**, and rerun the build command. Also check build context size, **.dockerignore**, the number of mounted files, and editor file-sync processes.

### 11.6. Resolving Port Publishing Errors

If a container cannot publish a port, check whether another application is occupying the host port:

~~~powershell
netstat -ano | findstr :8080
~~~

You can choose another host port, such as **-p 8081:80**, and visit **http://localhost:8081**. If the service is still unreachable, verify that the container is running, the application is listening on the expected port inside the container, and the firewall permits the connection.

## 12. Development Environment Setup Checklist

Before starting a container project on Windows, you can verify the following items:

- [ ] Hardware virtualization requirements are enabled and WSL 2 is working.
- [ ] Target distros are running on WSL Version 2.
- [ ] Docker Desktop is installed with the WSL 2 backend selected for Linux containers.
- [ ] WSL Integration is enabled for the development distro.
- [ ] **docker version** displays both Client and Server.
- [ ] **docker run --rm hello-world** runs successfully.
- [ ] Source code is placed on a filesystem suited for build tools and bind mounts.
- [ ] Data that must persist is stored in named volumes or external storage services.
- [ ] Published ports, CPU, memory, and disk space match workload needs.
- [ ] Secrets and filesystem mount permissions are carefully managed.

## 13. Conclusion on the Role of WSL 2

WSL 2 provides a Linux kernel inside a lightweight virtual machine managed by Windows. Docker Desktop uses this backend to run Docker Engine and Linux containers; WSL Integration allows users' Linux distributions to access the engine. As a result, developers can use both Windows and Linux tools in the same workflow while running applications in an environment close to Linux deployment targets.

When designing your workspace, clearly separate the responsibilities of each layer: Windows provides the host, WSL 2 provides the Linux kernel, Docker Desktop manages the backend and connections, Docker Engine manages containers, and the WSL distro is where you work with your shell and source code. This layered understanding helps you choose where to store source code and data, trace network paths, set resource limits, and troubleshoot systematically.
