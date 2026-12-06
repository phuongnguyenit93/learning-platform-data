# Restart Loops, OOM, and Processes Killed Under Resource Exhaustion

In the **Common Container Troubleshooting** chapter, restart loops and killed processes commonly appear when an application fails during startup, exceeds resource limits, or is terminated by the kernel. A container may exit repeatedly and be restarted by Docker; a process may be terminated by the OOM killer; or an application may fail to spawn workers due to exhausted PIDs, file descriptors, or memory. These symptoms look similar on the surface yet have distinct causes and remedies.

Within the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and deployment lifecycles. This lesson focuses on reading container lifecycles, distinguishing restart loops from healthcheck failures, identifying cgroup-level vs. host-level OOM, investigating exit codes and signals, inspecting resource limits, and resolving root causes while preserving data.

After this lesson, learners will be able to:

- Identify restart loops using status, restart counts, logs, and Docker events.
- Distinguish restart policies from health checks and orchestration mechanisms.
- Explain `SIGTERM`, `SIGKILL`, and the limitations of exit code `137`.
- Identify `OOMKilled` and verify evidence via cgroups, Docker events, and kernel logs.
- Distinguish memory cgroup OOM from host-level OOM.
- Investigate memory, CPU, PIDs, file descriptors, and process limits.
- Fix root causes instead of merely raising limits or disabling restart policies.
- Execute rollbacks, tune resources, and verify safe container recovery.

## 1. Distinguishing Three Frequently Confused Phenomena

Separate these three concepts:

| Phenomenon | Observed Behavior | Key Question to Answer |
|---|---|---|
| Restart loop | Container exits and restarts repeatedly | Why is the main process terminating? |
| OOM kill | Kernel kills one or more processes due to memory exhaustion in scope | Which memory ran out: container or host? |
| Healthcheck failure | Health status turns `unhealthy` | Is the check failing because of the app or a dependency? |

A container can be `unhealthy` while still running. A container can restart because the app exited on its own without any OOM event. An OOM kill can terminate the main process and trigger a restart policy, yet not all restarts are OOM kills.

~~~mermaid
flowchart TD
    START["Container running"] --> OBSERVE{"What is observed?"}
    OBSERVE -->|"State unhealthy"| HEALTH["Check healthcheck and application"]
    OBSERVE -->|"Process exited"| EXIT["Read exit code, timestamp, and signal"]
    EXIT --> OOM{"OOMKilled or OOM evidence?"}
    OOM -->|Yes| MEMORY["Investigate cgroup and host memory"]
    OOM -->|No| APP["Investigate app error, config, and dependencies"]
    MEMORY --> RESTART["Restart policy may relaunch container"]
    APP --> RESTART
    HEALTH -->|"Process still running"| RUNNING["Container may remain running while unhealthy"]
    HEALTH -->|"Process terminated"| EXIT
~~~

## 2. What Is a Restart Loop?

A restart loop occurs when a container's main process terminates repeatedly and Docker or an orchestrator keeps restarting it under a configured policy.

Common signs:

- Container stays in `Restarting` or cycles between `Exited` and `Running`.
- Restart count climbs over time.
- Logs repeat the same startup error.
- Each container instance has a short lifespan.
- Service becomes unstable even though the image and config appear unchanged.
- Dependencies see periodic connection/disconnection spikes.

Common causes:

- Invalid startup command or missing executable.
- Application unable to read config files or secrets.
- Missing required environment variables.
- Database or dependency not ready.
- App binds an already-used or unauthorized port.
- Process receives a signal and exits.
- Memory limit too low, causing OOM kills.
- App spawns too many processes/threads or opens too many files.
- Bugs in entrypoint scripts or signal handling for PID 1.

A restart loop is a lifecycle symptom. Fixing it requires knowing which process exited and why.

## 3. Reading Container Status and History

List both running and stopped containers:

~~~bash
docker ps -a
~~~

With Compose:

~~~bash
docker compose ps --all
~~~

Extract lifecycle fields:

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} error={{.State.Error}} started={{.State.StartedAt}} finished={{.State.FinishedAt}} restarts={{.RestartCount}} oom={{.State.OOMKilled}}' CONTAINER
~~~

Key fields:

- `State.Status`: current status such as `running`, `exited`, `restarting`, or `created`.
- `State.ExitCode`: exit code from the latest container process run.
- `State.Error`: runtime error message if recorded.
- `State.StartedAt` and `FinishedAt`: start and termination timestamps.
- `RestartCount`: number of restarts recorded by Docker.
- `State.OOMKilled`: flag indicating whether Docker recorded an OOM kill.

`RestartCount` resets when a container is deleted and recreated. When investigating a deployment, record the container ID and timestamps rather than relying solely on the service name.

### Tracking State Transitions

~~~bash
docker events --since 30m \
  --filter type=container \
  --filter container=CONTAINER \
  --format '{{.Time}} {{.Action}}'
~~~

Events reveal sequences such as `create`, `start`, `die`, `restart`, `kill`, `oom`, or `health_status`. Event history is not a long-term audit store; for longer histories, consult centralized logging and monitoring systems.

## 4. Interpreting Exit Codes Properly

Exit codes are clues, not standalone root-cause conclusions.

On Linux, when a process terminates due to a signal, many shells and tools encode the exit status as `128` plus the signal number:

| Exit Code | Common Interpretation | Limitations |
|---:|---|---|
| 0 | Process exited cleanly | Container can stop cleanly even if a long-running service was expected |
| 1 | General application error | Read app logs and app-specific error codes |
| 2 | Invalid command usage or arguments in many tools | Not a universal convention across all apps |
| 137 | `128 + SIGKILL (9)` by common convention | Does not prove OOM by itself |
| 143 | `128 + SIGTERM (15)` by common convention | Could be intentional stop or signal from external system |
| 139 | `128 + SIGSEGV (11)` by common convention | Requires core dump or stack trace to locate bug |

### Why Exit Code 137 Does Not Equal OOM

`137` generally indicates the process received `SIGKILL`. While the OOM killer sends `SIGKILL`, `SIGKILL` can also come from:

- An operator running `docker kill`.
- Docker sending `SIGKILL` after the `SIGTERM` grace period expires during `stop`.
- An orchestrator or supervisor terminating the process.
- Another authorized process sending a kill signal.

To confirm OOM, cross-check `State.OOMKilled`, cgroup memory events, Docker events, kernel logs, and timestamps. If evidence disagrees, mark the cause as undetermined.

## 5. Docker Restart Policies

Restart policies define whether Docker restarts a container after its process exits.

| Policy | General Behavior |
|---|---|
| `no` | Do not auto-restart |
| `on-failure` | Restart when process exits non-zero |
| `on-failure:N` | Restart on non-zero exit up to `N` attempts |
| `always` | Always restart after exit, subject to Docker daemon stop semantics |
| `unless-stopped` | Auto-restart unless explicitly stopped by an operator |

Docker CLI example:

~~~bash
docker run -d \
  --name api \
  --restart unless-stopped \
  my-api:1.0
~~~

Docker Compose example:

~~~yaml
services:
  api:
    image: my-api:1.0
    restart: unless-stopped

  worker:
    image: my-worker:1.0
    restart: on-failure:5
~~~

Restart policies can mask failures when you only notice the container repeatedly returning to `running`. Always inspect `RestartCount` and logs across multiple restarts.

Docker applies an increasing backoff delay between consecutive restarts to avoid tight crash loops. If the process runs steadily for a period before exiting, the backoff window resets per Docker Engine rules.

### Restart Policies Do Not Replace Monitoring

Restart policies react only to container process exits per policy rules. In standalone Docker Engine, an `unhealthy` healthcheck status does not automatically trigger a container restart.

Health checks can turn `unhealthy` while the main process remains running. External systems—such as orchestrators, auto-healing controllers, or custom automation—decide whether to replace workloads based on health status.

In Compose, `depends_on` with `service_healthy` controls startup ordering and stack creation readiness; it does not remediate runtime failures after services are up.

## 6. Distinguishing Healthcheck Failures from Process Exits

A health check periodically executes a probe inside the container, reporting `starting`, `healthy`, or `unhealthy`.

Inspect health status:

~~~bash
docker inspect --format 'health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' CONTAINER
~~~

Inspect consecutive failure streak:

~~~bash
docker inspect --format 'failing_streak={{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}n/a{{end}}' CONTAINER
~~~

Health checks fail due to:

- Application still initializing.
- Health endpoint returning an error status.
- Dependency temporarily unreachable.
- Healthcheck binary missing from image or wrong path.
- Timeout too short.
- Required probe utility absent in minimal images.
- Main process alive while internal worker threads are deadlocked.

If a container is `unhealthy` while `State.Status` remains `running`, inspect the health check and app behavior—do not assume the process was killed.

## 7. What Is OOM?

OOM (Out Of Memory) occurs when the system or a memory cgroup cannot satisfy memory demand within active limits and policies. The kernel may select one or more processes to kill to reclaim memory.

In container environments, distinguish:

1. **Cgroup OOM:** workload hits its cgroup memory limit; the kernel kills processes inside that cgroup.
2. **Host-level OOM:** the entire host runs out of memory and the kernel kills selected processes—potentially containers or host services.
3. **App handling allocation failure:** program receives an allocation error or throws an exception and exits on its own without a kernel OOM kill.
4. **Memory pressure without kill:** system slows down, reclaims memory, or swaps heavily without terminating processes.

Containers do not have separate kernels. Memory accounting and isolation are enforced by the host kernel's cgroups, so one container can suffer an OOM kill while sibling containers keep running.

## 8. Memory Limits and Memory Usage

Docker sets memory limits per container:

~~~bash
docker run -d \
  --name api \
  --memory 1g \
  --memory-swap 1g \
  my-api:1.0
~~~

Here, the memory limit is 1 GiB and memory-plus-swap matches 1 GiB per Docker's interpretation (subject to host config), leaving no extra swap headroom beyond the memory limit. Verify swap support and host kernel settings.

View a live snapshot:

~~~bash
docker stats --no-stream CONTAINER
~~~

Inspect usage, limit, cache, and memory percentage. Exact accounting calculations vary by platform and Docker version; avoid comparing numbers across differently configured hosts without understanding how they are measured.

If the container has already stopped, `docker stats` will not reflect peak memory at the time of failure. Rely on historical metrics, cgroup counters, or kernel logs.

### Compose Resource Limits

~~~yaml
services:
  api:
    image: my-api:1.0
    mem_limit: 1g
    cpus: 1.5
    pids_limit: 256
~~~

Available Compose fields and enforcement depend on Compose version and runtime mode. For Swarm deployments, limits belong under `deploy.resources`. Avoid declaring conflicting limit sources for the same service.

## 9. Checking cgroup v2 When Suspecting OOM

On Linux hosts running cgroup v2, these files inside the container's cgroup are informative:

| File | Meaning |
|---|---|
| `memory.current` | Current memory charged to the cgroup |
| `memory.max` | Hard memory limit of the cgroup |
| `memory.high` | Throttling/reclaim threshold before hard limit, if configured |
| `memory.peak` | Peak memory usage if supported by kernel |
| `memory.events` | Counters including `high`, `max`, `oom`, and `oom_kill` |
| `memory.stat` | Detailed breakdown of memory types |

Checking from inside the container when the cgroup filesystem is mounted and readable:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

Sample `memory.events` output:

~~~text
low 0
high 12
max 4
oom 2
oom_kill 1
oom_group_kill 0
~~~

Exact field names and availability depend on the kernel. Incrementing counters indicate events occurred during the cgroup's lifetime; compare before/after values or cgroup creation time to tie events to a specific incident.

`/sys/fs/cgroup` inside a container may not show the full host hierarchy due to cgroup namespaces and mounts. When needed, administrators can locate the cgroup path on the host and inspect the exact files there.

## 10. Checking cgroup v1

On cgroup v1 systems, the memory controller uses different filenames:

| File | Meaning |
|---|---|
| `memory.usage_in_bytes` | Accounted memory usage |
| `memory.limit_in_bytes` | Memory limit |
| `memory.max_usage_in_bytes` | Peak recorded memory usage |
| `memory.failcnt` | Count of times limit accounting hit the cap |
| `memory.oom_control` | OOM control status |
| `memory.stat` | Detailed memory statistics |

Example:

~~~bash
cat memory.usage_in_bytes
cat memory.limit_in_bytes
cat memory.failcnt
cat memory.oom_control
~~~

These files reside in the container's memory cgroup directory, not necessarily the current directory. An increasing `memory.failcnt` indicates the workload hit accounting limits; alone it does not prove a process was killed.

## 11. Distinguishing Cgroup OOM from Host OOM

A container hitting its own limit leaves evidence in its cgroup memory controller. Host-level OOM can affect multiple services and logs details in kernel logs.

| Indicator | Cgroup OOM | Host-Level OOM |
|---|---|---|
| Scope of shortage | Single cgroup or workload subtree | Entire host |
| Container `memory.events` | `oom`/`oom_kill` increments | May not increment if killed outside cgroup limit |
| `OOMKilled` in `inspect` | Usually `true` | Can be `true` if container process was killed by kernel |
| Kernel logs | Typically mentions memory cgroup | Typically logs global OOM and chosen victim task |
| Impact | Usually isolated to the workload | Can impact sibling containers and host services |

Host OOM cannot always be identified solely from `docker inspect`. You need kernel logs or node-level metrics.

## 12. Reading Kernel Logs and Docker Events

On systemd hosts:

~~~bash
sudo journalctl -k --since "30 minutes ago"
~~~

Filter OOM-related lines:

~~~bash
sudo journalctl -k --since "30 minutes ago" | grep -i -E 'oom|killed process|memory cgroup'
~~~

On some systems:

~~~bash
sudo dmesg -T | grep -i -E 'oom|killed process|memory cgroup'
~~~

Permissions and kernel hardening may restrict `dmesg`. Kernel logs can contain process names, PIDs, paths, or host details; share only reviewed relevant excerpts.

Check Docker events:

~~~bash
docker events --since 1h \
  --filter type=container \
  --filter container=CONTAINER
~~~

If an `oom` event appears, correlate its timestamp with `die`, `restart`, and kernel logs. Not every runtime version or configuration emits identical event types.

## 13. OOM Score and Victim Selection

When the host runs out of memory, the kernel OOM killer picks a victim using factors including memory footprint, recoverability, and OOM score adjustments. Even critical processes can be killed under severe memory exhaustion.

Host-side inspection:

~~~bash
cat /proc/<PID>/oom_score
cat /proc/<PID>/oom_score_adj
~~~

- `oom_score`: kernel-calculated score guiding OOM victim selection.
- `oom_score_adj`: relative priority adjustment; higher values make a process more likely to be killed, lower values reduce likelihood.

Never arbitrarily set extreme negative `oom_score_adj` values to shield one service; doing so shifts OOM risk onto other critical host processes. Inside containers, adjusting this value may be restricted depending on namespaces, capabilities, and runtime.

## 14. Causes of Abnormal Memory Growth

Memory usage can rise due to:

- Application memory leaks.
- Unbounded in-memory caches.
- Oversized requests or batches.
- Spikes in concurrent connections or workers.
- Buffers and queues backing up when downstream services slow down.
- Runtime heaps or garbage collectors needing extra headroom.
- Native allocations outside the managed heap visible to the app.
- Memory-mapped files or shared memory.
- Sidecars and helper processes sharing the container's memory budget.

A container can hit OOM even while runtime heap metrics appear low, because the memory cgroup accounts for all kernel-tracked memory pages. Always compare app metrics against cgroup usage and host metrics.

### Reading Trends Rather Than Single Points

Observe:

- Does memory grow steadily over time or spike suddenly?
- Does usage return to baseline after each request/batch?
- Do request counts, queue depths, or connections climb simultaneously?
- Did OOM begin after a deploy or when traffic passed a threshold?
- Are multiple replicas climbing together or just one?

Steady, non-returning growth points to leaks or unbounded caches. Load-correlated spikes point to concurrency, request sizes, and buffering.

## 15. CPU Throttling Differs from OOM

CPU limits throttle containers when they exhaust their quota within a period rather than directly killing processes.

Symptoms:

- CPU usage looks lower than expected while requests run slowly.
- Cgroup CPU throttling counters climb.
- Latency rises under higher concurrency.
- Processes keep running yet complete work slowly.

Under cgroup v2, inspect `cpu.stat`:

~~~bash
cat /sys/fs/cgroup/cpu.stat
~~~

Fields like `nr_periods`, `nr_throttled`, and `throttled_usec` measure throttling. Exact paths and counters depend on cgroup version.

Raising CPU limits improves latency when quotas are too tight, subject to host capacity and peer workloads. Never misdiagnose CPU throttling as OOM merely because health checks time out or responses lag.

## 16. Processes Killed or Failing to Spawn Due to PIDs Limits

Docker can cap tasks/processes per container via the `pids` controller:

~~~bash
docker run -d \
  --name worker \
  --pids-limit 256 \
  my-worker:1.0
~~~

Upon hitting the limit, spawning new processes or threads fails. Apps report `fork failed`, `resource temporarily unavailable`, or fail to create workers.

Under cgroup v2:

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

These show active tasks, the cap, and event counters if mounted and readable.

Distinguish `pids` cgroup limits from `RLIMIT_NPROC`:

- The `pids` controller caps tasks inside the cgroup.
- `RLIMIT_NPROC` applies per real UID on Linux and can span multiple processes sharing the same UID.

If an app fails to spawn threads, inspect both mechanisms and relevant host limits.

## 17. File Descriptor Limits and `EMFILE` Errors

A process cannot open new sockets or files after reaching `RLIMIT_NOFILE`, commonly throwing `EMFILE` (`Too many open files`).

Inspect inside the container:

~~~bash
cat /proc/1/limits
ls -1 /proc/1/fd | wc -l
~~~

If PID `1` is not the app process, find its actual PID and inspect `/proc/<PID>/limits` and `/proc/<PID>/fd`.

Check shell `ulimit`:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

Raising `nofile` may be warranted for high-connection servers, yet if the app leaks descriptors, raising the cap merely postpones failure. Check unclosed sockets/files, connection pools, and resource cleanup.

## 18. PID 1, Signals, and Container Stop Timeouts

Docker sends signals to the container's main process when stopping. By default, Docker sends `SIGTERM`, waits for the grace period, and then sends `SIGKILL` if the process has not exited.

Example:

~~~bash
docker stop --time 20 CONTAINER
~~~

The container gets up to 20 seconds to handle `SIGTERM` before Docker forcibly kills it.

### Why PID 1 Matters

PID 1 inside a container receives signals and reaps child processes. If an image uses shell form or a wrapper that fails to forward signals, the app misses `SIGTERM` and gets `SIGKILL` when the timeout expires.

Dockerfiles should use exec form:

~~~dockerfile
ENTRYPOINT ["/app/server"]
~~~

When a shell entrypoint script is needed, finish setup with `exec` to replace the shell with the app:

~~~sh
#!/bin/sh
set -e
prepare_runtime
exec /app/server
~~~

Applications should handle `SIGTERM`, stop accepting new work, drain or cancel in-flight tasks, and close resources within the grace period.

Exit code `137` after `docker stop` can mean the app failed to exit before the grace period ended. This is distinct from OOM; cross-check stop timestamps, signals, and `State.OOMKilled`.

## 19. Non-Resource Causes of Restart Loops

Before raising memory or CPU, check:

- Does the image tag/digest match the intended release?
- Are entrypoint and command valid?
- Are config files mounted at expected paths?
- Does the app's UID/GID have read permissions?
- Do secrets exist in the right format?
- Is the port already bound or bound to the wrong interface?
- Do dependencies have valid DNS and network routes?
- Did the app exit cleanly after finishing a one-shot task?
- Does the restart policy fit the workload type?

A migration or batch job may rightly exit with code `0`. Putting `restart: always` on a one-shot task causes the container to repeat its work unintentionally.

## 20. Restart Loop and OOM Diagnostic Workflow

Execute in order:

1. **Capture context:** service, container ID, image digest, timestamp, release, and symptoms.
2. **Identify state:** `running`, `exited`, `restarting`, or `unhealthy`.
3. **Read history:** exit code, `State.OOMKilled`, start/finish times, and restart count.
4. **Collect bounded logs:** review the latest startup and prior attempts with timestamps.
5. **Read events:** look for `die`, `kill`, `oom`, `restart`, and `health_status`.
6. **Check memory:** `docker stats`, memory limits, `memory.events`, or `memory.failcnt`.
7. **Check kernel logs:** `journalctl`/`dmesg` if permitted and host OOM is suspected.
8. **Check other resources:** CPU throttling, `pids`, `nofile`, disk, and network per symptoms.
9. **Check recent changes:** images, configs, secrets, dependencies, and resource limits.
10. **Form hypotheses:** list supporting and missing evidence.
11. **Test one controlled change:** rollback, add headroom, or fix root config.
12. **Verify recovery:** stable restart count, healthy status, clean logs, and resource headroom.

Never change multiple limits simultaneously, or you cannot tell which change fixed the incident.

## 21. Short-Term Mitigation vs. Long-Term Remediation

### If Memory Limit Is Too Low

- Measure peak memory under representative load.
- Compare against memory limit and host capacity.
- Raise the limit cautiously if host capacity permits.
- Tune concurrency, batch sizes, or caches.
- Monitor memory afterward.

### If There Is a Memory Leak

- Identify which memory grows: heap, native, cache, `mmap`, or buffers.
- Capture profiles or heap dumps in a protected environment.
- Locate unreleased objects or allocations.
- Fix the app and add metrics/regression tests.
- Never mask a leak solely by raising limits.

### If Host-Level OOM Occurs

- Identify affected processes/containers.
- Assess total node memory demand.
- Restore critical workloads in priority order.
- Shed load or move workloads to nodes with spare capacity.
- Tune scheduling, reservations, and capacity planning.
- Monitor host memory pressure and OOM events.

### If PIDs or `nofile` Exhaust

- Count tasks or file descriptors per PID/cgroup.
- Locate process/thread spawn loops or descriptor leaks.
- Tune concurrency and pools.
- Raise limits if valid workloads need capacity and the host can support it.
- Track task/FD counts over time.

### If PID 1 Mishandles Signals

- Fix `ENTRYPOINT`/`CMD` so signals reach the app.
- Implement graceful shutdown.
- Set stop grace period to match draining duration.
- Test `docker stop` and rolling replacements.

## 22. Compose Configuration for Resource-Limited Services

Example API service with memory, CPU, and PID limits alongside a restart policy:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:1.4.2
    restart: unless-stopped
    mem_limit: 1g
    cpus: 1.5
    pids_limit: 256
    stop_grace_period: 20s
~~~

Explanation:

- `mem_limit` caps container memory.
- `cpus` sets CPU quota per Compose/runtime configuration.
- `pids_limit` caps tasks/processes via cgroup.
- `stop_grace_period` gives the app time to handle `SIGTERM` before `SIGKILL`.
- `restart` defines behavior after process exit.

Choose limits from load metrics and host capacity. These settings do not replace observing usage, OOM events, and restart counts.

## 23. Avoiding Restart Storms

When many containers restart simultaneously, systems can suffer restart storms:

- Dependencies get overwhelmed by simultaneous client reconnects.
- Databases receive bursts of new connections.
- Logs spike rapidly and consume disk.
- CPUs burn on startup loops.
- Health checks and alerts fire nonstop.

Mitigations:

- Use appropriate restart policies and cap retries where workloads allow.
- Implement exponential backoff and jitter in app dependency retries.
- Avoid tight, unbounded retry loops.
- Configure proper readiness/startup checks.
- Limit startup concurrency.
- Avoid restarting all replicas simultaneously when rolling batches work.
- Monitor restart rates, not only `running` state.

Docker's restart policy applies its own backoff, yet apps must also pace dependency connection retries so two retry loops do not amplify into a storm.

## 24. Preserving Data During Investigation and Recovery

When a container enters a restart loop, avoid deleting containers, volumes, or images before collecting required evidence.

Safe sequence:

1. Record container ID, state, exit code, restart count, and timestamps.
2. Save logs across the relevant time window.
3. Record image digest and active resource limits.
4. Capture events and any OOM evidence.
5. Determine whether app data resides in a named volume, bind mount, or writable layer.
6. Back up critical data before replacements or migrations.
7. Execute rollback or recreate per procedure.
8. Verify data after service recovery.

Never run `docker compose down -v` or delete volumes as a routine diagnostic step; doing so can wipe database or state data needed for recovery and investigation.

When keeping an exited container for inspection, do not delete it before gathering logs, `inspect` metadata, and needed files. Remember the writable layer disappears when the container is removed.

## 25. Practical Walkthrough: API Container Continuously Restarting

Suppose an API service begins restarting after a traffic surge. Operators observe `503` responses and container exit code `137`.

### Step 1: Identify Container and Status

~~~bash
docker compose ps --all api
docker compose ps -q api
~~~

Record the container ID and image reference.

### Step 2: Inspect Lifecycle

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
~~~

If `OOMKilled` is `true`, that is strong evidence of container OOM. If `false`, do not conclude OOM from `137` alone; check signals and kernel evidence.

### Step 3: Collect Logs and Events

~~~bash
docker logs --since 30m --tail 300 --timestamps CONTAINER
docker events --since 30m --filter container=CONTAINER
~~~

Find the final log lines before exit and events near the same timestamp.

### Step 4: Check Memory and Cgroups

~~~bash
docker stats --no-stream CONTAINER
docker inspect --format 'oom={{.State.OOMKilled}}' CONTAINER
~~~

If the container is currently running, inspect `memory.current`, `memory.max`, and `memory.events` under cgroup v2. If stopped, inspect the host cgroup path or historical metrics.

### Step 5: Cross-Check Kernel Logs

~~~bash
sudo journalctl -k --since "30 minutes ago" | grep -i -E 'oom|killed process|memory cgroup'
~~~

Determine whether logs cite the container's memory cgroup or a global host OOM. Share only relevant reviewed excerpts rather than entire kernel logs.

### Step 6: Test the Hypothesis

If memory usage climbs near the limit and `memory.events` shows `oom_kill` increasing, the cgroup OOM hypothesis is supported. If kernel logs record a global OOM affecting multiple services, investigate overall host capacity.

Without OOM evidence, check for `SIGKILL` from `stop`, stop timeouts, supervisors, or external processes.

### Step 7: Remediate and Verify

Test rolling back the image or adjusting memory/concurrency based on evidence-backed hypotheses. After the change, monitor:

- Did `RestartCount` stop climbing?
- Does the container stay `running`?
- Does the health check report `healthy`?
- Does memory usage maintain headroom?
- Have latency and error rates returned to normal?
- Are dependencies free of reconnect storms?

Do not declare victory after one clean start; observe across a representative load window.

## 26. Knowledge Check

Explain or walk through these scenarios:

1. A container's restart count is rising while `State.OOMKilled` is `false`. Which evidence should you check?
2. Why is exit code `137` insufficient to prove OOM?
3. A container turns `unhealthy` while still `running`. How does this differ from a restart loop?
4. Distinguish memory cgroup OOM from host-level global OOM.
5. `memory.events` shows `oom_kill` incrementing. Which details should you correlate to identify the container and timestamp?
6. Why might `docker stats` after a container stops fail to show prior peak memory?
7. An app fails to spawn workers with `resource temporarily unavailable`. How should you check `pids` limit and `RLIMIT_NPROC`?
8. An app reports `EMFILE`. Why might raising `nofile` alone not fix the underlying problem?
9. `docker stop` exits with `137`. How do you determine whether the app failed to handle `SIGTERM` in time?
10. Why does CPU throttling typically cause slowness rather than directly killing processes?
11. A Compose service uses `restart: always` yet is actually a one-shot batch job. What can happen?
12. When fixing a restart loop, why preserve container metadata and volumes before recreating?

## 27. Key Takeaways

- A restart loop is a symptom of repeated process exits; find why the process exits.
- Restart policies govern restarts after process exit; an `unhealthy` health check does not auto-restart standalone Docker containers.
- Exit code `137` usually means `SIGKILL`, yet does not prove OOM by itself.
- Verify OOM using `State.OOMKilled`, cgroup memory events, Docker events, and kernel logs.
- Distinguish memory cgroup OOM from host-level global OOM.
- Use `docker stats` alongside historical metrics for memory, CPU, and PIDs; one snapshot is insufficient.
- `pids` limits, `RLIMIT_NPROC`, and `RLIMIT_NOFILE` have different scopes and can block process creation or file opens.
- CPU throttling degrades performance; OOM kills and `SIGKILL` terminate processes directly.
- PID 1 must handle signals cleanly; use exec form or `exec` in entrypoints and implement graceful shutdown.
- Gather evidence before recreating or removing containers; protect volumes and app data.
- Remediate from evidence-backed hypotheses, changing one variable at a time and verifying under representative load.
