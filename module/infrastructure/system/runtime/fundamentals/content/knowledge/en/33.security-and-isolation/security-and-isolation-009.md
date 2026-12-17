# Protection Limits of the Runtime When Calling Native Code or External Services

## 1. Why Can a Runtime Not Automatically Protect Every Outbound Call?

Runtimes typically offer many protection mechanisms: data type checks, object management, garbage collection, access permission checks, API restrictions, or sandboxes. These mechanisms reduce bugs and constrain certain behaviors, yet their protection scope has limits.

When a program calls **native code** in the same process, that code typically runs with process privileges and can access the same address space. If native code corrupts memory, calls dangerous OS APIs, or damages the heap, the runtime may be unable to prevent it and the entire process can be affected.

When a program calls an **external service** over IPC, RPC, or the network, data and control cross a different boundary. The two sides do not directly share the same heap, yet still face authentication, authorization, untrusted data, spoofing, replay, timeouts, resource exhaustion, and dependency failures.

Therefore, distinguish three things:

- The runtime can control operations within the scope it manages.
- The operating system or sandbox can establish stronger isolation boundaries between processes.
- Communicating with external services requires its own contract and trust model.

This lesson belongs to the **Security and Isolation** chapter of the **RUNTIME_FUNDAMENTALS — Understanding runtime independently of programming languages** module. Here, runtime refers to the runtime of programs and software in general, not belonging to any single programming language. The content applies to interpreters, JIT/AOT runtimes, VMs, native applications, plugins, processes, containers, and distributed services; platform-specific examples merely illustrate mechanisms with differing semantics.

After this lesson, learners can:

- Distinguish the runtime boundary, process boundary, and service/network boundary.
- Understand limitations of managed memory, exceptions, and API permission checks when calling native code.
- Evaluate in-process native extensions versus out-of-process native workers.
- Understand which layers sandboxes, capabilities, OS policies, containers, and VMs protect.
- Design authentication, authorization, and data protection when calling external services.
- Mitigate malicious inputs, resource exhaustion, secret leakage, and dependency failures.
- Use timeouts, quotas, cancellation, and circuit breakers under clear contracts.
- Build defense in depth and test trust boundaries.

## 2. Runtime Boundary, Process Boundary, and Service Boundary

These three boundaries are not equivalent:

| Boundary | What do the two sides share? | Primary risks |
| --- | --- | --- |
| **Runtime boundary** | May be different managed domains within the same process or runtime host. | API contract mismatches, type/lifetime bugs, runtime privileges. |
| **Process boundary** | Separate address spaces; communicate via OS objects, pipes, sockets, shared memory, or IPC. | Process privileges, kernel attack surface, IPC validation. |
| **Service/network boundary** | Usually via protocol and transport; may be on the same machine or different machines. | Authentication, authorization, network trust, replay, availability, and data validation. |

A native library loaded into a process does not create a process boundary merely because it is written in another language or packaged as a separate file. Conversely, two processes on the same machine still have a process boundary even when using the same runtime.

~~~mermaid
flowchart TD
    A["Application"]
    B["Runtime-managed code"]
    C["In-process native module"]
    D["Separate process / sandbox"]
    E["External service"]
    A --> B
    B --> C
    B --> D
    B --> E
    C -.-> F["Shares address space and process privileges"]
    D -.-> G["OS enforces process boundary"]
    E -.-> H["Protocol, identity, and network policy"]
~~~

The diagram emphasizes that packaging style does not determine isolation level. Examine where code executes, whether it shares an address space, what privileges are granted, and which boundaries data crosses.

## 3. Defining the Threat Model Before Choosing Protection Mechanisms

A minimal threat model must specify:

- **Assets:** data, secrets, tokens, files, sockets, memory, accounts, and service availability.
- **Actors:** users, plugins, third-party libraries, child processes, remote services, and operators.
- **Trust assumptions:** which components are trusted, and which are treated as potentially buggy or malicious.
- **Entry points:** native APIs, callbacks, files, environment, IPC endpoints, RPC methods, and plugin loaders.
- **Security goals:** confidentiality, integrity, availability, isolation, and auditability.
- **Failure impact:** does a bug affect one request, one worker, the whole process, or the entire host?

Do not label a component "internal" and assume it is trustworthy by default. An internal library can still have bugs; a service on the same network can still be compromised; a third-party plugin can execute arbitrary code inside the host process if loaded directly.

## 4. What Can In-Process Native Code Do?

Native code loaded into the same process typically runs with privileges comparable to other code in the process. Depending on the OS and configuration, it can:

- Read or write process memory given addresses and access permissions.
- Corrupt the heap or allocator metadata.
- Call OS APIs under the process's credentials/tokens.
- Open files, sockets, or devices within process permissions.
- Spawn threads, raise signals, or invoke callbacks.
- Call back into the runtime or mutate runtime-managed state.
- Crash or hang the entire process.

A runtime may provide wrappers checking arguments before a call, yet once control passes to native code, wrappers do not automatically create a sandbox. Native code may disregard rules that managed code follows.

### 4.1. Same Process Means Same Large Fault Domain

If a native library writes past a buffer, calls an invalid function pointer, or mis-frees an allocation, impact can spread across the entire process. The VM, other threads, managed objects, and unrelated requests can all be affected.

A managed exception can be caught per runtime semantics; segmentation faults, access violations, or heap corruption typically cannot be safely recovered merely by an application-level `try/catch`.

## 5. What Can a Managed Runtime Protect?

Managed runtimes can mitigate several classes of defects:

- Type checking and object access checks under the runtime model.
- Bounds checking for runtime-managed structures.
- Garbage collection managing lifetimes of managed objects.
- Object/handle state checks at API boundaries.
- Permission or capability checks on runtime-controlled APIs.
- Sandboxes or verifiers for specific module/code kinds.

These protections apply only within the runtime's implementation and contract. They do not automatically cover raw pointers, native heaps, OS handles, or external services.

### 5.1. Garbage Collection Does Not Manage All Memory

GC manages only objects and references known to the collector. Native allocations, memory mappings, device buffers, or externally held pointers may require separate cleanup. A raw pointer does not necessarily keep a managed object alive; the object may be moved or reclaimed without proper handles/pinning.

### 5.2. Exceptions Are Not a Native Fault Isolation Mechanism

Exceptions model errors within runtime control flow. They do not guarantee catching process crashes, memory corruption, native aborts, or kernel errors. If native code corrupts process state, continuing execution can be dangerous even after a signal/exception handler runs.

## 6. Runtime Permission Checks Do Not Replace OS Authorization

A runtime may expose an API asking "does this module have permission to read files?" Yet if native code can call OS APIs directly in the same process, runtime-level checks protect only paths routed through the runtime.

OS authorization typically relies on credentials, tokens, ACLs, capabilities, sandbox policies, and handle permissions. This layer is necessary to constrain actions even when in-process code bypasses wrappers.

Application-level checks can also suffer from TOCTOU (time-of-check to time-of-use): resource state changes after checking but before use. For sensitive operations, use atomic APIs or handles opened with proper permissions rather than checking paths ahead of time.

## 7. Native Extensions, Plugins, and Third-Party Libraries

Native plugins are often loaded to extend functionality without modifying the main executable. Yet when a plugin runs in-process, it can usually affect the entire host.

Risks include:

- Plugin memory-safety bugs or data races.
- Plugin calling APIs outside expected functional scope.
- Plugin reading host secrets or data.
- Plugin holding callbacks/handles after the host believes it unloaded.
- Plugin carrying malicious or swapped binary dependencies.
- Plugin causing crashes, deadlocks, or resource exhaustion.

A stable plugin interface and version check support compatibility; they are not a security boundary. If a plugin is untrusted, consider running it in a separate process with restricted IPC/capabilities.

## 8. When Should Native Code Move to a Separate Process?

A separate process is appropriate when:

- Code comes from a not-fully-trusted source.
- A native bug could bring down or corrupt the entire host.
- Filesystem/network permissions must be restricted.
- Workers need independent restarts.
- CPU, memory, or process counts need limits.
- Components need updates/unloading without affecting the main runtime.

~~~mermaid
flowchart TD
    A["Native component"]
    B{"Trust level and failure impact?"}
    C["Same process"]
    D["Separate process"]
    E["Use only when code is trusted<br/>and shared fault domain is acceptable"]
    F["IPC with narrow protocol<br/>OS sandbox and resource limits"]
    A --> B
    B -->|"High trust / low overhead"| C --> E
    B -->|"Untrusted / severe failure impact"| D --> F
~~~

A separate process adds IPC, serialization, and operational overhead. In return, it establishes an address-space boundary and allows the OS to enforce distinct identities, resource limits, and filesystem/network policies.

## 9. Process Isolation Has Limitations

Process boundaries prevent code from directly reading/writing another process's address space through ordinary mechanisms, yet do not make processes completely independent:

- They still share the kernel and may share CPU, memory, disk, or network.
- IPC can carry malicious data or authority.
- A highly privileged process can affect other processes.
- Kernel vulnerabilities can break isolation.
- Shared memory or inherited handles can reopen a shared access path.
- Misconfigured users/groups/capabilities can weaken boundaries.

Therefore, process isolation must be paired with least privilege, IPC validation, resource limits, and proper OS hardening.

## 10. OS Sandboxes and Capabilities

A sandbox is a set of mechanisms restricting what code/processes are permitted to do. Sandboxes can restrict:

- Accessible filesystem paths or objects.
- Network endpoints and socket types.
- System calls or kernel operations.
- Devices, IPC endpoints, and shared memory.
- CPU, memory, processes/threads, and I/O.
- Administrative operations.

**Capability-based design** grants a component specific capabilities rather than broad access rights. For example, a worker receives only one read-only file handle and one output pipe; it is not granted rights to read whole directories or open arbitrary network connections.

Capabilities must be managed like resources with lifetimes: who creates, who receives, which rights apply, whether duplication is permitted, and when they close.

## 11. Examples of Isolation Mechanisms on Linux and POSIX

Unix-like systems provide various mechanisms:

- **UID/GID and supplementary groups:** establish user/group credentials.
- **Linux capabilities:** partition certain special privileges into smaller capability sets.
- **Namespaces:** create isolated views of PIDs, mounts, networks, users, and other resources.
- **cgroups:** bound and account for process-group resources.
- **seccomp:** filter system calls a process can invoke.
- **Filesystem permissions/ACLs:** restrict file and directory access.
- **SELinux/AppArmor:** enforce policy-based mandatory access control.
- **rlimit:** cap specific process resources.

Not all of these are complete sandboxes individually. For instance, seccomp filters syscalls without validating IPC data; namespaces isolate certain views without restricting all syscalls or resources. Combine them per threat model.

## 12. Examples of Isolation Mechanisms on Windows

Windows provides mechanisms that can be combined:

- **Access tokens/restricted tokens:** limit identity, groups, and privileges.
- **Integrity levels:** enforce mandatory integrity rules.
- **AppContainer:** creates an application environment with policy-based capabilities and access limits.
- **Job Objects:** manage process groups and enforce resource limits.
- **Handle lists/inheritance controls:** pass only selected handles.
- **Windows Filtering Platform/firewall policies:** restrict network access via system config.

API names and protection levels depend on Windows version, application type, and policy. Do not treat running under an ordinary account as sufficient if the process still receives privileged handles or tokens.

## 13. Containers and Virtual Machines Are Not the Same

| Mechanism | Primary isolation method | Limitations to remember |
| --- | --- | --- |
| **Process sandbox** | OS policies constraining a process. | Shares kernel with host. |
| **Container** | Namespaces, cgroups, capabilities, and filesystem views. | Typically shares host kernel. |
| **Virtual machine** | Hypervisor provides virtual hardware and separate guest kernel. | Still depends on hypervisor, device emulation, and config. |
| **Unsandboxed separate process** | Separate address space. | May still run as same user with broad rights. |

Containers are useful for packaging and resource isolation, yet are not automatically as strong a boundary as VMs. VMs provide separate guest kernels, yet are not absolute isolation either: hypervisors, virtual devices, shared folders, clipboards, guest agents, and networks still form an attack surface.

Choose isolation levels based on trust, impact, cost, and operability; never pick solely by technology name.

## 14. WebAssembly and Host Capabilities

A WebAssembly runtime typically provides an isolated memory model and execution sandbox. Modules can invoke external capabilities only through imports/host functions provided by the host.

This supports capability-oriented design:

- Host imports only functions the module needs.
- File/network access can be restricted by capability.
- Modules have isolated memory per the runtime model.
- Host checks arguments, lengths, and permissions before executing operations.

However, a WebAssembly sandbox does not automatically make host functions safe. If a host function accepts arbitrary paths, omits size bounds, or grants broad privileges, the module can still cause major impact through that capability. Runtime implementations and hosts also require timely updates and proper configuration.

## 15. Calling External Services: Another Trust Boundary

When calling an external service, a program sends requests over a protocol. That service may reside:

- On the same host in a different process.
- On an internal network.
- Hosted by a cloud provider or vendor.
- On a machine managed by another organization.

Never treat a service as trusted solely because it sits in a private network or the same cluster. Network location does not replace authentication and authorization. A service can be misconfigured, compromised, or return contract-violating data.

## 16. Authentication and Authorization Between Services

Both sides must distinguish:

- **Authentication:** verifying which service/client is connecting.
- **Authorization:** deciding which methods that principal may call and which resources it may access.

Common patterns:

- Service identity or workload identity.
- Mutual TLS (mTLS) to authenticate both client and server at transport level.
- Tokens with appropriate audience, scope, and expiration.
- Policies scoped by tenant, resource, and operation.
- Short-lived credentials rather than shared long-lived secrets.

mTLS proves certificate identity under trust configuration; it does not grant a client permission to read any data. Authorization must still be enforced at the receiving service.

## 17. TLS Protects the Channel, Not Application Logic

TLS can protect confidentiality and integrity on the wire while authenticating the server per implementation. mTLS adds client certificate authentication.

TLS does not automatically protect against:

- Secrets logged at either endpoint.
- Malformed or malicious data sent by an authenticated client.
- Overly broad access privileges after connecting.
- Application-layer replay if the protocol lacks appropriate safeguards.
- Compromised services or spoofed endpoints caused by broken trust stores/certificate validation.

Properly validate certificates, manage trust roots and rotation, and design application-level authorization and input validation.

## 18. Validating Requests and Responses

All data crossing a boundary must be treated as potentially invalid input, including data from internal services:

- Check schema and version.
- Bound string lengths, array sizes, nesting depth, and payload size.
- Check enums, numeric ranges, and overflow.
- Check nullability and required fields.
- Normalize encoding.
- Verify identifiers and resource ownership.
- Handle unknown fields per compatibility policy.
- Disallow arbitrary object deserialization or unexpected type instantiation.

Responses must also be validated. Even an authenticated service can have bugs, version mismatches, or be compromised.

## 19. Secrets and Credentials When Calling External Services

Secrets may be API keys, tokens, private keys, certificate material, or database credentials. Common mistakes:

- Hardcoding secrets in source or images.
- Passing secrets via command line or environment and inheriting them to unneeded children.
- Logging tokens in logs, traces, or exception messages.
- Sharing a single credential across multiple services.
- Failing to rotate when personnel or workloads change.
- Granting overly broad scopes or excessively long lifetimes.

Prefer workload identities or secret managers if supported by the environment. Issue short-lived, minimal-scope credentials with rotation and auditing. Never return secrets in responses or error messages to unauthorized callers.

## 20. Filesystem and Network Restrictions

A runtime may wrap filesystem/network access, yet in-process native code can call OS APIs directly if the process has permissions. Stronger limits require OS policies or moving code into a separate process.

For external services, restrict which endpoints a client may call. A service fetching user-provided URLs can be abused to hit metadata endpoints, localhost, or internal networks (SSRF). Allowlist schemes/hosts/ports, verify resolved DNS/IPs, handle redirects, and enforce egress policies.

Do not check a URL string once and assume the network target cannot change; DNS rebinding, redirects, or proxy configs can alter the actual endpoint.

## 21. Resource Exhaustion and Quotas

Native code or external services can consume resources beyond expectations:

- CPU loops or heavy compute requests.
- Large payloads driving memory allocations.
- Many connections or file descriptors.
- Unbounded queues.
- Decompression bombs or deeply nested data.
- Retry storms when dependencies slow down.
- Non-terminating callbacks/tasks.

Place limits across multiple layers:

| Resource | Measures |
| --- | --- |
| CPU | CPU quotas, worker limits, execution budgets. |
| Memory | Memory limits, payload caps, bounded buffers. |
| Concurrency | Semaphores, connection pools, per-tenant quotas. |
| Queues | Bounded queues, backpressure, rejection policies. |
| Network | Egress policies, rate limits, connection timeouts. |
| Files/handles | Descriptor limits, handle accounting, cleanup. |
| Time | Deadlines, timeouts, and cancellation. |

Quotas need scoping: per request, per user, per tenant, per process, or service-wide. A single global cap can let one tenant exhaust capacity for all others.

## 22. Timeouts, Deadlines, and Cancellation

Timeouts bound how long a caller waits. Deadlines represent the final timestamp until which an operation may proceed. Cancellation requests an operation to stop, though it does not guarantee immediate termination.

For requests traversing multiple services, propagate end-to-end time budgets or deadlines per a defined protocol. Each service computes remaining time using an appropriate clock rather than granting a full fresh timeout at every hop.

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant A as Service A
    participant B as Service B
    participant D as Dependency
    C->>A: Request + deadline/budget
    A->>B: Request + remaining budget
    B->>D: Call + remaining budget
    D-->>B: Result or timeout
    B-->>A: Result / error
    A-->>C: Response / timeout
    Note over A,D: Cancellation may arrive after work has already started
~~~

On timeout, decide whether background work will be canceled, allowed to finish and store results, or handed off to another manager. Never assume a caller giving up means the server stopped doing work.

## 23. Retries, Idempotency, and Circuit Breakers

Retries help survive transient failures, yet uncontrolled retries amplify outages:

- Many clients retrying simultaneously cause retry storms.
- An operation succeeds yet the response is lost, causing a retry to repeat side effects.
- Retries swell queues when a service is already overloaded.
- Timeouts are mistaken for "the operation never ran."

Retry only when errors and operations permit. Use backoff with jitter, cap retry attempts, and honor overall deadlines. For side-effecting operations, use idempotency keys or deduplication mechanisms.

A **circuit breaker** temporarily pauses requests to a failing dependency to prevent worsening overload. It requires closed/open/half-open states and a suitable recovery policy; it does not replace timeouts or retry budgets.

## 24. Error Handling and Information Leakage

Native or remote service errors can expose paths, queries, SQL, hostnames, tokens, stack traces, or infrastructure details. Never forward raw internal errors in user-facing responses.

An error contract should distinguish:

- Caller input errors.
- Authentication/authorization errors.
- Dependency errors.
- Timeouts/cancellations.
- Unexpected internal errors.
- Transient retryable errors.

Internal logs can retain correlation IDs and controlled diagnostics; external responses should carry error codes and enough details for callers to act without leaking secrets or internal structure.

## 25. Integrity and the Serialization Boundary

Serialization does not automatically make data safe. Parsers can be attacked with overly deep payloads, excessive object counts, integer overflows, or cyclic reference structures.

Principles:

- Prefer well-specified formats with maintained parsers.
- Limit payload size, nesting, collection counts, and string lengths.
- Check versions and required fields.
- Disallow arbitrary class/type deserialization unless needed.
- Verify signatures/MACs when protocols require origin and integrity checks.
- Distinguish transport integrity from long-term object storage integrity.

If a request causes side effects, enforce authorization on the specific resource/action; a valid signature proves data came from the corresponding key, not that the action is authorized.

## 26. Logging, Tracing, and Auditing

To investigate failures at boundaries, logs should record:

- Verified caller/service identities.
- Operation and resource category.
- Correlation/request ID.
- Authorization outcomes at an appropriate level.
- Timeouts, retries, cancellations, and quota events.
- Protocol and dependency versions.
- Categorized errors.

Avoid logging raw tokens, passwords, private keys, sensitive payloads, or full environments. Use redaction, structured logging, log access controls, and suitable retention.

Audit logs must suffice to reconstruct critical actions without turning logs into a second secret store.

## 27. Native Code and Remote Services Have Different Fault Domains

| Property | In-process native code | External service |
| --- | --- | --- |
| Address space | Typically shared with host. | Separate process/machine. |
| Crash | Can crash host process. | Typically fails the call/dependency; caller may survive. |
| Memory safety | Can corrupt host heap. | Data crosses protocol; no direct heap sharing. |
| Authentication | Usually relies on load trust policy and process OS context. | Requires authenticating peer/service per protocol. |
| Authorization | Process/OS privileges and API contract. | Policy per principal, method, and resource. |
| Timeout | May require thread/process isolation if native call is non-interruptible. | Transport/caller times out, though server work may continue. |
| Isolation | Low if in-process. | Process/network boundary; protection depends on OS and deployment. |

Do not conclude remote services are always safer. They reduce shared-heap risks yet introduce attack surface around networks, credentials, protocols, and dependency availability.

## 28. Defense in Depth

A secure architecture commonly uses multiple layers:

1. Define threat model and assets needing protection.
2. Minimize exposed native entry points and APIs.
3. Validate types, sizes, ranges, and ownership at bridges.
4. Apply least privilege for processes and service identities.
5. Run less-trusted code in separate processes/sandboxes.
6. Restrict filesystem, network, syscalls, and resources.
7. Authenticate services, authorize methods/resources, and protect transport.
8. Apply timeouts, quotas, bounded queues, and cancellation.
9. Log/audit in a controlled way and keep dependencies updated.
10. Test boundaries, failure modes, and recovery.

~~~mermaid
flowchart TD
    A["Threat model"]
    B["API / input validation"]
    C["Least privilege"]
    D["Process / sandbox isolation"]
    E["Authenticated protocol"]
    F["Quota / timeout / backpressure"]
    G["Monitoring / audit / updates"]
    H["Reduced impact"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

No single layer guarantees everything. Defense in depth ensures a failure in one layer does not immediately compromise the entire system.

## 29. Lifecycle and Privilege Revocation

Isolation is not just startup state. Throughout the lifecycle, manage:

- Opened or passed handles and descriptors.
- Issued/rotated/revoked credentials and tokens.
- Active callbacks and subscriptions.
- Running workers/tasks.
- Sandbox policies and resource quotas.
- Plugin/library versions.
- External service sessions or connections.

On shutdown or unload, stop accepting new work, drain/cancel in-flight work, await callback quiescence, and only then close handles or free contexts. Dropping privileges while keeping a privileged descriptor can leave the process holding authority through that descriptor.

## 30. Supply Chain and Component Updates

Native libraries, runtimes, container images, and remote services all depend on the software supply chain:

- Are binaries from proper sources with valid signatures?
- Are dependencies on supported versions?
- Are similarly named libraries present in search paths?
- Do builds have reproducibility or clear provenance?
- Are there known vulnerabilities needing updates?
- Are plugins reviewed and signed prior to loading?

Do not treat package managers or internal registries as absolute proof of safety. Verify provenance, pin versions appropriately, apply controlled updates, and limit component privileges even from trusted sources.

## 31. Testing Security Boundaries

Testing should cover both normal paths and failure scenarios:

- Null, empty, oversized, badly encoded, or schema-invalid inputs.
- Native functions returning errors, crashing, or hanging.
- Plugins retaining pointers/callbacks past contract lifetimes.
- Child processes receiving off-allowlist environment/handles.
- Services returning mismatched versions or bad data.
- Expired, wrong-audience, or under-scoped tokens.
- Timeouts occurring while servers are still processing.
- Retries after side effects already occurred.
- Full queues, exhausted quotas, and overloaded dependencies.
- Sandboxes denying out-of-policy filesystem/network/syscall actions.
- Worker processes killed and host recovering.

Fuzzing, fault injection, process-kill tests, permission tests, and load tests uncover bugs missed by ordinary unit tests. Execute these in controlled test environments—never attempt sandbox escapes on production systems.

## 32. Isolation Level Selection Table

| Scenario | Potentially suitable option | Rationale |
| --- | --- | --- |
| Controlled internal library, high call frequency | In-process native module | Low overhead; shared fault domain is acceptable. |
| Third-party plugin | Separate process or dedicated sandbox | Restricts privileges and isolates crashes. |
| Parser handling untrusted files | Low-privilege worker process | Limits memory corruption impact and resource abuse. |
| Tool needing small, explicit system privileges | Process with specific capabilities/handles | Grants exact needed authority. |
| Internal service over network | Authenticated RPC + authorization + quotas | Internal network remains a trust boundary. |
| User- or tenant-supplied code | Strong sandbox or dedicated process/VM | Restricts cross-tenant access. |
| Component with very high isolation needs | VM/hypervisor or dedicated environment | Separate guest kernel and stronger policy isolation at higher cost. |

These are selection guidelines, not safety certifications. Inspect actual implementations, configurations, and threat models.

## 33. Diagnosing Protection and Isolation Failures

When a component accesses out-of-scope resources or disrupts the host, ask:

| Question | What to verify |
| --- | --- |
| Where does the code execute? | Same process, separate process, container, or VM? |
| Who controls identity? | Which user, token, service account, and groups? |
| Which permissions are granted? | Capabilities, ACLs, handle access masks, and network policies. |
| What crosses the native boundary? | Pointers, buffers, callbacks, exceptions, and ownership contracts. |
| Are inputs bounded? | Payloads, nesting, paths, URLs, and numeric ranges. |
| Are services authenticated? | Certificates, tokens, audience, scope, and expiry. |
| Are queues/resources bounded? | CPU, memory, connections, workers, and backlog. |
| Do timeouts stop operations? | Can server/native work continue after caller timeout? |
| Are secrets propagated/logged? | Environment, child processes, traces, and error outputs. |
| Is shutdown quiescent? | Are callbacks, workers, and handles still active? |

### 33.1. Common Symptoms

- **Native bug crashes the VM:** in-process native code without process isolation.
- **Runtime permission checks bypassed:** native code calls OS APIs directly.
- **Child has overly broad privileges:** inherited unnecessary handles, environment, tokens, or credentials.
- **Internal service invoked without authorization:** mistaking network location for authentication/authorization.
- **Request times out while server keeps burning CPU:** caller timeout does not automatically cancel server work.
- **Retries duplicate side effects:** missing idempotency or deduplication.
- **Worker exhausts host resources:** missing quotas, bounded queues, or cgroup/job limits.
- **Sandbox reads unexpected files:** overly broad mount/path/handle policies or capabilities.
- **Secrets appear in logs:** logging/redaction omitted at the boundary.
- **Unloading a plugin crashes:** code pointers/callbacks/threads had not reached quiescence.

## 34. Common Misconceptions

**"A managed runtime means all code running in the process is safe."** No. Native code can bypass managed memory checks and corrupt the process.

**"Try/catch catches all native errors."** No. Crashes, access violations, and heap corruption are not ordinary managed exceptions.

**"Loading a plugin as a separate module isolates it."** No if that module still lives in the same process/address space.

**"A separate process is a complete sandbox."** No. Processes still share the kernel and may be given overly broad permissions/handles.

**"Containers equal VMs."** No. Containers typically share the host kernel; VMs have separate guest kernels yet still depend on hypervisors and config.

**"Services on a private network can all be trusted."** No. Authentication, authorization, and validation are still required.

**"TLS means the request is safe."** No. TLS protects transport; data can still be invalid, malicious, or unauthorized.

**"Timeout means the operation has stopped."** No. Native/server work can continue until cancellation is handled.

**"A runtime sandbox automatically constrains every host function."** No. Host functions can grant overly broad capabilities or lack validation.

**"Running under a low-privilege user is enough."** No if the process retains privileged handles/tokens/descriptors or other granted capabilities.

**"Remote services cannot crash the caller."** They do not directly write into the caller's heap, yet response parsers, native transport libraries, or client bindings can still crash.

## 35. Self-Check Scenarios

**Scenario A — Native plugin.** A plugin is loaded into the same VM process. It writes to a bad address and corrupts the heap. Does the runtime guarantee protecting other managed objects? **No.** In-process native code can corrupt process state; process isolation is needed to isolate faults.

**Scenario B — Runtime permissions.** A wrapper forbids a module from reading files, yet a native extension calls OS APIs directly. What determines actual permissions? **Process credentials, handles, and OS policy**, not just runtime wrappers.

**Scenario C — Process sandbox.** A worker runs in a separate process yet under the same user as the host and receives all file handles. Is isolation sufficient? **Not necessarily.** Identity, handles, filesystem/network policies, and resources must be restricted.

**Scenario D — Internal service.** An API only checks that clients reside in a private subnet. Is that enough authentication? **No.** Network location does not prove identity; authentication and authorization are required.

**Scenario E — mTLS.** A valid client certificate calls a method deleting another tenant's data. How can this still be wrong? **mTLS authenticates the peer, not resource permissions; the service must authorize tenant and operation.**

**Scenario F — Input validation.** A response from an internal service contains deeply nested collections and huge payloads. Should it be trusted because the service is internal? **No.** Schema, depth, size, and resource limits are needed.

**Scenario G — Timeout.** A caller times out after 2 seconds while the server finishes writing data at 2.5 seconds. The caller retries and writes again. What mechanisms are needed? **Idempotency keys/deduplication and deadline/cancellation contracts.**

**Scenario H — WebAssembly.** A module can import only one host function `read_file(path)`, yet the host allows any path. Has the sandbox sufficiently restricted privileges? **No.** The host capability is too broad; restrict paths/resources per policy.

**Scenario I — Resource exhaustion.** A worker lacks permission to read secrets yet can spawn infinite tasks and allocations. Can it still cause harm? **Yes.** Availability requires CPU/memory/concurrency/queue quotas.

**Scenario J — Plugin unload.** The host removes a plugin from its registry, yet native callbacks can still fire. Can the binary be unloaded? **No.** Unregister, drain, and wait for a quiescence barrier before unloading.

**Scenario K — Container.** A container runs as root with access to host devices and broad capabilities. Can it be considered a safe sandbox? **No.** Evaluate user namespaces, capabilities, mounts, devices, syscalls, and kernel attack surface.

**Scenario L — Error response.** A native dependency returns a stack trace containing internal paths and tokens. Should it be forwarded verbatim to the caller? **No.** Categorize errors, redact, and return only appropriate information.

## 36. Key Takeaways

A runtime can protect the objects, types, and APIs it manages, yet does not automatically establish a security boundary for native code running in the same process. Native modules typically share the process address space and privileges; memory-safety bugs can crash or compromise the entire host process. When isolating untrusted plugins or parsers, consider separate processes with appropriate identities, capabilities, filesystem/network policies, and resource limits.

Process, container, VM, and WebAssembly sandboxes have distinct protection scopes; no mechanism automatically replaces a threat model and proper configuration. When calling external services, authenticate peers, authorize each operation/resource, protect transport, validate both requests and responses, and constrain secrets, quotas, queues, and time. Timeouts do not automatically stop work on the far side; retries need idempotency; shutdowns need quiescence. Defense in depth combines runtime checks, OS isolation, protocol security, resource controls, monitoring, and dependency updates to reduce impact when one protection layer fails.
