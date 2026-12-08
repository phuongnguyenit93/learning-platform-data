# Process Isolation, Privilege Levels, and Resource Access Control

An operating system can run many programs simultaneously, each processing its own data and using its own resources. If one process could arbitrarily read another process's memory, write to kernel memory, or open every file on the machine, a minor bug in an application could become a system-wide failure. The operating system must therefore establish **isolation boundaries**, restrict the operations each process is permitted to perform, and check permissions before granting access to resources.

Three foundational mechanisms work together:

- **Process isolation** separates address spaces and execution states so processes cannot arbitrarily interfere with one another.
- **Privilege levels** distinguish ordinary application code from code permitted to control hardware and core operating system structures.
- **Access control checks** determine which subject is permitted to perform which action on a specific resource.

These mechanisms do not operate independently. The CPU provides execution modes and memory protection; the kernel manages identities, resources, and access decisions; and applications must use OS interfaces properly and follow the principle of least privilege.

## 1. Why Is Process Isolation Needed?

A *process* is an execution environment managed by the operating system. It has CPU state, an address space, and resources such as open files, sockets, mapped memory regions, and security metadata.

When multiple processes run concurrently, the OS must prevent bugs or actions in one process from corrupting another. For example:

- An image-processing app accidentally writes into the browser's memory space.
- An exploited program attempts to read data in a banking application's memory.
- A user process attempts to write into page tables or kernel memory.
- A compromised service tries to open a secret file that its identity is not permitted to read.
- A program consumes too much CPU or memory, starving other services of resources.

Isolation protects not only confidentiality. It also protects system integrity and availability:

- **Confidentiality:** prevents unauthorized subjects from reading data.
- **Integrity:** prevents unauthorized subjects from modifying data or configurations.
- **Availability:** limits a process from monopolizing resources to the point that the system or other services cannot operate.

No single mechanism solves all three goals. Memory isolation, file permissions, resource limits, and privilege control complement one another.

## 2. Address Space Isolation

Each ordinary process has its own **virtual address space**. When a process reads or writes a virtual address, the MMU (Memory Management Unit) uses page tables managed by the kernel to translate that address to a physical address and verify access permissions.

Two processes may use the exact same virtual address value, such as 0x400000, yet that value can map to two different physical RAM pages. Thus, a pointer in process A does not automatically allow A to read process B's memory.

    Process A                     Process B
    Virtual address space         Virtual address space
    0x400000                      0x400000
         |                             |
         v                             v
        MMU                           MMU
         |                             |
         v                             v
    Physical page A               Physical page B

This diagram is a conceptual model. In practice, the MMU uses the page table state corresponding to the current process or address space; the kernel manages switching during process scheduling.

### 2.1. Page Tables and Page Permissions

Each *page table entry (PTE)* can store information such as:

- Which physical page frame the virtual page maps to.
- Whether the page is present in RAM.
- Whether the page is readable, writable, or executable.
- Whether the page belongs to user access or supervisor/kernel only.
- Cache attributes or other management flags.

When the CPU performs an access, the MMU checks permissions before allowing the operation. If a user process attempts to write to a read-only page or access a kernel-only page, hardware raises an exception/fault for the kernel to handle.

Some operating systems use attributes such as NX/XD (No-eXecute) to prevent executing code from data pages. Combining read/write/execute permissions reduces the risk of data being turned into executable code or code being overwritten unauthorizedly.

### 2.2. A Page Fault Is Not Always a Security Error

A page fault occurs when an access cannot be completed directly using the current mapping. There are several causes:

- A valid page is not yet loaded in RAM and must be brought in from storage.
- A page belongs to a copy-on-write mechanism and needs a copy created before writing.
- The page is unmapped or access permissions are invalid.
- The process accesses an invalid address.

The kernel classifies the fault. If it can be handled validly, such as loading a page or creating a copy-on-write copy, execution can continue. If the access violates permissions or hits an invalid address, the OS may send a signal or terminate the process per policy.

### 2.3. Controlled Memory Sharing

Isolation does not mean processes can never share data. The kernel can map the same memory region into multiple address spaces when programs request shared memory or memory-mapped files.

For example, two processes can map a shared memory region to exchange data. Access rights and memory region lifecycle are managed by the OS; applications still need mutexes, semaphores, atomic operations, or synchronization protocols to avoid race conditions.

Shared memory is an explicitly authorized exception. It does not imply a process is allowed to read arbitrary memory of another process.

## 3. CPU Privilege Levels

CPUs have execution modes with different privileges. Code running at a high privilege level can perform operations that ordinary code cannot, such as altering memory configurations, controlling devices, or handling interrupts.

General concepts:

- **User mode:** mode for ordinary applications, restricted from directly accessing hardware and kernel memory.
- **Kernel/supervisor mode:** mode for the kernel and certain trusted system components, permitted to perform system management operations.

When an application needs a privileged service, it requests it from the kernel via a system call. The CPU switches to the appropriate mode, the kernel validates parameters and permissions, performs the operation, and returns the result to user mode.

### 3.1. Rings on x86

The x86 architecture defines privilege levels called **protection rings**, typically numbered from ring 0 to ring 3:

| Ring | General Privilege Level | Common Usage |
|---:|---|---|
| 0 | Highest privilege | Kernel |
| 1 and 2 | Intermediate levels | Rarely used for kernel subsystems by modern mainstream OSes |
| 3 | Lowest privilege | User applications |

Many mainstream operating systems use only ring 0 and ring 3 in their normal execution model. One should not infer that every operating system must use all four rings.

### 3.2. Exception Levels on ARM

The ARM A-profile architecture uses **Exception Levels (EL)**:

- EL0: user applications.
- EL1: ordinary operating system/kernel.
- EL2: hypervisor, if the platform uses virtualization at this level.
- EL3: security monitor software or firmware managing transitions between security worlds on systems with TrustZone.

EL2 and EL3 are not always used on every device. The number and role of exception levels depend on the ARM profile, hardware configuration, and system design.

### 3.3. Why Don't Applications Run in Kernel Mode?

If every application ran with kernel privileges, a pointer bug or memory write bug could corrupt memory management structures, CPU scheduling, or device drivers. Running applications in user mode limits the blast radius of many bugs.

Privilege levels are a hardware protection layer. The kernel must still check software-level permissions, because the CPU does not inherently know which user is allowed to read which file or which process may open an administrative socket.

## 4. System Calls: Crossing the User-Kernel Boundary

Applications do not perform all system operations directly. They invoke a **system call** to ask the kernel to perform services such as:

- Opening, reading, writing, and closing files.
- Creating processes or threads.
- Allocating and mapping memory.
- Creating sockets and sending/receiving data.
- Setting permissions, identities, or resource configurations per granted rights.

General processing flow:

1. The application prepares the system call number and arguments.
2. A privilege transition instruction (or corresponding trap mechanism) switches the CPU from user mode to kernel mode.
3. The kernel identifies the requested system call and validates arguments.
4. The kernel checks identity, permissions, and resource state.
5. The kernel executes the operation or returns an error.
6. The CPU returns to user mode and the application receives the result.

    Application (user mode)
          |
          | system call
          v
    Privilege boundary
          |
          v
    Kernel checks and executes
          |
          | result / error
          v
    Application (user mode)

A system call is not an ordinary function call. It performs a controlled transition into the kernel. Library APIs such as `open` or `read` may perform extra work in user space before invoking the actual system call.

### 4.1. Why Must the Kernel Validate Arguments?

An untrusted application might pass an invalid pointer, an excessive length, an invalid file descriptor, or crafted arguments designed to exceed bounds. The kernel must validate and copy data from user space under safe rules, avoiding direct trust in data supplied by the application.

For example, a write system call must verify that the file descriptor is valid and the process has write permission. The kernel must also handle cases where user memory is unreadable or modified concurrently during the operation.

## 5. Process and User Identities

The kernel needs to know which identity a process is acting under to decide access rights. On Unix-like systems, each process typically has:

- **UID (User ID):** real or effective user identifier depending on context.
- **GID (Group ID):** primary group identifier.
- **Supplementary groups:** additional groups of which the process is a member.
- **Capabilities:** specialized privileges split out from traditional root power on Linux.
- **Credentials:** the set of security attributes the kernel uses during permission checks.

Child processes generally inherit part of their credentials and resources from the parent process unless the program or kernel alters them. Thus, a process launched from a shell may inherit the shell's UID/GID, supplementary groups, environment, and open file descriptors.

### Real ID and Effective ID

On Unix systems, it is necessary to distinguish:

- **Real UID/GID:** typically represents the user/group that launched the process.
- **Effective UID/GID:** the effective identity normally used in most permission checks.
- **Saved set-user-ID/set-group-ID:** can hold a privileged identity so a program can switch back and forth in certain cases.

Details of identity transitions depend on system calls and platforms. Privileged programs must manage dropping and restoring privileges carefully.

## 6. Resource Access Control Checks

An access check can generally be modeled with three components:

- **Subject:** the process or user requesting the operation.
- **Object:** the resource being accessed, such as a file, directory, socket, device, or memory region.
- **Operation:** read, write, execute, delete, change permissions, connect, or administer.

The kernel or security component determines whether the subject is allowed to perform the operation on the object in the current context.

Examples:

| Subject | Object | Operation | Possible Outcome |
|---|---|---|---|
| User alice | Alice's private file | Read | Allowed if permissions match |
| User bob | File readable only by alice | Read | Denied |
| Web process | Secret config file | Read | Denied unless granted permission |
| Admin process | System file | Write | Allowed if credentials and policy permit |

Not every check relies solely on UID. The kernel may inspect object permissions, groups, ACLs, capabilities, namespaces, mount state, mandatory access control policies, and other conditions.

## 7. Unix File Permissions: Owner, Group, and Others

Unix-like filesystems typically store owner, group, and permission bits per file/directory.

Three basic permissions:

- **r (read):** read file contents; for directories, allow listing entry names when combined with other required rights.
- **w (write):** modify file contents; for directories, allow creating, deleting, or renaming entries if other conditions permit.
- **x (execute/search):** execute a program file; for directories, allow traversing/searching names inside the directory.

Three subject classes:

- **Owner:** the user owning the file.
- **Group:** the group owning the file.
- **Others:** all remaining subjects.

Permission example:

    -rwxr-x---

Interpretation:

| Class | Permissions | Numeric Value |
|---|---|---:|
| Owner | rwx | 7 |
| Group | r-x | 5 |
| Others | --- | 0 |

This can be represented numerically as 750. Owner can read, write, and execute; group members can read and execute; others have no permissions.

Common commands:

    ls -l report.txt
    chmod 640 report.txt
    chown alice:engineering report.txt

The `chmod 640` command sets owner to `rw-`, group to `r--`, and others to `---`. The `chown` command changes owner and group if the caller has sufficient privileges.

### Directory Permissions Differ from File Permissions

Directory permissions are often misunderstood:

- Having `r` on a directory allows reading the list of entry names, but not necessarily accessing the contents of each entry.
- Having `x` on a directory allows searching/traversing an entry name if its name is known.
- Having both `w` and `x` is typically needed to create, delete, or rename entries in a directory.

For example, a user may know a file's name yet lack `x` permission on a parent directory and therefore fail to access the file via that path.

## 8. ACLs: Finer-Grained Permissions Beyond Owner/Group/Others

An **Access Control List (ACL)** extends the traditional permission model by allowing specific permissions to be assigned to particular users or groups.

For instance, a file owned by `alice` and group `engineering` needs to grant `bob` read access without granting read access to all `others`. An ACL can represent this as:

    user::rw-
    user:bob:r--
    group::---
    mask::r--
    other::---

ACLs enable more granular policies, though one must understand the **ACL mask** in POSIX ACLs because the mask limits the effective rights of named user/group entries and the group class. An ACL entry showing `r--` might yield no effective read right if the mask disallows reading.

On Linux, `getfacl` inspects ACLs and `setfacl` configures them. Not every filesystem or platform supports the same ACL model.

## 9. Capabilities and the Principle of Least Privilege

Traditional root privilege on Unix is very broad. Linux splits several administrative powers into independent **capabilities** so a program can receive just the rights it needs rather than full administrative power.

Examples:

- `CAP_NET_BIND_SERVICE`: allows binding to privileged network ports per Linux rules.
- `CAP_NET_ADMIN`: allows certain network administration operations.
- `CAP_SYS_ADMIN`: a very broad set of rights covering many system admin operations; should not be granted merely for convenience.
- `CAP_CHOWN`: allows changing file owner/group within the scope of the capability.

Capabilities are organized into sets such as permitted, effective, inheritable, bounding, and ambient in the Linux model. How a program acquires, retains, or drops capabilities depends on `exec`, credentials, and process configuration.

### Least Privilege

The *principle of least privilege* requires each process to have only the rights needed to accomplish its task.

For example, a service that only needs to read a config file and listen on an unprivileged port should not run the entire process with UID 0. Instead, one can:

- Run under a dedicated service account.
- Grant read access only to the needed configuration directory.
- Use a specific capability only if a privileged operation is truly required.
- Drop unused capabilities.
- Limit resources and usable system calls.
- Separate a small privileged component from workers handling untrusted data.

Reducing privileges limits damage when an application has a bug or is exploited.

## 10. DAC, MAC, and Access Control Policies

Two common approaches:

- **Discretionary Access Control (DAC):** the resource owner or an appropriately authorized party decides who gets access. Owner/group/others and POSIX ACLs generally fall here.
- **Mandatory Access Control (MAC):** a centralized policy or security labels govern access; a file owner cannot arbitrarily relax mandatory policies.

On Linux, SELinux and AppArmor are mandatory access control systems integrated via Linux Security Modules (LSM):

- SELinux typically uses labels and policies to govern interactions between process domains and object types.
- AppArmor typically applies profiles bound to programs, describing permitted paths and actions.

An operation might be allowed by DAC yet denied by MAC. When diagnosing "permission denied" errors, check Unix permissions, ACLs, and LSM policies alike.

Windows uses a different security model, where a process access token holds SIDs and group/privilege info, and an object's security descriptor holds a DACL/SACL. The kernel compares the token against the ACL to decide access. POSIX concepts should not be mapped 1-to-1 to Windows because semantics and check order differ.

## 11. File Descriptors and Rights on Open Resources

After a process successfully opens a file or socket, the kernel returns a **file descriptor (FD)** on Unix-like OSes. An FD is an integer referencing an open kernel object.

Opening the resource is typically when the kernel checks permissions against current identity and policy. Once opened, subsequent read/write operations use the FD and the open object's permission state; they do not necessarily re-run every pathname check performed at open time.

This has several consequences:

- Deleting or renaming a pathname does not necessarily close the object referenced by an FD.
- Child processes can inherit FDs across `fork`; FDs can also be passed over Unix domain sockets on supporting platforms.
- An FD can be shared across multiple threads or processes, requiring coordinated access.
- The `close-on-exec` flag helps avoid accidentally leaking an FD into a new program after `exec`.

An FD is not proof that a process may do anything to the resource. FD type, open flags, object state, and additional system call checks still restrict operations.

## 12. Isolation at Higher Layers: Namespaces, Cgroups, and Sandboxes

Basic process isolation separates address spaces, yet multiple processes still share the kernel and certain system resources. Operating systems can provide additional isolation layers:

### Namespaces

On Linux, **namespaces** create isolated views of certain system resources:

- PID namespace: isolated process ID space.
- Mount namespace: isolated set of mount points.
- Network namespace: isolated interfaces, routes, and network stack.
- UTS namespace: isolated hostname and domain name.
- IPC namespace: certain isolated IPC resources.
- User namespace: UID/GID and capability mappings within namespace scope.

Namespaces change what a process sees. They do not by themselves limit CPU or RAM consumption.

### Cgroups

**Control groups (cgroups)** limit, classify, and account for resource usage of process groups, such as CPU, memory, and I/O. Cgroups help manage resources and reduce the risk of one group exhausting system resources.

Cgroups do not replace access control. A CPU-throttled process group can still access files if DAC/MAC permissions allow.

### Seccomp

Seccomp on Linux can restrict the set of system calls a process is permitted to invoke. Filters can allow, deny, or specially handle certain system calls based on syscall number and supported arguments.

Seccomp reduces the kernel attack surface, though it does not replace user authentication, file permissions, or network access control.

### Sandboxes and Virtual Machines

Sandboxes combine multiple mechanisms to constrain an application's actions. A virtual machine with a hypervisor provides a hardware virtualization boundary and an independent guest kernel; containers typically share the host kernel while using namespaces, cgroups, capabilities, seccomp, and LSMs to create an isolated environment.

No single feature like namespaces or cgroups should be treated as a complete security boundary. Isolation strength depends on overall configuration, granted privileges, kernel surface, and resource management.

## 13. Access Check Workflow

When a process requests access to a resource, the OS may perform these high-level steps:

1. Identify the system call and requested object.
2. Identify the process credentials: UID, GID, supplementary groups, and capabilities.
3. Check object ownership, mode bits, and ACLs.
4. Apply MAC/LSM policies or supplementary security policies.
5. Check other conditions such as mount state, namespace, open flags, FD type, and object state.
6. Allow the operation or return an error, commonly `EACCES` or `EPERM` on Unix-like systems.

This is a high-level model. The exact order and set of checks depend on the system call, OS, resource type, and security modules.

### Distinguishing EACCES and EPERM

- **EACCES (Permission denied):** operation denied because access rights are not met, such as lacking read permission on a file or traverse permission on a directory.
- **EPERM (Operation not permitted):** operation denied due to lacking special privilege or policy disallowance, such as attempting an administrative action without the appropriate capability.

Error messages do not always indicate which exact policy layer denied access. Check kernel logs, audit logs, and security configuration when standard Unix permissions appear correct.

## 14. Common Security Design Mistakes

### 14.1. Running Every Service with Administrative Privileges

If a service is exploited while running with root or high administrative privileges, an attacker can control a much larger scope. Use dedicated service accounts and grant only needed permissions.

### 14.2. Checking Permissions Before Opening a Resource (TOCTOU)

**Time-of-check to time-of-use (TOCTOU)** occurs when a program checks an object, yet the object changes before the program uses it.

For example, a program checks that a pathname has safe permissions and then opens it. Between those two operations, another user might replace the pathname with a symbolic link pointing to a different file. If the program is privileged, this bug can lead to accessing the wrong resource.

Remediation depends on the platform: use safe open APIs, inspect objects via file descriptors, anchor root directories with mechanisms like `openat`/`openat2` where suitable, avoid following unintended symbolic links, and minimize privileges throughout the operation.

### 14.3. Confused Deputy

A **confused deputy** occurs when a privileged program uses its own privileges to fulfill a request from an unprivileged party. If the program fails to distinguish who is requesting and which resources are permitted, it can unintentionally become a tool for privilege bypass.

For example, a daemon with write access to a system directory accepts requests from clients. If the daemon lets clients specify arbitrary destination paths without checks, a client can cause the daemon to overwrite sensitive files.

Risk reduction measures:

- Authenticate client identity.
- Check business-level permissions per request.
- Restrict paths and objects the daemon is allowed to touch.
- Split privileged logic into a small component with a narrow interface.
- Log sensitive actions.

### 14.4. Unintended Resource Inheritance

Child processes can inherit file descriptors or credentials from parent processes. If sensitive FDs are not closed or marked `close-on-exec`, a child program may retain unintended access.

Close unnecessary FDs, use `close-on-exec`, and verify credentials after spawning processes or switching identities.

### 14.5. Confusing Isolation with Resource Limits

Namespaces can give a process an isolated PID or network view, yet do not by themselves prevent it from consuming all CPU. Cgroups can cap CPU and RAM, yet do not by themselves protect secret files. Secure design requires combining layers suited to the threats.

## 15. Example: A Service That Only Needs to Read Config

Suppose a web service only needs to read a config file at `/etc/example/service.conf` and listen on port 8080.

A least-privilege design can:

1. Create a dedicated system account for the service, such as `example-svc`.
2. Set owner/group and file permissions so that account can only read the needed config.
3. Run the process under the service account's UID/GID.
4. Grant capabilities only if a specific requirement is identified; for ordinary port 8080, privileged port binding capability is unnecessary.
5. Use a separate writable directory for runtime data rather than granting write access to all of `/etc`.
6. Constrain system calls, filesystem view, and resources per deployment needs.
7. Log access errors and review permissions periodically.

Example file permissions:

    chown root:example-svc /etc/example/service.conf
    chmod 640 /etc/example/service.conf

With this configuration, root has read/write; group `example-svc` has read; others have no permissions. The service account cannot alter config if it only belongs to this group. Ensure parent directories allow the process to traverse the path and that ACL/LSM policies do not deny the operation.

## 16. Common Misconceptions

- **A private address space does not mean data can never be shared.** The kernel can map controlled shared memory into multiple processes.
- **User mode does not mean zero permissions.** Applications can still use authorized resources through system calls.
- **Kernel mode does not imply every operation is valid.** The kernel must still validate parameters, state, and permissions to prevent bugs or unauthorized access.
- **UID 0 and capabilities are not completely identical.** Linux can split administrative rights into capabilities, though some capabilities remain very broad.
- **DAC allows owners to decide within limits; MAC can deny even if DAC allows.**
- **Cgroups primarily manage resources, not replace access control.**
- **Namespaces create isolated resource views, yet containers still share the host kernel.**
- **A checked pathname does not guarantee it still points to the same object when used.** That is a TOCTOU risk.
- **Running with high privileges to avoid permission errors is a dangerous design.** Identify the exact minimum permissions for the operation.

## 17. Self-Check

1. Why can two processes use the same virtual address yet access two different physical pages?
2. How do the MMU and page tables support memory isolation?
3. Is a page fault always an unauthorized access error? Give two valid cases.
4. Which operations distinguish user mode from kernel mode?
5. How do system calls establish a user-kernel boundary and enforce permission checks?
6. How do UID, GID, supplementary groups, and capabilities participate in permission checks?
7. How does `x` permission on a directory differ from `x` permission on an executable file?
8. What capability do ACLs add over owner/group/others, and what role does the ACL mask play?
9. How do DAC and MAC differ in who decides policy?
10. Why can a file descriptor continue referencing a resource after its pathname is deleted?
11. Which parts of the isolation problem do namespaces, cgroups, and seccomp address?
12. How can TOCTOU and confused deputy lead to privilege bypass?

When you can answer these questions, you can explain how the OS isolates address spaces, distinguish privilege levels, describe the path of a system call, and analyze how the kernel checks permissions on files, processes, and system resources. You can also recognize overly broad permission errors and choose isolation mechanisms suited to security goals.
