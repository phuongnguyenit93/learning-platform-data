# Using a Minimal Init When Applications Do Not Reap Child Processes

Inside a container, the main process typically runs as PID 1 within the container's PID namespace. PID 1 holds vital responsibilities for the process lifecycle: receiving stop signals, forwarding signals to the application, and reaping terminated child processes. An application built for traditional server environments may not fulfill all these responsibilities. In such cases, a minimal init like `Tini` or `dumb-init` can act as PID 1, forward signals to the application, and reap orphaned processes reparented to it.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners study how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. Managing PID 1 and child processes is essential for stable container operations—especially for orderly shutdowns and preventing zombie process accumulation.

## 1. Why Do Containers Need to Care About PID 1?

A container is not a full Linux host with a traditional init system. The runtime creates the required namespaces and configuration, then launches the declared main process. Within the container's PID namespace, the first created process gets PID 1.

PID 1 holds special roles in the kernel:

- It is the primary receiver of stop signals sent by the runtime or container management tools.
- It assumes responsibility for adopting orphaned processes inside the PID namespace when they lose an appropriate parent.
- It must reap exited child processes via `wait` mechanisms to free corresponding process table entries.
- When PID 1 of a PID namespace exits, the kernel terminates all remaining processes in that namespace.

On a traditional server, an init system like `systemd` fulfills this role. In a single-process container, the application often runs directly as PID 1. If the application was designed solely to handle requests without managing signals and child processes, it may fail to perform PID 1's duties properly.

### 1.1. Process Tree Inside a Container

Example of a web application spawning helper processes for background tasks:

~~~text
PID 1  app-server
 ├─ PID 8  worker
 └─ PID 9  helper
~~~

When a parent process exits while its child processes are still running, those children become orphan processes. The kernel transfers orphans to an appropriate adopter: first to the nearest registered child subreaper within the same PID namespace, if present; otherwise, the PID namespace's init process adopts them.

The adopting process must call `wait` or `waitpid` to reap a child after it exits. Otherwise, the exited process can remain in a zombie state.

### 1.2. What Is a Zombie Process?

When a child process terminates, the kernel retains part of its metadata—including PID and exit status—so the parent process can retrieve the outcome via `wait`. While awaiting reaping by its parent, the process is in a zombie state, typically displayed as `Z` in `ps` status columns.

A zombie process:

- Has terminated and no longer executes code or consumes CPU like a running process.
- Still holds a process table entry so the parent can retrieve its exit status.
- Is removed from the process table once the parent calls `wait`, or once reparented to an adopter that reaps it.
- Can accumulate if a parent continually spawns child processes without reaping them.

Zombies differ from background running processes. Sending `SIGKILL` to a zombie achieves nothing because the process has already exited; you must address the parent responsible for calling `wait`, or ensure proper adoption and reaping.

## 2. What Problems Occur When Applications Fail to Reap Child Processes?

An application may spawn child processes via `fork`, `spawn`, or external command execution libraries. Once a child exits, the parent must reap its status. On long-running systems, omitting `wait` causes zombie counts to grow steadily.

For example, suppose a service invokes a file-processing CLI for every request. If the subprocess exits and the service never calls `wait`, each request can leave behind a zombie. After many requests, the process table fills with zombies, risking PID limits or failure to spawn new processes.

Common symptoms include:

- `ps` displays numerous processes with state `Z` or `Z+`.
- Process count rises steadily even though application load has not increased proportionally.
- The application fails to spawn new processes or logs resource errors.
- The container struggles to stop cleanly because the main process mishandles stop signals.

### 2.1. Distinguishing Zombie from Orphan

Two commonly confused states:

| Concept | Meaning | Who Must Handle It? |
|---|---|---|
| Orphan process | Process still running whose parent exited | Kernel reassigns it to the nearest child subreaper or namespace PID 1 |
| Zombie process | Child process that exited but has not been reaped by its parent | Current parent must call `wait`; if reparented, the adopter must reap it |

An orphan process is not necessarily a zombie. It can continue running normally under its new parent. Once it finishes, the adopting parent must call `wait` to avoid leaving a zombie.

### 2.2. Crucial Limitation: Init Cannot Reap Direct Children of a Living Parent

A minimal init helps reap orphan processes reparented to it. It cannot arbitrarily reap zombies that remain direct children of a living application parent. If an application spawns a child, the child exits, and the application stays alive keeping the parent relationship without calling `wait`, that zombie stays owned by the application. An init above it cannot call `wait` on behalf of the application for its direct child.

Therefore, a minimal init is no substitute for fixing process-management bugs in application code. If the application itself continually spawns direct child processes and neglects `wait` while remaining alive, fix the application or redesign it so the parent reaps its children properly.

## 3. What Tasks Does a Minimal Init Perform?

A minimal init runs as PID 1 and normally launches the application as its child process. Lightweight init tools focus on core duties:

1. Launch the application program passed as arguments.
2. Receive signals sent to PID 1 and forward them to the application or process group per configuration.
3. Monitor child processes and call `wait` to reap orphaned processes reparented to it.
4. Wait for the main application process to exit, then return an appropriate exit status so the runtime records the container result.

Typical process flow:

~~~mermaid
flowchart TD
    A[Docker Engine or runtime] -->|SIGTERM| B[Minimal init, PID 1]
    B -->|Forward signal| C[Application]
    C --> D[App stops accepting new work]
    D --> E[Finish or cancel in-flight work]
    E --> F[Application exits]
    F --> B
    B -->|wait and reap exited children| G[Container exit status]
~~~

This diagram shows the high-level flow. Exact signal forwarding follows the init's behavior and options; some tools offer process-group forwarding modes to signal the entire process tree.

### 3.1. Signal Forwarding

When stopping a container, Docker typically sends the configured stop signal—defaulting to `SIGTERM`—to the container's main process. If a minimal init is PID 1, it receives the signal and forwards it to the application. The application can then handle the signal to:

- Stop accepting new requests or work items.
- Complete in-flight requests within a time budget.
- Close database, message broker, and socket connections.
- Flush needed data and release resources.
- Exit with an appropriate exit status.

If the container fails to stop within the grace period, the runtime can send `SIGKILL` to terminate remaining processes. `SIGKILL` cannot be caught or ignored, so the application gets no chance to run cleanup once it arrives.

PID 1 has special signal semantics in Linux. Signals whose default action is termination may not terminate PID 1 if PID 1 has not installed an explicit handler. Thus, an application running directly as PID 1 must register signal handlers proactively. A minimal init handles receiving and forwarding signals, yet the application still needs to process the forwarded signal.

### 3.2. Forwarding Signals to a Single Process vs. Process Group

An application may spawn additional child processes. If the init forwards signals only to its direct child, that child must propagate signals down to its own children. If the application fails to do so, some processes in the tree may miss the stop signal.

Some init tools support forwarding signals to an entire process group rather than just the direct child. For example, `Tini` provides a process-group forwarding flag. Which mode to choose depends on how the application creates processes and manages process groups. Read the chosen tool's documentation and test against your actual process tree.

Do not assume every minimal init forwards signals identically. Verify behavior when an application launches subprocesses, shells, or separate workers.

### 3.3. Reaping Orphan Processes

Sitting at PID 1, a minimal init adopts orphan processes inside the PID namespace whenever their parents exit. After those processes terminate, the init calls `wait` or `waitpid` to collect exit statuses and free zombie entries.

Some init tools also support a child subreaper mode when not running as PID 1. In that mode, the process can adopt orphaned descendants beneath it according to kernel rules. That is a distinct mechanism from acting as PID 1; consult tool flags and documentation before relying on it.

## 4. Which Minimal Init Should You Choose?

Two common tools are `Tini` and `dumb-init`. Both are lightweight binaries built to act as PID 1 in containers and solve signal-forwarding and orphan-reaping problems.

| Tool | Primary Role | Key Considerations |
|---|---|---|
| Tini | Minimal init for forwarding signals and reaping child processes | Can be embedded directly in an image or enabled via Docker's `--init` flag |
| dumb-init | Minimal init managing signals and child processes | Forwards signals to process groups by default; inspect flags if different behavior is needed |
| Full init system | Manages multiple services, dependencies, and system lifecycle | Usually heavier than needed for single-application containers |

Choose based on actual requirements. For a single-application container needing signal forwarding and orphan reaping, a minimal init usually suffices. If a container genuinely must run multiple independent services with dependency ordering, internal restart policies, and per-service logging, consider a process supervisor or splitting into separate containers.

## 5. Using a Minimal Init with Docker

### 5.1. Using the `--init` Flag

The Docker CLI supports the `--init` flag when creating containers. Docker injects a lightweight init process as PID 1 and runs the container command beneath it.

~~~bash
docker run -d \
  --name worker-api \
  --init \
  example/worker-api:1.0
~~~

With this approach, the image does not necessarily need to package `Tini` itself if Docker Engine is configured with init binary support. The engine-provided init serves as PID 1, forwarding signals and reaping child processes per that init's behavior.

In Docker Compose, enable `init` on a service:

~~~yaml
services:
  worker-api:
    image: example/worker-api:1.0
    init: true
    stop_grace_period: 30s
~~~

`stop_grace_period` sets how long Compose waits before forcefully stopping the container per runtime policy. Base this value on the application's measured cleanup duration.

### 5.2. Packaging Tini Inside the Image

If you want the image itself to carry the init binary without relying on runtime flags passed by operators, install or copy `Tini` into the image and set it as `ENTRYPOINT`:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache tini
WORKDIR /app
COPY server /app/server
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["/app/server"]
~~~

The path to `Tini` depends on the package and base image. Verify the binary path in the actual image. The `--` separator tells `Tini` that subsequent arguments represent the program to launch.

For distroless or minimal images lacking a package manager, copy a verified init binary from an appropriate build stage. Verify CPU architecture, runtime libraries, download source, digest, and signature before bundling the binary into a release image.

### 5.3. Using Wrapper Scripts Properly

Some images require a script to prepare configuration or permissions before launching the application. The script should replace itself with the application using `exec`:

~~~sh
#!/bin/sh
set -eu

# Prepare required configuration or directories
exec "$@"
~~~

A Dockerfile can declare:

~~~dockerfile
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["/app/server"]
~~~

`exec` replaces the shell process with the target program, making the application a direct child of the init—or PID 1 itself if no intermediate init is used. If the script launches the application as a child without `exec`, the shell stays as the parent and may fail to forward signals or reap child processes properly.

## 6. Container Shutdown Lifecycle with an Init

When stopping a container, the sequence typically proceeds as follows:

1. An operator or platform requests the container to stop.
2. The runtime sends the stop signal to the container's PID 1; Docker defaults to `SIGTERM`.
3. The minimal init receives the signal and forwards it according to its policy.
4. The application stops accepting new work, finishes or cancels in-flight work, and closes resources.
5. The application exits; the init reaps terminated child processes and returns the exit status.
6. If the grace period expires before the container stops, the runtime sends `SIGKILL` to force termination.

You can specify the wait timeout when stopping a container:

~~~bash
docker stop --time 30 worker-api
~~~

`30` is an example in seconds. Choose an appropriate timeout based on request processing, connection draining, and background job completion times. Too short a timeout risks forceful termination before cleanup finishes; too long a timeout slows down rollouts and container replacements.

### 6.1. Exit Status

A minimal init typically propagates the main application process's exit status upon exit. This allows Docker and orchestrators to recognize whether the container succeeded or failed.

Avoid wrapper scripts that unconditionally return `0` regardless of application outcome. If a script or supervisor masks the exit status, monitoring systems and restart policies may misclassify workload health.

### 6.2. Init Does Not Replace Health Checks

An init manages signals and child processes. It does not prove an application is ready for traffic, verify database connectivity, auto-recover from business logic faults, or replace health checks. Configure health checks or readiness probes appropriate for your deployment platform.

## 7. Checking Whether an Application Needs a Minimal Init

Not every container needs an extra init. If an application handles signals, calls `wait` properly, manages its process tree, and runs directly as PID 1, an intermediate init may be unnecessary. However, for legacy applications, applications spawning subprocesses via libraries, or workloads managing multiple child processes, a minimal init improves operational reliability.

### 7.1. Observing Processes Inside the Container

If the image includes `ps`, inspect the process tree and states:

~~~bash
docker exec worker-api ps -o pid,ppid,stat,cmd
~~~

A `Z` in the status column indicates a zombie. You can also inspect from the host via:

~~~bash
docker top worker-api
~~~

This displays container processes from the host's viewpoint; host PIDs differ from PIDs inside the container's PID namespace. When cross-referencing, distinguish namespace PIDs from host PIDs.

### 7.2. Testing Shutdown Behavior

In a test environment, run containers both with and without init, then:

- Observe PID 1 and the process tree.
- Run a test workload that spawns child processes and lets them exit.
- Verify whether orphaned processes are adopted and reaped.
- Send `SIGTERM` by stopping the container and observe whether the application cleans up properly.
- Measure shutdown time and inspect the exit status.
- Confirm no unexpected processes linger after the container terminates.

Do not rely on a test that merely spawns a direct child without calling `wait` to conclude whether an init fixed the leak. If a living parent retains direct child zombies, init cannot reap them for that parent. Your test should mirror the actual parent-child topology of the workload.

### 7.3. Diagnosing Common Symptoms

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Container ignores `SIGTERM` and gets `SIGKILL` | PID 1 lacks a handler or application never receives signal | Use an init to forward signals and add graceful shutdown handling to the app |
| Numerous zombie processes | Parent omits `wait` or orphans are not reaped by init | Check PPID; fix parent or add an init to reap orphans |
| Child processes do not stop with app | Signal reached only direct child or wrapper failed to forward | Inspect process group settings and signal forwarding configuration |
| Container exits with wrong error code | Wrapper or init masked intended exit status | Check `ENTRYPOINT`, `exec`, and exit code propagation |
| Application still loses data on stop | Grace period too short or cleanup incomplete | Adjust stop timeout and fix signal handling in the application |

## 8. Cases a Minimal Init Cannot Solve

A minimal init is not a full process supervisor. It does not automatically:

- Restart a crashed child application.
- Manage startup dependencies across multiple services.
- Run cron, logging agents, or multiple independent daemons in ordered stages.
- Fix an application retaining direct zombie children while its parent process stays alive.
- Guarantee the application handles `SIGTERM`, flushes data, or drains requests.
- Replace health checks, readiness/liveness probes, or resource monitoring.

If a container needs multiple independent processes, evaluate whether they can be split into separate containers. Isolated containers with individual lifecycles, health checks, and restart policies are easier to observe and scale. When multiple processes truly must share a deployment unit, select an appropriate supervisor and clearly define restart, logging, signal, and exit status responsibilities.

## 9. Considerations for Orchestration Platforms

Orchestrators typically send termination signals to a container's main process and wait for a grace period before forceful termination. Consequently, applications must handle signals properly and containers need an appropriate PID 1.

In Kubernetes, Pod termination duration is governed by the termination grace period. Containers receive termination signals per runtime/image configuration and may be forcefully terminated if the deadline expires. Kubernetes does not automatically inject a minimal signal-forwarding init into every image; if needed, bundle an init inside the image or use appropriate runtime/platform mechanisms.

When using an init, verify:

- The init actually runs as PID 1 inside the container's PID namespace.
- Stop signals reach the intended process or process group.
- The grace period allows sufficient time for application cleanup.
- The application returns an accurate exit status without leaving stray background processes.
- Probes and restart rules reflect application health rather than merely init liveness.

## 10. Common Misconceptions

**"PID 1 is just a PID like any other."** PID 1 inside a PID namespace holds special responsibilities for signals, orphan adoption, and namespace lifetime.

**"Simply adding an init makes all zombies disappear."** Init reaps orphaned processes reparented to it. Zombies whose living application parent failed to call `wait` must be fixed in that parent.

**"Zombies burn CPU so they need to be killed."** Zombies have already exited and execute no code. Fix the parent to call `wait`; sending `SIGKILL` to a zombie does not clear its entry.

**"A minimal init automatically restarts the application when it crashes."** A minimal init's main job is signal forwarding and process reaping. Restart policies belong to the runtime or an appropriate supervisor.

**"With an init, the application does not need a signal handler."** The init forwards signals to the application; the application still must implement graceful shutdown to finish work and release resources.

**"Shell form and exec form of `ENTRYPOINT` are equivalent."** Shell form introduces an intermediate shell that complicates signal forwarding. Exec form or a wrapper using `exec` delivers signals more directly to the target process.

## 11. Operational Principles

Identify which process serves as PID 1 inside each container and inspect how the application manages child processes. If an application fails to reap orphan processes or is unsuitable as PID 1, use a minimal init as PID 1 to forward signals and reap orphans. Likewise, fix the application if it omits `wait` for direct children remaining under its own supervision.

Combine minimal init with exec form, in-app signal handling, appropriate grace periods, health checks, and zombie-count monitoring. When a container must host multiple independent processes, use a proper supervisor or split workloads along clear boundaries. This structure ensures orderly shutdowns, prevents orphan/zombie buildup, and provides reliable exit statuses to deployment systems.
