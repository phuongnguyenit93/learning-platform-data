# Calculating CPU Utilization from Cumulative OS Time

## 1. Why Is CPU Utilization in Prometheus Not a Ready-Made Gauge?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects metrics via scraping, service discovery, and relabeling, stores data in TSDB, and uses PromQL to power Grafana dashboards, recording rules, and alerting rules. A familiar operational metric is **CPU utilization (%)**, yet when observing Linux through **Node Exporter**, the underlying metric is not "CPU is currently 83%." Instead, it is **cumulative CPU time** per logical CPU and operating mode.

The key metric:

```promql
node_cpu_seconds_total{job="node",instance="node-a:9100",cpu="0",mode="idle"}
```

Each sample value is the **total CPU seconds recorded in `idle` mode**, accumulated since the counter started—not a 0–100% reading. A value like `93012.4` simply means over 93,000 idle seconds have accumulated in the counter's history; it says nothing about how busy the CPU is right now.

To measure utilization over an interval, you must compute the **counter's rate of increase per wall-clock second** and normalize by logical CPU count:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

This expression returns the **percentage of time not spent in `idle` mode**, averaged across each target's logical CPUs over the last 5 minutes. This is a widely used definition of *host CPU non-idle utilization*. Because it **includes `iowait` and `steal`** in the remainder, it is not automatically identical to the share of time the CPU spent actively executing application instructions; section 8 analyzes that difference.

After this lesson in the **Operational Queries** chapter, you will be able to:

1. Read `/proc/stat`, `node_cpu_seconds_total`, and the meaning of `cpu`/`mode` labels.
2. Calculate CPU utilization by hand from **differences in cumulative time** between two samples.
3. Write PromQL per core, host-wide, by mode, converted to **core-equivalents**, and across multiple hosts.
4. Understand `rate()`, `irate()`, `increase()`, `sum()`/`avg()`, windows, and counter resets.
5. Distinguish **non-idle**, **executing CPU**, **iowait**, **steal**, **load average**, and process/container CPU.
6. Design dashboards/rules and runbooks to verify reliability, labels, capacity, scrape gaps, and cardinality.

## 2. From `/proc/stat` to `node_cpu_seconds_total`

On Linux, the kernel publishes CPU statistics under `/proc/stat`. Abbreviated format:

```text
cpu  1402334 216 980331 20133776 17653 0 38942 123 0 0
cpu0 353100 50 241500 5041000 4400 0 9000 23 0 0
cpu1 350500 66 244331 5029000 4300 0 8800 30 0 0
...
```

The columns are **durations in kernel USER_HZ/ticks**, not seconds in the source file. Node Exporter converts them into **seconds** and exposes multiple time series:

```text
node_cpu_seconds_total{cpu="0",mode="user"}   3531.00
node_cpu_seconds_total{cpu="0",mode="system"} 2415.00
node_cpu_seconds_total{cpu="0",mode="idle"}  50410.00
node_cpu_seconds_total{cpu="1",mode="idle"}  50290.00
```

These numbers are standalone examples, **not** an exact column-by-column conversion of the abbreviated snippet above. What matters is that **every `(target, cpu, mode)` combination is a distinct counter series**.

| Label / metric part | Meaning | Caveat when using |
| --- | --- | --- |
| `node_cpu_seconds_total` | Cumulative CPU time in **CPU seconds** | It is a counter, not instantaneous % |
| `job` | Prometheus scrape job name, e.g., `node` | Avoid summing two scrape jobs targeting the same host |
| `instance` | Scrape target identifier, e.g., `node-a:9100` | Can collide across clusters; keep a cluster label if needed |
| `cpu` | Logical CPU index, e.g., `0`, `1` | One machine has multiple logical CPUs/hyperthreads |
| `mode` | CPU state: `idle`, `user`, `system`, etc. | Do not double-count `guest` with `user` |

### 2.1. Linux CPU modes to understand

| Mode | Practical meaning | When to inspect |
| --- | --- | --- |
| `user` | CPU running unprivileged code in user space | Application load, compute tasks |
| `nice` | User space with adjusted nice priority | Low-priority process load |
| `system` | CPU executing inside the kernel | Syscalls, OS activity |
| `idle` | CPU not busy with other work and idle | Computing idle time share |
| `iowait` | Time accounted by kernel as waiting on I/O while CPU is idle | Investigating disk/I/O bottlenecks, with measurement caveats |
| `irq` | Servicing hardware interrupts | Device interrupt load |
| `softirq` | Servicing software interrupts | Networking, deferred interrupt handling |
| `steal` | CPU time taken by the hypervisor in virtualized environments | VM starved of physical CPU or host contention |
| `guest`, `guest_nice` | CPU time running a guest VM | **Already included in `user`/`nice`** on Linux; avoid double-counting |

**Major trap:** `iowait` does not mean "the CPU is computing." Linux kernel docs warn that `iowait` has semantic caveats on multi-core systems and may behave counterintuitively. Meanwhile, `steal` is vCPU time **the host did not actually grant for execution**. Hence `1 - idle` measures **non-idle**, not strictly "useful application CPU."

### 2.2. Inspecting modes and logical CPU count at the source

On a Linux machine running Node Exporter:

```bash
grep '^cpu' /proc/stat | head
curl -fsS http://localhost:9100/metrics \
  | grep '^node_cpu_seconds_total' | head -n 20
```

These commands apply when Node Exporter is running and reachable on port 9100 on that machine. If you only have Prometheus access, use the Expression Browser to check:

```promql
node_cpu_seconds_total{job="node"}
```

And the number of logical CPUs currently emitting an `idle` series at evaluation time:

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

This is the **number of logical CPUs observed through the metric**, not necessarily the CPU quota assigned to a container.

## 3. Mathematical Principle: Take Differences Before Computing %

Let `C_{i,m}(t)` be the cumulative **CPU seconds** counter on logical CPU `i`, mode `m`, at time `t`. Over two samples separated by `Δt` wall-clock seconds:

\[
r_{i,m} \approx \frac{C_{i,m}(t_2)-C_{i,m}(t_1)}{t_2-t_1}
\]

The unit of `r` is **CPU seconds per wall-clock second**, a dimensionless ratio:

- On **one logical CPU**, `rate(idle) ≈ 1` means it was idle nearly the entire interval.
- `rate(idle) ≈ 0.25` means roughly **25% of that CPU's time was idle**, and roughly **75% was non-idle**.
- With `N` logical CPUs consistently tracked, summing mode rates across all cores can reach **N CPU seconds/second**.

Non-idle percentage of **one core**:

\[
\text{nonidle}_i = 100\left(1-r_{i,\mathrm{idle}}\right)\%
\]

Non-idle percentage of the **entire host** (assuming `N` active, consistently measured cores):

\[
\text{nonidle}_{host}
=100\left(1-\frac{1}{N}\sum_{i=1}^{N}r_{i,\mathrm{idle}}\right)\%
\]

**Two points to remember:** you must take the **rate** of the counter, and to get a 0–100% host ratio you must **divide by the logical CPU count** (done here via `avg` of per-CPU idle rates). If you want non-idle **core-equivalents**, do not divide by `N`.

## 4. Four Logical CPUs Example: Step-by-Step Hand Calculation

Suppose a host has four logical CPUs. Mode counters increase over **60 wall-clock seconds** with no CPU hotplug and no counter resets, so each core's mutually exclusive modes sum to **60 seconds**:

| CPU | Δidle (s) | Δuser (s) | Δsystem (s) | Δiowait (s) | Δsteal (s) | Total Δmode (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| cpu0 | 51 | 6 | 3 | 0 | 0 | **60** |
| cpu1 | 30 | 20 | 5 | 5 | 0 | **60** |
| cpu2 | 60 | 0 | 0 | 0 | 0 | **60** |
| cpu3 | 9 | 30 | 12 | 6 | 3 | **60** |
| **Total** | **150** | **56** | **20** | **11** | **3** | **240** |

In this example `nice`, `irq`, and `softirq` increased by 0, and no guest VMs cause `guest` double-counting. Total accountable **CPU-seconds** equal `4 × 60 = 240` CPU-seconds.

### 4.1. Per-core non-idle level

```text
cpu0: idle-rate = 51/60 = 0.85   => non-idle = 15%
cpu1: idle-rate = 30/60 = 0.50   => non-idle = 50%
cpu2: idle-rate = 60/60 = 1.00   => non-idle =  0%
cpu3: idle-rate =  9/60 = 0.15   => non-idle = 85%
```

Displayed per logical CPU, you see four percentages: **15%, 50%, 0%, 85%**.

### 4.2. Overall host non-idle level

Total idle time is 150 seconds out of 240 CPU-seconds:

```text
Idle share     = 150 / 240 × 100 = 62.5%
Non-idle share = (1 - 150/240) × 100 = 37.5%
```

Equivalently, averaging the four cores: `(15 + 50 + 0 + 85)/4 = 37.5%`.

**Important:** a four-core host at **37.5%** does not mean "only 0.375 cores are active." Non-idle core-equivalents are:

```text
(240 - 150) CPU-seconds / 60 wall-seconds = 1.5 core-equivalents
```

The host spent non-idle time equivalent to **1.5 logical CPUs running at 100%** over the interval, though the scheduler may spread that work across multiple logical CPUs concurrently.

### 4.3. Non-idle is not instruction execution time

Out of the 90 non-idle CPU-seconds:

```text
user + system  = 56 + 20 = 76 s
iowait         = 11 s
steal          =  3 s
Total non-idle = 90 s
```

The **user + system** share (excluding `iowait` and `steal` in this dataset) is:

```text
76 / 240 × 100 ≈ 31.67%
```

`iowait` is roughly 4.58% and `steal` is 1.25%. Together they sum to 37.5%. This is why dashboards must specify whether they measure **non-idle** or **CPU execution modes**; both **31.67%** and **37.5%** are valid for **two different definitions**.

### 4.4. Cross-checking with `rate()`

If every counter increases per the table and scrapes are spaced so `rate(...[m])` captures the deltas, per-CPU idle rates are roughly:

```text
node_cpu_seconds_total{cpu="0",mode="idle"} → rate ≈ 0.85
node_cpu_seconds_total{cpu="1",mode="idle"} → rate ≈ 0.50
node_cpu_seconds_total{cpu="2",mode="idle"} → rate ≈ 1.00
node_cpu_seconds_total{cpu="3",mode="idle"} → rate ≈ 0.15
```

In real Prometheus, `rate()` also handles resets and extrapolates to window boundaries, so values will not always match a simple two-sample difference to every decimal place. This dataset lets you verify **scale, aggregation logic, and physical meaning**.

## 5. PromQL for Host-Wide Non-Idle CPU

The most widely used expression:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

Each piece serves a specific role:

1. Selector `node_cpu_seconds_total{job="node",mode="idle"}` selects **one idle counter per logical CPU** on each instance.
2. Range `[5m]` fetches **multiple samples over time** to compute differences.
3. `rate(...[5m])` returns idle-time growth rate, typically between 0 and 1 idle second per wall-clock second **per logical CPU**.
4. `avg by (job, instance)` averages across all logical CPUs of **the same target**.
5. `1 - ...` turns idle fraction into **non-idle fraction**.
6. Multiplying by `100` displays **%** on a 0–100 scale.

```mermaid
flowchart TD
    A["node_cpu_seconds_total{mode=idle}<br/>per-logical-CPU counter"] --> B["[5m]: samples in window"]
    B --> C["rate(): idle seconds per wall second<br/>per core"]
    C --> D["avg by (job, instance)<br/>host-wide average idle fraction"]
    D --> E["1 - idle fraction"]
    E --> F["×100 = host non-idle %"]
```

**Why keep `job`?** If multiple scrape jobs share `instance` values or data is federated, `avg by(instance)` alone can accidentally merge sources. When storing metrics across clusters, group by `cluster,job,instance` (provided `cluster` actually exists as an identity label).

### 5.1. Non-idle CPU percentage per logical CPU

```promql
100 * (
  1 -
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

The output preserves the `cpu` label. On the four-core host from section 4, the elements are near 15%, 50%, 0%, and 85%.

This query is great for spotting **a single pinned core** even when the host average looks low—such as a saturated single-threaded loop. It does not identify which task is running; use a profiler, tracing, process metrics, or OS tools to find the CPU consumer.

### 5.2. Non-idle core-equivalents

```promql
sum by (job, instance) (
  1 - rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

For the four-core example in section 4, the result is near **1.5**. The true unit is **logical CPU equivalents**, not 1.5%.

To convert to host-wide %, divide by the number of logical CPUs present in the vector:

```promql
100 *
sum by (job, instance) (
  1 - rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
/
count by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Under steady conditions with identical cores and valid samples, this division matches `100 × (1 - avg(idle_rate))`. The `avg` expression in section 5 is shorter and simpler to operate for routine host utilization.

**Note on CPU hotplug/offline:** if some logical CPUs stop emitting series or appear mid-window, the `count` denominator can shift. Track logical CPU counts and series presence before assuming a jump in CPU% reflects real workload change.

### 5.3. % CPU idle

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

This is **idle %**. If an adjacent panel shows **non-idle %**, their sum should ideally approximate 100% (same window, source, and core set). If they diverge significantly, inspect queries, labels, timestamps, and missing series before forcing bounds with `clamp_*`.

### 5.4. Top hosts with highest non-idle %

```promql
topk(
  5,
  100 * (
    1 -
    avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  )
)
```

Returns up to five hosts with the highest non-idle % at evaluation time. On range graphs, `topk` membership can shift over time; do not assume the top line is the same host throughout the graph. For alerts, condition on host labels rather than dynamic rank positions.

## 6. Why Is `rate()` Mandatory for CPU-Seconds Counters?

`node_cpu_seconds_total` is a cumulative counter that grows huge after days of uptime. Using it directly:

```promql
node_cpu_seconds_total{job="node",mode="idle"}
```

gives **cumulative idle seconds**, not current percentage. Expressions like `100 - node_cpu_seconds_total` or `avg(node_cpu_seconds_total)` also have wrong units.

`rate(v range-vector)` takes counter samples over a window and calculates **per-second average growth rate**, automatically handling observed counter resets and extrapolating to window boundaries. Hence standard CPU expressions apply:

```promql
rate(node_cpu_seconds_total{mode="idle"}[5m])
```

**before** aggregating by `instance`. Never sum raw counters across cores or hosts before calling `rate`: if one core resets or a source reappears, the raw sum can hide the individual series drop.

### 6.1. Comparing `rate` and `irate`

```promql
100 * (
  1 -
  avg by (job, instance) (
    irate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

`irate()` uses the **two latest samples** in the range to estimate instantaneous rate, making graphs react sharply to brief CPU bursts. It suits dashboards exploring rapid spikes, yet it is noisy from jitter and unstable as an alert condition.

| Property | `rate(...[5m])` | `irate(...[5m])` |
| --- | --- | --- |
| Samples used | All samples in range to estimate average rate | Two most recent samples in range |
| Smoothness | Generally smoother | Fast response, noisy |
| Short-spike sensitivity | Can smooth out spikes | Clearly shows spikes |
| Alerts with `for` | **Preferred** | Avoid by default; jitter can trip/clear `for` |
| Aggregation order | `rate` before `avg/sum` | `irate` before `avg/sum` |

**Caution:** `irate(metric[5m])` does not average 5 minutes; the 5-minute range merely limits how far back PromQL looks **for the last two samples**. When measuring sustained high CPU over 10 minutes, `rate` with an appropriate window is a much better starting point.

### 6.2. Can you use `increase()`?

`increase(node_cpu_seconds_total{mode="user"}[5m])` estimates **accumulated user-mode CPU seconds over 5 minutes**, adjusted for resets and extrapolation. A core averaging 0.4 CPU seconds per wall-clock second accumulates roughly **120 CPU-seconds** over 300 seconds.

To convert to core-equivalents, divide by **300 wall-clock seconds**:

```promql
increase(node_cpu_seconds_total{job="node",mode="user"}[5m]) / 300
```

Over identical windows and data, this nearly equals `rate(...[5m])`. `rate` is easier to read and better suited for recording rules. Never multiply `increase` directly by 100 and call it %, as its unit remains **CPU-seconds across the whole window**.

### 6.3. Choosing a large enough window

| Scrape interval | Example window | Notes |
| --- | --- | --- |
| 15 s | `[1m]` for responsive dashboards or `[5m]` for steady observation | One minute has fewer samples and is jumpier |
| 30 s | `[2m]`–`[5m]` | Ensures enough points to tolerate missed scrapes |
| 60 s | `[5m]` or longer | `[1m]` can have too few samples |
| Infrequently scraped host | Re-examine scrape config and reliability | Do not solve by lengthening range indefinitely |

Common rule of thumb: start with a window of at least **four times the scrape interval**, then adjust for responsiveness vs. smoothness. This is an **operational design guideline**, not a PromQL syntax constraint.

## 7. CPU Mode Breakdown and Stacked Panels

To analyze **where CPU time is going**, group `rate` by `mode` first, then normalize by logical CPU count.

### 7.1. % of total host capacity per mode

```promql
100 *
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",mode!~"guest|guest_nice"
  }[5m])
)
/
on(job, instance) group_left
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

Explanation:

- Left side `sum by(job,instance,mode)` sums mode time across **all cores** on a host: units are CPU-seconds/second.
- Right side `count by(job,instance)` is the observed **logical CPU count** of that host.
- `on(job,instance) group_left` performs a **many-to-one** join, since the left side has many `mode` series per host while the right side has one CPU count.
- `mode!~"guest|guest_nice"` excludes guest modes already counted under user/nice to **prevent double-counting** in the mode total.

The result is one % series per `mode` per host. With complete scrapes and consistent kernel accounting, independent modes sum to **approximately 100%**. Minor deviations stem from jitter/tick rounding, while large deviations require checking relabeling, missing cores, missing modes, or special exporters.

**Trap:** using `sum by(instance,mode)` without dividing by logical CPUs can yield `user = 12` on a 32-core host—meaning 12 core-equivalents, **not 12%**. Turning on 100% stacked mode in Grafana does not substitute for verifying underlying units.

### 7.2. Host-wide user mode %

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="user"}[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

This yields the **share of total host capacity spent in user mode**, not `user`'s share of busy CPU alone. Those are two different metrics:

- `user% of total host`: `user_cpu_seconds / (N × wall_seconds) × 100`.
- `user% of non-idle`: `user_cpu_seconds / non_idle_cpu_seconds × 100`, which depends on how non-idle is defined and gets noisy near 0.

When investigating CPU saturation, start with host-wide % alongside mode breakdown and queueing metrics, rather than just ratios among modes.

### 7.3. Kernel mode and interrupt CPU

To inspect host time spent in kernel/system mode:

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="system"}[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

When `system` climbs alongside `irq/softirq`, inspect syscall load, network traffic, disk I/O, or interrupt handling. **Do not add `guest` and `guest_nice` to user/system** as if they were separate CPU time; on Linux, guest time is normally already included in user/nice.

## 8. Three Definitions of CPU Utilization to Distinguish

From Node Exporter data, at least three distinct concepts are loosely called "CPU usage":

| Metric | Conceptual formula | Includes iowait? | Includes steal? |
| --- | --- | --- | --- |
| **Non-idle time %** | `100 × (1 - idle fraction)` | **Yes**, since it is not idle | **Yes**, since it is not idle |
| **CPU execution-mode %** | `100 × (user+nice+system+irq+softirq) / capacity` | **No** | **No** |
| **CPU availability excluding iowait** | Dashboard-dependent, e.g., `100 × (1 - idle - iowait)` | Excluded from busy | Usually still includes steal unless also excluded |

OS utilities like `top`, `mpstat`, Grafana dashboards, or cloud consoles may use **different definitions**, windows, or underlying data. Do not claim one source is wrong simply because CPU% numbers differ without confirming **definitions and units**.

### 8.1. Non-idle % in PromQL

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

This is quick, easy to understand, and fits a host capacity dashboard **provided it is accurately titled non-idle%**.

### 8.2. % CPU time spent in execution modes

To exclude `idle`, `iowait`, and `steal` from executing CPU, sum the **selected modes directly**:

```promql
100 *
sum by (job, instance) (
  rate(node_cpu_seconds_total{
    job="node",
    mode=~"user|nice|system|irq|softirq"
  }[5m])
)
/
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

On the section 4 dataset, this returns roughly **31.67%**, not 37.5%. If the host runs guest VMs, `user/nice` already includes guest time on Linux; do not add `guest` separately. On non-Linux infrastructure or different exporters, adjust the mode list to match the source.

### 8.3. Measuring `iowait` and `steal` separately

**I/O wait fraction:**

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
)
```

**Steal fraction:**

```promql
100 *
avg by (job, instance) (
  rate(node_cpu_seconds_total{job="node",mode="steal"}[5m])
)
```

From the 4-core table, host-wide `iowait ≈ 4.58%` and `steal ≈ 1.25%`. A VM with high `steal` may suffer vCPU contention from the hypervisor even with low application CPU execution. A host with high `iowait` warrants checking storage latency/queues and I/O workloads rather than blindly increasing CPU quota.

**Technical caveat of iowait:** Linux kernel docs warn that `iowait` is not a clean measure of I/O wait time, especially on multi-CPU systems; it can drift or decrease. `rate()` on a decreasing counter treats the drop as a reset. Use `iowait` as a **directional investigative signal**, never assuming 1% iowait = 1% of requests waiting on disk.

### 8.4. Why `1 - idle - iowait` can differ from execution modes

Example:

```promql
100 * (
  1
  - avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
    )
  - avg by (job, instance) (
      rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
    )
)
```

The result still **includes `steal`** and any other modes besides idle/iowait, so it does not match `user|nice|system|irq|softirq` whenever steal is present. Moreover, if the `iowait` series **does not exist** for a host, vector subtraction can return **an empty result** due to label mismatch rather than subtracting 0.

When you need an explicit execution-mode definition, directly summing the desired modes as in section 8.2 is easier to verify.

## 9. CPU Utilization Does Not Equal CPU Saturation or Linux Load Average

**CPU utilization**: fraction of CPU time accounted in given modes. **CPU saturation**: runnable work **queuing/waiting for CPU**. A system with high non-idle % can process work steadily and still meet SLOs; conversely, a low overall CPU% with a single hot thread or an exhausted cgroup quota can still cause queueing.

Linux **load average** is a separate metric counting runnable tasks plus certain uninterruptible tasks (often I/O-related), not a CPU percentage. Node Exporter emits:

```promql
node_load1{job="node"}
```

```promql
node_load5{job="node"}
```

```promql
node_load15{job="node"}
```

Units are **load average**, not %. On a 4-core host, `node_load1=4` does not mean exactly 100% CPU utilization; tasks may be waiting on I/O or cores may be unevenly loaded.

### 9.1. Load per logical CPU as a secondary signal

```promql
node_load1{job="node"}
/
on(job, instance)
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

This is **load average divided by observed logical CPUs**; values > 1 merit investigation, yet do not prove CPU saturation on their own because load counts multiple wait states. To assess saturation properly, combine **run queue, PSI CPU pressure (if supported), request latency, throttling, CPU modes, and I/O state**.

### 9.2. One hot core despite a low host average

A 16-logical-CPU host may average only 10–15% non-idle while one core sits at 100% because an application is single-threaded on its critical path. Check the per-core query from section 5.1:

```promql
100 * (
  1 -
  rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
)
```

Then correlate with thread/process profilers, latency, GC, and worker counts. Never conclude "host has 85% CPU free so CPU cannot be the bottleneck" if the workload is thread- or quota-constrained.

### 9.3. Signal comparison table

| Metric / query | What it measures | What not to infer |
| --- | --- | --- |
| `100 × (1 - avg(rate(idle)))` | % host non-idle time | Specific app CPU% or definite saturation |
| `rate(node_cpu_seconds_total{mode="user"})` | User-mode share per core | Usage of one specific process |
| `rate(node_cpu_seconds_total{mode="iowait"})` | Kernel-accounted iowait time | Per-request I/O latency |
| `rate(node_cpu_seconds_total{mode="steal"})` | Share of CPU time taken by hypervisor | Container cgroup throttling |
| `node_load1` | 1-minute load average | 1 = 100% CPU |
| `rate(process_cpu_seconds_total[5m])` | CPU-seconds/second of **instrumented process** | Host % without dividing by capacity |
| `rate(container_cpu_usage_seconds_total[5m])` | Container CPU-seconds/second from cAdvisor | % of CPU quota without knowing quota |

## 10. Host CPU Differs from Process and Container CPU

**Node Exporter** sees OS CPU time at the host/namespace level visible to the exporter. Percentages from `node_cpu_seconds_total` are **host-wide** (or OS-visible) and do not isolate a Java service, Pod, container, or PID.

### 10.1. CPU of an application process

An application or exporter may expose:

```promql
rate(process_cpu_seconds_total{job="checkout"}[5m])
```

The output unit is **CPU-seconds/second**, i.e., **core-equivalents** used by the process: 0.5 means roughly half a logical CPU; 2.0 means roughly two logical CPUs. A multi-threaded process **can exceed 1**; that is not a rate bug.

To express as "% of one core":

```promql
100 * rate(process_cpu_seconds_total{job="checkout"}[5m])
```

This can reach 200% if the process consumes two core-equivalents because it is normalized against **one core**, not the whole host.

To express as % of host capacity, join with the logical CPU count of **that exact host** via a shared label. Do not join on `instance` by default because the app's `instance` usually includes port 8080 while Node Exporter's includes port 9100; their keys will not match without deliberate labeling and service discovery.

### 10.2. CPU of a container / Kubernetes Pod

In many Kubernetes deployments, cAdvisor or the container runtime provides:

```promql
rate(container_cpu_usage_seconds_total{
  namespace="shop",container="checkout"
}[5m])
```

This is also **CPU core-equivalents** of the container. Returning `0.7` means the container consumes ~0.7 logical CPUs on average. Multiply by 100 for "% of one core"; to get "% of container quota," divide by the **appropriate CPU quota/limit**, accounting for cgroup version, replica counts, Pod/container labels, or unconfigured/unlimited quotas.

**Example:** a container using 0.7 cores with a 1-core CPU limit is at ~70% of limit. With a 0.5-core limit, seeing 0.7 cores average suggests checking metric semantics/windows or quota enforcement, since a container strictly capped at 0.5 cores shouldn't sustain 0.7 cores under the same quota rules. Never substitute host CPU% for container CPU limits.

Container throttling is a distinct issue: an application can be CPU-throttled even while **the host still has idle capacity**. Monitor cgroup/runtime throttling metrics if available alongside latency and queue depths.

### 10.3. Metric scopes and overlapping labels

A node runs many Pods, each Pod has containers, and the host runs OS processes. Never add `node_cpu_seconds_total` and `container_cpu_usage_seconds_total` to compute "cluster CPU": they are **two perspectives on the same CPU time**, so adding them double-counts. For cluster reporting, define clearly:

- Total capacity considered: host logical CPUs, Kubernetes allocatable CPU, or quotas?
- Data source: host node, container usage, or process usage?
- Label uniqueness: are `cluster,node,namespace,pod,container` unambiguous?
- Windows: 15s scrapes, 5m rates, or downsampled panels?

Never collapse samples from distinct hosts under an identical `instance` label; once relabeling merges sources, PromQL cannot easily separate them.

## 11. Practice: Collecting CPU Time via Node Exporter

This section assumes you have a test Linux host and a Prometheus allowed to scrape Node Exporter. Do not modify production configs solely to run examples.

### Step 1 — Start or verify Node Exporter

Node Exporter usually listens on HTTP port **9100**. In a lab, you can run a pre-installed, controlled binary:

```bash
./node_exporter --web.listen-address="127.0.0.1:9100"
```

This command assumes the binary and OS match; do not assume the binary already sits in the current directory. In real Kubernetes or VM setups, systemd, DaemonSets, or services manage the exporter.

Check the metrics:

```bash
curl -fsS http://127.0.0.1:9100/metrics \
  | grep '^node_cpu_seconds_total{' | head -n 20
```

If Node Exporter runs on another host, change the address accordingly. The endpoint exposes infrastructure details; restrict access via internal networks, firewalls, and authentication. Never expose port 9100 openly to the Internet.

### Step 2 — Configure scraping in Prometheus

A scrape job in `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: node
    metrics_path: /metrics
    scrape_timeout: 5s
    static_configs:
      - targets:
          - 'node-a.internal:9100'
          - 'node-b.internal:9100'
        labels:
          environment: staging
```

This standalone snippet is for lab/staging. If Prometheus already has global settings and scrape jobs, **do not replace the entire file**; integrate only the needed job following your change process. In Kubernetes or autoscaled VMs, prefer service discovery over static IPs.

Validate config before reloading:

```bash
promtool check config prometheus.yml
```

**Status → Targets** should display monitored targets in a healthy scrape state; check:

```promql
up{job="node"}
```

`up=1` proves scraping succeeded; it **does not automatically guarantee** every CPU metric is published or every core is collected. Check raw selectors too.

### Step 3 — Check CPU count and scrape cadence

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

```promql
count_over_time(
  node_cpu_seconds_total{job="node",mode="idle"}[5m]
)
```

The first gives the number of logical CPUs **with idle series**; the second returns sample counts over 5 minutes **per core series**. With 15-second scraping, expect around twenty samples in a steady window, though exact counts vary with boundaries, missed scrapes, and newly started targets.

### Step 4 — Inspect idle-rate before computing %

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
```

If a core's rate hovers around 0.85, that core is roughly **15% non-idle** in the window. Use:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

to compute host non-idle CPU%. After measuring an idle baseline, run a **controlled, permitted** workload in the lab and observe changes. Never run stress tests on production or shared machines serving others without permission.

### Step 5 — Check workload and supporting signals

Observe alongside it:

```promql
node_load1{job="node"}
```

```promql
100 * avg by (job,instance) (
  rate(node_cpu_seconds_total{job="node",mode="iowait"}[5m])
)
```

```promql
100 * avg by (job,instance) (
  rate(node_cpu_seconds_total{job="node",mode="steal"}[5m])
)
```

If non-idle CPU rises while `iowait`/`steal` stay near 0 and app latency stays healthy, the machine is likely doing real compute without saturation. If non-idle rises alongside `iowait`, check disk I/O. If `steal` rises on a VM, inspect host/hypervisor contention.

## 12. Designing Grafana Dashboards with Correct Units

A CPU dashboard should answer **"how much CPU is in use and is it hurting the service?"**, rather than just displaying a colorful gauge.

| Panel | PromQL / source | Display unit | Explanation |
| --- | --- | --- | --- |
| Host non-idle | `100 × (1 - avg by(job,instance)(rate(idle[5m])))` | Percent (0–100) | % non-idle over 5 minutes |
| Per-core non-idle | `100 × (1 - rate(idle[5m]))` | Percent (0–100) | Spot abnormally hot cores |
| Busy core-equivalents | `sum by(job,instance)(1 - rate(idle[5m]))` | Core-equivalent | Equivalent non-idle cores |
| User/system/irq | Mode rates normalized by core count | Percent (0–100) | See where CPU time goes |
| I/O wait | `100 × avg(rate(iowait[5m]))` | Percent (0–100) | I/O investigation signal |
| Steal | `100 × avg(rate(steal[5m]))` | Percent (0–100) | VM contention signal |
| Load average | `node_load1`, `node_load5` | Load, not % | Additional saturation context |
| Scrape health | `up{job="node"}` | 0/1 | Detect unscraped collectors |

In the table, `idle` is shorthand for `node_cpu_seconds_total{job="node",mode="idle"}`, **not an actual metric named `idle`**. When building panels, use the complete expressions from earlier sections.

### 12.1. Align ranges across panels

If the non-idle panel uses `rate(...[5m])` while the `iowait` panel uses `irate(...[30s])`, the two panels react on different timescales, causing misread correlations. Mixing windows intentionally is fine if you **explicitly label "5m average" or "instant-like irate"** in panel titles.

In Grafana, the Prometheus datasource supports `$__rate_interval` to pick a window large enough for your scrape cadence:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[$__rate_interval])
  )
)
```

This variable is **substituted by Grafana before sending PromQL**; it is **not native PromQL syntax** runnable directly in the Prometheus Expression Browser. In the Prometheus UI or recording rules, use real durations like `[5m]`.

### 12.2. Labels for multi-cluster dashboards

If your setup includes a `cluster` label, use:

```promql
100 * (
  1 -
  avg by (cluster, job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

Two hosts can share the same name across clusters; aggregating only by `instance` would merge both sources. **Do not invent a fake `cluster` label in queries if the system does not actually instrument/discover it**; standardize labels via scrape/relabeling or external labels/federation per your real architecture.

## 13. Recording Rules and Alerting Rules for Host CPU

### 13.1. Recording rules for reusing non-idle CPU

```yaml
groups:
  - name: node-cpu-operational
    interval: 30s
    rules:
      - record: node:cpu_nonidle:ratio5m
        expr: |
          1 - avg by (job, instance) (
            rate(node_cpu_seconds_total{
              job="node",mode="idle"
            }[5m])
          )

      - record: node:cpu_nonidle_cores:rate5m
        expr: |
          sum by (job, instance) (
            1 - rate(node_cpu_seconds_total{
              job="node",mode="idle"
            }[5m])
          )
```

The first rule outputs a **0–1 ratio** (not ×100); the second outputs **core-equivalents**, not percentages. Names hinting at units and windows prevent misuse in alerts or panels. If your environment has `cluster`, include it in all aggregations.

### 13.2. Alert for sustained high non-idle level

```yaml
groups:
  - name: node-cpu-alerts
    rules:
      - alert: NodeHighCPUTime
        expr: |
          100 * (
            1 - avg by (job, instance) (
              rate(node_cpu_seconds_total{
                job="node",mode="idle"
              }[5m])
            )
          ) > 85
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High non-idle CPU on {{ $labels.instance }}"
          description: "Non-idle >85% across evaluations; check iowait, steal, per-core, load, and app latency."
```

Explanation:

- `[5m]` is the **rate calculation window**.
- `> 85` is the **percentage threshold** after multiplying by 100.
- `for: 10m` requires the expression to stay true across evaluations; it **does not** replace `[5m]` with 10 minutes of data.
- If the CPU metric vanishes completely, the alert produces an empty vector and **does not fire**. Pair it with separate alerts for `up`, missing targets, and monitored metric presence.

85% is purely illustrative. A batch worker can sit steadily at 95% CPU while perfectly healthy; a latency-sensitive service with one hot thread can degrade well below 85% host average. Production alerts should reflect **SLOs, run queues, saturation, virtualization environment, and workload profile**.

### 13.3. Alert for high VM steal

```yaml
groups:
  - name: node-virtualization
    rules:
      - alert: NodeCPUStealElevated
        expr: |
          100 * avg by (job, instance) (
            rate(node_cpu_seconds_total{
              job="node",mode="steal"
            }[5m])
          ) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "CPU steal >5% on {{ $labels.instance }}"
```

This example fits virtualized hosts with reliable `steal` metrics; do not apply it unchanged to bare-metal machines or every cloud setup. High steal alerts should prompt checking app performance and underlying vCPU allocation.

### 13.4. Validating rule files

```bash
promtool check rules node-cpu.rules.yml
```

This catches syntax/formatting errors in rule files. **It does not prove** targets emit the metric, `mode="idle"` exists, or thresholds fit. Test expressions against staging/production-like data and compare against real host utilities before enabling pages.

## 14. Runbook: CPU% Empty, Negative, Over 100, or Differing from `top`

When a syntactically valid CPU query returns unexpected numbers, trace from **target scrape → raw CPU series → per-core rate → aggregation → presentation**.

```mermaid
flowchart TD
    A["CPU% abnormal or missing"] --> B{"node-exporter UP?"}
    B -->|No| C["Check Targets, port 9100, network, and discovery"]
    B -->|Yes| D{"node_cpu_seconds_total mode=idle present?"}
    D -->|No| E["Check /metrics, collector,<br/>metric relabeling, and labels"]
    D -->|Yes| F{"Idle rate has enough samples?"}
    F -->|No| G["Check scrape interval,<br/>staleness, and count_over_time"]
    F -->|Yes| H{"Logical CPU count stable?"}
    H -->|No| I["Check hotplug, duplicate targets,<br/>and cluster/instance labels"]
    H -->|Yes| J["Compare window, iowait, steal,<br/>CPU quota, and OS tools"]
```

### 14.1. Diagnostic query set

**Scrape status:**

```promql
up{job="node"}
```

**Raw CPU idle counter per core:**

```promql
node_cpu_seconds_total{job="node",mode="idle"}
```

**Logical CPU count:**

```promql
count by (job, instance) (
  node_cpu_seconds_total{job="node",mode="idle"}
)
```

**Sample count in range per core:**

```promql
count_over_time(
  node_cpu_seconds_total{job="node",mode="idle"}[5m]
)
```

**Per-core idle rate:**

```promql
rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
```

**Host-wide non-idle %:**

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
  )
)
```

**CPU time breakdown by mode in core-equivalents:**

```promql
sum by (job, instance, mode) (
  rate(node_cpu_seconds_total{
    job="node",mode!~"guest|guest_nice"
  }[5m])
)
```

This breakdown is **not divided by core count yet**. For host-wide mode %, use the formula in section 7.1.

### 14.2. When `up=1` yet CPU metrics are missing

`up=1` proves HTTP scraping succeeded; it does not guarantee every expected metric was exported. Possible causes:

- The CPU collector is disabled or unsupported on that exporter/OS version.
- `metric_relabel_configs` dropped the metric after Prometheus fetched the endpoint.
- `job`/`mode` values differ from the example, causing the selector to return empty.
- The exporter emits invalid/stale timestamps or ingestion failed.
- A newly added target does not yet have enough samples for `rate(...[5m])`.

Inspect the endpoint body and Targets instead of plastering `or vector(0)` across queries. **No samples** is not **100% idle CPU**.

### 14.3. When CPU% is negative or >100%

On a stable Linux host with valid counters, per-core idle-rate stays near 0–1, so `100 × (1 - avg idle-rate)` stays near 0–100. If out of bounds:

1. Check if **`sum`** was used instead of **`avg`** across cores. `1 - sum(rate(idle))` on an 8-core host goes deeply negative.
2. Check for **double multiplication by 100** or Grafana treating a 0–1 ratio as 0–100.
3. Check for resets, CPU hotplug/offline events, scrape gaps, clock skew, or colliding host labels.
4. Check if you confused a **CPU-seconds counter** with a CPU% gauge from another exporter.
5. Check mode sets and exporter sources, especially in virtualized or container environments.

You can clamp strictly for **display** after investigating the source:

```promql
clamp_max(
  clamp_min(
    100 * (
      1 - avg by (job, instance) (
        rate(node_cpu_seconds_total{job="node",mode="idle"}[5m])
      )
    ),
    0
  ),
  100
)
```

**Never use clamp to cover up source-data bugs**; it masks counter/reset/label issues. Keep the unclamped expression available for comparison.

### 14.4. Why does it differ from `top` or `mpstat`?

Check each dimension:

- **Window:** `top` may look over a few seconds; `rate(...[5m])` averages five minutes.
- **Definition:** `top` splits `us,sy,ni,id,wa,hi,si,st`; `1 - idle` includes `wa` and `st`, whereas an execution report may not.
- **Scope:** host metrics, PIDs, and container metrics measure different layers.
- **Capacity:** host logical CPUs differ from Pod vCPU quotas/limits.
- **Timing:** restarts, missed scrapes, and timestamp skew can make historical queries differ from live readouts.

When comparing, match the same host, window, utilization definition, and compare modes, load, and application latency.

### 14.5. Host vanishes from discovery yet aggregates still return numbers

A query averaging CPU across hosts **that still have data** keeps returning results when one host drops from discovery. It cannot automatically count expected hosts. Compare active targets against expected inventory/workloads.

```promql
absent_over_time(node_cpu_seconds_total{
  job="node",mode="idle"
}[10m])
```

This fires only when **zero** matching series exist over 10 minutes. It **does not catch a single missing host** if other hosts still emit CPU metrics. Catching per-host loss requires an expected host list or per-host selectors.

## 15. Practice Exercises with Answers

### Exercise 1 — One core with idle-rate = 0.65

A logical CPU has:

```text
rate(node_cpu_seconds_total{cpu="0",mode="idle"}[5m]) ≈ 0.65
```

**Question:** What is that core's non-idle %?

**Answer:** `(1 - 0.65) × 100 = 35%`. From this figure alone, you cannot tell the breakdown among user/system, iowait, and steal within that 35%.

### Exercise 2 — Four uneven cores

Four cores have idle rates `0.85`, `0.50`, `1.00`, and `0.15`.

**Question:** What are the host non-idle % and core-equivalents?

**Answer:**

```text
avg(idle)  = (0.85+0.50+1.00+0.15)/4 = 0.625
non-idle%  = (1 - 0.625)×100 = 37.5%
busy cores = (1 - 0.625)×4 = 1.5
```

1.5 is **logical CPU equivalents**, not 1.5%.

### Exercise 3 — Two cores over 60 seconds

Two cores have `Δidle` of 40 and 55 CPU seconds over 60 wall-clock seconds.

**Question:** What are per-core non-idle %, host-wide %, and core-equivalents?

**Answer:**

```text
cpu0: (1 - 40/60)×100 ≈ 33.33%
cpu1: (1 - 55/60)×100 ≈  8.33%
host: (120 - (40+55))/120×100 ≈ 20.83%
cores: (120 - 95)/60 ≈ 0.4167
```

Do not add `33.33% + 8.33%` and call it host %; average across both cores.

### Exercise 4 — Non-idle vs. execution modes

A host reports `idle 65%`, `iowait 20%`, `steal 5%`, and `user/nice/system/irq/softirq` totaling 10%.

**Answer:** non-idle = `100 - 65 = 35%`. Selected execution portion = **10%**. The 25 percentage-point gap is `iowait` and `steal`; never call 35% application CPU execution time.

### Exercise 5 — Fixing negative output on an 8-core host

A teammate writes:

```promql
100 * (
  1 - sum by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

**Question:** Why can the result be negative? How do you fix it?

**Answer:** the summed idle rate across 8 cores might be ~6 CPU-seconds/second, giving `1 - 6 = -5`. For a 0–100 ratio, take the **average**, not the sum:

```promql
100 * (
  1 - avg by (instance) (
    rate(node_cpu_seconds_total{mode="idle"}[5m])
  )
)
```

In multi-cluster/multi-job setups, keep source-distinguishing labels too.

### Exercise 6 — Is 250% process CPU a bug?

`100 × rate(process_cpu_seconds_total[5m])` returns **250** for a multi-threaded process on an 8-logical-CPU host.

**Answer:** Not necessarily a bug. It means **250% of one logical CPU**, or **2.5 core-equivalents**. Relative to the host's 8 logical CPUs (with no other limits), that corresponds to `2.5/8 × 100 = 31.25%` of total host capacity. Do not call 250 "250% of total host capacity."

### Exercise 7 — Rate or irate for alerts?

A dashboard needs to spot short CPU spikes; an alert needs sustained CPU >85% over a meaningful interval.

**Answer:** the dashboard can use `irate(idle[2m])` before aggregating to catch spikes, noting it is noisy; the alert should prefer `rate(idle[5m])` with `for: 10m`, or SLO-appropriate durations. Never use `irate` for sustained alerts merely because it reacts faster.

### Exercise 8 — Container throttled while host is idle

Host non-idle is 20%, yet checkout Pod latency climbs and cgroup metrics show heavy CPU throttling.

**Answer:** The Pod is likely hitting its **CPU quota** despite spare host capacity. Check `container_cpu_usage_seconds_total`, limit/quota, throttling, worker count, and latency. Never use low host non-idle to rule out a container-level bottleneck.

### Exercise 9 — Load average is not %

A 16-logical-CPU host has `node_load1=8` and 20% non-idle CPU.

**Answer:** load per core is roughly `8/16 = 0.5`, **not 50% CPU**. Load can include tasks waiting on I/O; you cannot conclude host CPU is saturated from a single load number. Inspect CPU modes, run queue/PSI if available, and actual latency.

### Exercise 10 — Target vanished yet CPU=0?

A dashboard uses `... or vector(0)`, so after a host drops from discovery, it shows 0%.

**Answer:** That can be a **fake 0 from filling missing data**, not proof the host is idle. Distinguish `up=0` (scrape failed), absent `up` (target may have left discovery), and genuine idle CPU values. Coverage alerts require knowing expected host/target counts.

## 16. Common Failure Matrix

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| CPU% >100 or negative | Using `sum` instead of `avg`, wrong ×100, double-counted modes | Check formula and units |
| Host CPU% low yet single thread slow | One core saturated, single-threaded bottleneck | Check per-core CPU and profiler |
| High non-idle CPU, low execution CPU | Large `iowait` or `steal` | Break out modes; inspect I/O and hypervisor |
| High `node_load1` with low CPU% | Runnable/uninterruptible tasks waiting | Inspect run queue, I/O, PSI |
| Dashboard disagrees with `top` | Different windows, non-idle definition, or scope | Match host, window, and modes |
| `rate` returns empty | Fewer than 2 samples, wrong selector, brand-new exporter | Check `count_over_time` and Targets |
| `up=1` yet CPU metric missing | Collector disabled, relabel drop, different metric/labels | Check `/metrics` body and TSDB |
| CPU jumps after resize/scaling | Core count or quota changed | Check core count and capacity |
| CPU alert silent when host vanishes | Expression returns empty vector | Monitor target missing/coverage separately |
| Container CPU >100% | Normalized to **one core**, multi-threaded process | Convert to core-equivalents or % of quota |
| Host CPU idle while app throttled | Container hitting CPU limit | Inspect cgroup throttling and latency |
| Mode sum >100% | Adding `guest/guest_nice` on top of `user/nice` or bad labels | Exclude overlapping modes, verify source |
| One CPU mode rate drops abnormally | Kernel `iowait`, reset, timestamp, ingestion | Check mode, source, and window |
| Cluster average CPU looks normal after losing a node | Aggregating only remaining nodes | Cross-check expected inventory/replicas |

## 17. Real-Environment Deployment Checklist

| Check | Acceptance criterion |
| --- | --- |
| Right data source? | Linux host running Node Exporter exposing `node_cpu_seconds_total` |
| Collectors/modes verified? | Every `cpu` has an `idle` series; other modes checked |
| Same host scraped once? | No duplicate backend scrapes; stable target identity |
| Enough samples in rate window? | Matches `scrape_interval` and tolerates missed scrapes |
| Resets handled? | `rate()` on raw counters **before aggregation** |
| Normalized properly? | `avg` for host %; `sum` for core-equivalents |
| % vs. core-equivalents clear? | Dashboard/rule names explicitly state units |
| Utilization definition clear? | Non-idle includes `iowait`/`steal`; execution modes separated |
| No guest double-counting? | `guest/guest_nice` not summed separately alongside `user/nice` |
| Multi-cluster sources clean? | Preserve `cluster/job/instance` labels as needed |
| Separate from process/container? | Quotas, host capacity, and cgroups properly distinguished |
| Supporting saturation signals? | Load, CPU pressure/run queue, throttling, and latency |
| No-data detected? | Separate scrape/discovery/coverage alerts exist |
| Alerts tested? | PromQL, thresholds, `for`, SLOs, and rollouts verified |
| Exporter secured? | `/metrics` on controlled networks, not exposed publicly |

## 18. Summary

**Linux tracks CPU via cumulative time counters per core and mode.** Node Exporter exposes them as `node_cpu_seconds_total{cpu,mode}` in CPU seconds. To compute host CPU percentage over a window, convert counters into **per-second growth rates** using `rate()`, then normalize by logical CPU count.

Standard non-idle query:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[5m])
  )
)
```

Remember:

1. **`rate()` before `avg/sum`** when processing per-core counters.
2. **`avg(idle-rate)`** for host CPU percentage; **`sum(1-idle-rate)`** for core-equivalents.
3. **Non-idle differs from CPU execution** because it can include `iowait` and `steal`; CPU usage differs from load average and saturation.
4. **Host CPU differs from process/container CPU**; processes can span multiple cores, and containers can throttle even while the host sits idle.
5. **Missing data does not equal 0% CPU**; monitor scraping, discovery, labels, and expected host/replica counts.

When evaluating performance, pair non-idle %, per-core breakdown, mode shares, load, application latency, and quota/throttling metrics. Reading CPU time correctly is the foundation for meaningful Grafana dashboards and alerting rules rather than chasing an undefined percentage.

### Official references

- [Prometheus — Monitoring Linux host metrics with the Node Exporter](https://prometheus.io/docs/guides/node-exporter/): scraping Node Exporter and `node_cpu_seconds_total`.
- [Prometheus — Query functions: rate, irate, and increase](https://prometheus.io/docs/prometheus/latest/querying/functions/): counter rates, resets, extrapolation, and ordering before aggregation.
- [Prometheus — Operators and aggregation](https://prometheus.io/docs/prometheus/latest/querying/operators/): `avg by`, `sum by`, `count by`, and vector matching.
- [Linux kernel — The /proc Filesystem](https://www.kernel.org/doc/html/latest/filesystems/proc.html): `/proc/stat` fields, CPU time modes, and `iowait` caveats.
- [Linux proc_stat(5)](https://man7.org/linux/man-pages/man5/proc_stat.5.html): `user/nice/system/idle/iowait/irq/steal` and kernel tick units.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): expressions, `for`, and firing semantics.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing CPU calculations for dashboards and reuse.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): scrape jobs, relabeling, timeouts, and intervals.
