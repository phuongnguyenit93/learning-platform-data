# Preparing OS, Virtualization, and Resource Prerequisites

## 1. Preparing the Right Environment Before Installing Docker

Docker packages an application together with its required components into an **image**, and then runs that image as a **container**. However, the ability to create and run containers depends on the operating system, kernel, CPU architecture, virtualization mechanism (if any), machine resources, and network connectivity to the registry. Preparing these prerequisites helps avoid situations where Docker installs successfully, yet containers fail to start, builds run too slowly, or images cannot be pulled.

In the **Installation and Connectivity** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, this lesson focuses on the decisions and checks made **before installation**. This serves as the foundation for further study of Docker Engine, images, Dockerfile/BuildKit, Docker Compose, networking, volumes, resource control, supply chain security, and deployment troubleshooting.

After completing this lesson, learners will be able to:

- Choose the appropriate way to run Docker for Linux, Windows, macOS, virtual machines, and CI/CD servers.
- Distinguish between a container's Linux kernel requirement and the virtualization requirement for running a Linux VM.
- Check CPU architecture, OS version, RAM, CPU, disk, filesystem, and network.
- Build a pre-installation checklist for Docker Engine or Docker Desktop and analyze root causes when a condition is not met.
- Propose appropriate resource allocations for an individual lab exercise or a multi-service environment.

> **Scope:** This lesson covers prerequisite checks and environment selection. Specific installation commands, supported operating system versions, and licensing policies may change over time; before performing an actual installation, consult Docker's official documentation for the **product, operating system version, and CPU architecture** in use.

## 2. Choosing the Docker Execution Model Before Checking Configuration

There is no single identical installation method for all platforms. Determine upfront **which machine runs the daemon** and **which machine runs the Docker CLI**.

| Environment | Common model | Kernel running Linux containers | Key preparation focus |
| --- | --- | --- | --- |
| Linux server or laptop | Install **Docker Engine** directly | Linux kernel of the host | Supported distro/version, CPU architecture, kernel, cgroups, storage, system permissions |
| Eligible Windows 10/11 | **Docker Desktop** with WSL 2 backend or supported virtualization | Linux kernel inside the WSL 2/VM environment | Supported Windows/WSL, virtualization, RAM/disk for the Linux environment |
| macOS on Intel or Apple silicon | **Docker Desktop** or an appropriate VM/container solution | Linux kernel inside a tool-managed VM | Supported macOS, Intel/ARM64 architecture, RAM/disk for the VM |
| Linux guest running in a VM | Install **Docker Engine** inside the guest | Linux kernel of the guest | Guest admin privileges, kernel/cgroups, virtual disk capacity, guest network |
| CI machine or dev machine controlling a remote host | CLI/Compose/SDK connecting to Docker Engine on another host | Kernel of the target Docker host | SSH/TLS connectivity, authorized account, version/API, security policy |
| Windows running **Windows containers** | Tools and runtime supporting Windows containers | Windows kernel compatible with the image | Windows host/image version, isolation mode, Windows container features |

**Key takeaway:** Linux containers rely on **Linux kernel** mechanisms such as namespaces, cgroups, and filesystems. On Linux, Docker Engine typically runs directly without creating a VM. On Windows/macOS, running Linux containers requires a Linux environment provided by WSL 2 or a virtual machine technology. Docker Desktop orchestrates most of this and provides the CLI, daemon, and management UI.

```mermaid
flowchart TB
    subgraph LinuxHost["Linux host"]
        LCLI["Docker CLI"] --> LEngine["Docker Engine"]
        LEngine --> LKernel["Linux kernel"]
        LKernel --> LC["Linux containers"]
    end
    subgraph DesktopHost["Windows / macOS host"]
        DCLI["Docker CLI / Desktop"] --> VM["WSL 2 or Linux VM"]
        VM --> DEngine["Docker Engine"]
        DEngine --> DKernel["Linux kernel in Linux environment"]
        DKernel --> DC["Linux containers"]
    end
```

For **Windows containers**, the model uses the Windows kernel and its own image/host compatibility rules; Linux images and Windows images cannot be treated as interchangeable options running on the same kernel. Windows containers support also depends on the Windows edition, Docker product, and organizational configuration.

### 2.1. A Practical Model Selection Scenario

Suppose you use Windows to write a Java application and need to test a Dockerfile and Compose setup for a service that runs on Linux in production. The generally suitable choice is Docker Desktop with a supported WSL 2 backend. You can develop using Windows tools while images and containers run inside the Linux environment.

If you use an Ubuntu/Debian/RHEL-family server to deploy Linux applications, the common approach is to install Docker Engine directly on that host. Docker Desktop is not a general requirement for Linux servers, and a desktop GUI does not replace preparing permissions, networking, and disk storage for the daemon.

## 3. Operating System, CPU, and Kernel Prerequisites

### 3.1. CPU Architecture and Images

Identify the machine's CPU architecture before selecting an installation package or image:

- `x86_64` / `amd64`: common on Intel/AMD PCs, laptops, and many servers.
- `aarch64` / `arm64`: common on Apple silicon, ARM machines, and certain cloud instances.
- Other architectures can only be used if the **Docker product and image** genuinely support them.

On Linux or macOS:

```bash
uname -s
uname -m
```

On Windows PowerShell:

```powershell
[System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture
Get-CimInstance Win32_Processor | Select-Object Name, AddressWidth
```

Host architecture and image architecture are related, though not strictly identical. Docker supports multi-platform images (manifest list/image index), allowing the client to select the variant suited to the host. An image that only has `linux/amd64` may not run natively on a `linux/arm64` host. Some environments can use architecture emulation or multi-platform builds, but that incurs performance overhead and is no substitute for verifying platform compatibility.

For example, when running a Java image on Apple silicon, prefer an image that provides a `linux/arm64` variant if the service and its dependencies support it. Do not assume every image from a registry includes an ARM64 build.

### 3.2. Linux: Distribution and Kernel Capabilities

To install Docker Engine directly, first verify:

1. **Distribution and version**: choose installation packages from the list of distros/releases supported by Docker, rather than mixing repositories from another distribution.
2. **Linux kernel**: supports the container mechanisms used by Docker/runtime, especially namespaces and cgroups.
3. **Filesystem/storage driver**: the location holding daemon data must match the chosen driver and Docker configuration.
4. **Init service/admin privileges**: ability to install packages, create sockets, run the Docker service, and configure groups/permissions.
5. **System policies**: SELinux/AppArmor, firewall, endpoint security, proxy, or organization-managed server restrictions.

Basic inspection commands:

```bash
cat /etc/os-release
uname -r
uname -m

# Check the cgroup mount; many modern Linux systems use cgroup v2.
stat -fc %T /sys/fs/cgroup

# Check whether the kernel registers the relevant filesystems.
grep -E '(^nodev[[:space:]]+)?(overlay|cgroup|cgroup2)$' /proc/filesystems
```

A `cgroup2fs` result from `stat` typically indicates that the cgroup path is using cgroup v2; it **does not by itself confirm that Docker is installed properly**. Having `overlay` in `/proc/filesystems` also does not guarantee that Docker's data directory resides on a valid backing filesystem for the chosen storage driver. After installation, verify the actual driver with `docker info`.

Do not treat a fixed kernel version number as a sufficient condition for every system. Distribution-provided kernels may backport features, and official requirements depend on each Docker Engine version.

### 3.3. Windows: OS Version, WSL 2, and Container Mode

For Docker Desktop on Windows running Linux containers, verify that Windows is a supported version/edition, that the system has WSL 2 or a backend supported by Docker Desktop, and that the required virtualization features are enabled. Some enterprise environments have management policies, VDI setups, or security mechanisms that affect the ability to enable these features.

Check in PowerShell:

```powershell
# Windows version and OS architecture.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, OSArchitecture

# WSL status; the command may report that WSL is not installed yet.
wsl --status

# WSL CLI / WSL package version if the environment supports this command.
wsl --version

# Installed distributions and the WSL version of each distribution.
wsl --list --verbose
```

If WSL is not present yet, do not conclude that the machine cannot run Docker; review the OS prerequisites, enabling the appropriate components, and admin privileges before deciding how to install. If `wsl --list --verbose` shows a distro at VERSION 1, distinguish that from the WSL 2 backend requirement. Docker Desktop can manage its own internal Linux environment; not seeing a user distro in the list does not mean Docker Engine is broken.

For **Windows containers**, you must also verify compatibility between the Windows host, the image, and the isolation mode (process/Hyper-V), rather than looking only at WSL 2 status. The two models serve different needs.

### 3.4. macOS: OS Version and Apple Silicon

Docker Desktop on macOS uses a virtualized Linux environment to run Linux containers. Check the following factors:

- macOS falls within the supported version range of the product being installed.
- Select the Docker Desktop installer matching **Intel** or **Apple silicon**.
- RAM, disk space, and security/MDM policies permit running a virtualized environment.
- Images, binaries, and build tools have variants compatible with `amd64` or `arm64`.

Commands to read system information:

```bash
sw_vers
uname -m
sysctl -n hw.ncpu
sysctl -n hw.memsize
df -h /
```

`hw.memsize` is the RAM capacity in bytes. This figure is physical RAM, not the amount of RAM actually available to allocate to Docker Desktop when other applications are open.

## 4. Checking Virtualization Capabilities: When Is It Actually Needed?

**Containerization** and **hardware virtualization** address two different needs.

- Linux containers share the Linux host/guest kernel to run isolated processes. Running Docker Engine directly on a Linux host does not require enabling Intel VT-x/AMD-V just to run Linux containers.
- A Linux VM requires a hypervisor, virtual resources, and appropriate host virtualization capabilities. On Windows/macOS, Docker Desktop uses such a Linux environment layer.
- If Docker Engine is installed **inside a Linux VM**, it uses the guest's kernel. **Nested virtualization is usually not needed** to run Docker containers inside a guest; nested virtualization only becomes relevant if you also want to launch a hypervisor or another VM inside that guest.

### 4.1. BIOS/UEFI and Hypervisor on Windows

On Windows, indicators to check include CPU virtualization support, firmware virtualization enabled status, and OS components related to WSL 2/Hyper-V. Inspection commands:

```powershell
# Selected CPU and firmware properties exposed by Windows.
Get-CimInstance Win32_Processor |
  Select-Object Name, VMMonitorModeExtensions, VirtualizationFirmwareEnabled

# Systeminfo can show Hyper-V requirement details,
# or report that a hypervisor has been detected running.
systeminfo
```

Output from `systeminfo` and CIM must be read in context; when a hypervisor is already running, some properties do not display the same way as when it is off. If firmware virtualization is disabled, enabling it typically requires changing settings in BIOS/UEFI or following the organization's device management procedure. A virtual machine or VDI may not allow changing firmware directly.

### 4.2. On macOS and Linux VMs

On Apple silicon, virtualization mechanisms do not rely on Intel VT-x/AMD-V flag names. Do not use Intel/AMD `vmx`/`svm` CPU flag checks to conclude that an ARM Mac does not support Docker Desktop.

On Linux x86, `lscpu` or the `vmx`/`svm` flags in `/proc/cpuinfo` can help evaluate VM hosting capability, though they are not required checks for directly installed Docker Engine:

```bash
lscpu

# CPU virtualization flags are a reference signal on x86,
# not a sufficient condition for every hypervisor.
grep -m 1 -E 'vmx|svm' /proc/cpuinfo
```

If Docker runs on a cloud VM, prioritize checking the **guest's** kernel support, cgroups, filesystem, and resource limits. Only request the provider to enable nested virtualization if the design actually requires creating VMs inside a VM.

## 5. Estimating CPU, RAM, and Storage Capacity

Docker containers are generally lighter than VMs with separate guest OSes, yet they do not consume zero resources. A Java application needs heap and native memory; a database needs page cache and data storage; BuildKit can run multiple stages concurrently; and Docker Desktop also uses resources for its Linux environment.

### 5.1. Reference Baselines for Learning and Development

The table below provides **resource budgeting examples**, not official installation requirements or guarantees for every workload:

| Purpose | Available CPU for Docker | Budgeted RAM for Docker/workloads | Recommended free disk space | Notes |
| --- | --- | --- | --- | --- |
| Small Linux lab: CLI, one web container | Around 2 vCPU | Around 2–4 GiB | Around 10–20 GiB | Suitable for simple tests; RAM/disk grow with images |
| Dev machine running Compose: API, DB, Redis | Around 4 vCPU | Around 6–8 GiB or more | Around 30–50 GiB | Leave headroom for IDE, browser, and OS; Java/DB apps may need more |
| Build/CI machine using BuildKit, multiple images | From 4 vCPU depending on concurrency | From 8 GiB depending on builds | Budget tens of GiB for layers/cache | Depends on parallel builds, Dockerfile, and artifact sizes |

On Windows/macOS, Docker Desktop has its own **official system requirements**, which may be higher than the reference figures for Linux workloads. Do not use this table as a substitute for the official Docker Desktop installation requirements page for your actual OS and version.

A closer estimation formula for a machine:

```text
RAM to budget
  = RAM of concurrently running containers
  + RAM of build tasks
  + Docker Engine / VM overhead (if any)
  + headroom for the OS and other applications

Disk to budget
  = image layers + build cache + writable layers
  + volumes / persistent data + container logs
  + growth margin and headroom
```

For example, a Java API expected to use around 1.5 GiB RAM, PostgreSQL around 1 GiB, and Redis around 0.25 GiB—not counting the OS, caches, build tools, or overhead. A machine with 4 GiB total RAM can easily run into memory contention if an IDE and browser are open at the same time. A container's `--memory` limit does not create additional physical RAM.

### 5.2. Checking on Linux

```bash
# Logical CPUs visible to the operating system.
getconf _NPROCESSORS_ONLN

# Available and used RAM/swap.
free -h

# Space and inodes on the filesystem containing /var.
df -h /var
df -i /var

# View partitions and filesystem types.
lsblk -f
```

Rootful Docker Engine data is commonly stored under `/var/lib/docker` by default, though the actual location may differ due to `data-root` or Docker Desktop/Rootless mode. Before installing Docker, do not assume `/var/lib/docker` already exists. If an organization uses a dedicated partition for Docker data, check space and inodes on that partition.

**Two ways a disk becomes full:** the `no space left on device` error can occur when running out of storage bytes or running out of **inodes**. Therefore, looking at `df -h` alone is not enough; `df -i` is also useful, especially with millions of small files in build caches or application data.

### 5.3. Checking on Windows

```powershell
# Total physical memory of the host (bytes).
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory

# Number of cores/logical processors on the CPU.
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors

# Drives and free space.
Get-PSDrive -PSProvider FileSystem |
  Select-Object Name, Used, Free
```

With the WSL 2 backend, Docker images, volumes, and caches may reside inside the virtual disk of the Linux environment. The free space on the Windows drive holding that virtual disk remains the physical limit, even if inside the Linux guest you see a different filesystem or limit. Docker Desktop and WSL have version-dependent resource tuning mechanisms; check the appropriate Resources screen/settings when allocating CPU, RAM, swap, and disk.

### 5.4. Checking on macOS

```bash
sysctl -n hw.ncpu       # Logical CPU count
sysctl -n hw.memsize    # Physical RAM, bytes
df -h /                 # Root filesystem capacity
```

In a Desktop environment, the RAM, CPU, and disk available to containers are also bounded by the Linux VM. If the host has 16 GiB RAM but the VM is configured with very little RAM, containers can still run out of memory; conversely, allocating too much starves macOS and the IDE of RAM.

### 5.5. Avoiding Confusion Between Host and Container Resources

After Docker is installed, CPU and RAM limits can be applied to containers. For example, `docker run --memory 1g --cpus 1 ...` sets an execution limit for a single container; it does not specify Docker Engine's minimum requirements and does not increase host capacity. For a multi-service system, account for total limits, actual usage, and potential OOM (out-of-memory) conditions.

## 6. Filesystems, Volumes, and I/O Performance

Docker storage is typically structured around three key parts:

- **Image/layers**: read-only layers used to construct the initial filesystem of a container.
- **Writable layer**: the container's writable layer; usually lost when the container is removed unless data is stored in a volume or bind mount.
- **Volume/bind mount**: holds data that must persist or be shared with the host, such as PostgreSQL data or source code during development.

Docker Engine uses a **storage driver** appropriate for the platform (such as `overlay2` on many Linux configurations). Each driver has requirements for the backing filesystem and kernel configuration. Before putting the Engine into long-term use, verify the actual filesystem type and storage configuration against the documentation for the chosen Engine version.

Practical notes:

1. **Reserve disk space for images and BuildKit cache.** Multi-step Dockerfiles, multi-platform builds, or large artifacts can consume disk faster than expected.
2. **Place database volumes on suitable storage.** I/O and data durability matter more than raw free capacity alone.
3. **Consider source code placement when using Docker Desktop.** Bind mounts across the Windows/macOS ↔ Linux VM boundary can exhibit different performance and file permission behavior than files inside the Linux filesystem.
4. **Do not assume deleting caches or volumes is always safe.** Clearing caches can slow down subsequent builds; deleting volumes can cause unrecoverable data loss without backups.
5. **Check quotas and log locations.** Container and build logs can take up substantial disk space if a management policy is missing.

For example, on Windows using WSL 2, placing a project with tens of thousands of small files inside the distro's Linux filesystem generally gives better I/O characteristics than bind mounting across a Windows drive, though you should test in your real environment and consider how the IDE accesses source files. This is a decision about **data placement**, not a change to the Docker Engine API architecture.

## 7. Networking: Prerequisites for Pulling Images and Connecting Services

Before installing or running the first example, distinguish two network directions:

- **Outbound**: the Docker host needs access to package repositories, registries, registry mirrors, proxies, or internal image management systems. Without properly configured outbound access, `docker pull` and `docker build` may fail.
- **Inbound / port publishing**: users or other services need to reach containers via published ports, firewalls, and corresponding routing.

For a basic environment, verify:

| Check | Purpose | Signs needing attention |
| --- | --- | --- |
| DNS resolves registry | Domain name translates to IP address | `lookup ... no such host`, DNS timeout |
| HTTPS/TLS to registry | Communication over port 443, certificate verification | Timeout, proxy failure, untrusted certificate |
| Corporate proxy/VPN | Docker Engine/Desktop has outbound Internet access per policy | CLI can reach Internet, but daemon cannot pull images |
| Private registry access | Appropriate account/token; trusted CA certificate | `unauthorized`, `denied`, x509 |
| Inbound/outbound firewall | Allow only required flows; do not open all ports | Cannot pull images or cannot reach published app |
| Internal DNS after container starts | Containers resolve service names and hosts properly | App container cannot connect to DB/service |

### 7.1. Testing Connectivity to a Public Registry

On Linux/macOS with `curl`:

```bash
# DNS configured on the machine must resolve the domain name.
nslookup registry-1.docker.io

# Check the HTTPS path to the Docker Hub registry.
curl -I https://registry-1.docker.io/v2/
```

An HTTP **401 Unauthorized** response from the `/v2/` endpoint when unauthenticated can be a **normal result**: the registry received the request and requested authentication. It does not mean the network is down. Conversely, DNS errors, timeouts, connection refused, or certificate validation failures indicate which layer needs investigation.

On Windows PowerShell:

```powershell
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
```

Connectivity results from the **host** are only an initial check. The Docker daemon or Linux VM may have a different proxy, DNS, or certificate trust store; verify again from Docker Engine once installed.

### 7.2. Proxies and Internal CAs

In corporate networks, HTTP(S) proxies and internal CA certificates may be mandatory. Identify **which component sends the request**:

- Browser or shell on the host.
- Docker daemon pulling images.
- Build steps inside BuildKit.
- Application running inside a container.

These components do not necessarily inherit the same environment variables or trust stores. If a proxy blocks connections, configure Docker Engine/Desktop, BuildKit, and containers according to official documentation and organizational policy, scoped only to what is needed. Do not disable TLS verification or configure `insecure` registries as a default workaround for CA errors.

### 7.3. Network Ports and External Access

When running `docker run -p 8080:80 ...` later, port 8080 on the host/endpoint can be published according to Docker's configuration. Reachability from other machines still depends on host firewalls, networking, NAT, and Docker Desktop/VM settings. Check beforehand whether the port to be used is already occupied by another application.

On Linux:

```bash
# Check only whether a process is listening on port 8080.
ss -ltn '( sport = :8080 )'
```

On PowerShell:

```powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue
```

Do not expose the Docker Engine API directly to the Internet to solve application access issues. A published web app port and the Docker daemon administrative endpoint are two completely different access surfaces.

## 8. Permissions, Security Policies, and Organizational Prerequisites

The Docker daemon has privileges to manage containers, images, networks, and volumes and can heavily impact the host operating system. Security preparation must therefore happen **before** granting accounts or enabling endpoints.

- **Installation privileges:** Installing Docker Engine or enabling WSL/Hyper-V components typically requires administrator privileges. On corporate machines, verify IT policies, EDR/antivirus rules, and conditions for installing Docker Desktop.
- **Docker socket permissions:** On rootful Linux, accessing `/var/run/docker.sock` or adding a user to the `docker` group generally carries risk equivalent to host administrator privileges. Grant access by policy rather than to all users.
- **Rootless mode:** Docker Engine can be deployed in rootless mode under suitable conditions; also check user namespaces, cgroups, runtime support, and functional/network/storage limitations before choosing it.
- **Docker Desktop in organizations:** Verify the licensing terms applicable to the organization's size and usage model, along with update and support policies for the planned version.
- **Image sources:** Plan to use images from trusted registries, appropriate tags/digests, authentication mechanisms, and vulnerability scanning processes. Do not skip image provenance just to install quickly.
- **Remote connections:** If CLI/CI controls the daemon over the network, prepare SSH or TLS, firewalls, authorization, and credential security mechanisms. Do not leave an unauthenticated/unencrypted TCP API open on the network.
- **Data and backups:** Plan volumes, backups, and log retention before putting containers with real data into operation.

The goal of these prerequisites is to ensure the environment is both capable of running Docker **and** maintains a security posture commensurate with the daemon's privileges.

## 9. Platform-Specific Preflight Procedures

The following commands are for **inspection**, not installation or modifying configuration. You need an appropriate terminal and permission to read system information. If a command is unavailable, record that limitation in the preflight report.

### 9.1. Preflight for Docker Engine on Linux

```bash
# 1. Identify OS/kernel/CPU.
cat /etc/os-release
uname -r
uname -m

# 2. Compute resources and RAM.
getconf _NPROCESSORS_ONLN
free -h

# 3. Disk and inodes for the planned data location.
df -h /var
df -i /var
lsblk -f

# 4. Cgroups and kernel features.
stat -fc %T /sys/fs/cgroup
grep -E '(overlay|cgroup)' /proc/filesystems

# 5. DNS and TLS networking to registry.
nslookup registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Record in your form: distro and version; CPU architecture; kernel; cgroup type; filesystem and free space; CPU/RAM counts; DNS/TLS status; proxy characteristics; and administrative privilege status. Then cross-check against Docker Engine requirements for that distro/version.

### 9.2. Preflight for Docker Desktop on Windows

```powershell
# 1. OS, architecture, CPU, and RAM.
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, OSArchitecture
Get-CimInstance Win32_Processor |
  Select-Object Name, NumberOfCores, NumberOfLogicalProcessors, VirtualizationFirmwareEnabled
Get-CimInstance Win32_ComputerSystem |
  Select-Object TotalPhysicalMemory

# 2. WSL and distros.
wsl --status
wsl --version
wsl --list --verbose

# 3. Disk, DNS, and HTTPS.
Get-PSDrive -PSProvider FileSystem |
  Select-Object Name, Used, Free
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
```

Interpret results alongside current Docker Desktop requirements: Windows release/edition, WSL 2 version, virtualization/hypervisor, RAM/disk, installation permissions, and corporate policies. Do not infer from an error on `wsl --version` alone that the CPU does not support virtualization; on some older WSL/Windows versions this command does not display the same output.

### 9.3. Preflight for Docker Desktop on macOS

```bash
# 1. macOS version and CPU architecture.
sw_vers
uname -m

# 2. CPU/RAM/disk.
sysctl -n hw.ncpu
sysctl -n hw.memsize
df -h /

# 3. DNS and HTTPS path.
nslookup registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Then verify the Docker Desktop build for Intel/Apple silicon, supported macOS version, resources available for the Linux VM, and organizational software/permission policies.

### 9.4. Post-Installation Verification

Preflight only confirms that the environment **can satisfy** the requirements. Actual verification checks can only be performed after installing Docker:

```bash
docker version
docker info
docker context ls
docker run --rm hello-world
```

- `docker version`: are both **Client** and **Server** shown?
- `docker info`: is the Engine using the expected storage driver, cgroups, architecture, and resources?
- `docker context ls`: is the CLI pointing to the daemon you intend to inspect?
- `docker run --rm hello-world`: can the client ask the daemon to fetch an image and run a test container? This step requires an accessible registry or the image already cached locally.

A failed `docker run hello-world` does not prove the OS is the cause. The client-server connection may be working fine while the daemon lacks permission to pull images, DNS fails, the network is blocked, or the image/platform is incompatible.

## 10. Pre-Installation Scenarios and Decision Making

| Situation | What to verify | Reasonable course of action |
| --- | --- | --- |
| Windows reports WSL 2 is not working | Windows release, WSL components, firmware virtualization, machine policy | Check official support; enable/update permitted components or choose another Docker host |
| Cloud Linux VM lacks `vmx`/`svm` flags | Guest kernel, cgroups, filesystem, and workload requirements | Do not request nested virtualization by default just to run Linux containers |
| ARM64 machine needs an AMD64-only image | Image platform list, native binaries, emulation capability | Find a multi-platform/ARM64 image or build for the right platform; emulate only if limits are acceptable |
| 8 GiB total RAM running multiple apps and DB | OS RAM, IDE, Docker VM, per-service usage, swap | Re-estimate workload, limit concurrency, or increase resources |
| Disk shows free space but pull/build fails | Docker storage area capacity, inodes, quotas, build cache, logs | Identify where Docker actually stores data; plan expansion or data management |
| Browser reaches Internet but Docker cannot pull images | Daemon or Linux VM proxy/CA/DNS, registry policy | Check the exact component making the connection and its trust store |
| App publishes port but other machines cannot reach it | Bind address, host firewall, NAT/VM routing, corporate network | Verify each layer after container starts; open only needed service ports |
| User cannot run Docker commands on Linux | Socket permissions, running daemon, Docker context | Determine whether it is a permission or connection error; grant permissions per policy, consider rootless where suitable |

### Example: Choosing an Environment for a Three-Service Compose Lab

A team wants to run a Java API, PostgreSQL, and Redis with Docker Compose on a laptop. They need to:

1. Choose the host: Linux running Engine directly, or Windows/macOS running Desktop with a Linux backend.
2. Check that the API/DB/Redis images all support the CPU architecture in use.
3. Estimate working RAM for Java, PostgreSQL, Redis, the IDE, and VM overhead; avoid blindly adopting minimum specs.
4. Budget disk space for images, PostgreSQL data, build cache, and logs.
5. Ensure the network can pull initial images and that the API port to publish is unoccupied.
6. Verify Docker permissions and volume placement so database data is not lost when containers are recreated.

If all checks pass, installation and running Compose have a clear verification path. If RAM is insufficient or the registry is unreachable, the team knows upfront that it is a **capacity** or **connectivity** issue, not a Dockerfile syntax bug.

## 11. Pre-Installation Handoff Checklist

This table can be used for personal labs, developer machines, and staging/test servers:

| Group | Question to confirm | Recorded status |
| --- | --- | --- |
| Model | Installing Engine directly, Desktop, or using a remote Docker host? | Pass / Fail / N/A |
| OS | Is the Linux/Windows/macOS version supported by the planned tool? | Pass / Fail / N/A |
| CPU/platform | `amd64`, `arm64`, or another architecture? Are required images compatible? | Pass / Fail / N/A |
| Kernel/WSL/VM | Suitable Linux kernel/cgroups; or WSL/VM/firmware virtualization ready? | Pass / Fail / N/A |
| RAM/CPU | Enough resources for Engine/VM and workloads simultaneously? | Pass / Fail / N/A |
| Disk/filesystem | Sufficient space, inodes, and appropriate data/volume location? | Pass / Fail / N/A |
| Network | DNS, HTTPS, registry, proxy/CA, and firewall checked? | Pass / Fail / N/A |
| Permissions/security | Permissions to install and operate? Socket, accounts, and image sources controlled? | Pass / Fail / N/A |
| Acceptance | Plan in place to test `docker version`, `docker info`, and a test container? | Pass / Fail / N/A |

Only mark **Pass** when backed by concrete inspection data or configuration confirmation. For checks dependent on IT policy (such as permission to enable WSL/virtualization or Docker Desktop licensing), record the confirming person or team. "N/A" can be reasonable, such as firmware VT-x checks when running Docker Engine directly on bare-metal Linux.

## 12. Hands-On Exercise and Self-Check Questions

**Exercise:** Choose a machine you are authorized to inspect. Do not install Docker yet. Run the preflight command group for its operating system from Section 9 and produce a brief report covering: (1) planned Docker model; (2) OS/kernel/architecture; (3) virtualization or WSL status if applicable; (4) CPU/RAM/disk/inodes; (5) DNS/HTTPS to the registry; (6) two risks to address before deploying an API and a database.

**Self-check questions:**

1. Why does Docker Engine running directly on Linux usually not require enabling VT-x/AMD-V just to run Linux containers?
2. Why does Docker Desktop on Windows/macOS need a Linux environment to run Linux images?
3. At which steps must you distinguish between `amd64` and `arm64` when installing and pulling images?
4. Why can a machine with plenty of total RAM still encounter OOM when using Docker Desktop or running multiple containers?
5. How do `df -h` and `df -i` provide two different pieces of information?
6. Why can an HTTP `401` response from the `/v2/` registry endpoint be a sign that the network path works?
7. When Docker CLI connects to the daemon but pulling an image fails, which components should be checked next?
8. Should you enable an unauthenticated Docker TCP API for a "quick connectivity check"? Why or why not?

**Key takeaways:** Choose the right host/daemon model, confirm OS–kernel–CPU–image compatibility, check virtualization when the model requires a VM, allocate resources with headroom, and verify network/registry paths. These steps establish a clear operational foundation for installing Docker, building images, and running Compose afterward.
