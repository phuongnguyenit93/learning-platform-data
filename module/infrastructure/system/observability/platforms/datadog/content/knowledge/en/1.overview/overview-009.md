# Learning Roadmap and Foundations in OS, Networking, JVM, and Cloud

Datadog helps centralize infrastructure and application data, yet reading that data accurately still requires understanding how the system actually works. A high memory chart might relate to JVM heap, off-heap memory, page cache, or container limits. A slow request might be burning CPU, waiting on a connection pool, resolving DNS, or calling a distant service. The same outward symptom can lead to several different hypotheses.

The roadmap in this lesson aims at using Datadog for observability, investigation, and operations: knowing how to ask questions, verify data quality, connect metrics with logs and traces, and confirm the impact of a change. Operating systems, networking, JVM, and cloud are the four foundational knowledge areas that enable doing so.

Learners do not need to become experts in all four areas before starting. You can learn iteratively: understand one concept, create a small scenario, inspect signals in Datadog, and explain what was just observed.

## 1. Define the destination with practical capabilities

After the foundational roadmap, learners should be able to:

1. Identify a service, environment, and the resources serving it.
2. Explain key indicators for traffic, errors, latency, and resource usage.
3. Trace a data source from emission to queryability in Datadog.
4. Use metrics to measure impact scope, traces to locate operations, and logs to read specific context.
5. Read JVM signals well enough to distinguish heap, CPU, GC, thread, and common wait issues.
6. Correlate application data with hosts, containers, cloud services, and deployment changes.
7. Build dashboards and monitors with clear units, scopes, owners, and missing-data handling.
8. Explain choices around tags, sampling, volume, and retention based on investigative needs and cost.

A critical skill is distinguishing **what was observed**, **the hypothesis under test**, and **an evidence-backed conclusion**. For example, "CPU is high at the same time as latency" is an observation; "CPU is the primary cause of slowness" is a hypothesis requiring further verification.

## 2. Prepare a controllable learning environment

A small learning environment can include:

```text
Test client
  → an HTTP application
  → a dependency such as a database or mock service

Datadog Agent or supported collection path
  → Datadog: metrics, logs, traces, and other enabled data
```

If the target includes the JVM, pick a simple Java application as the subject of observation. It can run directly on a test host or in a container, depending on what the environment supports. You only need enough components to see the relationship between application and resources; you do not need to build a large distributed cluster right away.

Before inducing failure scenarios, define:

- Testing scope and operational permissions.
- How to start, stop, and restore the application.
- Bounded test traffic and how to stop traffic generation.
- What data is allowed to be sent to the observability system.
- Collection budget and active features.
- Consistent tags, such as `service:learning-api`, `env:lab`, and a meaningful version.

Do not use request identifiers or a new random value per run as tags on every metric. Detailed attributes belong in the appropriate signal type and must follow the learning environment's data policy.

### Record for each lab session

Each test should leave a brief note:

| Item | Content |
| --- | --- |
| Question | What do you want to learn about the system? |
| Baseline conditions | Version, resource limits, request type, and traffic |
| Change | One intentional change |
| Expectation | Which signals are expected to change, and why? |
| Observation | Actual data and time range |
| Conclusion | Supporting evidence, missing evidence, and next steps |
| Recovery | How to verify the environment returned to the expected state |

Changing one factor at a time helps link cause to symptom. If you simultaneously raise load, lower CPU, and alter network config, a slower result becomes hard to explain.

## 3. Operating system foundations

### 3.1. Processes, threads, and the scheduler

Applications run as one or more processes. Each process can have multiple threads. The scheduler distributes CPU time across runnable threads.

A thread existing does not mean it is constantly consuming CPU. It may be waiting on I/O, waiting on locks, sleeping, or waiting for new work. Thus, rising thread count is just one signal; read it alongside thread states and workload volume.

Concepts to understand:

- PID to identify a process within the observed OS scope.
- Threads and multiple threads competing for CPU or shared resources.
- Context switches, when CPU switches from one task to another.
- Run queue or the degree to which runnable tasks must wait for CPU.
- Process or container resource limits.

A CPU value of "100%" must be interpreted according to the tool and scope. Some tools express it relative to one logical core, while some charts normalize across total cores or allocated limits. Before concluding "CPU is saturated," verify the denominator of that percentage.

### 3.2. Load average and CPU utilization are different

On Linux, load average reflects the number of tasks running or waiting in states counted toward load, including certain types of I/O wait. It is not CPU percentage.

High load with low CPU can suggest tasks are waiting on another resource. Conversely, high CPU can be reasonable when an application processes heavy workloads while latency still meets targets.

When investigating, cross-check:

- CPU used by the application versus system overhead.
- Actual core count or CPU limits.
- Signs of throttling if running with CPU quotas.
- Application throughput and latency.
- Wait sources such as I/O, locks, or internal pools.

### 3.3. Memory has multiple layers

| Concept | General meaning | How to read in investigations |
| --- | --- | --- |
| Physical memory | Host RAM or RAM of the resource scope under inspection | Cross-check actual allocation capacity and process demand |
| Virtual memory | Address space a process can use | Not equivalent to the amount of RAM the process occupies |
| RSS | Process memory pages resident in RAM as measured by the tool | May include regions outside the application heap |
| Page cache | OS memory used to cache file data for access | Partially reclaimable; "low free" alone is insufficient to conclude RAM exhaustion |
| Swap | Mechanism moving certain memory pages to storage per config | Heavy swap activity can correlate with memory pressure and latency |
| Container limits | Resource boundaries applied to a group of processes | Processes can hit limits even while the host still has free RAM |

In Datadog, know whether a metric measures the host, container, or process. All three perspectives can be accurate yet have different denominators and scopes.

For example, a container may have a memory limit far below host RAM. Plenty of free host memory does not prove the containerized app still has room to allocate. A process terminated due to memory pressure or limits must also be distinguished from an allocation error logged by the application.

### 3.4. Disk, filesystem, and I/O

Distinguish between:

- Free capacity vs. read/write performance.
- Bytes read/written vs. I/O operation counts.
- Throughput vs. operation latency.
- Data capacity vs. available inodes on filesystems using inodes.
- Application I/O wait vs. the state of storage resources the application actually uses.

Free disk space does not guarantee fast database queries. An application can wait on storage due to throughput limits, device latency, synchronous flushes, or contention with other workloads.

Logs also use I/O. Excessive logging can raise resource usage and put pressure on the collection pipeline itself. Read log volume alongside traffic and logging config changes.

### 3.5. Basic tools worth knowing how to read

In a suitable Linux environment, the following commands can support local cross-checking:

```bash
# View processes and selected resource info
ps -eo pid,comm,%cpu,%mem,rss

# View memory within the scope visible to the command environment
free -h

# View filesystem capacity
df -h

# View listening TCP sockets
ss -lnt
```

Syntax and visibility depend on OS, installed tools, and permissions. Inside a container, visible data may differ from running directly on the host. Point-in-time results also do not necessarily match a chart aggregated over a time window.

**Foundational lab:** hold traffic steady, inspect the application process, host/container data, and latency in Datadog. Then change a resource limit in the test environment, and record which metrics reflect the change and their measurement scope.

## 4. Networking foundations

### 4.1. Breaking a request into stages

A request to an external service may pass through:

```text
Service name
  → DNS resolution
  → address and network route selection
  → TCP connection setup if needed
  → TLS negotiation if using HTTPS
  → sending HTTP request
  → waiting for receiving application processing
  → receiving response payload
```

Connections can be reused, so not every request pays DNS, TCP, and TLS costs identically. A healthy connection pool can make setup costs appear less frequently after startup.

A long HTTP call span indicates the scope of the call, yet granularity on each sub-stage depends on instrumentation. Do not assume every trace automatically separates DNS, connection setup, and server-side processing.

### 4.2. DNS, addresses, ports, and protocols

Learners should understand:

- DNS maps names to address info according to resolution and caching mechanisms.
- IP and port identify connection endpoints within the corresponding network context.
- TCP provides a reliable byte stream at the transport layer; applications still must handle timeouts and connection errors.
- UDP sends datagrams with different guarantees than TCP; sending does not prove the final receiver processed it.
- TLS authenticates and secures connections per certificate config and participating parties.
- HTTP status reflects outcomes at the HTTP layer, without describing every underlying cause on its own.

A DNS error, a TLS error, and an HTTP 503 can all prevent users from completing an operation yet require different investigative paths. Logs and spans should retain error types cleanly enough to distinguish them.

### 4.3. Timeouts, retries, and connection pools

An application can have timeouts for connection setup, read duration, or total operation duration. Exact names and semantics depend on libraries. When reading timeout errors, identify which stage timed out and which side decided to abort waiting.

Retries can improve resilience against transient failures, yet they can also:

- Lengthen how long users wait.
- Multiply calls hitting an already overloaded dependency.
- Produce multiple error records for a request that ultimately succeeded.
- Repeat an operation with side effects if proper safety mechanisms are missing.

Finite connection pools also introduce wait time. A request can stall before ever being sent over the network. Looking only at the receiving server's processing time can miss pool-wait time on the caller side.

### 4.4. Proxies, NAT, and load balancers change the view

Clients may traverse multiple intermediaries before reaching the application. The address seen at the server may be a proxy or load balancer rather than the user's origin address. Forwarding headers must be handled according to the system's trust rules, as client-supplied data is not inherently trustworthy.

Load balancers have their own timeouts and health checks. A server may be running yet fail criteria to receive traffic. An error response from a proxy can also occur before a request ever reaches the application.

When investigating in Datadog, compare data across layers: client, load balancer, service, and dependency. Timing discrepancies between layers can help locate unobserved segments.

### 4.5. Reading network data types

| Signal | Questions it can support |
| --- | --- |
| Network traffic in bytes | Was there a major shift in transferred data volume? |
| Connection counts | Is the app opening too many or accumulating connections? |
| Connection errors and timeouts | Under what conditions did communication fail? |
| Call latency in traces | Which dependency is the request waiting on and for how long? |
| Load balancer metrics | Is the intermediate layer reporting errors or lacking healthy backends? |
| Application and proxy logs | Which side recorded the error, with what code, and when? |

Network observability capabilities in Datadog depend on integrations, enabled data, and access scope. Do not expect a single chart to answer every networking question without checking its underlying data source.

**Foundational lab:** make a call to a test dependency, measuring normal behavior and when the dependency responds slowly. Compare caller latency, receiver processing time, and timeout logs if any. Explain which timing segments were measured directly and which remain unmeasured.

## 5. JVM foundations

The JVM is a runtime environment inside an OS process. Observing the JVM requires combining the runtime view with process, container, and service views.

### 5.1. Memory layers of a Java application

A high-level visualization:

```text
Host or container memory limit
└─ Java process
   ├─ Java heap
   ├─ Class metadata and runtime structures
   ├─ Thread stacks
   ├─ Compiled code and internal regions
   ├─ Direct/native buffers and native libraries
   └─ Other memory regions per runtime and application
```

This list emphasizes that heap is only one part. The heap limit is not the total process memory limit. Setting heap close to the container limit can leave too little headroom for other regions.

Key questions:

- How do used heap, committed heap, and max heap limit differ?
- Does rising RSS accompany rising post-GC heap usage?
- Are thread counts or direct buffers increasing?
- Is the process hitting container limits or being terminated by the OS?
- Are there JVM allocation error logs, or only signs that the process vanished?

Do not take a low-heap chart as definitive proof that the process has no memory pressure.

### 5.2. Allocation and garbage collection

The application creates objects, and the garbage collector reclaims memory from unreachable objects per collector mechanics. Different collectors have different designs and metrics, so a single detailed model should not be forced onto every JVM.

At a foundational level, understand:

- Allocation rate: how fast the application creates objects.
- Live data set: memory still retained after appropriate collection cycles.
- GC frequency and duration.
- Pause intervals that can affect request progress.
- CPU overhead of memory management activity.

A sawtooth heap chart rising and falling can be normal activity. An upward trend in live memory under comparable load can warrant further inspection, though it is not yet proof of a memory leak. Caches, request mix, warm-up data, or traffic shifts can also contribute.

When viewing GC in Datadog, cross-check pauses, CPU, allocation, and application latency over the same interval. Total GC time over one minute does not indicate which requests were affected or how pauses were distributed.

### 5.3. Threads, locks, and pools

Java applications typically maintain pools for request handling, background jobs, and connections. These limits can cause waiting even when CPU and heap remain low.

Thread states are diagnostic data that must be read in context. For instance, a thread in `RUNNABLE` state does not always prove it is actively consuming CPU at the sampling instant. `BLOCKED` in Java's thread model relates to waiting on a monitor lock; other kinds of waiting may manifest under other states.

Questions to ask:

- Are pools running out of workers or connections?
- Are queues growing and wait times lengthening?
- Are many threads waiting on the same lock or dependency?
- Does adding threads raise throughput or merely raise contention?
- Does point-in-time state match multi-minute trends?

Thread dumps show stacks and states at a single instant; profiles show aggregated activity over time. Each tool has a different scope of evidence.

### 5.4. JIT, warm-up, and steady state

The JVM loads classes and compiles code during execution. Performance right after startup can differ from when the application has warmed up, caches are populated, and connections are established.

Comparing two versions requires noting process age, traffic distribution, and resource conditions. If the new version just started while the old version has been running long, part of the difference may stem from warm-up.

Deploy events, startup times, and the `version` tag help place runtime figures into that context.

### 5.5. Connecting JVM data with APM and profilers

| Data | Role in investigation |
| --- | --- |
| JVM metrics | Observe heap, GC, thread, and runtime trends per collected data |
| Process/container metrics | Check CPU, total memory, and limits outside the JVM |
| APM traces | Identify operations or dependencies consuming request time |
| Application logs | Read errors, states, and business context |
| Profiles | Find stacks or functions tied to supported resources and profile types |

Traces answer "where did the request go and which operation was slow"; profiles can answer more deeply about execution code inside the process. If requests mostly wait on an external service, a CPU profile may not expose the main source of latency.

**Foundational lab:** run an endpoint performing moderate data processing, recording baseline heap, GC, CPU, and latency. Then alter one behavior such as allocation rate or wait time in a test dependency. Explain why two situations can both slow requests yet leave different runtime footprints.

## 6. Cloud and container foundations

### 6.1. Identifying resource boundaries

Concepts to know include:

- Account, project, or subscription as administrative and resource boundaries per provider.
- Region and availability zone describing location and failure domains at appropriate levels.
- VMs as compute units with an OS; containers as a way to package and isolate processes on the underlying platform.
- Managed services where part of operations is handled by the provider.
- Load balancers, databases, caches, queues, and storage with distinct metrics, limits, and failure modes.

A service can run across many instances, pods, or VMs. Ephemeral physical resources must not break the ability to search by the logical identity of the service.

### 6.2. Short-lived resources and autoscaling

Autoscaling changes resource counts per policy. When reading metrics, distinguish:

- Total load across the entire service.
- Average or distribution of load per instance.
- Number of ready serving instances.
- Provisioned capacity and utilization of that capacity.

For example, average CPU per instance dropping after scaling out does not necessarily mean each request became cheaper. Total CPU may increase or stay constant while load spreads across more instances.

A replacement container gets a new ID while still belonging to the same service. Stable tags like service, environment, cluster, or region enable tracking across resource lifecycles. Granular resource identifiers remain useful when investigating a specific instance.

### 6.3. IAM and integration permissions

Cloud integrations need proper permissions to read or receive selected data. Learners should understand roles, policies, and permission scope well enough to distinguish:

- No resource exists.
- The resource exists, yet the integration lacks read permission.
- Metadata read permission exists, yet permission for the required data type is missing.
- Data resides in a different account or region from the viewed scope.

Permissions should match the required job. Avoid granting overly broad permissions to mask a lack of understanding of what the integration actually needs. Keys, tokens, and credentials must be managed via the environment's secret mechanisms.

### 6.4. Latency and semantics of cloud metrics

Provider metrics may be published at intervals and arrive after measurement time. Aggregation type, units, and update cadence of each metric must be read accurately.

A provider-reported average rate does not necessarily equal a rate calculated from request data inside the application. A load balancer metric may include or exclude cases differently from a service metric.

When connecting cloud data with Datadog, verify resource identifiers, regions, units, windows, and latency. Monitors evaluating too close to real time may encounter windows with incomplete data.

### 6.5. Operational responsibility still needs clear assignment

With managed databases, application teams still need to understand connection pools, queries, timeouts, and load levels. A provider managing part of the infrastructure does not mean all performance issues are resolved automatically.

For any incident, identify which team can inspect or change each layer: application, cluster, network, managed service, and cloud account. Dashboards and notifications should route issues to the right accountable owners.

**Foundational lab:** pick a cloud or container resource you are permitted to observe. Link it to a service, identify its region or cluster, inspect replacement/scaling events if available, and explain the impact on aggregate charts versus per-instance charts.

## 7. Phased Datadog learning roadmap with outputs

The stages below can be iterated in increasing complexity. Learners who already have foundational knowledge can use the outputs for self-assessment and move quickly through familiar parts.

| Stage | Focus | Accompanying foundation | Required output |
| --- | --- | --- | --- |
| 1 | Identify system and signals | Services, processes, requests, time units | Diagram of services, dependencies, and existing signals |
| 2 | Infrastructure collection | CPU, memory, disk, containers | Queryable host/container data with known measurement scope |
| 3 | Structured logs | Timestamps, levels, identifiers, sensitive data | Finding an operation by attributes and explaining parsers |
| 4 | APM and correlation | HTTP, tracing context, timeouts, retries | A meaningful trace and link to logs when configured |
| 5 | JVM and profiles | Heap, GC, threads, JIT, process resources | Evidence-backed analysis of a CPU, memory, or wait scenario |
| 6 | Cloud and multi-resource systems | IAM, regions, managed services, autoscaling | Connecting dynamic resources to services and understanding data lag |
| 7 | Dashboards and monitors | Aggregations, time windows, thresholds, missing data | Readable dashboard; monitor with owner and verified behavior |
| 8 | Operations and collection optimization | Investigation, cardinality, sampling, retention | An investigation report and a data/cost improvement proposal |

### Stage 1: ask questions before opening tools

Pick a journey like "user calls endpoint and receives result." Identify which services participate, which dependencies can cause slowness, and what counts as a successful outcome.

Categorize questions:

- Health: is it failing or slow?
- Scope: how many requests, services, or regions are affected?
- Mechanism: where does time or error occur?
- Change: what was recently deployed or reconfigured?

The output is an initial observability map. Explicitly note parts lacking data; do not assume the system is already adequately instrumented.

### Stage 2: prove infrastructure data follows the right path

Verify sources, collectors, and where data appears. Pick a few basic metrics and explain their units, associated hosts/containers, and update cadence.

You do not need a large dashboard yet. One properly understood chart is worth more than many widgets with unclear scope.

### Stage 3: make logs searchable and understandable

Standardize timestamp, service, environment, level, and investigative fields. Find a concrete operation and confirm data was parsed properly.

Practice distinguishing "no logs" from "mismatched filter." Check source read permissions, time range, pipelines, and data policies before concluding the application did not execute that branch.

### Stage 4: trace requests across dependencies

Start with a normal request, then inspect a slow request. Read parent spans, child spans, overlapping durations, and waiting operations.

Practice linking logs to traces using the appropriate correlation mechanism. Verify context propagates across service boundaries, rather than only checking that each service has isolated traces.

### Stage 5: explain what happens inside the JVM

Compare JVM metrics against total process and container resources. Pick a concrete question, such as "does rising latency coincide with GC pauses?" or "which stack concentrates CPU usage?".

Use the profiler when the environment supports the required profile type. Specify time range and service/version; do not turn a whole-process profile into proof for a single request without corresponding linkage.

### Stage 6: preserve context when resources change

Observe scaling, instance replacement, or new version deployments. Compare stable logical tags against short-lived resource identifiers.

Check at what cadence and lag cloud service data actually arrives in observation. Use those findings when designing monitors.

### Stage 7: turn data into actionable signals

Dashboards must answer the chosen questions: throughput, errors, latency, and related resources or dependencies. Set clear units and scopes.

Monitors need operational meaning, accurate queries, windows, thresholds, missing-data policies, and targets. Test detection, notification, and recovery in an authorized test environment.

### Stage 8: investigate and improve

Create a controlled test scenario and write a short report:

1. Symptoms and impact scope.
2. Timeline with change markers.
3. Tested hypotheses.
4. Metrics, logs, traces, or profiles supporting conclusions.
5. Mitigation actions and recovery evidence.
6. Data blind spots and one prioritized next improvement.

Then review which data was useful, which data was repetitive or unused, which tags grew too many values, and which collection policies need adjustment.

## 8. Choosing deeper tracks by role

| Role or need | Areas to study more deeply | Desired outcome |
| --- | --- | --- |
| Java Backend | JVM, instrumentation, queries, pools, and dependencies | Explain latency and resource usage down to code or operation level |
| Infrastructure / SRE | OS, containers, networking, cloud, alerting | Isolate failure domains and respond reliably as resources shift |
| Platform team | Collection, tags, correlation, permissions, and cost | Establish shared standards and reduce blind spots across services |
| Service owner | User journeys, errors, latency, dashboards, operations | Know service health and have clear response paths when impacted |

All tracks still need a shared foundation. Application engineers need to understand container limits; infrastructure engineers need to understand that a request may be waiting on pools or retries inside the application.

## 9. Learning approaches that easily mislead

### Learning by screen names

Knowing how to open a page is a UI skill. To investigate, you must know how data on that page is generated, sampled, aggregated, and filtered. For every new screen, ask which hypothesis it helps test.

### Trying to memorize every metric

Metric counts can be huge and vary by integration. A more sustainable approach is understanding quantities, units, sources, and scopes, then finding the metric matching your question.

### Treating correlated data as causation

Deployment, CPU, and latency rising together create an investigative lead. Conclusions require mechanism, scope, and verification. Maintain the separation between observation and hypothesis in notes.

### Ignoring missing data

An empty chart can reflect lost telemetry. Learning how to check collection pipelines, timestamps, and filters is part of observability capability, not merely initial setup work.

### Turning on all data from the start

High volume can make finding information harder and raise costs. Expand collection around unanswered questions, keep signals essential for critical incidents, and review choices after each lab session.

### Comparing under non-equivalent conditions

Two versions must be compared with matching traffic, resources, process age, and request mix. A change in caching or autoscaling can skew interpretation if you look only at a single average.

## 10. Self-assessment before moving to major labs

You can use the following questions to check readiness:

1. If CPU shows 100%, where do I check the denominator and resource limit?
2. If RSS is high while heap is low, which other regions will I inspect?
3. If requests are slow while CPU is low, which wait sources are worth checking?
4. Using which data do I distinguish DNS, connection, TLS, HTTP errors, and timeouts?
5. How do retries alter call counts, latency, and error log counts?
6. Do I know which host/container or cloud resource the service is running on?
7. When an instance is replaced, can I still find history by service and version?
8. If data is missing, in what order do I know how to inspect source, collector, pipeline, and query?
9. Can I explain the difference between a trace retained for investigation and a metric covering all traffic?
10. Do I know what scope a monitor evaluates, how it handles missing data, and where it sends notifications?
11. Can I name one useful tag and one tag carrying high-cardinality risk?
12. After a change, do I have enough data to confirm recovery or am I only seeing a dropping chart?

You do not need to answer every question on the first pass. Unanswered questions become inputs for the next practice cycle. As each session yields a clearer diagram, a better-understood measurement, or an investigation backed by stronger evidence, learners move toward proactively operating systems with Datadog.
