# Seccomp and Restricting Allowed Syscalls

In the **Container Runtime Security and Privilege Reduction** chapter, seccomp is a Linux mechanism that restricts which system calls (syscalls) a process is allowed to invoke. An application may need many syscalls to start up and process work, yet does not necessarily need the entire kernel interface. Seccomp narrows the attack surface by allowing a required set of syscalls and rejecting the rest according to policy.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on seccomp-BPF on Linux, how Docker applies its default profile or a custom profile, how to read and validate syscall policies, as well as the relationship between seccomp and capabilities, namespaces, filesystem permissions, and other runtime security mechanisms.

After this lesson, learners can:

- Explain syscalls and the role of seccomp in protecting the kernel.
- Describe how seccomp-BPF evaluates syscalls and syscall arguments.
- Distinguish the `ALLOW`, `ERRNO`, `KILL`, `TRAP`, `LOG`, and `TRACE` actions.
- Understand the allowlist orientation of Docker's default seccomp profile.
- Declare a custom seccomp profile in Docker CLI and Docker Compose.
- Recognize seccomp's limitations when filtering file paths or pointer data.
- Distinguish seccomp from Linux capabilities, namespaces, cgroups, and LSMs.
- Test profiles against real workloads and troubleshoot denied syscall errors.

## 1. What Is a Syscall?

Normal applications run in user space. When they need the kernel to perform a privileged operation or access kernel-managed resources, applications invoke a system call.

Familiar syscalls:

| Task Group | Example Syscalls |
|---|---|
| Reading and writing data | `read`, `write`, `openat`, `close` |
| Process creation | `clone`, `fork`, `execve`, `wait4` |
| Memory management | `mmap`, `mprotect`, `munmap`, `brk` |
| Networking | `socket`, `connect`, `bind`, `listen`, `accept4` |
| Time | `clock_gettime`, `nanosleep` |
| Synchronization | `futex`, `eventfd` |
| Process info | `getpid`, `getuid`, `uname` |
| Filesystem management | `mkdir`, `unlinkat`, `renameat`, `fstat` |

A process can invoke syscalls directly or through language runtimes, `libc`, frameworks, and other libraries. Therefore, reading an application's source code alone is insufficient to know the complete set of required syscalls.

For example, an API server might not call `mmap` directly in its source code, yet its language runtime or allocator may still rely on this syscall to manage memory.

## 2. How Does Seccomp Restrict Syscalls?

Seccomp stands for secure computing mode. Linux provides seccomp modes to restrict a process's syscall behavior. The mechanism commonly used in containers is **seccomp filter**, also known as seccomp-BPF.

Seccomp-BPF attaches a filter to a process. Whenever the process invokes a syscall, the kernel passes the syscall information and certain arguments into the filter. The filter decides whether the syscall is permitted to proceed, returns an error, sends a signal, or takes another configured action.

~~~mermaid
flowchart TD
    APP["Application in container"] --> CALL["Invoke syscall"]
    CALL --> FILTER["Seccomp-BPF filter"]
    FILTER --> DECIDE{"Evaluate syscall and arguments"}
    DECIDE -->|"ALLOW"| KERNEL["Kernel executes syscall"]
    DECIDE -->|"ERRNO"| ERROR["Return error code to application"]
    DECIDE -->|"TRAP / KILL"| SIGNAL["Send signal or terminate process"]
    DECIDE -->|"LOG / TRACE"| OBSERVE["Log or forward to tracer"]
~~~

Seccomp filters at the syscall boundary between user space and the kernel. It is not a network proxy, firewall, or file content filter. Its goal is to limit the kernel interface a process can use.

### What Can a Seccomp Filter Inspect?

A filter can evaluate:

- The syscall number.
- The syscall architecture (architecture/ABI).
- Integer values of syscall arguments.
- Comparison conditions on an argument, such as equality, inequality, greater-than, or bitmask checks.

A seccomp filter cannot dereference pointers to read strings or arbitrary data structures in process memory. Consequently, you cannot use seccomp to inspect a file path string passed via a pointer to `openat` and allow only a specific directory.

To restrict file paths or access permissions, combine filesystem permissions, read-only mounts, mount namespaces, AppArmor, or SELinux depending on the environment.

## 3. Seccomp and Process Lifecycle

Seccomp filters are attached to processes/threads per kernel rules. When a process spawns child processes, filters are inherited; filters also remain active when a process calls `exec` to run another program.

This has important implications for containers:

- The runtime can set up seccomp before running the container's entrypoint.
- The application and its child processes normally continue under the applied filter.
- A process cannot arbitrarily remove an installed filter through normal means.
- Applying or synchronizing filters across multiple threads follows specific rules; runtimes can install the filter before the application spawns threads.

Seccomp does not create namespaces or cgroups on its own. The runtime coordinates multiple Linux mechanisms to assemble the container environment.

## 4. Seccomp Actions

A profile defines a default action and can specify custom actions for individual syscalls or groups of syscalls.

| Action | Meaning |
|---|---|
| `SCMP_ACT_ALLOW` | Allow the syscall to proceed |
| `SCMP_ACT_ERRNO` | Deny the syscall and return an errno to the process |
| `SCMP_ACT_KILL_PROCESS` | Terminate the entire process |
| `SCMP_ACT_KILL_THREAD` | Terminate the thread invoking the syscall |
| `SCMP_ACT_TRAP` | Send `SIGSYS` to handle the blocked syscall |
| `SCMP_ACT_LOG` | Log the syscall per kernel logging capabilities and continue |
| `SCMP_ACT_TRACE` | Notify a tracer such as `ptrace` to handle via its mechanism |
| `SCMP_ACT_NOTIFY` | Forward the request to a supervisor via seccomp user notification |

Support for individual actions depends on kernel and runtime versions. Not every host supports every action.

### Choosing the Default Action

For an allowlist profile, typically choose:

- `defaultAction` set to `SCMP_ACT_ERRNO` to reject unlisted syscalls.
- Explicitly allow the syscalls the application requires.

`ERRNO` is usually easier to diagnose than `KILL` because the application receives an error rather than terminating abruptly. However, an application may handle errors poorly or fail to start if a required syscall is missing.

For observation profiles, `LOG` can help understand a workload, though it is not a denying action. Logging also depends on kernel and audit/logging configuration.

Do not use `KILL_PROCESS` as the default action for an initial test profile: a single omitted syscall can kill the container immediately, making root-cause investigation difficult.

## 5. Docker Default Seccomp Profile

Docker Engine applies a **default seccomp profile** to Linux containers if the operator does not select another profile and does not disable the mechanism. The default profile follows an allowlist design:

- A set of syscalls needed by common container applications is allowed.
- High-risk or unnecessary syscalls are generally denied.
- Some rules may depend on capabilities granted to the container.
- The profile can change across Docker Engine and runtime versions.

The default profile is a baseline for most workloads. It reduces the attack surface without requiring operators to author custom profiles for every application.

Do not assume the default profile permits every syscall. Specialized applications may require syscalls absent from the allowlist, resulting in runtime errors.

### Default Seccomp Is Not the Only Security Policy

Docker also provides mechanisms such as:

- Linux capabilities to restrict special privilege groups.
- Namespaces to isolate processes, networking, mounts, IPC, and other resources.
- Cgroups to control resources.
- AppArmor or SELinux to enforce object access policies.
- Read-only root filesystems and mount options to restrict data writes.
- `no-new-privileges` to prevent processes from gaining privileges via `setuid`/`setgid`.

Seccomp complements these mechanisms. A syscall allowed by seccomp can still fail due to missing capabilities, filesystem permissions, or LSM policies.

## 6. Custom Seccomp Profiles Replace the Default Profile

When declaring a custom seccomp profile in Docker, the custom profile is used *instead of* the default profile; do not assume Docker automatically merges custom rules with all default rules.

This is critical. A custom profile with `defaultAction` set to `ALLOW` that blocks only a few syscalls could inadvertently permit many syscalls that the default profile previously blocked.

If a custom profile is needed:

1. Start from a profile matching the Docker/runtime version in use.
2. Keep required architecture and syscall rules.
3. Modify only syscalls with clear justification.
4. Thoroughly test startup, requests, shutdown, and background jobs.
5. Version-control the profile alongside the application and deployment environment.

Do not write a few-line profile and treat it as equivalent to Docker's default profile.

## 7. JSON Structure of a Seccomp Profile

Docker seccomp profiles are typically expressed in JSON. Important fields include:

- `defaultAction`: action applied when no specific rule matches.
- `defaultErrnoRet`: errno returned when the default action is `ERRNO`, if declared.
- `architectures`: architectures/ABIs supported by the profile.
- `syscalls`: list of syscall rules, each specifying syscall names, an action, and optional argument conditions.

Illustrative example of a small allowlist for a very simple Linux x86-64 program:

~~~json
{
  "defaultAction": "SCMP_ACT_ERRNO",
  "defaultErrnoRet": 1,
  "architectures": [
    "SCMP_ARCH_X86_64"
  ],
  "syscalls": [
    {
      "names": [
        "read",
        "write",
        "close",
        "fstat",
        "newfstatat",
        "lseek",
        "mmap",
        "mprotect",
        "munmap",
        "brk",
        "rt_sigaction",
        "rt_sigprocmask",
        "rt_sigreturn",
        "exit",
        "exit_group",
        "arch_prctl",
        "set_tid_address",
        "set_robust_list",
        "prlimit64",
        "getrandom",
        "futex",
        "clock_gettime",
        "openat"
      ],
      "action": "SCMP_ACT_ALLOW"
    }
  ]
}
~~~

This profile only illustrates the allowlist structure and is not a general-purpose production profile. Real programs may need additional syscalls to initialize, resolve DNS, open network connections, write logs, spawn threads, or shut down. The architecture list must also match the image and host; the example above declares only x86-64.

For multi-architecture applications, determine the corresponding ABI and syscalls for each platform. Do not copy an x86-64 syscall list verbatim to ARM64 without verification.

## 8. Rules Based on Syscall Arguments

Seccomp can inspect numeric syscall arguments. For example, a rule can permit only a specific argument value or check a bitmask.

A rule may look like:

~~~json
{
  "names": [
    "some_syscall"
  ],
  "action": "SCMP_ACT_ALLOW",
  "args": [
    {
      "index": 0,
      "value": 0,
      "op": "SCMP_CMP_EQ"
    }
  ]
}
~~~

In this illustrative example:

- `names` specifies the syscalls to which the rule applies.
- `index` is the 0-based position of the syscall argument.
- `value` is the comparison value.
- `op` is the comparison operator.

Common operators include:

| Operator | Meaning |
|---|---|
| `SCMP_CMP_EQ` | Equal |
| `SCMP_CMP_NE` | Not equal |
| `SCMP_CMP_LT` | Less than |
| `SCMP_CMP_LE` | Less than or equal |
| `SCMP_CMP_GT` | Greater than |
| `SCMP_CMP_GE` | Greater than or equal |
| `SCMP_CMP_MASKED_EQ` | Bitmask comparison |

This is an illustrative structure; syscalls and arguments must be chosen according to kernel/runtime documentation. Do not use `some_syscall` in a real profile.

### Limitations When Filtering Arguments

Seccomp sees the register values passed to the syscall, not the contents of memory pointed to by a pointer argument. For example, `openat` takes a pointer to a path string. Seccomp can inspect other numeric arguments of `openat`, but cannot read the string to allow `/data/file.txt` and deny `/etc/shadow`.

To restrict file paths, use filesystem permissions, mount namespaces, read-only mounts, AppArmor, or SELinux.

## 9. Applying a Custom Profile via Docker CLI

Suppose the profile is stored on the host at an absolute path:

~~~bash
docker run --rm \
  --security-opt seccomp=/absolute/path/to/seccomp-profile.json \
  my-api:1.0
~~~

The Docker daemon must be able to read the profile at the supplied path within the daemon's execution environment. With Docker Desktop, paths and file-sharing availability depend on how Desktop exposes files to its Linux VM; verify in your actual environment.

For a running container, changing the profile requires recreating the container with the new configuration. Editing the JSON file on the host does not alter the filter on an already-running process.

### Relying on the Default Profile

If no custom profile is required, omit the `seccomp` option. Docker will use the Engine's default profile according to configuration.

Do not use:

~~~bash
docker run --security-opt seccomp=unconfined my-api:1.0
~~~

in normal deployments. `unconfined` disables the seccomp filter for the container; consider it only during controlled diagnostics to check whether an error is seccomp-related, then restore the protective profile.

## 10. Declaring Seccomp in Docker Compose

Compose can pass security options per service:

~~~yaml
services:
  api:
    image: my-api:1.0
    security_opt:
      - seccomp=/absolute/path/to/seccomp-profile.json
      - no-new-privileges:true

  database:
    image: postgres:16
    security_opt:
      - no-new-privileges:true
~~~

In this example:

- `api` uses a custom seccomp profile.
- Both `api` and `database` enable `no-new-privileges`.
- `database` does not declare a custom seccomp profile, so it continues using Docker's default profile.

The profile path must resolve and be accessible to the Docker daemon. Use a path valid for the host or active Docker Desktop environment.

If you only want Docker's default seccomp profile, omit the `seccomp` line from `security_opt`. Do not reference an assumed placeholder default profile.

After editing the Compose file:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate api
~~~

Verify the newly created container has the expected configuration:

~~~bash
docker inspect api
docker compose ps
~~~

`docker inspect` checks the security configuration declared for the container. Confirming the filter is actually enforced by the kernel may require inspecting runtime state, logs, or syscall behavior in a test environment.

## 11. Seccomp, Capabilities, and no-new-privileges

Seccomp and Linux capabilities address different layers.

Capabilities split traditional root administrative rights into privilege groups such as:

- `CAP_NET_ADMIN`: administering certain network configurations.
- `CAP_SYS_ADMIN`: a very broad set of privileges covering many administrative operations.
- `CAP_SYS_PTRACE`: inspecting or controlling other processes within permitted scope.
- `CAP_SYS_CHROOT`: using `chroot`.

Seccomp limits which syscalls can be invoked. Capabilities determine whether the process holds permission to perform specific privileged operations.

For example:

- Seccomp may permit the `mount` syscall, yet the process can still be denied due to lacking `CAP_SYS_ADMIN`.
- A process may hold the required capability, yet if seccomp blocks the `mount` syscall, the operation still fails.
- `no-new-privileges` prevents a process from acquiring additional privileges through mechanisms like `setuid`/`setgid` on exec.

A Docker configuration commonly combines:

~~~bash
docker run -d \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --security-opt seccomp=/absolute/path/to/seccomp-profile.json \
  my-api:1.0
~~~

Add back only capabilities genuinely required by the application. Do not grant `CAP_SYS_ADMIN` to resolve a syscall error without first determining the root cause.

## 12. How Seccomp Works Together with Namespaces, Cgroups, and LSMs

Container protection mechanisms complement one another:

| Mechanism | Question Addressed by the Mechanism |
|---|---|
| Namespaces | Which resources and objects can the process see? |
| Cgroups | How much resource can the process group consume? |
| Capabilities | Which special privileges does the process hold? |
| Seccomp | Which syscalls can the process invoke? |
| AppArmor/SELinux | Which objects can the process access under LSM policies? |
| Filesystem permissions | Do UID/GID and mode allow the file operation? |
| `no-new-privileges` | Can the process gain additional privileges across `exec`? |

No mechanism completely replaces another. For instance, seccomp can block the `ptrace` syscall, while LSMs and capabilities still play a role in restricting process observation.

## 13. Observing Syscalls Before Authoring a Profile

Do not guess the set of syscalls an application needs. Observe the application across representative scenarios:

- Initial startup.
- Normal request handling.
- High load or high connection counts.
- Database, DNS, and message broker connections.
- File read/write, uploads/downloads.
- Worker/thread creation or background jobs.
- Config reloads and shutdown.

On Linux, `strace` can record syscalls:

~~~bash
strace -f -c -p 1234
~~~

Or run the program under `strace` in a test environment:

~~~bash
strace -f -c /app/server
~~~

`-f` traces child processes; `-c` summarizes syscall counts. Filtering options or detailed trace logs can be used when searching for a specific call.

`strace` uses the `ptrace` mechanism. If a profile or capability blocks `ptrace`, tracing inside the container may fail. You can observe from the host or use a dedicated debug environment, but do not widen privileges on production containers merely for convenient tracing.

Syscalls observed in a single run are unlikely to cover every execution path of the application. Repeat observations across multiple scenarios and environments.

## 14. Step-by-Step Testing of Custom Profiles

A practical workflow:

1. Identify the image, runtime version, host architecture, and kernel.
2. Record the default seccomp profile currently in use.
3. Observe syscalls of a representative workload.
4. Create a copy of an appropriate profile as a starting point.
5. Adjust a small, well-justified group of rules.
6. Run the container with the new profile in a test environment.
7. Test startup, requests, background jobs, I/O, networking, and shutdown.
8. Collect `EPERM`, `ENOSYS`, `SIGSYS` errors, or relevant kernel logs.
9. Tune rules and repeat testing.
10. Store the profile under version control, review, and release processes.

Do not deploy an untested profile to production. An overly strict profile can break an application on an infrequent code path triggered only by rare events.

## 15. Identifying Syscalls Denied by Seccomp

Behavior depends on the rule's action:

- With `ERRNO`, the syscall returns an error such as `EPERM` or the configured errno.
- With `TRAP`, the process receives `SIGSYS`; the application may terminate or handle the signal.
- With `KILL`, the process or thread terminates according to the action.
- With `LOG`, the syscall is logged via supported logging mechanisms and proceeds.

Some applications do not explicitly report the blocked syscall, surfacing only high-level errors like failing to start, failing to spawn threads, or failing to open sockets.

When investigating:

- Check application logs and exit codes.
- Inspect container status and exact failure timing.
- Use `strace` in a debug environment if possible.
- Inspect audit/kernel logs when the action and kernel support logging.
- Compare against a run using the default profile.
- Test controlled custom profiles to isolate the relevant rule.

Do not assume `EPERM` always comes from seccomp. Missing capabilities, filesystem permissions, LSMs, or namespaces can produce similar errors.

## 16. When Should You Use a Custom Seccomp Profile?

Custom profiles are beneficial when:

- The application has a stable workload and required syscalls have been observed.
- There is a requirement to reduce the attack surface beyond the default profile.
- A group of containers runs specialized workloads with a small syscall set.
- The organization has processes for testing, versioning, and updating profiles.

Do not create a custom profile simply to have an extra security config file. If a profile is hard to maintain, error-prone, or untested, Docker's default profile may be the safer and more practical choice.

### Workloads Requiring Extra Care

The following applications may need different syscall sets across versions or enabled features:

- Language runtimes and applications spawning many threads.
- Databases and storage engines.
- Specialized network or packet-processing applications.
- Build tools, debuggers, and tracing utilities.
- Container management software or systems manipulating namespaces.
- Applications using JIT compilers, nested sandboxes, or newer kernel syscalls.

Verify actual enabled features rather than inferring syscall needs from product names.

## 17. Common Profile Design Mistakes

**Using `defaultAction` `ALLOW` and blocking a few syscalls while thinking it is an allowlist.** That is a denylist. A custom profile can replace Docker's default profile and inadvertently allow more syscalls. Understand `defaultAction` clearly.

**Creating an allowlist that is too short.** Applications may need syscalls from the runtime, `libc`, DNS resolver, TLS, threading libraries, or logging. Observe workloads and test thoroughly.

**Declaring the wrong architecture.** Syscall numbers and ABIs can differ between x86-64, ARM64, and other ABIs. Profiles must match the target platform.

**Trying to filter paths with seccomp.** Seccomp does not read path strings across pointers. Use filesystem permissions, mounts, and LSMs.

**Using `SCMP_ACT_KILL` for every unlisted syscall.** A valid omitted syscall can crash the application immediately. While building a profile, `ERRNO` is usually easier to diagnose.

**Disabling seccomp to make an app run and forgetting to re-enable it.** `unconfined` removes syscall filtering. If used temporarily for comparison, confine it to test environments and restore the policy.

**Treating seccomp as a replacement for capabilities.** Allowing a syscall does not grant the required capability; granting a capability also does not force seccomp to allow the syscall.

**Not testing rare paths.** Startup success is not enough. Background jobs, reloads, error handling, and shutdown may invoke different syscalls.

## 18. Lab: Checking Default Seccomp and a Custom Profile

### Step 1: Run a Container with Default Configuration

~~~bash
docker run --rm alpine:3.21 sh -c 'echo seccomp-default-active'
~~~

Omitting `--security-opt seccomp` instructs Docker to use the Engine's default configuration for the active runtime mode.

### Step 2: Inspect Container Configuration

~~~bash
docker inspect <container-id>
~~~

Inspect the security fields and host/runtime configurations exposed by Docker. Not every kernel filter detail is fully displayed via inspect.

### Step 3: Create a Test Profile

Create `seccomp-lab.json` with `defaultAction` `ERRNO` and a small allowlist tailored to the exact architecture and lab program. Do not use the minimal allowlist example from this lesson as a production profile.

### Step 4: Run the Container with the Test Profile

~~~bash
docker run --rm \
  --security-opt seccomp=/absolute/path/to/seccomp-lab.json \
  my-static-lab:1.0
~~~

Observe whether the container starts and completes its task. If a required syscall is denied, record the error and determine which rule to add.

### Step 5: Compare Behavior

Run the same workload:

- Once with Docker's default profile.
- Once with the custom profile.
- Once in a controlled debug environment if needed to isolate a rule.

Record syscall differences, logs, exit codes, and business outcomes. Do not use `unconfined` as the final release configuration.

### Step 6: Move the Configuration to Compose

~~~yaml
services:
  api:
    image: my-api:1.0
    security_opt:
      - seccomp=/absolute/path/to/seccomp-lab.json
      - no-new-privileges:true
    cap_drop:
      - ALL
~~~

Validate the configuration:

~~~bash
docker compose config --quiet
docker compose up -d --force-recreate api
docker compose logs --tail=100 api
~~~

Retain the custom profile only after thorough testing and with an update process whenever the application or runtime changes.

## 19. Check Your Understanding

Explain or work through the following scenarios:

1. Why can seccomp reduce a container's attack surface?
2. Distinguish a syscall from a system call wrapper in an application library.
3. Does a profile with `defaultAction` `SCMP_ACT_ERRNO` allowing only listed syscalls follow an allowlist or denylist model?
4. Why should a custom seccomp profile be built from the default profile and observed workload behavior?
5. Can seccomp allow `openat` only when the path is `/data/report.txt`? Explain pointer limitations.
6. A syscall returns `EPERM`. Which mechanisms besides seccomp can cause a similar error?
7. Why might a runtime's `nproc` or `mmap` usage need to be considered when building a profile?
8. Why shouldn't an x86-64 profile be assumed suitable for ARM64?
9. Distinguish seccomp from capabilities and `no-new-privileges`.
10. When should you keep Docker's default profile instead of authoring a custom profile?
11. Why might `strace` fail inside a container where `ptrace` is restricted?
12. An application only fails during shutdown. Which syscalls and checks should be observed during that phase?

## 20. Key Takeaways

- Syscalls are the interface processes use to request kernel operations; seccomp restricts which syscalls a process is permitted to invoke.
- Seccomp-BPF evaluates syscalls, architecture, and certain numeric arguments; it does not read path strings across pointers.
- Docker applies a default seccomp profile to Linux containers in standard setups; the default profile is allowlist-oriented.
- A custom profile replaces the default profile in Docker configuration; do not assume rules are automatically merged.
- `defaultAction` `ERRNO` paired with an `ALLOW` list is one way to construct an allowlist; test workloads thoroughly.
- Docker CLI uses `--security-opt seccomp`; Compose uses `security_opt` per service.
- Seccomp complements capabilities, namespaces, cgroups, filesystem permissions, AppArmor/SELinux, and `no-new-privileges`.
- Observe syscalls across startup, requests, background jobs, I/O, and shutdown before writing a profile.
- Distinguish seccomp errors from capability, filesystem permission, or LSM errors.
- Do not use `unconfined` or experimental profiles in production; version profiles and re-test after every change.
