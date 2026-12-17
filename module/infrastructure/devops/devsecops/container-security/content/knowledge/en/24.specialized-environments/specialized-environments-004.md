# Process Isolation and Hyper-V Isolation on Windows

> **Context:** This lesson belongs to the **Specialized Environments** chapter of the **DEVSECOPS_CONTAINER_SECURITY** module. The module builds container security thinking across build, distribution, and runtime — from image design, vulnerability scanning, SBOMs, and registry protection to Linux privilege restriction, secrets, Pod/Kubernetes policies, runtime monitoring, and incident response. This lesson focuses on the two isolation modes of **Windows containers**: **process isolation** and **Hyper-V isolation**.

**Core Principle:** Process isolation uses Windows container boundaries yet **shares the host kernel**; Hyper-V isolation places the container inside a **lightweight utility virtual machine (VM) with its own kernel**, adding a hypervisor boundary. Hyper-V isolation increases isolation and provides greater OS version compatibility flexibility, in exchange for higher resource and infrastructure prerequisites. Mode selection must be driven by the threat model, workload trust, image/host compatibility, orchestration platform, and operational cost.

> **Safety Scope:** All hostnames, image tags, digests, services, domains, and paths below are examples. Test only on authorized Windows Server/cluster labs. Never mount Docker/containerd runtime sockets, administrative named pipes, or sensitive host filesystems into containers to test. Never enable the Hyper-V role, change CNI, or switch isolation modes on production hosts without a change plan.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain Windows containers, host OS, base images, container runtimes, and Host Compute Service / Host Network Service components at the necessary depth.
2. Describe process isolation, container silos, and why process-isolated containers still share the host kernel.
3. Describe Hyper-V isolation, utility VMs, kernel boundaries, and trade-offs across security, performance, memory, and startup.
4. Compare the two modes across threat model, tenant trust, workload type, compatibility, and operational complexity.
5. Verify Windows host build, container image OS version, architecture, and the compatibility matrix before running.
6. Use the Docker CLI on Windows to specify `--isolation=process` or `--isolation=hyperv` and verify the effective container mode.
7. Recognize Hyper-V/hardware virtualization/nested virtualization requirements and limitations of managed hosts.
8. Apply least privilege for Windows container users, filesystem ACLs, volumes, named pipes, networking, and domain authentication.
9. Distinguish Kubernetes Windows HostProcess containers from process isolation and Hyper-V isolation.
10. Design Windows container images, patching, SBOMs, vulnerability scanning, and release gates.
11. Collect runtime evidence, HCS/HNS/containerd events, and troubleshoot isolation/compatibility errors.
12. Perform safe labs to verify isolation modes, image compatibility, user permissions, volumes, and host boundaries.

## 2. Opening Scenario: Same Image, Two Boundary Levels

A team operates Windows Server containers for a document-processing application. They run multiple containers on the same Windows Server host across two workload groups:

- **Group A:** Internal service built by a trusted team; images are signed, tested, and release-controlled.
- **Group B:** Workers executing plugins or processing code supplied by partners; inputs and executable code have lower trust.

If both groups run under process isolation, containers have separate process/filesystem/network views yet still share the host kernel. A kernel vulnerability can increase cross-boundary risk between container and host. Moving all workloads to Hyper-V isolation improves kernel isolation, yet can increase footprint, startup time, and virtualization requirements.

**Sound design typically selects by trust boundary:** trusted workloads may run process isolation on hardened hosts; lower-trust workloads or those needing stronger kernel separation should be evaluated for Hyper-V isolation or a separate compute boundary. Every option still requires image hygiene, least privilege, network restrictions, and runtime monitoring.

## 3. Windows Container Terminology and Architecture

### 3.1. Components

| Component | Role |
|---|---|
| Windows container image | User-mode filesystem layers and metadata used to create containers |
| Container host | Windows Server / Windows machine running container workloads |
| Container runtime | Docker Engine or containerd orchestrating container lifecycle |
| Host Compute Service (HCS) | Windows service/API managing compute systems, including containers/utility VMs |
| Host Network Service (HNS) | Windows component managing network objects/endpoints for container networking |
| Process isolation | Runs container in a process silo, sharing the host kernel |
| Hyper-V isolation | Runs container inside a lightweight utility VM, with its own kernel |
| Base image | Foundation OS image such as Server Core or Nano Server |
| Utility VM | VM optimized for container isolation, not a full desktop VM |

HCS/HNS implementation details can vary across Windows releases and container runtimes. Operators should consult documentation matching their host/container versions rather than relying on a fixed log path or internal implementation detail.

### 3.2. A Windows Container Is Not a Full Windows VM

A Windows container image does not bundle a full guest kernel like a traditional VM. Under process isolation, the container uses the host kernel. Under Hyper-V isolation, Windows creates a lightweight utility VM to provide a separate kernel boundary for the container. Therefore, distinguish:

- **Image:** user-mode files and application.
- **Host kernel:** Windows kernel running on the host machine.
- **Utility VM kernel:** dedicated kernel used under Hyper-V isolation.
- **Container process:** application and processes inside the container.

### 3.3. Process Isolation Diagram

~~~text
Windows Server Host
+------------------------------------------------------+
| Host Windows Kernel                                  |
|                                                      |
|  +-------------------+   +-------------------+       |
|  | Container A       |   | Container B       |       |
|  | Process silo      |   | Process silo      |       |
|  | - process view    |   | - process view    |       |
|  | - registry view   |   | - registry view   |       |
|  | - filesystem view |   | - filesystem view |       |
|  +-------------------+   +-------------------+       |
|            Shared host kernel and drivers            |
+------------------------------------------------------+
~~~

Each container has separate views and resource boundaries, yet the kernel and many host-level components remain shared.

### 3.4. Hyper-V Isolation Diagram

~~~text
Physical / Virtual Windows Host
+------------------------------------------------------+
| Host OS + Hypervisor                                 |
|                                                      |
|  +----------------------+  +----------------------+  |
|  | Utility VM A         |  | Utility VM B         |  |
|  | Guest Windows Kernel |  | Guest Windows Kernel |  |
|  |  +----------------+  |  |  +----------------+  |  |
|  |  | Container A    |  |  |  | Container B    |  |  |
|  |  | App + layers   |  |  |  | App + layers   |  |  |
|  |  +----------------+  |  |  +----------------+  |  |
|  +----------------------+  +----------------------+  |
|                                                      |
| Host kernel is separated from container guest kernel |
+------------------------------------------------------+
~~~

This is a conceptual diagram; actual container/utility VM grouping and configuration depend on platform/version.

## 4. How Does Process Isolation Work?

### 4.1. Container Silo

Process isolation uses Windows container mechanisms to create a process silo with boundaries including:

- Process namespace and process lifecycle.
- Registry view and filesystem view.
- Network endpoint/configuration via container networking.
- Job/resource controls and container-specific object visibility.
- User-mode environment assembled from the Windows base image.

These boundaries prevent the container from seeing the host's entire user-mode environment like an ordinary process. However, the container still uses the Windows host kernel and shared driver stack.

### 4.2. Security Consequences of a Shared Kernel

If an attacker exploits a kernel/driver vulnerability or a host-level control path, the risk can break out of the process silo. Consequently, process isolation is not ideal for treating completely untrusted workloads as independent tenants with a kernel boundary.

Necessary controls:

1. Update the Windows host and drivers on a security servicing cadence.
2. Run containers as a least-privilege user.
3. Restrict host mounts, device access, and named pipes.
4. Never run containers from unverified image sources.
5. Restrict host administrative rights and container runtime control privileges.
6. Segregate workloads across host/cluster trust zones when trust levels differ significantly.

### 4.3. Advantages of Process Isolation

- Startup and resource overhead are typically lower than Hyper-V isolation.
- Directly leverages the host kernel and container process model.
- Well-suited for trusted, controlled Windows workloads on the same host.
- Operationally simpler once image/host OS compatibility is verified.

### 4.4. Limitations

- Shares the kernel with the host.
- Tightly coupled to host OS and container image version/build compatibility.
- Creates no dedicated kernel boundary for the workload.
- Host compromise risks affecting multiple containers on the same node.

Microsoft describes Windows Server containers as **not a hostile security boundary**; process-isolated Windows containers should not be used to isolate malicious/untrusted code as though they had a separate kernel. If the threat model assumes attackers actively try to escape the container boundary, evaluate Hyper-V isolation or isolate the workload onto a dedicated VM/host/cluster.

## 5. How Does Hyper-V Isolation Work?

### 5.1. Utility VM

With Hyper-V isolation, Windows runs the container inside a lightweight utility VM. The utility VM provides a dedicated Windows kernel for the container. Host and container guest no longer share a single kernel as in process isolation.

The container still uses image layers and the container lifecycle model; the utility VM adds an extra kernel/hypervisor boundary. This is not a desktop VM that operators log into or administer directly like a conventional Windows Server guest.

### 5.2. Security Benefits

- Separates the container kernel from the host kernel.
- Strengthens inter-workload boundaries compared to process isolation.
- Reduces certain risks from container processes directly exploiting the shared host kernel.
- Can support different host/image OS version combinations per Microsoft's compatibility matrix.
- Useful when running lower-trust workloads on shared infrastructure, if allowed by the threat model and platform.

### 5.3. Hyper-V Isolation Does Not Eliminate Every Risk

Still evaluate:

- Vulnerabilities in the hypervisor/host OS/utility VM kernel.
- Container runtime, HCS, and host integration paths.
- Host volume mounts, shared folders, named pipes, network endpoints.
- Host admin privileges and permissions to create/run Hyper-V-isolated containers.
- Image supply chain, application vulnerabilities, and credentials.
- Side-channel/hardware/virtualization risks per the threat model.

Never describe Hyper-V isolation as "completely secure" or a replacement for patching, least privilege, and network policies.

### 5.4. Cost and Operations

| Factor | Process isolation | Hyper-V isolation |
|---|---|---|
| Kernel | Shares host kernel | Dedicated kernel in utility VM |
| Kernel boundary | Lower | Stronger via hypervisor |
| Startup/resource | Usually lighter | VM/virtualization overhead |
| Host/image compatibility | Requires tighter compatibility match | More flexible per supported matrix |
| Infrastructure | Compatible Windows container host | Requires Hyper-V/hardware virtualization support |
| Multi-tenant untrusted code | Requires caution | Usually preferable if supported |
| Troubleshooting | Container/host process silo | Adds utility VM/hypervisor layer |
| Orchestration | Broadly supported in Windows container workflows | Depends on runtime/orchestrator; not a standard Kubernetes option by default |

## 6. Comparing the Two Modes by Threat Model

### 6.1. Decision Matrix

| Question | Process isolation | Hyper-V isolation |
|---|---|---|
| Is the workload trusted and co-owned with the host? | Usually a reasonable choice | Can be used if a stronger boundary is needed |
| Running plugins or code from untrusted tenants/partners? | Shared-kernel risk warrants high scrutiny | Prioritize evaluating Hyper-V or a separate compute boundary |
| Is flexible host/image OS compatibility needed? | More restricted | May be more flexible within the supported matrix |
| Does the host support Hyper-V virtualization? | Utility VM not required | Prerequisite mandatory |
| Does the cluster orchestrator expose this mode? | Usually supported on Windows nodes | Must verify; never assume Kubernetes Pod spec can select it |
| Is workload highly latency/footprint sensitive? | Usually lighter | Benchmark actual overhead before choosing |

### 6.2. Trust Models

~~~text
Trusted internal service
  -> reviewed image + process isolation may be acceptable
  -> least privilege + patched host + network restrictions

Third-party/untrusted code execution
  -> Hyper-V isolation or separate VM/node/cluster boundary
  -> restricted volumes, egress, identity and host integration

Host management / node agent
  -> separate host security controls
  -> do not treat as an ordinary application container
~~~

### 6.3. Choosing by Blast Radius

If a container is compromised, what can the attacker do next?

- Access only mounted data/volumes?
- Call APIs inside the cluster?
- Steal workload credentials?
- Access host named pipes or runtime controls?
- Exploit the shared kernel/drivers?
- Escape the utility VM via a hypervisor vulnerability?

Assess blast radius before picking an isolation mode. If a workload can mount entire host directories or control the runtime daemon, Hyper-V isolation cannot compensate for overly broad host integration permissions.

## 7. Windows Host and Container Image Compatibility

### 7.1. Why Does Version Compatibility Matter?

A Windows container image holds user-mode components that must be compatible with the Windows kernel running the container. With **process isolation**, the container uses the host kernel, so the host OS build and container image OS version must fall within Microsoft's supported compatibility matrix. An image tag resembling the host version name is insufficient to conclude compatibility.

With **Hyper-V isolation**, the container runs with its own kernel in the utility VM, allowing additional host/image version combinations beyond process isolation. Still, this is not permission to run any image on any host; check the matrix for Windows Server release, LTSC/SAC image lifecycle (if applicable), architecture, and runtime.

### 7.2. Do Not Guess from Tag Names

Windows base images commonly use tags tied to Windows releases, such as **ltsc2022** or **ltsc2025**. Tags help select an image line, yet:

- A tag can point to different image digests after updates.
- A tag alone does not prove host build compatibility for process isolation.
- Windows Server Core and Nano Server have different components/APIs.
- An image may be at a different servicing level than the host.
- Support for each combination depends on the release and current compatibility table.

Pin image digests in production and record image OS version/build alongside host build in release evidence.

### 7.3. Pre-Deploy Decision Matrix

| Check | Process isolation | Hyper-V isolation |
|---|---|---|
| Host OS release/build | Must fall within the image's compatibility matrix | Must be supported as a Hyper-V container host |
| Image OS version | Must match per process-isolation compatibility rules | May differ from host if allowed by matrix |
| Architecture | Must match host/runtime | Must match utility VM/runtime |
| Base image lifecycle | Use an image still receiving servicing | Use an image still receiving servicing |
| Container runtime | Supports Windows containers | Supports Hyper-V isolation on host |
| Virtualization | Utility VM not required | Requires Hyper-V/hardware virtualization support |

### 7.4. Verification Workflow

1. Record the Windows Server product/version/build on the host.
2. Record the container image digest, OS version, architecture, and base image family.
3. Consult the official Windows container version compatibility table.
4. Select process or Hyper-V isolation based on workload trust and supported combinations.
5. Test create/start/health/stop on a canary host matching production configuration.
6. Save output and any HCS/runtime errors.

Never fix compatibility errors by swapping image tags in production or downgrading the host patch level.

## 8. Inspecting Host, Image, and Runtime on Windows

### 8.1. View Windows Host Information

Read-only PowerShell:

~~~powershell
Get-ComputerInfo |
  Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
~~~

Record Windows edition, version, and build. The build number is critical when verifying compatibility.

### 8.2. Inspect Docker Engine

~~~powershell
docker version
docker info --format '{{.OSType}}'
docker info --format '{{.OperatingSystem}}'
~~~

`OSType` must show the daemon is running in Windows container mode if you plan to run Windows images. Docker Desktop can switch between Linux/Windows container modes; on Windows Server hosts, runtime deployments typically differ from workstations. Do not treat Docker Desktop status as evidence for production Windows Server configuration.

### 8.3. Inspect Image OS Metadata

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} / {{.Architecture}} / {{.OsVersion}}'
~~~

This is an example tag; tags must be pinned by digest at release. If fields are missing or output is insufficient, view the full image metadata and registry manifest. Do not infer compatibility solely from `windows/amd64`.

### 8.4. Inspect Selected Container Isolation

~~~powershell
docker inspect CONTAINER_NAME_OR_ID --format '{{.HostConfig.Isolation}}'
~~~

Actual values may be `process`, `hyperv`, or empty/default depending on runtime/API and configuration. When empty, check the daemon default and runtime documentation; never assume a mode without verifying.

### 8.5. Inspect Host Services

~~~powershell
Get-Service vmcompute, hns -ErrorAction SilentlyContinue | Select-Object Name, Status, StartType
~~~

This provides one angle on relevant Windows services; exact names, statuses, and dependencies vary by Windows version/runtime. A `Running` service does not prove security policies or isolation modes are properly enforced.

### 8.6. Evidence to Retain

| Evidence | Used for |
|---|---|
| Host edition/version/build | Compatibility and patch baseline |
| Image digest/`OSVersion`/architecture | Exact image artifact identification |
| Runtime/version/config | Understanding Docker/containerd behavior |
| Inspected isolation mode | Confirming process vs. Hyper-V |
| HCS/HNS events | Investigating create/start/network errors |
| Container user/ACL/mounts | Verifying least privilege |
| Host virtualization capability | Confirming Hyper-V prerequisites |

## 9. Running Windows Containers with Docker Isolation Flags

### 9.1. Specify Process Isolation

~~~powershell
docker run --rm --isolation=process mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
~~~

Illustrative command running a version-read command inside a Windows container. The host must be a Windows container host with a compatible runtime/image combination. Tag `ltsc2022` is illustrative only; replace with an approved image digest/tag matching the host build.

### 9.2. Specify Hyper-V Isolation

~~~powershell
docker run --rm --isolation=hyperv mcr.microsoft.com/windows/servercore:ltsc2022 cmd /c ver
~~~

This command requires a Docker Engine/Windows host supporting Hyper-V isolation and meeting virtualization prerequisites. If the host is a VM, nested virtualization and the cloud instance type must support it per provider. Do not treat startup failures as a reason to disable Hyper-V or lower security controls.

### 9.3. Set Isolation Mode Explicitly

In labs and automation, specify the mode explicitly to avoid relying on daemon defaults. In environments using a default mode, document the configured host/runtime default and verify each workload. A successful run alone does not prove the intended isolation boundary; inspect container configuration and check runtime evidence.

### 9.4. Dockerfile Does Not Determine Isolation Mode

Isolation mode is typically a runtime/host decision, not an attribute automatically fixed by the Dockerfile. The same image can run in process or Hyper-V isolation if supported by the host/runtime. Therefore:

- The build pipeline is responsible for image contents, digest, SBOM, signature, and security metadata.
- Deployment/runtime is responsible for isolation mode, host placement, user, resource limits, mounts, and networking.
- Policy/observability must verify the actually deployed mode.

### 9.5. Do Not Confuse Isolation Mode with Container Privilege

`hyperv` isolation mode does not mean the container runs non-admin. `process` isolation mode does not mean the container runs with host administrator rights. Isolation mode and container user are two independent axes; configure and test both.

## 10. Prerequisites and Limitations of Hyper-V Isolation

### 10.1. Prerequisites

Hyper-V isolation requires virtualization-capable infrastructure:

- Windows host edition/release supporting Windows containers and Hyper-V isolation.
- Hyper-V/hypervisor components installed and configured per Windows release requirements.
- CPU/firmware with virtualization extensions and SLAT enabled per hardware requirements.
- If the Windows host is a VM, the outer hypervisor must support nested virtualization for that configuration.
- If the host is a cloud VM, the instance family/size and cloud provider must support nested virtualization/Hyper-V containers.
- Docker Engine/container runtime must support the selected mode.

Not every Windows VM, cloud VM, or managed Kubernetes node can run Hyper-V-isolated containers.

### 10.2. Check Virtualization Before Deploying

On a lab host, system/hypervisor info can be viewed with:

~~~powershell
systeminfo
Get-ComputerInfo | Select-Object HyperVisorPresent, CsHypervisorPresent
~~~

Fields and output can vary by Windows release/PowerShell. If the host is a VM, also verify nested virtualization configuration in the hypervisor/cloud provider. Output showing a hypervisor present does not automatically confirm all Docker Hyper-V container prerequisites are satisfied.

### 10.3. Do Not Install or Enable Hyper-V in Production Ad Hoc

Enabling the Hyper-V role/feature may require a reboot, change host configuration, affect virtualization workloads, or conflict with how a cloud provider manages compute. Use a change plan, verify the support matrix, maintenance window, and rollback. Never enable the feature via admin command just to test a container.

### 10.4. Resource Planning

Hyper-V isolation adds utility VM overhead:

- Memory overhead and memory reservation.
- CPU scheduling/virtualization overhead.
- Startup latency and image pull/prepare time.
- Storage/cache footprint.
- More complex network paths and diagnostics.

Benchmark actual workloads on canary. Never apply a single fixed overhead number across all Windows versions, images, and hardware.

### 10.5. Failure Modes

A Hyper-V-isolated container can fail to start if:

- The host lacks required virtualization capabilities.
- Hyper-V components or compute services are unavailable.
- Nested virtualization is not exposed to the VM.
- The host/image/runtime combination is unsupported.
- Resource pressure prevents utility VM creation.
- Runtime configuration does not support the mode.

Collect HCS/runtime events and host version before changing configuration. Do not solve this by switching to process isolation if the threat model requires a stronger kernel boundary; if fallback is unavoidable, obtain explicit risk acceptance.

## 11. Least Privilege for Windows Container Processes

### 11.1. Container User Differs from Host Administrator

Windows base images may provide accounts such as:

- **ContainerAdministrator:** account with administrative privileges inside the container environment.
- **ContainerUser:** less-privileged account suited for apps not needing admin.

In-container privileges should not be naively equated to host local administrator rights. However, process-isolated containers still share the host kernel, so reducing in-container privilege does not replace patching and host hardening.

Per Kubernetes Windows guidance, Nano Server images normally default to `ContainerUser`, whereas Server Core images normally default to `ContainerAdministrator`. Do not rely on defaults: declare the user explicitly where runtime/image supports it and verify with an in-container command.

### 11.2. Setting `USER` in Dockerfile

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:/app
COPY . C:/app/
USER ContainerUser
ENTRYPOINT ["C:/app/worker.exe"]
~~~

This is a conceptual example; binary path, base image, OS version, and user support must be verified. Some legacy apps need write access to a directory or registry path; set targeted ACLs on that exact path instead of running the whole process as `ContainerAdministrator`.

### 11.3. Inspect Runtime User

~~~powershell
whoami
whoami /groups
whoami /priv
~~~

Run inside a lab container to identify account, group membership, and privileges. Compare output against application needs; do not trust Dockerfile `USER` alone because the runtime/orchestrator may override it.

### 11.4. Limiting Admin Privileges

- Use `ContainerAdministrator` only for installation/initialization steps that genuinely require it.
- Switch to `ContainerUser` for the application process if compatible.
- Do not grant unnecessary rights to modify services, registry, or system directories.
- Restrict executable search paths and writable directories.
- Separate installer/build stages from the runtime stage whenever possible.
- Audit scheduled tasks, Windows services, and child processes.

### 11.5. Windows and Linux `securityContext` Are Not Identical

Windows containers do not share the Linux model of capabilities, seccomp profiles, and UID/GID. Do not mechanically copy Linux configs like numeric `runAsUser`, capability drops, or read-only rootfs and assume the Windows runtime enforces them similarly. Use controls supported by the Windows container runtime/Kubernetes Windows, such as `runAsUserName`, ACLs, image user, host controls, and corresponding admission policies.

## 12. Filesystem, Volumes, and Host Integration

### 12.1. Container Filesystem

Windows containers have a writable layer and can mount volumes from the host/storage. Mounts form a direct communication channel between the container and the host or data plane. Risk rises when mounting:

- Host system directories.
- Windows configuration/registry-related files.
- Runtime data directories.
- Directories holding application secrets or certificates.
- Shared folders accessed by multiple tenants.

Mount only strictly required directories; apply ACLs by SID/service identity; use read-only if the app only reads.

### 12.2. Bind Mounts Require Least Privilege

Illustrative example:

~~~powershell
docker run --rm --isolation=process --mount type=bind,source=C:\LabData\input,target=C:\input,readonly approved-windows-image@sha256:REPLACE_WITH_DIGEST
~~~

This illustrates host path syntax on Windows; the image digest is synthetic. Ensure the source directory contains only lab data, host ACLs grant no extra access to the container, and the runtime supports the option. Never mount `C:\Windows`, host user profiles, or runtime directories.

### 12.3. Volumes and ACLs

Windows file access is governed by security identifiers (SIDs), access control lists (ACLs), and the process token. Verify:

- Does the container user/SID have read/write permission strictly on the intended path?
- Is the volume mounted read-only or read-write?
- Do host ACLs inherit unintended permissions?
- How is data persisted, backed up, and retained?
- Can one container read another container's/tenant's volume?

Never grant `Everyone: Full Control` to fix access denied errors.

### 12.4. Named Pipes and Runtime Control

Mounting the Docker Engine named pipe (e.g., `\\.\pipe\docker_engine`) or a runtime control endpoint into a container can grant authority to control container lifecycles and host resources. This is a very powerful administrative boundary, not an ordinary volume. Do not expose runtime named pipes to application containers; if automation requires runtime access, isolate it into a dedicated control-plane agent with strict ACLs, identity, and auditing.

### 12.5. Secrets and Certificates

- Never copy passwords, API keys, private keys, or PFX passwords into image layers.
- Use supported secret stores/orchestrator secret integrations.
- Restrict secret mounts/ACLs to only the process needing them.
- Rotate secrets/certificates and audit retrieval.
- Never write secret contents into PowerShell transcripts, build logs, or event logs.
- When using gMSA, never package a domain account password into the image.

## 13. Windows Identity and Group Managed Service Accounts (gMSA)

### 13.1. What Problem Does gMSA Solve?

A Windows workload may need to authenticate to Active Directory domain services. **Group Managed Service Account (gMSA)** lets a service use a domain-managed identity without embedding a static domain account password inside the image. The host/runtime and domain infrastructure participate in supplying credentials per supported configuration.

### 13.2. Components That Must Work Together

- Active Directory with gMSA created/managed and password retrieval rights restricted.
- Windows container host configured to support gMSA per Microsoft guidance.
- Container supplied with the appropriate credential specification.
- Runtime/orchestrator supporting gMSA integration.
- Service inside the container running under the configured identity/credential path.

### 13.3. A Credential Spec Is Not a Password File

A credential specification describes the gMSA identity and domain-related metadata; it should not contain a long-lived password. Protect the file/spec from unauthorized modification, bind it strictly to the intended workload, and manage its lifecycle with the domain/security team.

### 13.4. Kubernetes and gMSA

Windows Pods can use Kubernetes gMSA integration on supported clusters/runtimes. Configure the credential spec and corresponding plugins/features per Kubernetes version/provider. Do not assume a gMSA manifest applies across every managed cluster or Linux node. Check the docs for your Kubernetes distribution and Windows node image.

### 13.5. When gMSA Is Unnecessary

If an application only calls cloud APIs or HTTP services using workload identity/tokens, do not grant a domain identity merely because the container runs Windows. Pick identities according to the resources accessed and least privilege.

## 14. Windows Container Networking and HNS

### 14.1. Host Network Service

Windows container networking is managed via Windows networking components, where **Host Network Service (HNS)** manages network objects/endpoints and integrates with the container runtime. Depending on the platform, Windows containers can use network modes such as NAT, transparent, overlay, or others supported by the runtime/provider.

### 14.2. Network Mode Is Not Isolation Mode

| Concept | Question answered |
|---|---|
| Process/Hyper-V isolation | Does the container share the host kernel or have its own utility VM/kernel? |
| NAT/transparent/overlay network | How does the container endpoint connect to/from the network? |
| Windows Firewall/HNS policy | How are packets filtered at the host/network layer? |
| Kubernetes NetworkPolicy/CNI | By what rules does the policy engine control Pod traffic? |

Switching from process isolation to Hyper-V isolation does not automatically create an egress allowlist. Changing the network mode does not automatically create a kernel boundary either.

### 14.3. Network Boundaries to Evaluate

- Container-to-container on the same host.
- Container-to-container across nodes.
- Container-to-host services.
- Container-to-external networks.
- DNS, proxies, registries, and cloud metadata endpoints.
- Published ports/port mappings and load balancer paths.

### 14.4. Windows Firewall and Cloud Network Controls

Windows Firewall, HNS policies, cloud network security groups, and Kubernetes NetworkPolicy can all sit along the packet path. Identify which control actually enforces each flow and the packet processing order per provider. Never rely on one policy layer to replace all others.

### 14.5. Egress and Host Access

Containers need minimal egress strictly to approved dependencies. Restrict access to host management endpoints, metadata endpoints, and administrative service ports. When a workload must call a Windows host service, use a specific endpoint, appropriate identity/authentication, and auditing; do not open host networking broadly just to avoid errors.

## 15. Windows Containers on Kubernetes

### 15.1. Windows Node Pool

Kubernetes runs Windows containers on Windows worker nodes; Linux Pods require Linux nodes. Workloads need an appropriate node selector:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: windows-worker
  namespace: app-lab
spec:
  nodeSelector:
    kubernetes.io/os: windows
  containers:
    - name: worker
      image: registry.example.invalid/team/windows-worker@sha256:REPLACE_DIGEST
      command: ["powershell.exe", "-NoLogo", "-Command", "Start-Sleep -Seconds 3600"]
      securityContext:
        windowsOptions:
          runAsUserName: "ContainerUser"
  restartPolicy: Never
~~~

This manifest is a learning sample; the image digest is synthetic and the command only keeps the container alive in the lab. Verify Windows base image compatibility with the node pool and Kubernetes/runtime version.

### 15.2. Process Isolation and Kubernetes

Windows container workloads on Kubernetes generally use process-isolated containers per the standard support model of Windows nodes. The standard Kubernetes Pod API provides no portable, general field to request Docker Hyper-V isolation per Pod. Therefore:

- Do not assume the Docker flag `--isolation=hyperv` translates automatically into a Pod setting.
- Current Kubernetes documentation explicitly states Kubernetes **does not support running Windows containers with Hyper-V isolation**; Windows containers in Kubernetes are process-isolated containers.
- If an application strictly requires a Hyper-V kernel boundary, deploy on a supported Windows container host/runtime outside Kubernetes, or isolate the workload onto a separate Windows VM/compute boundary.
- Do not downgrade the isolation mode just to make an application run when the threat model demands kernel separation.

### 15.3. Windows Security Context

Kubernetes Windows workloads support Windows-specific fields, for example:

- `windowsOptions.runAsUserName` to specify the account name.
- `windowsOptions.gmsaCredentialSpecName` or supported credential spec mechanisms to attach gMSA.
- `windowsOptions.hostProcess` for HostProcess containers (a special, high-risk mode).

Field names and support depend on Kubernetes version/provider. Never copy Linux `runAsUser` UIDs, Linux capabilities, or seccomp profiles onto a Windows Pod and conclude they are enforced.

### 15.4. HostProcess Is Not Process Isolation

Windows **HostProcess containers** run processes directly in the host context for node administration rather than inside an ordinary container isolation boundary. They differ fundamentally from Windows process-isolated containers:

| Type | Kernel/context | Purpose |
|---|---|---|
| Process-isolated container | Process silo, shares host kernel | Application container |
| Hyper-V-isolated container | Utility VM with dedicated kernel | Stronger kernel boundary |
| HostProcess container | Process running directly on the host | Node management/agent tasks |

A HostProcess Pod must use the host network namespace by setting `hostNetwork: true`; a Pod can contain only HostProcess containers per current Windows limits. HostProcess containers have no filesystem/process isolation and retain only resource constraints attached to the host user. Pod Security Standards Baseline/Restricted prohibit HostProcess; permit it only in specially governed namespaces/policy profiles. Use strictly for node agents that genuinely need it, restricting RBAC, image, user, namespace, and admission policy. Never use HostProcess to run ordinary applications.

### 15.5. Pod Security Standards and Admission

Admission controls must recognize Windows-specific settings, especially HostProcess. Baseline/Restricted Pod Security Standards have dedicated rules for Windows fields; policy version and Kubernetes version must match. Verify:

- Pods cannot set HostProcess unless the workload is on the allowlist.
- User identity is configured appropriately.
- Images are digest-pinned and verified per release policy.
- Host mounts/named pipes are not granted arbitrarily.
- Workloads schedule only onto the matching trust-zone Windows node pool.

### 15.5.1. Protecting Kubernetes Secrets on Windows Nodes

On Windows nodes, Kubernetes Secret data is written to local node storage in cleartext under current Kubernetes documentation. Therefore:

- Use file ACLs to restrict who can read the Secret storage location.
- Enable volume-level encryption such as BitLocker per the node baseline.
- Restrict host/node access and HostProcess workloads.
- Never write Secret contents to logs or PowerShell transcripts.
- Mount Secrets only into containers/processes that truly need them.

This is a major distinction when comparing Windows nodes against Linux nodes that can use memory-backed filesystems for certain secret volumes.

### 15.6. Container Runtime on Kubernetes

Kubernetes uses CRI-compatible runtimes such as containerd; the Docker CLI on Windows Server does not represent every runtime path in Kubernetes. Docker `--isolation` commands are useful in standalone labs yet do not prove Pods in a cluster use the same runtime configuration. Verify node runtime, CRI config, provider documentation, and runtime evidence.


## 16. Windows Container Images and Supply Chain

### 16.1. Choosing Base Images by Need

| Base image | Characteristics | When to consider |
|---|---|---|
| Windows Server Core | More Windows APIs/components, larger image | .NET Framework apps or broad Windows dependencies |
| Nano Server | More minimal, fewer components/APIs | Workloads compatible with a small footprint |
| Other Windows base/runtime images | Depends on workload and Microsoft servicing model | Choose only when app requires that exact runtime/components |

Do not pick a smaller image if the app forces installing extra components that enlarge the attack surface. Measure actual dependencies, prefer still-supported images, and exclude build/debug tools from the runtime stage.

### 16.2. Least-Privilege Dockerfile Sample

~~~dockerfile
FROM mcr.microsoft.com/windows/servercore:ltsc2022
WORKDIR C:/app
COPY . C:/app/
USER ContainerUser
ENTRYPOINT ["C:/app/worker.exe"]
~~~

This illustrates intent; `COPY` behavior and user support depend on Dockerfile frontend/runtime/version. If custom ACLs are required, set them via an appropriate build step and verify runtime permissions. Pin the base image digest in production instead of relying solely on tags.

### 16.3. Separate Build Stage and Runtime Stage

Do not carry compilers, package manager caches, source trees, test fixtures, CI credentials, or unnecessary diagnostic tools into the runtime image. Multi-stage builds reduce artifacts and limit tools available to an attacker after an exploit.

### 16.4. Do Not Embed Secrets in Images

Avoid these anti-patterns:

~~~dockerfile
# ANTI-PATTERN: do not use in real images.
ENV SERVICE_PASSWORD=plaintext
ARG DOMAIN_PASSWORD=plaintext
COPY service-account.pfx C:/secrets/service-account.pfx
~~~

Image layers may be cached in registries and distributed broadly. Deleting a file in a subsequent layer does not remove data from earlier layers. Use runtime secret injection, a secret store, or gMSA/workload identity as appropriate.

### 16.5. SBOM and Vulnerability Scanning

A Windows image SBOM should describe:

- Base image repository, tag, and immutable digest.
- Windows OS version/build and package/component inventory.
- .NET/VC++ runtimes, application dependencies, and native binaries.
- Installer/package provenance and versions.
- Builder/toolchain and source revision.

Scanners must understand Windows OS package inventories; do not assume a scanner supporting only Linux package managers suffices for Windows Server Core/Nano Server. Triage CVEs by affected component, exploitability, host/image applicability, and patch availability.

### 16.6. Patching the Host and Patching the Image Are Two Separate Tasks

Under process isolation, the container uses the host kernel yet still holds user-mode files in the image. Updating the host kernel does not automatically update every DLL/runtime inside the image. Under Hyper-V isolation, the utility VM kernel and container image also have separate servicing lifecycles. When the base image updates:

1. Rebuild the application from the patched base image.
2. Re-scan the image and SBOM.
3. Run compatibility/integration tests.
4. Sign the new image digest and generate provenance.
5. Roll out via canary and retire old digests per policy.

### 16.7. Registry and Image Verification

Pull only from approved registries, pin digests, verify signatures/provenance per pipeline, scan before deploy, and audit push/pull permissions. Never grant a workload runtime identity registry write access if it only needs to pull images. The same image digest can run under process or Hyper-V isolation; image identity/provenance does not replace the runtime isolation decision.

## 17. Host Hardening and Runtime Protection

### 17.1. The Host Is a Critical Security Boundary

A Windows container host requires:

- Scheduled Windows security updates and driver updates.
- Host protections enabled per organizational baseline.
- Restricted local administrators, remote management, and runtime administration.
- Protected HCS/HNS/container runtime configurations and service accounts.
- Endpoint protection/EDR suited for Windows Server and container workloads.
- Monitoring of disk, memory, CPU, HCS/VM failures, and container restarts.
- No browsers, office workloads, or interactive user tasks running on container hosts.

### 17.2. Separate Host Management from Application Identity

Applications do not need permission to administer Docker/containerd, HCS, or HNS. Only platform agents/operator identities may control the runtime. If an attacker reaches a high-privilege named pipe/daemon API, container boundaries can lose practical meaning.

### 17.3. Monitor Process and Host Behavior

Monitor for:

- Containers created with an isolation mode deviating from baseline.
- Image digest/tag changes outside the release pipeline.
- Processes unexpectedly running under `ContainerAdministrator`.
- New host path/named pipe mounts.
- Containers spawning anomalous child processes/PowerShell scripts.
- New network egress to host management/metadata/external endpoints.
- HCS/HNS/containerd errors, container restart loops, and utility VM failures.
- Host kernel/driver security events and suspicious service modifications.

### 17.4. Event Sources

Windows container troubleshooting/monitoring can leverage:

- Windows Event Viewer logs for Host Compute Service, Host Network Service, Hyper-V, and container runtime.
- Docker Engine/containerd logs per deployed runtime.
- Windows Defender/EDR telemetry and Windows security events.
- HNS network state, endpoint information, and flow/firewall logs.
- Orchestrator events, Pod status, node conditions, and image digests.

Channel/log provider names vary by release. Verify on your specific Windows host and store collection configurations centrally.

### 17.5. Hyper-V Utility VM Observability

With Hyper-V isolation, adding a VM/hypervisor layer can complicate diagnostics. Track resource pressure, utility VM create/start/stop events, host hypervisor health, and container lifecycle. Do not access or modify utility VMs manually outside supported tooling.

### 17.6. Do Not Rely Solely on Container Logs

Attackers or faulty apps can erase/forge logs inside a container. Collect host/runtime/orchestrator events and registry/build provenance outside the container. Synchronize clocks and correlation IDs to link container ID, image digest, host/node, and isolation mode.

## 18. Performance, Capacity, and Availability

### 18.1. Controlled Benchmarking

Compare process and Hyper-V isolation using identical:

- Host OS build and hardware.
- Image digest and application version.
- CPU/memory limits and storage/network settings.
- Workload duration, concurrency, and input data.
- Startup, steady-state throughput, tail latency, and shutdown.

Take multiple measurements and distinguish cold starts from warm images/caches. Never compare two differently built images and attribute the difference to isolation mode.

### 18.2. Capacity Planning

Hyper-V isolation carries utility VM overhead; concurrent container count may hit memory/CPU/virtualization capacity limits before application limits are reached. Reserve headroom for the host OS, runtime, security agents, and bursts. Never set memory limits based solely on a process-isolated baseline.

### 18.3. Availability and Restarts

When utility VM creation or the Hyper-V stack fails, container start/restart can fail. Design:

- Proper health probes/monitoring and restart policies.
- Capacity on other nodes with matching Hyper-V support.
- Image caches and registry availability.
- Drain/maintenance windows and node replacement.
- Failure-domain separation across application replicas.

### 18.4. Never Auto-Fallback to Process Isolation

If a workload requires Hyper-V isolation because it executes untrusted code, never automatically fall back to process isolation when Hyper-V is unavailable. Falling back alters the security boundary. Fail the deployment, raise an alert, and require authorized decision/risk acceptance.

## 19. Safe Practical Exercises (Labs A–J)

> **General Rules:** Perform labs only on authorized Windows Server/container hosts and Kubernetes sandboxes. Use approved images; synthetic digests in the text must be replaced with real lab digests. Never enable the Hyper-V role on production hosts, mount the Docker named pipe, access sensitive host filesystems, or grant real gMSA/domain identities outside exercise scope. If no Hyper-V-capable host exists, mark the corresponding lab `NOT TESTED` rather than switching to process isolation and treating results as equivalent.

### Lab A — Inventory Windows Host and Runtime

**Goal:** Identify the Windows release/build and runtime before running containers.

Read-only commands:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
docker version
docker info --format '{{.OSType}}'
docker info --format '{{.OperatingSystem}}'
Get-Service vmcompute, hns -ErrorAction SilentlyContinue | Select-Object Name, Status
~~~

**Tasks:**

1. Record host edition/version/build.
2. Confirm the daemon runs Windows containers.
3. Record Docker/containerd runtime and version.
4. Check whether HCS/HNS services are present and their status.
5. Explicitly record Hyper-V support as `CONFIRMED`, `NOT AVAILABLE`, or `UNKNOWN`.

**PASS:** Host/runtime inventory recorded; no services or roles toggled in this lab.

### Lab B — Inspect Windows Image OS Metadata

**Goal:** Never select an image solely by tag name.

~~~powershell
docker image inspect mcr.microsoft.com/windows/servercore:ltsc2022 --format '{{.Os}} / {{.Architecture}} / {{.OsVersion}}'
~~~

**Tasks:**

1. Record tag, digest, OS, architecture, and `OSVersion`.
2. Compare against host build in Microsoft's compatibility table.
3. Select a base image family (Server Core or Nano Server) matching application dependencies.
4. Explain how process and Hyper-V isolation differ in kernel compatibility requirements.
5. Record the version matrix source and check date.

**PASS:** Conclusion of compatible/unsupported/unknown with supporting source; do not deploy if undetermined.

### Lab C — Run a Process-Isolated Container on a Lab Host

**Goal:** Observe process isolation on a compatible Windows container host.

~~~powershell
docker run --rm --isolation=process APPROVED_WINDOWS_IMAGE@sha256:LAB_DIGEST cmd /c ver
~~~

**Tasks:**

1. Replace placeholder with an approved lab image digest.
2. Run container and record exit code/output.
3. Create a uniquely named temporary container if needed to inspect before removal.
4. Inspect `HostConfig` isolation mode via runtime inspect.
5. Record host build and image `OSVersion` to correlate results.

**PASS:** Container runs in exact process mode; do not conclude a separate kernel boundary exists.

### Lab D — Check Hyper-V Isolation Prerequisites

**Goal:** Confirm the host meets requirements before trying Hyper-V mode.

**Tasks:**

1. Check host Windows edition/release and Hyper-V container support.
2. Check virtualization/SLAT and hypervisor availability per Microsoft guidance.
3. If the host is a VM, verify nested virtualization with the hypervisor/cloud provider.
4. Confirm Docker/runtime supports Hyper-V isolation.
5. Record capacity/maintenance/rollback requirements.

**PASS:** Clear prerequisite evidence recorded. If no suitable host exists, record `NOT TESTED` and do not install the Hyper-V role yourself.

### Lab E — Compare Runtime Mode and Container User

**Goal:** Separate isolation mode from privilege.

**Tasks:**

1. Run the same image/digest in process mode and Hyper-V mode if the lab host supports both.
2. Use runtime inspect to verify `HostConfig` isolation.
3. Inside the container, run `whoami`, `whoami /groups`, and `whoami /priv`.
4. Compare the active account with Dockerfile `USER`/runtime config.
5. Explicitly document that container user and isolation mode are independent properties.

**PASS:** Evidence for both mode and user; do not infer non-admin solely from Hyper-V isolation.

### Lab F — Review Filesystem Mounts and ACLs

**Goal:** Spot overly broad host integration.

**Tasks:**

1. Review a hypothetical Docker run manifest/task definition containing a bind mount.
2. Classify the mount as read-only/read-write and identify what data it holds.
3. Verify ACL/SID of the host path and container user.
4. Flag sensitive mounts such as Windows system folders, runtime data, user profiles, and secret directories.
5. Rewrite the design to mount only a lab input directory read-only.

**PASS:** No sensitive host paths or runtime named pipes; ACLs scoped strictly to the workload.

### Lab G — Review Windows Pod Security and HostProcess

Given the Windows Pod manifest in Section 15.

**Tasks:**

1. Explain which node pool the Windows `nodeSelector` picks.
2. Identify `runAsUserName` and the image digest in the Pod.
3. Explain why Hyper-V isolation is not selected by a standard field in the Pod API.
4. Review a hypothetical HostProcess manifest and flag host-level risks.
5. Propose an admission policy permitting HostProcess only for approved node agents.

**PASS:** Distinguishes process-isolated Pod, Hyper-V-isolated container, and HostProcess container; creates no HostProcess Pod in the lab.

### Lab H — gMSA Threat Model

**Goal:** Map domain identity boundaries.

**Tasks:**

1. Diagram the flow AD gMSA → credential spec → Windows host/runtime → container process.
2. Identify who is permitted to create/modify gMSA and credential specs.
3. List resources/domain services the workload needs to access.
4. Identify where credential retrieval and domain authentication are audited.
5. Explain why domain passwords/PFX passwords must not be copied into images.

**PASS:** Clear trust flow and owners; uses sandbox/diagram identities, never retrieves real domain credentials.

### Lab I — Review Image Servicing and Supply Chain

**Goal:** Design a release gate for Windows base images.

**Tasks:**

1. Identify base image family, tag, digest, and servicing status.
2. List Windows OS components, .NET/native dependencies, and application binaries in the SBOM.
3. Describe how host patching and image patching maintain separate lifecycles.
4. Design scanning, signature/provenance, compatibility tests, and canary rollout.
5. Define how old digests are retired and unpatched CVEs handled.

**PASS:** Pipeline includes immutable digests, SBOM, vulnerability decisions, signatures, and host/image compatibility evidence.

### Lab J — Tabletop: Process Container Compromised

A worker running under process isolation is exploited. Telemetry shows the process spawning anomalous child processes, accessing a mounted volume, and calling a host service.

**Tasks:**

1. Identify container ID, image digest, host build, isolation mode, and container user.
2. Distinguish in-process-silo behavior from indicators of host/kernel compromise.
3. Gather HCS/HNS/runtime/EDR events and registry provenance.
4. Isolate the workload, revoke credentials, and block network paths per incident plan.
5. Inspect host integrity, driver/OS patch status, and co-located containers on the host.
6. Decide when to rebuild the image, replace the node, or elevate the workload to a Hyper-V/VM boundary.

**Output:** Timeline, evidence, containment, blast radius, and recovery plan. Perform no exploits or container escape attempts.

## 20. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Windows process isolation is a VM." | It is a container process silo sharing the host kernel. |
| "Process isolation has a separate filesystem so the kernel is separate too." | Filesystem/process views are isolated, yet the kernel/driver stack is shared. |
| "Hyper-V isolation is just another name for process isolation." | Hyper-V mode uses a utility VM with its own kernel and hypervisor boundary. |
| "Hyper-V isolation is a full Windows Server VM self-managed by the team." | A utility VM is container-optimized, not a general-purpose desktop/server VM. |
| "Hyper-V isolation eliminates every host attack path." | Hypervisor, HCS, host integrations, volumes, networking, and runtime still need protection. |
| "Hyper-V isolation means the container runs non-admin." | Isolation mode and container user/privilege are two independent axes. |
| "`ContainerAdministrator` is always the host local administrator." | It is privilege inside the container environment; host boundaries and integrations still require assessment. |
| "`ContainerUser` protects against every kernel exploit." | Non-admin reduces process privilege yet does not separate the shared host kernel in process mode. |
| "Host and image versions just need matching tag names." | Match Windows build/`OSVersion`/architecture against the official compatibility matrix. |
| "Hyper-V isolation runs any image on any Windows host." | Only combinations supported by Microsoft/runtime are valid. |
| "Hyper-V isolation needs no hardware virtualization." | Utility VMs require Hyper-V/hardware virtualization support and possibly nested virtualization. |
| "Every cloud VM supports nested virtualization." | Depends on instance family, hypervisor, and provider configuration. |
| "Enabling the Hyper-V role in production is a minor change." | May require a reboot and affect host virtualization; requires a change plan. |
| "Dockerfile decides process vs. Hyper-V mode." | Isolation mode is typically a runtime/host decision. |
| "Docker Desktop behavior represents production Windows Server." | Desktop mode and Windows Server runtime/deployments differ. |
| "Docker `--isolation` flag maps automatically to Kubernetes Pods." | Standard Pod API has no portable field to choose Hyper-V isolation; check runtime/provider. |
| "Windows Kubernetes HostProcess is like a process-isolated container." | HostProcess runs processes directly on the host, with different privileges and risks. |
| "HostProcess is a security-hardening choice for Windows apps." | Use strictly for node management agents genuinely needing host access. |
| "Kubernetes Windows Pods can use Linux UID/capabilities/seccomp like Linux." | Windows uses Windows-specific security context, ACLs, and identity semantics. |
| "gMSA requires copying a domain password into the image." | Credential spec/host integration supplies domain identity via supported mechanisms without embedding passwords. |
| "gMSA is a cloud workload identity." | gMSA serves domain/AD authentication; cloud IAM identity is a separate mechanism. |
| "Mounting the Docker named pipe is like mounting a data folder." | Runtime named pipes can grant sweeping control over the container host/runtime. |
| "Hyper-V isolation makes host mounts harmless." | Shared folders/host paths remain host/data access paths needing restriction. |
| "If the Windows image is patched, the host needs no patches." | Host kernel/drivers and image user-mode components have separate servicing lifecycles. |
| "Host patches automatically update DLLs and app dependencies in images." | Images must be rebuilt and artifacts re-scanned. |
| "Windows Server Core and Nano Server differ only in size." | They differ in components/API compatibility; choose by dependency. |
| "Image tags are immutable." | Tags can move to new digests; production should pin digests. |
| "EDR only needs to run inside the container." | Host/runtime/orchestrator telemetry is critical; agent support varies by vendor. |
| "Container logs suffice to investigate host compromise." | Collect host, HCS/HNS, runtime, EDR, registry, and orchestrator evidence. |
| "Process isolation is always faster for every workload." | Typically lighter, yet must be benchmarked on real host/image/workload. |
| "Hyper-V isolation has a fixed overhead." | Overhead varies with hardware, OS, image, runtime, concurrency, and workload. |
| "If Hyper-V fails to start, auto-fallback to process mode." | Falling back changes the security boundary; fail closed or require approval/risk acceptance. |
| "Windows NAT/overlay network mode is the container isolation mode." | Network mode and kernel isolation are two distinct concepts. |
| "Windows Firewall/HNS automatically protects every Kubernetes Pod." | Identify the policy engine/CNI and actual traffic paths. |
| "Hyper-V isolation replaces network egress restrictions." | Kernel separation does not create a network allowlist. |
| "One container cannot affect another if Hyper-V is active." | Hypervisors strengthen boundaries, yet shared storage/network/runtime/control-plane paths can still create impact. |

## 21. Deployment and Acceptance Checklist

### 21.1. Isolation Mode and Threat Model

- [ ] Identified workload owner, data classification, tenant trust, and code origin.
- [ ] Documented justification for choosing process isolation or Hyper-V isolation.
- [ ] Assessed shared-kernel risk and host blast radius if using process mode.
- [ ] Identified Hyper-V utility VM/hypervisor prerequisites if a separate kernel boundary is needed.
- [ ] Prohibited auto-fallback from Hyper-V to process mode on virtualization failure.
- [ ] Distinguished application containers from Windows HostProcess node agents.
- [ ] Evaluated host/VM/cluster separation if workloads have low trust.

### 21.2. Host/Image/Runtime Compatibility

- [ ] Recorded Windows host edition, release, build, and architecture.
- [ ] Recorded image repository, digest, `OSVersion`, architecture, and base image family.
- [ ] Consulted exact release compatibility matrix for process/Hyper-V isolation.
- [ ] Confirmed runtime/daemon supports selected mode.
- [ ] Confirmed Hyper-V/hardware virtualization/nested virtualization if needed.
- [ ] Confirmed cloud instance/managed node supports corresponding mode.
- [ ] Tested start/health/stop on a canary host matching production configuration.
- [ ] Saved actual isolation mode via runtime inspect or orchestrator evidence.

### 21.3. Least Privilege and Host Integration

- [ ] Run as `ContainerUser` or least-privilege account if compatible with the app.
- [ ] Use `ContainerAdministrator` only in steps strictly needing it.
- [ ] Verified runtime identity with `whoami`/groups/privileges.
- [ ] ACLs on writable paths/registry keys/volumes grant only required access.
- [ ] Never mount host system directories, runtime data, or user profiles.
- [ ] Never expose Docker/containerd named pipes or daemon APIs to app containers.
- [ ] Volumes mounted read-only if the workload only reads.
- [ ] Secrets/certificates injected at runtime with rotation/auditing.
- [ ] gMSA credential specs protected and attached strictly to intended workloads when needed.
- [ ] Never grant domain/cloud identities if the workload does not need them.

### 21.4. Kubernetes Windows Workloads

- [ ] Pods schedule only onto compatible Windows node pools.
- [ ] Windows image OS version matched against node pool build.
- [ ] Windows `securityContext` uses fields supported by runtime/version.
- [ ] Hyper-V isolation support verified independently; not inferred from Docker CLI.
- [ ] HostProcess denied by default and allowed only for approved node agents.
- [ ] HostProcess RBAC, host networking, images, users, and namespaces controlled.
- [ ] gMSA credential spec and integration verified if used.
- [ ] Admission validates image digests, identity, mounts, and Windows-specific settings.

### 21.5. Supply Chain, Host Patching, and Runtime

- [ ] Base image actively serviced by Microsoft.
- [ ] Windows OS components and application dependencies covered by SBOM.
- [ ] Scanner supports Windows image inventory and CVE triage.
- [ ] Host OS/drivers and image user-mode patches have separate plans.
- [ ] Rebuild, scan, sign, and publish new digests after base image updates.
- [ ] Registry push/pull permissions follow least privilege.
- [ ] Runtime/host EDR and HCS/HNS/containerd events collected.
- [ ] Alerts active for isolation mode drift, unexpected admin users, mounts, and network egress.
- [ ] Utility VM resource/start failures monitored when using Hyper-V mode.

### 21.6. Verification and Incident Readiness

- [ ] Positive test confirms container runs in intended mode.
- [ ] Runtime inspect/telemetry confirms mode without relying on ambiguous daemon defaults.
- [ ] Negative test confirms app container cannot access runtime named pipes/out-of-scope host paths.
- [ ] Tested filesystem ACL/volume permissions with the actual runtime user.
- [ ] Benchmarked startup, memory, CPU, throughput, and latency.
- [ ] Canary, node capacity, and rollback plans ready.
- [ ] Runbooks ready for kernel/host compromise, utility VM failure, and image compromise.
- [ ] Know how to isolate workloads, rotate credentials, and replace hosts/nodes when needed.
- [ ] Correlate container ID, image digest, host/node, isolation mode, and timestamps.
- [ ] Incident evidence contains no unnecessary secrets or sensitive data.

## 22. Summary

**Process isolation and Hyper-V isolation are two distinct ways to bound Windows containers: one uses a process silo sharing the host kernel, while the other adds a utility VM with its own kernel.**

1. **Process isolation:** Lightweight and suitable for trusted workloads, yet containers share the kernel/driver stack with the Windows host.
2. **Hyper-V isolation:** Creates a dedicated kernel boundary inside a utility VM, better suited when lower-trust workloads must be separated, yet requires virtualization support and extra resources.
3. **Compatibility:** Host OS build, image `OSVersion`, architecture, runtime, and servicing lifecycle must align within the supported matrix.
4. **Isolation is not privilege:** `ContainerUser`/`ContainerAdministrator`, ACLs, volumes, named pipes, and host integration still require control.
5. **Windows identity:** gMSA serves domain authentication; never embed passwords into images and never confuse gMSA with cloud workload identity.
6. **Kubernetes:** Windows Pods use process isolation; Kubernetes does not support Hyper-V-isolated Windows containers. HostProcess runs processes directly on the host, requires host networking, and lacks filesystem/process isolation.
7. **Supply chain:** Pin image digests, generate SBOMs, scan Windows components, sign artifacts, and rebuild when base images are serviced.
8. **Host protection:** Patch host/drivers, protect HCS/HNS/runtime, restrict runtime administration, and collect host-level telemetry.
9. **Operations:** Benchmark overhead, monitor utility VMs, and never auto-fallback from Hyper-V to process mode when workloads require kernel separation.
10. **Verification:** Record evidence of isolation mode, host/image compatibility, container user, mounts, and network boundaries; execute tests in host/cluster sandboxes.

In **DEVSECOPS_CONTAINER_SECURITY**, the question is not merely "can the container run on Windows?" but **"which kernel is the container using, what boundary stops it from affecting the host or other workloads, is the image compatible and patched, is the runtime granting overly broad host access, and have we verified the actual isolation mode?"**

## Official References

1. [Microsoft Learn — Hyper-V isolation for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/hyperv-container): utility VMs, kernel isolation, and benefits.
2. [Microsoft Learn — Windows container version compatibility](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/version-compatibility): host/image compatibility by Windows release.
3. [Microsoft Learn — Windows container base images](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-base-image): Server Core, Nano Server, and base image selection.
4. [Microsoft Learn — Container security](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-security): Windows container security boundaries and host considerations.
5. [Microsoft Learn — Container storage](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-storage): filesystem, writable layers, and volumes.
6. [Microsoft Learn — Container networking](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/container-networking): Windows container network modes and networking architecture.
7. [Microsoft Learn — Group Managed Service Accounts for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/manage-containers/gmsa-container): gMSA, credential specs, and domain identity.
8. [Kubernetes — Windows containers in Kubernetes](https://kubernetes.io/docs/concepts/windows/intro/): Windows nodes, runtimes, and limitations.
9. [Kubernetes — Windows workloads](https://kubernetes.io/docs/concepts/windows/user-guide/): Windows-specific workload configuration.
10. [Kubernetes — Windows HostProcess containers](https://kubernetes.io/docs/concepts/windows/intro/#windows-hostprocess-containers): HostProcess semantics and node-level use cases.
11. [Kubernetes — Configure gMSA for Windows Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-gmsa/): Kubernetes gMSA integration.
12. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): admission policies and Windows-specific constraints.
13. [Microsoft Learn — Windows Server containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/): Windows container platform overview and operations.
14. [Kubernetes — Security for Windows nodes](https://kubernetes.io/docs/concepts/security/windows-security/): Windows Secret storage, file ACLs, BitLocker, `ContainerUser`/`ContainerAdministrator`, and Windows security context.
15. [Kubernetes — Create a Windows HostProcess Pod](https://kubernetes.io/docs/tasks/configure-pod-container/create-hostprocess-pod/): HostProcess requirements, `hostNetwork`, supported users, and limitations.
16. [Microsoft Learn — Windows container networking overview](https://learn.microsoft.com/en-us/windows-server/networking/sdn/technologies/containers/container-networking-overview): Windows Server and Hyper-V container network boundaries.
17. [Microsoft Learn — Network isolation and security for Windows containers](https://learn.microsoft.com/en-us/virtualization/windowscontainers/container-networking/network-isolation-security): Windows Firewall/VFP behavior and Hyper-V container networking.
18. [Microsoft Learn — Upgrade Windows containers to a new OS version](https://learn.microsoft.com/en-us/virtualization/windowscontainers/deploy-containers/upgrade-windows-containers): host and image upgrade lifecycle.

> **Applicability Limits:** Windows host/image compatibility, Hyper-V prerequisites, containerd/Docker support, Windows Kubernetes security fields, HostProcess behavior, and gMSA integration vary by Windows Server release, Kubernetes version, runtime, and cloud provider. Commands/image tags/manifests in this lesson are lab examples, not universal production configs. Before deploying, check exact-version Microsoft/Kubernetes documentation, use approved image digests, verify actual host build and isolation mode, test on canary, and maintain rollback. **Never enable Hyper-V on production, mount runtime named pipes, or downgrade Hyper-V isolation to process isolation to bypass errors.**
