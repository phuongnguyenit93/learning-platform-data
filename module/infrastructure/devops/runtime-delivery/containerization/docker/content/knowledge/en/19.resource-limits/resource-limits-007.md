# Open File Limits, Shared Memory Size, and Application Requirements

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **file descriptor (FD)** is and why sockets, pipes, and other kernel objects consume FDs even when an application opens few regular data files.
- Distinguish **soft** and **hard** limits in Linux `RLIMIT_NOFILE`, and understand the relationship between per-process limits and host-level limits.
- Set and verify `docker run --ulimit nofile=SOFT:HARD` using `ulimit`, `/proc/<pid>/limits`, and `docker inspect`.
- Explain the role of `/dev/shm`, its common **64 MiB** default for Linux Docker containers with private IPC, and how to resize it with `--shm-size`.
- Distinguish `--shm-size` for the `/dev/shm` tmpfs from `--memory`, heap memory, file cache, and other IPC mechanisms.
- Choose settings tailored to web servers, databases, headless browsers, multi-process apps, and machine learning pipelines.
- Configure the corresponding limits in Docker Compose, monitor symptoms, and plan controlled service recreation.
- Safely trigger `EMFILE` and `ENOSPC` in a **small lab environment**, read the evidence, and adjust the right limit instead of blindly raising every resource.

## 1. Why Can a Running Container Still Run Out of Resources?

An image builds cleanly, the container reports `Up`, CPU sits idle, and RAM is far from exhausted—yet the application fails with:

~~~text
OSError: [Errno 24] Too many open files

Error: ENOSPC: no space left on device

Browser process exited unexpectedly
~~~

These messages **do not share a single cause**. They point to distinct resource limits:

- `Too many open files` with errno `EMFILE`: the process hit its allowed **file descriptor** limit.
- `No space left on device` when writing to `/dev/shm`: the shared-memory tmpfs ran out of **space or inodes** even while the host disk still has free space.
- Unexpected crashes in a headless browser or data-processing worker: could stem from insufficient `/dev/shm`, memory OOM, permissions, sandbox settings, or application bugs; gather **evidence** before attributing blame.

The goal is not "set every limit sky-high," but to **identify the exact resource the application needs, measure usage, and grant a sensible budget**.

~~~mermaid
flowchart TD
    A["Running container"] --> B["Processes & sockets"]
    A --> C["IPC filesystem"]
    A --> D["Memory/cgroups"]
    B --> E["RLIMIT_NOFILE<br/>soft / hard<br/>--ulimit nofile"]
    C --> F["/dev/shm tmpfs<br/>--shm-size"]
    D --> G["RAM + shared pages<br/>--memory"]
    E --> H["EMFILE when exceeding FD soft limit"]
    F --> I["ENOSPC when /dev/shm fills up"]
    G --> J["OOM / memory pressure"]
~~~

**Note:** Although all three branches interact with overall host utilization, they are **three distinct control mechanisms**. Raising `--memory` does not automatically expand `/dev/shm`; raising `--shm-size` does not raise `RLIMIT_NOFILE`.

## 2. File Descriptors Are Not Just Files

On Linux, processes interact with many kernel resources through **file descriptors**, typically small integers referencing kernel objects.

Examples of FD usage:

| Resource | Application Scenario |
| --- | --- |
| Files on a filesystem | Reading configs, logs, media, static assets, package caches. |
| TCP sockets | HTTP/WebSocket clients, database connections, upstream services. |
| UDP sockets | DNS clients/servers, streaming, telemetry. |
| Pipes and FIFOs | Inter-process pipelines, worker/subprocess stdio. |
| Unix domain sockets | Local IPC connections, agents, local databases. |
| `epoll`/`eventfd`/`timerfd`/`inotify` | Event loops, file watchers, and asynchronous I/O frameworks. |
| Other FD-backed handles | Descriptors opened by runtimes/libraries to coordinate I/O. |

An HTTP server handling **2,000 concurrent connections** can need thousands of FDs even if it opens only a handful of log files. Multiple workers/subprocesses increase total application FDs, yet `nofile` limits are enforced **per process**, not as a single pooled number across the entire container.

### Rough Capacity Estimation Example

A single proxy process might hold:

- 600 client connections.
- 1,200 open upstream connections.
- 200 FDs for logs, pipes, watchers, and overhead.

The baseline sum is **2,000 FDs**. With 25% headroom, the target is at least roughly **2,500 FDs**; a soft limit like **4,096** could serve as a starting point for testing. This is an **illustrative example**, not a universal recommendation.

When building a real capacity plan, consider:

1. How many connections/sockets can each request hold?
2. Do upstream connection pools keep idle connections open?
3. Does each worker hold private FDs or share them?
4. Does the runtime open watchers, `epoll`/`eventfd`, log files, and process pipes?
5. What are peak concurrency, bursts, and required headroom?

## 3. `RLIMIT_NOFILE`: Soft and Hard Limits

Linux defines `RLIMIT_NOFILE` within per-process **resource limits (rlimits)**. In practice:

- **Soft limit:** the active ceiling enforced when the process tries to allocate a new FD. Reaching it causes syscalls like `open()`, `socket()`, or `pipe()` to fail.
- **Hard limit:** the ceiling an unprivileged process generally cannot exceed when raising its soft limit. Raising the hard limit is restricted by privileges and kernel/host limits.
- **Inheritance:** child processes generally inherit resource limits from their parent unless the runtime or program changes them.

Example:

~~~text
Max open files   Soft Limit: 4096   Hard Limit: 8192
~~~

A process with a soft limit of 4096 **cannot automatically open 8192 descriptors**. A process with sufficient permissions can raise its own soft limit up to the hard limit, depending on the runtime and actual privileges.

### Soft Limit Is Not Current Open File Count

`ulimit -n` reports a **limit**, not how many FDs are currently open.

With a limit of 4096, a process might currently hold 30, 500, or 4090 FDs open. To check actual usage, inspect `/proc/<pid>/fd` or an appropriate monitoring tool for the **exact PID**.

Additionally, FDs 0, 1, and 2 are normally bound to stdin, stdout, and stderr. Thus, with a soft limit of 64, a program cannot open **64 brand-new files**: it already holds several FDs open before starting its loop.

## 4. `EMFILE`, `ENFILE`, and Other Resource Limits

Not every error mentioning "open files" has the same scope:

| Code or Symptom | Typical Meaning | Primary Investigation Path |
| --- | --- | --- |
| `EMFILE` (errno 24) | A process hit its own FD limit. | `RLIMIT_NOFILE`, open FDs in that process, FD leaks, connection pools. |
| `ENFILE` | The system hit the host-wide open file table limit. | Host load and limits, total processes across host, kernel file table. |
| `ENOSPC` on `/dev/shm` | Tmpfs ran out of space or inodes. | `df -h /dev/shm`, `df -i /dev/shm`, `--shm-size`. |
| `ENOMEM` / OOM kill | Memory allocation failed; may involve cgroup/host. | `--memory`, `docker stats`, logs/OOM events, shared memory usage. |
| `inotify` errors or `Too many open files` from watchers | May be FD limit or dedicated `inotify` limits. | Check both FD counts and `inotify` settings, watcher workload. |

Linux also has parameters like `fs.nr_open` (ceiling for a single process FD limit on Linux) and `fs.file-max` (system-wide), alongside limits enforced by systemd, user namespaces, or the daemon. **Do not modify host sysctls** as a knee-jerk reaction when one container logs `EMFILE`.

**Diagnostic rule:** When an error occurs, gather **the exact errno/message**, **the failing PID**, and **both limit and current usage** before choosing a fix.

## 5. Setting `nofile` With `docker run --ulimit`

Standard syntax:

~~~text
docker run --ulimit nofile=SOFT:HARD IMAGE
~~~

Example:

~~~bash
docker run --rm \
  --ulimit nofile=4096:8192 \
  alpine:3.21 \
  sh -c 'echo "soft=$(ulimit -Sn) hard=$(ulimit -Hn)"'
~~~

Expected output on a Docker Engine able to apply this configuration:

~~~text
soft=4096 hard=8192
~~~

### Reading the Option

| Part | Meaning |
| --- | --- |
| `nofile` | Resource limit on the number of FDs a process may open. |
| `4096` | Soft limit enforced when the process opens new descriptors. |
| `8192` | Hard limit bounding how high the soft limit can be raised. |
| `--ulimit nofile=4096:8192` | Instructs Docker to start the container/process with those limits. |

Docker accepts a single value for some ulimits; for auditability, explicitly specify **both `soft:hard`** for `nofile` when both must be clear.

### What `--ulimit` Does Not Do

- Does not close descriptors the application is already holding open.
- Does not fix an FD leak.
- Does not add RAM or expand `/dev/shm`.
- Does not guarantee the host has infinite descriptors or file-table capacity.
- Does not alter an **already-created** container's configuration.

To change `--ulimit` at the Docker container config level, you generally must **recreate the container** with the new arguments. Do not expect `docker restart` to pick up new `--ulimit` settings.

## 6. Verifying the Effective FD Limit

### 6.1. Checking From a Process Inside the Container

~~~bash
docker run --rm \
  --ulimit nofile=128:256 \
  alpine:3.21 \
  sh -c 'ulimit -Sn; ulimit -Hn; cat /proc/self/limits'
~~~

In `/proc/self/limits`, look for the line:

~~~text
Max open files            128                  256                  files
~~~

Column spacing and formatting vary across kernels/versions; do not hardcode exact whitespace when parsing logs.

### 6.2. Checking the Container's Main Process

If the container is already running:

~~~bash
docker exec TEN_CONTAINER sh -c \
  'cat /proc/1/limits'
~~~

`/proc/1/limits` describes **PID 1 inside the container's PID namespace**. If the image uses an init/supervisor and the app runs under another PID, inspect **the actual application PID**; `ulimit` run inside a freshly `docker exec`ed shell reflects that shell's limit and does not prove an already-running worker inherited the same limit.

### 6.3. Checking Configuration Recorded by Docker Engine

~~~bash
docker container inspect \
  --format '{{json .HostConfig.Ulimits}}' \
  TEN_CONTAINER
~~~

Illustrative output:

~~~json
[{"Name":"nofile","Soft":128,"Hard":256}]
~~~

**Distinguish:**

- `HostConfig.Ulimits`: limit configuration specified at container creation.
- `/proc/<pid>/limits`: limits that a specific process **currently has**.
- `/proc/<pid>/fd`: descriptors that process **currently has open**.

These three sources complement one another; none replaces the others.

## 7. Counting Open FDs Instead of Looking Only at Limits

Inside a container with `/proc` and the required tools:

~~~bash
# Sample inspection of PID 1; do not assume it is always the app process.
docker exec TEN_CONTAINER sh -c \
  'ls -1 /proc/1/fd | wc -l'
~~~

This gives an approximate count of FDs held open by PID 1 at the instant of sampling. Slight drift is normal as descriptors open/close rapidly, subject to permissions/namespaces. With multiple workers, inspect the real worker PIDs.

Where `lsof` is available:

~~~bash
# Run only when lsof is installed and authorized to inspect the target PID.
lsof -p PID
~~~

Do not assume minimal images like Alpine/`scratch` include `lsof`, `ss`, or `ps`. Use authorized debug tools or host/sidecar inspection per security policy.

### FD Mental Flowchart

~~~mermaid
flowchart LR
    A["Soft limit<br/>4096 FDs/process"] --> B["Open FD usage<br/>e.g. 3200"]
    B --> C{"Sufficient headroom?"}
    C -->|"Yes"| D["Monitor peaks and bursts"]
    C -->|"No"| E["Fix leaks/pools/concurrency<br/>or raise limit with testing"]
    E --> F["Re-check latency, RAM,<br/>host capacity, and errors"]
~~~

A high limit paired with steadily climbing usage is a clear signal to hunt for a **descriptor leak**, not a tuning success.

## 8. What Is `/dev/shm`?

On Linux, `/dev/shm` is typically a **tmpfs** (memory-backed filesystem) serving **POSIX shared memory** and applications using file-backed shared memory. Multiple processes can map the same memory region to exchange data faster than some other IPC channels, depending on the app.

Examples of components that can use shared memory:

- Headless Chromium/Chrome running multiple renderer processes.
- PostgreSQL or databases configured to use dynamic shared memory.
- Analytics/ML libraries running multi-process workers sharing tensors/arrays.
- Certain IPC, multimedia, or parallel-processing programs.

Docker typically mounts `/dev/shm` with a default size of **64 MiB** for Linux containers with a private IPC namespace. This is a common Docker default, not a guaranteed size across every environment, network, or IPC mode.

### `/dev/shm` vs. Filesystem Data Volumes

| Object | Purpose | Lifecycle |
| --- | --- | --- |
| `/dev/shm` tmpfs | Shared memory / file-backed IPC per Linux mechanisms. | Usually tied to container/IPC namespace lifecycle, not persistent storage. |
| Named volume `app-data` | Data managed by a Docker volume driver. | Can persist across container recreation. |
| Writable layer | Container-specific filesystem modifications. | Usually discarded when the container is removed. |
| `/tmp` | Temporary files directory; filesystem type depends on image/mounts. | Not `/dev/shm` by default. |

**Do not assume `/tmp` is definitely in RAM** or that `--shm-size` enlarges the entire writable layer. They are separate scopes.

## 9. `--shm-size`: Increasing `/dev/shm` Tmpfs Capacity

Syntax:

~~~text
docker run --shm-size=SIZE IMAGE
~~~

Example:

~~~bash
docker run --rm \
  --shm-size=256m \
  alpine:3.21 \
  df -h /dev/shm
~~~

Output typically shows capacity around `256M`.

Values like `64m`, `256m`, or `1g` follow Docker CLI size syntax; specify explicit units and verify actual mounted size.

### Inspecting via Metadata

~~~bash
docker run -d --name shm007-inspect \
  --shm-size=256m \
  alpine:3.21 sleep 3600

docker container inspect \
  --format 'ShmSizeBytes={{.HostConfig.ShmSize}}' \
  shm007-inspect

docker exec shm007-inspect df -h /dev/shm
docker stop shm007-inspect
docker rm shm007-inspect
~~~

`HostConfig.ShmSize` is reported in **bytes**. For 256 MiB, the expected value is **268435456**, though always read actual output rather than assuming every version/driver formats identically.

### `--shm-size` Does Not Pre-Allocate That RAM

Tmpfs size is a **filesystem space ceiling**, not an immediate reservation of that entire RAM at container startup. As the application writes data to `/dev/shm`, actively used pages count toward container/cgroup memory consumption and interact with swap/memory pressure per kernel rules.

If you set `--shm-size=1g` alongside `--memory=512m`, you are **not guaranteed** to write a full 1 GiB into `/dev/shm` without the container failing: the cgroup memory limit can be reached first.

## 10. `--memory` and `--shm-size` Do Not Replace One Another

Example:

~~~bash
docker run --rm \
  --memory=512m \
  --shm-size=128m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; cat /proc/self/limits'
~~~

**Interpretation:**

- `--memory=512m` applies container memory limits via cgroups where supported.
- `--shm-size=128m` caps the `/dev/shm` tmpfs capacity under the applicable IPC mode.
- `--ulimit nofile=...` is a per-process resource limit independent of both flags above.

| Question | Limit to Check |
| --- | --- |
| Process opening too many TCP sockets/files? | `RLIMIT_NOFILE`, FD usage, host file table. |
| Writes to `/dev/shm` hitting filesystem limit? | `--shm-size`, tmpfs capacity/inodes. |
| Container RAM usage exceeding budget? | `--memory`, cgroup stats, app memory profile. |
| Container spawning too many processes/threads? | `--pids-limit` and related constraints. |
| Container CPU-starved / high latency under load? | `--cpus`, CPU quotas/shares, host load. |

On Docker Desktop, you also have the **Linux VM's memory limit** and host OS RAM pressure. A container cannot "pull extra RAM out of thin air" just because `--shm-size` was raised.

## 11. Shared Memory Is Not Only `/dev/shm`

Linux supports multiple shared-memory mechanisms:

- **POSIX shared memory**, commonly tied to objects created via `shm_open()` and the `/dev/shm` filesystem.
- **System V shared memory** via `shmget()/shmat()` APIs with separate kernel IPC limits.
- **`mmap(MAP_SHARED)`** backed by regular files or memory regions.
- **`memfd_create()`**, allowing processes to coordinate via anonymous memory file descriptors under distinct rules.

Therefore, it is false to claim **every application's shared memory is strictly bounded by `--shm-size`**. Depending on the API a library uses, limits may involve kernel IPC parameters, cgroups, backing file size, or host memory.

What to do when an app reports shared memory errors:

1. Identify **which API or directory** the app actually uses.
2. Check whether files/objects appear inside `/dev/shm`.
3. Inspect `df -h` and `df -i` on the exact mount.
4. Read logs, OOM events, and cgroup limits.
5. Check the app's documentation for shm/IPC settings before choosing how to resize.

## 12. Applications Prone to Hitting `nofile` and `/dev/shm`

### 12.1. Web Servers, Reverse Proxies, and API Gateways

A reverse proxy can simultaneously hold client sockets, upstream sockets, log FDs, pipes, and event-loop FDs. Under heavy load, `EMFILE` can cause rejected requests or failures to open new connections.

Remediation should **combine** `nofile` configuration with:

- Concurrency and connection-pool caps.
- Sensible timeouts and keepalive settings.
- Worker counts, queues, and backpressure.
- Monitoring for FD leaks and connection lifecycles.

Never raise the FD limit while ignoring a connection leak or a hung upstream.

### 12.2. PostgreSQL and Relational Databases

Databases can use many FDs for client connections, data/WAL files, and background workers. Certain dynamic shared-memory modes also require adequate IPC space.

However, **do not blame every PostgreSQL failure on the 64 MiB `/dev/shm` default**. `shared_buffers`, `dynamic_shared_memory_type`, connection counts, FD usage, and memory budgets all have distinct mechanisms. Consult the exact database version's documentation and measure the workload before tuning.

### 12.3. Headless Chromium/Puppeteer/Playwright Browsers

Multi-process browsers can use shared memory for IPC, rendering, and data exchange between processes. When `/dev/shm` is too small, browsers can crash or fail in renderer processes.

Recommended steps:

- Read logs and crash traces to identify the cause.
- Measure `df -h /dev/shm` while the browser runs.
- Test increasing `--shm-size` **within bounds** and compare results.
- Check memory limits and concurrent browser/page counts at the same time.

**Do not blindly add `--no-sandbox` or `--privileged` just to "fix Chromium,"** as doing so weakens security without fixing the root cause. Redirecting shared memory to `/tmp` also carries performance and semantic trade-offs; do so only when supported by the app/framework and verified.

### 12.4. Python Multiprocessing, PyTorch DataLoader, and ML Workloads

Workers can use shared memory to pass tensors/arrays between processes. Errors like "worker exited unexpectedly" sometimes relate to insufficient `/dev/shm`, though they can also stem from OOM, corrupt datasets, native extension bugs, or process limits.

Measure:

- Worker count, batch size, prefetch factor, and exchanged payload sizes.
- `/dev/shm` usage over time.
- Container memory and host VM memory.
- FD/process counts and IPC objects.

Reducing worker concurrency or in-flight batch sizes can be more sustainable than endlessly raising shared memory limits.

## 13. Size Limits to Requirements Rather Than Arbitrary Numbers

### 13.1. Sizing Workflow for `nofile`

1. Measure **peak FDs per process** under representative load.
2. Account for per-connection FD overhead, watchers, and child processes.
3. Add headroom for bursts, rolling deploys, and traffic spikes per SLOs.
4. Pick an adequate soft limit and a hard limit aligned with your privilege model.
5. Check host-level capacity and total worker counts.
6. Re-run load tests to check errors, latency, RAM, and connection hold times.

**Reference** examples:

| Workload Type | Potential FD Sources | What to Measure |
| --- | --- | --- |
| Small batch job processing files | Input/output files, logs, pipes. | Peak FDs and subprocess count. |
| API with many upstreams | Client sockets, DB connections, HTTP clients. | Peak concurrent sockets, connection pools. |
| Nginx/reverse proxy | Client/upstream sockets + log/event FDs. | Workers, connections/worker, and bursts. |
| Dev server/IDE watcher | Many file watchers, event FDs, sockets. | `inotify` limits, watched files/directories. |

**There is no single `nofile` number right for every Docker app.** For example, `65535` may be fitting or excessive; setting it huge does not make a process run faster.

### 13.2. Sizing Workflow for `/dev/shm`

1. Identify which apps use POSIX SHM or `/dev/shm`.
2. Measure used/available space and inodes while running a real workload.
3. Find the peak with multiple concurrent browsers/workers/jobs running.
4. Estimate headroom as workload scales.
5. Ensure `--memory` and host VM have enough budget for shared data, heaps, page cache, and other overhead.
6. Test overload, cleanup, and post-crash recovery.

For example, if multiple workers each allocate **separate** 24 MiB regions, total usage scales with worker count. Conversely, if multiple workers map **the exact same shared region**, do not double-count it just because multiple processes attach to it. Measure **actual data objects**, rather than guessing usage from process count alone.

## 14. Lab A — Triggering `Too many open files` Safely

This section builds a small Python image simulating a process opening descriptors to `/dev/null`. It **needs no server, database, or Internet access once the base image is pulled**.

**Prerequisites:** Docker Engine running Linux containers in a lab environment; permission to pull `python:3.12-alpine`; never run on a production daemon or user-facing host.

### Step 1 — Create the Build Context

~~~text
resource007-lab/
├── Dockerfile
├── fd_probe.py
└── .dockerignore
~~~

`Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY fd_probe.py ./fd_probe.py
USER 10001:10001
CMD ["python", "-u", "fd_probe.py"]
~~~

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

### Step 2 — Create `fd_probe.py`

~~~python
import errno
import os
import resource

TARGET_NEW_FDS = 80

soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
print(f"RLIMIT_NOFILE soft={soft} hard={hard}", flush=True)

opened = []
try:
    for _ in range(TARGET_NEW_FDS):
        opened.append(os.open("/dev/null", os.O_RDONLY))
    print(f"SUCCESS: opened {len(opened)} additional FDs", flush=True)
except OSError as exc:
    if exc.errno != errno.EMFILE:
        raise
    print(
        f"EMFILE: opened {len(opened)} additional FDs; "
        f"cannot reach target={TARGET_NEW_FDS}",
        flush=True,
    )
finally:
    for fd in opened:
        os.close(fd)
    print("All probe FDs closed", flush=True)
~~~

**Why is this lab safer than "opening infinitely"?** The script stops at **80 new FDs** at most, opens a harmless device file solely to test the limit, allocates no large data, and closes all FDs in `finally`.

### Step 3 — Build the Image

Inside `resource007-lab`:

~~~bash
docker context show
docker build -t resource007-fd:1.0 .
~~~

Run on your lab Docker Engine. Building may pull the base image if not yet cached locally.

### Step 4 — Soft Limit 64, Hard Limit 64

~~~bash
docker run --rm \
  --ulimit nofile=64:64 \
  resource007-fd:1.0
~~~

Expected output similar to:

~~~text
RLIMIT_NOFILE soft=64 hard=64
EMFILE: opened 61 additional FDs; cannot reach target=80
All probe FDs closed
~~~

**The count 61 is illustrative**; FDs already held open by the Python runtime and OS can vary. What matters is observing the program fail **before opening 80 new FDs** with errno `EMFILE`.

### Step 5 — Raise the Limit Appropriately and Re-Run

~~~bash
docker run --rm \
  --ulimit nofile=256:256 \
  resource007-fd:1.0
~~~

Expected output:

~~~text
RLIMIT_NOFILE soft=256 hard=256
SUCCESS: opened 80 additional FDs
All probe FDs closed
~~~

Here we changed only the **resource limit**, keeping app code and image untouched. This demonstrates how `RLIMIT_NOFILE` governs how many descriptors an application can open.

**Do not misinterpret:** If a production app leaks FDs, raising the limit from 64 to 256 merely buys time before hitting the ceiling again. In production, fix the leak and bound concurrency.

## 15. Lab B — Observing Soft, Hard, and Docker Inspect

This lab keeps a container alive briefly to inspect **config** and **process limits**:

### Step 1 — Verify the Name Is Unused

~~~bash
docker ps -a --filter name=resource007-inspect
~~~

If a container with that name exists and wasn't created by you, pick a different name across all steps. Do not delete someone else's resources.

### Step 2 — Create the Inspection Container

~~~bash
docker run -d --name resource007-inspect \
  --ulimit nofile=128:256 \
  --shm-size=32m \
  --memory=256m \
  alpine:3.21 sleep 3600
~~~

Two limits and a memory cap are intentionally set to distinct values so you can tell them apart.

### Step 3 — Inspect Three Metadata Groups

~~~bash
docker container inspect \
  --format 'Ulimits={{json .HostConfig.Ulimits}}' \
  resource007-inspect

docker container inspect \
  --format 'ShmSizeBytes={{.HostConfig.ShmSize}}' \
  resource007-inspect

docker container inspect \
  --format 'MemoryBytes={{.HostConfig.Memory}}' \
  resource007-inspect
~~~

### Step 4 — Inspect From Inside the Container

~~~bash
docker exec resource007-inspect sh -c \
  'echo "soft=$(ulimit -Sn) hard=$(ulimit -Hn)"; cat /proc/1/limits; df -h /dev/shm'
~~~

Expected observations:

- Soft 128, hard 256 for open files.
- `/dev/shm` tmpfs sized around 32 MiB.
- Memory cap recorded in Docker inspect around 256 MiB.

Not every distribution/base image includes `free`, `lsof`, or `prlimit`; this exercise uses only tools built into Alpine.

### Step 5 — Clean Up the Inspection Container

~~~bash
docker stop resource007-inspect
docker rm resource007-inspect
~~~

Do not use `docker container rm -f` without confirming it is your lab container, and do not clean up unrelated containers.

## 16. Lab C — Triggering `No space left on device` in `/dev/shm`

This experiment **does not write to the host disk** as a persistent volume. It writes a test file into the container's tmpfs, which disappears when the container exits.

### Step 1 — Small `/dev/shm` Limit: 8 MiB

~~~bash
docker run --rm --shm-size=8m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; if dd if=/dev/zero of=/dev/shm/probe bs=1M count=12; then echo "UNEXPECTED: wrote 12 MiB into an 8 MiB tmpfs"; else echo "EXPECTED: /dev/shm reached its limit"; fi; df -h /dev/shm; rm -f /dev/shm/probe'
~~~

Because the test tries to write **12 MiB into an 8 MiB tmpfs**, `dd` typically fails with:

~~~text
dd: error writing '/dev/shm/probe': No space left on device
EXPECTED: /dev/shm reached its limit
~~~

Exact `dd` wording may vary between BusyBox and coreutils; the goal is observing **failure due to tmpfs space**, not matching an exact error string.

### Step 2 — Keep the Workload, Increase `/dev/shm` to 32 MiB

~~~bash
docker run --rm --shm-size=32m \
  alpine:3.21 \
  sh -c 'df -h /dev/shm; dd if=/dev/zero of=/dev/shm/probe bs=1M count=12; df -h /dev/shm; rm -f /dev/shm/probe'
~~~

Expected result: the 12 MiB file writes successfully inside the 32 MiB tmpfs, provided the host/VM/cgroup has enough memory.

### Step 3 — Draw Conclusions

| Case | Limit | Result With 12 MiB Test File |
| --- | --- | --- |
| A | `--shm-size=8m` | Typically `ENOSPC` before finishing the write. |
| B | `--shm-size=32m` | Typically writes the full 12 MiB file. |

**Warning:** Do not replace `count=12` with gigabytes on a shared machine. Never use this lab to stress host memory; the point is merely observing **the limit mechanism** within a few MiB.

When a container with private IPC/tmpfs is removed, `/dev/shm/probe` is not a reusable volume. It does not replace backups or persistent storage.

## 17. Compose: `ulimits`, `shm_size`, and `mem_limit`

A Compose file can declare these limits together:

~~~yaml
services:
  fdprobe:
    build:
      context: .
      dockerfile: Dockerfile
    image: resource007-fd:1.0
    ulimits:
      nofile:
        soft: 256
        hard: 512
    shm_size: "32m"
    mem_limit: "256m"
~~~

Save this as `compose.yaml` in the `resource007-lab` directory created in Lab A.

### What Does Each Field Mean?

| Setting | Role |
| --- | --- |
| `ulimits.nofile.soft` | Sets the process FD soft limit. |
| `ulimits.nofile.hard` | Sets the process FD hard limit. |
| `shm_size` | Size of the container's `/dev/shm` tmpfs under an appropriate IPC mode. |
| `mem_limit` | Container memory limit via Docker Engine/cgroup. |

Validate configuration and run the lab:

~~~bash
docker compose -p resource007demo config
docker compose -p resource007demo run --rm fdprobe
~~~

Expected Python output includes:

~~~text
RLIMIT_NOFILE soft=256 hard=512
SUCCESS: opened 80 additional FDs
All probe FDs closed
~~~

In real pipelines, check your Docker Compose/Engine version to verify limit fields are supported and applied. `docker compose config` validates YAML parsing and interpolation, **not runtime enforcement**; use a long-running test container to inspect with `docker inspect` and `/proc/<pid>/limits` when needed.

### Differences Between Compose and Orchestration Configs

Compose has service-level attributes as well as `deploy.resources` attributes. Enforcement varies across environments and versions, especially when moving to Swarm/Kubernetes. Do not assume copying a Compose file to another orchestrator enforces identical resource limits.

### Changing Limits After Container Creation

Editing `ulimits` or `shm_size` and merely running `docker restart` **is not a reliable way to update `HostConfig`** on an existing container. With Compose, apply the updated config and **recreate the service**, for example:

~~~bash
docker compose -p resource007demo up -d --force-recreate
~~~

Then inspect the new actual container. Because `fdprobe` exits immediately after its script finishes, use a test service running `sleep` or a persistent server if you want to inspect with `docker exec` rather than trying to exec into an exited container.

## 18. Docker Desktop, Rootless Mode, and Environment Differences

Actual resource limits depend on Docker Engine, kernel, and daemon startup mode:

- **Docker Desktop:** the Linux daemon runs inside a VM/WSL backend; `--memory` is bounded by VM/host resources. `/dev/shm` capacity does not automatically carve space from `C:\` or the host APFS volume.
- **Native Linux:** cgroups, kernel, and systemd affect how memory, process, and FD limits are applied.
- **Rootless Docker:** daemon/process privileges and cgroup delegation can restrict some resource controls; inspect warnings and runtime state.
- **Remote Docker context:** containers run on the remote host. Limits and logs reflect that daemon; never treat `ulimit -n` in your laptop's shell as proof for a remote process.
- **Orchestrators:** a platform may enforce resource limits differently from the Docker CLI; do not assume identical `nofile`/`shm_size` semantics.

Check the environment before experimenting:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
docker version
~~~

Never run tests triggering `EMFILE`, `ENOSPC`, or memory pressure on a production daemon or an unverified remote context.

## 19. Do Not Use `--ipc=host` as a Default Fix

Some older guides suggest:

~~~bash
# WARNING: weakens IPC isolation; not a default fix.
docker run --ipc=host IMAGE
~~~

This mode makes the container share **the host's IPC namespace** where supported, instead of its own private IPC namespace. It affects how apps access shared memory and IPC objects and **reduces isolation between container and host**.

**Avoid:**

- Using `--ipc=host` simply because you saw a `/dev/shm` error.
- Using `--privileged` or broad host mounts to bypass limit configuration.
- Bind-mounting host shared memory directories casually, especially with sensitive data.

**Prefer:** understanding which API/path the app uses, raising `--shm-size` carefully, reducing worker concurrency, fixing shared-memory object lifecycles, or designing intentional IPC sharing. When multiple containers **genuinely need** to share an IPC namespace, enforce explicit security design and runtime rules; do not equate network sharing with IPC sharing.

## 20. When Raising Limits Can Cause Harm

Raising limits accommodates legitimate demand, yet can shift load onto other parts of the system:

| Configuration Change | Intended Benefit | Risk If Raised Blindly |
| --- | --- | --- |
| `nofile` from 1024 to 65535 | Lets processes hold more FDs. | Masks FD leaks; increases socket/memory/host file-table pressure. |
| `--shm-size` from 64m to 1g | Adds space for shared memory in `/dev/shm`. | Can consume more RAM/swap, causing memory pressure or OOM. |
| `--memory` raised sharply | Widens memory cap. | Contention for RAM with sibling services or the Docker Desktop VM. |
| Worker concurrency increased | Raises throughput while capacity remains. | FDs, shared memory, CPU, and DB connection pools all surge together. |

### Sustainable Improvement Strategy

1. Identify the exhausted resource using **error codes, metrics, and runtime metadata**.
2. Measure application demand at peak load.
3. Fix leaks, cap concurrency, tune connection pools, or clean up unneeded temp/shared objects.
4. Raise **only the right limit** with tested headroom.
5. Load test and monitor impact on the host/VM, not just the container process.

Setting huge limits does not substitute for keeping an application stable under heavy load.

## 21. Layered Diagnostic Toolkit

### Layer 1 — Docker Context, Container, and Logs

~~~bash
docker context show
docker ps -a
docker logs --tail 100 TEN_CONTAINER
docker container inspect \
  --format 'Status={{.State.Status}} OOMKilled={{.State.OOMKilled}}' \
  TEN_CONTAINER
~~~

Replace `TEN_CONTAINER` with the actual container. An `OOMKilled=false` value does not prove the app had zero memory failures; it only reports whether the runtime recorded an OOM kill in that field.

### Layer 2 — Resource Limit Configuration

~~~bash
docker container inspect \
  --format 'Ulimits={{json .HostConfig.Ulimits}}' TEN_CONTAINER

docker container inspect \
  --format 'ShmSize={{.HostConfig.ShmSize}} Memory={{.HostConfig.Memory}}' \
  TEN_CONTAINER
~~~

`Memory=0` in some setups indicates no container-specific memory limit via Docker `HostConfig`, not that the container uses zero RAM or escapes VM/host limits.

### Layer 3 — Process Resource Limits and Open FDs

~~~bash
docker exec TEN_CONTAINER sh -c \
  'cat /proc/1/limits; ls -1 /proc/1/fd | wc -l'
~~~

This example assumes the container has a shell, `ls`, `wc`, and permission to inspect PID 1. For `scratch` images, use an authorized debugging method rather than installing tools into production images.

### Layer 4 — Shared Memory Capacity

~~~bash
docker exec TEN_CONTAINER sh -c \
  'df -h /dev/shm; df -i /dev/shm'
~~~

Check **used/available** space and **inodes** (if the filesystem reports inode stats). `df` shows usage at the moment of inspection, not historical peak usage across the app's lifecycle.

### Layer 5 — Container Memory and Host Capacity

~~~bash
docker stats --no-stream TEN_CONTAINER
docker info
~~~

Combine container stats with cgroup/host/VM monitoring and application metrics. Never infer from `df -h /dev/shm` alone that the container has enough RAM to fill that space.

## 22. Troubleshooting Matrix

| Symptom | Plausible Hypothesis | Check and Remediation |
| --- | --- | --- |
| `Too many open files` under high request load | Process hits `RLIMIT_NOFILE` or leaks FDs. | Check errno, `/proc/<pid>/limits`, and `fd` count; inspect pools/timeouts. |
| Raised `nofile` yet errors persist | Wrong PID/config modified, ongoing FD leak, or another host limit. | Check limits **of the failing process**, recreate container, monitor FD usage. |
| `ulimit -n` in shell looks high yet worker hits `EMFILE` | Shell and worker have different limits, or worker altered its limit. | Read `/proc/<worker-pid>/limits` instead of only a debug shell. |
| `Too many open files in system` | Host file-table exhaustion (`ENFILE`). | Check host resource pressure and host-wide processes; don't just raise `nofile` on one container. |
| Chromium/Playwright crashes when running in parallel | Insufficient `/dev/shm`, OOM, sandbox, or missing deps. | Read browser logs; measure `df /dev/shm` and memory; test controlled shm increase. |
| PyTorch DataLoader workers die unexpectedly | Insufficient shared memory or memory/worker bugs. | Measure shared memory, worker count, batch/prefetch, OOM, and native errors. |
| `No space left on device` in `/dev/shm` | Tmpfs out of blocks or inodes. | Check `df -h`, `df -i`, and `--shm-size`; clean leaked objects or resize carefully. |
| Host has plenty of disk yet `/dev/shm` reports full | Tmpfs has its own quota, separate from host disk. | Check the exact mount; do not waste time pruning image layers. |
| Raised `--memory` yet `/dev/shm` stays 64 MiB | Memory cap and `shm-size` are independent. | Set `--shm-size` explicitly and verify mount after recreate. |
| Raised `--shm-size` yet container still OOMs | Memory cap/VM/host lacks RAM or app leaks. | Check memory stats, `OOMKilled`/logs, and workload. |
| `docker inspect` shows new `Ulimits` yet app uses old ones | Different process/instance, supervisor override, or wrong container inspected. | Inspect exact container/process; read `/proc/<pid>/limits`. |
| Edited Compose yet limits stay unchanged | Old container not recreated or different service/Compose version. | `docker compose config`, `up --force-recreate`, inspect new container. |
| `--ulimit` rejected | Exceeds hard/system limit or unsupported/unpermitted by runtime. | Read daemon error, host limits, rootless/systemd; pick permitted values. |
| Large `--shm-size` yet app still lacks SysV shared memory | API uses System V IPC with separate limits. | Identify IPC API, kernel/cgroup/app settings; do not blindly raise `shm-size`. |
| Many small files in `/dev/shm` with free bytes remaining | Out of inodes or metadata capacity. | Check `df -i /dev/shm` and file/object lifecycle. |
| Container on Docker Desktop killed running browser | VM/cgroup RAM exhausted by multi-page shared memory. | Check Desktop resource settings, memory stats, and concurrency. |
| `/proc/1/limits` differs from app | PID 1 is init/supervisor, not the worker. | Find app PID and read `/proc/<pid>/limits`. |

### Choosing the Investigation Path by Error

- **`EMFILE`:** check per-process FD limit and open FD count.
- **`ENFILE`:** check host-wide file-table pressure.
- **`ENOSPC` at `/dev/shm`:** check tmpfs quota and inodes.
- **`OOMKilled=true` or allocation errors:** check cgroup memory, host/VM RAM, and shared memory usage.
- **Browser/worker crash without clear error:** collect logs, stack traces, exit status, and metrics before changing configuration.

## 23. Case Study: Headless Browser Works on Laptop, Crashes in Docker

A testing service uses Chromium to capture screenshots. On a developer's laptop, running 1 tab succeeds. When moved into a container running 8 browser workers, jobs start failing intermittently.

**Collected facts:**

1. The Docker container uses private IPC, where `/dev/shm` defaults to roughly 64 MiB.
2. Right before workers crash, `df -h /dev/shm` shows the tmpfs nearly full.
3. `docker inspect` shows the memory cap has headroom most of the time, though peaks must still be checked.
4. Browser logs show errors related to shared memory / renderer crashes.

**Verified remediation plan:**

- Test with `--shm-size=256m` in a lab environment.
- Ensure the memory cap leaves enough room for browser heaps, renderers, and shared pages.
- Cap concurrent browsers/pages and measure time-to-completion and memory.
- Verify whether failures drop while monitoring OOM and latency.

**What not to do:** Immediately enable `--privileged`, disable the browser sandbox, or pass `--ipc=host` to "fix" the crash. Those changes widen the attack surface without confirming the real cause.

**Lesson:** Most application resource needs must be confirmed through empirical measurement, not guessed from a Dockerfile or single CLI flag.

## 24. Case Study: API With 10,000 Connections and `EMFILE`

An event-loop API gateway holds thousands of client and upstream sockets. A worker process's `nofile` limit is only 1024. Under heavy load, logs report:

~~~text
accept4: Too many open files
~~~

**Analysis:**

- Each socket consumes a descriptor alongside logs and system FDs.
- A 1024 soft limit cannot accommodate the worker's real socket count.
- Simply raising the limit without fixing connection leaks will make the failure return as concurrency grows.

**Remediation steps:**

1. Measure FDs per **worker PID**, not just PID 1.
2. Determine desired connection counts, pools, and timeout policies.
3. Test `--ulimit nofile=4096:8192` or a level backed by capacity tests.
4. Load test, tracking peak FDs, error rates, and memory/host file tables.
5. Alert as usage approaches the soft limit and follow controlled recreate/release procedures.

**Never blindly raise limits to millions of FDs.** Size budgets from host capacity and SLOs, not the largest integer the CLI accepts.

## 25. Self-Check Questions

**Q1.** A process opens only 10 data files yet holds 1,500 TCP sockets. Can `nofile=1024` cause an error?

*Hint:* Yes. Sockets are also FDs.

**Q2.** Do a soft limit of 4096 and hard limit of 8192 let a process immediately open 8192 FDs?

*Hint:* No. The active enforced ceiling is the soft limit of 4096; raising it depends on privileges and the hard limit.

**Q3.** Does `docker inspect ...HostConfig.Ulimits` prove a running worker process still has those exact limits?

*Hint:* Not completely. Check `/proc/<pid>/limits` for that exact worker, as supervisors/processes can modify limits.

**Q4.** Do `EMFILE` and `ENFILE` have the same scope?

*Hint:* No. `EMFILE` is typically per-process; `ENFILE` involves the host-wide open file table.

**Q5.** Why doesn't raising `--memory` from 512m to 1g resize `/dev/shm` from 64m to 1g?

*Hint:* `--memory` and `--shm-size` are two separate parameters.

**Q6.** Does setting `--shm-size=1g` with `--memory=256m` guarantee you can write 1 GiB into `/dev/shm`?

*Hint:* No. Memory cap/cgroups and host resources can constrain memory before the tmpfs quota is reached.

**Q7.** Is all Linux shared memory accounted in `/dev/shm` and controlled solely by `--shm-size`?

*Hint:* No. POSIX, System V, `memfd`, and file-backed `mmap` follow different limits and mechanisms.

**Q8.** Chromium crashes inside a container. Should you immediately add `--no-sandbox` and `--privileged`?

*Hint:* No. Collect logs, shared memory usage, memory/OOM, and dependencies first; avoid weakening security.

**Q9.** How do `df -h /dev/shm` and `df -i /dev/shm` answer two different questions?

*Hint:* One checks byte capacity; the other checks inode availability.

**Q10.** What does running `docker compose up -d --force-recreate` after editing `ulimits` do?

*Hint:* Creates a new container with the updated `HostConfig`, instead of just restarting the old process.

**Q11.** When is raising `nofile` insufficient?

*Hint:* When there is an FD leak, unbounded connection pool, host resource exhaustion, or an app-level cap.

**Q12.** A script writing 12 MiB into an 8 MiB `/dev/shm` hits `ENOSPC` even though `docker system df` shows gigabytes free. Is that a contradiction?

*Hint:* No. The `/dev/shm` tmpfs quota is independent of the image store or host disk space.

## 26. Configuration and Operations Checklist

- [ ] Identified Docker Engine/context, Linux kernel, and Docker Desktop/rootless environment.
- [ ] Identified whether the error is `EMFILE`, `ENFILE`, `ENOSPC`, or OOM without conflating them.
- [ ] Measured peak FDs on the **exact PID** of the application worker.
- [ ] Checked `/proc/<pid>/limits` and compared against `HostConfig.Ulimits`.
- [ ] Sized `ulimits.nofile`/`--ulimit` from concurrency, FD overhead, and real headroom.
- [ ] Audited FD leaks, timeouts, connection pools, and watcher limits.
- [ ] Checked size, usage, and inodes on `/dev/shm`.
- [ ] Sized `--shm-size`/`shm_size` to peak application IPC needs without arbitrary inflation.
- [ ] Verified `--memory` and Docker Desktop VM/host memory cover shared pages + heaps.
- [ ] Avoided defaulting to `--ipc=host`, `--privileged`, or disabling sandboxes to hide bugs.
- [ ] Recreated containers/services after limit changes and re-verified runtime state.
- [ ] Load tested with production-like workloads measuring duration, errors, CPU/RAM/FD/shm.
- [ ] Set alerts when FD usage nears the soft limit, `/dev/shm` nears full, OOM occurs, or restarts spike.
- [ ] Assessed impact on sibling workloads on the host/cluster when raising limits.

## 27. Summary

Two frequently confused limits in Docker operations are **open file descriptors** and **`/dev/shm` size**. `--ulimit nofile=SOFT:HARD` controls per-process FD limits; `--shm-size=SIZE` controls container tmpfs shared memory size where applicable; `--memory` governs a separate resource scope via cgroups.

When hitting `Too many open files`, inspect **FD counts/`RLIMIT_NOFILE`**, connection pools, and potential leaks. When hitting `No space left on device` on `/dev/shm`, inspect **tmpfs capacity/inodes**, shared memory usage, and interaction with the memory cap. For browsers, ML pipelines, and databases, verify the actual IPC mechanism before raising any limit.

A reliable workflow is **observe the error → identify the process and resource → verify Docker config + Linux runtime → measure real load → tune the exact limit → recreate → re-verify**. This yields far better resource control and operational safety than blindly increasing Docker flags.

## Official References

- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): memory/CPU limits and how they relate to Docker Engine and kernel/cgroups.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--ulimit`, `--shm-size`, `--memory`, and `--ipc`.
- [Docker Docs — Configure default ulimits](https://docs.docker.com/engine/containers/resource_constraints/#configure-the-default-ulimits): daemon-managed default values.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `ulimits`, `shm_size`, and `mem_limit`.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): inspecting `HostConfig` and container state.
- [Docker Docs — docker container stats](https://docs.docker.com/reference/cli/docker/container/stats/): observing memory and runtime resource usage.
- [Linux man-pages — getrlimit(2)](https://man7.org/linux/man-pages/man2/getrlimit.2.html): `RLIMIT_NOFILE`, soft/hard limits, and `EMFILE`.
- [Linux man-pages — proc_pid_limits(5)](https://man7.org/linux/man-pages/man5/proc_pid_limits.5.html): reading `/proc/<pid>/limits`.
- [Linux man-pages — tmpfs(5)](https://man7.org/linux/man-pages/man5/tmpfs.5.html): tmpfs mechanics, shared memory, and memory/swap usage.
