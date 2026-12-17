# Trust Boundaries Between Application Code, Libraries, Runtime, and the Operating System

A program is typically composed of multiple components: application code, libraries, plugins, a runtime, background services, and the operating system. These components exchange data, call functions, share memory, or request resources. Every time data or control crosses a boundary, the system needs to determine which component is trusted, which component may be buggy or compromised, and which permissions are allowed to cross that boundary.

A **trust boundary** is where a component receives data, requests, or privileges from a domain with a different trust level. Boundaries do not necessarily align with module boundaries in source code. Two libraries in different packages running in the same process typically share the same operating system privileges. Conversely, two processes running on the same machine can be isolated by identity, address space, access control, and a sandbox.

To design securely, it is necessary to understand the role of each layer:

- **Application code:** makes business decisions, processes input, and invokes other components.
- **Libraries:** provide reusable functionality; when running in the same process, library code typically has privileges equivalent to the application.
- **Runtime:** manages execution, memory, threads, modules, and interop; a runtime may provide a sandbox, but it is not a security boundary by default.
- **Operating system:** enforces identity, access permissions, address-space isolation, the syscall boundary, and resource protection mechanisms.
- **External services/systems:** have their own identity, policy, protocol, and failure modes; connecting to them is a trust boundary across IPC or the network.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding runtime independently of programming languages**. Here, runtime refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to native executables, managed runtimes, services, plugin hosts, containers, VMs, and distributed systems; specific mechanisms depend on the OS, runtime, hardware, and deployment architecture.

## 1. What Is a Trust Boundary?

A trust boundary is a point where data, commands, or privileges pass from one trust domain to another. At that point, the receiver must validate conditions before using the data or performing an action.

Examples:

- A browser sends a request to a service.
- An application calls a native library across an ABI.
- A plugin sends a request to a host.
- A user process invokes a system call into the kernel.
- A container accesses a file mounted from the host.
- A service calls a database using its own credentials.
- A runtime loads a module or script from an external source.

A boundary can be a data boundary, a privilege boundary, a memory boundary, a process boundary, or an organizational boundary. Merely splitting code into modules does not create a security boundary if the modules still run under the same identity and share the same address space.

## 2. Threat Model: Identifying What Needs Protection

Before choosing an isolation mechanism, it is necessary to define the threat model:

- **Assets:** data, credentials, code signing keys, resources, and process and service integrity.
- **Actors:** users, plugins, other processes, remote clients, operators, or third-party dependencies.
- **Entry points:** APIs, files, IPC, network, command line, environment, plugin loaders, and device interfaces.
- **Trust assumptions:** which components are controlled, and which components may be buggy or compromised.
- **Security goals:** confidentiality, integrity, availability, accountability, and isolation.
- **Failure impact:** if a component is compromised, how far does the damage spread?

A threat model helps avoid generic designs. An internal, reviewed plugin may have different requirements from a user-installed plugin. A service processing public data has a different threat model from a process holding a private key or administrative privileges.

## 3. Boundary Layers in a Software System

An application can have multiple nested boundary layers:

~~~mermaid
flowchart TD
    U["User / external input"]
    A["Application code"]
    L["Library / plugin"]
    R["Runtime"]
    K["Operating system kernel"]
    S["Other process / external service"]
    U -->|"API / file / protocol"| A
    A -->|"function call / ABI"| L
    L -->|"runtime API"| R
    A -->|"system call"| K
    R -->|"system call"| K
    A -->|"IPC / network"| S
~~~

Each arrow has its own contract. A function call within the same process does not provide isolation like IPC between two processes. A runtime API may perform type checks but still executes with the privileges of the process. A system call is the point where the kernel checks resource access requests against identity and policy.

Protection level should not be judged solely by the number of layers in a diagram. It is necessary to know which boundaries are enforced by the OS and which boundaries are merely application conventions.

## 4. A Module Boundary Is Not Automatically a Security Boundary

Two modules in the same process typically share:

- The same virtual address space.
- The same process identity and OS permissions.
- The same permissions to open files, sockets, or handles at the process level.
- The ability to read/write memory accessible to the process unless additional mechanisms exist.
- The ability to affect state or crash the entire process.

A library may use a private API and avoid accessing application data by design, but that is typically an architectural boundary or API contract, not isolation guaranteed by the kernel.

If a library is untrusted or could be compromised, consider process isolation, a sandbox, a broker, or an OS-enforced boundary. Putting the library in a different package or using an abstract interface is not sufficient to restrict that code's privileges.

## 5. What Privileges Does an In-Process Library Have?

When a dynamic loader loads a shared library into a process, the library's code typically runs with the privileges of the host process. The library can call the APIs the process is allowed to call, access memory the process has permission to access, and affect process execution.

This means:

- A buggy library can corrupt memory or crash the host.
- A malicious library can read data accessible to the process.
- A library can open files/sockets if the process has permission.
- A library can spawn threads or alter process state.
- Unloading a library while a callback is still running can cause lifetime and safety bugs.

Therefore, choosing a dependency is a trust decision. Only load libraries from trusted sources, verify provenance, and limit the privileges of the host process.

## 6. The Runtime Manages Execution, Not Security Isolation by Default

A runtime may provide garbage collection, type checks, memory safety, a module loader, permission APIs, or a sandbox. However, these features have different goals and scopes.

Examples:

- Type safety helps prevent certain mismatched-type data operations, but does not automatically prevent file access if the runtime exposes file APIs.
- Garbage collection manages object lifetimes, but does not prevent code from reading secrets the process has permission to read.
- Managed exceptions help propagate errors within the runtime, but are not a security boundary.
- A module namespace can separate module identities, but does not necessarily separate OS privileges.
- A script sandbox may restrict exposed APIs, but escape paths via native extensions or host objects must be examined.

Treat a runtime sandbox as a specific policy layer whose threat model and implementation limits must be understood. Do not assume "managed" means "safe against untrusted code."

## 7. User Mode and Kernel Mode

Operating systems typically distinguish between user mode and kernel mode. Ordinary applications run in user mode with restricted privileges. Kernel mode has privileges to manage memory, the scheduler, devices, and core resources.

An application requests a privileged service via a system call or equivalent mechanism. The kernel checks arguments, identity, access permissions, and resource state before executing.

~~~mermaid
flowchart TD
    A["Application / user mode"]
    S["System call boundary"]
    K["Kernel mode"]
    A -->|"Request + arguments"| S
    S -->|"Validate identity / permissions"| K
    K -->|"Result / error"| S
    S --> A
~~~

The system call boundary is an important protection mechanism, but it does not mean every system call is safe for every input. The kernel must validate pointers, lengths, handles, and permissions; applications must also handle errors properly.

## 8. Process Isolation and Address Space

Each process typically has its own virtual address space. One process cannot arbitrarily read/write another process's memory using ordinary pointers alone. The OS and hardware manage page tables and memory access permissions.

Process isolation helps limit the impact of:

- Memory corruption.
- Crashes.
- Mutated global state.
- Faulty thread or runtime state.
- Certain forms of out-of-scope data access.

However, process isolation does not automatically block all interaction. Processes can still communicate via files, sockets, shared memory, pipes, IPC, debugger interfaces, or granted privileges. Access control must be configured for these channels.

## 9. IPC and the Network Are Data Boundaries

When two processes communicate over pipes, sockets, shared memory, message queues, or RPC, data crosses a boundary that the receiver must treat as input.

Secure steps typically include:

1. Identifying peer identity and the peer's permissions.
2. Checking message size and framing.
3. Parsing according to a well-defined protocol.
4. Validating fields, types, ranges, and versions.
5. Limiting memory, CPU, and processing time.
6. Enforcing authorization for each operation.
7. Returning errors per contract without disclosing sensitive data.

Do not trust a message merely because it comes from localhost or a process under the same user. A local process may be compromised or hold lower/different privileges. IPC also requires authentication/authorization when the threat model demands it.

## 10. Input Validation at Boundaries

Data crossing a boundary must be checked before it affects state or resources.

Types of validation:

- Total size and individual field lengths.
- Encoding and normalization.
- Data types, enums, and versions.
- Arithmetic ranges, overflow, and negative values.
- Paths, URLs, and resource names.
- Caller permissions on the requested object.
- Relationships between fields.
- Nested element counts and parse depth.
- Deadlines and resource budgets.

Validation should be performed where data enters a trusted domain. An outer layer may validate to improve UX, but the layer performing the sensitive action still needs to check its own permissions and invariants.

## 11. Authentication and Authorization

These two concepts are distinct:

- **Authentication:** determines who the caller is or which identity a request comes from.
- **Authorization:** decides which actions that identity is permitted to perform on which resources.

A process may authenticate successfully and still lack permission to read a file or invoke an administrative operation.

Authorization should be tied to specific objects and operations. Privileges should not be inferred solely because a request comes from an internal network, a process on the same machine, or a logged-in user.

Across multiple tiers, avoid losing the original identity. For example, if a gateway authenticates a user and then calls a backend using a service identity, the backend must receive verified caller information via a trusted mechanism, rather than taking a username from an arbitrary field in the payload.

## 12. Process Identity and Privileges

The OS associates a process with a security context such as user/group identity, tokens, integrity level, privileges, capabilities, or an access-control context depending on the platform.

Factors to know:

- Under which identity does the process run?
- Which groups or roles are assigned?
- Are there any special privileges/capabilities?
- Which files and directories can the process access?
- Which sockets/ports or devices are allowed?
- Which identities and handles does a child process inherit?
- Is there impersonation or identity switching?

Running a process under a dedicated account with minimal privileges helps limit damage if the application or a dependency is compromised.

## 13. Least Privilege and Minimal Permissions

**Least privilege** means granting a component only the permissions required to complete its necessary task, within the required scope and duration.

Examples:

- A service only reads the necessary data directory.
- An image-processing worker lacks access to the administrative database.
- A plugin can only call host APIs that have been explicitly permitted.
- Processes that do not need root/administrator privileges do not run with them.
- Credentials only have permissions on a single database/schema or resource group.
- Capabilities are only granted inside containers that need them.

Least privilege reduces blast radius. However, policies must be tested against real operational paths: backups, log rotation, health checks, updates, and recovery also require appropriate permissions.

## 14. Capabilities and Handles as Delegated Authority

A capability is an unforgeable or hard-to-forge reference to an object/resource accompanied by permitted operations. Many OS APIs use handles or descriptors as a contextual form of capability.

Instead of giving a process access to the entire filesystem, the host can open a specific file and pass a permission-restricted handle. The process receives the ability to operate on that resource without necessarily having permission to locate every file on the system.

Points to check:

- Does the handle have read, write, or both permissions?
- Can the handle be duplicated or inherited?
- Is the handle bound to a specific object, or can a name be re-resolved?
- Who is responsible for closing it?
- Can the handle be passed over IPC?
- Can permissions be unintentionally escalated?

Capability-based design can reduce reliance on ambient authority such as PATH, the current directory, or broad process privileges.

## 15. Ambient Authority and Confused Deputy

**Ambient authority** is authority a component can exercise simply because it runs in a privileged context, even though the caller did not explicitly pass specific authority for that operation.

**Confused deputy** occurs when a highly privileged component performs an action on behalf of a caller without properly checking whether the caller is authorized to request that action.

For example, a service with write access to a shared directory receives a "write this file" request from a caller. If the service does not verify the caller has permission on the target resource, the caller can abuse the service's privileges to write where they are not allowed.

Ways to reduce risk:

- Pass explicit identities/capabilities.
- Check authorization at the point where the action is performed.
- Restrict the service's default privileges.
- Do not trust caller-supplied paths or resource names.
- Separate operations by privilege and resource.
- Audit caller, action, and outcome.

## 16. Plugins and Extensions Are Code That Can Extend Host Privileges

Plugins often run inside the host process to easily share objects and reduce IPC overhead. In return, plugins may have privileges equivalent to the host.

Before allowing plugins, determine:

- Who can install and update plugins?
- How are plugins signed or verified for provenance?
- Can plugins access files, the network, or secrets?
- Can plugins call native APIs or spawn other processes?
- Can the host bound time, memory, and concurrency?
- Does a plugin crash crash the host?
- Can a plugin be unloaded safely?

If a plugin is not fully trusted, running it in a separate process or sandbox can provide a stronger boundary. The host should expose a narrow API over IPC and validate every request.

## 17. FFI and Native Extensions Expand the Attack Surface

A Foreign Function Interface (FFI) allows a runtime or application to call native code across an ABI. It is useful for integrating system libraries, drivers, and high-performance components.

However, FFI often bypasses part of the guarantees of a managed runtime:

- Native code can access memory according to process rules.
- Wrong pointers or lifetimes can cause memory corruption.
- Native exceptions/unwinding may be incompatible with the runtime.
- Native threads may need to attach to the managed runtime.
- Libraries can call system APIs with process privileges.
- Callbacks may execute on unexpected threads/contexts.

Confine FFI to small adapters, validate data before/after the boundary, use clear ownership, and only load native libraries from verified sources.

## 18. Sandboxes and Their Limitations

A sandbox is an execution environment with restricted privileges or capabilities. A sandbox can restrict the filesystem, network, system calls, process creation, device access, runtime APIs, or resources.

Common sandbox layers:

- Runtime-level sandbox or interpreter policy.
- Process sandbox with OS access control.
- System-call filtering.
- Filesystem namespace or restricted directory.
- Network namespace/policy.
- Container security profile.
- VM or microVM.
- Hardware-enforced isolation on certain platforms.

No sandbox is automatically secure simply by being enabled. Configuration, attack surface, host interfaces, update policy, and escape paths through exposed APIs must all be examined. A sandbox also needs resource limits to prevent denial of service.

## 19. Container Isolation and Shared Kernel

Containers typically isolate processes using namespaces, cgroups, filesystem views, capabilities, and security policies. However, standard containers still share the kernel with the host.

This means:

- Namespaces alter the view of processes, network, mounts, or users.
- Cgroups limit/account for CPU, memory, and certain resources.
- Linux capabilities can split certain special privileges from traditional root privileges.
- Seccomp can filter system calls.
- LSM policies such as SELinux/AppArmor can restrict access.
- Mounts and device mappings determine which resources are exposed.

A container is not a full VM. A kernel vulnerability or overly broad privilege configuration can affect the host. Untrusted containers should not be run in privileged mode, with sensitive host mounts, or with broad capabilities without justification and corresponding controls.

## 20. VMs and the Hypervisor Boundary

A virtual machine provides its own guest OS and typically offers a stronger isolation boundary than standard containers because the guest kernel runs in a virtualized environment. The hypervisor manages CPU, memory, and device virtualization.

Even so, VMs still have boundaries that must be protected:

- The hypervisor and virtual device model.
- Shared folders, clipboard, guest tools, and agents.
- Virtual networks and the management plane.
- Images/templates and snapshots.
- Credentials or secrets injected into the guest.
- Host integration interfaces.

VMs do not eliminate all risk. Hypervisors must be updated, integrations limited, management networks segmented, and image provenance controlled.

## 21. Filesystem Boundaries and Path Handling

The filesystem is an important boundary because a path can point to different data than expected due to symlinks, mounts, namespaces, or races.

Principles:

- Verify permissions on the actual object, not just the path string.
- Restrict the root directory a process can access.
- Be careful with symlinks and path traversal.
- Avoid checking a path and then reopening by name if the object could change between the two steps.
- Use handle-based operations or OS-safe APIs where appropriate.
- Control file permissions, ownership, and mount options.
- Do not execute newly downloaded files or plugin files based solely on name/extension.

Checking access and then opening can create a TOCTOU race. When possible, open the resource once according to policy and then operate on the validated handle.

## 22. Environment, Loader Paths, and Configuration Can Affect Trust

Environment variables, current working directory, PATH, and dynamic loader search paths can determine which executable or library is loaded.

If a privileged process trusts caller-controlled paths or environment variables, it may load the wrong executable/module or use an insecure configuration.

Measures:

- Use absolute paths or controlled search paths for critical executables.
- Sanitize the environment when launching privileged processes.
- Restrict write permissions on directories containing executables/libraries.
- Verify module paths, signatures, and provenance.
- Do not load plugins from user-writable directories if plugins are not considered trusted code.
- Do not use the current directory as a trusted source for sensitive modules or configs.

Loader policies vary by OS; verify the contract of the specific platform.

## 23. Secret Boundaries and Credential Management

Secrets such as passwords, API tokens, private keys, and certificates must be provisioned only to the right component and for the right duration.

Key principles:

- Do not hardcode secrets in binaries or source code.
- Do not pass secrets via the command line if process inspection can expose them.
- Limit environment inheritance.
- Use a secret manager or credential provider where appropriate.
- Assign distinct identities to each service/worker.
- Prefer short-lived credentials and rotation.
- Do not log payloads or error details containing secrets.
- Revoke privileges when a process/plugin no longer needs them.

If an in-process library can read host memory, keeping a secret in a module-private variable does not create isolation. Separate the process or use a secret management service if that component is untrusted.

## 24. Supply Chain and Code Provenance

Application code is not the only code running in a process. Dependencies, native libraries, plugins, runtimes, drivers, and update packages can all affect trust.

Manage:

- Package sources and repositories.
- Versions, checksums, and signatures.
- Build provenance and toolchains.
- SBOMs or dependency inventories.
- Dependency review and update processes.
- Artifact publishing permissions.
- Code signing keys and rotation.
- Plugin and extension policies.
- Integrity verification before loading or updating.

Code signing verifies which identity signed an artifact and whether it has been altered; it does not by itself prove the code is safe. Combine it with publisher provenance, review, vulnerability management, and runtime privileges.

## 25. Data Validation and Serialization Boundaries

When data passes over IPC or the network, the serialization format is part of the security boundary. A parser may encounter oversized messages, excessive nesting, duplicate keys, integer overflow, invalid encoding, or resource-exhausting structures.

Requirements:

- Limit message size, nesting depth, and collection length.
- Set timeouts for parsing and processing.
- Check versions/schemas.
- Reject invalid fields per policy.
- Avoid arbitrary deserialization into objects with side effects.
- Do not trust sender-declared type tags or class names.
- Validate authorization after parsing and before executing the operation.

A message that parses successfully may still not be authorized to execute. Parsing and authorization are two separate steps.

## 26. Error Handling Without Information Leakage

Errors at boundaries need sufficient detail for operations without disclosing sensitive information to unauthorized callers.

For instance, returning "unable to authenticate request" may be safer than revealing whether a user exists, depending on the threat model. Internally, error domains/codes and a correlation ID can be recorded for investigation.

Distinguish between:

- Public errors intended for the caller.
- Internal diagnostic details.
- Audit events for access denied or policy violations.
- Crash dumps and memory dumps that may contain sensitive data.

Do not return stack traces, absolute paths, tokens, or internal topology to untrusted clients. At the same time, do not swallow security errors silently; log and alert appropriately.

## 27. Audit, Monitoring, and Incident Containment

An important boundary should be observable:

- Caller and component identities.
- Target operation and resource.
- Allow/deny decision along with policy context.
- Module/plugin version and provenance.
- Process/container identity.
- Privilege or capability changes.
- Module load/unload events.
- Validation failures, rate limits, and sandbox denials.
- Correlation IDs to link logs across layers.

Audit logs must be protected against unauthorized modification and avoid recording secrets. Monitoring helps detect anomalous behavior; containment limits scope when a component is compromised, such as revoking credentials, disabling plugins, isolating processes, or draining instances.

Do not rely solely on application logs if a compromised component can modify or delete them. Consider shipping audit logs to an independent system with separate access permissions.

## 28. Defense in Depth and Blast Radius

Defense in depth uses multiple independent control layers to reduce the likelihood that a single failure leads to a full system compromise.

Examples:

- Input validation at the API boundary.
- Authentication and authorization.
- Dedicated process identity.
- Filesystem/network restrictions.
- Sandboxing or syscall filtering.
- Resource limits and rate limiting.
- Secret isolation.
- Code signing and dependency provenance.
- Monitoring, auditing, and incident response.

**Blast radius** is the scope of impact if a component fails or is compromised. Blast radius can be reduced through process separation, dedicated credentials, least privilege, network segmentation, resource quotas, and limiting shared state.

Multiple layers are only useful when they do not share a single flawed assumption. For instance, validating at the gateway while the backend skips authorization still leaves a vulnerability where the action is executed.

## 29. Diagnosing Boundary and Isolation Failures

| Symptom | Boundary to inspect | Evidence to collect |
| --- | --- | --- |
| Plugin reads host data | Plugin runs in same process/identity | Process model, file permissions, exposed APIs |
| Process cannot open file | OS access control or sandbox policy | Identity, ACLs, mounts, denial audits |
| Container accesses unexpected host path | Overly broad mounts/capabilities | Mount table, user namespace, capabilities |
| Service invoked using caller's intended authority wrongly | Confused deputy or broken identity propagation | Caller identity, authorization decision, audit |
| Crash after native call | FFI/ABI and memory boundary | Stack, module version, pointer/lifetime contract |
| Unexpected module loaded | Loader/search path or supply chain | Resolved path, hash, signer, load trace |
| Secret appears in logs | Data handling boundary | Logging config, redaction, access history |
| Single request exhausts resources | Input/resource boundary | Size, concurrency, quota, queue, and timeout |
| IPC message causes parser error | Serialization boundary | Message size, schema, parser error, peer identity |
| Single compromised process affects multiple services | Shared identity/credentials or host boundary | Privileges, secret scope, shared volumes/network |

Symptoms generate hypotheses. Verify them with identity, policy, process model, and audit evidence before changing permissions.

## 30. Trust Boundary Design Process

1. List assets and security goals to protect.
2. Diagram process/module/service topology and mark trust boundaries.
3. Classify components as trusted, partially trusted, and untrusted.
4. Identify the data and privileges crossing each boundary.
5. Choose appropriate isolation mechanisms: API contract, process, OS policy, sandbox, container, or VM.
6. Assign identity and least privilege to each process/service.
7. Use narrow capabilities/handles instead of ambient authority where appropriate.
8. Validate input and bound resources at entry points.
9. Authenticate the caller and authorize operations on specific resources.
10. Control plugins, FFI, loader paths, and dependency provenance.
11. Isolate secrets and restrict inheritance.
12. Design IPC/network protocols with framing, versioning, timeouts, and error policies.
13. Log audits in a controlled manner and protect the logs.
14. Test denials, privilege boundaries, process crashes, plugin failures, and resource exhaustion.
15. Prepare revocation, isolation, disabling, and recovery when a boundary is violated.

## 31. Misconceptions to Avoid

**"A library is a separate module, so it is isolated."** No. If running in the same process, the library typically has privileges equivalent to the host process.

**"Managed runtimes are always safe against untrusted code."** No. A runtime may have a sandbox, but exposed APIs and implementation limits must be examined.

**"Processes on the same machine are trustworthy."** No. Local processes can still be untrusted or compromised actors.

**"Containers are equivalent to VMs."** No. Standard containers share the host kernel; isolation depends on configuration and OS mechanisms.

**"Successful authentication means authorized."** No. Authorization must check the specific operation and resource.

**"Validating at the gateway is enough."** No. The component executing sensitive actions must enforce its own invariants and authorization.

**"Code signing proves code is safe."** No. It verifies the signing source and integrity along a trust chain, not the absence of bugs or malicious behavior.

**"A function pointer or plugin API is a secure boundary."** No. They are merely interfaces without additional isolation and privilege controls.

**"A checked path is always safe to open afterward."** No. Symlinks, mounts, and races can change the object between check and use.

**"A secret in a module-private variable cannot be read by other modules."** No. Modules in the same process typically share an address space and memory access rights.

**"Adding more protection layers is enough."** No. Layers must be properly configured, tested, and based on explicit assumptions.

## 32. Key Takeaways

Trust boundaries define where data, privileges, or control flow cross between domains of different trust levels. Module and API boundaries organize code; process boundaries, OS policies, sandboxes, and VMs are what can provide stronger enforced isolation, depending on configuration.

Remember:

1. **Map boundaries before granting privileges:** identify assets, actors, inputs, and the impact of a compromised component.
2. **Do not confuse modules with isolation:** in-process libraries typically run with host privileges.
3. **Understand runtime boundaries:** type safety, GC, and managed execution do not create a security boundary by themselves.
4. **Rely on the OS to enforce privileges:** process identity, address space, ACLs, capabilities, and syscall policies.
5. **Check all inputs at entry points:** parsing, validation, authorization, and resource limits are distinct steps.
6. **Reduce ambient authority:** grant narrow handles/capabilities rather than broad default privileges.
7. **Treat plugins and native dependencies as code requiring trust:** control provenance, loaders, and the process model.
8. **Isolate secrets and blast radius:** use dedicated identities, least privilege, and short-lived credentials where appropriate.
9. **Observe and recover:** audit boundary decisions, detect violations, and have ways to isolate/revoke.

A secure runtime depends not only on the quality of application code. It depends on how components are connected, which privileges are granted, what data is accepted, and how the OS/runtime enforces boundaries. When each boundary has a clear contract, identity, policy, and observability, bugs or compromises in one component have far less opportunity to spread across the entire system, independently of the programming language.
