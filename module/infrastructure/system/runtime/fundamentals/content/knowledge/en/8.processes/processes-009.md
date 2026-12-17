# User Identity, Access Permissions, and Security Context

## 1. Why does a process need an identity?

On a system with multiple users or multiple services operating together, not every program is allowed to read every file, access every device, or control every process. The system needs to know **who or which component is requesting an operation**, what that operation is allowed to do, and which limits apply.

When a program runs as a process, the operating system typically attaches a **security identity/principal** along with related permission metadata to the process. When the process accesses files, opens connections, controls devices, or requests system services, the platform can use this context to decide whether to allow or deny.

This lesson belongs to the **Processes** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime** module. Runtime here refers to the mechanisms serving programs and software in general during execution, not tied to a specific language. Identity and access permissions are managed by the operating system, runtime, application, or service platform depending on resource type and protection boundaries.

Key questions:

- Under whose or which component's identity is the process running?
- What permissions and limits does that identity have?
- When creating a child process, how are identity and permissions inherited or changed?
- Is the process's identity the same as the user logged into the application?
- How do containers, background services, and embedded devices establish security context?

## 2. Concepts to distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | Information used to identify a subject. | User, service account, device, or process. |
| **Principal** | Subject recognized by a protection system and subject to policies. | An account, group, service account, or device identity. |
| **Authentication** | Verifying whether a subject proves its claimed identity. | Logging in with credentials, certificates, or device keys. |
| **Authorization** | Deciding which operations a subject may perform on which resources. | Allowing file reads, API calls, or service administration. |
| **Credential/token** | Data or structure used to prove/represent identity and permissions. | Login credentials, access tokens, certificates, OS access tokens. |
| **Permission** | Set of allowed or denied operations. | Read, write, execute, connect, administer. |
| **Security context** | Set of metadata used to evaluate an access request. | Identity, groups, privileges, labels, namespaces, integrity levels, and policies. |

**Authentication and authorization solve two different problems.** Authentication answers "who is the subject?"; authorization answers "what is this subject allowed to do in the current situation?". An authenticated user may still lack permission to read a specific file.

Similarly, **an account name is not the entire security context**. Two processes can run under the same account yet differ in groups, privileges, sandboxes, namespaces, or access policies. Conversely, an application can act on behalf of many different users when calling external services.

## 3. User identity and process identity

The logged-in user's identity and the identity attached by the operating system to a process are often related, yet not necessarily identical.

Examples:

- A user logs into a computer with a personal account and launches an application. The process typically starts with the permission context granted to that user.
- A background service may be started by the system under a dedicated service account, even without an interactive user.
- A server application may authenticate many clients. The server process still runs under one OS account, while each request carries its own application identity.
- An administrative tool may be launched with elevated permissions after a confirmation step or via a privilege-escalation mechanism.

Therefore, clarify **identity at which layer**:

1. User logged into the device.
2. Account or token used by the OS to control the process.
3. User/client authenticated with the application.
4. Service or device identity used when calling another system.

An HTTP request may carry customer A's token, yet the socket is opened by a server process running under service account B. When the server accesses a local file, the OS usually checks B's permissions; when the server calls another API, the target service may inspect A's token, B's credential, or a delegated service identity depending on design.

## 4. What does a process's security context contain?

A security context can contain multiple components. Not every platform uses the same structure or terminology.

| Component | Purpose |
| --- | --- |
| **User/account identity** | Identifies the account or principal performing operations. |
| **Group membership** | Indicates which groups the subject belongs to; can grant group-based permissions. |
| **Effective identity/credentials** | Identity or credential used by the OS when checking a specific operation. |
| **Privileges/capabilities** | Special or narrowly scoped rights granted to the subject. |
| **Access token/credential** | Structure representing identity, groups, permissions, or authentication metadata. |
| **Security labels/integrity level** | Classification labels, integrity levels, or additional isolation policies. |
| **Namespace/container context** | Scope within which identities and resources are visible or mapped. |
| **Application identity** | Application identity used when accessing external services, data, or APIs. |

An access decision can be modeled as:

~~~text
Access request =
    principal (subject)
  + object (resource)
  + operation (action)
  + current context

Decision =
    apply policy
  -> allow / deny / require additional authentication
~~~

For example, the same process wants to open two files:

- File A permits the service account to read: the request may succeed.
- File B only permits an administrators group to read: the request may be denied if the process does not belong to that group.

The decision also depends on parent directory permissions, ACLs, security labels, read-only modes, sandboxes, and additional policies.

## 5. Identities and groups in operating system models

### 5.1. User/group model

Many operating systems have users and groups. A process can carry a primary account identity along with supplementary groups. When accessing a file, the system checks the identity/groups against the file and directory permissions.

In Unix-like systems, common concepts include:

- **UID:** user identifier.
- **GID:** group identifier.
- **Supplementary groups:** additional groups the process may belong to.
- **Real UID/GID:** real identity tied to the process's origin/ownership per system rules.
- **Effective UID/GID:** effective identity typically used in many permission checks.
- **Saved IDs:** values retained in certain models to support controlled privilege switching.

These fields have OS-specific rules and limits. Do not assume every operating system has UIDs/GIDs or that every access call inspects only one value.

### 5.2. Tokens and security groups

Some operating systems use an **access token** or equivalent structure to describe a process's identity and permissions. A token may contain SID/user identity, groups, privileges, integrity level, and other metadata. When creating a process, the system can attach a specified token or inherit from the creating process, depending on permissions and APIs.

What these models share is that the OS needs a trusted context for permission checks; differences lie in credential structures, inheritance rules, and how permissions are represented.

## 6. Access permissions: from subject to resource

A resource (object) can be a file, directory, device, process, memory region, socket, system service, or application object. Access permissions define which operations are allowed on that resource.

| Resource type | Examples of controllable operations |
| --- | --- |
| **File** | Read content, write, execute, change permissions, delete, or rename. |
| **Directory** | List, traverse, create child files, delete entries, or modify permissions. |
| **Process** | Observe, send signals, read metadata, debug, or terminate. |
| **Device** | Read sensor data, write control commands, configure, or reset. |
| **Socket/network** | Open connections, bind ports, send/receive data, or administer configuration. |
| **API/service** | Invoke functions, read data, mutate state, or administer. |

### 6.1. Simple permissions and ACLs

A system may use owner/group/other permissions with read/write/execute bits. Another system may use an **Access Control List (ACL)** to specify granular permissions for multiple principals. Additionally, there may be role-based policies (RBAC), attribute-based policies (ABAC), security labels, or capabilities.

For example, group permissions might allow all operations team members to read logs; an ACL might grant extra read permission to a specific support account. An API might use a "viewer" role to allow reading reports while denying modifications.

### 6.2. File permissions do not decide all application permissions

A process may be able to read a configuration file at the OS level, yet the application still rejects the configuration if its signature is invalid. Conversely, a user may be authorized by the application to view a report, while the server process still needs its own OS permission to read the underlying stored data.

**Access control can exist across multiple layers:** operating system, runtime/sandbox, application, and target service. Being permitted at one layer does not mean being permitted at all layers.

## 7. How does a process receive and change its identity?

### 7.1. Inheritance during process creation

In many operating systems, a child process initially inherits part or all of its parent process's security context. The intent is to retain permissions needed for continuing work, though policy may allow the parent to specify another identity or require an authentication/elevation step.

~~~mermaid
flowchart TD
    P["Parent process<br/>Identity A + current permissions"]
    Q{"Process creation mechanism"}
    C1["Child process<br/>Inherits context per policy"]
    C2["Child process<br/>Runs under specified identity"]
    C3["Creation denied<br/>Insufficient permission or credential"]
    P --> Q
    Q -->|"Inherit"| C1
    Q -->|"Create with different identity"| C2
    Q -->|"Invalid"| C3
~~~

Inheritance does not necessarily mean every credential, handle, and permission is identical. Some resources may not be inherited, may be closed when creating a new process, or recreated per policy. The operating system validates the permissions of the requesting process and rules for assigning the new identity.

### 7.2. Running services under dedicated accounts

A background service should generally run under a dedicated account that has permission only for the directories, network ports, devices, and APIs needed for its task. If the service is exploited, the blast radius can be constrained by that account's permissions.

Service accounts need their own credential lifecycle and governance: who gets issued credentials, where credentials are stored, when they are rotated, how they are revoked, and how they are audited. Do not run every service under a full administrator account merely for deployment convenience.

### 7.3. Privilege elevation and dropping privileges

Some platforms allow a process to transition to a higher-privilege context after meeting conditions, such as user confirmation or a privileged service acting on its behalf. Privilege elevation must be tightly controlled because code executing in that context can impact far more resources.

Conversely, a process can **drop privileges** after completing an initialization step that requires elevated rights. For example, a service may open system resources using granted privileges and then switch to a restricted identity to process regular requests. Implementation and assurance levels depend on the OS; ensure there is no unintended path back to elevated privileges.

## 8. Application identity, end-user identity, and external services

In multi-tier software, the process's identity and the end user's identity often differ:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Client application
    participant S as Server service
    participant D as Data service
    U->>A: Log in
    A->>S: Send request with user token
    S->>S: Authenticate and authorize at application layer
    S->>D: Call service using issued credential/identity
    D-->>S: Return data per policy
    S-->>A: Controlled result
    A-->>U: Display result
~~~

In the diagram:

- The client may run under the user's personal OS account on their machine.
- The server service may run under a dedicated service account.
- The user token represents the user at the application layer.
- The data service may check the server service's credential, the forwarded user token, or both depending on design.

If the server checks the token only at login and skips per-resource authorization checks, a user can access data outside their permitted scope. Therefore, **authenticating once does not replace per-operation authorization for sensitive actions**.

### 8.1. Impersonation and delegation

Some systems allow a process to **impersonate** (temporarily represent a user) when accessing resources, or **delegate** credentials to call another downstream service. Both mechanisms require careful design:

- Which identity is being used for the current operation?
- How long does the impersonation scope last?
- Is forwarding credentials to the next service permitted?
- Does the target service verify the user, the intermediary service, or both?
- When the operation finishes, is the original context reliably restored?

If user representation is not properly scoped, an intermediary service could unintentionally exercise the user's privileges for unintended operations.

## 9. Principle of least privilege

**Least privilege** is the principle of granting a process or principal only the minimum permissions needed to complete its task, within the required scope and duration.

Examples:

- A log-reading service only needs read access to the log directory and write access to its own log area, not machine-wide admin rights.
- An image-processing process only needs to read input files and write to the output directory, not access system credentials.
- An email-sending worker only needs mail-sending credentials and required data, not permission to modify the user database.
- A sensor device only needs to read sensors and send records to configured endpoints, not permission to modify firmware.

This principle applies to both **OS permissions** and **application permissions**. A process running under a restricted account can still hold an overly broad API token; conversely, a restricted application token helps little if the process holds OS admin privileges and gets compromised.

### 9.1. Capabilities and scoped permissions

Instead of granting an identity broad permissions, a system may issue a **capability** or handle allowing only certain operations on a specific resource. For example, a worker receives a single read-only handle to one file; it needs no permission to traverse the entire filesystem.

Capabilities emphasize rights bound to accessing a specific object. Operating systems and runtimes implement this concept differently; not every API named "capability" shares the exact same protection model.

### 9.2. Restricting permissions by time and environment

Permissions should be bounded across time, resources, and context:

- Credentials have expirations and can be revoked.
- Tokens carry only necessary scopes.
- Processes can access only designated working directories or devices.
- Sandboxes block unnecessary APIs or paths.
- Workers receive only data for the current task rather than the entire data store.

## 10. Sandboxes, containers, and isolation layers

A **sandbox** restricts what a program can observe or manipulate, even if its underlying identity holds broader permissions in the outer environment. A sandbox can restrict the filesystem, network, devices, APIs, memory, or interactions with other processes.

A **container** typically combines multiple kernel and platform mechanisms to isolate processes, limit resources, and alter the system view. A container can use a user namespace to map internal UIDs/GIDs to different values on the host. Thus, a user with UID 0 inside a container does not necessarily hold equivalent root privileges on the host.

| Mechanism | What is restricted or altered |
| --- | --- |
| **User namespace / identity mapping** | How user and group IDs are mapped across scopes. |
| **PID namespace** | Which processes and PIDs the container sees. |
| **Mount/filesystem isolation** | Filesystems and mount points accessible to the process. |
| **Network namespace** | Visible network interfaces, addresses, and scope. |
| **Capabilities/privileges** | Subset of special privileges the process is permitted to use. |
| **Seccomp or system call filtering** | Which system calls the process is permitted to invoke. |
| **Security labels/policy** | Additional policies based on labels and protection domains. |

Containers do not guarantee security automatically. Mount configuration, user permissions, capabilities, management sockets, credentials, and the host kernel all affect the isolation boundary. A process running in a container with overly broad privileges can still pose risks to data or systems outside the intended scope.

## 11. Security context in embedded environments

Embedded devices may lack user accounts and processes like servers, yet still need to determine **who or which component is permitted to control the device**.

Identities in an embedded system may include:

- Device identity provisioned during manufacturing or registration.
- Firmware/bootloader identity verified by cryptographic signature.
- Operator or remote controller identity.
- Task identity or privilege domain in an RTOS that supports protection.
- Peer service/device identity when exchanging data.

A microcontroller without an MMU can still validate credentials at the protocol layer, verify firmware signatures, restrict control commands, or use an MPU if hardware supports it. However, memory isolation between software modules may be more limited than on a multi-process operating system.

For example, a temperature sensor sends data to a server using its own device certificate. The server authenticates the device before accepting records. A firmware update command requires a valid signature and may require separate administrative authorization. A device identity used for connecting does not mean a technician is authorized to alter configuration.

## 12. Risks of mismanaging identity and permissions

| Design/configuration flaw | Possible consequence |
| --- | --- |
| Using admin accounts for every service | A compromise in one service can impact the entire system. |
| Sharing credentials across many processes | Hard to attribute operations, hard to revoke individually, and widens blast radius. |
| Storing tokens or passwords in unprotected logs/configs | Credentials can leak to unauthorized people or processes. |
| Skipping per-resource permission checks | Authenticated users can access data outside their scope. |
| Unintended inheritance of broad permissions | Child processes gain rights beyond job needs. |
| Confusing container UID with host UID | Misconfiguring permissions or misjudging protection boundaries. |
| Failing to revoke old credentials | Decommissioned services or devices can still access the system. |
| Enforcing controls only in the app, ignoring OS permissions | An app bug can escalate to unintended filesystem or device access. |

A practical rule is to **verify identity, grant least privilege, bound scope, and audit sensitive operations**. Credentials must be protected at rest and in transit; when suspected compromised, revocation or rotation mechanisms must exist.

## 13. End-to-end example: document-processing service

Suppose a service receives documents from multiple customers, stores temporary files, converts formats, and writes results:

1. The **service process** runs under a dedicated OS account. This account can only read needed config, write to the temp directory, and access the storage endpoint.
2. **End users** log into the application and receive tokens representing their identity and access scope.
3. When a request arrives, the service validates the token and checks whether the user has permission to process that document.
4. The service spawns a **worker** with appropriate permissions. The worker may inherit a restricted OS context or run in its own sandbox.
5. The worker reads the input file from an authorized area, performs conversion, and writes the result to an allowed output area.
6. When saving results remotely, the service uses a service credential or user delegation mechanism per design.
7. Logs record request IDs, relevant identities, and outcomes, without logging secret credential values.

If the worker is exploited, restricted permissions and the sandbox can limit its reach. If a user's token is revoked, subsequent requests must be rejected per application policy. If the service OS account is compromised, the impact depends on what permissions that account was granted on the host.

This example illustrates that an operation can traverse multiple identity layers: **user → application → service process → worker → storage service**. Each layer must know which identity is active and which permissions are being checked.

## 14. Diagnosing access errors

When a process receives an "access denied" error, do not check only the account name. Determine precisely:

| Question | Why it matters |
| --- | --- |
| Which process performed the operation? | A program name may have multiple PIDs or different workers. |
| Which namespace does the PID belong to? | The same process can have different PIDs inside a container vs. on the host. |
| What is the effective identity? | May differ from the logged-in user account or application identity. |
| Which groups/privileges/capabilities are present? | Permission may come from groups or special rights, not just the primary account. |
| What is the specific resource and operation? | Read, write, execute, open connection, or administer have different policies. |
| Which ACLs/labels/sandboxes apply? | Permission at one layer may be blocked by another layer. |
| Is the application credential valid and properly scoped? | The OS permitting a socket does not mean the target API accepts the token. |
| Did permissions change after the process launched? | The process may have dropped privileges, elevated, or switched impersonation context. |

### Inspection procedure

1. Identify the process and timestamp when the operation occurred.
2. Read the actual security context of the process/thread using platform tools.
3. Identify the resource, path, or endpoint and the exact denied operation.
4. Check ownership, groups, ACLs, capabilities, labels, and sandbox policies.
5. For an API/service, check the token, audience/scope, expiration, and identity seen by the target service.
6. Check inheritance, impersonation, delegation, or privilege elevation/dropping along the path.
7. Grant the minimum required permission and re-verify using the actual process.

Do not fix errors by granting full administrative privileges before knowing exactly which layer denied the operation. Doing so can mask misconfigurations and expand risk.

## 15. Self-check scenarios

**Scenario A — Logged-in user yet process runs under a service account.** When the service opens a local file, which identity does the OS typically check? **The service process's OS identity**, unless the application uses impersonation or another platform-supported context.

**Scenario B — API rejects user.** The server process has permission to read the database, yet the customer's token lacks permission to view the record. Should more OS permissions be granted to the process? **That does not solve the right problem.** This is an authorization decision at the application/service layer; check the principal and record policy.

**Scenario C — Child process has overly broad permissions.** A worker only needs to read one file yet inherits all privileges of an administrative process. What is the risk? **The worker can access far more resources than the task requires**, expanding the blast radius if buggy or exploited.

**Scenario D — Root inside a container.** A process sees UID 0 inside a container. Can we conclude it has full root privileges on the host? **No.** User namespaces, capabilities, mounts, and host policies can restrict actual privileges.

**Scenario E — Two processes with the same UID.** Are they guaranteed to have the same permission level? **No.** Different groups, capabilities, tokens, sandboxes, namespaces, and policies can yield different security contexts.

**Scenario F — Device sending data.** The server accepts a valid device certificate. Does that mean the device operator is authorized to update firmware? **No.** Device identity and operator permissions are two distinct principals/policies.

**Scenario G — Service needs to read a file.** File permissions allow it, yet the sandbox blocks directory access. Why does it still fail? **Permissions are checked at multiple layers.** Being allowed by file permissions does not remove sandbox restrictions or additional protection policies.

## 16. Key takeaways

**Identity** identifies who the subject is; **authentication** verifies proof of identity; **authorization** decides what the subject is allowed to do; **security context** gathers the information and policies used to make the decision. A process typically runs under an OS identity, though that identity may differ from the end user or credentials the application uses when calling services.

When analyzing an operation, identify **the exact process, effective identity, groups and special privileges, resource, action, and active policy layers**. Controlling inheritance, privilege elevation/dropping, sandboxes, and credentials helps limit blast radius. The principle of least privilege applies across local machines, servers, containers, and embedded devices, independent of programming language.
