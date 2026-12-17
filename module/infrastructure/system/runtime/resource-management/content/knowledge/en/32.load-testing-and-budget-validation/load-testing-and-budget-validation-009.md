# Testing CPU Starvation, Memory Pressure, Descriptor Exhaustion, and Disk Exhaustion

## 1. Objectives of Resource Exhaustion Testing

A service may run normally under average load yet fail when a single resource approaches its limit. Contended CPU forces runnable threads to wait; memory pressure triggers frequent GC or kernel page reclamation; exhausted file descriptors prevent new sockets and files from opening; full filesystems cause log, upload, or write operations to fail.

Resource exhaustion testing proactively applies controlled pressure to verify four things:

1. How the application behaves when a resource nears or hits its limit.
2. Whether metrics, logs, traces, and alerts accurately identify the type of pressure.
3. Whether admission control, timeouts, backpressure, and graceful degradation protect critical functionality.
4. Whether the application recovers and releases resources according to their lifecycle once pressure is removed.

The goal is not to kill the system. The goal is to find safe operating thresholds, verify behavior under resource scarcity, and catch cleanup bugs before incidents happen in production.

This lesson focuses on CPU starvation, memory pressure, file descriptor exhaustion, and disk exhaustion. Tests must run in isolated environments with quotas, time limits, and pre-prepared stop/cleanup procedures.

## 2. Scope and Safety Principles

### 2.1. Choosing the Test Environment

Preference order:

- Local containers or disposable VMs with resource limits.
- Staging with synthetic traffic, dedicated dependencies, and provisioned capacity.
- A small canary with a scheduled test window, on-call operator, and clear rollback.

Never intentionally exhaust CPU, memory, descriptors, or disk on shared production hosts. Never write test files to the root filesystem, live log directories, real data volumes, or mounts shared with other workloads.

Each test requires an owner and test window, clearly identified target process/container/volume, maximum CPU/memory/FD/disk quotas, duration and stop conditions, cleanup commands, dashboards with an active observer, and confirmation that no real business data is affected.

### 2.2. Setting a Safety Envelope

Before running, define stop thresholds. Example:

| Signal | Illustrative stop condition |
|---|---|
| User impact | Error rate or p99 crosses test threshold for 2 consecutive windows |
| CPU | Prolonged throttling or CPU starvation affecting other workloads |
| Memory | Cgroup memory headroom below 15–20% or sharp PSI increase |
| OOM | Any OOM kill outside the test process |
| File descriptors | Other processes fail open/accept or FD usage exceeds test threshold |
| Disk | Volume below 10% free or write failures outside the test |
| Dependencies | Database, broker, or downstream latency crosses safety threshold |

Thresholds are examples and must be calibrated to actual SLOs and quotas. Stop earlier if out-of-scope impact is detected.

### 2.3. Preparing Stop Commands and Cleanup

Set timeouts on load/stress processes. Record PIDs/container IDs and mount paths. For test files, create them inside a dedicated directory on the test volume and delete them in a trap/finalizer. For descriptors, track handles in a list and close them in `finally`. For memory, stop the allocator before hitting hard limits.

If a test tool is killed abruptly, know which process still owns resources and whether leftover files must be removed. Cleanup is part of the test, not an optional afterthought.

### 2.4. Do Not Confuse the Test Process with the Target Process

If a stress tool runs inside the same container/cgroup as the application, quotas and memory limits apply to the combined group of processes. If it runs in a separate container, it may not apply pressure to the application's cgroup unless both containers share a parent/pod cgroup or compete for node resources.

Explicitly record whether the generator/stress tool sits in the same cgroup, the same pod, or another host. To test how the application reacts under limits, replicate the exact target topology.

## 3. Establishing a Baseline and Representative Workload

Before applying pressure, run normal load and record a baseline. Measure at minimum:

- Request rate, concurrency, p50/p95/p99 latency, and error rate.
- CPU usage, CPU quota, throttled periods/time, and run queue.
- Heap used, after-GC occupancy, allocation rate, and GC pauses.
- Process RSS, cgroup `memory.current`/limit, memory PSI, and OOM events.
- Thread count, `pids.current`/max, and thread creation errors.
- FD count, soft/hard limits, and distribution by descriptor type.
- Socket counts/states and connection acquisition latency.
- Disk free bytes, free inodes, write latency, and filesystem errors.
- Queue depth/age, executor active workers, and rejected tasks.
- Downstream latency, connection pool waiters, and retry rate.

Run at least one interactive workload and one background workload if the system has both. Keep request mix, payload sizes, and concurrency close to real traffic. Hitting only a lightweight health endpoint produces unrepresentative results.

Save baselines per pod/container and across the fleet. A single instance can saturate while fleet-wide averages still look low.

## 4. Designing Phased Tests

A resource exhaustion test should have distinct phases:

1. **Baseline**: normal load, confirming stable metrics.
2. **Ramp-up**: gradually increase one variable to find pressure onset.
3. **Hold**: maintain the selected level long enough to observe trends.
4. **Stress boundary**: approach the limit without crossing the safety envelope.
5. **Mitigation**: reduce load or enable protection mechanisms to verify effectiveness.
6. **Recovery**: stop generators, watch queues drain and resources release.
7. **Verification**: confirm metrics return to baseline with no lingering leaks.

Change one primary variable at a time. Simultaneously raising CPU load, memory allocations, and disk writes makes it difficult to attribute symptoms. Combined chaos scenarios can be run in a separate test after each resource is understood individually.

Use short durations first, then extend gradually. Never run an unbounded long test just to probe limits.

## 5. Testing CPU Starvation

### 5.1. CPU Saturation vs. CPU Starvation

CPU saturation means CPU demand approaches or exceeds provisioned capacity. CPU starvation occurs when some threads/tasks do not receive enough CPU time to make timely progress even though they have runnable work.

In containers, CPU quota limits CPU time per period; cpusets restrict which CPUs tasks may run on; CPU weights/shares govern relative allocation under contention. Usage plateauing near quota alongside rising throttling is strong evidence of quota pressure.

High CPU usage alone does not prove starvation. Inspect runnable queues, scheduling delay, throttling, request latency, and CPU profiles.

### 5.2. Preparing CPU Limits

Run the service in a container with a known CPU limit, e.g., 1 CPU. Verify the actual quota/cpuset from cgroups, since runtime and ancestor configurations can impose additional bounds.

Use a CPU burner in the same test cgroup to induce contention. When using `stress-ng`, explicitly bound workers and duration:

    timeout 45s stress-ng --cpu 2 --cpu-load 100 --timeout 40s --metrics-brief

The command above is an example for a test container with a low CPU quota and no other workloads. Never run it on shared hosts. If `stress-ng` is unavailable, use a CPU-bound test workload with a bounded worker count and explicit duration.

### 5.3. Test Scenario

- Run the request workload at baseline level.
- Start the CPU burner in the same cgroup.
- Step up worker count or CPU load percentage gradually.
- Hold each level briefly to observe behavior.
- Stop the burner when p99/errors/throttling reach safety thresholds.
- Repeat with background workers concurrency-capped to verify request CPU capacity remains protected.

To test the application's own CPU quota, place the load generator on another host and the burner inside the application's cgroup. To test node contention, run competing workloads with their own quotas in a lab environment and observe node-level CPU pressure.

### 5.4. Expected Metrics and Signals

| Metric | Signal as CPU pressure increases |
|---|---|
| CPU usage | Approaches quota or cpuset capacity |
| Throttled periods/time | Deltas increase in cgroup |
| Runnable threads/run queue | Work waiting to be scheduled |
| CPU PSI | Time tasks stall waiting for CPU if PSI is supported |
| Request latency | p95/p99 climb while throughput does not scale proportionally |
| Executor queue age | Climbs as workers fail to keep up |
| GC duration | May climb if GC threads are also CPU-starved |
| CPU profile | Shows which stacks consume CPU |

Do not interpret throttled-period ratios as a percentage of CPU lost. Read `cpu.stat` deltas, throttled time, CPU usage, and latency together.

### 5.5. Pass/Fail Criteria

Pass when CPU pressure is detected before SLOs collapse severely, background concurrency or rates throttle down when needed, critical requests retain reserved capacity, queues/rejections stay bounded, and after stopping the burner throttling and latency return to baseline.

Fail if request p99 spikes without alerts, runnable threads starve for prolonged periods, or mitigation causes unbounded queue/backlog growth.

## 6. Testing Memory Pressure

### 6.1. Heap Exhaustion vs. Container Memory Pressure

Heap exhaustion occurs when the JVM cannot allocate objects on the heap under its collector/configuration. Container memory pressure occurs when total memory charged to the cgroup nears its limit. These two conditions are distinct.

A container must also hold metaspace, code cache, thread stacks, direct buffers, JNI/native allocations, mapped pages, page cache, and some kernel memory. The heap can still have free space while the container is OOM-killed.

Conversely, a test that merely fills Java heap until `OutOfMemoryError` does not necessarily validate native memory or cgroup accounting.

### 6.2. Choosing the Type of Pressure to Test

- **Allocation churn**: allocate many short-lived objects to test GC frequency/pauses and CPU.
- **Retained heap**: retain objects in bounded collections/caches to test live set and behavior near `Xmx`.
- **Direct/native pressure**: allocate bounded direct buffers or native memory and monitor RSS and cgroup usage.
- **Page-cache pressure**: read/write files on a test volume to observe file-backed memory and reclaim.
- **Cgroup pressure**: push total test-container memory toward `high`/`max` thresholds to observe reclaim, PSI, and OOM handling.

Each type requires its own test and explicit bounds. Never rely on a single heap-allocation test to prove all memory pressure modes are handled.

### 6.3. Container Memory Pressure Scenario

Suppose a test container has a 512 MiB memory limit. A test can use `stress-ng` with a fixed allocation below the limit—such as 256 MiB—for a short duration:

    timeout 35s stress-ng --vm 1 --vm-bytes 256M --vm-keep --timeout 30s --metrics-brief

Run this only when the container truly has a 512 MiB limit, no other process consumes the headroom, and `stress-ng` is verified to run inside that cgroup. 256 MiB is illustrative; derive the value from your memory budget while preserving headroom for the JVM, test tool, and OS.

Before choosing an allocation size, apply the budget:

\[
M_{\text{baseline}} + M_{\text{injection}} + M_{\text{headroom}} < M_{\text{limit}}
\]

Baseline must include the application, sidecars/processes sharing the cgroup, and the test tool. If the projected sum exceeds the limit or leaves insufficient headroom for bursts/cleanup, lower `M_injection` or run inside a separate test container. Never choose memory injection as a blind fixed percentage of the memory limit while ignoring baseline.

Never use host memory percentages to deduce safe limits inside a container. Verify `memory.current`, `memory.max`, `memory.high`, and ancestor limits before running.

### 6.4. Testing JVM Heap Separately

To validate GC and heap budgets, run an isolated test process with a small `Xmx`, retain objects incrementally, and stop before hitting unintended OOMs. Record heap used, after-GC occupancy, allocation rate, pauses, and Full GC counts.

If the objective is to test how the application handles `OutOfMemoryError`, do so only in disposable processes/containers and never assume the JVM can keep operating reliably after OOM. Many applications require a process restart after certain OOMs because runtime state may no longer be trustworthy.

### 6.5. Monitoring Memory Pressure

| Metric | Meaning |
|---|---|
| Heap used/after-GC | Heap utilization and approximate live set |
| Allocation rate | Object creation rate |
| GC pause/frequency | Reclamation cost |
| RSS | Process resident memory |
| `memory.current`/`max` | Cgroup memory in use and hard limit |
| `memory.high`/`events` | Reclaim/throttling and threshold-crossing event counts |
| `memory.pressure` | Memory PSI stalls if supported |
| Direct buffer pool | Direct memory via `BufferPoolMXBean` |
| Thread count | Thread stack/native footprint can grow with threads |
| OOM kill counter | Proof cgroup/kernel killed a process |

Take deltas of `memory.events`. Do not treat a non-zero counter left over from an earlier run as a fresh OOM.

### 6.6. Pass/Fail Criteria

Pass when low memory headroom triggers early alerts, admission control throttles load, caches/queues stay bounded, the application rejects or defers new work cleanly, and resources are released after the test.

Fail if the container OOMs before any alert fires, heap stays flat while RSS climbs unmonitored, or memory fails to trend downward as expected after the generator stops.

## 7. Testing File Descriptor Exhaustion

### 7.1. FDs Are a Per-Process Resource

A file descriptor (FD) is an integer handle a process uses for files, sockets, pipes, eventfds, and other resources. On Linux, limits typically include per-process soft/hard `RLIMIT_NOFILE` alongside system-wide file table limits.

When a process hits its soft limit, `open`/`accept`/`socket` calls can fail with `EMFILE` (Too many open files). `ENFILE` typically indicates the system-wide file table is exhausted. Distinguish the two errors because their scope and remedies differ.

### 7.2. Preparing the Test

Use a child process in a lab container, set a low soft limit, and open handles up to a small cap. Bash example:

    (
      ulimit -n 64
      python3 - <<'PY'
    import os
    handles = []
    try:
        for _ in range(128):
            try:
                handles.append(os.open("/dev/null", os.O_RDONLY))
            except OSError as error:
                print("open failed:", error)
                break
        print("opened descriptors:", len(handles))
    finally:
        for handle in handles:
            os.close(handle)
    PY
    )

This is a Linux/Bash example with Python 3. The child process inherits the low FD limit; fewer than 64 handles may succeed because the runtime already holds several descriptors. Never run on production operational shells; use test containers and confirm every handle closes.

The snippet above only exhausts FDs of the Python child process; it does not alter the limit of an already-running JVM process. To test the application's real code paths, launch a test instance with the inherited limit—e.g., setting `ulimit` in the container entrypoint before `exec`ing the JVM. Never modify the `RLIMIT` of a running production process. You can create a test Java worker opening files/sockets in a capped loop, keeping handles in a list, and closing all of them in `finally`. Use only temporary files or test endpoints—never open connections to live business systems.

### 7.3. Application Scenario

- Record baseline FD count and `RLIMIT_NOFILE`.
- Open a bounded set of test sockets/files.
- Increase open handle count incrementally.
- Send requests that require opening new files or sockets.
- Observe `EMFILE`, accept failures, connection errors, and logs.
- Stop the generator, close handles, and confirm FD count drops.
- Repeat cycles to check for leaks: verify whether FD count returns to baseline after each round.

An FD leak typically shows descriptor counts climbing over time without dropping after operations complete. A high yet steady FD count below the limit does not by itself prove a leak.

### 7.4. Metrics and Pass/Fail Criteria

Monitor process FD count, soft/hard limits, socket counts by state, open/close rates, accept errors, and connection pool errors.

Pass when alerts fire before hitting the limit, the application returns controlled errors or rejects new work, FDs close upon cancellation/shutdown, and counts return to baseline.

Fail if the request path cannot write logs or close sockets due to FD exhaustion, health checks fail unexpectedly, or FD count keeps rising after the generator stops.

## 8. Testing Disk Exhaustion

### 8.1. Block Capacity and Inode Capacity

Filesystems have at least two capacity dimensions to test:

- **Data blocks**: byte space for storing file contents.
- **Inodes**: metadata entries required to create files.

A disk can still have ample free bytes yet run out of inodes from creating too many small files. Conversely, a single huge file can exhaust blocks while plenty of inodes remain.

Monitor the actual filesystem mount the application writes to, user/project/container quotas, and orchestrator ephemeral storage limits. Free space on the host does not guarantee free space in the target volume/container.

### 8.2. Test Only on a Dedicated Quota-Bounded Volume

Create a dedicated test filesystem/volume with a small quota, never mounted onto production data directories. For example, a 64 MiB test volume: create a 56 MiB file first, then attempt another 16 MiB to observe `ENOSPC`:

    set -e
    TEST_ROOT=/mnt/test-quota
    test -d "$TEST_ROOT" || exit 1
    test "$(realpath "$TEST_ROOT")" = "/mnt/test-quota" || exit 1
    test "$(findmnt -n -o TARGET -T "$TEST_ROOT")" = "$TEST_ROOT" || exit 1
    TEST_DIR=$(mktemp -d "$TEST_ROOT/exhaustion.XXXXXX")
    trap 'rm -rf "$TEST_DIR"' EXIT
    dd if=/dev/zero of="$TEST_DIR/fill-a.bin" bs=1M count=56 conv=fsync
    dd if=/dev/zero of="$TEST_DIR/fill-b.bin" bs=1M count=16 conv=fsync

The second command is expected to fail or write partially once volume quota runs out. Run only on a verified quota-bounded test filesystem; never replace `TEST_ROOT` with `/`, `/var/log`, or real data volumes. Verify `realpath` and mountpoint of `TEST_ROOT` before running, because a matching directory name alone does not guarantee the underlying filesystem is the test volume. `mktemp` creates a unique directory per run; `trap` removes only that created directory when the shell exits. After the test, still verify space and inodes were reclaimed.

Where supported by the filesystem, `fallocate` can preallocate blocks faster, though semantics depend on filesystem and quota behavior. Do not use sparse files to claim blocks were actually consumed.

### 8.3. Testing Inode Exhaustion

On a test volume with a low inode quota, create a capped number of small files and observe file-creation errors. Stop before impacting any other filesystem. Afterward, delete all files and confirm inode usage returns to baseline.

Never create millions of files on shared filesystems to simulate inode exhaustion. Use capped loops and explicit quotas.

### 8.4. Application Scenario

- Record baseline free bytes, free inodes, and mount path.
- Write test files close to the quota limit.
- Call endpoints that write uploads, exports, or logs to the test volume.
- Observe `ENOSPC`, short writes, flush/fsync errors, and retries.
- Stop the generator and delete test files.
- Confirm the application handles write errors, leaves no orphan temp files/FDs, and can write again once space recovers.

Some APIs surface errors only on `flush`/`close` rather than on the first `write`. Tests must check `close`/`fsync` and file integrity.

### 8.5. Pass/Fail Criteria

Pass when low space/inode alerts trigger before exhaustion, the application rejects uploads/exports with clear errors, temp files are cleaned up, committed data is not corrupted, and writing recovers after cleanup.

Fail if logs or journals fill the volume and prevent investigation, temp files persist indefinitely, the application reports success despite truncated writes, or the service fails to recover after disk space is freed.

## 9. Test Matrix for Four Resource Types

| Resource | Pressure mechanism | Verification metrics | Behavior to check |
|---|---|---|---|
| CPU | Burner with duration/worker cap in test cgroup | Usage, throttling, run queue, CPU PSI | Cap concurrency, preserve request capacity |
| Memory | Bounded allocation in memory-limited container | RSS, `memory.current`/`high`/`events`, GC, PSI | Backpressure, cache/queue caps, cleanup |
| File descriptors | Child process with low `RLIMIT_NOFILE` | FD count/limit, `EMFILE`, socket states | Close handles, controlled rejection, recovery |
| Disk blocks | File writes inside quota-bounded test volume | Free bytes, write latency, `ENOSPC` | Temp cleanup, safe write failure |
| Disk inodes | Small files inside inode-quota volume | Free inodes, create errors | Clean up files, avoid retry storms |

Do not bundle all tests into one run from the start. Validate each resource individually first, then run combined scenarios such as CPU pressure plus disk I/O or memory pressure plus FD churn.

## 10. Observing and Correlating Metrics

### 10.1. Using Metrics at the Right Scope

| Scope | CPU | Memory | Descriptors/disk |
|---|---|---|---|
| JVM | CPU time/threads/GC | Heap, pools, direct buffers | Few direct FD/disk metrics |
| Process | CPU seconds, runnable state | RSS, virtual memory | FD count, open files |
| cgroup/container | `cpu.stat`, quota, PSI | `memory.current`/`max`/`events` | PIDs, I/O stats, ephemeral storage |
| Host/filesystem | CPU contention | RAM pressure | Filesystem blocks/inodes, device latency |

Explicitly note whether a metric belongs to process, container, or host. The same value can carry different meanings depending on scope.

### 10.2. Event Timeline

Record milestones:

1. Test generator starts.
2. Resource usage begins climbing.
3. First pressure/limit metric appears.
4. Application latency/errors change.
5. Alerts fire.
6. Mitigation or test stop triggers.
7. Resources are released.
8. Queues/backlogs and service return to baseline.

Metric scrapes may not pinpoint the exact instant an event occurred. If the sampling interval is 15 seconds, report milestones as intervals rather than fabricating single-second precision.

### 10.3. Distinguishing Pressure from Symptoms

- High CPU usage is utilization; throttling/runnable wait demonstrates scheduling pressure.
- High heap used is a gauge; rising after-GC live set or allocation stalls indicate reclaim pressure.
- High FD count is utilization; `EMFILE`/accept failures confirm the limit was hit.
- Low free disk is headroom; `ENOSPC` or inode exhaustion confirms operations were rejected.

Combine capacity, demand, and pressure signals before declaring a resource saturated.

## 11. Verifying Protection Mechanisms and Graceful Degradation

For each pressure type, verify the application has appropriate defenses:

| Pressure | Protection mechanisms to verify |
|---|---|
| CPU | Background concurrency limits, rate limits, prioritizing critical requests |
| Memory | Bounded queues, max payloads, byte budgets, streaming, cache eviction |
| FDs | Bounded pools, lifecycle-proper closes, acquisition timeouts, rejecting new connections |
| Disk | Quotas, log rotation, temp cleanup, upload/export caps, disk reserves |

Check behavior as resources approach thresholds before hard errors happen. Applications should shed load or reject non-essential work rather than waiting for the kernel or JVM to force termination.

Never retry `EMFILE`/`ENOSPC`/`OOM` errors continuously. Retries make sense only when resources can be freed and with backoff/deadlines. Otherwise, retries amplify queue, log, and disk pressure.

## 12. Verifying Recovery and Cleanup

After stopping the generator, do not merely confirm the process is still alive. Verify CPU throttling and runnable wait return to baseline; `memory.current`/RSS drops as expected; caches stay within budget; GC stops thrashing; FD counts drop; disk bytes/inodes are reclaimed; temp files and partial uploads are handled; executor queues, retry queues, and broker backlogs drain; connection pools/downstream show no abnormal waiters; and readiness/health return to normal.

Some memory allocators retain allocated arenas for reuse, so RSS may not immediately return to initial levels. Distinguish intentional retained memory from leaks using heap/native metrics, allocator stats, and trends across cycles.

## 13. End-to-End Test Scenario Example

An upload API runs in a container with a 1-core CPU limit, 512 MiB memory limit, 128 process FD limit, and a 64 MiB test upload volume quota.

The scenario runs in isolated staging:

1. Send small upload traffic at baseline for 2 minutes.
2. Run a CPU burner for at most 30 seconds in the same cgroup; observe p99 and throttling.
3. Stop the burner and wait for full service recovery.
4. Apply bounded memory pressure at an approved level preserving headroom for JVM and test tool; observe GC, RSS, and cgroup events.
5. Stop the memory generator and confirm memory pressure subsides.
6. Run a child process with low `RLIMIT_NOFILE`, open descriptors up to cap, and attempt a file/socket open in the test application.
7. Close all descriptors and confirm FD count recovers.
8. Write files into the quota volume near threshold, then attempt an upload exceeding remaining space to verify `ENOSPC` handling.
9. Delete test files, check block/inode usage, and retry a small upload.
10. Cross-check timelines, alerts, and recovery across all phases.

Do not run phases in parallel on the first pass. Once each resource passes individually, you can run a combined scenario to uncover cross-resource interactions.

## 14. Result Reporting and Acceptance Criteria

Each test should record:

| Field | Content |
|---|---|
| Test ID | Unique scenario identifier |
| Environment | Cluster, namespace, pod/container, node |
| Resource limits | CPU, memory, FD, disk/inode quotas |
| Workload | Request mix, concurrency, payloads, and duration |
| Baseline | Pre-test metrics |
| Injection | Tool/command, worker count, byte cap, duration |
| First pressure | First pressure metric and timestamp/interval |
| User impact | Latency, errors, throughput |
| Protection | Backpressure, rejections, timeouts, circuit breakers |
| Recovery | Time for resources and service to return to baseline |
| Cleanup | Any leftover FDs/files/temp/buffers/queues |
| Result | Pass, fail, or inconclusive |
| Evidence | Dashboard queries, logs, traces, events, and command output |

A test is marked pass only with evidence covering pressure detection, protective behavior, and recovery. If the generator failed to induce the planned pressure, the result is inconclusive—not pass.

## 15. Common Pitfalls in Exhaustion Testing

| Mistake | Consequence | Remedy |
|---|---|---|
| Running stress on shared hosts | Disrupts out-of-scope workloads | Use disposable VMs/containers with quotas |
| Looking only at CPU usage | Misses throttling and run queues | Read cgroup `cpu.stat`/PSI and latency |
| Using host memory to size allocations | Can OOM the container early | Calculate from cgroup limit and headroom |
| Treating heap OOM as container OOM | Misdiagnoses memory layer | Cross-check heap, RSS, and cgroup events |
| Raising host-wide FD limits to test | Affects other processes | Lower limit on a child process |
| Opening FDs without caps/cleanup | Exhausts lab or host resources | Cap handle counts and close in `finally` |
| Writing test files to root filesystem | Can break nodes/other containers | Use dedicated quota-bounded test volumes |
| Testing blocks only, ignoring inodes | Misses small-file creation failures | Test both blocks and inodes |
| Checking only `write()`, skipping `close`/`fsync` | Misses delayed write errors | Verify flush, fsync, and close |
| Stopping generator without checking recovery | Misses leaks or backlogs | Monitor until metrics stabilize |
| Running multiple injections simultaneously | Cannot isolate root cause | Test each resource first |
| Treating silence (no alerts) as pass | Monitoring may not be scraping metrics | Validate metrics, rules, and alert pipelines separately |

## 16. Pre-Run Checklist

- [ ] Identify owner, schedule, and test environment.
- [ ] Confirm target process/container/cgroup/volume.
- [ ] Verify CPU, memory, FD, block, and inode limits.
- [ ] Choose representative workload and record baseline.
- [ ] Configure safety envelope and automatic stop conditions.
- [ ] Set timeouts on every stress generator.
- [ ] Prepare cleanup for descriptors, files, buffers, and processes.
- [ ] Confirm dashboards show metrics at the right scope.
- [ ] Assign observer monitoring alerts and dependencies.
- [ ] Test each resource individually before combined scenarios.
- [ ] Record first pressure, user impact, and recovery timeline.
- [ ] Confirm no leftover test artifacts after the run.
- [ ] Mark inconclusive if target pressure was not achieved.

## 17. Conclusion

Testing CPU starvation, memory pressure, descriptor exhaustion, and disk exhaustion confirms that applications respond properly as runtime budgets approach limits. Each resource requires dedicated tests and metrics: CPU needs quota/throttling and scheduling evidence; memory needs heap, RSS, and cgroup pressure; descriptors need process limits and `EMFILE`; disk needs block/inode quotas and `ENOSPC`.

A repeatable process requires:

1. Running in isolated environments with quotas and bounded duration.
2. Measuring baseline before applying pressure.
3. Inducing pressure one resource at a time and stepping up in a controlled manner.
4. Observing capacity, demand, pressure, and user impact.
5. Verifying backpressure, rejection, timeouts, and graceful degradation.
6. Stopping generators, cleaning up all handles/files, and verifying recovery.
7. Archiving timelines, metrics, logs, results, and any unvalidated bounds.

A test succeeds when the system detects pressure early enough, protects critical functionality, rejects excess work cleanly, and recovers once resources are freed. Every conclusion must remain tied to the specific quotas, workload, and environment tested.
