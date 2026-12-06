# Checking Operating System, CPU Architecture, and Container Capability

In the **Preparing the Environment and Working with the Container Engine** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtime, namespaces, and cgroups; while practicing building, distributing, and running images, as well as managing networking, storage, resources, security, and deployment lifecycles. Before installing or using a container engine, you need to determine the operating system, CPU architecture, and capabilities provided by the execution environment.

This check answers three questions: which kernel the machine is running; whether the image to be run is compatible with the CPU architecture; and whether the operating system provides a suitable environment for the container runtime to create filesystems, networks, namespaces, and resource limits. A machine may be able to run one type of container while not directly running another. For example, macOS can run Linux containers through a Linux virtual machine, and Windows can run Linux containers via WSL 2 or a Linux virtual machine; Windows containers, on the other hand, require a compatible Windows kernel.

## 1. Distinguishing Operating System, Kernel, and Container Environment

The operating system provides interfaces and services for users, applications, and hardware. The kernel is the core component that manages processes, memory, devices, filesystems, networking, and system calls. The container runtime relies on the kernel to create an execution environment with controlled visibility scope and resource usage permissions.

For Linux containers, processes inside the container use the Linux kernel of the host environment or of the Linux virtual machine providing that environment. An image may contain libraries and user-space programs from another Linux distribution, but it does not carry its own kernel. Therefore, the distribution name inside an image does not determine the kernel executing the container.

For example, an Alpine Linux–based image can run on an Ubuntu host if the CPU architecture and kernel interfaces are compatible. Processes inside use libraries and the filesystem from the image, while the kernel remains the host's Linux kernel. Similarly, when Docker Desktop runs Linux containers on macOS, the containers use the Linux kernel of the underlying virtual machine, not the macOS XNU kernel.

| Component | What needs to be identified? | Why does it matter? |
| --- | --- | --- |
| Host operating system | Linux, Windows, or macOS; version and distribution | Determines the kernel environment and the types of containers that can run |
| Kernel | Kernel family, version, configuration, and enabled features | Determines the ability to provide namespaces, cgroups, filesystems, and networking |
| CPU architecture | x86-64/AMD64, ARM64/AArch64, or another architecture | Images and binaries must have a compatible architecture or an appropriate emulation layer |
| Container engine/runtime | Docker Engine, containerd, Podman, and the configured runtime | Determines how containers are created, managed, and launched |
| Virtualization layer | None required, or WSL 2/Hyper-V/Linux VM | Required when the host OS does not directly provide a compatible kernel |

## 2. Checking the Operating System and Kernel

On Linux, start by reading the operating system and kernel information:

```bash
# Kernel family, kernel release, and machine architecture
uname -srm

# Linux distribution information
cat /etc/os-release

# Full kernel version
uname -r

# User-space word size
getconf LONG_BIT
```

`uname -srm` typically returns the kernel name, release, and machine architecture. For example, `Linux 6.x ... x86_64` indicates the environment is using a Linux kernel and the x86-64 architecture. `getconf LONG_BIT` typically returns `64` on a 64-bit user space. You should not rely solely on the distribution name to conclude container capability; check the actual kernel and configuration.

On Windows, you can check the operating system version and machine information using PowerShell:

```powershell
# Windows version and build
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture

# Processor architecture and some virtualization capabilities
Get-CimInstance Win32_Processor |
  Select-Object Name, AddressWidth, DataWidth, VirtualizationFirmwareEnabled, SecondLevelAddressTranslationExtensions

# WSL information if installed
wsl --status
wsl --list --verbose
```

`OsArchitecture` describes the Windows operating system architecture; `DataWidth` indicates the CPU data width. `VirtualizationFirmwareEnabled` and `SecondLevelAddressTranslationExtensions` help verify some virtualization prerequisites on the machine. Values may not be fully reported by firmware or the platform, so cross-check with UEFI/BIOS settings and the requirements of the hypervisor in use.

On macOS, use Terminal:

```bash
# macOS version and hardware architecture
sw_vers
uname -srm

# Hardware and chip information
system_profiler SPHardwareDataType
```

macOS uses the XNU kernel. Docker Engine for Linux cannot create Linux containers directly on the XNU kernel; solutions like Docker Desktop or a Linux VM environment provide a Linux kernel to run Linux containers. When inspecting containers on macOS, distinguish between information about the Mac host and information about the Linux VM running the engine.

## 3. Identifying CPU Architecture and Image Compatibility

The CPU architecture determines the instruction set that a binary can execute. Common architectures in container environments include:

| Common value | Common architecture name | Platform examples |
| --- | --- | --- |
| `x86_64` or `amd64` | x86-64 | Intel/AMD 64-bit servers and PCs |
| `aarch64` or `arm64` | ARM 64-bit | ARM64 servers, Apple Silicon, and many modern ARM devices |
| `arm/v7` | ARM 32-bit, ARMv7 version | Some embedded devices and older ARM devices |
| `ppc64le` | IBM POWER 64-bit little-endian | Some POWER servers |
| `s390x` | IBM Z 64-bit | IBM Z mainframe servers |

Displayed names may differ across the kernel, build tools, and image metadata. For example, Linux typically reports `x86_64`, whereas Docker uses the platform name `amd64`; Linux may report `aarch64`, while Docker uses `arm64`. When comparing them, normalize to the same reference system.

On Linux, check the CPU with:

```bash
uname -m
lscpu

# Brief CPU information
grep -m1 -E '^(model name|Hardware|CPU architecture)' /proc/cpuinfo
```

On Windows, the `OsArchitecture` and `Win32_Processor` fields in the previous example help identify the architecture. On macOS, `uname -m` typically returns `arm64` on Apple Silicon and `x86_64` on Intel Macs. If a terminal process runs through a compatibility layer, the architecture seen by the process may differ from the hardware architecture; check both hardware information and the execution environment when needed.

### Single-Architecture and Multi-Architecture Images

An image may contain binaries for only a single architecture, or it may be published as a manifest list / image index containing multiple variants. When a client pulls a multi-architecture image, the engine typically selects the variant matching the platform of the execution environment.

For example, a single tag can provide both `linux/amd64` and `linux/arm64`. An AMD64 host receives the AMD64 variant; an ARM64 host receives the ARM64 variant. This allows sharing the same image name across multiple environments, provided the publisher has supplied the corresponding variants.

Check the server architecture reported by Docker Engine:

```bash
docker info --format '{{.OSType}} / {{.Architecture}}'
docker version
```

Check the metadata of a downloaded image:

```bash
docker image inspect nginx:alpine \
  --format '{{.Os}}/{{.Architecture}}'
```

If you need to view the platforms provided by an image index, you can use Buildx:

```bash
docker buildx imagetools inspect nginx:alpine
```

The results should be compared against the Docker Engine server architecture. In Desktop environments, the host architecture and the VM engine architecture may differ if an emulation layer or special configuration is present.

## 4. Understanding Differences Between Host, Engine, and Image Architectures

When working via the Docker CLI, commands are sent to a Docker daemon or engine endpoint. The CLI may run on one architecture while the engine runs on another machine. Meanwhile, the image may contain a variant for a third architecture. Therefore, you should not assume the current terminal's architecture is the container execution architecture.

Example:

```text
Apple Silicon development machine (arm64)
          |
          | Docker CLI
          v
Docker Engine in Linux VM (arm64)
          |
          | Selects image platform linux/arm64
          v
ARM64 container process
```

Another example is an x86-64 development machine connecting to a remote ARM64 engine. In that case, `docker info` reflects the server architecture; the image being run must match the server, not necessarily the machine where the command is typed.

To see which engine the CLI is sending requests to, use:

```bash
docker context ls
docker context show
docker info
```

Verify the right context before concluding that the environment does not support an image. For a remote endpoint, access permissions and the remote server's architecture are what determine container execution.

## 5. Kernel Requirements for Running Linux Containers

Linux containers rely on kernel features. Key mechanisms include:

- **Namespaces:** create isolated visibility scopes for PID, network, mount, UTS, IPC, user, and cgroup namespaces.
- **Cgroups:** track and limit CPU, memory, process count, and I/O according to kernel capabilities.
- **Filesystem and mount:** provide the root filesystem, bind mounts, volumes, and image layers; overlay filesystem is commonly used as the storage driver.
- **Network:** support network namespaces, virtual Ethernet, bridges, routing, and packet filtering.
- **Security:** support mechanisms such as seccomp, Linux capabilities, user namespaces, LSMs (AppArmor/SELinux), and related policies.

On most modern Linux distributions, these core features are available in the kernel or configured by the distribution vendor. However, custom kernels, embedded environments, nested containers, or privilege-restricted systems may lack a required feature.

### Checking cgroups

Modern Linux can use cgroups v1 or v2. Check which cgroup type is mounted:

```bash
stat -fc %T /sys/fs/cgroup
cat /proc/cgroups
findmnt -R /sys/fs/cgroup
```

If `stat` returns `cgroup2fs`, the system is using the unified hierarchy of cgroups v2 at that path. If you see multiple legacy controller mounts, the system may be using cgroups v1 or hybrid mode. `cat /proc/cgroups` shows which controllers are supported by the kernel and their hierarchy status, but it does not replace checking the runtime configuration.

Modern versions of Docker and containerd support cgroups v2, but you should check the engine version, systemd, kernel, and runtime configuration in the specific distribution. Do not assume all controllers are enabled or delegated to users when running rootless.

### Checking Filesystem and Kernel Config

OverlayFS is a common choice for merging image layers. Check whether the kernel recognizes the overlay filesystem:

```bash
grep -w overlay /proc/filesystems
```

On some distributions, the kernel configuration can be read at `/boot/config-$(uname -r)` or `/proc/config.gz` if enabled. For example:

```bash
grep -E 'CONFIG_(NAMESPACES|CGROUPS|OVERLAY_FS|SECCOMP|USER_NS)=' \
  "/boot/config-$(uname -r)" 2>/dev/null
```

Not finding the configuration file does not mean the kernel definitely lacks the feature; some distributions do not install or expose this file. Consult the distribution's kernel documentation and configuration when in doubt.

### Permissions and Execution Environment

Even when the kernel supports containers, the runtime still needs appropriate permissions to set up namespaces, mounts, and cgroups. Rootful execution typically requires administrative privileges on the host. Rootless execution requires user namespace configuration and supporting components such as subordinate UIDs/GIDs, cgroup delegation, user-space networking, and suitable storage.

Running a container inside another container (Docker-in-Docker or nested containers) also depends on the permissions granted to the outer layer. Enabling `privileged` can significantly alter security boundaries; use it only when the architecture and environment policy permit it.

## 6. Distinguishing Linux Containers and Windows Containers

Containers share the kernel of their execution environment. Therefore, Linux containers require a Linux kernel; Windows containers require a compatible Windows kernel. Having an image contain the filesystem of an operating system does not automatically create that operating system's kernel.

| Host environment | Linux containers | Windows containers |
| --- | --- | --- |
| Linux | Run directly on the Linux kernel if the engine and kernel meet requirements | Do not run directly as Windows containers; require a separate Windows VM if supported by the platform |
| Windows | Run via a Linux environment such as WSL 2 or a Linux VM | Can run using a Windows container runtime with compatible images and host |
| macOS | Run via a Linux VM provided by Docker Desktop or a similar tool | Do not run directly on the macOS kernel; require a separate Windows host or supported Windows environment |

### Windows Containers: Process Isolation and Hyper-V Isolation

Windows containers can use process isolation, in which containers share the host's Windows kernel, or Hyper-V isolation, in which each container is placed in a separate virtualized kernel environment. The choice depends on the Windows version, edition, host configuration, and image compatibility requirements.

Windows container images generally have stricter host-version compatibility requirements than Linux containers. You need to match the Windows Server / Windows client version, build number, base image, and supported isolation mode. Do not pull an arbitrary Windows image and assume it will run on every Windows host.

### Linux Containers on Windows and macOS

Docker Desktop on Windows can use WSL 2 or Hyper-V depending on configuration and version. On macOS, Docker Desktop provides a Linux VM to run Docker Engine. Other tools such as Colima can also create a Linux VM environment for containers.

In these cases, Docker CLI commands are executed on the host machine, but the daemon and the kernel executing Linux containers reside inside the VM. Consequently, `uname -a` in a macOS terminal or PowerShell does not necessarily describe the kernel the containers are using. You can inspect the server with `docker info`, or check the kernel directly inside a container:

```bash
docker run --rm alpine:latest uname -a
```

This command runs `uname` inside the container. The output shows the kernel seen by the container process, which is typically the Linux kernel of the Linux host or Linux VM.

## 7. Role of Hardware Virtualization

Linux containers running directly on a Linux host do not require a hypervisor or VT-x/AMD-V enabled merely to create namespaces and cgroups. The Linux kernel already provides process-level isolation mechanisms.

Hardware virtualization becomes necessary when the platform must run a Linux virtual machine to provide a kernel for containers, such as Docker Desktop on macOS or the WSL 2 / Hyper-V backend in many Windows configurations. In those cases, the CPU and firmware must support the virtualization features required by the hypervisor.

On Linux, you can view the virtualization capabilities advertised by the CPU with:

```bash
lscpu | grep -i virtualization
```

On Windows, check `VirtualizationFirmwareEnabled` and `SecondLevelAddressTranslationExtensions` via `Win32_Processor`, or check the Hyper-V requirements section in `systeminfo`. If firmware virtualization is disabled, enable the corresponding feature in UEFI/BIOS following the manufacturer's instructions. Some nested cloud environments also require the provider to enable nested virtualization.

Having virtualization enabled does not automatically guarantee Docker Desktop or a VM can run. You must also check the hypervisor, Windows features, WSL 2, administrative privileges, resources, and machine security policies.

## 8. Checking Resources and Operating Conditions

The ability to launch containers also depends on the resources available to the engine. Before building or running workloads, check:

- **CPU:** number of cores/threads, architecture, and current load. The image must have a variant compatible with the executing CPU.
- **RAM:** physical capacity and the limit allocated to the VM or engine. Docker Desktop may be configured with a memory limit lower than the machine's physical RAM.
- **Disk:** available space for image layers, build cache, writable layers, volumes, and logs. Running out of space can cause pulls, builds, or container runs to fail.
- **Network:** ability to reach registries, DNS, proxies, routes, and ports to be published. Corporate network policies may block certain connections.
- **Permissions:** access to the daemon socket, administrative privileges, endpoint security policies, and the ability to create VMs if needed.
- **Time and synchronization:** system clock skew can cause certificate verification errors or registry authentication failures.

On Linux, you can use:

```bash
nproc
free -h
df -h
```

On Windows, use Task Manager, Resource Monitor, or PowerShell to check CPU, RAM, and volume space. With Docker Desktop, inspect the Resources section to see the CPU, memory, swap, and disk image limits allocated to the Linux VM. Metrics shown on the host machine and engine metrics may differ.

## 9. Preflight Procedure Before Running Containers

A short checklist procedure helps detect mismatches between host, engine, and image early.

### Step 1: Identify the Host

Record the operating system, version, kernel, and CPU architecture. On macOS or Windows machines running Linux containers, also identify the Linux VM/backend in use.

### Step 2: Identify the Engine Endpoint

```bash
docker context ls
docker context show
docker version
docker info
```

Verify that the Docker CLI connects to the right daemon, the server is ready, and `OSType`, `Architecture`, and kernel version reflect the expected execution environment. If using Podman or containerd directly, check the service status and corresponding information for that runtime.

### Step 3: Check the Image Platform

```bash
docker buildx imagetools inspect nginx:alpine
```

Compare the platform list with the engine architecture. If the image does not have a compatible variant, choose another image, build the image for the required architecture, or consider emulation if the platform supports it.

### Step 4: Run a Test Container

```bash
docker run --rm hello-world
```

This command confirms that the engine can pull a test image and launch a simple container. It does not fully test all networking, volume, GPU, cgroups, or security policy features required by a real application.

You can further inspect kernel details inside a container:

```bash
docker run --rm alpine:latest sh -c 'uname -srm; cat /etc/os-release'
```

Compare the kernel information inside the container with the engine server and the host operating system information. In VM-based environments, the kernel output usually belongs to the Linux VM.

### Step 5: Verify Workload Requirements

Test volume mounts, network access, port publishing, CPU/RAM limits, and security mechanisms that the application will use. A `hello-world` container running successfully only proves the basic execution path works; real workloads may require additional kernel features or specific permissions.

## 10. Cross-Architecture Images and CPU Emulation

If an image does not provide a variant for the engine's architecture, the runtime may refuse to run it with a platform incompatibility error. In some environments, user-mode emulation such as QEMU via `binfmt_misc` can be used to run binaries of another architecture.

For example, an ARM64 host can try running a `linux/amd64` image if the engine and environment are configured to support emulation:

```bash
docker run --rm --platform linux/amd64 alpine:latest uname -m
```

The `--platform` flag instructs the engine to select the image variant for the specified platform. It does not install QEMU itself or guarantee that emulation is enabled. If the corresponding handler is missing, the command may fail or encounter execution errors.

Emulation is useful for development and compatibility testing, but it can be slower than native execution and is not suitable for every workload. Some programs that depend on specific kernel features, syscalls, instructions, or high performance may behave differently under emulation. For production deployments, prefer native images or thoroughly test the emulated environment.

### Building Multi-Architecture Images

Docker Buildx can build images for multiple platforms, typically by building on a builder that supports cross-compilation or QEMU. For example:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/service:1.0 \
  --push .
```

This command demonstrates building and pushing an image index containing multiple variants. The registry and builder must be properly configured; the Dockerfile and application dependencies must also support the selected architectures. For compiled applications, use the proper target toolchain/cross-compiler and avoid copying a host-built binary into every image variant.

## 11. Quick Decision Table

| Situation | Assessment | Recommended action |
| --- | --- | --- |
| 64-bit Linux host, modern kernel and engine | Usually suitable for running native Linux containers | Check kernel features, engine, permissions, and image platform |
| macOS Apple Silicon | No native Linux kernel for containers | Use a compatible Linux VM/backend; prefer `linux/arm64` images |
| Windows needing to run Linux containers | Needs a Linux environment such as WSL 2 or a Linux VM | Check backend, virtualization, and engine server architecture |
| Windows needing to run Windows containers | Needs a Windows container runtime and host-compatible image | Check Windows build, edition, base image, and isolation mode |
| ARM64 host but image only has AMD64 | Not natively compatible | Find an ARM64 image, build multi-arch, or test controlled emulation |
| Remote engine has a different architecture from client machine | Client architecture does not determine container architecture | Check `docker info` and the server endpoint's platform |
| Simple container runs but application fails | Environment may lack workload-specific features or permissions | Check mounts, networking, cgroups, capabilities, seccomp, and app logs |

## 12. Common Misconceptions

**"An Ubuntu image means the container runs an Ubuntu kernel."** The image provides user space and the filesystem. Processes use the kernel of the Linux host or Linux VM providing the execution environment.

**"A Mac has an ARM64 CPU so it can run any ARM64 image."** A compatible CPU is a necessary condition. The engine still needs a compatible kernel and runtime; the image must also have the matching OS/architecture variant.

**"Whichever machine runs the Docker CLI determines the container's architecture."** The CLI can connect to a remote daemon. The engine server's architecture determines the execution environment.

**"Running containers always requires VT-x or AMD-V enabled."** Linux containers on a Linux host use kernel mechanisms and do not need a hypervisor solely for process isolation. Hardware virtualization is needed when running a Linux VM or VM backend.

**"Running hello-world means every container will work."** The test command verifies the basic execution path. Real workloads may additionally require specific architectures, kernel features, storage, networking, permissions, or devices.

**"The `--platform` flag converts binaries to another architecture."** This flag selects an image variant. Executing binaries of a different architecture requires a matching image or a configured emulation mechanism.

## Conclusion

Before running containers, identify the operating system, kernel, and CPU architecture of the actual execution environment. Then check the engine endpoint, image platform, kernel features, permissions, and resources. Linux containers require a Linux kernel environment; Windows containers require a compatible Windows kernel; on macOS and many Windows setups, Linux containers run inside a Linux VM.

Distinguishing between host architecture, engine architecture, and image architecture helps prevent compatibility errors, choose appropriate multi-architecture images, and decide when emulation is needed. A preflight procedure—checking the host, inspecting the daemon, matching platforms, and running a test container—provides a reliable foundation for subsequent container engine setup and operation steps.
