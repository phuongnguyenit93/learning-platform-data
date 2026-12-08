# Reading Process, Thread, CPU, and Run Queue States

When a program is slow, the first question is usually: is the CPU busy computing, are threads waiting, or is the process stalled on I/O? Tools like `ps`, `top`, `vmstat`, and `pidstat` provide snapshots of process states, CPU usage, and runnable task counts. However, each metric reflects a different aspect. 90% CPU does not automatically mean the system is overloaded; a high load average does not automatically mean the CPU is running at full capacity.

In an operating system, a process is an execution environment with resources and an address space; a thread is the execution unit scheduled onto a CPU by the scheduler. Each task's state shows whether it is running, runnable, sleeping on an event, blocked, or terminated. Combining that state with CPU time, run queues, context switches, and system counters helps pinpoint the cause of latency.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects processes, threads, the scheduler, CPU, and system observability. We will read task states on Linux, distinguish CPU utilization from load average, observe run queues and context switches, and walk through a repeatable diagnostic workflow.

## 1. Processes and Threads from the OS Perspective

A **process** is a running instance of a program, typically with its own virtual address space, management metadata, resource permissions, and one or more threads. A process can own file descriptors, memory regions, signals, security credentials, and other resources.

A **thread** is a flow of execution inside a process. Threads of the same process generally share an address space and many process resources, while each thread has its own stack, registers, program counter, and scheduling state. Therefore, a multi-threaded process can run multiple threads concurrently across multiple cores.

On Linux, the kernel schedules tasks. Each thread is a separate task with a thread ID (TID); the group of threads belonging to one process shares a thread-group ID (TGID), commonly displayed as the process's PID. The main thread typically has a TID equal to its TGID. Tools may display process PIDs, thread TIDs, or both depending on options.

```mermaid
flowchart TD
    P["Process: PID / TGID"] --> A["Thread A: TID A"]
    P --> B["Thread B: TID B"]
    P --> C["Thread C: TID C"]
    P --- M["Shared address space and resources"]
    A --> S["Scheduler picks runnable tasks"]
    B --> S
    C --> S
```

When inspecting the CPU usage of a multi-threaded process, looking at a single PID line can hide one thread saturating a core or many threads waiting. Check both process-level and thread-level views.

## 2. Process and Thread States on Linux

A task changes state throughout its lifecycle. Common states displayed by `ps` and `top` include:

| Symbol | Common Name | Meaning |
|---|---|---|
| `R` | Running / Runnable | Executing on a CPU or ready to run and waiting to be picked by the scheduler |
| `S` | Interruptible sleep | Sleeping on an event; typically woken by a signal or expected event |
| `D` | Uninterruptible sleep | Waiting in a state that cannot be interrupted normally, often related to I/O or a kernel resource |
| `T` | Stopped | Stopped, typically via job control or a stop signal |
| `t` | Tracing stop | Paused for tracing or debugging |
| `Z` | Zombie | Terminated, but its entry remains so the parent can collect its exit status via `wait()` |
| `X` | Dead | Very brief termination state, rarely observed |

### R — Running or Runnable

`R` does not mean the task is necessarily executing on a CPU at the exact instant of observation. On Linux, the runnable state includes both tasks currently on a CPU and tasks ready to run but waiting their turn. Thus, many `R` tasks on a machine with few CPUs indicate CPU contention.

### S — Interruptible Sleep

A task in state `S` is usually waiting for a timer, socket, pipe, condition variable, or another event. This is normal for event-driven programs or applications waiting for user input. Many `S` tasks alone do not indicate an error.

### D — Uninterruptible Sleep

`D` tasks are typically waiting for I/O completion or a kernel operation. If many tasks stay in `D` for extended periods, inspect storage, filesystems, devices, NFS, or related I/O paths. However, `D` does not prove a physical disk has failed; a task might be waiting on another kernel resource. Do not jump to conclusions from the state letter alone.

### Z — Zombie

A zombie is a child process that has finished executing, but whose parent process has not yet called `wait()` or an equivalent syscall to collect its exit status. A zombie no longer runs and consumes virtually no CPU; it holds an entry in the process table. An occasional short-lived zombie can be normal. Accumulating zombies indicates the parent is failing to reap child statuses or has lifecycle issues.

You cannot “kill” a zombie to terminate it again because it has already terminated. Handle the parent process so it reaps the exit status; if the parent dies, child processes are normally reparented to a system process responsible for reaping them.

## 3. Reading States with `ps`

`ps` provides a snapshot of processes at the moment the command runs. A useful query to inspect PID, parent PID, state, nice value, priority, CPU, runtime, and command name:

```bash
ps -eo pid,ppid,stat,ni,pri,psr,%cpu,%mem,etime,comm --sort=-%cpu
```

Meaning of key columns:

| Column | Meaning |
|---|---|
| `PID` | Process ID displayed for the process or task depending on listing options |
| `PPID` | Parent process PID |
| `STAT` | State and additional flags |
| `NI` | Nice value, influencing the priority weight of normal tasks |
| `PRI` | Scheduler priority value formatted by the tool/kernel |
| `PSR` | Logical CPU the task last ran on or is currently recorded on |
| `%CPU` | CPU percentage according to `ps`'s calculation and time interval |
| `%MEM` | Ratio of resident RAM to total RAM as calculated by `ps` |
| `ETIME` | Elapsed wall-clock time since the task started |
| `COMM` | Short command name |

To view the full command string, use `args`:

```bash
ps -eo pid,ppid,stat,%cpu,%mem,etime,args --sort=-%cpu
```

### Reading the STAT Column

The first character is usually the primary state (`R`, `S`, `D`, `T`, `t`, `Z`, `X`). Subsequent characters can indicate flags such as multi-threaded, foreground process group, or session leader. Specific meanings of secondary flags are documented in `man ps` on the target system.

Filter tasks in state `D` or `Z`:

```bash
ps -eo pid,ppid,stat,wchan:28,etime,comm | awk '$3 ~ /^D/ || $3 ~ /^Z/'
```

`WCHAN` shows the kernel location where a task is waiting if the kernel and permissions allow displaying it. This is an investigative clue, not a standalone root-cause conclusion.

## 4. Continuous Observation with `top` and `htop`

`top` periodically refreshes the process list, making it useful for observing trends rather than a single snapshot:

```bash
top
```

Commonly used keys in `top`:

- `P`: sort by CPU usage.
- `M`: sort by memory usage.
- `1`: toggle displaying individual logical CPUs.
- `H`: toggle displaying individual threads.
- `k`: send a signal to a PID after confirmation.
- `q`: quit.

`htop` provides a convenient interactive interface if installed. You can open a process tree, filter by user, inspect threads, and monitor per-core activity. Both `top` and `htop` are observation tools; sending signals or changing nice values should be done carefully considering permissions and process impact.

### Viewing Threads of a Process

```bash
top -H -p 1234
ps -T -p 1234 -o pid,spid,stat,psr,%cpu,comm
```

Replace `1234` with the actual PID. `top -H` displays individual threads; `ps -T` lists threads of a process. On Linux, `ps`'s `SPID` column typically shows the TID.

If a process has 16 threads but only one thread uses CPU continuously, total process CPU might appear moderate even though one thread has saturated a core. Conversely, many runnable threads may contend for CPU or synchronization locks.

## 5. CPU Time and CPU Utilization

CPU time is the actual time a CPU spends executing a task. For a process, it is commonly divided into:

- **User time:** time executing code in user mode.
- **System time:** time the CPU spends running kernel code on behalf of the process, such as handling system calls, filesystem operations, or the network stack.

CPU utilization measures the fraction of time the CPU is busy over an observation interval. To estimate a process's CPU usage from two samples:

\[
CPU\%_{one\ core} = \frac{\Delta ProcessCPUTime}{\Delta WallTime}\times100\%
\]

For example, if over 2 seconds of wall time a process accumulates 1 second of CPU time, its usage is roughly 50% of one logical CPU.

On a machine with multiple logical CPUs, a multi-threaded process can exceed 100% under a display convention where one core equals 100%. If the process uses an average of 2 cores over 1 second, CPU time increases by roughly 2 seconds in 1 second of wall time, equivalent to 200% under this convention.

To normalize against total capacity on a machine with \(N\) logical CPUs:

\[
CPU\%_{machine} = \frac{CPU\%_{one\ core}}{N}
\]

This is a conceptual normalization; tools may choose different display conventions. `top` often shows per-core usage in Irix mode by default on many distributions, so multi-threaded processes can exceed 100%. You can toggle this mode with the `I` key; check the help or man page for your version.

### Machine-Wide CPU Utilization

Linux classifies CPU time into categories such as user, nice, system, idle, iowait, irq, softirq, steal, and guest. These fields appear in `/proc/stat`.

| Category | General Meaning |
|---|---|
| `user` | Running user-mode code |
| `nice` | Running user-mode code for tasks with non-default nice values |
| `system` | Running kernel code |
| `idle` | CPU has no runnable task to execute |
| `iowait` | CPU is idle while the system has pending I/O according to kernel accounting |
| `irq` | Handling hardware interrupts |
| `softirq` | Handling software interrupts |
| `steal` | Time a virtual machine waits while the hypervisor allocates CPU to other workloads |
| `guest` | Time running a guest virtual CPU, accounted separately in some counters; on Linux, this field is already included in `user`, so do not add it again when summing totals |

`iowait` is not the percentage of time a storage device is busy, nor does it directly indicate which device is slow. It is a statistic of idle CPU time while I/O is outstanding according to kernel accounting. `steal` matters in virtualized environments: a guest may have runnable tasks while the hypervisor withholds physical CPU.

## 6. Load Average Is Not CPU Percentage

On Linux, load average is a time-weighted moving average of runnable tasks (`R`) and tasks in uninterruptible sleep (`D`). `uptime`, `top`, and `/proc/loadavg` typically display three values corresponding roughly to 1, 5, and 15 minutes.

```bash
uptime
cat /proc/loadavg
```

Load average reflects the demand of work needing CPU or waiting in counted states. It is not the percentage of busy CPU.

Relative reading examples:

- Machine with 4 logical CPUs, load average around 1: on average about one task in the counted states; usually spare CPU capacity remains, though workload and I/O still need checking.
- Machine with 4 logical CPUs, load average around 4: average load matches logical CPU count; may be near saturation if most load is runnable.
- Machine with 4 logical CPUs, load average around 12: there may be many runnable tasks waiting for CPU, `D` tasks waiting on I/O, or both.

This is only a rough rule of thumb. Load average does not directly distinguish how many tasks wait for CPU versus how many wait for I/O. Cross-check with `vmstat`, `pidstat`, `iostat`, or other relevant counters.

A machine can have high load average with low CPU utilization if many tasks are in state `D` waiting on I/O. Conversely, CPUs can be nearly 100% busy on a long compute workload while load average stays around the number of busy cores with no long queue.

## 7. Run Queues and Blocked Tasks

The **run queue** is the set of ready-to-run tasks that the scheduler can pick to run on a CPU. In Linux, the scheduler maintains per-CPU queue structures; runnable tasks are placed on a CPU's queue and balanced across CPUs according to scheduler policy.

When a running task exhausts its quantum or is preempted, the scheduler switches the CPU to another task. If there are more runnable tasks than logical CPUs, some tasks must wait their turn. That wait time can increase latency even when individual computations stay unchanged.

`vmstat 1` prints metrics every second after an initial summary line:

```bash
vmstat 1
```

Key columns:

| Column | Meaning |
|---|---|
| `r` | Number of runnable tasks or tasks waiting for CPU time as reported by `vmstat` |
| `b` | Number of blocked tasks, usually in uninterruptible I/O wait |
| `us` | User CPU time |
| `sy` | System CPU time |
| `id` | Idle CPU time |
| `wa` | I/O wait CPU time |
| `st` | Steal CPU time in virtualized environments |
| `cs` | Context switches per second |
| `in` | Interrupts per second |

If `r` consistently exceeds the number of logical CPUs, there are signs of CPU contention. If `b` rises alongside `wa` and I/O latency, inspect the storage path or devices. A single sample is insufficient to conclude; observe continuously under real load.

### Run Queues Are Not I/O Queues

Runnable tasks waiting for CPU differ from blocked tasks waiting for I/O. Both can slow down user requests, but their remedies differ:

- CPU contention: reduce CPU work, reduce oversubscription, improve algorithms, or add CPU capacity.
- I/O wait: check storage/network latency and throughput, access patterns, queue depth, and downstream services.
- Lock contention: check mutex/condition variable wait time and context switch counts; optimize critical sections or synchronization design.

## 8. Context Switches and the Scheduler

A **context switch** is the process by which the kernel saves the execution state of the current task and restores the state of another task so the CPU can resume running it. Saved/restored state can include registers, kernel stack, scheduler metadata, and relevant CPU state.

Two types are commonly distinguished:

- **Voluntary context switch:** a task yields the CPU itself, usually while waiting for I/O, a lock, a condition variable, or an event.
- **Involuntary context switch:** a task is preempted, for instance when its time slice expires or the scheduler selects another task with higher priority.

You can view statistics for a single process:

```bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/1234/status
```

Or monitor system-wide and per-process:

```bash
vmstat 1
pidstat -w -p 1234 1
```

Context switches have a cost: the kernel must save/restore state, run the scheduler, and switching tasks can degrade cache and TLB locality. Nevertheless, context switching is normal for sharing CPUs and keeping systems responsive. A high context switch count is not automatically an error.

Possible causes include:

- Many threads competing for the same CPUs.
- Many threads sleeping and waking continuously.
- Short critical sections with very high lock/unlock frequency.
- Frequent small I/O operations causing tasks to sleep and wake constantly.
- A worker pool far larger than CPU capacity or true parallelism.

Compare context switches with CPU utilization, run queue, throughput, and latency. One workload may have high context switches with good throughput; another may have few context switches while stalled on long locks.

## 9. Observing Per-Logical-CPU Activity

Machine-wide averages can hide a single saturated core. For instance, on a machine with 8 logical CPUs, one thread using 100% of one core represents roughly 12.5% of total machine capacity. Overall CPU looks low, yet that single thread is a bottleneck.

Use `top` and press `1` to see individual logical CPUs, or use `mpstat` if `sysstat` is installed:

```bash
mpstat -P ALL 1
```

Common columns:

- `%usr`, `%nice`: user-mode execution time.
- `%sys`: kernel execution time.
- `%iowait`: idle time with outstanding I/O per kernel accounting.
- `%irq`, `%soft`: interrupt handling.
- `%steal`: time taken by the hypervisor in a VM.
- `%idle`: idle time.

If one logical CPU is near 100% while others are idle, look for a thread pinned to that core, an unparallelized single thread, or affinity settings. If all CPUs are busy and the run queue is long, the system may lack overall CPU capacity.

## 10. Priority, Nice Value, and CPU Affinity

The scheduler decides which task runs based on policies and attributes such as priority, nice value, scheduling class, deadline, and affinity.

- **Nice value** for normal tasks typically ranges from -20 to 19. Lower values represent higher relative priority; higher values make a task yield CPU more readily under contention.
- **Scheduling policy** can be `SCHED_OTHER`/fair scheduling, `SCHED_FIFO`, `SCHED_RR`, or others. Real-time scheduling must be configured carefully because high-priority tasks can starve other tasks.
- **CPU affinity** restricts which logical CPUs a task is allowed to run on. Affinity can improve locality or satisfy pinning requirements, but can also create bottlenecks if too many tasks are pinned to too few CPUs.

Inspect these attributes:

```bash
ps -o pid,ni,pri,psr,cls,rtprio,comm -p 1234
taskset -pc 1234
```

Do not alter nice values, scheduling policies, or affinity just to make a number in `top` look better. Define latency/throughput goals and test the impact on other workloads.

## 11. Processes in Containers and CPU Limits

Inside a container, the number of CPUs visible to an application can differ from the CPU capacity the container is actually allowed to consume. Linux cgroups can restrict CPU via quota/period or allowed CPU sets (cpuset). Thus, a container might see many logical CPUs while being throttled to the equivalent of one or two CPUs.

With cgroup v2, common files to inspect include:

```bash
cat /proc/1234/cgroup
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
```

`/proc/1234/cgroup` shows the process's cgroup path; the example files live at the cgroup v2 root and in practice may need to be read from the corresponding subdirectory under `/sys/fs/cgroup/`. `cpu.max` holds the quota and period; `max` indicates no quota is set at that cgroup level. `cpu.stat` contains counters such as `usage_usec`, `nr_periods`, `nr_throttled`, and `throttled_usec`. If `nr_throttled` and `throttled_usec` increase rapidly, the container may be experiencing CPU quota throttling.

In container environments, check all of:

- CPU utilization inside the container.
- CPU utilization and run queue on the host.
- Cgroup CPU quota and cpuset.
- CPU steal if running inside a VM.
- How the runtime and tools detect allocated CPU count.

Looking only at `top` inside a container can miss host-level CPU contention or cgroup quota limits.

## 12. Observing via `/proc`

Linux exposes process and system details through the `/proc` pseudo-filesystem. These files reflect live kernel state at read time; they are not ordinary data files on disk.

### Process Information

```bash
cat /proc/1234/status
cat /proc/1234/stat
cat /proc/1234/sched
```

`status` contains human-readable fields such as `Name`, `State`, `Pid`, `PPid`, `Threads`, `VmRSS`, `voluntary_ctxt_switches`, and `nonvoluntary_ctxt_switches`. `stat` holds many numeric fields in fixed positions; when parsing it programmatically, properly handle `comm`, which may contain spaces and parentheses. `sched` provides scheduler statistics depending on the kernel.

### Thread Information

```bash
ls /proc/1234/task/
cat /proc/1234/task/1234/status
```

The `/proc/PID/task/` directory contains one subdirectory per TID in the process. You can read each thread's status to find runnable, sleeping, or CPU-consuming threads.

### CPU and Load Average Information

```bash
cat /proc/stat
cat /proc/loadavg
```

`/proc/stat` provides overall and per-logical-CPU time, interrupt counts, context switches, and several other counters. `/proc/loadavg` shows load averages along with task counts and the most recently allocated PID.

## 13. Practice: Snapshots and Continuous Observation

Suppose a service has PID `1234`. You can run the following check sequence:

**Step 1 — Check high-level status:**

```bash
ps -p 1234 -o pid,ppid,stat,ni,pri,%cpu,%mem,etime,args
```

**Step 2 — Inspect threads:**

```bash
ps -T -p 1234 -o pid,spid,stat,psr,%cpu,comm
top -H -p 1234
```

**Step 3 — Monitor machine-wide CPU and run queue:**

```bash
vmstat 1
mpstat -P ALL 1
```

**Step 4 — Check process context switches:**

```bash
pidstat -w -p 1234 1
```

**Step 5 — If tasks are in `D` or high `iowait`, check I/O:**

```bash
ps -p 1234 -o pid,stat,wchan:32,etime,comm
iostat -xz 1
```

`iostat` is part of the `sysstat` package. Metrics like `await`, `r/s`, `w/s`, throughput, and queue depth help identify high-latency devices or I/O paths. Column meanings and availability depend on the kernel, driver, and device.

### Do Not Conclude from a Single Sample

`ps` is a point-in-time snapshot. `%CPU` in `ps` typically reflects cumulative CPU time over the process lifetime, not instantaneous utilization over the last second. `top`, `pidstat`, and `mpstat` sample across intervals, making them better for short-term trends.

Collect multiple samples during both incident periods and normal baselines. Compare under matching workload, time of day, logical CPU count, and container limits. Record PID/TID, timestamps, and deployment changes so observations can be correlated with application logs.

## 14. Diagnostic Patterns from Observations

| Observation | Hypothesis to Test | Next Step |
|---|---|---|
| High overall CPU, persistently high `r` | CPU contention or too many workers | Inspect top CPU consumers, per-core usage, thread count, and CPU quota |
| One core at 100%, other cores idle | Single-thread bottleneck or affinity pinning | Use `top -H`, `pidstat -t`, check CPU affinity |
| Low CPU, high load average, high `b` | Many `D` tasks waiting on I/O or kernel resources | Check `ps` state/WCHAN, `iostat`, filesystem, and storage |
| High `%sys` | Kernel overhead, syscalls, network, filesystem, or interrupts | Check `pidstat`, `mpstat`, interrupts, and suitable profiles |
| High `%steal` in VM | Hypervisor not allocating enough physical CPU | Check host contention and VM limits with provider |
| Context switches surge, throughput drops | Lock contention, frequent wakeups, or oversubscription | Inspect voluntary/involuntary switches, lock profiling, and worker count |
| Container CPU near quota, throttling rises | Cgroup CPU throttling | Check `cpu.max`, `cpu.stat`, cpuset, and runtime config |
| Many zombies | Parent not reaping exit statuses | Find PPID, inspect child process lifecycle, and address parent |

Rows in this table are diagnostic hypotheses, not automatic conclusions. For example, high `%sys` can stem from many causes; additional profiles, traces, or counters are needed to pinpoint the exact source.

## 15. Notes on Interpreting Metrics

- **100% CPU:** always ask whether it is 100% of one core, of the whole machine, or according to the tool's normalization convention.
- **Load average:** includes runnable and uninterruptible tasks; it is not CPU utilization and does not count only tasks waiting for CPU.
- **D state:** often related to I/O, yet does not automatically prove a storage device has failed.
- **Zombie:** already terminated, not consuming CPU; address the parent process to reap its exit status.
- **Context switch:** normal mechanism; only concerning when paired with abnormal latency, throughput drops, or contention.
- **iowait:** kernel accounting of idle CPU time while I/O is outstanding; not a direct measure of device busy percentage.
- **Container CPU:** quota/cpuset can cap capacity even when the system reports many logical CPUs.
- **Snapshots vs. intervals:** tools use different formulas and intervals; do not compare two numbers directly without knowing their definitions.

## 16. Process and CPU Observation Checklist

When investigating a slow process or service, check in order:

- [ ] Identify PID, PPID, user, command line, and elapsed runtime.
- [ ] Read `STAT`: is the task runnable, sleeping, `D`, stopped, or zombie?
- [ ] Check thread count and TIDs; is one thread or multiple threads consuming CPU?
- [ ] Measure user/system CPU over intervals rather than relying on one snapshot.
- [ ] Inspect per-logical-CPU utilization to spot a single saturated core.
- [ ] Compare load average against logical CPU count and `vmstat r/b`.
- [ ] Inspect voluntary/involuntary context switches and wakeup rates.
- [ ] If `D` states or `iowait` appear, check I/O paths and `WCHAN`.
- [ ] If running in a VM/container, check steal, quota, throttling, and cpuset.
- [ ] Compare numbers from normal periods with incident periods.
- [ ] Correlate timestamps, PID/TID, and application logs to verify causes instead of merely describing correlations.

## 17. Connecting to Processes, Threads, and System Reliability

Process and thread states indicate whether a task is executing or waiting on an event. CPU time shows how much processing capacity was consumed; utilization shows busyness over a window; load average and run queues reflect scheduling demand; context switches reveal task switching on CPUs. These metrics complement one another and only make sense when read in the context of the workload.

A service may be slow due to CPU saturation, a single-thread bottleneck, lock contention, slow I/O, container throttling, or VM CPU steal. Combining `ps`, `top`, `vmstat`, `pidstat`, `mpstat`, and `/proc` lets operators move from the vague question “is the machine slow?” to concrete questions: **which task is waiting, what is it waiting on, which CPU is busy, and which queue is building up**. That foundation is essential for explaining system performance and reliability.
