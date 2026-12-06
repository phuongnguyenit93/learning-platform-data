# Linux Containers, Windows Containers, and OS Compatibility Requirements

An image built with Docker cannot automatically run on every machine that has the `docker` command. For example, a Linux `nginx` image normally runs on a Windows machine with Docker Desktop because Docker Desktop provides a **Linux environment** underneath. Conversely, an image built on `mcr.microsoft.com/windows/servercore` requires a compatible **Windows container environment**. With Windows containers, even two machines both running Windows may be incompatible due to differing kernel versions.

This lesson clarifies the relationship between **host OS, kernel, image, CPU architecture, and isolation mechanisms**. This is foundational knowledge for using Docker Engine, Dockerfiles, BuildKit, and Compose properly, and for diagnosing OS-related deployment failures.

## 1. What Does a Container Contain and What Does It Share?

A **container image** contains *user-space* filesystem layers: the application, libraries, tools, and required metadata. At runtime, the runtime creates processes isolated from other processes. In the standard container model, those processes **use the host's kernel**; the image does not carry an independent kernel.

Distinguish three concepts:

| Concept | Role | Key Takeaway |
| --- | --- | --- |
| **Host OS / kernel** | Provides system calls, manages processes, memory, networking, and permissions | Sets the OS compatibility boundary for containers |
| **Base image / user space** | Provides libraries and tools for the environment inside the container | `ubuntu`, `alpine`, and `servercore` do not convert the host into that OS |
| **Container runtime** | Creates and manages isolated processes atop the available kernel/environment | Does not automatically translate every system call between Linux and Windows |

For example, an Ubuntu image running on a Fedora Linux host uses the **Fedora host's kernel**, not a separate Ubuntu kernel. Running `cat /etc/os-release` inside the container reports Ubuntu, whereas `uname -r` reflects the Linux kernel version the container is using. This is completely normal.

```mermaid
flowchart TB
    subgraph L["Linux host or Linux VM environment"]
        K["Linux kernel"]
        C1["Container A: Alpine user space"]
        C2["Container B: Ubuntu user space"]
        C1 --> K
        C2 --> K
    end
    subgraph W["Windows host: process isolation"]
        WK["Windows kernel"]
        C3["Container C: Windows Server Core user space"]
        C3 --> WK
    end
    subgraph H["Windows host: Hyper-V isolation"]
        HV["Hyper-V"]
        VM["Utility VM + Windows kernel"]
        C4["Windows container"]
        C4 --> VM
        VM --> HV
    end
```

In the diagram, the two Linux containers share the same Linux kernel. Windows containers with **process isolation** share the host's Windows kernel; with **Hyper-V isolation**, the container runs inside a utility VM with its own Windows kernel. These are distinct operational models, even though users interact with all of them via `docker run`.

## 2. How Do Linux Containers Work?

### 2.1. Isolation Mechanisms on Linux

Standard Linux containers rely on Linux kernel features:

- **Namespaces:** create isolated views of process IDs, networking, mount points, hostnames, user IDs, etc., depending on configuration.
- **cgroups:** meter and limit resources such as CPU, memory, and process count.
- **Capabilities, seccomp, Linux Security Modules:** reduce privileges and restrict process behavior when properly configured.
- **Filesystem layers, bind mounts, volumes:** provide filesystems for the app and storage locations for data that must outlive the container lifecycle.

Because they share the host kernel, two Linux images can run different distributions on **one Linux host**. However, applications still depend on actual kernel capabilities. An image requiring a kernel feature or system call unsupported by the host may fail to run, even when image tag and CPU architecture match.

### 2.2. Using an Ubuntu Image Does Not Swap the Host Kernel

On a Docker Engine running Linux containers, you can test:

```bash
docker run --rm ubuntu:24.04 sh -c 'cat /etc/os-release; uname -s; uname -r'
```

The output shows the Ubuntu distribution in `/etc/os-release`, yet `uname -s` remains `Linux` and the kernel release comes from the **Linux environment running Docker Engine**. When using Docker Desktop on Windows, the kernel shown here belongs to Docker Desktop's Linux environment, **not the Windows NT kernel**.

### 2.3. Linux Containers on Windows and macOS

- **Linux host:** Docker Engine usually uses the host's Linux kernel directly.
- **Windows with Docker Desktop in Linux containers mode:** containers run inside a Linux environment provided by an appropriate virtualization mechanism, commonly WSL 2 or a supported VM backend. Docker CLI commands run in PowerShell, while the daemon and Linux processes live in the Linux environment.
- **macOS with Docker Desktop:** Linux containers run on a virtualized Linux environment because the macOS kernel is not a Linux kernel.
- **Windows Server without a supported Linux environment:** you cannot take a Linux image and run it as a Windows process container; a Linux VM/host or suitable solution is required.

**Common confusion:** being able to run `docker run alpine` in PowerShell on Windows **does not mean** the Linux container is sharing the Windows kernel. Docker CLI is the control interface; where containers execute must be checked separately.

## 3. Windows Containers and Two Isolation Modes

Windows containers target apps needing **Windows user space/APIs**, such as apps depending on Windows PowerShell, Windows services/APIs, or certain .NET Framework workloads. Not every Windows app suits containerization; software requiring interactive desktop UI or specialized kernel/driver components may not fit the Windows container model.

Microsoft provides several Windows base image families with differing API surface areas:

| Base Image | Typical Characteristics | When to Consider |
| --- | --- | --- |
| **Nano Server** | Compact, minimal Windows API surface | Apps compatible with Nano Server, modern .NET services with supported images |
| **Server Core** | More components and Windows APIs than Nano Server | Windows apps needing broader compatibility; many .NET Framework workloads |
| **Windows / Windows Server** | Broader OS component coverage but much larger image size | Use only when the app truly requires APIs or components present only in this image |

Do not choose a base image by size alone: verify whether the app uses APIs, libraries, and services provided by that image. Tags like `ltsc2022` or `ltsc2025` denote the corresponding Windows release line, which matters greatly for compatibility on the host.

### 3.1. Process Isolation

In **process isolation** mode, Windows containers share the Windows kernel with the host. Windows applies process, filesystem, registry, network, and resource isolation mechanisms. This model typically has lower runtime overhead than Hyper-V isolation, yet **host/image version compatibility is strict** because the kernel is shared.

Run the following example only on a Docker Engine configured for **Windows containers** and a Windows host supporting Windows Server 2022 images in process isolation mode:

```powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
```

If the Windows host or build does not fall within a supported combination, the container may fail to initialize. Do not attempt to fix this by adding `--privileged` or tweaking the Dockerfile arbitrarily; first check host version, base image, and isolation mode.

### 3.2. Hyper-V Isolation

In **Hyper-V isolation** mode, each Windows container runs inside an **optimized utility VM** with its own Windows kernel. This builds a stronger isolation boundary than process isolation and permits **more host/image version combinations**.

```powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
```

This command requires a suitable Windows host, Hyper-V/virtualization features enabled, and a host/image pairing within **Microsoft's supported matrix**. Hyper-V isolation does not mean any Windows image of any generation runs on any Windows host. Nor does it **turn a Linux image into a Windows image**.

| Criterion | Windows Process Isolation | Windows Hyper-V Isolation |
| --- | --- | --- |
| Windows kernel | Shares the host's kernel | Dedicated Windows kernel inside a utility VM |
| Isolation level | Process and resource-level isolation | Adds a virtual machine boundary |
| Version compatibility | Tightly bound to host/image matrix | Often more flexible, still subject to support bounds |
| Startup/resource overhead | Typically lower | Typically higher due to VM layer |
| Operational prerequisites | Windows container host and compatible OS version | Beyond Windows container host, requires Hyper-V/virtualization capability |

**Do not equate Hyper-V isolation with Docker Desktop running Linux containers in WSL 2.** Both involve virtualization, yet one isolates **Windows containers** with a dedicated Windows kernel while the other provides a **Linux kernel** to run Linux containers.

## 4. Compatibility Matrix by Host Operating System

| Where Docker Engine Executes Containers | Linux Image | Windows Image | Explanation |
| --- | --- | --- | --- |
| Native Linux host | **Yes**, if CPU/runtime match | **No** via ordinary native container execution | Linux kernel does not provide the Windows kernel ABI |
| Windows Docker Desktop, **Linux containers** mode | **Yes**, in suitable Linux backend | **No** on the selected Linux daemon | CLI runs on Windows while daemon/containers live in the Linux environment |
| Windows host, **Windows containers** mode | **No** on the selected Windows daemon | **Conditionally yes**, per edition, image version, CPU, and isolation mode | Windows kernel/API and compatibility matrix govern execution |
| macOS with Docker Desktop | **Yes**, in supported Linux VM/backend | **No** via Docker Desktop's native mechanism | macOS does not provide a Windows kernel |
| Kubernetes cluster with Linux and Windows nodes | Linux images on Linux nodes | Windows images on compatible Windows nodes | Scheduler must place workloads on matching node types and satisfy build/arch constraints |

"Yes" in the table means **can run when configuration and hardware satisfy requirements**, not a guarantee every image or app feature works. For example, a Linux image requiring an `amd64` CPU does not run natively on an `arm64` node.

### Windows Desktop: Switching Modes Does Not Convert Images

In Docker Desktop on Windows, users can pick **Switch to Linux containers** or **Switch to Windows containers** if the Windows edition, installation method, and environment meet requirements. Docker Desktop currently supports Windows containers in an **all-users installation**; per-user installations do not provide that capability. Exact UI menu options may vary by version.

Switching modes means changing **which Docker daemon/backend the CLI connects to**. It does not convert a Linux image into a Windows image, nor fix application source code or dependencies.

Before running examples, check:

```bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
```

Output `linux/amd64` means the **currently selected Docker Engine** reports OS type Linux and CPU architecture `amd64`; this is not enough to conclude the laptop itself runs Linux. A Windows machine using a Linux backend also reports OS type `linux`.

## 5. Why Do Windows Host and Image Versions Matter?

The Linux kernel maintains relatively broad user-space compatibility policies, enabling images from diverse distros to share a Linux host. Windows carries a different constraint: **Windows user mode and kernel mode are more tightly coupled**, so Windows base images and hosts must follow specific compatibility rules.

For example, Windows version `10.0.20348.2402` breaks down as `major.minor.build.revision`:

- `10.0` is major/minor.
- `20348` is the build, tied to the Windows Server 2022 line.
- `2402` is the revision, reflecting an update level.

With **Windows process isolation**, the baseline rule is that the Windows container image version must match the Windows host version. Microsoft maintains **supported exceptions** and specific build/revision rules, so do not apply a blanket "every version digit must match" rule across every case.

| Illustrative Scenario | Process Isolation | Hyper-V Isolation | Reason |
| --- | --- | --- | --- |
| Windows Server 2022 host + `ltsc2022` image | Supported | Supported | Same Windows Server 2022 release line |
| Windows Server 2022 host + `ltsc2019` image | Not supported | Supported | Build mismatch; Hyper-V supplies a matching kernel for the image |
| Windows Server 2025 host + `ltsc2022` image | Supported per current matrix | Supported | Case explicitly listed by Microsoft for Windows Server 2025 |
| Windows Server 2019 host + `ltsc2022` image | Not supported | Not supported | Older host cannot satisfy this combination |

On **Windows Server 2016**, a *revision* mismatch between host and image can prevent containers from starting. From Windows Server 2019 (1809) onward, matching build with differing revision **does not necessarily require an exact revision match**. Windows client editions like Windows 11 have separate exceptions and conditions; do not generalize Windows Server rules blindly to Windows 10/11.

> **Authoritative source for real deployments:** check Microsoft's [Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility) table for your **exact host version** and **isolation mode**. The table can change over Windows support lifecycles.

### Inspect Actual Versions Rather Than Guessing from Tags

On a Windows host, use PowerShell to read the OS version:

```powershell
[System.Environment]::OSVersion.Version
Get-ComputerInfo | Select-Object WindowsProductName, OsVersion, OsBuildNumber
```

After pulling the image, inspect metadata (run in a shell with Docker CLI):

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}} OSVersion={{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
```

The `OsVersion` field is especially useful for Windows images. If you cannot pull yet because the engine is in Linux mode, inspect registry metadata or switch to a valid Windows container backend first. Tags like `ltsc2022` hint at the OS line, but when troubleshooting compatibility always inspect **specific image metadata** and the support matrix rather than relying solely on tag names.

## 6. Platform Compatibility Also Includes CPU Architecture and Libraries

An image platform is typically expressed in the form:

```text
<os>/<architecture>[/<variant>]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Factor | Example | Consequence of Mismatch |
| --- | --- | --- |
| **OS/kernel ABI** | `linux` vs. `windows` | Processes cannot use target kernel APIs/system calls |
| **CPU architecture** | `amd64` vs. `arm64` | Binary cannot execute natively on the CPU; may trigger `exec format error` |
| **CPU feature/variant** | ARM variant, AVX instructions on x86 | Binaries requiring missing CPU instructions crash at runtime |
| **User-space ABI** | `glibc` vs. `musl` across Linux images | Dynamically linked binaries may lack loader/libraries despite both being Linux |
| **Windows build/API** | `ltsc2019`, `ltsc2022`, `ltsc2025` | Process isolation may be blocked because host/image Windows builds do not support each other |
| **Runtime and system permissions** | Linux capabilities, Windows APIs, user/ACLs | App may launch yet lack required permissions or features |

### 6.1. How Do Multi-Platform Images Work?

A registry can store an **image index/manifest list** pointing to separate images for each platform. One image name such as `example.com/team/api:1.0` can encompass both `linux/amd64` and `linux/arm64`. When pulling, Docker picks the variant matching the **daemon's** platform if the registry offers one.

```mermaid
flowchart TD
    T["registry.example.com/api:1.0"] --> I["Image index / manifest list"]
    I --> A["linux/amd64: manifest + layers"]
    I --> B["linux/arm64: manifest + layers"]
    I --> C["windows/amd64: manifest + layers, OS version"]
    A --> D["Linux x86-64 environment"]
    B --> E["Linux ARM64 environment"]
    C --> F["Compatible Windows environment"]
```

**A shared tag does not mean a single binary runs everywhere**: each manifest points to artifacts built for its target environment. An image index only enables **variant selection**; it does not turn a Linux image into a Windows image.

Inspect platforms of an image on a registry when manifest index inspection is supported:

```bash
docker buildx imagetools inspect alpine:latest
```

Inspect the platform of an image already in the local image store:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' alpine:latest
```

**Note:** standard `docker image inspect` describes a single concrete image present locally; `docker buildx imagetools inspect` is useful for seeing all variants published in a registry. `latest` tags in examples are convenient for testing only and unsuitable for guaranteeing reproducible releases.

### 6.2. What Does the `--platform` Flag Do?

```bash
# Select the Linux amd64 variant explicitly if the image supports it:
docker run --rm --platform linux/amd64 alpine:latest uname -m
```

`--platform` requests the platform of the image/container. It **does not install another operating system**. On an `arm64` machine, running an `amd64` binary succeeds only if the environment provides an emulation mechanism such as QEMU for Linux; without it, architecture errors occur. Emulation also adds performance overhead and is not equivalent to native execution.

In particular, `--platform windows/amd64` on a Linux daemon **will not create a Windows kernel**. Likewise, a `linux/amd64` manifest cannot run as a Windows process container on a Windows daemon.

### 6.3. Building Multi-Architecture Images with BuildKit/Buildx

When the application and Dockerfile support both architectures, you can use Buildx:

```bash
# Replace registry.example.com/team/api:1.0 with an image you have permission to push.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0 \
  --push .
```

This command requires a builder capable of building the requested platforms, an appropriate image store/registry, and push permissions. Builds can use native builders, cross-compilation, or emulation depending on configuration. Simply listing two platforms **does not guarantee code, binary dependencies, and `RUN` steps are compatible across both architectures**.

Building **Linux and Windows** images together is more complex than multi-arch Linux builds: it requires suitable build environments for each OS, compatible Dockerfiles/base images, and supporting builder configurations. Do not assume a Linux builder can create or run Windows images merely via `--platform`.

## 7. Linux and Windows Dockerfiles Are Not Arbitrarily Interchangeable

### 7.1. Linux Dockerfile Example

```dockerfile
FROM python:3.13-slim

WORKDIR /app
COPY app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
```

The image has a **Linux user space**; the application must match the Python/runtime and libraries in the image. This file does not produce a Windows image even if built using the Docker CLI on a Windows laptop running a Linux backend.

### 7.2. Windows Dockerfile Example

```dockerfile
# escape=`
FROM mcr.microsoft.com/windows/servercore:ltsc2022

WORKDIR C:\app
COPY start.cmd C:\app\start.cmd
CMD ["cmd.exe", "/S", "/C", "C:\\app\\start.cmd"]
```

This example requires a valid `start.cmd` in the build context and a compatible Windows container build environment. The `FROM` line chooses a **Windows base image**; this image cannot run on Linux Docker Engine. When packaging real applications, confirm the Windows base image provides the exact APIs/frameworks the app needs.

Items to verify when porting Dockerfiles between the two environments:

| Aspect | Linux Container | Windows Container |
| --- | --- | --- |
| Paths | `/app/config.json` | `C:\app\config.json` or Windows-syntax paths |
| Common default shell | `/bin/sh -c` | `cmd /S /C` for Windows Dockerfiles unless reconfigured |
| Executables | Linux ELF, scripts with proper shebang | Windows PE, `.exe`, `.cmd`, or PowerShell when provided by image |
| Users/permissions | UID/GID, mode bits, Linux capabilities | Windows users, ACLs, registry, and Windows-model permissions |
| Base images | `alpine`, `debian`, `ubuntu`, Linux runtimes | `nanoserver`, `servercore`, appropriate Windows runtimes |

**Pay attention to syntax:** Windows paths contain `\`, and Dockerfile commands depend on the active shell. In the example, the `escape` parser directive at the top selects backtick as the escape character to preserve backslashes in Windows paths; JSON strings in `CMD` must still escape `\` per JSON syntax. `COPY`, `RUN`, and `CMD` settings should be tested on the real target platform, not just syntax-checked.

## 8. Docker Compose and Kubernetes Must Deploy to the Right Node Type

### 8.1. Compose Does Not Supply a Different Kernel

Compose can specify a platform:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.0
    platform: linux/amd64
```

The `platform` field selects the image variant and requests the matching platform. If Docker Engine is using a Windows container backend, this setting **does not turn the backend into Linux**. If running Linux ARM64, `linux/amd64` may require emulation with performance trade-offs. For production, prefer building native images for host platforms where feasible.

### 8.2. Kubernetes Mixed-OS Clusters

Kubernetes can include both Linux and Windows nodes, yet **each Pod must be scheduled onto a node supporting its container type**. Scheduling must account for OS, CPU architecture, and Windows-version-specific constraints. Example Linux Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: linux-example
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: amd64
  containers:
    - name: web
      image: nginx:stable
```

Example Windows Pod, used only when the cluster has compatible Windows nodes and matching image/OS versions:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-example
spec:
  os:
    name: windows
  nodeSelector:
    kubernetes.io/os: windows
    kubernetes.io/arch: amd64
  containers:
    - name: test
      image: mcr.microsoft.com/windows/servercore:ltsc2022
      command: ["cmd.exe", "/S", "/C", "ping -t 127.0.0.1"]
```

Both manifests merely illustrate **selecting nodes by OS**. Windows manifests must also constrain the exact Windows build (e.g., via cluster-supported node labels) and workload attributes per Kubernetes/Windows node docs; `kubernetes.io/os: windows` **alone does not guarantee** a Windows image runs on an arbitrary Windows node build. Cloud-managed deployment modes may also support only certain OS/architecture combinations.

## 9. Step-by-Step Troubleshooting for Incompatibility Errors

When a container fails to pull, start, or exits immediately, do not assume the bug is in application code. Verify layers from the outside in:

1. **Which OS mode is the daemon running?** Check `docker context show` and `docker info --format '{{.OSType}}/{{.Architecture}}'`.
2. **Which variants does the image have?** Check the registry image index with `docker buildx imagetools inspect IMAGE`, or inspect a pulled image.
3. **Do OS and CPU architecture match?** Distinguish `linux`/`windows` mismatches from `amd64`/`arm64` mismatches.
4. **If it is a Windows image, are the base image and host version compatible?** Check Microsoft's table for process/Hyper-V isolation. Also verify Hyper-V requirements if using that mode.
5. **If the container starts, are user space and the app compatible?** Check runtime, dynamic libraries, permissions, paths, entrypoint, networking, and volumes.

Suggested commands:

```bash
docker context show
docker info --format '{{.OSType}}/{{.Architecture}}'
docker buildx imagetools inspect IMAGE
docker image inspect --format '{{.Os}}/{{.Architecture}} OSVersion={{.OsVersion}}' IMAGE
docker ps -a
docker logs CONTAINER
docker inspect CONTAINER
```

`IMAGE` and `CONTAINER` are placeholders for real names/IDs; some commands work only after the image or container exists. If failure happens **before container creation**, `docker logs` cannot help: inspect error messages from `docker pull`, `docker run`, or the orchestrator.

| Symptom | Causes to Check | Remediation |
| --- | --- | --- |
| `no matching manifest for ...` | Tag lacks a variant for the requested OS/arch | Check manifest list; choose a matching platform image or build the missing variant |
| `image operating system windows cannot be used on this platform` or similar OS error | Using a Linux daemon for a Windows image, or vice versa | Identify Docker context/backend; switch to the right Windows or Linux environment |
| `exec format error` | Binary/entrypoint differs in CPU architecture, script lacks shebang, or invalid binary format | Inspect platform; inspect executable and shebang; build/pull matching architecture |
| Windows container reports incompatible host and image OS | Mismatched Windows build or unsupported isolation mode combination | Compare OS version and Windows base image; check matrix; consider Hyper-V where supported |
| Windows container starts yet program reports missing DLL/API | Base image too minimal or app needs extra Windows components | Verify dependencies; pick Server Core/compatible image and rebuild |
| Linux app runs on Debian image yet fails on Alpine | Binary depends on `glibc`, loader, or libraries missing in Alpine/musl | Use a suitable base image or build a binary compatible with target environment |
| Works on laptop yet fails on ARM server | Registry only contains `linux/amd64`, or binary requires other instruction sets | Publish `linux/arm64`; verify via image index and test natively |
| Container runs yet mounts/configs fail | Path separators, filesystem semantics, permissions, line endings differ across OSes | Check bind mounts, encoding, ACLs, paths, CRLF/LF, and user permissions |

### Scenario Analysis 1: Windows Laptop Pulls a Linux Image

A developer opens PowerShell and runs `docker run nginx`. It succeeds even though Windows has no native Linux kernel. Actual path: **PowerShell → Docker CLI → Docker Desktop Linux backend → Linux kernel → Linux container**. Switching to the Windows container backend and retrying the same Linux image will fail because the selected backend does not support Linux images.

### Scenario Analysis 2: Windows Server 2022 Running an `ltsc2019` Image

A Windows app built on Server Core `ltsc2019` is deployed to a Windows Server 2022 host. Under **process isolation**, this combination is unsupported; trying `--isolation=hyperv` can be a valid path if the host meets requirements. Another sustainable solution is upgrading the base image, rebuilding, and testing the app on `ltsc2022`; do not merely re-tag cosmetically.

### Scenario Analysis 3: x86-64 CI, ARM64 Production

CI builds a `linux/amd64` image and pushes a single tag. A `linux/arm64` production node pulling that image either finds no matching variant or falls back to emulation if supported. Build a BuildKit/Buildx pipeline producing both `linux/amd64` and `linux/arm64`, test each variant, and push an image index to the registry. Stable ARM64 execution still requires verifying dependencies and real-world performance.

## 10. Differences to Account for in Security and Operations Design

OS boundaries directly affect security, resources, and release pipelines:

- **Kernel patching:** Linux containers inherit the Linux host/backend kernel; updating packages inside an image does not replace patching the host kernel. Windows process containers also depend on the Windows host kernel; with Hyper-V isolation, both images and host components must be managed under corresponding patch policies.
- **Least privilege:** Linux favors avoiding root, limiting capabilities, and appropriate seccomp/LSM profiles. Windows uses Windows accounts, privileges, and ACLs; do not blindly port `chmod`, `setcap`, or UID/GID instructions into a Windows Dockerfile.
- **Mounts and volumes:** differ in path syntax, permissions, case sensitivity, and filesystem metadata. When changing environments, test bind mounts, file shares, and persistent storage.
- **Resource limits:** both Linux and Windows containers support resource limits, yet enforcement details and specific features vary by OS/backend/isolation mode. Similarly named flags may not behave identically.
- **Supply chain:** Linux and Windows base images have distinct update cadences, CVEs, sizes, and publishers. Scan the exact platform variant, pin digests appropriately, manage tags, and validate rollback per OS.
- **CI/CD:** builders and runners must support the target OS/arch; a Linux test pipeline does not validate a Windows container app. Multi-arch images should be tested on native hosts representative of production.

## 11. Choosing Linux or Windows Containers

| Need | Suggested Choice | Why |
| --- | --- | --- |
| New API written in Go, Java, Node.js, Python, or modern Linux-compatible .NET | **Linux container** | Rich base image ecosystem, convenient deployment across most Linux infrastructure |
| App relying on Windows APIs or .NET Framework supported only on Windows | **Windows container** after verifying dependencies | Requires Windows user space and a compatible kernel |
| Windows workstation developing apps that run on Linux in production | **Docker Desktop Linux containers** | Runtime environment matches Linux production more closely |
| Windows Server production with Windows workloads | **Windows container host** of matching version; evaluate isolation mode | Matches Windows APIs and host/image version operational requirements |
| App must run on both AMD64 and ARM64 | **Multi-platform image** testing every variant | Matches native CPU architecture, avoiding reliance on emulation |
| Mixing Linux and Windows apps in one larger system | **Dedicated nodes/environments per OS** | Each container still requires a matching kernel and configuration |

Do not decide based solely on whether a developer's machine runs Windows or Linux. The critical questions are **which OS APIs the app depends on**, **which OS/kernel and architecture production uses**, and whether the team can operate and patch that platform.

## 12. Review Exercises and Suggested Answers

1. An `ubuntu:24.04` image runs on Docker Desktop on a Windows PC. Does it use a Linux kernel or Windows kernel? Where does that kernel come from?
2. Why can't a Server Core `ltsc2019` image run in process isolation on Windows Server 2022 by default, even though both are Windows?
3. Does `--platform linux/amd64` let a Linux Docker Engine run a `windows/amd64` image? Explain.
4. When migrating from `debian` to `alpine`, an app reports a missing dynamic loader. Is this a kernel, OS/arch, or user-space ABI issue?
5. Can an `arm64` Linux Kubernetes node run a Pod from a `linux/amd64` image? What conditions must be checked and how should the pipeline be improved?
6. A team has a `ltsc2022` Windows image and two hosts: Windows Server 2019 and Windows Server 2022. Pick the appropriate host/mode per the support matrix.

**Suggested answers:**

1. Uses the **Linux kernel** of the Linux backend/VM provided by Docker Desktop; does not use the laptop's Windows NT kernel.
2. **Process isolation shares the host Windows kernel** and is bound by the version matrix; Windows Server 2022 + `ltsc2019` image is unsupported in that mode.
3. **No.** `--platform` selects an image/CPU variant; it does not supply a Windows kernel to a Linux daemon.
4. It is a **user-space ABI/runtime library difference**, such as `glibc` vs. `musl`, even though both images run Linux.
5. Not natively if only `amd64` binaries exist; emulation may be needed with corresponding trade-offs. Build, test, and push a `linux/arm64` variant into the image index.
6. Windows Server 2022 supports `ltsc2022` in process/Hyper-V isolation. Windows Server 2019 does not support `ltsc2022` in either mode per Microsoft's matrix; switch hosts or rebuild a compatible image.

## Official References

- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): defining platforms, image indexes, BuildKit/Buildx, and multi-platform build prerequisites.
- [Docker Docs — Install Docker Desktop on Windows](https://docs.docker.com/desktop/setup/install/windows-install/): Linux/Windows backends, installation prerequisites, and mode switching.
- [Docker Docs — WSL 2 backend](https://docs.docker.com/desktop/features/wsl/): how Linux containers work with Docker Desktop on Windows.
- [Microsoft Learn — Isolation modes](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container): process isolation and Hyper-V isolation.
- [Microsoft Learn — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility): host/image Windows compatibility matrix by version.
- [Microsoft Learn — Windows container requirements](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/system-requirements): Windows host and virtualization prerequisites.

When releasing applications, check **simultaneously the OS/kernel, Windows build if applicable, CPU architecture, user-space ABI, and runtime capabilities**. Checking image metadata and the execution environment before modifying Dockerfiles or deployment commands quickly eliminates subtle compatibility bugs.
