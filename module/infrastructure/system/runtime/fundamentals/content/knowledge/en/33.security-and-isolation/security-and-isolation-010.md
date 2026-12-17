# Identifying Security Responsibilities Across the Runtime, Operating System, and Application

Running a program securely depends not only on whether source code has few bugs. It also depends on how the runtime loads and executes code, how the operating system isolates processes and controls resources, how the application authenticates users and protects data, and how the deployment environment provisions privileges and updates components. If one layer is properly configured while another has a flaw, the entire system can still be compromised.

For example, a runtime can check module structure before execution, yet that does not verify whether a user is authorized to read a business record. The OS can prevent one process from reading another process's memory, yet cannot know whether an authenticated user may view another user's profile inside the same application. An application can check business permissions, yet if the process runs with overly broad administrative privileges, an exploited flaw can cause far larger impact than expected.

It is therefore necessary to clearly distinguish the responsibilities of the **runtime**, **operating system**, **application**, and **deployment environment**. These layers complement one another and must be designed around the threat model, trust boundaries, and actual privileges held by each component.

Within **RUNTIME_FUNDAMENTALS**, this lesson addresses the runtime of programs and software in general, independently of any specific programming language. A runtime may be a native runtime, managed execution VM, embedded engine, or platform execution environment. Not every runtime includes a verifier, garbage collector, or sandbox; exact responsibilities depend on the contract and mechanisms the runtime actually provides.

## 1. Security Is a Multi-Layer Responsibility

### 1.1. No Single Layer Protects the Entire System

A software system typically consists of multiple layers:

~~~text
Users / Clients / Callers
                 |
                 v
       Application and APIs
  Identity, authorization, data rules
                 |
                 v
           Runtime / VM
   Load, verify, memory/runtime services
                 |
                 v
    Operating System and Kernel
  Processes, memory, filesystem, network
                 |
                 v
     Host / Hypervisor / Hardware
   Isolation, devices, firmware, capacity
                 |
                 v
     Deployment and Operations
 Config, secrets, images, updates, policy
~~~

This diagram illustrates conceptual responsibility layers. A platform may merge or split some components, and actual boundaries must be identified from the deployment architecture.

### 1.2. Defense in Depth

**Defense in depth** is the strategy of employing multiple independent or complementary control layers to reduce the likelihood that a single failure causes a system-wide incident.

Examples:

- The application checks record access permissions.
- The runtime restricts which host APIs a module may call.
- The OS runs the process as a non-administrative user.
- Containers restrict filesystems and resources.
- Network policies restrict outbound connections.
- Deployment pipelines promote only verified artifacts to production.

If one control is bypassed, another control can still limit the scope of impact. However, multiple layers do not mean security if all rely on a single flawed assumption or are administered via a single exposed credential.

### 1.3. Shared Responsibility

Security responsibility is shared across application developers, runtime/OS vendors, operations teams, infrastructure providers, and administrators. Clarify who owns each control, who configures it, who monitors it, and who responds during incidents.

A platform-provided component does not mean the application team can skip proper configuration or usage.

### 1.4. Security Boundary and Trust Boundary

- A **security boundary** is a boundary at which an access control or isolation mechanism is enforced.
- A **trust boundary** is a boundary between components of differing trust levels where crossing data or commands must be verified.

For instance, data entering an API from the network crosses a trust boundary; an application process and the kernel form a security boundary; a third-party plugin running in the same process is a weak trust boundary if the plugin shares host privileges.

### 1.5. Do Not Confuse Security with Isolation

Isolation limits one component's ability to affect another. Security is broader: it also encompasses authentication, authorization, integrity, confidentiality, auditing, updates, and risk management.

A well-isolated process can still leak improper data to an authenticated user. An application with sound authorization can still be exploited through native code running with overly broad process privileges.

## 2. Threat Model and Assets to Protect

### 2.1. What Is a Threat Model?

A **threat model** describes assets requiring protection, adversaries or threat sources, attack vectors, trust boundaries, and planned controls. It determines which layer is responsible for which risks.

You cannot choose reasonable isolation mechanisms without knowing:

- Who can supply inputs or code?
- Which components are trusted?
- Does the attacker have user, process, container, or host access?
- Which data is sensitive?
- What is the impact if unauthorized code runs?
- Which services or resources could be reached?
- What levels of confidentiality, integrity, or availability must the system protect?

### 2.2. Assets

Assets can include:

- User data and business data.
- Credentials, tokens, private keys, and secrets.
- Source code, binaries, plugins, and configs.
- Runtime state, memory, and temporary files.
- Databases, storage, and message queues.
- Network identities and service accounts.
- Audit logs and operational evidence.
- CPU, memory, threads, connections, and storage capacity.

### 2.3. Threat Sources

Threat sources need not be external actors. They can be:

- Users sending malicious or abnormal input.
- Compromised third-party plugins or modules.
- Vulnerable or substituted dependencies.
- Other processes on the same host.
- Exposed credentials.
- Misconfigurations or operator mistakes.
- Internal bugs granting unintended access.
- Compromised or insecure external services.

### 2.4. Threat, Vulnerability, and Risk

- **Threat:** a source or scenario capable of causing harm.
- **Vulnerability:** a weakness that can be exploited or lead to unintended behavior.
- **Risk:** combines likelihood and impact within a specific context.

A vulnerability becomes an actual risk only when reachable with suitable exploitation conditions. Conversely, a seemingly minor dependency can pose major risk if it runs with high privileges or handles sensitive data.

### 2.5. Threat Models Must Match Actual Architecture

You cannot take the threat model of a single-process application and apply it unchanged to a plugin system, container setup, or multi-service system. Adding a native bridge, plugin, shared memory, remote service, or privileged helper alters trust boundaries and requires re-evaluation.

## 3. Responsibilities of the Runtime

### 3.1. The Runtime Manages the Execution Environment

A runtime is responsible for controls within its contract and implementation. Depending on runtime type, responsibilities may include:

- Reading and validating module formats.
- Checking instructions or metadata prior to execution.
- Managing execution state, frames, and objects.
- Providing memory-safety checks if supported by the execution model.
- Enforcing module access or capability rules.
- Managing exceptions, threads, and runtime services.
- Controlling how modules invoke host or native interfaces.
- Applying runtime-level quotas or limits where available.
- Providing diagnostics for loading, execution, and security failures.

Do not assume every runtime offers all of these capabilities. A runtime executing native binaries may rely heavily on the OS and compiler; a managed VM may verify bytecode and manage objects more extensively.

### 3.2. Loading and Verifying Code

If a runtime has a loader and verifier, it is responsible for:

- Checking format and version.
- Validating offsets, lengths, and references.
- Rejecting instructions or metadata invalid under the contract.
- Checking VM-defined type/control-flow/access rules.
- Not marking a module READY before mandatory steps finish.

Verification does not prove a module has no logic bugs or is harmless. A structurally valid module can still delete data if the host exposes APIs permitting it.

### 3.3. Memory Safety and Execution Safety

A managed runtime can provide bounds checks, type checks, object lifetime management, or memory isolation within its heap. This can reduce certain memory-access errors.

However, those controls may not cover:

- Native libraries.
- Unsafe memory regions.
- Shared memory.
- Direct buffers or memory mappings.
- Kernel drivers.
- FFI or host extensions.
- Bugs inside the runtime itself or its JIT compiler.

Thus, memory safety of managed code does not equal memory safety for the entire process.

### 3.4. Host APIs and Native Bridges

Runtimes often provide ways to call the OS, native libraries, or host services. The runtime can control:

- Which APIs are exposed.
- Data types and ABI boundaries.
- Ownership/lifetime rules.
- Thread contexts and callbacks.
- Required capabilities or permissions.
- Error propagation and cancellation.

If a host bridge exposes an overly broad API, a module can perform unintended actions even after bytecode verification.

### 3.5. Runtime Isolation

Some runtimes support isolates, execution contexts, module sandboxes, or capability restrictions. Determine precisely:

- Do isolates share a heap?
- Do they share a process identity?
- Can they invoke native code?
- Can they access filesystem/network?
- Are CPU/memory bounded?
- Is escape possible through host APIs?
- Does crashing one isolate bring down other isolates?

Labels like "sandbox" or "isolate" are insufficient to judge protection level. Read the contract and examine actual escape paths.

### 3.6. Runtime Updates and Vulnerabilities

A runtime itself is a component that can contain parsers, verifiers, JITs, GC, native bridges, and network-facing services. Bugs in the runtime can affect every application using it.

Runtime vendors must release patches and compatibility notes; deployment teams must track versions, update, and test artifacts on supported releases.

## 4. Responsibilities of the Operating System and Kernel

### 4.1. Process Boundary

OSes typically provide process abstractions and memory protection to restrict one process from accessing another process's memory. The kernel also manages process identities, credentials, and syscall permissions.

Process boundaries are an important isolation layer, yet a process can still access any resources permitted by its identity and policy.

### 4.2. Virtual Memory and Memory Protection

The kernel and hardware coordinate virtual address translation, page permissions, and blocking certain unauthorized accesses. Permissions typically include read, write, and execute, depending on architecture.

Memory protection reduces the ability of one process to arbitrarily read/write another's memory, yet does not protect an application from logic bugs within its own address space.

### 4.3. Filesystem Permissions

The OS checks file and directory access permissions by user, group, ACLs, capabilities, or platform mechanisms. A process cannot decide on its own that a system file is writable merely because the application wants to write to it.

However, if a process runs under an overly privileged account, application bugs can wield those exact privileges. Hence, operations require least privilege.

### 4.4. Network Controls

The OS and infrastructure can provide firewalls, routing, namespaces, socket permissions, packet filtering, and network isolation. They restrict connectivity at the system layer.

The application remains responsible for authenticating peers, validating protocol data, authorizing operations, and safely handling responses.

### 4.5. Syscall Boundary

The kernel enforces permission checks at system calls and manages resources such as processes, files, sockets, memory mappings, and devices. Neither the runtime nor the application should treat hiding an API in an interface as access control; actual permissions must be enforced by the OS or service at an authoritative boundary.

### 4.6. Resource Limits

The OS or control groups can limit:

- CPU time or CPU quotas.
- Memory and address space.
- Process/task count.
- File descriptors/handles.
- Network and I/O.
- Disk quotas or storage access.

These limits aid containment and availability, yet do not replace business validation or authorization.

### 4.7. Kernel and Drivers Also Need Protection

Kernels, drivers, and privileged services hold high privileges. Bugs in these components can bypass process boundaries. Keep OSes updated, remove unnecessary drivers/modules, and drop service privileges.

## 5. Responsibilities of the Application

### 5.1. The Application Understands Business Meaning

The application knows which data belongs to whom, which actions are allowed, and which states are valid. The runtime or OS generally does not understand these business rules.

For example, the OS may allow a process to read a database socket, yet only the application knows whether the current user is permitted to view a specific order.

### 5.2. Input Validation

The application is responsible for checking inputs against business contracts:

- Data types and structure.
- Sizes and bounds.
- Encoding and normalization.
- Valid values and states.
- Inter-field relationships.
- Business rules and invariants.

A runtime verifier can confirm valid bytecode, yet cannot know whether a monetary amount, order status, or record ownership is valid in business terms.

### 5.3. Authentication

**Authentication** verifies the identity of a user, process, service, or device. Applications typically integrate with identity providers, verify tokens/certificates, and maintain appropriate identity contexts.

Never treat a client-sent user ID as proof of identity. Identity must originate from a trusted authentication mechanism.

### 5.4. Authorization

**Authorization** decides which actions an authenticated identity is permitted to perform on which resources in which context.

Applications must check permissions at sensitive operations, such as reading records, changing configuration, issuing refunds, or exporting data. Client-side UI checks are insufficient because requests can be sent directly to APIs.

### 5.5. Business Invariants

The application must uphold invariants such as:

- Users access only data within permitted scope.
- Transactions are not applied twice outside policy.
- Business states transition only along valid steps.
- Totals and limits do not exceed rules.
- Sensitive operations produce audit records if required by contract.

The OS and runtime cannot infer these invariants on their own.

### 5.6. Error Handling and Safe Defaults

The application decides when dependency or security check failures result in rejection, retry, degradation, or failing closed. Never default to allowing access when required permissions or states cannot be verified.

Error messages returned to clients should be helpful without leaking secrets, internal stacks, or sensitive system details.

### 5.7. Data Protection

The application must identify which data is sensitive and what may be stored, transmitted, logged, or cached. It must apply retention, redaction, encryption, and access policies suited to the business domain.

## 6. Responsibilities of the Deployment and Operations Environment

### 6.1. Host and Hypervisor

Infrastructure teams or providers are responsible for configuring hosts, firmware, hypervisors, and virtualized hardware within their management scope. A system VM can isolate a guest OS, yet does not fix bugs inside the guest application.

### 6.2. Containers and Orchestrators

A container platform can configure:

- Namespaces and cgroups.
- CPU/memory/PID limits.
- Filesystem mounts and read-only roots.
- Network policies.
- Service accounts and identities.
- Secret/config injection.
- Image provenance and rollouts.

Containers typically share the host kernel. They are not equivalent to a separate kernel like a system VM, and misconfigured containers can severely weaken isolation boundaries.

### 6.3. Deployment Artifacts

Deployment pipelines are responsible for delivering the right artifacts into environments:

- Verifying provenance and integrity.
- Managing dependencies and SBOMs.
- Scanning for vulnerabilities per policy.
- Signing or verifying signatures if used by the system.
- Controlling repository access permissions.
- Maintaining traceability between source, build, and release.

### 6.4. Configuration and Secrets

Operations teams must manage:

- Environment variables and config files.
- Secret stores and credential rotation.
- Certificate and key lifecycles.
- Network endpoints and trust stores.
- File and volume permissions.
- Debug modes and administrative interfaces.

Secrets should not be baked into images or written into logs. Secret read access must be scoped by service and purpose.

### 6.5. Patching and Vulnerability Response

Runtimes, OSes, kernels, libraries, and applications all require update processes. Track advisories, identify affected versions, assess exposure, deploy patches, and verify post-update.

Skipping updates out of fear of change prolongs vulnerability exposure. Conversely, untested updates can cause incompatibilities or downtime. Use controlled rollouts with rollback capability.

### 6.6. Monitoring and Incident Response

Operations must detect anomalous behavior, preserve audit trails, manage alerts, and have procedures to isolate workloads, revoke credentials, and roll back during incidents. Logging must protect sensitive data and enforce appropriate retention.

## 7. Authentication, Authorization, and Identity Boundaries

### 7.1. Identity at Each Layer

A request can carry multiple identities:

- End user.
- Process or service account.
- Container workload identity.
- OS user/group.
- Database principal.
- Remote service identity.

These identities do not automatically match. A request from user A may execute under the application's service account; the application must preserve user A's context to enforce business authorization.

### 7.2. Authentication Does Not Replace Authorization

Successful authentication only proves an identity is recognized under the chosen mechanism. It does not prove that identity may perform all actions.

~~~text
Request
   |
   v
Authenticate identity
   |
   v
Authorize action + resource + context
   |
   +-- allowed --> Execute
   |
   +-- denied  --> Reject
~~~

### 7.3. Authorizing at the Authoritative Point

Permission checks should occur at the server or component actually controlling the resource. If the database enforces row-level policies or a downstream service enforces its own authorization, those layers add complementary controls.

Never rely on the client to decide whether a user may access data.

### 7.4. Confused Deputy

**Confused deputy** occurs when a highly privileged component performs an action on behalf of a caller without checking the caller's actual authority. For instance, a service permitted to read all tenants accepts a tenant ID from a request and returns data without verifying whether the user is allowed to access that tenant.

Pass identities/contexts from trusted sources and check permissions for the exact principal, resource, and operation.

### 7.5. Service-to-Service Identity

Services must verify peers using appropriate credentials or workload identities. Knowing an IP address or residing on the same network does not prove a service is authorized to call.

### 7.6. Credential Lifetime

Tokens, certificates, and sessions have lifetimes. Enforce expiration, rotation, revocation, and compromised-credential response. Do not keep secrets longer than needed or pass them across unnecessary boundaries.

## 8. Capabilities and Least Privilege

### 8.1. Capabilities

A **capability** is a permission or reference token permitting its holder to perform a set of operations on a specific resource. Capabilities can be represented as handles, object references, tokens, or platform mechanisms.

For example, a module receives only a read handle for a specific directory instead of access to the entire filesystem.

### 8.2. Least Privilege

The **principle of least privilege** requires each component to hold only the minimal permissions needed for its task.

Apply this to:

- Process OS users.
- Service accounts.
- Container capabilities.
- File and directory permissions.
- Network egress.
- Database roles.
- Runtime host APIs.
- Plugin capabilities.

### 8.3. Capabilities vs. Global Permissions

Capabilities can scope rights per resource or operation, while global permissions may apply broadly by identity. Both can be combined; capabilities do not automatically ensure safety if tokens are shared or permissions are overly broad.

### 8.4. Permission Inheritance

Child processes can inherit users, groups, environment, handles, or privileges from parent processes depending on platform. When spawning subprocesses, proactively drop privileges and pass only required handles/secrets.

### 8.5. Privilege Escalation

Privilege escalation occurs when a component gains higher privileges than intended. It can arise from misconfigurations, privileged binaries, overly broad service accounts, kernel vulnerabilities, or confused deputy bugs.

Reduce risk by lowering default privileges, checking boundaries, restricting privileged helpers, and auditing sensitive actions.

## 9. Process Isolation, Containers, and Virtual Machines

### 9.1. Process Isolation

Separate processes typically have distinct address spaces and identities. This is a stronger boundary than merely separating modules within the same process, yet processes can still share filesystems, networks, IPC, or permissions under the same user.

### 9.2. Container Isolation

Containers normally share the host kernel while isolating certain namespaces and limiting resources. Containers aid packaging and workload separation, yet are not an absolute boundary against kernel vulnerabilities or privileged configurations.

### 9.3. System VM Isolation

System VMs provide virtual hardware for a guest OS and typically enforce a hypervisor boundary between guest and host. They can increase isolation over containers under certain threat models, yet still require protecting the hypervisor, virtual devices, guest OS, and management plane.

### 9.4. Managed VM Isolation

Managed execution VMs can separate modules or isolates inside one process/runtime. Protection level depends on whether they share address spaces, native APIs, heaps, threads, and host capabilities.

Do not equate a managed VM with a system VM solely because both use the term VM.

### 9.5. Comparison Table

| Mechanism | Commonly isolates | Does not automatically guarantee |
|---|---|---|
| In-process module | Runtime namespaces/APIs if present | Isolation from memory access or process privileges |
| Managed isolate | Some runtime state and APIs | Protection against escaping via native/host bridges |
| Process | Address space and process state | Separation of shared resources over IPC/filesystem |
| Container | Kernel namespaces and resources | Dedicated kernel |
| System VM | Guest OS and virtual hardware boundary | Elimination of hypervisor/guest vulnerabilities |

### 9.6. Choosing Isolation Level per Threat Model

Trusted internal code can run in the same process when boundaries are cleanly designed. Third-party plugins may need separate processes. Untrusted or multi-tenant code may need OS sandboxes or stronger VMs. No single choice fits every scenario.

## 10. Filesystems and Data Protection

### 10.1. OS Enforces Filesystem Permissions

The OS checks open, read, write, delete, and execute file permissions against identity and policy. A runtime may offer convenient APIs, yet final authority usually rests with the OS or storage provider.

### 10.2. The Application Decides Which Data Is Accessed

The application must determine which files belong to which user/tenant, which operations are permitted, and which data requires encryption or retention. Process filesystem permissions do not replace business authorization.

### 10.3. Path Traversal and Symlinks

When paths come from input, the application must prevent access outside allowed regions. Simple path-string checks are insufficient because symlinks, mounts, and TOCTOU can alter the actual target object.

### 10.4. Temporary Files

Temporary files can hold sensitive data. Create them securely with restricted permissions, cleanup, quotas, and avoid exposing secrets in paths or logs.

### 10.5. Read-Only Deployments

Directories holding executables and libraries should be read-only if the application does not need to write there. Data, caches, temp files, and logs should reside in separate writable locations. This limits an attacker's ability to alter binaries or plugins via process write access.

### 10.6. Backup and Recovery

Backups need protection for both confidentiality and integrity. Check access controls, encryption, retention, restore capability, and the risk of backups retaining credentials or data already deleted from the primary system.

## 11. Network Security Boundaries

### 11.1. Network Segmentation

The OS, host firewalls, container networks, and infrastructure can restrict connectivity between workloads. Open only necessary ports and routes.

### 11.2. Application Protocol Security

The application is responsible for checking:

- Message framing and lengths.
- Encoding and schemas.
- Peer authentication.
- Operation authorization.
- Replay or duplicate semantics where applicable.
- Timeouts, rate limits, and input sizes.

A firewall cannot determine whether an HTTP request is valid in business terms.

### 11.3. TLS and Identity

TLS can protect confidentiality and integrity in transit while authenticating peers per config. However, TLS does not by itself prove a user is allowed to read a record or invoke an operation.

### 11.4. Egress Control

Restricting outbound connections reduces a compromised process's ability to reach arbitrary endpoints or exfiltrate data. Applications still need to validate URLs, redirects, DNS resolution, and request contents if destinations come from users.

### 11.5. SSRF and Confused Network Boundaries

If an application fetches user-supplied URLs, it can be abused to reach internal addresses or metadata services. Allowlist destinations, block inappropriate address ranges, inspect redirects, and apply network egress policies at the infrastructure layer.

## 12. Secrets, Cryptography, and Key Management

### 12.1. Secrets Are Lifecycle Assets

Secrets include passwords, API keys, tokens, private keys, database credentials, and certificate material. Control:

- Provisioning sources.
- Read permissions.
- Lifetimes.
- Rotation and revocation.
- Storage and transmission.
- Access auditing.

### 12.2. The Runtime Does Not Automatically Manage All Secrets

Runtimes may provide secure storage APIs or secret provider integrations, yet deployment/operations usually handle secret provisioning and identities; the application handles using secrets solely as intended without leaking them via logs/errors.

### 12.3. Cryptography Requires Following Contracts

Applications should use maintained cryptographic libraries and appropriate high-level APIs. Avoid designing custom algorithms, generating weak randomness, or hardcoding keys.

OS/hardware may supply randomness sources or key protection; runtimes may supply APIs; applications must still choose protocols, key lifecycles, and verification steps.

### 12.4. Encryption at Rest and in Transit

- Encryption in transit protects data moving across networks.
- Encryption at rest protects stored data per threat model.

Encryption does not replace authorization. If a process has permission to read plaintext and keys, an attacker compromising that process can still obtain the data.

### 12.5. Do Not Record Secrets in Diagnostics

Logs, traces, crash dumps, environment snapshots, and temp files can retain secrets. Apply redaction, access control, retention, and secure evidence-sharing procedures.

## 13. Code Loading, Plugins, and Supply Chain

### 13.1. Code Is Executable Input

Executables, shared libraries, plugins, scripts, or modules can perform actions within granted privileges. Loading code from untrusted sources expands the trust boundary.

### 13.2. Runtime Loaders

Runtimes are responsible for checking formats, dependencies, and interfaces within supported bounds. Yet a module loading successfully does not prove its origin is trusted or its behavior is safe.

### 13.3. Integrity and Provenance

Pipelines and deployments should verify:

- Artifacts come from authorized sources/build pipelines.
- Hashes or signatures match.
- Dependency versions and package sources.
- Build provenance and release identity.
- Modules are permitted to load under policy.

### 13.4. Dependency Vulnerabilities

Both direct and transitive dependencies can harbor vulnerabilities. Maintain inventories/SBOMs, monitor advisories, assess exploitability, and apply controlled updates.

### 13.5. Plugin Boundaries

If a plugin runs in-process, it can typically affect host memory and privileges depending on the runtime/native boundary. A stable ABI specifies how interaction occurs; it is not a sandbox.

If a plugin is untrusted, consider process isolation, capability-limited IPC, or OS sandboxes rather than relying solely on API interfaces.

### 13.6. JIT and Executable Memory

JIT runtimes emit or patch native code at runtime. Consider code signing, memory protection, W^X policies, dynamic code restrictions, and bytecode provenance. JIT does not automatically make code safe; bugs in compilers or verifiers can affect the process.

## 14. Resource Exhaustion and Availability

### 14.1. Availability Is a Security Property

An attacker may not need to read data if they can prevent the system from serving requests. CPU, memory, threads, file descriptors, sockets, disk, and queues are all targets of resource exhaustion.

### 14.2. Runtime Controls

A runtime may offer:

- Execution timeouts.
- Instruction or task budgets.
- Heap quotas.
- Stack limits.
- Module count limits.
- Cancellation.
- Queue or worker policies.

These controls cover only resources managed by the runtime.

### 14.3. OS and Deployment Controls

OSes/containers can set CPU, memory, PID, file descriptor, and disk limits. Network layers can enforce rate limits or connection policies.

### 14.4. Application Controls

Applications must bound:

- Request size.
- Pagination and query complexity.
- Upload size.
- Retry counts.
- Tenant quotas.
- Concurrent operations.
- Overall timeouts.
- Expensive features and background jobs.

### 14.5. Backpressure and Load Shedding

When capacity is insufficient, systems should slow down, reject, or defer work per policy. Accepting infinitely and letting queues grow can trigger cascading failures.

### 14.6. Fairness and Noisy Neighbors

In multi-tenant systems, one tenant can monopolize CPU, memory, connections, or queues. Quotas and scheduling must protect other tenants while avoiding starvation of any tenant.

## 15. Auditing, Logging, and Observability

### 15.1. Each Layer Observes a Different Slice

- Runtimes can log module loads, verification failures, exceptions, JIT events, and runtime resources.
- OSes can log process starts/exits, permission denials, OOM kills, and system audit events.
- Applications can log identities, authorization decisions, business operations, and data accesses.
- Deployment platforms can log images, config changes, rollouts, secret accesses, and policy violations.

No single log layer provides the entire story on its own.

### 15.2. Audit Trails for Sensitive Actions

Applications should record who performed which action, on which resource, with what outcome, and which correlation ID applies, following security and privacy requirements.

Audit logs require integrity, access controls, and proper retention. Avoid logging passwords, tokens, or sensitive plaintext unless necessary.

### 15.3. Cross-Layer Correlation

For investigation, link:

- Request/correlation IDs.
- Process/container identities.
- Runtime/module identities.
- OS events or service identities.
- Deployment versions.
- Appropriate timestamps and sequences.

Clocks across hosts can skew; understand clock sources and use traces/sequences to help reconstruct timelines.

### 15.4. Diagnostics Must Not Become a Leak Path

Debug endpoints, profilers, dumps, and logs can expose configs, data, or secrets. They need restricted access, controlled activation windows, and appropriate retention.

### 15.5. Incident Response

During incidents, a workflow can include:

1. Determine scope and affected assets.
2. Isolate workloads or revoke credentials if needed.
3. Preserve evidence securely.
4. Identify involved runtime/OS/application/deployment layers.
5. Patch or roll back components.
6. Verify integrity and restore data.
7. Monitor for recurrence and update the threat model.

## 16. Shared Responsibility Matrix

| Control | Runtime | OS/Kernel | Application | Deployment/Operations |
|---|---|---|---|---|
| Module loading and checking | Format, verifier, loader if present | File/process protection and executable memory | Select permitted code sources | Supply artifacts, integrity, and policy |
| Memory protection | Managed checks/heap policy if present | Virtual memory and page permissions | Avoid logic leaking data | Configure limits and isolation |
| Process identity | May expose context | Users, groups, credentials, tokens | Map identities to business logic | Provision service accounts and rights |
| Authentication | APIs/helpers if present | OS identity mechanisms | Verify users/services | Identity providers and credentials |
| Authorization | Module capabilities if present | File/socket/system permissions | Business permissions and data access | Roles, policies, and secret scopes |
| Filesystem | Path/resource APIs | Permissions, mounts, handles | Path validation and data policies | Volumes, ownership, read-only |
| Network | Runtime APIs/transport | Sockets, firewall primitives | Protocols, peer auth, request policies | Segmentation, egress, and TLS config |
| Secrets | Secure APIs if present | OS key stores/permissions | Avoid leaking and use properly | Secret provisioning/rotation |
| Resource limits | VM/task/heap limits if present | CPU, memory, PIDs, FDs | Request/tenant budgets | Container quotas and capacity |
| Updates | Runtime patches | OS/kernel patches | App/dependency patches | Rollout, verification, rollback |
| Audit | Runtime events | System audits | Identity and business events | Central collection/retention |

This matrix is an allocation framework, not a rigid rule for every organization. Explicitly assign actual owners for each control and check for responsibility gaps.

## 17. Comprehensive Example: Host Running a Third-Party Plugin

A host application allows loading plugins to process customer-submitted documents. Plugins are supplied by external developers and can call certain host services.

### 17.1. Trust Boundaries

Key boundaries:

- Clients send documents and requests.
- Host authenticates users and checks permissions.
- Runtime loads and executes plugins.
- Plugins invoke host APIs.
- Process accesses filesystem and network via the OS.
- Deployment provisions identities, secrets, and resource limits.

### 17.2. Runtime Responsibilities

The runtime checks artifact format, version, and bytecode per contract. If isolates or capability APIs exist, the runtime grants only operations the plugin is allowed to use. The runtime also logs load failures and execution errors.

### 17.3. OS Responsibilities

The host runs under a service account without administrative privileges. Filesystems holding executables and plugins are protected; temporary data sits in an isolated area. Container or process boundaries limit memory, CPU, file handles, and network.

### 17.4. Application Responsibilities

The host authenticates users, checks document permissions, and passes only data the plugin needs. APIs disallow plugins from choosing arbitrary paths or accessing other tenants. The host validates outputs before storing and audits sensitive actions.

### 17.5. Deployment Responsibilities

Pipelines verify plugin sources, versions, signatures, or integrity per policy. Secrets are supplied via secret stores; network egress opens only to required dependencies; runtime and OS stay updated.

### 17.6. When a Plugin Is Compromised

If a plugin runs in the same process with host privileges, it can have broad impact even when the public API is small. Moving plugins to separate processes communicating over schema-validated IPC with narrow capabilities and OS sandboxes may be necessary.

This example shows API interfaces, bytecode verification, and process isolation are distinct controls; no single control replaces all other layers.

## 18. Selecting Isolation Levels by Workload Type

| Workload | Controls typically needing consideration |
|---|---|
| Trusted internal code in one application | Runtime contracts, process least privilege, validation, and secure configs |
| Vendor-supplied plugin | ABI/API boundaries, integrity, restricted capabilities, process isolation per trust |
| User-supplied script or module | Resource-bounded sandbox, host API allowlist, strong process/OS isolation |
| Multi-tenant workload | Distinct identities, data authorization, quotas, network/filesystem isolation |
| Privileged helper | Narrow interface, caller authentication, auditing, privilege separation |
| Untrusted file-processing job | Safe parsers, timeouts, size limits, temp isolation, and sandbox |
| Native workload or driver | OS permissions, memory protection, code provenance, and patching |

This is an evaluation starting point, not a default config for every product. Isolation levels should reflect how code can affect assets and the impact if exploited.

## 19. Common Responsibility-Attribution Mistakes

| Mistake | Why it is wrong | Responsibility to clarify |
|---|---|---|
| Runtime verified it, so the module is safe | Verification checks only a specific rule set | Runtime checks contract; application limits APIs and permissions |
| A separate process cannot access other data | Processes still hold privileges via identity and IPC | OS permissions and application authorization |
| A container is an isolated OS | Containers usually share the host kernel | Deployment configures namespaces, quotas, and host security |
| TLS means the user has access rights | TLS protects channels and peer identity, not business permissions | Application authorization |
| Logged-in users can call every API | Authentication does not replace authorization | Application checks action/resource/context |
| Small plugin API means the plugin is isolated | In-process plugins may hold process privileges | Runtime capabilities or process sandboxes |
| GC frees all resources safely | Native resources need lifecycle-aligned close/dispose | Runtime and application manage resources |
| OS firewalls stop all dangerous requests | Firewalls do not understand all business semantics | Application validates protocols and inputs |
| Secrets in the environment are always safe | Environments can be inherited or leaked via diagnostics | Operations supplies secrets; app protects usage/logs |
| Updating the application alone is enough | Runtimes, OSes, and dependencies also have vulnerabilities | Each owner maintains the layer they manage |
| Runtime logs suffice for every investigation | Runtimes lack full business actions or OS events | Correlate runtime, OS, app, and deployment logs |
| Multiple control layers automatically yield defense in depth | Layers may share one flawed assumption or credential | Verify independence and coverage of controls |

## 20. Process for Assessing Security Responsibilities

1. **Inventory assets.** Data, credentials, code, runtime state, services, and resources.
2. **Draw trust boundaries.** Clients, applications, runtimes, OS, hosts, services, and plugins.
3. **Identify threat sources.** Users, third-party code, dependencies, other processes, or operator errors.
4. **Document security objectives.** Confidentiality, integrity, availability, accountability.
5. **Layer controls.** What does the runtime do, what does the OS do, what does the app do, what does deployment do?
6. **Assign owners.** Who implements, configures, monitors, and patches?
7. **Inspect effective privileges.** Identities, capabilities, filesystem, network, and resource quotas.
8. **Check escape paths.** FFI, native code, IPC, shared memory, plugins, and privileged helpers.
9. **Test boundaries.** Permission denials, malformed inputs, resource exhaustion, and untrusted modules.
10. **Verify observability.** Do logs/audits connect layers without leaking secrets?
11. **Prepare response.** Revocation, isolation, patching, rollback, and restoration.
12. **Review on architectural changes.** Adding runtimes, plugins, containers, services, or dependencies can create new boundaries.

## 21. Pre-Production Workload Checklist

- Does the threat model identify assets and trust boundaries?
- Which verifiers, memory checks, or sandboxes does the runtime actually provide?
- Do any native bridges or host APIs bypass managed boundaries?
- Where are modules/code loaded from, and how are they verified?
- Does the process run under a least-privilege identity?
- Are containers or VMs configured with suitable quotas and isolation?
- Are filesystem and temp paths permission-restricted?
- Are network egress and ingress open only as needed?
- Are authentication and authorization enforced server-side?
- Does data access verify tenant/resource ownership?
- Do secrets have provisioning sources, rotation, and revocation?
- Do logs, traces, dumps, and audits avoid exposing sensitive data?
- Do runtimes, OSes, dependencies, and applications have update schedules?
- Is resource exhaustion guarded by timeouts, quotas, backpressure, and load shedding?
- Do plugins or untrusted code have suitable process boundaries?
- Are incident response, rollback, and restore procedures in place?
- Are owners designated for every security control?

## 22. Self-Check Questions

**Question 1.** Why is security a multi-layer responsibility?

**Answer:** Because the runtime, OS, application, and deployment control different resources and decisions. No single layer understands or can enforce every rule of the other layers.

**Question 2.** Does a runtime verifier prove a module is safe?

**Answer:** No. A verifier checks specific rules such as structure, types, or control flow; a module can still contain harmful logic or misuse overly broad host APIs.

**Question 3.** What does OS process isolation protect?

**Answer:** It typically separates address spaces and process state, yet does not automatically decide business permissions for data or services accessed by the process.

**Question 4.** Why must the application take responsibility for authorization?

**Answer:** The application understands user identities, resources, and business rules; the OS usually sees only process identities and system permissions.

**Question 5.** How does authentication differ from authorization?

**Answer:** Authentication verifies identity; authorization decides which actions that identity may perform on which resources.

**Question 6.** How do capabilities and least privilege support each other?

**Answer:** Capabilities grant specific rights on resources; least privilege requires granting only the minimal rights needed for the task.

**Question 7.** Is a container equivalent to a system VM?

**Answer:** No. Containers typically share the host kernel, whereas system VMs provide virtual hardware and a dedicated guest OS.

**Question 8.** Why can in-process plugins be dangerous?

**Answer:** Plugins can affect host process memory and privileges depending on the runtime/native boundary; a narrow interface does not automatically create a sandbox.

**Question 9.** Does TLS replace authorization?

**Answer:** No. TLS protects the channel and can authenticate peers; the application must still decide business access rights.

**Question 10.** Why should secrets not be written to logs or dumps?

**Answer:** Logs and dumps are frequently retained, copied, or shared across systems; exposed secrets can enable unauthorized access.

**Question 11.** Who is responsible for updating the runtime and OS?

**Answer:** Depending on the operating model, vendors release patches while deployment environment owners are responsible for tracking, applying, testing, and verifying updates.

**Question 12.** Are resource limits solely performance optimizations?

**Answer:** No. Quotas and timeouts also mitigate denial of service and contain the impact of abnormal workloads.

**Question 13.** Why is log correlation needed across the runtime, OS, and application?

**Answer:** Each layer observes only part of events; correlation helps reconstruct timelines and pinpoint the boundary where failures or actions occurred.

**Question 14.** When is process isolation needed for a plugin?

**Answer:** When the plugin is insufficiently trusted or the impact of plugin compromise exceeds what is acceptable in-process; additionally evaluate IPC, OS sandboxes, and capabilities.

## 23. Mental Model Summary

The runtime manages how code is loaded, verified, and executed within the scope it provides. The operating system manages process identity, memory protection, filesystem, network, and system-level resource limits. The application understands user identities, business rules, inputs, authorization, and data needing protection. Deployment/operations owns host/container configuration, secrets, artifacts, network policies, updates, and incident response.

These layers do not replace one another. Bytecode verification does not prove safe logic; process isolation does not replace authorization; TLS does not prove user permissions; containers do not have dedicated kernels; ABIs or plugin interfaces do not automatically create sandboxes. Identify trust boundaries, actual privileges, and native/host call paths to know how far a component can reach.

Defense in depth works when every layer has appropriate controls, clear owners, and complementary safeguards. Build a threat model, grant least privilege, limit resources, protect secrets, verify code/dependencies, audit sensitive actions, and prepare updates/recovery. This is the foundation for identifying security responsibilities belonging to the runtime, operating system, and application in the runtime of programs and software in general.
