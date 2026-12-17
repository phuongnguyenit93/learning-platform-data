# Least Privilege and Resource Access Permissions

## 1. Why Must a Runtime Control Access Permissions?

A program may need to read configuration files, write logs, open sockets, access databases, spawn child processes, or use devices. Every operation consumes a specific permission. If a process holds full administrative privileges when it only needs to read one directory and listen on one port, a bug in the program can cause far greater damage than its actual functionality warrants.

The **principle of least privilege** requires each component to receive only the permissions needed to complete its task, within the required scope and duration. When explicit permission is absent, an action should be denied under **deny by default**.

Access permissions are not merely an attribute of a user account. The runtime and operating system coordinate identities, credentials, policies, handles, sandboxes, and resource boundaries to decide whether an operation is allowed.

This lesson belongs to the **Security and Isolation** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independently of programming languages. The focus is on identifying which principal requests an operation, which resource is accessed, which policy permits it, and how to limit damage if a component fails or is compromised.

| Term | Meaning |
|---|---|
| **Principal** | The entity recognized in an access decision: user, process, service, or workload |
| **Identity** | Identifying information for a principal |
| **Credential** | Proof used to authenticate an identity |
| **Privilege** | Level of authority or ability to perform an operation |
| **Permission** | Specific right on a resource or action |
| **Policy** | Rules deciding which operations are allowed |
| **Least privilege** | Granting only the minimal permissions needed for a task |
| **Deny by default** | Defaulting to denial if no explicit allow rule exists |
| **Capability** | Token/handle carrying scoped access authority |
| **Isolation** | Preventing a component from unauthorized access to or impact on others |
| **Sandbox** | Execution environment with restricted capabilities and resources |
| **Audit** | Recording access events for review and investigation |

## 2. Identity, Authentication, and Authorization

These three steps answer three distinct questions:

1. **Identity:** Which principal is being referenced?
2. **Authentication:** What evidence confirms that principal?
3. **Authorization:** Is the authenticated principal allowed to perform this action on this resource?

For example, a service authenticates successfully using a workload identity. That does not mean the service is allowed to read every file or query every database. Authorization must still check specific permissions.

A principal can be a user, process, service account, container, VM, plugin, remote client, or workload. Do not equate a process with a logged-in user: a process may run under a service account, inherit a token from a parent, or act on behalf of a user when calling downstream.

Credentials such as passwords, certificates, access tokens, or keys prove identity or delegated authority; they do not automatically permit every operation. A token may only carry scope to read a single resource, apply only to a single audience, or expire after a set interval.

## 3. Least Privilege and Deny by Default

To apply least privilege, determine what a component needs to do, on which resources, within what scope, and for how long. A service that only reads configuration should have read permission on the specific file, not write permission on the entire system directory. An image-processing worker only needs the job's input/output buckets, not administrative permissions on the storage account.

~~~text
authorize(principal, action, resource):
    if explicit_deny_matches(...):
        return DENY
    if explicit_allow_matches(...):
        return ALLOW
    return DENY
~~~

This is an illustrative model; allow/deny evaluation order depends on the policy engine. The principle is that without explicit permission, access is denied. A newly created resource should not automatically be open to all principals.

Narrower permissions reduce the **blast radius**. If a process is exploited, an attacker can only leverage the permissions the process holds or manages to obtain. Least privilege does not eliminate bugs or compromises; it limits what a flaw can do.

## 4. Resource, Action, and Scope

An authorization decision should evaluate at least:

~~~text
principal + action + resource + context -> decision
~~~

| Principal | Action | Resource | Illustrative decision |
|---|---|---|---|
| Image worker | Read | Input object of current job | Allow |
| Image worker | Write | Output prefix of current job | Allow |
| Image worker | Delete | Shared production bucket | Deny |
| Monitoring agent | Read | Metrics endpoint | Allow |
| Monitoring agent | Write | Application configuration | Deny |
| Guest process | Access | Unassigned host device | Deny |

Scope can be bounded by resource ID/path, tenant, project, environment, region, operation, request/job ID, or time. `read` permission on a specific bucket is narrower than administrative permission over the entire storage account.

Permission to read a file does not necessarily allow listing the containing directory. Access to a table does not equate to permission to create databases or alter roles. Object-level actions and namespace administration actions must be clearly distinguished.

## 5. Access Control Models

### 5.1. DAC – Discretionary Access Control

The owner of a resource can grant permissions to other principals within system policy limits, such as an owner granting file read/write access to a user or group. DAC is flexible, but permissions can sprawl if owners propagate grants without oversight.

### 5.2. MAC – Mandatory Access Control

Centralized policies and security labels govern access; owners generally cannot arbitrarily modify rules. For instance, resources carry classification labels and principals hold corresponding clearances. MAC suits environments needing consistent policy enforcement, but requires a clear labeling model.

### 5.3. RBAC – Role-Based Access Control

RBAC assigns permissions to roles and assigns principals to roles, such as `operator`, `auditor`, or `service-reader`. This is convenient to administer by function, though overly broad roles or stacking multiple roles can yield effective permissions exceeding actual need.

### 5.4. ABAC – Attribute-Based Access Control

ABAC makes decisions based on attributes of the principal, resource, action, and context. For example, only allowing a service to read objects belonging to the request's tenant within a designated environment. Policies are flexible but depend on attribute integrity and require decision explainability.

### 5.5. Capability-Based Access

A capability is a token/handle carrying specific operation rights on a resource. A principal can only use the capabilities it has been granted. This model is useful for sandboxes, plugins, and delegation; it requires managing capability transfer, revocation, and lifetime.

| Model | Decision basis | Control point |
|---|---|---|
| DAC | Owner and ACL | Permission propagation |
| MAC | Classification and clearance | Labeling model |
| RBAC | Role membership | Overly broad roles |
| ABAC | Attributes and context | Attribute integrity/complexity |
| Capability | Token/handle with specific rights | Token lifetime/revocation |

A system can combine multiple models—for example, RBAC to assign roles, ABAC to check tenant/environment, and capabilities to restrict specific operations.

## 6. Process Privileges in the Operating System

When a process starts, the OS attaches an identity and credentials to it. Depending on the platform, these may include user/group IDs, effective identity, privileges/capabilities, access tokens, namespaces, a sandbox context, and resource limits.

Child processes often inherit part of the environment, identity, handles, and privileges from the parent. When spawning a child process, determine:

- Which user/group or token is used.
- Which environment variables are passed.
- Which handles are inherited.
- Working directory and file access.
- Network/device access.
- Resource limits and sandbox policy.

If a parent holds broad privileges and spawns a child without reducing them, the child may inherit unnecessary authority. A privileged helper should expose a narrow set of operations, validate inputs, and authenticate the caller; it should not become an arbitrary gateway to run commands with administrative privileges.

## 7. Privilege Escalation and Dropping Privileges

**Privilege escalation** occurs when a principal obtains higher privileges than policy intends. Causes can include vulnerabilities in privileged helpers, leaked credentials, overly permissive files/configs, inherited handles, untrusted plugins, misconfigured sandboxes, confused deputy flaws, or TOCTOU races.

A service may need elevated privileges during bootstrap and then drop them before handling untrusted requests. However, simply switching user identity is insufficient if the process retains privileged handles, tokens, mounts, or broad capabilities. Every resource access path must be inventoried.

If elevated privileges are needed only for a single operation, delegate authority for a short window and then revoke it. Short-lived credentials and per-request capabilities reduce the window during which an attacker can abuse exposed authority.

## 8. Ambient Authority and Confused Deputy

**Ambient authority** is authority that code can exercise simply because it runs in a privileged process/context, even when the caller did not explicitly pass a capability. For example, a plugin loaded into a process with permission to read all files calls the host's general file API and accesses paths outside its intended scope.

**Confused deputy** occurs when a highly privileged component performs an operation on behalf of a caller without checking whether the caller has permission on the specific resource. For example, a service with write access to a shared directory accepts an arbitrary path from a client and uses its own privileges to write the file without checking tenant/scope.

Reduce risk by passing authorized capabilities or resource references instead of arbitrary paths; binding requests to caller identity; checking permissions per resource/action; restricting helper APIs; using per-tenant/per-job credentials instead of global credentials; and auditing the original actor.

## 9. File and Directory Access Permissions

Filesystems typically have read, write, execute/search, and metadata ownership permissions. A service may only need to read one config file, write logs to its own directory, and create temporary files in a restricted area; it does not need permission to modify executables or secrets belonging to other services.

If an API accepts paths from input, `../` or symlinks can cause access to escape the intended directory. Checking a path string prefix alone is insufficient in many cases because canonicalization, symlinks, and races can change the target.

**TOCTOU (time-of-check to time-of-use)** occurs when a program checks a path/permission at time A, but the object changes before it is used at time B. For example, a program verifies a path is safe, and then an attacker swaps a symlink before the file is opened.

A safer design is to open the resource via an API enforcing root/directory constraints, obtain a handle to the actual object, verify the handle's metadata, and perform operations through that handle. This narrows the gap between check and use.

## 10. Network Access Permissions

Network privileges may allow connecting to specific endpoints, listening on ports, accessing subnets/services, using proxies, or sending data to a destination allowlist.

- **Ingress policy:** who can connect into the service?
- **Egress policy:** where can the service connect outbound?

Controlling inbound traffic alone is insufficient if a compromised process can still call any external endpoint. Egress restrictions help limit data exfiltration and lateral movement.

An IP address alone is not a durable identity in all environments. Workload identities, certificates, mutual TLS, or service policies may be required to authenticate peers and authorize operations. If policy uses hostnames, consider DNS resolution, redirects, and changing IP addresses to avoid checking one destination and connecting to another.

## 11. Device and Kernel Interface Permissions

GPUs, cameras, microphones, USB, serial ports, and accelerators can access sensitive data or perform actions outside the process. Least privilege should grant only the needed devices, restrict device nodes/APIs by workload, avoid passing through an entire device when a single function suffices, control DMA/IOMMU, and revoke handles when the workload finishes.

A process should not receive access to every device simply because one small module needs a camera or GPU. Device administration permissions should also be separated from ordinary usage permissions.

## 12. Capabilities and Handles as Specific Access Rights

Rather than giving a plugin access to the entire filesystem and passing a path, the host can open the authorized file and pass only the appropriate handle. In an object-capability model, a principal can only act upon objects for which it holds a capability/reference.

Capabilities can be delegated with a narrower scope. However, copied capabilities can be difficult to revoke. Some designs use indirection, generations/versions, expiration, or revocation lists to invalidate issued rights. Balance immediate revocability against the per-use checking overhead.

## 13. Sandboxes and Isolation Boundaries

A sandbox limits the permissions a program can use. Mechanisms may include:

- Restricting system calls/APIs.
- Restricting filesystem views and network namespaces.
- Restricting user/process namespaces.
- CPU, memory, PID, and I/O quotas.
- Device allowlists.
- Restricting loading of modules/native extensions.
- Restricting IPC and handle inheritance.

~~~mermaid
flowchart TD
    A["Physical / cloud infrastructure"] --> B["Host OS and hypervisor"]
    B --> C["VM or container boundary"]
    C --> D["Process identity and OS policy"]
    D --> E["Runtime sandbox / capabilities"]
    E --> F["Application module"]
    F --> G["Specific resource handles"]
~~~

A sandbox needs a clear threat model. A sandbox suitable for containing damage from a buggy plugin may not withstand an attacker exploiting the kernel/hypervisor. Shared folders, shared memory, clipboards, passthrough devices, host sockets, and management agents can all create communication paths across boundaries, so each path needs its own policy.

## 14. Resource Limits Are Also Part of Isolation

A workload does not need permission to read files to impact other workloads. It can consume CPU, memory, threads/PIDs, disk I/O, network bandwidth, or queue capacity.

Resource controls may include CPU quotas/weights, memory limits, PID/thread limits, descriptor limits, disk quotas, I/O throttling, network rate limits, bounded queues, concurrency caps, and execution deadlines.

Availability is a security goal: resource exhaustion can prevent a service from serving legitimate users. Quotas and fair scheduling reduce the noisy-neighbor effect. However, quotas do not replace authorization: quotas limit consumption volume, whereas authorization decides resource/action access rights.

## 15. Temporary Permissions and Authority Lifecycle

Access permissions also have a lifecycle:

1. Create an identity or authenticate the principal.
2. Grant permissions/capabilities for the task.
3. Use them within the permitted scope and duration.
4. Delegate narrower permissions if needed.
5. Revoke when the job/request completes or the credential expires.
6. Audit grants, usage, and revocations.

**Just-in-time privilege** grants short-lived permissions for an approved operation. **Short-lived credentials** reduce exposure if leaked, but require handling refresh, clock skew, and in-flight requests. Revoking a permission can block new operations without necessarily canceling running ones; policy must specify whether to wait for completion, cancel, or allow until lease expiry.

## 16. Plugin and Extension Permissions

Plugins typically run in the same process as the host and can thus inherit the host's permissions and memory access if not sandboxed. The host should grant capabilities by function: reading selected inputs, writing dedicated outputs, logging through an interface, calling allowlisted services, and operating within a resource budget/deadline.

The host needs to determine plugin identity, version, trust level, and granted capabilities. A plugin update should not automatically receive broader permissions merely by keeping the same name.

If a plugin is untrusted, running it in a separate process or VM allows using an OS boundary instead of relying solely on in-process conventions. Process boundaries add IPC overhead but reduce the plugin's ability to directly access host memory.

## 17. Permissions in Process Trees and Service-to-Service Calls

A service may spawn child processes or call other services. Authority should not propagate unconditionally in full:

- Pass only necessary environment variables.
- Do not inherit all handles.
- Use dedicated identities for child workloads.
- Restrict token scope/audience.
- Grant file/network capabilities per task.
- Restrict process creation and executable search paths.
- Record the original caller when an intermediary service calls downstream.

If service A calls service B on behalf of a user, B needs to know the original actor or receive a delegation token with explicit scope. If B only sees A's broad identity, it may become a confused deputy.

## 18. Auditing and Explaining Access Decisions

An important audit event should record the principal/identity, action, resource, allow/deny decision, policy/rule, context/version, and request/correlation ID.

Denial logs help detect unauthorized access or missing permission configuration. Allow logs for sensitive operations support investigation when credentials are abused. Not every routine read needs logging if cost is prohibitive; policies can be chosen by resource type.

Do not log raw tokens, passwords, or private keys. Audit logs require access control, integrity, and retention. Policy engines should explain which rule matched or the reason for denial so operators can distinguish valid permission blocks from misconfigurations, avoiding granting broad permissions just to "make it work."

## 19. Example: Worker Allowed Only to Read Input and Write Job Output

Suppose an image worker processes objects for job `J42`:

~~~text
principal: image-worker/J42

allow:
    read  -> input/J42/*
    write -> output/J42/*
    call  -> image-metadata-service/read

deny:
    delete -> any
    read   -> input/other-job/*
    write  -> production-config/*
    admin  -> storage-account
~~~

The worker does not need bucket administrative credentials. The host/orchestrator grants capabilities scoped to the job's input/output prefixes. When the job completes, the capabilities expire or are revoked. If the worker is exploited, impact remains bounded provided policies and boundaries are enforced properly.

## 20. Least Privilege Design Process

1. List principals: users, processes, services, plugins, and workloads.
2. List resources: files, networks, databases, devices, processes, and remote services.
3. List actions: read, write, execute, create, delete, administer, or delegate.
4. Determine minimal permissions for each task.
5. Choose a policy model: ACL, RBAC, ABAC, or capability.
6. Apply deny-by-default and explicit allow.
7. Separate bootstrap/admin operations from request handling.
8. Drop privileges after bootstrap and avoid inheriting unnecessary handles.
9. Bound resources with quotas, deadlines, and concurrency caps.
10. Revoke credentials/capabilities when the scope ends.
11. Audit allow/deny decisions and verify authority provenance.
12. Test negative cases, cross-tenant access, and privilege escalation paths.

Tests must verify that principals from other tenants cannot read data; workers cannot access paths outside the root; plugins cannot call ungranted host APIs; child processes do not inherit unnecessary secrets/handles; expired tokens do not initiate new requests; and services cannot exceed quotas by creating unbounded threads/connections.

## 21. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Successful login means permission to do anything." | Authentication verifies identity; authorization decides each action/resource. |
| "Least privilege applies only to users." | Processes, services, plugins, and workloads also need minimal privileges. |
| "Running under a non-admin user is already safe." | A process may still hold privileged handles, tokens, or capabilities. |
| "Deny-by-default makes the application unusable." | Explicit allow is needed for valid tasks; default deny prevents unintended exposure. |
| "Many small roles always mean small permissions." | Roles can accumulate into broad effective permissions. |
| "A capability is just another name for a pointer." | A capability carries authority and policy; a raw pointer does not enforce rights by itself. |
| "An in-process plugin is isolated from the host." | Plugins typically inherit process privileges and memory access. |
| "Checking a path and then opening it is safe." | TOCTOU/symlinks can alter the object between check and use. |
| "Blocking inbound network traffic is enough." | Egress policies are also needed to restrict outbound connections. |
| "Quotas replace authorization." | Quotas limit consumption volume; authorization controls access permissions. |
| "Revoking a token stops every operation immediately." | In-flight operations may continue depending on the contract. |
| "An intermediary service can use its own privileges on behalf of users." | Delegation and original-actor checks are needed to avoid confused deputy issues. |
| "VMs/containers guarantee absolute isolation." | Host, kernel, hypervisor, and shared resources remain in the trust boundary. |
| "Auditing only needs to record the username." | Principal, action, resource, decision, context, and correlation ID are needed. |

## 22. How to Think About Least Privilege

~~~text
              PRINCIPAL / IDENTITY
                      |
              REQUESTS AN ACTION
                      |
           ACTION + RESOURCE + CONTEXT
                      |
               AUTHORIZATION POLICY
                 /           \
              ALLOW          DENY
                |              |
        NARROW CAPABILITY   AUDIT / REJECT
                |
         USE WITHIN SCOPE
                |
       EXPIRE / REVOKE / RELEASE
                |
          AUDIT AND REVIEW
~~~

Least privilege bounds authority by principal, action, resource, context, and time. Identity indicates who is requesting; credentials authenticate the principal; authorization decides the specific operation; isolation and quotas limit impact when a component deviates from expected behavior.

When designing a runtime or service, determine **under which identity the process runs, which permissions are inherited, which resources may be accessed, at which boundaries policies are checked, what scope/lifetime capabilities have, and how permissions are revoked**. Deny-by-default, narrow capabilities, dropping privileges after bootstrap, explainable audits, and negative-case testing help bound blast radius in software runtimes in general, independently of any specific programming language.
