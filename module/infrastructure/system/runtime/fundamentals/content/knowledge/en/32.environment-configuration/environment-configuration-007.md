# Execution Identity, Permissions, and Inherited Resources

## 1. Why do execution identity and inherited resources matter?

A program does not run in a vacuum. When the operating system creates a process or a runtime starts a worker, the program runs under an **execution identity** and receives an initial set of permissions and resources. That identity dictates which files the program can read, which network ports it can bind, which devices it can access, and which administrative actions it can perform.

A child process can also inherit part of its parent process's state: environment variables, working directory, file descriptors or handles, already-granted access rights, resource limits, signal state, and various execution attributes. These resources are not merely convenience data; they can carry **authority** — the capability to perform actions the child could not independently acquire with its current privileges.

If a service runs under an overly privileged account, or inadvertently passes sensitive file descriptors, tokens, or environment variables to a child process, a bug in the child can impact far more resources than intended. Conversely, if a process lacks needed groups, privileges, or handles, it may start up cleanly yet fail when executing work.

This lesson belongs to the **Environment Configuration** chapter of the **RUNTIME_FUNDAMENTALS — Understanding runtime independently of programming languages** module. Here, runtime refers to the runtime of programs and software in general, not specific to a single programming language. The content focuses on processes, services, workers, and child processes across operating systems; POSIX/Linux and Windows examples are separated because credential models, handles, and process creation differ in important ways.

After this lesson, learners will be able to:

- Distinguish application user identities from OS-level process identities.
- Understand user/group identities, effective credentials, tokens, privileges, and capabilities.
- Explain why actual permissions depend on both identity and opened or inherited resources.
- Identify environment variables, working directories, file descriptors, handles, and resource limits passed to child processes.
- Distinguish fork, exec, and Windows process creation APIs.
- Design privilege separation and least privilege.
- Prevent unintended leaks of handles, secrets, and privileges.
- Inspect identity and execution state when troubleshooting incidents.

## 2. What is execution identity?

**Execution identity** is the identity the operating system uses to evaluate a process or thread's permissions when accessing resources. Depending on the platform, identity can include user IDs, group memberships, security identifiers, access tokens, credentials, or related security attributes.

Do not confuse execution identity with:

- **Application user:** a human logged into the application, e.g., a customer with a system account.
- **Service identity:** the account or principal a service runs as on the host.
- **Process identity:** the OS identity bound to a running process.
- **Thread identity/impersonation context:** an identity or token temporarily applied to a thread in certain models.

A web server may serve thousands of application users while all requests execute inside worker processes running under the exact same service identity. If an application needs to access resources on a user's behalf, it must use controlled delegation/impersonation mechanisms; OS permissions cannot be inferred from an application database user ID.

## 3. Identity, authentication, and authorization

Three related yet distinct concepts:

- **Identity:** which principal is performing the action?
- **Authentication:** how is that principal verified?
- **Authorization:** what is the authenticated principal permitted to do on a specific resource?

Process identity is normally established when a service manager, shell, or API creates the process. The operating system then checks operations against credentials/tokens and security policies.

A process with a valid identity can still be denied access due to ACLs, mandatory access control, sandboxes, capabilities, or other policies. Conversely, a process may access a resource via an already-opened, inherited handle even if its current privileges would not allow opening that resource anew.

## 4. Identity and permissions are two parts of an access decision

Access decisions typically depend on multiple factors:

1. Principal identity and group membership.
2. Privileges or capabilities attached to the process/thread.
3. Resource ACL or policy.
4. Security context of the operation.
5. Pre-authorized handles/descriptors already held.
6. Additional constraints such as namespaces, sandboxes, integrity levels, or mandatory policies.

~~~mermaid
flowchart TD
    A["Process performs operation"]
    B["Execution identity"]
    C["Privileges / capabilities"]
    D["Resource ACL / policy"]
    E["Held handle / descriptor"]
    F["Sandbox / namespace / context"]
    G{"Access check"}
    H["Allow"]
    I["Deny"]
    A --> G
    B --> G
    C --> G
    D --> G
    E --> G
    F --> G
    G --> H
    G --> I
~~~

This diagram is a conceptual model. Operating systems evaluate these factors in varying orders and mechanisms; certain operations on an already-open handle bypass the full path lookup and permission checks required when opening a resource fresh.

## 5. User and group identities on POSIX

In the POSIX model, processes have user IDs and group IDs. On Unix-like systems, common concepts include:

- **Real UID/GID:** the underlying identity associated with the process, typically reflecting who launched it.
- **Effective UID/GID:** credentials commonly checked in permission evaluations.
- **Saved set-user-ID/set-group-ID:** values allowing certain programs to switch between a saved privilege context and the current context.
- **Supplementary groups:** additional groups of which the process is a member.

Exact API names and semantics depend on POSIX and the OS. Linux also maintains specialized credential fields for internal or filesystem permission checks.

### 5.1. Why effective identity matters

A program may carry the caller's real UID while having a different effective UID due to how it was launched or special configurations. In many filesystem permission checks, effective credentials are decisive.

Never inspect only one UID value and assume you understand the process's entire privilege set. Inspect real/effective/saved IDs, supplementary groups, capabilities, and relevant policies.

### 5.2. Supplementary groups

A user can belong to multiple groups. A process receives its supplementary group list at creation from system configuration or via sufficiently privileged operations. Group membership can grant read/write access to directories, devices, or sockets.

If a service needs group-based resource access, confirm the group actually exists in the running process's credentials, not just in the host's account configuration.

## 6. Access tokens on Windows

Windows uses an **access token** to describe the security context of a process or thread. A token can contain:

- User SID.
- Group SIDs and enabled/deny-only states.
- Privileges granted to the token.
- Restricted SIDs or restriction metadata.
- Integrity level and other security attributes.
- Impersonation information when a thread uses its own token.

When a process opens a resource, Windows evaluates the token against the object's security descriptor/ACL. A thread can impersonate a client in some server models, causing thread operations to be checked against the impersonation token rather than solely the process's primary token.

Do not equate an access token with a mere username. Two processes running as the same user can hold tokens with different privileges, group states, integrity levels, or restrictions.

## 7. Privileges, capabilities, and resource permissions

A **privilege** generally refers to permission to perform a specialized system operation. A **capability** is a model representing fine-grained rights so a process only receives specific required permissions.

Examples of capabilities/rights:

- Binding to a privileged network port type.
- Modifying system properties.
- Accessing devices.
- Managing other processes.
- Reading a specific set of files or directories.

Having read permission on file A does not mean a process can read file B. Access to a specific resource also depends on ACLs, ownership, namespaces, and system policies.

### 7.1. Linux capabilities

Linux splits powers historically tied to root into smaller capabilities. A process carries capability sets—permitted, effective, inheritable, bounding, and ambient—following kernel semantics.

Capabilities reduce the need to run entire services as UID 0. Even so, granting capabilities requires care: a powerful capability can allow altering system state or bypassing ordinary checks.

### 7.2. Windows privileges

Windows tokens can contain privileges such as backup, debug, or system resource management rights. Privileges can be enabled/disabled per token rules and APIs. Being an administrator account does not mean every thread can do everything without considering tokens, UAC, integrity levels, and ACLs.

## 8. Least privilege

**Least privilege** is the principle of granting a process only the exact permissions needed to perform its task, for only the necessary duration.

A service that only reads configuration and writes logs should not run with full machine administrator privileges. A worker parsing untrusted input should not hold read permissions to database secrets if it does not need them. A process receiving untrusted data should not hold write access to directories containing executables or system configs.

Practical techniques:

- Use dedicated service accounts per workload.
- Separate high-privilege workers from workers handling untrusted input.
- Grant only necessary capabilities/privileges.
- Use ACLs to restrict paths and objects.
- Open needed resources during bootstrap and drop privileges if architecture permits.
- Restrict handles/descriptors passed to child processes.
- Revoke privileges or close resources once no longer needed.

Least privilege is not just picking a low-privilege user; it also means limiting authority already opened or inherited.

## 9. Privilege separation and dropping privileges after bootstrap

A program sometimes needs elevated privileges during initialization for specific tasks, and afterward only needs lower privileges for its main work.

Conceptual model:

1. Start in a controlled security context.
2. Open or acquire required privileged resources.
3. Prepare internal data and structures.
4. Drop privileges or hand off to a low-privilege worker.
5. Supply only the handles/capabilities the worker needs.

~~~mermaid
flowchart TD
    A["Privileged bootstrap"]
    B["Acquire required resources"]
    C["Drop / restrict privileges"]
    D["Start restricted worker"]
    E["Serve limited operations"]
    A --> B --> C --> D --> E
~~~

This is a design pattern, not a copy-paste API recipe for every OS. The sequence of updating UID/GID, supplementary groups, capabilities, or tokens differs across platforms. Dropping privileges too early prevents acquiring needed resources; dropping them incompletely can leave elevated power behind via saved IDs, capabilities, inherited handles, or tokens.

## 10. Dropping privileges on POSIX

A POSIX program transitioning to a less privileged user/group must consider ordering and complete credential state:

- Set appropriate supplementary groups before dropping the privilege required to modify them.
- Set group identity per policy.
- Set user identity and clear/update saved IDs as required.
- Check that every credential-changing call succeeds.
- Handle residual capabilities if the platform uses capabilities.
- Verify the process has no unintended path back to old privileges.

APIs such as `setgroups`, `setresgid`, and `setresuid` have distinct semantics; calling rights depend on current credentials and policies. Never blindly copy a command sequence from an example across systems without verifying platform documentation.

A simpler and safer approach is often letting the service manager launch the process directly under the low-privilege service identity needed, rather than starting privileged and dropping rights internally.

## 11. Impersonation and delegation

A service may need to access resources on a client's behalf. Two models exist:

- **Service identity:** the service uses its own permissions to access resources.
- **Impersonation/delegation:** a thread or operation temporarily adopts the client's security context through OS-supported mechanisms.

Impersonation requires clear scoping:

1. Begin impersonation.
2. Perform the operation needing client privileges.
3. End impersonation and revert to the previous identity.

Forgetting to revert can cause subsequent operations to run accidentally under the client's privileges. In thread-pool environments, never let an impersonation context leak onto another request.

Multi-hop delegation also requires dedicated authentication configuration and policies; holding a client token does not automatically grant authority to reuse it on another machine.

## 12. What are inherited resources?

When spawning a child process or starting a new runtime, state from the parent/caller can pass to the child. Depending on platform and API, inheritable or configurable items include:

- Environment variables.
- Working directory.
- User/group credentials or access token.
- File descriptors or OS handles marked inheritable.
- Standard input/output/error.
- Resource limits and process attributes.
- Signal masks/dispositions in POSIX models.
- Namespaces, cgroups, or sandbox contexts depending on process creation mechanisms.

Not all attributes are inherited identically. Some are copied, some share an underlying kernel object, some are passed explicitly by the caller, and some are initialized fresh by default.

## 13. Environment variables

The environment is a set of name/value variables received at startup that can configure behavior:

- Paths to search for executables or libraries.
- Locale and encoding.
- Logging modes.
- Endpoints or service names.
- Feature flags and runtime options.
- Proxies, credentials, or secrets if configured that way.

Child processes typically receive an environment block passed or inherited by the parent per API. The parent can filter, edit, or replace the environment before spawning the child.

### 13.1. Environment is configuration data, not a secure secret vault

Environment variables can leak via process inspection, crash dumps, diagnostics, child processes, or administrative tools depending on system access rights. Avoid placing long-lived secrets in environment variables when secret stores, tight file permissions, or credential providers are viable.

If secrets must pass via environment, restrict who can inspect processes, avoid dumping/logging the environment, omit them when spawning unneeded children, and shorten secret lifetimes.

### 13.2. Sanitizing the environment when running child processes

Never assume a child needs the parent's entire environment. A child processing untrusted data does not need variables like `LD_PRELOAD`, `DYLD_*`, `PYTHONPATH`, `NODE_OPTIONS`, proxy credentials, or internal access tokens.

Depending on platform, certain variables alter dynamic loaders, interpreters, or loaded libraries. Building an environment allowlist for sensitive children reduces injection and unintended configuration.

## 14. Working directory

The working directory is the current directory from which relative paths are usually resolved. A child may start in the parent's working directory or a directory specified by the caller, depending on API.

If a program uses relative paths to open configs, logs, or data, changing the working directory can make it read/write in the wrong location. A service manager may set a working directory distinct from the executable's directory.

Never rely on the working directory as your sole security mechanism. Validate paths, enforce permissions via ACLs/file permissions, and use explicit paths/handles for sensitive operations.

## 15. File descriptors on POSIX

In POSIX, a file descriptor is an integer representing an open file description or other I/O resource inside a process. When `fork` creates a child, the child receives copies of open descriptors; matching descriptors generally reference the same kernel open file description.

This means:

- Parent and child can simultaneously hold references to the same file, pipe, or socket.
- State such as file offset can be shared through the open file description.
- Closing a descriptor in one process does not close the underlying resource while another process still holds a referencing descriptor.
- If a child accidentally retains a pipe write-end, the parent may never observe expected EOF.

### 15.1. Close-on-exec

A descriptor marked close-on-exec automatically closes when the process executes `exec`. On POSIX, `FD_CLOEXEC` prevents unneeded descriptors from leaking to the newly executed program.

If you create a descriptor and set the flag afterward in a multithreaded program, another thread might `fork/exec` in the window between those two calls. APIs that create descriptors with close-on-exec atomically from the start avoid this race where supported by the platform.

### 15.2. Pass only necessary descriptors

A child that does not need to read a database socket should never receive that descriptor. After `fork`, the child should close unused descriptors; at `exec`, descriptors not intentionally kept should carry close-on-exec.

An open descriptor can represent previously granted authority. A child can use the descriptor to operate on the resource without re-opening the path or passing the same access check as the parent.

## 16. Handle inheritance on Windows

Windows uses handles to reference kernel objects such as files, processes, events, pipes, or tokens. Handles can be marked inheritable; process creation APIs can allow or restrict which handles pass to the child.

With `CreateProcess`, handle inheritance depends on passed flags and structures. Extended APIs like `STARTUPINFOEX` with an explicit handle list specify exactly which handles may be inherited, reducing the risk of a child acquiring excess authority.

Standard input/output/error can also be configured to specific handles. When redirecting stdout/stderr over pipes, the parent must close unused ends and drain output properly so the child does not block on a full pipe.

Do not enable inheritance for all handles just because a child needs a single pipe. Pass the minimal required handle set.

## 17. Handles/descriptors are actual capabilities

An open handle or descriptor can grant resource access even when a process lacks permission to re-open that resource by name. It acts like a capability: whoever holds the handle can perform the operations permitted by that handle.

Examples:

- Parent opens a file read-only and passes the descriptor to a child.
- Broker opens a privileged socket and passes the handle to a low-privilege worker.
- Service opens a log file and lets a helper process write via a pipe.

This pattern is valuable for privilege separation, yet dangerous if overly broad. When passing handles, clarify read/write rights, duplication capability, lifetime, and closing responsibility.

## 18. Standard streams and pipe lifecycles

Three common standard streams:

- stdin: standard input.
- stdout: standard output.
- stderr: standard error.

Shells or process launchers can redirect them to terminals, files, or pipes. Children typically inherit the configured streams.

If a parent reads stdout without reading stderr, a child writing heavily to stderr can block when the pipe fills. If the parent forgets to close the write-end of a pipe, readers may never see EOF. If a child inherits unnecessary pipes, pipe lifetimes can extend longer than expected.

Process pipelines must close unused descriptor/handle ends in both parent and child.

## 19. Resource limits

Processes can inherit or be subject to resource limits from parents, service managers, containers, or the OS:

- Number of file descriptors/handles.
- Memory size or address space.
- Number of processes/threads.
- CPU time or CPU quota.
- File size.
- Core dump limits.
- I/O bandwidth or priority policies.

On POSIX, `rlimit` provides soft and hard limits for certain resources; children generally inherit limits per system rules. Inside Linux containers, cgroups can enforce additional quotas/limits not visible from `ulimit` alone.

Windows provides different mechanisms such as Job Objects and configured process/thread quotas. Never assume identical APIs or inheritance semantics across all platforms.

## 20. Umask and file creation permissions

On POSIX, `umask` is a mask stripping certain permission bits when a process creates files or directories. Children usually inherit umask across `fork`, and it persists within the same process across `exec`.

For instance, if a program creates a file with requested mode `0666` while umask strips group and others write permissions, the resulting mode is reduced accordingly.

Avoid overly permissive umasks in services creating sensitive files. Note also that umask is process-wide state, so changing it in a multithreaded program affects file creation on other threads.

## 21. Signal state and process attributes on POSIX

In the POSIX model, children created via `fork` inherit signal masks and dispositions per system rules. On `exec`, the signal mask is preserved; installed signal handlers normally reset to default, whereas ignored dispositions follow standard preservation rules.

Other attributes—such as process group/session, current directory, root directory, umask, and resource limits—have their own inheritance or preservation rules.

If a child is spawned to run another program, the parent must prepare signal state and descriptors before `exec`. An inadvertently blocked signal can prevent the child program from receiving control signals as expected.

## 22. Fork and exec on POSIX

These two operations have distinct roles:

- `fork` creates a child process based on the current process; the child receives process state per system rules, including initial memory view, credentials, and descriptors.
- `exec` replaces the running program image with a new program within the same process; many process attributes such as credentials, working directory, and non-close-on-exec descriptors persist per platform rules.

~~~mermaid
flowchart TD
    A["Parent process"]
    B["fork()"]
    C["Child process: inherited state"]
    D["Prepare descriptors / signals"]
    E["exec()"]
    F["New program image"]
    A --> B --> C --> D --> E --> F
~~~

`exec` does not normally create a new process ID; it replaces the current process's image. This matters when analyzing identity, resource inheritance, and process lifecycle logs.

### 22.1. Fork in multithreaded programs

After `fork` from a multithreaded process, only the thread calling `fork` exists in the child. Locks may still be held by threads that no longer exist in the child. Therefore, the child should generally call only async-signal-safe operations prior to `exec`, or use platform-appropriate spawn APIs.

Never continue running arbitrary complex runtime logic in the child after `fork` without handling async-signal-safe constraints and lock states.

## 23. Process creation on Windows

Windows usually creates new processes via APIs like `CreateProcess`, `CreateProcessAsUser`, or `CreateProcessWithTokenW`, depending on needed identity and security context.

The caller can specify:

- Executable and command line.
- Environment block.
- Working directory.
- Standard handles.
- Inherited handle list.
- Token or user context per API and caller rights.

Unlike the classic `fork`-then-`exec` model, `CreateProcess` creates a new process with its own program image from the start. The child does not automatically inherit every parent handle; inheritance must be configured explicitly via API parameters.

## 24. Service managers and service identity

Services are normally launched by a supervisor/service manager. The manager can configure:

- User/group or service account.
- Environment variables.
- Working directory.
- Standard streams/log destinations.
- Resource limits and CPU/memory controls.
- Namespaces, sandboxes, or security policies.
- Restart policies and dependency ordering.

For instance, a service might run under a dedicated account allowed only to read its config directory and write to its data directory. A worker parsing untrusted files can be isolated into a separate process with stricter privileges.

Never inspect an administrator's shell profile to infer a service's environment. Service managers typically construct clean environments without reading interactive shell config files.

## 25. Containers and namespaces

Containers typically use kernel mechanisms to isolate specific views and resources:

- User namespaces map container UIDs/GIDs to host IDs.
- Mount namespaces provide isolated filesystem views.
- PID namespaces provide isolated process ID views.
- Network namespaces separate network stacks/interfaces.
- Cgroups bound and account for resources.
- Capabilities and seccomp restrict certain kernel operations.

UID 0 inside a container is not automatically equivalent to unrestricted host root when user namespaces and policies are configured properly. However, containers are not automatically absolute security boundaries; capabilities, mounts, devices, kernel attack surfaces, and runtime settings still matter.

## 26. Inherited environment and resources can elevate privileges

A child running under a less privileged user than its parent can still receive resources the parent opened with higher privileges. For example, a parent opens a sensitive file and passes the descriptor to a child. The child does not need pathname open permissions, yet can still read through the descriptor.

Similarly:

- Token handles can allow operations under a specific security context.
- Bound sockets can continue being used by workers.
- Directory handles can permit relative operations inside a directory.
- Secrets in the environment can be read by children.
- Dynamic loader variables can cause children to load unintended code.

Therefore, dropping privileges must accompany auditing handles, descriptors, environment variables, working directory, and already-open resources. Lowering UID alone does not revoke all granted authority.

## 27. Child process security checklist

Before spawning a child, the caller should explicitly decide:

1. Under which identity should the child run?
2. Are additional groups or privileges needed?
3. Which environment variables are allowlisted?
4. Which working directory is set?
5. Where are standard streams connected?
6. Which handles/descriptors must be inherited?
7. Which handles must be close-on-exec or non-inheritable?
8. Which resource limits apply?
9. What should signal state and process group/session be?
10. Does the child need a sandbox, namespace, or job/container policy?
11. Which secrets does the child genuinely need?
12. How will the parent monitor, time out, and terminate/reap the child?

Never pass the parent's entire state by default when the child only needs a small subset.

## 28. Example: parent spawning a low-privilege worker

Suppose a service accepts uploads and uses a dedicated worker to decrypt/inspect files. The main service accepts connections and writes metadata; the worker only needs to read one temporary file and return a result.

A possible design:

1. Service authenticates the request and creates a temp file with restricted permissions.
2. Opens the file read-only and creates a pipe for results.
3. Spawns the worker under a lower-privilege service identity or sandbox.
4. Passes only the opened file handle/descriptor and required pipe.
5. Supplies a minimal environment, excluding database credentials.
6. Worker processes the file and returns results over the pipe.
7. Parent checks results, closes handles, and deletes the temp file per policy.

The worker needs no permission to read config directories, open arbitrary sockets, or access databases. Passing a single specific handle limits authority far better than granting broad directory permissions.

## 29. Environment injection and loader configuration risks

Certain environment variables can change how a process loads libraries, launches interpreters, or selects executables. If a high-privilege child inherits an environment controlled by an untrusted user, an attacker may attempt to influence loaded code or executed commands.

Mitigations:

- Use absolute executable paths when appropriate.
- Build an environment allowlist.
- Strip unnecessary loader/interpreter variables.
- Never build command lines from untrusted input.
- Use process creation APIs taking argument lists rather than shell strings whenever available.
- Verify permissions on executables and containing directories.
- Enable platform secure-execution modes.

This is a process configuration and authority issue; escaping command strings alone does not eliminate environment or executable search path risks.

## 30. Access rights change over time

Identity and permissions can change over a process's lifetime:

- Privileges get enabled/disabled or revoked.
- Threads impersonate and revert.
- Credentials drop after bootstrap.
- Handles are duplicated, passed, or closed.
- Tokens are replaced or restricted.
- Processes move into namespaces/jobs/container policies.

Thus, a single permission check at startup does not guarantee later operations remain allowed. Access checks may occur at resource open time or on every operation depending on object/API type.

Do not cache authorization decisions indefinitely if policies or identities can change. With already-open handles, granted access masks may remain valid even if the named resource's ACL changes; exact semantics depend on OS and object type.

## 31. Diagnosing execution identity and inherited resources

When a service or child fails to access a resource, check:

| Category | Questions |
| --- | --- |
| Identity | Which user/service account is the process running under? |
| Credentials | What are real/effective UID/GID, supplementary groups, or access tokens? |
| Privileges | Which capabilities/privileges are enabled? |
| ACL | Which principals or groups does the resource allow? |
| Environment | Which variables did the child receive—are there sensitive or loader variables? |
| Working directory | Where are relative paths resolved from? |
| Descriptors/handles | Which descriptors/handles is the child holding? |
| Inheritance flags | Were any unintended descriptors/handles inherited? |
| Limits | Which RLIMIT, cgroup, Job Object, or quotas apply? |
| Namespace | Are UID/GID, filesystem, or network views mapped/isolated? |
| Signal/process state | Are masks, process group/session, and signal dispositions correct? |
| Service manager | Do actual environment and identity match the intended configuration? |

### 31.1. Example inspection tools

On Linux/POSIX, tools/APIs such as these can be used:

~~~sh
id
umask
ulimit -a
cat /proc/self/status
ls -l /proc/self/fd
~~~

These commands offer different views; `/proc` is a Linux interface, not portable POSIX. Programmatically, APIs like `getuid`, `geteuid`, `getgid`, `getegid`, and `getgroups` can be used per platform.

On Windows, `whoami /all` displays user, groups, and privileges for the current security context. Programs can use token APIs like `OpenProcessToken`, `GetTokenInformation`, and appropriate process/handle inspection APIs for deeper investigation.

Do not only check the configured account in the service manager; inspect the actual running process after startup.

## 32. Common misconceptions

**"Application user equals process identity."** No. Many application users can share a single service process identity.

**"Running as a regular user means having no special privileges."** No. A process can still hold capabilities, privileges, or handles already opened with high permissions.

**"Lowering UID revokes all privileges."** No. Saved IDs, supplementary groups, capabilities, tokens, and already-open resources must all be examined.

**"Children only inherit the environment."** No. They can receive working directory, descriptors/handles, credentials, limits, and other state per platform.

**"A file descriptor is just an integer."** No. It references a kernel resource and can carry authority along with shared state.

**"Closing a descriptor in the parent closes it in the child too."** Not necessarily. The child has its own descriptor referencing the resource; the resource only closes when no matching references remain.

**"exec creates a new process with default identity."** No. exec replaces the process image while preserving many process attributes per system rules.

**"Windows automatically inherits all handles."** No. Handle inheritance depends on flags and process creation settings.

**"Container root is always host root."** No. User namespaces and policies can map/restrict identity; however, containers still require secure configuration.

**"Services receive the same environment as an admin's terminal."** No. Service managers can supply an independent environment.

**"Unregistering or closing a resource in the parent means the child can no longer use it."** Not if the child already holds an independent descriptor/handle or the kernel object remains referenced.

## 33. Self-check scenarios

**Scenario A — Application user.** A web server runs under service account `websvc` serving users Alice and Bob. Under which OS identity does the process run? **`websvc`**, unless the server explicitly impersonates or switches security contexts.

**Scenario B — Effective identity.** A program has a real UID different from its effective UID. Is inspecting only the real UID enough to determine filesystem permissions? **No.** You must inspect effective credentials, groups, and relevant policies.

**Scenario C — Privilege drop.** A parent drops its UID yet keeps an open descriptor to a secret file opened earlier. Can a child inheriting that descriptor read the file? **Potentially yes**, if the descriptor is passed and its access mode permits reading; dropping UID does not revoke the descriptor's authority.

**Scenario D — Environment.** A child does not need database secrets, yet the parent passes its full environment. What is the risk? **Secrets can leak to the child or grandchildren; an environment allowlist is needed.**

**Scenario E — Close-on-exec.** A parent-internal descriptor is left open across `exec`. What is the consequence? **The new program can hold unintended resources, leaking authority or preventing pipes/sockets from closing when expected.**

**Scenario F — Pipe EOF.** The parent closed its write-end, yet the child still holds an unneeded copy of the write-end. Will the reader receive EOF? **Not until all referencing write-ends are closed.**

**Scenario G — Windows handles.** A parent only wants to pass one pipe handle yet enables inheritance for all handles. What is the risk? **The child can inherit unintended file, token, or resource handles; use an explicit handle list.**

**Scenario H — Group access.** A service account was just added to a group, yet the running process is still denied access. What should be checked? **Actual supplementary groups in the process's live credentials; the process may need a restart to pick up the new group list.**

**Scenario I — Service environment.** A command run in a terminal finds a library, yet the service cannot find it. Why might this happen? **The service's environment and library search path differ from the shell; inspect the live environment and service manager config.**

**Scenario J — Containers.** A process has UID 0 inside a user namespace. Can you conclude it holds full host root rights? **No.** Consider UID mapping, capabilities, namespaces, and host policies.

**Scenario K — Fork/exec.** A child after fork needs to run another program. Why close unnecessary descriptors beforehand or mark them close-on-exec? **So the new program does not acquire unintended resources/authority and avoids holding pipes/sockets open too long.**

**Scenario L — Impersonation.** A thread pool worker impersonates a client and fails to revert before returning to the pool. What is the risk? **Subsequent requests may accidentally execute under the previous client's security context.**

## 34. Key takeaways

A process runs under an execution identity established by the OS; effective rights also depend on groups, privileges/capabilities, tokens, ACLs, sandboxes, and previously granted handles/descriptors. Application user is not process identity. Least privilege must restrict both credentials and authority transmitted via open resources.

Child processes can receive environments, working directories, credentials, standard streams, descriptors/handles, resource limits, and other attributes depending on process creation mechanics. `fork`/`exec` on POSIX and process creation on Windows carry distinct semantics; never assume all resources automatically inherit or automatically close. Pass only required environment variables and handles, close everything else, inspect live identity after startup, and wait for workers/callbacks to finish before reclaiming resources. Secure environment configuration combines identity, privileges, resources, and their lifecycles.
