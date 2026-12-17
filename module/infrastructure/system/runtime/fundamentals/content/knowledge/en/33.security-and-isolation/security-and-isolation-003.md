# Isolation Using Processes, Namespaces, and Sandboxes

## 1. Why Is Process Isolation Needed?

A system typically runs multiple components concurrently: servers receiving requests, workers processing jobs, plugins extending functionality, data converters, and auxiliary tools. If one component has a bug or is exploited, it can affect the data, resources, or operation of other components unless protective boundaries are properly designed.

The operating system provides process boundaries to separate address spaces and execution state. Mechanisms such as credentials, access permissions, namespaces, resource controls, and syscall filtering can narrow the resources a process can see or use. A sandbox combines multiple mechanisms to limit impact when a program is untrusted or at risk of exploitation.

This lesson belongs to the **Security and Isolation** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independently of programming languages. Runtime in this module refers to the runtime of **programs and software in general**, not belonging to any single programming language.

**Main idea:** a process is an important execution boundary, but it is not automatically a complete sandbox. Memory isolation, identity, permissions, resources, filesystem, network, IPC, and system calls must be combined according to the threat model.

## 2. What Is Process Isolation?

**Process isolation** is the operating system managing each process as an execution unit with its own address space, state, and access permissions according to OS rules.

A process typically has:

- Its own virtual address space.
- Thread register state and execution contexts.
- Security identity and credentials.
- A set of handles/file descriptors owned by or granted to the process.
- Environment, working directory, and process state.
- Resource limits and access policies applied to the process.

The kernel controls transitions between user mode and kernel mode, manages memory mappings, and checks permissions for protected resource operations.

### What Does This Boundary Protect?

Normally, one process cannot arbitrarily read or write the virtual memory of another process. To communicate or share data, they must use OS-permitted mechanisms such as pipes, sockets, shared memory, files, or IPC APIs.

However, processes still share the kernel, devices, filesystem, network stack, and many host-wide resources. A process's access rights can be broad if it runs with powerful credentials or capabilities.

## 3. A Process Boundary Is Not Synonymous with a Sandbox

A process boundary provides a baseline level of isolation, yet a process can still:

- Read files its credentials permit it to read.
- Open network connections if policy permits.
- Spawn child processes unless restricted.
- Invoke system calls allowed by the OS.
- Use granted devices or IPC endpoints.
- Consume CPU, memory, handles, and I/O within available limits.

If a process runs under an administrative account, it may be able to affect many other components. If a process is given secrets, mounts, or host sockets, it can access those resources even though address spaces are separated.

A **sandbox** is an intentional isolation configuration: granting only the permissions and resources needed by the workload, restricting communication channels, and controlling the amount of resources it can consume.

## 4. Concepts to Distinguish

| Mechanism | Primary role |
| --- | --- |
| Process isolation | Separates address space and execution context |
| Credentials / security principal | Identifies the identity under which the process acts |
| Access control | Decides which resources the process may access |
| Namespace | Creates a distinct view of certain system resources |
| Resource control | Limits or allocates CPU, memory, processes, I/O |
| Syscall filtering | Restricts the system calls a process can make |
| Security policy / MAC | Enforces additional policy by process and resource type |
| Sandbox | Combines layers to constrain behavior and impact |

These mechanisms solve different problems. Namespaces do not replace access permissions; cgroups do not replace syscall filters; syscall filters do not replace filesystem policies.

## 5. Separate Address Spaces

Each process has its own virtual address space under the OS model. A virtual address used by process A does not inherently point to the same physical region as an address with the same value in process B.

The Memory Management Unit (MMU) and page tables handle mapping virtual addresses to physical pages or backing regions. The kernel controls mappings and permissions such as read, write, and execute.

### Security Benefits

- Prevents unauthorized direct memory access between processes.
- Allows each process to have its own layout and mappings.
- Enables guard pages or memory protection to detect errors.
- Supports controlled shared memory when communication is needed.

### Limitations

Processes can still share pages via shared memory, file mappings, or OS-granted mechanisms. Vulnerabilities in the kernel, drivers, or high-privilege debug/ptrace mechanisms can weaken this boundary.

## 6. User Mode and Kernel Mode

CPUs and operating systems typically distinguish execution levels:

- **User mode:** application code runs with restricted privileges.
- **Kernel mode:** the kernel and certain privileged components perform system management operations.

Applications ask the kernel to perform protected operations through system calls or equivalent mechanisms. The kernel checks arguments, permissions, and state before operating on resources.

Sandboxes typically aim to reduce the operations a process can ask the kernel to perform while restricting the resources the kernel lets the process access.

## 7. Credentials and Security Principals

The OS needs to know under which identity a process is acting. Depending on the platform, identities may include:

- User ID and group ID.
- Supplementary groups.
- Security tokens and SIDs.
- Integrity levels.
- Privileges or capabilities.
- Application identity or sandbox profile.

Identity affects permissions to read/write files, open sockets, send signals, access IPC, control other processes, and use devices.

A process may contain multiple threads, which typically share the process's security context under the OS model. Some platforms also have impersonation or thread tokens, so specific APIs must be understood properly.

## 8. UID, GID, and Supplementary Groups

On Unix-like OSes, UID identifies the user, GID identifies the primary group, and supplementary groups add additional groups of which the process is a member.

Traditional file access permissions may evaluate:

- File owner.
- Owning group.
- Read/write/execute permissions.
- ACLs if supported by the filesystem.

A process with an unprivileged UID can still access group-owned files if supplementary groups permit it. Therefore, changing UID alone while leaving inappropriate groups can retain unintended permissions.

### Principles

- Use a dedicated user for the workload.
- Add only groups that are strictly needed.
- Check UID/GID mappings when using user namespaces.
- Do not assume UID 0 inside a namespace is always root on the host.

## 9. Privileges and Capabilities

Some operating systems have special privileges or split administrative authority into smaller capabilities.

On Linux, capabilities separate part of the authority formerly tied to root into distinct privilege sets. For example, certain capabilities relate to network administration, changing ownership, or managing namespaces.

### Why Do Capabilities Matter?

A process may need a special privilege during initialization without needing to keep it for its entire lifetime. It can perform the necessary setup and then drop capabilities that are no longer needed.

Broad capabilities should not be retained merely to avoid redesigning a setup step. In particular, some capabilities are very broad and can open multiple paths to affect the host.

## 10. Least Privilege

**Least privilege** is the principle of granting a process only the permissions necessary to accomplish its task.

Applying this principle:

- Run services under dedicated accounts instead of administrative accounts.
- Mount only necessary directories.
- Grant read/write permissions only on the exact data locations needed.
- Open network access only to required endpoints.
- Grant only necessary device handles.
- Drop unnecessary capabilities and privileges.
- Limit syscalls and resource budgets.

If the process is exploited, lower privileges help limit the scope of damage.

## 11. DAC and MAC

Two common access control models:

- **Discretionary Access Control (DAC):** permissions are decided based on owner, group, ACLs, or rules set by the resource owner/administrator.
- **Mandatory Access Control (MAC):** centralized or label-based policies govern interactions, not solely ordinary owner permissions.

A process may bypass DAC for certain resources using administrative privileges and still be blocked by MAC policy. Conversely, MAC policy does not automatically replace all basic file/handle permissions.

For example, on Linux, SELinux and AppArmor can add policy restrictions to processes. Other platforms have ACLs, integrity levels, sandbox profiles, or similar mechanisms.

## 12. What Is a Namespace?

A **namespace** creates a separate view of a category of system resources for a group of processes. Processes in one namespace can see a different set of resources or identifiers than processes in another namespace.

On Linux, common namespace types include:

- Mount namespace.
- PID namespace.
- Network namespace.
- IPC namespace.
- UTS namespace.
- User namespace.
- Cgroup namespace.
- Time namespace.

Namespaces are a Linux kernel mechanism; other OSes may provide similar isolation mechanisms without necessarily using the same names or semantics.

### Namespaces Do Not Automatically Enforce Permissions

Creating a namespace does not mean a process is automatically blocked from all external resources. Proper mappings, mounts, permissions, capabilities, and policies must be configured. A process in a network namespace can still have network connectivity if the host configures interfaces/routes for it.

## 13. Mount Namespace

A mount namespace provides a separate mount table for a process group. Processes in the namespace can see a different filesystem tree depending on how mounts are configured.

Uses:

- Create a dedicated root filesystem for a workload.
- Mount only needed directories.
- Mount data read-only.
- Hide unnecessary mounts.
- Separate the workload's mounts from the host mount table.

### Attributes to Consider

- Read-only or read-write.
- nodev: disallow interpreting device nodes on that mount.
- nosuid: ignore set-user-ID/set-group-ID effects per mount semantics.
- noexec: restrict executing files from that mount per platform semantics.
- Mount propagation: control whether mount changes propagate to other namespaces.

Merely creating a mount namespace without configuring the filesystem tree and access permissions is insufficient to create a secure filesystem sandbox.

## 14. PID Namespace

A PID namespace creates a separate view of process IDs. Processes in the namespace can see a different PID hierarchy from the PIDs visible on the host.

Benefits:

- A workload can have its own PID 1 inside the namespace.
- Processes in the namespace cannot easily see processes in other namespaces through ordinary PID interfaces.
- A group of processes can be managed as an isolated environment.

### Role of PID 1

The first process in a PID namespace has a special role in receiving and handling signals, as well as reaping orphaned child processes according to system semantics. If PID 1 does not handle child processes properly, zombie processes can accumulate or termination signals may not be handled as intended.

A PID namespace does not by itself replace all process controls. Signal sending, ptrace, and parent/child relationships still involve credentials and policies.

## 15. Network Namespace

A network namespace provides a separate network stack and network view on Linux:

- Network interfaces.
- IP addresses.
- Routing table.
- Firewall/network rules scoped to the namespace.
- Port space.
- Certain network protocol states.

A workload can have its own loopback and an interface connected to the host via a veth pair or bridge.

### A Namespace Is Not a Network Policy

A network namespace isolates the network stack, but if connected externally the process can still send/receive traffic. Appropriate firewalls, routing, egress policies, DNS policies, and endpoint restrictions are needed.

If a workload must have no network access, ensure no interfaces/routes or other communication paths leading outside are granted.

## 16. IPC Namespace and Communication Mechanisms

An IPC namespace isolates certain system IPC objects, such as System V IPC and POSIX message queues on Linux.

However, not all communication mechanisms are automatically isolated by an IPC namespace alone:

- Unix domain sockets in the filesystem.
- Inherited pipes or file descriptors.
- File-backed shared memory mappings.
- TCP sockets.
- Named pipes or object handles on other OSes.
- External message brokers or services.

Review all communication paths available to a process, not just a single namespace.

## 17. UTS, User, Cgroup, and Time Namespaces

Other namespaces have distinct purposes:

- **UTS namespace:** provides separate hostname/domain name within a Linux environment.
- **User namespace:** maps UIDs/GIDs inside the namespace to UIDs/GIDs outside; root inside can be restricted relative to the host.
- **Cgroup namespace:** creates a separate view of the cgroup hierarchy.
- **Time namespace:** provides offsets for certain clocks scoped to the namespace as supported by the kernel.

They do not replace one another. For example, a cgroup namespace only changes the view of cgroups; actual CPU/memory limits are still determined by cgroup controls and host configuration.

## 18. Combining Namespaces

A Linux sandbox typically combines multiple namespaces to create an environment with an isolated view:

~~~text
Sandboxed process group
    |
    +--> User namespace
    |      UID/GID mapping
    |
    +--> Mount namespace
    |      restricted filesystem view
    |
    +--> PID namespace
    |      private process tree
    |
    +--> Network namespace
    |      isolated network stack
    |
    +--> IPC / UTS namespace
           scoped IPC and hostname
~~~

Which namespaces to enable depends on the workload. Creating too many namespaces without clear policies can increase complexity without correspondingly increasing protection.

## 19. Cgroups and Resource Control

Namespaces adjust the view of resources; **control groups (cgroups)** on Linux organize processes into groups and apply resource accounting/limits.

Common control types:

- CPU time or CPU weight/quota.
- Memory usage and memory pressure.
- Process/thread count via the PID controller.
- I/O bandwidth or IOPS.
- Other resources depending on the kernel/controller.

A cgroup is not a namespace and does not by itself create filesystem/network isolation. It primarily helps manage, measure, and bound resource consumption.

### Why Is Resource Control Needed?

An exploited process can spawn many threads, allocate memory, or spin in CPU loops. Cgroups and process limits help reduce the risk of one workload exhausting resources across the entire host.

## 20. Process-Level Resource Limits

In addition to cgroups, the OS can provide per-process or per-user limits:

- Maximum open files/handles.
- Maximum process/thread count.
- Stack size.
- Address space or memory limits per platform.
- Core dump size.
- Locked memory.
- CPU time or file size.

On Unix-like OSes, several limits are configured via resource limit APIs. Windows provides Job Objects and corresponding process/resource management mechanisms.

Limits must be tuned to the workload. Too low can cause a service to fail under normal load; too high may fail to protect the host during an incident.

## 21. Syscall Filtering

User-space processes typically need system calls to ask the kernel to perform operations. **Syscall filtering** restricts the set of system calls or conditions a process is permitted to use.

On Linux, seccomp can use filters to allow, deny, log, or apply other actions to syscalls according to policy.

### Why Filter Syscalls?

- Reduce the kernel attack surface.
- Block operations unnecessary for the workload.
- Restrict certain paths to create namespaces, mounts, processes, or access resources.
- Detect behavior inconsistent with the application's contract.

Filters must be designed around the syscalls the workload actually needs. Blocking carelessly can prevent the program from starting or cause failures on rare code paths.

## 22. Syscall Filters Do Not Replace Access Control

An allowed syscall can still fail due to permissions, paths, credentials, or policy. Conversely, restricting file permissions alone does not stop a process from invoking other unnecessary syscalls.

Defense-in-depth can combine:

- Credentials and capabilities.
- Namespaces.
- Filesystem permissions and mount policies.
- Syscall filters.
- MAC policies.
- Resource limits.

Do not treat seccomp as a complete filesystem sandbox. Filters must also account for syscall multiplexing, ABI/architecture differences, and indirect paths through helpers/libraries.

## 23. MAC Policies and Sandbox Profiles

A MAC policy can restrict a process by profile or label:

- Accessible file paths or object types.
- Permitted network operations.
- Permitted IPC endpoints.
- Execution or module-loading rights.
- Device usage rights.
- Specific kernel or OS service actions.

Examples:

- SELinux applies labels and policies to processes/resources.
- AppArmor attaches profiles restricting behavior per policy.
- Windows provides AppContainer, restricted tokens, integrity levels, and ACLs.
- macOS provides sandbox profiles and per-application entitlements.

Names and granularity vary by OS. Use the platform's official policy engine and test on the actual deployment version.

## 24. Filesystem Sandbox

A filesystem sandbox restricts which files/directories a process can see or access.

Implementation approaches may include:

- Dedicated root filesystem.
- Mount namespace with a selected set of mounts.
- Read-only root filesystem.
- Writable directories granted only for data needing writes.
- ACLs/permissions or MAC policies.
- A file broker API so the process asks the host to open resources instead of accessing them directly.

### Changing the Root Directory Alone Is Not Enough

A chroot-style root directory can alter path resolution, but does not by itself create a complete security boundary. Special privileges, already-open file descriptors, exposed mounts, kernel interfaces, and IPC channels can allow unintended access.

A filesystem sandbox requires combining appropriate namespaces, permissions, capabilities, and policies.

## 25. Network Sandbox

A network sandbox restricts a process's communication capabilities:

- No network interface or loopback only.
- Allow only specific subnets/endpoints.
- Allow only outbound or inbound as required.
- Block unauthorized DNS or proxies.
- Restrict ports and protocols.
- Track traffic by workload identity.

A network namespace can create an isolated network stack, but firewall/routing policies determine where traffic can travel. A process without its own network namespace can still be restricted via firewalls or sandbox profiles.

## 26. IPC and Handle Inheritance

A child process can inherit file descriptors, handles, or environment variables from its parent process. Without control, a sandboxed process may inadvertently receive:

- Open file handles with broad permissions.
- Sockets connected to internal services.
- Pipes capable of controlling the parent process.
- Secrets in environment variables.
- Directory handles permitting filesystem access outside the sandbox.
- Device handles or privileged tokens.

### Allocation Rules

- Pass only required handles.
- Close unnecessary descriptors/handles before exec or launching the child.
- Use close-on-exec or equivalent mechanisms.
- Do not inherit broad tokens/credentials when unnecessary.
- Use IPC protocols with authentication and data validation.

Even a tight sandbox can have its purpose defeated if the process is pre-handed an overly privileged handle.

## 27. Launching a Process in a Sandbox

A secure launch sequence typically involves these groups of steps:

1. Determine the resource budget and attach the process to a resource-management group.
2. Create required namespaces or sandbox contexts.
3. Configure filesystem view, network, and IPC.
4. Prepare the working directory, environment, and allowed inheritable handles.
5. Configure credentials, group mappings, and minimal capabilities.
6. Apply resource limits, syscall filters, and security policies.
7. Switch to the final identity/privileges.
8. Launch the verified executable.
9. Monitor the process, child processes, and resource usage.

The exact ordering depends on the OS and mechanisms used. Some setup steps require elevated privileges and must occur before dropping privileges; avoid letting the child run the workload before all mandatory policies take effect.

## 28. no_new_privs and Dropping Privileges Before Exec

On Linux, the no_new_privs flag prevents execve from granting additional privileges through mechanisms such as set-user-ID/set-group-ID or file capabilities. It is commonly used alongside seccomp and sandbox policies.

Dropping privileges may include:

- Dropping unnecessary supplementary groups.
- Switching UID/GID to the workload user.
- Removing capabilities from effective/permitted/inheritable sets as required.
- Retaining no privileged file descriptors.
- Disallowing privilege gain across exec.

These steps must be understood in light of Linux semantics and actual configuration; no single flag alone guarantees a process is fully sandboxed.

## 29. Container Isolation

Containers typically combine:

- Namespaces to separate resource views.
- Cgroups for resource accounting and limits.
- Filesystem image/root filesystem.
- Capabilities and credentials.
- Syscall filters.
- MAC policies and network policies.

Containers typically share the host kernel. Thus, container isolation relies on the kernel boundary and runtime/container engine configuration.

### A Container Is Not a System VM

Containers generally isolate processes and user-space filesystems, but do not have a separate guest kernel. A system VM runs a guest OS on virtual hardware and has a hypervisor boundary between guest and host.

Containers can be well-suited for many workloads, but threat models requiring defense against kernel compromise may need a stronger boundary such as a VM or specialized sandbox.

## 30. Process Sandbox vs. VM Sandbox

| Criterion | Process/container sandbox | System VM |
| --- | --- | --- |
| Kernel | Usually shares host kernel | Has its own guest kernel |
| Memory isolation | Process address space and OS policies | Guest memory managed by hypervisor |
| Resources | Namespaces, cgroups, ACLs, syscall filters | Virtual CPU, memory, devices, and hypervisor policies |
| Overhead | Generally lower | Generally higher |
| Security boundary | Strongly depends on host kernel | Adds hypervisor/virtual hardware boundary |
| Primary risks | Kernel attack surface and permission config | Hypervisor/device emulation and guest-host interfaces |

No model is completely secure. Choose based on workload trustworthiness, resource-sharing level, operability, and the impact if a guest/process is compromised.

## 31. Threat Model for Sandboxes

Before designing a sandbox, determine:

- Is the workload trusted?
- Which inputs can an attacker control?
- Can arbitrary code be executed?
- Which data is the protection target?
- Is protection needed for the host, other processes, or only in-application data?
- Does the workload require network, filesystem writes, or device access?
- Are child processes, JIT, or native code permitted?
- If the sandbox is escaped, what is the maximum impact?

The threat model dictates which namespaces, syscall filters, MAC, VMs, network egress policies, or brokers are required. Do not add mechanisms merely because they are popular without knowing which assets they protect.

## 32. Attack Surface and Sandbox Escape Paths

A sandbox can be weakened through:

- Kernel, driver, or hypervisor vulnerabilities.
- Permitted syscalls or ioctls that handle input unsafely.
- Exposed mounts or file descriptors outside the sandbox.
- Overly broad capabilities or credentials.
- Unauthenticated IPC endpoints.
- Sockets connecting to the control plane or metadata services.
- Overly permissive device passthrough.
- Runtime helpers running with elevated privileges.
- Misconfigured mount propagation or namespaces.
- Race conditions during sandbox setup.

An escape is often not a single bug. Frequently, a process abuses a minor granted permission to reach a helper or resource with broader privileges.

## 33. TOCTOU and Setup Races

**Time-of-check to time-of-use (TOCTOU)** occurs when a program checks a condition, but the object or state changes before use.

For example, a launcher checks a path in the filesystem and then opens it again by path string. If another component can swap a symlink or directory between the two steps, the launcher may open the wrong resource.

Risk-reduction measures:

- Use open file descriptors/handles instead of re-resolving paths when APIs support it.
- Restrict write permissions on parent directories.
- Set up namespaces and mounts before running the workload.
- Prevent the child from executing before policies are complete.
- Use symlink/reparse-point-safe APIs for the platform.
- Re-verify object identity when needed.

## 34. Protecting Secrets and Sensitive Data

A sandbox should avoid supplying sensitive data beyond what is needed:

- Do not pass the entire host environment.
- Do not mount credential directories if the workload does not need them.
- Do not arbitrarily pass administrative sockets or Docker/container engine sockets.
- Do not share SSH agents, cloud credentials, or private keys unnecessarily.
- Do not log secrets into logs, crash dumps, or command lines.
- Use a secret broker with appropriate permissions and lifetimes.

A sandboxed process does not mean data provided to it is safe. If secrets are mounted or passed in, the process can still read and exfiltrate them over any permitted channel.

## 35. Resource Limits to Mitigate DoS

A sandbox must restrict both access rights and consumption levels:

- CPU quota or CPU time limit.
- Memory limit.
- PID/thread limit.
- File descriptor/handle limit.
- Disk quota and I/O rate.
- Network bandwidth or connection limit.
- Queue size and request concurrency.
- Execution deadline and watchdog.

A process without permission to read host data can still cause harm by exhausting CPU, memory, or disk. Resource isolation is an essential part of a sandbox.

### Limits Require Monitoring

Limits set too low can cause legitimate workloads to fail. Limits set too high fail to protect the host. Measure normal usage, set headroom, and test adversarial workloads.

## 36. Lifecycle, Child Processes, and Cleanup

A sandbox often needs to manage child processes as well:

- Track the process tree or job group.
- Disallow spawning children if unnecessary.
- Send termination signals with a timeout.
- Collect exit statuses.
- Reap child processes.
- Close pipes, sockets, and handles.
- Cancel timers and event registrations.
- Clean up temporary files and mounts according to ownership.

If only the parent process is monitored while child processes are overlooked, a workload may leave background processes running after the session ends.

### Graceful Termination and Force Kill

Allow time for the workload to stop cleanly and clean up. If the deadline expires, the supervisor can force-terminate per policy. Afterward, still verify the entire process group and all resources have been reclaimed.

## 37. Sandbox Observability and Auditing

For operations, record:

- Workload identity and sandbox profile/version.
- UID/GID or security principal.
- Applied namespaces/cgroups.
- Denied syscalls and policy decisions.
- File/network/device accesses as needed.
- Resource usage and quota events.
- Process tree, exit codes, and termination reasons.
- Sandbox startup failures or policy load failures.

Logs should avoid containing secrets or sensitive data. Do not log every syscall/file access continuously in full detail if overhead and log volume are excessive; use audit events, sampling, or alerts according to policy.

## 38. Testing Sandboxes

Do not test only that the application runs. Also test that unauthorized actions are denied:

### Functional Tests

- Workload reads/writes only granted directories.
- Network reaches only required endpoints.
- IPC and device accesses work per contract.
- Process can shut down and clean up properly.

### Negative/Security Tests

- Reading files outside the permitted root must fail.
- Accessing ungranted host credentials must fail.
- Creating new namespaces or mounts outside policy must be blocked.
- Calling disallowed syscalls must be denied.
- Spawning too many processes/threads must hit the limit.
- Exceeding memory/CPU quotas must be controlled.
- Network egress outside the allowlist must fail.

### Lifecycle Tests

- Parent crash.
- Orphaned child processes.
- Timeouts and cancellation.
- Workload restart.
- Policy reload.
- Cleanup after force termination.

Tests must run on the exact kernel/OS/runtime version planned for deployment because semantics and feature support may differ.

## 39. Comprehensive Example: Running an Untrusted File Processor

Suppose a service receives files from users and invokes a worker to parse the format. The worker may have parser bugs or be exploited, so it must not have access to the entire host.

A sandbox can be designed as follows:

| Component | Policy |
| --- | --- |
| Identity | Dedicated user, no administrative privileges |
| Filesystem | Minimal root filesystem; read-only input; dedicated output directory |
| Mounts | No home directory, credentials, or administrative sockets mounted |
| PID | Isolated process tree; supervisor manages children |
| Network | No network if parser doesn't need it; otherwise endpoint allowlist |
| IPC | Only pipes/sockets granted for the current request |
| Syscalls | Allow only required syscall subset per tested profile |
| Security policy | MAC profile or sandbox policy restricting files/devices |
| Resources | Bounded CPU, memory, PIDs, file handles, output size, and deadline |
| Lifecycle | Timeout, terminate process group, and clean up temporary files |

### Processing Flow

1. Service receives the file and checks preliminary size.
2. Launcher creates the sandbox context and resource budget.
3. Input is provided read-only; output is directed into a dedicated directory.
4. Worker runs with minimal identity and capabilities.
5. Syscall/network/filesystem policies are applied before processing data.
6. Supervisor monitors time, memory, process tree, and exit status.
7. Upon completion or timeout, the supervisor reaps the worker and checks output.
8. Service accepts output only after format and size validation.

If the worker is exploited, the sandbox helps bound accessible resources and assets. It does not eliminate all risk from kernel vulnerabilities or data the service actively provides to the worker.

## 40. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A process with its own address space is a complete sandbox." | The process can still access files, network, IPC, and system calls according to granted permissions. |
| "Namespaces automatically block all external access." | Namespaces change resource views; permissions, mounts, routing, and policies still need configuration. |
| "Cgroups are namespaces." | Cgroups primarily perform resource accounting and limiting; namespaces create isolated views. |
| "User namespaces turn container root into host root." | UID mappings can restrict inner root privileges; verify actual mappings/capabilities. |
| "A network namespace means no Internet." | Interfaces/routes can be attached; firewalls and egress policies govern traffic. |
| "Chroot is a complete security sandbox." | Chroot only alters root path resolution and does not block all access paths. |
| "Seccomp replaces filesystem permissions." | Syscall filters and access control address different layers. |
| "Containers have their own kernels." | Containers generally share the host kernel; system VMs have separate guest kernels. |
| "Blocking file access alone is sufficient." | A process can still abuse network, IPC, devices, syscalls, or CPU/memory resources. |
| "No network access means data cannot leak." | Data can leave via IPC, output files, logs, or granted handles. |
| "When the parent process exits, all children stop cleanly." | Process group management, reaping, and policy-based force termination are needed. |
| "Sandboxes eliminate all vulnerabilities." | Sandboxes reduce impact; kernels, hypervisors, and configurations can still have bugs. |

## 41. Self-Check

**Question 1.** What does process isolation protect, and what does it not protect on its own?

**Question 2.** Why can a process running under an administrative account still cause major impact despite having its own address space?

**Question 3.** How do namespaces differ from cgroups in purpose?

**Question 4.** Why must a mount namespace be accompanied by permissions and mount policies?

**Question 5.** How do user namespaces help reduce host privileges?

**Question 6.** Why does a network namespace not guarantee a process cannot access the Internet?

**Question 7.** How do seccomp and MAC policies complement each other?

**Question 8.** Why is chroot not a complete sandbox?

**Question 9.** Why must CPU, memory, and PIDs be limited alongside access permissions?

**Question 10.** Which resources should be granted to an untrusted file-processing worker, and what should be denied?

### Suggested Answers

1. Process isolation separates address spaces and execution contexts; file, network, IPC, syscall, device, and resource usage permissions still require separate controls.
2. Administrative credentials/capabilities can allow accessing many host resources; an isolated address space does not restrict kernel-granted privileges.
3. Namespaces create isolated views of resources; cgroups perform accounting and limit resource consumption.
4. A namespace only separates the mount table; read-only mounts, permissions, capabilities, and policies determine what a process can access or modify.
5. User namespaces map inner UIDs/GIDs to outer identities; root inside the namespace may hold no root privileges on the host if mappings and capabilities are configured properly.
6. Because the namespace can be connected to external interfaces/routes; egress policies or omitting connectivity paths are required.
7. Seccomp restricts system calls; MAC policies restrict resource interactions by profile/label. Combining them reduces attack surface across multiple layers.
8. Chroot changes root path resolution but does not automatically address open handles, privileges, mounts, IPC, or kernel interfaces.
9. A process without data access rights can still cause DoS by exhausting CPU, memory, PIDs, or disk.
10. Grant only read-only input, dedicated output, necessary IPC, and minimal runtime support; deny host credentials, home mounts, unneeded network, devices, and out-of-profile syscalls.

## 42. Key Takeaways

When designing a sandbox for a process, ask:

1. **Which assets need protection?** Host, data, other processes, credentials, network, or devices?
2. **Under which identity does the process run?** Are UID/GID, tokens, groups, capabilities, and privileges minimized?
3. **What can the process see?** Which filesystems, PIDs, networks, IPCs, devices, and namespaces are granted?
4. **What can the process ask the kernel to do?** Have syscall filters and security policies narrowed the attack surface?
5. **How much can the process consume?** Are CPU, memory, PIDs, handles, I/O, and deadlines bounded by quotas?
6. **Which communication paths remain open?** Are inherited handles, sockets, pipes, shared memory, secrets, and helpers controlled?
7. **Who manages the lifecycle?** Are child processes, timeouts, cancellations, cleanup, and force termination clear?
8. **Have prohibited behaviors been tested?** The sandbox must prove both granted permissions and denied permissions.

Process isolation establishes address space and execution context boundaries; namespaces isolate views of certain resources; cgroups bound consumption; credentials/capabilities and access control govern permissions; syscall filtering and MAC policies narrow possible actions. Effective sandboxes combine layers according to the threat model, controlling filesystem, network, IPC, devices, secrets, and resource usage while managing process trees and cleanup.

For **the runtime of programs and software in general**, understanding process isolation, namespaces, and sandboxes enables running less-trusted components within narrow privilege scopes, reducing impact when bugs or exploits occur, and operating workloads more safely on shared operating systems.
