# Windows Containers and Compatibility Requirements for Kernel or Isolation Modes

A Windows container is not a Linux machine renamed to Windows. Windows images require a compatible Windows kernel environment, the right CPU architecture, and an isolation mode supported by the host. When using process isolation, containers share the host kernel, so OS versions and builds must fall within the compatibility matrix. When using Hyper-V isolation, each container runs inside a utility virtual machine with its own Windows kernel, expanding compatibility options and strengthening isolation boundaries. Choosing the wrong base image, OS build, or isolation mode can allow an image pull to succeed while container creation or startup fails.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtime, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson explains Windows containers, the relationship between images and the host kernel, the differences between process isolation and Hyper-V isolation, and compatibility checks prior to building, pulling, and running.

## 1. What Is a Windows Container?

A Windows container packages a Windows application together with its dependencies and required configurations inside an image. At runtime, the container uses Windows-provided isolation mechanisms to restrict processes, filesystems, registry views, networking, and resources.

Containers still rely on the host's Windows kernel or a Windows kernel inside a utility VM depending on the isolation mode. An image does not carry an independent kernel like a full virtual machine.

Common components:

- **Windows container image:** filesystem layers and metadata required to run a Windows application.
- **Windows host:** physical or virtual machine running a compatible Windows operating system.
- **Host Compute Service (HCS):** the Windows component managing the creation and operation of containers/compute systems.
- **Container runtime:** orchestrates container lifecycles and interacts with system components.
- **Process isolation:** container processes share the host kernel.
- **Hyper-V isolation:** containers run inside a utility VM with their own kernel.

Windows containers fit applications requiring Windows APIs, Windows Server Core, .NET Framework, or Windows-only dependencies. If an application is built for Linux and requires the Linux kernel, it must run as a Linux container in a suitable Linux environment.

## 2. Distinguishing Windows Containers and Linux Containers

A container image is tied to the operating system type required by its application and runtime. Running a container does not convert the image's kernel.

| Property | Windows Container | Linux Container |
|---|---|---|
| Kernel used | Windows kernel | Linux kernel |
| Common base images | Windows Server Core, Nano Server | Alpine, Debian, Ubuntu, distroless |
| Application binaries | Windows executables and Windows APIs | Linux ELF executables and Linux ABI |
| Isolation mechanisms | Windows kernel, silo/job objects, HCS, and Hyper-V | Linux namespaces, cgroups, and OCI runtime |
| Process isolation | Shares host Windows kernel | Shares host Linux kernel |
| Hypervisor isolation | Hyper-V utility VM for containers | Can run inside a Linux VM or platform virtualization layer |

Windows container images cannot run directly on a Linux kernel. Linux images cannot run directly on a Windows kernel either.

Docker Desktop on Windows can provide a Linux container environment via WSL 2 or a Linux VM backend. Docker Desktop's Linux containers mode does not turn a Linux image into a Windows container; the workload still runs on a Linux kernel inside the backend environment.

When Windows containers are needed, Docker Desktop must be switched to Windows containers mode and the host must meet the requirements of the active Docker Desktop/Windows version. Windows Home is not generally supported for Windows containers on Docker Desktop; verify your edition and current support matrix before designing developer workstations.

## 3. What Is Inside a Windows Image?

Windows images are composed of layers. The base image supplies OS components and core libraries; subsequent layers add runtimes, application files, configuration files, and metadata.

Common base images include:

- **Windows Server Core:** provides a broader set of Windows Server APIs and components, suitable for many traditional server applications.
- **Nano Server:** smaller, more minimal image designed for workloads compatible with the Nano Server API surface.
- **Windows:** base image with a wide set of OS components, larger in size, used only when an application genuinely requires them.

Not every Windows application runs on Nano Server. Apps may depend on GUI components, Windows PowerShell, COM, .NET Framework, or features absent from Nano Server. Pick base images based on actual dependencies and testing.

Example Dockerfile using Server Core:

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022

WORKDIR C:\app
COPY . C:\app

ENTRYPOINT ["cmd", "/S", "/C", "app.exe"]
~~~

The ltsc2022 tag indicates the corresponding Windows Server LTSC release line. When choosing a base image, check the tag, OS version, architecture, digest, and servicing policy.

## 4. Kernel Compatibility Is Fundamental

Windows container images contain user-mode OS files, while the kernel is provided by the host or utility VM. When a container uses process isolation, the host kernel must be compatible with the OS components inside the image.

Compatibility depends on:

- Host Windows Server or Windows client version.
- OS build and revision/patch level.
- Windows version from which the image was built.
- Specific base image and LTSC tag.
- CPU architecture.
- Process isolation vs. Hyper-V isolation.
- Docker Engine/container runtime version and host features.

Compatibility cannot be inferred solely because both host and image state Windows Server. Two systems can belong to different releases or builds that are unsupported for process isolation together.

## 5. Process Isolation: Sharing the Host Kernel

With process isolation, Windows containers run processes directly on the host's Windows kernel. Windows establishes isolation boundaries for processes and resources without booting a separate Windows kernel per container.

~~~text
Windows host
  |
  +-- Windows kernel
  |      |
  |      +-- Container A: process + filesystem view
  |      |
  |      +-- Container B: process + filesystem view
  |      |
  |      +-- Host processes
  |
  +-- HCS / container runtime
~~~

Characteristics:

- Lower resource consumption than Hyper-V isolation.
- Faster startup since no separate utility VM needs to boot.
- Containers share the host kernel.
- Stricter OS image and host compatibility requirements.
- Host kernel bugs or vulnerabilities can affect isolation boundaries across co-located containers.

Process isolation typically fits scenarios where host and image fall within Microsoft-supported version combinations, high container density is desired, and workloads are trusted within the same kernel domain.

## 6. Hyper-V Isolation: Separate Kernel in a Utility VM

With Hyper-V isolation, Windows launches containers inside lightweight utility virtual machines. The utility VM supplies a dedicated Windows kernel for the container, while HCS manages lifecycle and host integration.

~~~text
Windows host
  |
  +-- Host kernel
  |
  +-- Hypervisor
        |
        +-- Utility VM for Container A
        |      +-- Guest Windows kernel
        |      +-- Container A processes
        |
        +-- Utility VM for Container B
               +-- Guest Windows kernel
               +-- Container B processes
~~~

Characteristics:

- Containers have their own kernel inside a utility VM.
- Stronger isolation boundary compared to sharing the host kernel.
- Can support certain cross-version host/image combinations unsupported by process isolation.
- Requires Hyper-V and hardware/host virtualization support.
- Higher resource overhead and startup latency than process isolation.

Hyper-V isolation does not make a container a full operator-managed VM. The utility VM is managed by the runtime solely to provide a kernel and isolation boundary for the container.

Never assume Hyper-V isolation makes every Windows host/image pair compatible. You still must check Microsoft's support matrix, host build, image release, and runtime.

## 7. Comparing Both Isolation Modes

| Criterion | Process Isolation | Hyper-V Isolation |
|---|---|---|
| Kernel | Shared host kernel | Dedicated kernel in utility VM |
| Kernel isolation level | Shared kernel | Hypervisor boundary |
| OS version compatibility | Stricter | More flexible within supported combinations |
| Overhead | Lower | Higher |
| Container density | Typically higher | Typically lower |
| Startup | Typically faster | Adds VM initialization time |
| Host requirements | Windows container support | Adds Hyper-V/virtualization support |
| Use case | Compatible workloads needing efficiency | Workloads needing separate kernels or supported cross-version compatibility |

Isolation mode is an architectural choice. Weigh compatibility, security boundaries, performance, and operational capacity before deciding.

## 8. Windows Version Compatibility Rules

Windows container compatibility is not merely comparing major/minor version numbers. Consult the official compatibility matrix for host OS, container image OS version, and isolation mode.

Key principles:

- Windows Server 2016 has stricter build compatibility requirements; process-isolated containers generally must match the host build per guidance for that release.
- For Windows Server 2019 and later releases, Microsoft defines compatibility rules between specific host/image versions; not every pairing is supported.
- An image newer than the host cannot automatically run under process isolation.
- Hyper-V isolation expands version choices yet remains bound by the support matrix and host capabilities.
- Host and image patches/revisions can affect compatibility and security servicing.

Example base image tags:

| Illustrative Tag | Image Line |
|---|---|
| ltsc2019 | Windows Server 2019 LTSC |
| ltsc2022 | Windows Server 2022 LTSC |
| ltsc2025 | Windows Server 2025 LTSC |

These tags illustrate release families. Before deploying, look up Windows container version compatibility documentation for your exact host build and isolation mode. Do not use this illustrative table as a substitute for the official compatibility matrix.

## 9. Why Do OS Mismatch Errors Occur?

When host and image are incompatible, creating or starting a container may return an error such as:

~~~text
The container operating system does not match the host operating system.
~~~

Or errors from HCS/OCI runtime when creating the compute system.

Possible causes:

- Image was built from a different Windows Server release.
- Host build is outside supported combinations for process isolation.
- Image tag points to a different release than expected.
- Pipeline built a Windows image newer than the production host.
- Host received patches while the image/host combination was not yet verified.
- Wrong isolation mode selected or host lacks required enabled features.

Do not fix this error by arbitrarily switching tags to latest. Identify the image OS version and host build first, then pick an image or isolation mode inside the support matrix.

## 10. Checking Host Operating System and Build

In Windows PowerShell:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture
~~~

To view build and revision from the registry:

~~~powershell
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR
~~~

Where:

- ProductName shows the Windows product name.
- DisplayVersion shows the displayed release.
- CurrentBuild shows the base build number.
- UBR is the Update Build Revision.

Check Docker:

~~~powershell
docker version
docker info
docker context show
~~~

Confirm that the Docker daemon is actually running on the target deployment host. If the CLI points to a remote context, local Windows info does not describe the remote host.

## 11. Checking an Image's OS Version

After pulling the image:

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022
~~~

Extract key fields:

~~~powershell
docker image inspect --format '{{.Os}}/{{.Architecture}} {{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
~~~

Verify:

- Os is windows.
- Architecture matches the host or supported platform.
- OsVersion matches the expected release/build.
- Tag and digest match the tested artifact.

If inspect lacks sufficient details for comparison, inspect manifests in the registry and image metadata via supported tools. Do not infer OS version from tag names if tags can be updated or internal mirrors use different conventions.

## 12. Checking Which Container OS Type the Docker Daemon Supports

A Docker daemon on Windows may be in Windows containers mode or connected to a Linux daemon.

Check:

~~~powershell
docker info --format '{{.OSType}}/{{.Architecture}}'
~~~

Output may be:

~~~text
windows/amd64
~~~

or:

~~~text
linux/amd64
~~~

If the daemon reports linux, docker run commands are interacting with a Linux container backend. To run Windows containers, switch to Windows containers mode in a supported Docker Desktop environment or use a matching Windows container host/daemon.

On Docker Desktop, switching modes can be done from the Switch to Windows containers menu option. Switching modes changes the active daemon/backend; local images and containers belonging to the other backend may not appear in the active mode.

## 13. Host Requirements for Running Windows Containers

Specific requirements depend on Windows version, Docker runtime, and isolation mode. Before deploying, verify:

- Host OS belongs to a supported version/edition.
- The Windows Containers feature is installed or enabled.
- Docker Engine/container runtime supports Windows containers.
- Hyper-V feature and hardware virtualization are enabled if using Hyper-V isolation.
- If the host is a VM, the outer hypervisor supports nested virtualization when required.
- CPU architecture and image platform are compatible.
- Host has sufficient memory, CPU, and disk for base images and workloads.
- Host patches/security updates fall within a supported baseline.

On Windows Server, the Windows Containers feature can be installed via PowerShell with administrative privileges:

~~~powershell
Install-WindowsFeature -Name Containers -IncludeManagementTools
~~~

If Hyper-V isolation is needed, the host must also meet Hyper-V requirements. Installing or enabling roles/features may require a reboot and modify host state; follow environment administrative procedures rather than running it as a routine application step.

Not all Windows client editions or virtualization environments support identical features. Check documentation for your exact Windows version and Docker Desktop/runtime release.

## 14. Selecting Isolation Mode at Runtime

With the Docker CLI on a Windows container host, you can specify isolation:

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Or:

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

These illustrative commands must run on a compatible Windows container host with the image pulled or registry access available. If the host does not support the chosen mode, Docker returns an error when creating the container.

If the isolation option is omitted, the runtime uses the default according to host/platform configuration. Do not assume the default is identical across Windows Server, Windows client editions, and runtime versions.

## 15. Inspecting a Container's Isolation Mode

After creating a container, check its configuration:

~~~powershell
docker inspect --format '{{.HostConfig.Isolation}}' windows-test
~~~

Inspect full details:

~~~powershell
docker inspect windows-test
~~~

Cross-check the isolation mode against image and host requirements. If container creation fails, inspect daemon/runtime logs to determine whether HCS rejected it due to missing Hyper-V, OS mismatch, or other configuration errors.

## 16. Dockerfiles for Windows Containers

Windows Dockerfiles must use Windows base images and syntax suited for Windows shells.

Example:

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022

SHELL ["cmd", "/S", "/C"]
WORKDIR C:\app

COPY app.exe C:\app\app.exe
COPY config\ C:\app\config\

ENTRYPOINT ["C:\app\app.exe"]
~~~

This example illustrates structure only. Ensure executables and dependencies are compiled for Windows, paths are accurate, and the base image contains APIs required by the application.

When building:

~~~powershell
docker build --platform=windows/amd64 -t example/windows-app:ci .
~~~

The builder must support Windows container builds. Not all Linux builders or BuildKit configurations can build Windows images. Confirm builder/daemon and platform support before designing pipelines.

## 17. Choosing Windows Server Core vs. Nano Server

| Criterion | Server Core | Nano Server |
|---|---|---|
| Size | Typically larger | Smaller |
| APIs and components | Broader | Minimal |
| Legacy app compatibility | Typically better | More limited |
| Use case | Windows Server apps needing extensive OS components | Modern server workloads with lean dependencies |
| Surface area | Larger than Nano Server | Smaller |

Do not choose Nano Server purely for smaller image size. Verify APIs, runtimes, native dependencies, services, and how the application launches.

If the application needs full .NET Framework or Windows components absent from Nano Server, choose a suitable base image and test in the matching environment.

## 18. Windows Containers and .NET

Distinguish between:

- **.NET Framework:** tied to Windows and typically requires a Windows base image with compatible runtime/APIs.
- **Modern .NET (.NET 6/8/9/...):** can run on Windows or Linux depending on target and dependencies.

A modern .NET application published for linux-x64 cannot run directly inside a Windows container simply because the source code is identical. Publish/build for the matching Windows target and use the corresponding Windows runtime image.

Windows Dockerfile examples for .NET apps must match the .NET version, target framework, and Windows Server release. Verify compatibility across .NET runtime, base image, and host isolation mode.

## 19. Windows Container Images and Servicing

Windows base images receive security updates and servicing per Microsoft's release schedule. Older images can still lack patches even if the host has been updated.

Update workflow:

1. Monitor Windows base image updates.
2. Pull/rebuild from verified tags or digests.
3. Run tests on target host/isolation modes.
4. Scan images and record SBOMs.
5. Push updated images with new tags/digests.
6. Deploy by digest and monitor workloads.

Do not patch only the host and assume container images are patched. Container images carry their own user-mode components and must be rebuilt/pulled per image servicing policy.

## 20. Networking and Storage Still Depend on the Host

Windows containers have runtime-specific networking and storage mechanisms, yet host capabilities and drivers still matter.

Before running:

- Confirm network drivers are supported by the host.
- Check NAT/transparent/overlay modes per topology.
- Verify firewall rules and port mappings.
- Check volume drivers and filesystems.
- Check file permissions via Windows ACLs and container/account identities.
- Ensure disk capacity is sufficient.

Do not mechanically apply Linux commands such as ip, mount, chown, or getfacl inside Windows containers. Use Windows tools and proper ACL mechanisms.

## 21. Windows ACLs and Identities Inside Containers

Windows uses security identifiers (SIDs) and access control lists (ACLs) to enforce access control. Identity and permission models differ from Linux UID/GID and POSIX mode bits.

When mounting host directories into Windows containers, identify:

- Which account or identity container processes run under.
- SIDs/ACLs on the source path.
- Read/write/traverse permissions on directories and files.
- The runtime's volume-sharing mechanism.
- Host and domain policies.

Inspect ACLs on a Windows host:

~~~powershell
Get-Acl C:\data\app | Format-List
icacls C:\data\app
~~~

Do not attempt Linux chown commands to fix Windows volume permissions. Grant ACLs to the exact required identity and scope, avoiding Full Control for Everyone.

## 22. Comparing Isolation with Full Virtual Machines

A Windows container with Hyper-V isolation uses a utility VM to supply a dedicated kernel, yet its lifecycle and purpose remain container-oriented:

| Criterion | Process-Isolated Container | Hyper-V-Isolated Container | Full VM |
|---|---|---|---|
| Kernel | Host kernel | Kernel in utility VM | Kernel in guest OS |
| User-managed guest OS | No | No (not a full VM model) | Yes |
| Image/layer sharing | Yes | Can share image layers via runtime | Typically manages separate disk images |
| Startup | Fast | Utility VM overhead | Typically heavier |
| Density | Higher | Lower than process isolation | Typically lower |
| Use case | Compatible, trusted workloads | Stronger kernel boundary needed | Independent OS/kernel and lifecycle needed |

Hyper-V isolation narrows kernel sharing between containers and the host, yet does not replace full platform requirements around VM, network, storage, identity, and patch management.

## 23. Pre-Deployment Compatibility Verification Workflow

Follow this sequence:

1. Determine whether the application needs Windows or Linux APIs.
2. Identify base image, tag, digest, and architecture.
3. Gather the host's Windows edition, release, build, and revision.
4. Confirm the Docker daemon is in Windows containers mode.
5. Verify the host supports the Windows Containers feature.
6. Choose process or Hyper-V isolation.
7. Cross-check host/image/isolation against the official compatibility matrix.
8. Verify Hyper-V and virtualization support if needed.
9. Pull the image and inspect OS version/platform.
10. Test-run the container with the selected isolation mode.
11. Verify application behavior, volumes, networking, logs, and resources.
12. Only after passing, promote the image to release/production pipelines.

Record test results alongside the exact host build, image digest, and isolation mode for reproducibility.

## 24. Host and Image Inspection Examples

In Windows PowerShell:

~~~powershell
# Host info
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber, OsArchitecture

# Build and revision
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' | Select-Object ProductName, DisplayVersion, CurrentBuild, UBR

# Docker daemon
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
docker context show

# Pull and inspect image
docker pull mcr.microsoft.com/windows/servercore:ltsc2022
docker image inspect --format '{{.Os}} {{.Architecture}} {{.OsVersion}}' mcr.microsoft.com/windows/servercore:ltsc2022
~~~

After confirming the compatibility matrix, test process isolation:

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

If the host supports Hyper-V isolation and the image/host pairing is supported, test:

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /S /C ver
~~~

Do not treat a single successful command as sufficient proof for production. Test real application behavior, networking, volumes, resources, and security policies.

## 25. Troubleshooting Common Compatibility Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container OS does not match host OS | Image OS version/build incompatible with host under process isolation | Check compatibility matrix; choose compatible image or supported Hyper-V isolation |
| no matching manifest | Registry lacks image for requested platform/architecture | Check manifest and build for the right platform |
| Docker daemon reports linux | CLI points to Linux backend | Switch to Windows containers mode or suitable Windows host |
| Hyper-V isolation fails to initialize | Hyper-V/virtualization disabled or unsupported by host | Check feature, firmware, and nested virtualization |
| Pull succeeds yet create fails | HCS rejected OS version/isolation/config | Inspect daemon/HCS logs and image metadata |
| App reports missing DLL/API | Base image lacks required components | Pick Server Core or suitable image, test dependencies |
| exec format or process fails to run | Binary targets wrong architecture/OS | Rebuild for Windows target and right platform |
| Volume access denied | Incompatible Windows ACL or identity | Check SIDs/ACLs and mount semantics |

Avoid repeatedly testing with latest since tags can shift to different releases. Lock image tags/digests before investigating.

## 26. Configuration Mistakes and Wrong Isolation Mode Choices

### Using Process Isolation for Incompatible Images

If the host and image do not form a supported process isolation pair, the runtime may refuse to create the container. Options:

- Pick a base image compatible with the host.
- Upgrade the host following a tested plan.
- Or switch to Hyper-V isolation if the pairing is supported and the host meets requirements.

### Using Hyper-V Isolation Without Virtualization Support

If the host runs inside a VM, confirm the outer hypervisor enables nested virtualization. Otherwise, utility VMs may fail to start.

### Picking Nano Server for Apps Needing Absent APIs

The container may start while the app fails due to missing DLLs, COM components, or APIs. Verify dependencies and pick an appropriate base image.

### Building Windows Images on Unsupported Linux Builders

A standard Linux builder cannot execute all Windows image build steps. Use Windows-capable builders/runners or a build architecture supported by platform documentation.

## 27. Windows Container Security

Isolation mode is part of security, not the entire model.

Practices:

- Choose process isolation only when kernel sharing aligns with trust boundaries.
- Use Hyper-V isolation when a stronger kernel boundary is needed and supported by the host.
- Avoid running services with elevated privileges unnecessarily.
- Restrict volumes, devices, ports, and networks.
- Do not mount host paths or broad administrative resources.
- Keep hosts and Windows base images updated.
- Scan images and track dependencies.
- Protect registry credentials.
- Record image digests and build provenance.
- Monitor processes, logs, and resources.

Hyper-V isolation reduces the blast radius of container kernel bugs compared to process isolation, yet compromised applications can still access resources granted to them.

## 28. Windows Containers in CI/CD

Windows image pipelines require runners and builders capable of handling Windows containers:

1. Check out the exact commit.
2. Run unit/static tests in a suitable environment.
3. Build the image using the chosen Windows base image.
4. Check OS version, architecture, and image metadata.
5. Run smoke/integration tests on compatible host/isolation modes.
6. Scan the image and generate an SBOM using supported tools.
7. Push the image to the registry.
8. Record the digest and pipeline provenance.
9. Deploy onto hosts with verified compatibility.

If the build runner runs Windows Server 2022 while production hosts run another release, runner tests alone cannot prove production process isolation will work. Maintain a test matrix covering exact host/isolation combinations or use supported Hyper-V isolation.

Do not expose registry write tokens or signing keys to untrusted pull request pipelines.

## 29. Selecting Image Tags and Updating by Release

LTSC tags select Windows Server base image lines:

- ltsc2019.
- ltsc2022.
- ltsc2025.

Tags do not replace digests. Registries can update tag pointers when Microsoft releases servicing updates.

Recommended workflow:

- Monitor base image releases and security updates.
- Pull updated images and record digests.
- Rebuild the application.
- Test across target host/isolation modes.
- Scan and generate new SBOMs.
- Push new images with traceable tags.
- Deploy by digest.

Do not cling to old images solely to avoid compatibility checks. Plan synchronized host/image upgrades and test before promoting to production.

## 30. Windows Container Compatibility Checklist

### Workload and Image

- Application genuinely requires a Windows container.
- Binaries and dependencies are built for Windows.
- Suitable Server Core/Nano Server/Windows base image selected.
- Image tag, digest, OS version, and architecture verified.
- Image updated per servicing policy.

### Host and Runtime

- Host OS edition/release/build/revision recorded.
- Docker daemon is in Windows containers mode.
- Windows Containers feature and runtime supported.
- CPU architecture compatible.
- Hyper-V/virtualization ready if using Hyper-V isolation.
- If host is a VM, nested virtualization verified when needed.

### Isolation and Compatibility

- Intentionally selected process or Hyper-V isolation.
- Cross-checked host/image/mode against the official compatibility matrix.
- Did not assume all Windows Server releases are mutually compatible.
- Tested container on matching hosts.
- Recorded isolation mode and image digest.

### Operations and Security

- Networking, ports, and firewalls configured appropriately.
- Volumes, ACLs, and storage verified.
- Resource limits match workload needs.
- Logs and health checks working.
- Image scan/SBOM and provenance stored if required by policy.
- Host/image upgrade and rollback plans established.

## Conclusion

Windows containers require a compatible Windows kernel and images built for the right OS, release, and architecture. Process isolation shares the host kernel and therefore imposes stricter compatibility rules; Hyper-V isolation supplies a dedicated kernel in a utility VM, strengthening isolation boundaries and supporting certain cross-version combinations, yet requires virtualization on the host and still obeys the compatibility matrix. Before deploying, verify the host build, image OS version/digest, Docker daemon mode, isolation mode, and Hyper-V requirements; then test on the exact target environment. Tying test results to specific host/image/isolation combinations prevents OS mismatch errors and ensures Windows workloads run on supported foundations.
