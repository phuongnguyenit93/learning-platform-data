# Live Processes and Resource Usage Analysis

When a host spikes in CPU or a container nears its memory limit, aggregate charts only tell you where pressure is occurring. Live Processes helps take the next step: which process is using resources, which workload it belongs to, when it started, and how it changes when the system slows down or fails?

In this lesson, you will enable process collection per environment, narrow investigation scope, read CPU and memory in context, and correlate with containers, logs, and traces. The goal is to produce evidence for operational decisions rather than acting on a process merely because it sits at the top of a list.

## 1. Placing Live Processes in the right observation layer

A service can run many processes across multiple hosts or containers. Each layer answers a different question:

| Observation layer | Primary question | Examples |
|---|---|---|
| Host | Is the machine short on shared resources? | Busy CPU, dropping usable RAM |
| Container or pod | How is the workload constrained or allocated resources? | Memory limit, CPU throttling |
| Process | Which process is consuming resources? | JVM, worker, sidecar |
| Runtime | How are resources used inside the runtime? | Heap, GC, threads |
| Trace | Where does a specific request spend time? | Slow dependency call |
| Profile | Which function or stack consumes resources? | CPU hotspot, allocation |
| Log | What events or errors occurred? | Retries, timeouts, exceptions |

Live Processes does not replace a profiler or runtime metrics. It helps locate the right process and context so you can pick the next tool.

For example, a host runs checkout, a backup task, and the Agent. Host CPU rising does not mean checkout is using more CPU. If backup accounts for the increase, the investigation path differs from a checkout JVM running continuous GC.

### Identifying a process

Record at least the following observable details:

- Host or node.
- Container/pod if applicable.
- PID.
- Start time.
- Command or executable.
- User and available tags.
- Observation timestamp.

PIDs can be reused. Two snapshots hours apart with the same PID do not prove they belong to the same process lifecycle.

Inside containers, the PID viewed from the container namespace may differ from the PID viewed from the host. Cross-check container, executable, and start time before concluding data is duplicated or wrong.

## 2. Collection prerequisites and viewing permissions

You need an active Agent, the feature enabled for your account, permissions to view the data, and configuration permitting process collection in your deployment environment.

Before configuring, verify:

| Prerequisite | How to confirm |
|---|---|
| Agent on the right host/node | Hostname and tags match the workload |
| Process collection enabled | Effective configuration and Agent status |
| Agent sees the required process scope | Host/container environment and corresponding permissions |
| Data sent successfully | Endpoint diagnostics, send errors, and queues |
| Account can view the feature | Permissions and product entitlement in the organization |
| Sufficient metadata to filter | Tags actually appear in collected data |

Agent configuration also depends on infrastructure mode and version. Choosing a mode controls Agent behavior and does not alter the organization's product entitlements. [Configure Agent infrastructure modes](https://docs.datadoghq.com/agent/configuration/infrastructure-modes/).

Do not use "host metrics are already visible" as proof that process collection is enabled. These are separate collection components that must be verified individually.

## 3. Enabling collection per Agent deployment method

### Agent on Linux or Windows

In the main Agent configuration, the collection block looks like:

```yaml
process_config:
  process_collection:
    enabled: true
```

After changing it, restart the Agent using your service management mechanism. Environment variables can override the configuration file. [Live Processes configuration](https://docs.datadoghq.com/infrastructure/process/).

This is a snippet to merge into the existing file, not a complete `datadog.yaml` file. Do not create two competing `process_config` keys in the same configuration.

### Datadog Operator on Kubernetes

If the Agent is managed by the Operator, update the configuration at the management source rather than editing files directly inside the Pod:

```yaml
spec:
  features:
    liveProcessCollection:
      enabled: true
```

The Operator also provides options for handling process arguments. Check the schema of your deployed version. [Configure the Datadog Operator](https://docs.datadoghq.com/containers/datadog_operator/configuration/).

The snippet above illustrates only the part to merge into the existing resource. Credentials and other Agent settings continue to be managed according to your actual deployment.

### Helm, Docker, and other environments

Follow the guide matching your deployment type. A Helm configuration cannot be pasted verbatim into `datadog.yaml`; container environment variables must also be passed into the correct Agent container.

When the Agent runs inside a container, verify what the Agent can actually see. If it only sees a restricted namespace or limited metadata, flipping a single collection flag is not enough to capture full host data.

### Reading status on newer Agents

On Linux, starting with Agent 7.65.0, container/process collection may run inside the core Agent by default. Check the `Process Component` section rather than looking solely for a separate `process-agent` process. [Optimized process collection footprint](https://docs.datadoghq.com/infrastructure/process/#optimized-process-collection-footprint).

When inspecting status, check the latest collection time, process count, queue, and submission errors if those fields appear in your running version.

A sufficiently clear technical verification is: effective configuration is enabled, the collector is running, data is updating, and a test process can be located accurately. Merely seeing `enabled: true` in a file does not satisfy that entire chain.

## 4. Start searching with a concrete question

Example investigation question:

> During the window when checkout latency spiked, which process on the affected instances showed a CPU or RSS increase unlike the rest of the group?

Select the right time range and scope before sorting. If you leave the entire organization selected, an unrelated large process may always rank at the top.

You can use tag filters and text search. The following queries are examples and only work when actual data carries those tags:

```text
env:production service:checkout
host:app-node-07
kube_namespace:payments kube_deployment:checkout
command:java
```

Service name does not always equal executable name. Many different services run `java` or `python`. Combine workload metadata to avoid grouping the wrong processes together.

Live Processes text search is a fuzzy match on command/path, not an arbitrary regex language. [Live Processes queries](https://docs.datadoghq.com/infrastructure/process/#queries).

### Narrow down step by step

1. Select environment and incident time window.
2. Select service or workload.
3. Narrow down to the affected host, pod, or container.
4. Inspect corresponding processes.
5. Sort by the resource under investigation.
6. Open process details and check lifecycle and graphs.

If results are empty, relax filters one by one to find which condition excluded the data. Do not grant extra privileges immediately before knowing whether filters, time window, or collection caused it.

### Searching by command is not enough for long-term operations

Querying `java` might find the target process today, yet a monitor built on it could catch every JVM on the host tomorrow. Use stable tags whenever possible; inspect matching results before saving a query or creating an alert.

## 5. Reading CPU with explicit denominator and time window

CPU utilization is derived from CPU time over an interval. A useful numerical model:

```text
Equivalent CPU cores
  = incremental CPU time / elapsed wall-clock time
```

For example, a process uses 6 CPU-seconds total over 2 seconds of real time:

```text
6 / 2 = 3 equivalent cores
```

On an 8-logical-CPU host, that corresponds to 37.5% of total 8-CPU capacity if normalized to the host. Under a representation where one core equals 100%, the same usage may be shown as 300%.

This is an example to understand conventions, not a claim that every Datadog column uses the same normalization. Read the name, unit, and description of the field you are viewing before comparing with OS tools.

### Four questions to answer when CPU is high

| Question | Why it matters |
|---|---|
| What is CPU normalized against? | Single core, whole host, or another limit |
| What window does the value belong to? | Snapshot, average, or a wide window |
| How much work does the process have? | Higher load may explain higher CPU |
| Is the service impacted? | Latency, errors, queues, and throughput |

A worker with high CPU that completes its batch on time may be operating efficiently. An API with only moderately elevated CPU that has hit its container quota may be under severe pressure.

### Separating user CPU and system CPU when available

- User CPU suggests time spent running code in user space.
- System CPU suggests time spent by the kernel performing work on behalf of the process.
- High total CPU alone does not tell you which specific function is the hotspot.

If user CPU rises alongside throughput, check processing cost per unit of work. If system CPU rises unusually, also inspect I/O, network, syscalls, or context switching appropriate to the workload.

These clues help choose the next verification step. They are not sufficient by themselves to prove root cause.

## 6. Analyzing memory: RSS, virtual memory, and heap

On Linux, RSS relates to resident memory portions of a process; virtual memory describes address space. Kernel documentation also notes that certain RSS statistics may not be completely exact at every instant. [Linux /proc filesystem](https://www.kernel.org/doc/html/latest/filesystems/proc.html).

| Quantity | How to use during investigation | Should not directly infer |
|---|---|---|
| RSS | Track resident footprint and trends | All of it is application heap |
| Virtual memory | Understand mapped/used address space | This is physical RAM currently occupied |
| Heap used | Analyze runtime heap portion | Total process footprint |
| Container memory | View usage within cgroup/container scope | Always equal to sum of process RSS |
| Host memory available | Assess host-wide pressure | One process alone caused all pressure |

A JVM has RSS larger than heap used because of stacks, code, native regions, and other components. Reducing heap does not prove it will fix RSS growth.

Summing RSS across multiple processes can double count shared pages. Therefore, do not use that sum as an exact balance sheet against host RAM.

### On Windows

Memory metric names and concepts must be checked against working set, private bytes, commit, and virtual size. Windows can run short on memory due to RAM pressure or hitting the commit limit; these two situations require different observations. [Windows memory metrics in Datadog](https://docs.datadoghq.com/metrics/guide/windows-memory-metrics-in-datadog/).

Do not transfer Linux memory interpretations verbatim to Windows just because both tables have columns containing "RSS" or "virtual".

### Observing trends instead of concluding from a single peak

Suppose a worker's RSS rises from 400 MiB to 600 MiB over 40 minutes under relatively steady load:

```text
Average growth rate = (600 - 400) / 40 = 5 MiB/minute
```

This data shows a trend worth investigating. It does not prove a memory leak. Distinguish:

- Warm-up or caches reaching steady state.
- Increase in concurrent work in flight.
- A new release changing memory requirements.
- Heap growing and dropping with GC.
- Native memory growing while heap remains relatively steady.
- Process lifecycle changing due to restarts.

If the process restarted in the middle of the interval, do not connect two separate lifecycles into one continuous upward line and calculate a leak rate.

## 7. Reading process resources within container boundaries

Containers have different resource limits than the host. On Linux cgroup v2, CPU can be constrained by quota/period; memory accounting covers a broader scope than a single process's RSS. [Linux cgroup v2](https://www.kernel.org/doc/html/latest/admin-guide/cgroup-v2.html).

For example, a host has 16 logical CPUs, and a container is limited to the equivalent of 1 CPU. A process using nearly 1 CPU may already be hitting its allocated capacity even though the host has plenty of free CPU.

Therefore, when an API slows down, compare:

| Layer | Data to inspect |
|---|---|
| Host | CPU, memory pressure, remaining capacity |
| Container | Usage, limits, throttling, restarts |
| Pod/workload | Replica count, rollouts, node placement |
| Process | CPU, RSS, lifecycle, count |
| Service | Latency, errors, throughput |

Do not increase worker counts just because the host has spare CPU if the container remains bound by quota and memory limits. Increasing concurrency can increase contention or memory pressure.

### Main process and sidecars

A pod can contain the application, a proxy, a log forwarder, and helpers. The highest resource-consuming process is not guaranteed to be the main application.

Match the process to the right container. If a proxy's CPU rises with network traffic, check proxy behavior before tuning the JVM. If a log forwarder's memory rises as log backlog grows, the pressure source differs from an application heap leak.

A container or pod restart is a key lifecycle event. When a "process disappears", inspect workload status and restart events before assuming process collection dropped data.

## 8. I/O, threads, and open files expand hypotheses

Available fields depend on OS, Agent, permissions, and configuration. Do not treat an empty column as zero.

Live Processes I/O and open-files statistics may require `system-probe` with the process module enabled:

```yaml
system_probe_config:
  process_config:
    enabled: true
```

This configuration belongs in `system-probe.yaml`, separate from the process collection flag in the main configuration. [Live Processes I/O stats](https://docs.datadoghq.com/infrastructure/process/#io-stats).

Only apply on supported environments and established deployment mechanisms. Do not copy configuration into the wrong file or assume enabling process collection automatically provides all I/O statistics.

### Forming questions per signal

| Signal | Hypothesis to test next |
|---|---|
| Rising reads/writes | Backup, flush, batch, or increased data access |
| Steadily rising open files | Unclosed file/socket handles or rising concurrency |
| Rising threads | Thread pool, load, or thread creation failure |
| Low CPU with high latency | Waiting on I/O, locks, network, or other resource starvation |
| Rising context switches | High runnable work or scheduling contention |

These signals have multiple causes. For instance, open files rising with traffic and dropping as load falls can be normal behavior. Rising threads do not prove a thread leak if a pool is scaling within design bounds.

Read units to distinguish cumulative total bytes from bytes per second. If it is a counter, rate calculations must account for resets when the process restarts.

## 9. Comparing by group to find outliers

A "top CPU" list is useful but insufficient. Two different questions require two different aggregations:

| Goal | Suitable view |
|---|---|
| Which workload consumes the most total resources? | Sum grouped meaningfully |
| Which instance differs from the other instances? | Distribution and outliers across instances |
| Is one process unusually large? | Individual process values |
| Did most processes rise together? | Average, percentiles, and count |
| Did total rise due to scale-out or per-process growth? | Compare total, average, and process count |

For example:

| Time | Worker count | Average RSS per worker | Illustrative total RSS |
|---|---:|---:|---:|
| Before scaling | 4 | 300 MiB | 1,200 MiB |
| After scaling | 8 | 300 MiB | 2,400 MiB |

The total doubled because process count increased. There is no indication that per-worker footprint grew.

Another example has 9 processes using 200 MiB and 1 process using 1,200 MiB. The average is 300 MiB, which can mask a massive outlier. You need to look at individual processes or distributions.

### Using CPU and RSS together

Live Processes offers a scatter plot to compare two quantities; check the selected grouping and aggregation. [Live Processes scatter plot](https://docs.datadoghq.com/infrastructure/process/#scatter-plot).

An illustrative interpretation:

- High CPU, relatively stable RSS: prioritize inspecting load and CPU profiles.
- Rising RSS, stable CPU: prioritize inspecting memory and work lifecycles.
- Both rising: inspect workload growth, caching, GC, or version changes.
- Both low while the service is slow: look for waits and dependencies.

These regions only categorize investigation directions. They are not automated diagnostic rules.

## 10. Incident investigation workflow

### Step 1: record impact

Start from the service symptom: rising p95 latency, errors, queue depth, or delayed batches. Select windows before, during, and after the incident.

Note the timezone and times of deploys, scaling, or configuration changes. Keep the same time range when comparing data.

### Step 2: determine scope

Did the incident happen on one host, one pod, one availability zone, or the entire service? Filter to the right scope before looking at processes.

If only one node is affected, compare other processes on that node. If all instances increased resource usage together after a deploy, prioritize comparing versions and application behavior.

### Step 3: find processes contributing to the change

Inspect CPU, RSS, and relevant fields. Record command, start time, container, and user if available.

Do not just note the largest process; look for the process whose change matches the incident timeline.

### Step 4: formulate a falsifiable hypothesis

For example:

```text
Hypothesis:
A data compression job running on the same node reduces CPU available to checkout.

Evidence needed:
- The job started before checkout slowed down.
- The job's CPU rose during the exact window.
- Affected nodes differ from nodes not running the job.
- When the job ends, checkout symptoms drop under comparable load.
```

If the evidence does not match, pivot to another hypothesis. Two lines rising together is not enough to conclude causality.

### Step 5: use corroborating signals

From the process, continue to host/container metrics, logs, traces, or profiles. Look for evidence explaining the mechanism causing slowness.

### Step 6: choose an action and re-measure

Actions may include adjusting batch schedules, limiting concurrency, fixing retries, optimizing code, or adjusting resource configuration. Choose based on the confirmed cause.

After the change, re-measure both service symptoms and resources. Lower CPU alongside a steep drop in throughput is not necessarily a good outcome.

## 11. Correlating with traces, logs, and profiles

In Trace View, related processes are tied to the service's host or pod at request time. This provides infrastructure context; it does not prove that all CPU of that process was caused by that span. The related processes feature does not apply to browser and serverless traces. [Datadog Trace View](https://docs.datadoghq.com/tracing/trace_explorer/trace_view/).

Checkout investigation example:

```mermaid
flowchart TD
    L[Checkout latency increases] --> T[Trace slow request]
    T --> P[Related host/pod and process]
    P --> C[CPU, RSS, and lifecycle]
    C --> A[Profile or runtime metrics]
    T --> G[Logs in the same time and context]
    A --> H[Root-cause hypothesis]
    G --> H
```

### When CPU increases

Find profiles for the same service, version, and time range if profiling is collected. Compare against a normal baseline under comparable load. Profiles help move from "JVM uses CPU" to "which stack consumes CPU".

### When memory increases

Compare RSS with heap used, GC, native memory if available, process age, and concurrent work. An RSS chart alone does not tell you which object holds memory.

### When CPU is low but requests are slow

Check traces for waits on databases, HTTP dependencies, or queues. Add network metrics and timeout logs when needed.

### When a process restarts

Check logs before the restart time, container termination reason, and related events. Looking only at the new healthy process can miss the lifecycle that caused the incident.

When saving evidence, use query links with fixed time ranges and metadata scrubbed of sensitive information. A screenshot of a list without timestamps or scope is very hard to reuse.

## 12. Understanding resolution and missing data

According to current documentation, processes are typically collected at 10-second resolution; while interacting with Live Processes, 2-second data can be displayed. Historical data remains at standard resolution; real-time mode stops after 30 minutes. [Real-time process monitoring](https://docs.datadoghq.com/infrastructure/process/#real-time-monitoring).

Analytical implications:

- Very brief spikes may be smoothed out when aggregated.
- Short-lived processes may not appear in snapshots.
- A disappearing process may have exited, restarted, or fallen outside collection scope.
- Delayed or missing data is not equivalent to a process using 0 CPU.

### Order of checks when no data appears

| Check | Question |
|---|---|
| Time | Are you viewing the exact time when the process existed? |
| Filter | Which tag or text filter excluded the process? |
| Lifecycle | Did the workload restart or terminate? |
| Agent | Is the collector updating, are there submission errors? |
| Scope | Can the Agent see the required namespace/processes? |
| Permissions | Are fields restricted due to OS permissions? |
| Feature | Do the account and configuration meet requirements? |

A process count of 0 and missing data must be handled differently in alerts. A monitoring system losing its transport path is not evidence that the application stopped.

## 13. Distinguishing Live Processes from Process Check

Datadog also has a Processes integration, commonly called Process Check. It collects metrics for configured process groups and can use service checks to track instance counts. This is a different mechanism from enabling Live Processes. [Processes integration](https://docs.datadoghq.com/integrations/process/).

| Aspect | Live Processes | Process Check |
|---|---|---|
| Primary use | Exploring and investigating processes | Monitoring configured processes |
| Scope selection | Queries and tags in process data | Instance configuration and matching |
| Output | Process UI experience and related data | Integration metrics/service checks |
| Config verification | Process collection and actual data | `process` check in Agent status |
| Shared word "process" | Not enough to assume same feature | Must read the exact data type |

Do not enable Process Check and assume Live Processes will have data, or look up `system.processes.*` metrics and treat them as a 1-to-1 copy of every Live Processes column.

If one tool shows a different value from another, first compare scope, units, interval, aggregation, and matching rules. Two different process sets can produce two accurate numbers that cannot be directly compared.

## 14. Retaining long-term trends with process-based metrics

According to current documentation, Live Processes data is retained for 36 hours; process-based metrics can support long-term analysis with 15-month retention. These metrics are custom metrics. Before creating them, choose bounded scopes and dimensions. [Increase Process Retention](https://docs.datadoghq.com/infrastructure/process/increase_process_retention/).

An illustrative design:

```text
Goal:
Track RSS of the checkout workers group before and after deployment.

Filter:
Tags identifying the exact workload group.

Measure:
RSS using a verified field and unit.

Group by:
Environment, service, version if present and meaningful.

Do not group by default on:
PID, full command line, or continuously changing identifiers.
```

Metric definitions rely on supported tag filters; do not assume every fuzzy text query in Live Processes translates directly into metric configuration. Metric tags must be chosen explicitly. [Create process-based metrics](https://docs.datadoghq.com/infrastructure/process/increase_process_retention/).

### Choosing aggregations by question

| Question | Input to retain |
|---|---|
| Total workload footprint | Sum over meaningful groups |
| How much does a typical process use? | Distribution or average accompanied by count |
| Are there memory outliers? | Max or appropriate percentile |
| Why did total increase after scaling? | Count alongside per-process metrics |
| Did a release change footprint? | Version groups with comparable data |

Do not use p99 of RSS across processes to describe p99 request latency. Those are two different populations and two different quantities.

Aggregated metrics also cannot restore full process metadata once its retention expires. If an incident report is needed, save conclusions and appropriate evidence links during the investigation.

## 15. Creating purpose-built alerts

A Live Process Monitor evaluates the number of processes matching a scope; it is not an automatic CPU monitor. Datadog recommends it for long-lived processes and notes that processes lasting under 20 seconds can make the monitor unstable. [Live Process Monitor](https://docs.datadoghq.com/monitors/types/process/).

### Alerting on process count

For example, a non-containerized daemon needs at least one instance on every selected host.

The design must specify:

- Which processes match.
- Which hosts must actually run the daemon.
- Grouping per host versus fleet total.
- Evaluation window.
- Behavior on missing data.
- Deploy or maintenance windows.

If you only alert on total process count across the fleet, a host running an extra instance can mask another host missing one. Grouping must reflect operational requirements.

### Alerting on resources

If the goal is sustained high CPU or RSS, use the appropriate metric and monitor on that metric. Cross-check errors or latency if the alert needs to reflect service impact.

A fixed CPU threshold does not fit every workload. Batch workers, low-traffic APIs, and network proxies have different normal baselines. Base thresholds on measurements, allocated capacity, and actionable conditions.

Alert messages should include service, host/container, time scope, and investigation links. Do not put the entire command line into notifications because it may contain parameters that should not be shared.

## 16. Protecting command arguments and metadata

Process arguments can contain tokens, paths, or identifiers. The Agent's default scrubbing is one layer of protection and does not guarantee catching every secret named with application-specific parameters.

In the main configuration, you can add keywords or strip all arguments when appropriate:

```yaml
process_config:
  process_collection:
    enabled: true
  scrub_args: true
  custom_sensitive_words:
    - partner_token
    - signing_secret
  strip_proc_arguments: true
```

In this example, `strip_proc_arguments: true` opts to remove arguments; the keyword list is useful when policy allows keeping scrubbed arguments. These are choices to decide based on observability needs. [Process arguments scrubbing](https://docs.datadoghq.com/infrastructure/process/#process-arguments-scrubbing).

Before rolling out broadly, verify using a test process with dummy values and representative arguments. Check whether collected data conforms to policy.

Do not pass secrets on the command line merely because scrubbing is enabled. Use the application's secret management mechanism. When tagging processes from commands, extract only bounded, non-sensitive values.

### Observing the Agent's own footprint

Datadog lists several causes for high Agent resource usage, such as high metric/log volume or too many check instances. You can use Live Processes alongside Agent status to identify the component involved. [High CPU or Memory Consumption](https://docs.datadoghq.com/agent/troubleshooting/high_memory_usage/).

Do not disable all monitoring immediately upon seeing the Agent among top CPU consumers. Measure usage, data volume, and actual impact; then tune collection with a clear cause.

## 17. Case study: checkout slows down when batch runs on the same node

A checkout service experiences p95 latency jumping from 180 ms to 700 ms at 02:00. Request volume is relatively steady, and errors have not increased yet. Host CPU rises, yet service-wide charts do not show which process caused the change.

### Initial observations

| Data | Hypothetical observation |
|---|---|
| Scope | Two nodes in the same workload group |
| Checkout process | CPU near normal levels |
| Batch process | Started at 01:59, CPU surged sharply |
| Checkout RSS | No significant upward trend |
| Trace | Processing wait time increased |
| Other nodes | Not running batch, latency barely changed |

This is exercise data, not measurements from a real system.

### Forming a hypothesis

The batch job creates CPU contention on shared nodes. The team needs to verify resource limits, runnable work levels, and correlation with the schedule. Merely seeing high CPU on batch is not enough to conclude.

### Verification

In a controlled test, the team shifts the batch schedule or placement per an agreed plan, keeps checkout load comparable, and compares latency and CPU. At the same time, they confirm the batch job still finishes on time.

If checkout improves and other evidence aligns, the hypothesis is strengthened. If not, continue looking for dependencies or container limits.

### What to report

Reports should state processes, scope, timing, service impact, actions tested, and comparison results. Avoid generic conclusions like "high CPU so restart", because restarting can destroy evidence and does not fix contention mechanics.

## 18. Practice exercise

Perform on a managed learning or staging environment:

1. Confirm the Agent is collecting processes and locate a test process.
2. Record identity including host/container, PID, start time, and safe command.
3. Generate time-bounded CPU load using a tool permitted by the environment.
4. Observe the process, container, and host during the same window.
5. Create a bounded memory allocation batch or use a sample workload.
6. Compare RSS with runtime metrics if available.
7. Pick a slow request and inspect traces/logs at the same timestamp.
8. Record missing fields and the verified reasons.
9. Design a long-term metric with bounded dimensions.
10. Design a count or resource monitor matching an exact goal.

You do not need to push workloads to OOM or disrupt services to complete the exercise. Use bounded loads that terminate on a predetermined lifecycle.

The expected deliverable is an evidence table:

| Item | Learner's notes |
|---|---|
| Investigation question | Which resource rose, what was the impact |
| Scope and time | Host/workload, observation timestamps |
| Process identity | PID paired with lifecycle and environment |
| CPU/memory conventions | Units, denominators, aggregations |
| Correlated evidence | Containers, traces, logs, or profiles |
| Hypothesis | Testable or falsifiable |
| Next action | With rationale and evaluation criteria |
| Data limitations | Resolution, missing fields, retention |
| Collection controls | Arguments, tags, and metric cost |

A strong analysis connects service symptoms to the right process and resource boundaries, while clearly separating what was observed, what is inferred, and what verification check comes next.