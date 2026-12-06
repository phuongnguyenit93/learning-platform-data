# Observing Operational State, Logs, and Traces

## Observing Processes with `docker top` and Comparing with the In-Container View

When investigating a container, you need to know which processes are running, whether the main process spawned child processes, and how those processes appear both from the host and from inside the container. `docker top` retrieves the container's process list via the Docker Engine, whereas running `ps` inside the container displays processes from the container's PID namespace. Both views describe the same workload, yet PIDs, PPIDs, usernames, and the visible set of processes can differ.

The most important difference is the PID namespace. A process inside a container typically receives its own PID starting from `1`, while that exact same process holds a different PID on the host. `docker top` generally displays PIDs/PPIDs from the host perspective; `docker exec ... ps` displays PIDs/PPIDs from inside the container. Do not match the two lists by PID column alone. Use `NSpid` in `/proc/<host-pid>/status`, process start times, commands, and parent-child relationships to identify processes accurately.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images as well as managing networking, storage, resources, security, and deployment lifecycles. Observing processes from both sides clarifies PID namespaces, verifies the main process, diagnoses hung child processes, identifies zombie processes, and prevents confusing container PIDs with host PIDs during troubleshooting.

### 1. What Is `docker top` Used For?

The `docker top` command lists the running processes inside a container:

```bash
docker top orders-api
```

Invoked from the Docker CLI, this sends a request to the Docker Engine and returns the container's running processes. It is useful when:

- A minimal image lacks `ps`, `top`, or a shell.
- You do not want to install debug tools into a production image.
- You need host PIDs to correlate with `/proc`, host metrics, or kernel logs.
- You want to confirm the main process and its child processes actually exist.
- You need to inspect processes when the application hangs while the container remains `running`.

`docker top` requires a running container. If the container has exited or been removed, use `docker ps -a`, `docker inspect`, and saved logs to investigate the prior run; you cannot view a live process tree for a terminated container.

### 2. Syntax and Format Options

Syntax:

```bash
docker top CONTAINER [ps OPTIONS]
```

Example displaying the default list:

```bash
docker top orders-api
```

You can pass options compatible with the host's `ps` command:

```bash
docker top orders-api -eo pid,ppid,user,stat,comm,args
```

Useful columns:

| Column | Meaning |
|---|---|
| `PID` | Process ID from the host perspective in `docker top` output |
| `PPID` | Parent PID from the host perspective |
| `USER` | Username resolved by the host `ps` from UID/GID if available |
| `STAT` | Process state as represented by host `ps` |
| `COMM` | Short executable/process name |
| `ARGS` | Command line and process arguments |
| `%CPU`, `%MEM` | Resource usage reported by some `ps` implementations |

Supported columns and flags depend on the host `ps` implementation and Docker Engine platform. On Linux, `-eo ...` typically works; `ps` syntax on macOS, BusyBox, or other systems may differ. If an option is unsupported, start with `docker top CONTAINER` and adjust for the host.

`ARGS` can expose tokens or passwords if the application receives secrets via command-line arguments. Restrict sharing raw output verbatim, and never design applications to pass secrets on the command line.

### 3. Viewing Processes from Inside the Container

If the image includes `ps`, you can view processes within the container's PID namespace:

```bash
docker exec orders-api ps -ef
```

Or use procps formatting options on Linux:

```bash
docker exec orders-api ps -eo pid,ppid,user,stat,comm,args
```

In BusyBox-based containers, syntax may be simpler:

```bash
docker exec orders-api ps
```

Not every image contains `ps`. Distroless and many minimal production images omit shells and procps to shrink image size and attack surface. In those cases, `docker top` provides host-side visibility; you can also inspect `/proc` if mounted and permitted, or attach an ephemeral debug container if supported by the orchestration platform.

`docker exec` spawns a new process inside the running container. `ps` executes inside the container's PID namespace, so PID `1` is the container's init process rather than the host's PID `1`.

### 4. PID Namespaces Assign Two PIDs to the Same Process

Linux PID namespaces allow a single process to hold different PIDs across namespace levels. Example:

```text
Host PID namespace                 Container PID namespace
------------------                 -----------------------
PID 1  systemd                     PID 1  java -jar app.jar
PID 2480 containerd-shim            PID 1  (same Java process)
PID 2517 java -jar app.jar          PID 1  (same Java process)
PID 2530 worker-thread/process      PID 14 worker process
```

This diagram illustrates PID relationships only; exact PIDs depend on the host and runtime. The same Java process can appear as PID `2517` on the host while appearing as PID `1` inside the container.

When running:

```bash
docker top orders-api -eo pid,ppid,comm,args
docker exec orders-api ps -eo pid,ppid,comm,args
```

Both commands list the same processes with different `PID` values. That is normal PID namespace behavior, not Docker running two duplicate processes.

### 5. Using `NSpid` to Map Host PIDs and Container PIDs

On a Linux host, `/proc/<host-pid>/status` can include the `NSpid` field. This lists the process's PID across PID namespace levels, from the outermost namespace visible to procfs down to deeper namespaces.

Illustrative example:

```text
Name:   java
Pid:    2517
PPid:   2480
NSpid:  2517 1
```

Here, the process has PID `2517` on the host and PID `1` inside the container's PID namespace. With nested PID namespaces, `NSpid` lists additional numbers.

Retrieve the container's init PID from Docker:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
printf 'Host PID: %s\n' "$PID"
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

`State.Pid` in inspect is the host PID of the container's init process. On Linux, you can use that PID to read `/proc/<pid>/status`, `/proc/<pid>/cmdline`, or `/proc/<pid>/stat`, subject to operator permissions and host security policies.

If the container is not running, `.State.Pid` is usually `0`; never use `0` to read `/proc/0`. Verify `.State.Running` or `docker ps` before reading process state.

### 6. PPID and the Process Tree

`PPID` identifies the parent process. In `docker top`, `PPID` is in the host PID namespace; in `ps` inside the container, `PPID` is in the container PID namespace. Thus, the same process tree carries different PID/PPID numbers across the two views.

Inside the container:

```text
PID  PPID  COMMAND
1    0     /app/entrypoint.sh
7    1     java -jar /app/app.jar
14   7     /app/worker
```

The host view may show:

```text
PID   PPID  COMMAND
2517  2480  /app/entrypoint.sh
2521  2517  java -jar /app/app.jar
2530  2521  /app/worker
```

The PIDs differ, yet the parent-child hierarchy aligns. To visualize the tree inside the container, `ps` may support:

```bash
docker exec orders-api ps -eo pid,ppid,stat,comm,args --forest
```

Depending on procps or BusyBox, `--forest` might not be available. On the host, use:

```bash
docker top orders-api -eo pid,ppid,stat,comm,args
```

`docker top` does not guarantee every `ps` implementation draws trees like `ps --forest`; it provides the process fields for operators to correlate.

### 7. PID 1 Inside a Container Has a Special Role

The first process in a PID namespace normally receives PID `1`. It plays a critical role:

- It is the root of the process tree within that namespace.
- It receives signals sent to container PID 1, such as stop signals forwarded by the runtime when Docker stops the container.
- It is responsible for reaping orphaned child processes reparented to it within the namespace.
- When PID 1 exits, the kernel terminates any remaining processes in that PID namespace.

If the application runs directly via `exec` as PID 1, it must handle signals and reap child processes properly. If an entrypoint launches the application as a child without `exec`, the shell remains PID 1 and may fail to forward signals as expected.

Example of a clean entrypoint:

```sh
#!/bin/sh
set -eu
exec java -jar /app/app.jar
```

`exec` replaces the shell with Java so Java receives signals directly. If an application spawns multiple child processes, consider a lightweight init like `tini` or an appropriate init mechanism; do not assume every single-process application requires a full process supervisor.

### 8. Observing Processes When the Image Lacks `ps`

Minimal images often omit shells, `ps`, `top`, `grep`, and package managers. That does not prevent inspecting processes from the host:

```bash
docker top orders-api
```

On a Linux host, read process details from `/proc`:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
test "$PID" -gt 0 || exit 1

cat "/proc/$PID/status"
tr '\0' ' ' < "/proc/$PID/cmdline"
cat "/proc/$PID/cgroup"
```

`/proc/<pid>/cmdline` separates arguments with NUL bytes; `tr` converts them into a readable single line here. Command lines can contain sensitive values, so do not paste raw output into shared logs without reviewing it first.

To inspect child processes, fetch the container's host PIDs from `docker top`, then inspect `/proc/<pid>/status` or `/proc/<pid>/stat` for each PID. On the host, `/proc` access may be restricted by UID, `hidepid`, ptrace checks, LSM policies, or runtime security settings.

### 9. Comparing UID and USER Between Host and Container

The `USER` column in `docker top` is resolved by the host's `ps` utility. The `USER` column in `ps` inside the container is resolved against `/etc/passwd` inside the container filesystem. Consequently, the same numeric UID can display different names:

```text
Host ps:       USER=231072
Container ps:  USER=app
```

This occurs when user namespace remapping is active or the host lacks an account matching that numeric UID. When comparing permissions, numeric UIDs and GIDs are more reliable than displayed usernames.

Check identity inside the container:

```bash
docker exec orders-api id
docker exec orders-api sh -c 'grep -E "^(Uid|Gid|NSpid):" /proc/1/status'
```

Check the process from the host:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
grep -E '^(Uid|Gid|NSpid):' "/proc/$PID/status"
```

When user namespace remapping is enabled, container UIDs map to subordinate UIDs on the host. Never conclude a process runs as host root just because in-container `ps` prints `root` or UID `0`.

### 10. Process States: Running, Sleeping, Stopped, and Zombie

`ps` reports process states in the `STAT` column. Common Linux state codes:

| Code | General Meaning |
|---|---|
| `R` | Running or runnable on CPU |
| `S` | Interruptible sleep, typically waiting for an event or I/O |
| `D` | Uninterruptible sleep, typically waiting on storage I/O or kernel calls |
| `T` | Stopped or paused by job control or a debugger |
| `Z` | Zombie: process terminated, awaiting parent to reap its exit entry |
| `I` | Idle kernel thread on some kernels |

Check state with:

```bash
docker top orders-api -eo pid,ppid,stat,comm,args
docker exec orders-api ps -eo pid,ppid,stat,comm,args
```

A process stuck in `D` state for a long time can indicate stalled storage, network filesystems, or kernel I/O. A `Z` process is no longer executing; it is waiting for its parent to call `wait()` to collect its exit status. Accumulating zombies suggests the application or init process is not reaping children properly.

Do not diagnose an incident from a single `STAT` snapshot. Observe state over time alongside application logs, I/O metrics, and PPID relationships.

### 11. Threads and Processes May Display Differently

On Linux, threads are tasks sharing resources within a thread group. `ps` defaults to showing the process leader unless asked to list individual threads. For example, with procps:

```bash
docker exec orders-api ps -eLf
```

Or from the host, depending on implementation:

```bash
docker top orders-api -eLf
```

Not every `docker top` or host `ps` version supports identical flags. Seeing more rows when threads are listed does not mean the application forked independent processes. A single JVM process can spawn dozens of threads; distinguish PID/TID from process count when debugging `pids_limit` or thread exhaustion.

### 12. `/proc` Inside the Container vs. on the Host

`/proc` (procfs) exposes process and kernel information. When procfs is mounted inside the container's PID namespace, process entries reflect only the PIDs visible inside that namespace.

Inside the container:

```bash
docker exec orders-api sh -c 'ls /proc | head'
docker exec orders-api cat /proc/1/status
docker exec orders-api cat /proc/1/cgroup
```

On the host:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
cat "/proc/$PID/status"
cat "/proc/$PID/cgroup"
```

The container sees `/proc/1` as its main process, while the host sees that same process under a higher PID. `NSpid`, `NStgid`, and `NSpgid` (where provided by the kernel) clarify namespace mappings.

Never mount the host's `/proc` into a container just for debugging; doing so leaks host processes and sensitive host metadata. Use `docker top`, `docker inspect`, host `/proc` with proper privileges, or controlled debug tooling.

### 13. Correlating a Specific Process Across Both Views

Suppose `docker top` shows Java running with host PID `2521`. Read process details from the host:

```bash
grep -E '^(Name|Pid|PPid|NSpid|Uid|Gid):' /proc/2521/status
```

Illustrative output:

```text
Name:   java
Pid:    2521
PPid:   2517
Uid:    10001 10001 10001 10001
Gid:    10001 10001 10001 10001
NSpid:  2521 7
```

Inside the container, that process has PID `7`:

```bash
docker exec orders-api ps -p 7 -o pid,ppid,user,stat,comm,args
```

Output shows PID `7`, PPID `1`, and username `app`. On the host, that same process is PID `2521`, PPID `2517`, and user may display as numeric UID. It is the exact same process viewed from two namespaces.

If a process exits between commands, its PID may be reused by the OS. When precision is required during race investigations, check the process start time in `/proc/<pid>/stat` or use tracing tools with proper process identifiers rather than matching on PID alone.

### 14. Why `docker top` and `ps` May Show Different Lists

Several causes explain differences:

- **Different PID namespaces:** one lists host PIDs, the other lists container PIDs.
- **Timing differences:** processes may spawn or exit between commands.
- **Different `ps` flags:** one lists threads, child processes, or formats users differently.
- **Observation permissions:** host or container restrictions limit access to `/proc` or process metadata.
- **PID namespace sharing:** the container uses `--pid=host` or `--pid=container:<id>`, so its view is no longer an isolated namespace.
- **Tool implementation differences:** procps, BusyBox, and host `ps` differ in supported flags and output formatting.
- **Container state change:** the container restarted or was recreated mid-investigation, changing PIDs and the process tree.

Comparison workflow:

1. Record the container ID and timestamp of both observations.
2. Confirm the container is running and check its PID namespace mode with `docker inspect`.
3. Standardize columns: PID, PPID, state, and command.
4. Use `NSpid` to map host PIDs to container PIDs.
5. Check process start time if PID reuse is suspected.
6. Check whether thread listing or filters differed.

### 15. Namespace Sharing Changes the View

By default, containers receive an isolated PID namespace, though PID namespaces can be shared via configuration:

```bash
# Share the host PID namespace
docker run --pid=host image:tag

# Share another container's PID namespace
docker run --pid=container:target-container image:tag
```

With `--pid=host`, processes inside the container can see host processes via `/proc` and `ps`, subject to access permissions. With `--pid=container:target-container`, both containers share the same PID namespace and can see each other's processes according to namespace and kernel permission rules.

Check the mode:

```bash
docker inspect --format 'PidMode={{.HostConfig.PidMode}}' orders-api
```

An empty value usually indicates the default isolated PID namespace, though you should verify against runtime and platform configuration. Host PID mode weakens isolation; use it only when a workload specifically requires it, such as host monitoring agents.

### 16. Visibility Limits from Permissions and Security Policies

Not every process can read full details of every other process. Controls that restrict visibility include:

- UID/GID and DAC permissions.
- User namespace mapping.
- The `hidepid` mount option on procfs.
- `ptrace` access checks and Yama policy.
- AppArmor/SELinux policies.
- Capabilities such as `CAP_SYS_PTRACE` where permitted.
- Docker daemon/API access permissions.

Never grant `CAP_SYS_PTRACE` or `--privileged` merely to make `ps` display extra details. Determine first which process needs observation—from the host or from inside the container—and use least-privilege tools. Access to a rootful Docker daemon already grants broad privileges; protecting the Docker socket is essential to protecting the host.

### 17. Using `docker inspect` to Find the Init Process and PID Mode

Inspect provides the container's state and init host PID:

```bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} InitHostPID={{.State.Pid}} PidMode={{.HostConfig.PidMode}}' \
  orders-api
```

`State.Pid` is the host PID of the init process while the container is running. `HostConfig.PidMode` shows whether the container shares a PID namespace. Use these values as the starting point for correlating with `docker top` and `/proc`.

Do not confuse `State.Pid` with the container PID. In an isolated PID namespace, the init process is PID `1` inside the container while holding a larger PID on the host. If sharing a PID namespace, PID semantics differ.

### 18. Additional Tools for Deep Investigation

When `docker top` and `ps` are insufficient, appropriate host tools include:

| Tool | Purpose |
|---|---|
| `pstree` | Visualize the process tree and parent-child hierarchy |
| `pidstat` | Monitor CPU, page faults, and I/O per process |
| `top`/`htop` | Interactive process and resource monitoring |
| `strace` | Trace process system calls when permitted |
| `nsenter` | Enter a process's namespaces to inspect its view |
| `procfs` | Read `status`, `cmdline`, `cgroup`, and process metadata |

Example using `nsenter` on a Linux host to enter a container's PID namespace:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' orders-api)
sudo nsenter --target "$PID" --pid --mount -- ps -ef
```

Depending on mount namespaces and procfs mounts, seeing the container's exact PID namespace in `ps` requires entering the matching mount namespace so `/proc` reflects that PID namespace. This example illustrates the technique; on production hosts, verify `nsenter` flags and permissions before executing.

Do not attach `strace`, `gdb`, or debuggers to production processes without evaluating performance impact, permissions, and sensitive data exposure. Tracing can stall processes and expose arguments, payloads, and memory contents.

### 19. Practice Lab: Comparing `docker top` and In-Container `ps`

Run a container with a shell and procps/BusyBox `ps` to observe:

```bash
docker run -d --name process-lab \
  alpine:3.20 \
  sh -c 'sleep 600 & wait'
```

Alpine images include BusyBox `ps` by default; output syntax differs from procps. View processes from the host:

```bash
docker top process-lab
```

View processes from inside the container:

```bash
docker exec process-lab ps
```

Get the host init PID and namespace mapping:

```bash
PID=$(docker inspect --format '{{.State.Pid}}' process-lab)
grep -E '^(Name|Pid|PPid|NSpid):' "/proc/$PID/status"
```

Observe that the init process has PID `1` inside the container but a different PID on the host. The `sleep` process also has two corresponding PIDs across the two namespaces.

Clean up the lab:

```bash
docker rm -f process-lab
```

If pulling new images is restricted in your environment, use an approved local lab image. Never run lab exercises on production hosts.

### 20. Common Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| PIDs in `docker top` differ from `docker exec ps` | Host PID namespace vs. container PID namespace views | Map with `NSpid` and namespace PID mapping |
| `docker exec ... ps` reports `ps: not found` | Minimal image omits procps/BusyBox `ps` | Use `docker top` or host tools; do not add debug packages casually to prod |
| `docker top` fails on an exited container | No live processes remain to list | Use `inspect`, `logs`, `events`, and saved telemetry |
| Usernames differ between lists | Host and container use different `/etc/passwd` files or UID remapping | Compare numeric UIDs/GIDs and mappings |
| PPIDs do not match | PPIDs belong to different namespaces or processes changed between reads | Sample at same time; check `NSpid` and process start times |
| Host processes invisible from inside container | Isolated PID namespace is default isolation behavior | Check `PidMode`; do not enable host PID just for debugging |
| More rows than expected | One command displays threads while the other shows process leaders | Standardize `ps` flags and distinguish PID vs. TID |
| `Z` processes accumulate | Parent is not reaping child exit statuses | Inspect init/supervisor and `wait()` handling |
| Persistent `D` state | Waiting on storage, network filesystem, or kernel I/O | Check storage, network mounts, kernel, and I/O metrics |
| Cannot read `/proc/<pid>` on host | Missing permissions, `hidepid`, ptrace/LSM policy, or exited process | Verify permissions and PID; never grant `--privileged` by default |

### 21. Process Observation Checklist

- [ ] Identified the exact container name/ID and confirmed it is running.
- [ ] Used `docker top` to list processes from the host view.
- [ ] Used `docker exec ... ps` if tools exist in the image and container view is needed.
- [ ] Standardized columns: PID, PPID, STAT, USER, COMM, and ARGS.
- [ ] Recorded timestamps and container IDs to avoid comparing separate runs.
- [ ] Used `docker inspect` to retrieve `State.Pid` and `HostConfig.PidMode`.
- [ ] Used `/proc/<host-pid>/status` and `NSpid` to correlate PID namespaces.
- [ ] Compared numeric UIDs/GIDs instead of relying solely on usernames.
- [ ] Checked PID 1, child processes, zombies, and persistent `D` states.
- [ ] Distinguished process leaders from threads when row counts differed.
- [ ] Avoided enabling host PID namespace or `CAP_SYS_PTRACE` for routine debugging.
- [ ] Avoided saving command lines containing potential secrets into shared logs.
- [ ] Reserved deep tracing/debugging tools for staging or approved workflows.

`docker top` lets you observe a container's processes from the host without depending on debug tools inside the image. `ps` run inside the container presents the container's PID namespace view, where the init process is normally PID `1`. Both lists can show different PIDs, PPIDs, and usernames while describing the exact same processes. By correlating container IDs, timestamps, `State.Pid`, `NSpid`, numeric UIDs/GIDs, and process states, operators can reconstruct the true process tree, understand PID namespaces, and diagnose process issues without weakening security boundaries.
