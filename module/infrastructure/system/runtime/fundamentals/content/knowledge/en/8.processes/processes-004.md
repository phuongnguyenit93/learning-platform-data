# Creating New Processes, Replacing Programs, and Resource Inheritance

A program can launch another program, spawn its own workers, or replace its currently running code with a new program. These operations involve **processes**, **program images**, and **process resources**. Understanding them properly explains why a command runs as a child process, why a program can replace itself while keeping its PID, and why some resources are passed to the new process while others must be recreated.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding language-agnostic runtime**. Runtime in this lesson refers to the runtime of programs and software in general, not tied to a specific language. Process mechanisms are the responsibility of the operating system and host environment; runtimes or applications use those mechanisms to organize program lifecycles.

## 1. Distinguishing program, process, and thread

These three concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Program** | Set of code and data stored as a file, package, or module that can be loaded for execution. | An executable on disk, an application bundle, a script. |
| **Process** | An executing entity managed by the OS or environment, with its own identifier, state, and set of resources per the system model. | A running application instance with a PID. |
| **Thread** | An execution flow of control inside a process, with its own CPU state and stack, typically sharing address space and process resources. | Main thread and worker threads of a service. |

An unstarted program file is not a process. The same program can be launched multiple times, creating multiple processes. A single process can also load multiple libraries or modules during its lifecycle.

~~~mermaid
flowchart TD
    P["A program on storage"]
    P --> A["Process A<br/>PID A"]
    P --> B["Process B<br/>PID B"]
    A --> A1["Thread A1"]
    A --> A2["Thread A2"]
    B --> B1["Thread B1"]
~~~

Each process typically has its own virtual address space and protection state. Threads in the same process share many memory regions and process resources, while each thread has its own flow of control. Different processes can exchange data via IPC, shared memory, or external services according to granted mechanisms.

**Creating a process does not mean creating a thread.** When creating a process, the OS sets up a process entity and typically an initial thread to begin execution. The application or runtime may create additional threads afterward.

## 2. What must the OS prepare to create a new process?

A new process is not merely a copy of a program file. The OS must set up a schedulable and protected execution context.

Depending on the operating system, the steps typically include:

1. **Assigning an identifier:** creating a process object or process management structure, attaching a PID or equivalent identifier.
2. **Setting up the address space:** creating or configuring a virtual address space, mapping code, data, and required regions.
3. **Loading the program image:** reading or mapping the executable, handling format, libraries, and relocations per the platform.
4. **Setting up security state:** determining user, group, token, permissions, sandbox, or applied policies.
5. **Setting up initial resources:** working directory, environment, inherited handles/file descriptors, standard input/output/error, and other startup attributes.
6. **Creating the initial thread:** setting up stack, registers, and entry point so the thread can run.
7. **Making it schedulable:** once required conditions are met, the thread can be selected by the OS to run.

~~~mermaid
flowchart TD
    R["Process creation request"]
    V["Validate arguments and permissions"]
    P["Create process context"]
    M["Set up address space"]
    L["Load program image and dependencies"]
    H["Set up handles, environment, cwd, security"]
    T["Create initial thread"]
    S["Move to runnable state"]
    R --> V --> P --> M --> L --> H --> T --> S
~~~

This is a conceptual sequence. The OS may merge, reorder, or defer certain steps. For example, executables and libraries can be mapped via demand paging; page contents are brought into physical RAM only when needed. A user-space loader may also perform part of the work after the kernel has created the process.

### 2.1. What does a process context include?

A process context typically includes multiple groups of state:

- **Identity and relationships:** PID, parent PID, session, or process group per OS model.
- **Memory:** address space, code/data mappings, heap regions, stacks, and attached shared memory.
- **I/O resources:** file descriptor or handle table, sockets, pipes, devices, and referenced kernel objects.
- **Execution metadata:** threads, scheduling state, priority, affinity, and limits.
- **Security:** user identity, groups, tokens, capabilities, permissions, and sandbox policies.
- **Environment:** environment variables, working directory, umask, or similar attributes depending on OS.

Not every field is stored in a single structure. Some resources belong to the process object, some attach to threads, and some are kernel objects referenced by the process.

## 3. Creating a new process: parent–child relationship

One process can ask the OS to create another process. The requesting process is typically called the **parent process**; the created process is the **child process**. This relationship helps the system and applications manage lifecycles, collect termination status, and organize work.

~~~mermaid
flowchart TD
    S["Parent process"]
    S -->|"Requests process creation"| K["OS / process manager"]
    K --> C["Child process"]
    S --> P1["Parent continues work"]
    C --> C1["Child performs task"]
    C1 --> X["Child terminates"]
    X --> W["Parent or supervisor collects status"]
~~~

Parent and child are two separate processes once creation succeeds. The parent can continue running, wait for the child, send signals/control requests, exchange via IPC, or terminate before the child. Rules when the parent exits and who adopts orphaned children depend on the OS.

**Parent-child does not mean the same process.** They have separate PIDs and separate process states. They may reference some shared initial resource objects or use explicitly configured shared memory regions.

## 4. Two common patterns for process creation

Operating systems have different process-creation interfaces. Two well-known models help clarify design choices:

- **Separating context duplication and program image replacement:** the parent creates a child with initial state based on the parent, and then the child can load another program image.
- **Creating a process and loading a program image in a single operation:** the API takes an executable, arguments, environment, and launch attributes for the OS to create a new process.

These two models do not represent every OS, yet they clearly distinguish **process creation** from **program image replacement**.

### 4.1. The fork model

In systems providing POSIX-style mechanisms, a fork call creates a child process from the calling process. Upon success, both parent and child continue from the return point of fork, with the return value distinguishing execution branches.

- The parent receives the child's identifier.
- The child receives a special return value indicating it is in the child branch.
- The child initially has a logical memory state similar to the parent's.
- The two processes can then proceed along different control paths.

~~~text
parent:
    result = fork()

    if result indicates failure:
        handle creation error

    else if result identifies child branch:
        run child-side setup
        continue child work

    else:
        continue parent work
        optionally wait for child
~~~

This is pseudocode illustrating the idea, not the syntax of any specific language.

### 4.2. Copy-on-write is not an immediate copy of all RAM

Many systems implement fork using **copy-on-write (COW)**. Initially, parent and child can map the same physical memory pages in a protected manner. When either side writes to a page, the OS creates the needed copy to preserve private memory semantics.

This avoids copying all memory regions immediately at fork time if most pages are not modified. However:

- COW does not mean parent and child share a single logical address space.
- When many pages are written, copy overhead can increase.
- Explicitly configured shared memory can continue to be shared per its own mechanism.
- COW implementation details and optimizations depend on the OS.

### 4.3. Direct process-creation model

Some APIs, such as CreateProcess on Windows, accept an executable path, command line, environment, working directory, and startup info to create a new process along with its initial thread.

This model **does not require creating a full copy of the parent's address space first and then replacing it**. The OS sets up the new process and loads the program image per the platform's interface.

Depending on the API and flags used, the parent can specify which handles are inherited, console or window settings, security token, process attributes, and other startup information.

### 4.4. Do not impose one model on every operating system

| Approach | Idea | Implications to remember |
| --- | --- | --- |
| **fork-like** | Creates a child based on parent state. | Parent and child continue on two branches; usually needs a follow-up step to run a different executable. |
| **spawn / create-process** | Creates a new process with a specified executable and arguments. | The OS sets up the process image and startup state per the API. |
| **Host-managed worker** | The host or supervisor creates a process/worker via its own mechanism. | May add sandboxing, limits, and custom configuration. |

Specific API names and semantics vary across platforms. Do not assume every operating system has fork, or that every API named spawn shares the same resource-inheritance behavior.

## 5. Replacing the running program: the exec model

In POSIX-style systems, the exec family of functions loads a new program image into the **current process**. Key points:

- The process does not turn into a new child process just by calling exec.
- The PID is typically preserved.
- The old program image is replaced by the new program image.
- The old flow of control does not continue after a successful exec.
- Some process attributes and resources are retained per OS rules; others are reset.

~~~mermaid
flowchart LR
    A["Process PID 420<br/>Program image A"] -->|"exec succeeds"| B["Process PID 420<br/>Program image B"]
    A -.->|"Old program image replaced"| X["No code A left to continue"]
~~~

PID 420 is just an example. The diagram illustrates the same process replacing its program image.

### 5.1. Why is program image replacement needed?

A common pattern is a launcher or child preparing the environment and then replacing its program image with the actual target executable:

1. Parent creates child.
2. Child prepares file descriptors, working directory, permissions, or environment.
3. Child asks the OS to replace the program image with the target executable.
4. If replacement succeeds, the new executable begins running in that process.
5. If it fails, the child remains on the old program image and must handle the error.

This approach separates **process preparation** from **target program execution**.

### 5.2. How does exec differ from spawn?

| Attribute | Program image replacement (exec-style) | Creating a new process (spawn/create-style) |
| --- | --- | --- |
| Process count | Current process continues existing. | Creates a new process. |
| PID | Usually keeps the current PID. | New process gets a new identifier. |
| Program image | Replaces old image with new image. | Loads program image for the new process. |
| Current flow | Does not return to instructions after exec on success. | Parent continues independently; child starts at the new entry point. |
| Resources | Retains resources specified as valid by the OS. | Receives resources passed or inherited per the API. |
| Common purpose | Turn child/launcher into the target program. | Run another program while the parent continues. |

A shell may provide a built-in command named exec to replace the shell itself with another program. This is an intuitive way to see why **replacing a program image does not necessarily create a new PID**.

### 5.3. Exec is not always a mandatory step

A child created via the fork model can continue running code from its original program image without calling exec. A process created directly via a create-process API already receives the target executable in the creation operation. An embedded host may load a new module into an existing process without replacing the entire program image.

Therefore, clarify whether you are discussing **loading a module**, **creating a new process**, or **replacing the entire program image**.

## 6. What is resource inheritance?

When creating a process, the OS or API may transfer part of the state and resources from parent to child. This is commonly called **resource inheritance**. However, "inheritance" does not mean everything is copied verbatim, nor does it mean parent and child always own a resource in the same way.

It can be categorized into forms:

1. **Copying values/state:** the child receives its own initial copy of certain data such as the environment block.
2. **Creating a new reference or handle to the same object:** two processes may reference a shared kernel object or open file description.
3. **Intentional sharing:** two processes map a shared memory region or use inter-process synchronization objects.
4. **Inheriting startup attributes:** the child receives working directory, security context, or initial settings per platform rules.
5. **Non-inheritance:** resources not selected, marked close-on-exec, or having no meaningful transfer semantics into a new process.

### 6.1. Resource classification table

| Resource / state | Common behavior when creating a child | What to verify |
| --- | --- | --- |
| **Address space** | Has separate initial state; fork-like may use COW. | Which regions are genuinely shared memory? |
| **Environment variables** | Usually copied into the child's initial environment. | Does the API pass a custom block or an empty environment? |
| **Working directory** | Child usually starts with the parent's current directory or a specified value. | Is it changed before running the target executable? |
| **File descriptors / handles** | May be selectively inherited or have references duplicated. | Inheritance flags, close-on-exec, permissions, and ownership. |
| **Standard input/output/error** | Usually configured, inherited, or redirected via pipes/files. | Which device or stream does the child read from/write to? |
| **Sockets / pipes** | Handles may be passed for communication or sharing endpoints. | Who closes which end, and who owns the protocol? |
| **Credentials / security token** | May be inherited, transformed, or reassigned per policy. | OS rules, user, group, capabilities, tokens, and privilege transitions. |
| **Signal / event state** | Partly kept, reset, or reinitialized. | OS-specific semantics, especially across exec. |
| **Resource limits / job policy** | May be inherited or assigned by a supervisor. | Which limits apply to the child and can they change? |
| **Thread state** | New process typically gets an initial thread; not an exact copy of all parent threads. | API behavior and rules when the parent is multi-threaded. |

This table is an overview. Specific behavior must be checked against the API and OS in use; there is no single universal rule for every resource type.

## 7. File descriptors, handles, and underlying objects

File descriptors (in many Unix-like systems) and handles (in many system APIs) are **identifiers/reference points within a process context**, not necessarily the physical resource itself.

For example, a process has a descriptor pointing to an open file description. When a descriptor is inherited across fork, parent and child can have two separate descriptors referencing the same open file description. State such as file offset or certain status flags may be shared per platform semantics.

~~~mermaid
flowchart TD
    P["Parent descriptor table"]
    C["Child descriptor table"]
    P -->|"descriptor 3"| O["Open file description"]
    C -->|"descriptor 3"| O
    O --> F["File / kernel I/O object"]
~~~

This means:

- The two processes' descriptor tables are separate tables.
- Two descriptors can reference the same kernel-side object.
- Closing a descriptor in one process does not necessarily close the object immediately if other references remain.
- Read/write operations may affect shared state such as the file offset, depending on object type.
- If independent state is needed, the resource may need to be reopened instead of merely inheriting a reference.

For handles on some OSes, inheritance may require marking the handle as inheritable and enabling an inheritance option at process creation. Some APIs support a **handle allowlist** so only explicitly listed handles are passed.

## 8. Environment variables and working directory

### 8.1. Environment is typically an initial state snapshot

Environment variables are typically passed to the child as a set of name–value pairs at creation time. Afterward, the parent modifying its own environment does not automatically update the child's environment, and vice versa.

This differs from a directly shared configuration store. If two processes need dynamic configuration synchronization, they must use IPC, a file/config service, shared memory, or a mechanism designed for shared updates.

The environment can contain paths, run modes, runtime configurations, and sometimes sensitive data. Secrets should not be passed via the environment casually if the platform, monitoring tools, or process dumps could expose them.

### 8.2. Working directory is the child's starting state

The child typically starts with a working directory inherited from the parent or specified at creation. Once the child changes its own working directory, that change does not alter the parent's working directory.

Relative paths are resolved based on the working directory of **the process performing the operation**, not necessarily the directory containing the executable. Therefore, the same program may read the wrong file when launched from a service manager, shell, or container with a different working directory.

When creating a process, explicitly specify:

- Desired working directory.
- Required environment.
- Absolute executable path or reliable search rules.
- Input and output file descriptors/handles.
- User permissions or security token.
- Resource limits to enforce.

## 9. Standard input, output, error, and pipes

A parent can connect a child's I/O to a terminal, file, pipe, or other device. This forms the foundation for command pipelines and log-collecting supervisor models.

~~~mermaid
flowchart LR
    U["Data source / stdin"]
    P["Parent process"]
    C["Child process"]
    O["stdout pipe"]
    E["stderr pipe"]
    R["Parent reads output"]
    U --> P
    P -->|"child's stdin"| C
    C --> O --> R
    C --> E --> R
~~~

For example, a parent can create pipes, pass the appropriate read/write ends to the child, and close the ends it no longer uses. When pipe ends are not closed properly, a process can wait forever because another open reference still exists elsewhere; the parent may never receive EOF even after the child has finished writing data.

A solid design must clarify:

- Which process owns each end of the pipe?
- Who closes the write end when no more data remains?
- Does the parent read stdout and stderr concurrently or sequentially?
- Is there a risk of a full buffer blocking the child?
- If the child is stopped, who collects status and cleans up the pipes?

Do not pass all of the parent's handles to the child if the child only needs a few I/O streams. **Selective inheritance** reduces resource leaks and access surface area.

## 10. Credentials and security permissions

Process creation is an important security boundary. A child may run under the parent's identity, a different identity, or a restricted security context depending on OS and policy.

Concepts you may encounter:

- **User/group identity:** user and group identities.
- **Security token / credential:** authentication metadata and permissions attached to the process.
- **Capability:** specific permission granted over a resource or action.
- **Privilege elevation/drop:** changing permission levels within allowed bounds.
- **Sandbox:** restricting accessible resources and APIs.
- **Resource limits:** caps on CPU, memory, process count, file handles, or other resources.

Do not assume a child always has the exact same permissions as its parent. Some executable loading mechanisms can change credentials based on file attributes or policy; a supervisor may launch a child with a separate token; a container or sandbox may apply additional namespaces and limits.

**Safety rule:** pass only the permissions and resources the child needs. If the child only needs to read a single file, avoid giving it all of the parent's handles or administrative privileges.

## 11. What happens to resources when exec replaces the program image?

In the POSIX model, exec replaces the current process's program image. Some process attributes continue to exist, though not all prior state is preserved verbatim.

Common rules:

- PID and basic process relationships continue belonging to the same process.
- Working directory and certain attributes such as umask are typically preserved.
- File descriptors usually remain open across exec unless marked close-on-exec.
- Signal dispositions for certain handler types are reset per exec rules.
- Old memory image, stack, and old code are replaced by the new program image.
- Other threads in a multi-threaded process do not continue as independent threads after a successful exec; the process transitions to the new image with a new execution thread per platform rules.

This describes the POSIX family of behaviors, not rules applied identically to every OS. Direct process-creation APIs follow different rules.

### 11.1. Close-on-exec

A file descriptor can be marked to automatically close when the process performs a successful exec. This mechanism prevents the new executable from inadvertently receiving resources that the launcher only used during preparation.

Example:

- Parent creates a temporary file descriptor to read configuration.
- Child prepares the descriptors needed by the target program.
- Unneeded descriptors are marked close-on-exec or closed explicitly.
- When exec succeeds, the OS closes the marked descriptors.
- The new program sees only the descriptors intentionally retained by design.

With handle APIs on other platforms, the equivalent mechanism may be a non-inheritable flag or an allowlist of permitted handles.

## 12. End-to-end example: launcher creates child then replaces program image

Suppose a service manager wants to run a worker with stdin/stdout connected via pipes, a separate working directory, and a specific environment.

~~~mermaid
sequenceDiagram
    participant M as Supervisor / parent
    participant O as OS
    participant C as Child process
    participant W as Worker program

    M->>O: Create pipes and prepare launch attributes
    M->>O: Create child
    O-->>M: Return child identity / process handle
    C->>C: Prepare descriptors, cwd, environment
    C->>O: Request program image replacement (fork/exec model)
    O-->>C: Load target executable
    C->>W: Start at worker entry point
    W-->>M: Send output via pipe
    M->>O: Wait or collect child status
~~~

In a direct process-creation API, the preparation and executable-loading steps can be performed by the OS within a single process-creation operation. The diagram illustrates role separation; it does not require every OS to use the same call sequence.

### 12.1. Platform-neutral pseudocode

~~~text
function start_worker(executable, arguments, config):
    pipe_in  = create_pipe()
    pipe_out = create_pipe()

    launch_options = {
        executable: executable,
        arguments: arguments,
        environment: config.environment,
        working_directory: config.working_directory,
        standard_input: pipe_in.read_end,
        standard_output: pipe_out.write_end,
        standard_error: config.error_sink,
        security_context: config.worker_identity,
        inherited_resources: [pipe_in.read_end, pipe_out.write_end]
    }

    child = create_process(launch_options)

    close_parent_copy_of_child_only_ends()

    if child.creation_failed:
        close_all_pipe_ends()
        report_creation_error()
        return FAILURE

    stream_worker_output(child, pipe_out.read_end)
    result = wait_for_process(child)
    close_remaining_resources()
    return result
~~~

This is architectural pseudocode. Specific field names and semantics depend on the OS/API. In real implementations, the parent typically keeps the pipe ends it needs to read/write and closes the ends meant only for the child to avoid holding unintended references.

## 13. Common errors when creating processes and passing resources

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot create child | Executable missing, insufficient permissions, exhausted resources, invalid arguments, or policy denial. | OS error code, path, user/token, process and memory limits. |
| Child runs with wrong configuration | Environment or working directory is incorrect. | Dump effective configuration, command line, and child's cwd. |
| Child cannot read stdin | Pipe/handle was not passed or read end was closed. | Handle/descriptor table and pipe closing order. |
| Parent waits forever for EOF | Some process still holds the pipe's write end open. | Find all references to the write end and close the proper ends. |
| Child output hangs | stdout/stderr buffer full because parent is not reading. | Read both streams concurrently or use a suitable collection mechanism. |
| File offset changes unexpectedly | Parent and child reference the same open file description. | Check how descriptors were opened/inherited and offset state. |
| New executable does not see expected file/handle | Handle was marked close-on-exec or omitted from inheritance list. | Inheritance flags, handle allowlist, and I/O setup. |
| Child has overly broad permissions | Inherited sensitive tokens, capabilities, or handles. | Actual security context and list of passed resources. |
| Child starts but runtime fails | Missing runtime dependencies, libraries, or configuration in child's environment. | Loader diagnostics, environment, library paths, and bootstrap logs. |
| Child process persists after parent terminates | Child lifecycle not managed per desired policy. | Supervisor, parent-death policy, service manager, and OS behavior. |

## 14. Child lifecycle: waiting, exiting, and collecting status

After creating a process, the parent or supervisor typically needs to manage the outcome. The child can exit normally with an exit status, fail, be requested to stop, or be terminated by the system.

A simple lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Creating
    Creating --> Running: creation succeeds
    Creating --> CreationFailed: cannot create
    Running --> Exited: normal termination
    Running --> Failed: error or stopped
    Exited --> Collected: parent/supervisor collects
    Failed --> Collected: parent/supervisor collects
    CreationFailed --> [*]
    Collected --> [*]
~~~

On Unix-like systems, the parent can use the wait family to collect child status. If the child exits yet the parent has not collected the status, the child may remain in a zombie state for a time to preserve termination metadata. Once waited on, that metadata is reclaimed. Other operating systems have different process object and handle management models.

Do not confuse:

- **Process exit:** the child has finished executing.
- **Resource cleanup:** the OS reclaims process resources per platform rules; some external resources must be handled by the application.
- **Status collection:** the parent/supervisor receives the exit code or termination info.
- **Process handle close:** closing the reference to the process object in APIs that require separate handle management.

A process may have already exited while the parent still keeps a handle to read the exit code or status. Conversely, closing a handle does not necessarily mean asking the child to terminate.

## 15. When the parent terminates before the child

Lifecycle relationships between parent and child depend on the OS and management mechanisms. Some systems allow the child to continue running after the parent exits; the child may be adopted by another management process. Some supervisor or job control environments can be configured to stop the entire group of children when the parent/service stops.

Therefore, if an application spawns background workers, define clearly:

- Is the worker allowed to outlive the parent?
- Who is responsible for collecting exit status?
- When the service restarts, must old workers stop?
- Are there timeouts and terminate/escalate policies?
- Who closes pipes, sockets, file handles, and shared resources?
- If the parent crashes, could the worker continue causing unintended side effects?

A dedicated **supervisor** managing workers is typically more reliable than letting a parent process exit without a lifecycle policy.

## 16. Creating processes in a multi-threaded environment

Creating a process from a process with multiple threads requires attention to synchronization state.

In the POSIX model, after fork from a multi-threaded process, only the thread that called fork exists in the child. Mutexes in memory may be held by another thread at the moment of fork; the thread owning that lock does not exist in the child. Therefore, arbitrarily calling complex library functions in the child before exec can cause deadlocks or unsafe behavior.

A common design pattern is:

- Prepare required data and descriptors beforehand.
- Keep the child's code between fork and exec minimal.
- Call only operations permitted by the platform at that stage.
- Execute exec early.
- If using direct spawn/create-process APIs, leverage startup attribute interfaces to minimize post-creation actions.

This is a platform-dependent detail. Do not apply fork rules to other process-creation APIs, though the general principle remains **do not carry incomplete synchronization state into the child**.

## 17. Security and reliability in resource inheritance

Resource inheritance is useful, yet it is also a source of security bugs:

### 17.1. Handle and descriptor leaks

If a child receives all of the parent's handles, it can access files, sockets, or objects it does not need. Remaining open handles can also prevent resources from closing, retain file locks, or block pipes from receiving EOF.

**Mitigation:** use allowlists, close-on-exec, non-inheritable handles, or explicitly close unneeded resources.

### 17.2. Information leakage via environment

The environment may contain tokens, internal paths, or sensitive configuration. A child that does not need to know a secret should not receive that secret. Process management tools and diagnostic dumps may also expose command lines/environments depending on permissions.

**Mitigation:** pass minimal data, use secret providers or controlled IPC when appropriate, and avoid placing secrets on command lines if they risk exposure.

### 17.3. Excessive permissions

A child running with the parent's tokens or capabilities may perform more actions than required. Specifying a trusted executable does not replace restricting its permissions.

**Mitigation:** run under an appropriate identity, drop privileges, apply sandboxes/resource limits, and pass only necessary handles.

### 17.4. Race conditions on paths and resources

If the parent checks a file and then the child reopens it using a relative path, the working directory or file contents could change between the two steps. Some systems allow passing an already-open handle to avoid re-resolving the path; this must be used according to appropriate policies and permissions.

**Mitigation:** resolve absolute paths, check permissions, use already-open handles when appropriate, and avoid relying on directory state that another process can modify.

## 18. Easily confused concepts

| Concept | Distinction |
| --- | --- |
| **Creating a process vs. creating a thread** | A process has resource/address space boundaries; a thread is an execution control flow inside a process. |
| **Fork vs. exec** | Fork creates a child per the fork model; exec replaces the calling process's program image. |
| **Exec vs. spawn** | Exec replaces the current program image; spawn/create typically creates a new process. |
| **Inheritance vs. sharing** | Inheritance is the rule for passing state/resources at creation; sharing is multiple processes accessing an object or memory region via a specific mechanism. |
| **Copy-on-write vs. shared memory** | COW creates a copy on write to maintain private memory; shared memory is an intentional sharing mechanism. |
| **Handle vs. underlying resource** | A handle/descriptor is a reference inside a process; the kernel-side object may be pointed to by multiple references. |
| **Process exit vs. close process handle** | A process finishing execution differs from closing a management reference to the process object. |
| **Process image vs. runtime** | A process image is loaded code/data; runtime is software and services supporting execution, which may reside inside the image or be provided by the host. |

## 19. Key takeaways

**Creating a new process** establishes an independent execution entity managed by the OS. **Replacing a program** in the exec model replaces the current process's program image, typically keeping the PID. **Resource inheritance** selectively passes required state or references to the new process; behavior can be copying, shared referencing, explicit sharing, or non-inheritance.

When designing or investigating a launch path, determine:

1. Who creates the process and with which API/model?
2. Is the program image loaded immediately at creation or replaced after a preparation step?
3. How do PID, parent-child relationships, and the initial thread change?
4. Which environment, working directory, I/O, handles, and security context are passed?
5. Which resources are copied, jointly referenced, intentionally shared, or closed on exec?
6. Who manages exit status, cleanup, and child lifecycle?

These questions help understand processes as part of the general software execution environment. They apply regardless of which language an application is written in or which specific runtime it uses.
