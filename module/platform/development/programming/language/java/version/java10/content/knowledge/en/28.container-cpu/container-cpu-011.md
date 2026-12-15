# Evaluating CPU Limits Alongside Latency, Throughput, and Queues in Java Containers (Java 10+)

## 1. Objectives and Key Takeaways

When running a Java application in Docker, Kubernetes, or a Linux container environment using **cgroups**, the number of CPUs the JVM **sees**, the amount of **CPU time Linux allows**, the rate at which **requests enter the application**, the **request processing capacity**, and **queue depth** are **different** quantities.

Starting in **Java 10**, HotSpot supports detecting container resource limits (JDK-8146115). Current JDKs continue to provide **`-XX:+UseContainerSupport`**, `Runtime.getRuntime().availableProcessors()`, and logging tools to observe this configuration. However, **container awareness does not mean Java automatically guarantees low latency or caps queues to match CPU capacity**.

A common causal chain when a workload is CPU-constrained:

~~~text
CPU quota / CPU affinity / CPU contention
                |
                v
CPU time actually usable by the container
                |
                v
Request serving capacity (service capacity)
                |
         arrival rate rises
                |
                v
CPU saturation / throttling / scheduling wait
                |
                v
Execution time + wait time increase
                |
                v
Queues, in-flight requests, timeouts increase
                |
                v
p95/p99 latency degrades, goodput fails to rise proportionally
~~~

**Do not use a single number—such as `availableProcessors() == 2` or 70% CPU utilization—to conclude how many requests/second the system can handle.** Combine **actual quota, CPU demand per request, throttling, throughput, latency percentiles, and queue depth** through load-tested measurements.

## 2. Four Easily Confused Things: Requests, Limits, Cpuset, and Active Processors

### 2.1. CPU Request in Kubernetes

Example container:

~~~yaml
resources:
  requests:
    cpu: "500m"
  limits:
    cpu: "1500m"
~~~

- `500m` = **0.5 CPU** declared as a **CPU request** for the scheduler and weight-sharing under contention.
- `1500m` = **1.5 CPUs** as a **CPU limit** if the cluster/runtime enforces it via CFS bandwidth quota.
- These values are in **CPU core-equivalents**, not Java thread counts.
- CPU request **does not guarantee the container has 0.5 exclusive physical core at all times**; CPU limit **does not lock the container onto 1.5 fixed cores**.

In typical Linux Kubernetes setups, CPU limits are enforced by kubelet via **CFS quota**. A workload can run across multiple logical CPUs briefly and then have its CPU time capped within the quota period.

### 2.2. CPU Quota in cgroups v2

On Linux cgroups v2, `cpu.max` expresses CPU bandwidth limits with two values:

~~~text
$MAX $PERIOD
~~~

Example:

~~~text
150000 100000
~~~

This means the group may consume up to **150,000 microseconds of CPU time** per **100,000-microsecond** period. That is **1.5 CPU-equivalents** on average per quota/period, not "one and a half dedicated physical CPUs."

Formula:

\[
\text{quota cores} = \frac{\text{quota time}}{\text{period time}}
\]

With `150000/100000`, the result is **1.5**.

If it is:

~~~text
max 100000
~~~

then **this cgroup sets no CPU bandwidth cap at `cpu.max`**, yet it may still be constrained by cpuset, node contention, or a **parent cgroup**. "No limit in this file" **does not guarantee unlimited CPU**.

### 2.3. CPU Affinity / Cpuset

`cpuset.cpus.effective` and Linux CPU affinity decide **which logical CPUs** the process is allowed to run on. Example:

~~~text
0-3
~~~

denotes four permitted logical CPU IDs, yet if `cpu.max` sets a 1.5 quota, the **long-term CPU budget remains 1.5 CPU-equivalents**, not 4 CPU-equivalents.

Distinguish:

- **cpuset/affinity**: **where** execution is allowed.
- **quota/period**: how much **CPU time** is available before waiting for the next allocation.
- **request/weight**: relative priority under **resource contention**.
- **CPU utilization**: how much is actually used, per the observation tool's **denominator definition**.

### 2.4. `Runtime.availableProcessors()`

In Java:

~~~java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println(processors);
~~~

This is an **integer reported to the JVM**, used by certain heuristics when sizing GC workers, `ForkJoinPool`, or default thread pools. It **does not directly represent cgroup quota length as a floating-point number**.

For example, a container with a **1.5 CPU** quota: a modern HotSpot may report **2 active processors** due to rounding and applying affinity/cgroup rules. The number 2 **does not mean the container is guaranteed 2 continuous CPU times**.

You can also force a value on the JVM:

~~~bash
java -XX:ActiveProcessorCount=2 -jar app.jar
~~~

**`-XX:ActiveProcessorCount=2` grants no extra CPU to the container and sets no Linux quota.** It only overrides the processor count HotSpot uses/exposes for related decisions. If a container is limited to 1.5 CPUs, setting the flag to 4 **does not raise the limit** to 4 CPUs.

## 3. What Still Applies in Current JDKs?

This lesson is studied in the context of **Java 10**, yet must apply insights **that remain accurate today**:

- Java 10 introduced container-awareness into HotSpot to choose appropriate resources instead of always using host specs.
- On modern Linux HotSpot, container support **is enabled by default** when supported; `-XX:-UseContainerSupport` disables it intentionally and **should not be used as a default configuration**.
- On cgroups v2 systems, read `cpu.max`, `cpu.stat`, `cpuset.cpus.effective`, and `cpu.pressure` when files/cgroup controllers support them.
- **Since JDK 19**, HotSpot **no longer uses `cpu.shares` by default to compute active processor count**; CPU shares/weights are relative priority hints, **not hard CPU quotas**. Do not rely on old Java 10/11 guides stating CPU shares always turn into a JVM CPU count cap.
- JVM versions, container metric reading, and tunables can vary across HotSpot releases and Linux cgroup versions; **verify the actual JDK** before explaining measurements.

**Do not suggest deprecated flags to restore old CPU shares interpretation** purely for "compatibility" if current architecture does not require it. Clearly define CPU requests, limits, and workload types.

## 4. Three Core Metrics: Throughput, Latency, and Queues

### 4.1. Throughput — Completion Rate

**Throughput** is the amount of work completed over a time interval, such as **requests/second (RPS)**, **messages/second**, or **batches/second**.

\[
\text{throughput} = \frac{\text{completed requests}}{\text{measurement duration (seconds)}}
\]

Distinguish:

- **Arrivals / offered load**: requests **entering**.
- **Completions**: requests **finished**.
- **Goodput**: **successful, valid requests meeting business criteria** per second.
- **Rejected / failed / timed out**: may not count toward goodput even if appearing in HTTP counters.

A system may receive **100 RPS**, actually complete **60 RPS**, while **40 RPS wait, fail, or get rejected**. Reporting "100 RPS throughput" then is misleading if the tool is measuring **arrivals**.

### 4.2. Latency — How Long a Request Waits

A request may pass through:

~~~text
queue wait → scheduling wait → service/CPU work → I/O wait → response
~~~

Measure percentiles from the **client/load-generator side**:

- **p50**: median latency.
- **p95**: 95% of observations do not exceed the p95 threshold.
- **p99**: 99% of observations do not exceed the p99 threshold.

**p99 = 500 ms does not mean every request is under 500 ms.** Some requests can still be slower; percentiles only describe the observed distribution over a specific measurement window.

Typically, **p95/p99 rise early when queueing or throttling occurs**, even while p50 remains relatively good.

### 4.3. Queue Depth and Queue Wait

- **Queue depth**: how many work items are waiting in an executor, broker, socket accept queue, or business queue.
- **Queue wait time**: time from when work enters the queue until a worker actually starts processing it.
- **In-flight**: requests currently inside the system (queued + actively processing, depending on metric definition).
- **Queue capacity**: cap on waiting tasks if the queue is bounded.

**Queue depth = 0 does not prove the system has enough CPU**, because requests may be queueing **upstream**, waiting in the kernel, at the client, or already rejected before entering the queue.

To evaluate properly, know **which queue** is measured and its work boundary.

## 5. CPU Capacity Model: An Upper Bound, Not a Benchmark

Suppose each CPU-bound request truly needs an average of `S_CPU` milliseconds of CPU time and the container has a budget of `C` CPU-equivalents.

An **idealized back-of-the-envelope upper bound**:

\[
\text{capacity RPS (ideal)} \approx \frac{C \times 1000}{S_{\mathrm{CPU,ms}}}
\]

Example:

- CPU quota: **1.5 CPUs**.
- CPU time needed per request: **30 ms**.
- Ideal capacity: **1.5 × 1000 / 30 = 50 requests/second**.

This is a **simplified model**, assuming relatively steady CPU time/request, minimal GC/JIT/context-switching overhead, and sufficient parallelism. **Do not publish "50 RPS" as a real SLA** without load testing.

### Case A — Arrivals 40 RPS

\[
\rho = \frac{\lambda}{\mu} = \frac{40}{50} = 0.8
\]

- Demand equals **80% of ideal capacity**.
- On average capacity terms, the system can be stable if load distribution and overhead permit.
- Yet bursts, queueing, and p99 spikes still exist; **80% does not guarantee good p99**.

### Case B — Arrivals 70 RPS

\[
\rho = \frac{70}{50} = 1.4
\]

- Demand is **140% of ideal capacity**.
- If arrivals stay at 70 RPS, max capacity is around 50 RPS, and **without dropping/rejecting**, backlog tends to grow:

\[
\Delta Q \approx (70 - 50) \times t
\]

- After **10 seconds**, backlog is **roughly 200 requests** per the ideal model.
- If the queue is bounded, the system will start **rejecting, timing out, or applying backpressure** instead of growing the queue indefinitely.

**Technical note:** under sustained overload, the system is **not in steady state**. Do not apply steady-state formulas such as Little's Law unconditionally to predict latency while queues grow without bound.

## 6. Little's Law and the Relationship Between Concurrency, Latency, and Throughput

**Little's Law** is a useful tool relating average work items in the system, completion rate, and average residence time:

\[
L = \lambda W
\]

Under steady-state conditions and identical measurement boundaries:

- `L`: average number of **in-flight** requests.
- `λ`: rate of requests **passing through the system** (requests/second).
- `W`: **average time** a request spends in the system (seconds).

Example at steady state:

- Throughput: **40 RPS**.
- Mean response time: **0.1 seconds (100 ms)**.

Then:

\[
L = 40 \times 0.1 = 4
\]

On average, about **4 requests are inside the system**.

**Do not replace W with p95 or p99** and call it standard Little's Law: the formula uses the **mean**, not a percentile. Nor should you plug offered load 70 RPS in as steady-state throughput when the server completes only 50 RPS and queues are growing.

### Why Do Queues Degrade Latency?

When arrivals approach service capacity, brief fluctuations in service time and bursts force many requests to wait. In real workloads, as `ρ` approaches 1, **queue wait can grow nonlinearly**; p95/p99 often surge sharply before throughput visibly drops.

This explains a commonly observed pattern:

~~~text
Increase offered load from 30 → 40 → 50 → 70 RPS

Completed throughput: rises steadily then begins to flatten
Queue depth:          small then rises rapidly
p95/p99 latency:      rises sharply
Timeouts/rejections:  may appear once capacity is exceeded
~~~

This is a **qualitative behavioral pattern**, not measured data from a specific application.

## 7. CPU Throttling: Why Can p99 Be Bad Below 100% CPU?

On Linux CFS, once a cgroup exhausts its allocated **CPU time quota** for a **period**, the kernel can **throttle** further execution until the quota is replenished.

Example with `cpu.max = 150000 100000`:

- In a 100 ms period, the container has a total budget of 150 ms CPU time summed across running CPUs.
- Multiple workers can consume quota **simultaneously across multiple logical CPUs**, exhausting the budget early in the period.
- Afterward, tasks must wait for the next quota. For latency-sensitive requests, this wait increases **scheduler wait** and **tail latency**.

**This is not CPU pinning.** A container can run briefly across more logical CPUs than its quota cores and then get throttled.

### Metrics to Observe

On cgroups v2:

~~~bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpuset.cpus.effective
cat /sys/fs/cgroup/cpu.pressure
~~~

**Paths assume** the process sees cgroup v2 files at the standard mount root. In different namespaces/containers, mount paths or present files may differ; inspect `/proc/self/cgroup` and mount configs when needed. **Do not open these paths on Windows as if they were a Linux container's cgroups**.

Sample `cpu.stat` contents:

~~~text
usage_usec 125000000
user_usec 100000000
system_usec 25000000
nr_periods 10000
nr_throttled 1500
throttled_usec 8000000
~~~

**These are hypothetical example numbers, not a sample measured from a cluster.**

Explanation:

- `usage_usec`: CPU time used per file definition.
- `user_usec` and `system_usec`: user/kernel CPU split.
- `nr_periods`: number of CPU bandwidth controller periods.
- `nr_throttled`: number of periods where throttling occurred.
- `throttled_usec`: cumulative throttle duration per kernel mechanism; read as **deltas over a measurement interval**.

### Computing the Ratio of Throttled Periods

Measure at two timestamps `t0, t1`:

\[
\mathrm{throttledPeriodRatio}
=\frac{\Delta \mathrm{nr\_throttled}}
{\Delta \mathrm{nr\_periods}}
\]

Example: over 60 seconds there are **600 periods** and **120 throttled periods**:

~~~text
throttled-period ratio = 120 / 600 = 20%
~~~

**Do not report "CPU throttled 20% of the time"** from this division alone. It is the ratio of **periods that experienced throttling**, not the percentage of stopped CPU time or percentage of slow requests.

Similarly, do not read `throttled_usec` as the wait time of **a single specific request**. Consider kernel/cgroup traits, possible ancestor cgroup effects, and correlation with latency metrics.

### CPU Usage Percentage Needs the Right Denominator

A metric like:

~~~text
rate(container_cpu_usage_seconds_total[5m])
~~~

typically represents **CPU cores in use** (CPU-seconds/second), not automatically a percentage of quota. To normalize against CPU limit, divide CPU usage cores **by quota cores**; against CPU request uses yet another denominator.

Do not directly compare "70% CPU" between two dashboards if one is **% of node**, another is **% of container limit**, and another is **% of CPU request**.

## 8. Requests, Limits, and CPU Pressure in Kubernetes

Kubernetes commonly uses:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cpu-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cpu-demo
  template:
    metadata:
      labels:
        app: cpu-demo
    spec:
      containers:
        - name: app
          image: example.invalid/java-app:demo
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1500m"
              memory: "1Gi"
~~~

**This is an illustrative configuration**, using a **non-existent placeholder image**; do not apply the file directly for deployment. The CPU values merely illustrate:

- **Request 500m** helps the scheduler compute resources and guides weight/shares.
- **Limit 1500m** sets a CPU bandwidth cap if enforced.
- **Replica count 2** can distribute total traffic, though load balancing and backend capacity still determine effectiveness.

When the node faces CPU contention, request can affect **relative priority**, whereas limit is the **ceiling**. CPU usage below limit yet high latency **can also be caused by I/O, locks, GC, upstream, network, or queueing**, not always CPU throttling.

### Checking Configuration on the Cluster

~~~bash
kubectl describe pod POD_NAME
kubectl top pod POD_NAME --containers
~~~

Replace `POD_NAME` with the pod to inspect. `kubectl top` gives point-in-time metrics (if Metrics Server is installed), **not replacing** time series from Prometheus/JFR/tracing.

### When Using HPA

CPU-based HPA typically computes utilization against **CPU requests**, not CPU limits. If CPU request is configured abnormally low, HPA may see high utilization; if a relevant container lacks a request, CPU-based scaling may not work as expected. Therefore, do not treat an HPA target as sole proof that a container still has capacity to meet latency SLOs.

**Scale-out** can increase total capacity when workloads are distributed and downstream dependencies allow. Yet if the bottleneck lies in **a shared database**, adding replicas is not guaranteed to reduce latency.

## 9. JVM Container Awareness and Thread Pool Sizing

The JVM can use effective processor count to select:

- Default GC worker counts.
- Certain JIT compiler heuristics.
- `ForkJoinPool.commonPool()` parallelism.
- Thread pools or libraries self-designed from `availableProcessors()`.

Example:

~~~java
int cpuCount = Runtime.getRuntime().availableProcessors();
int workers = Math.max(1, cpuCount);
~~~

This is an **illustrative code snippet**, which should not be applied blindly to size pools for every workload.

### `ActiveProcessorCount` Does Not Change CPU Quota

~~~bash
java -XX:ActiveProcessorCount=2 -jar app.jar
~~~

This flag can make `Runtime.availableProcessors()` print 2 and alter how HotSpot chooses thread counts. Yet it **does not edit `cpu.max`**, grants no extra CPU time from the kernel, and guarantees no two dedicated physical cores.

Conversely, if a container has a 1.5 CPU quota and HotSpot reports 2, that **is probably not a bug**. The JVM reports **an integer used for heuristics**; quota is a **real-numbered time budget**.

### CPU-Bound Pools

For tasks doing almost purely CPU computation, too many platform threads usually **do not raise throughput** past the CPU quota, and even add context switches, stack memory, and scheduler overhead.

### I/O-Bound Pools

If tasks mostly wait on I/O, appropriate concurrency can **exceed CPU count**. Yet you must still bound downstream resources (DB connections, sockets), and especially monitor **queueing and backpressure**.

### Virtual Threads

Java 21 provides **virtual threads**, useful for many I/O-waiting tasks. However, **virtual threads create no extra CPU quota** and do not change maximum CPU-bound capacity. If thousands of virtual threads execute CPU-bound computation concurrently under a small quota, contention and latency can still degrade.

## 10. Queues: Where CPU Bottlenecks Turn into Latency

A request pipeline diagram:

~~~text
Client → Load Balancer → HTTP server → Executor queue → Worker CPU
                               |                 |
                             timeout           throttle
                               |                 |
                               +----> response / error
~~~

In many Java systems, the **executor queue** is where pressure becomes clearly observable.

With `ThreadPoolExecutor`:

- `corePoolSize`: core worker count.
- `maximumPoolSize`: worker ceiling per pool policy.
- `BlockingQueue<Runnable>`: holds waiting tasks.
- `RejectedExecutionHandler`: handles rejections due to pool shutdown or saturation.
- `getQueue().size()`: current queue depth, a **snapshot**, not history/percentiles.

### Unbounded Queues Easily Hide Overload

`new LinkedBlockingQueue<>()` without an explicit capacity can accept vast numbers of tasks. When core threads are busy, the queue grows instead of expanding toward `maximumPoolSize` the way many people expect.

`ThreadPoolExecutor` Javadoc states clearly: **an unbounded queue effectively neutralizes `maximumPoolSize`** when all core workers are busy.

Consequences:

- Processing throughput does not increase automatically.
- Latency rises because tasks wait.
- Heap retention grows with queue length.
- Requests already timed out on the client side may still consume resources to process later unless properly canceled.

### Bounded Queue + Rejection + Backpressure

An `ArrayBlockingQueue<>(N)` caps waiting tasks. When full and the pool cannot add workers:

- `AbortPolicy` throws `RejectedExecutionException`.
- `CallerRunsPolicy` lets the caller run the task, creating a throttling effect on the producer; however, be careful if the caller is an event loop or latency-sensitive.
- Other drop policies can lose work, **and must not be used unconditionally for critical business tasks**.

**There is no single queue size right for every system.** Choose according to arrival bursts, service-time variance, latency budget, and client retry capability.

## 11. Java 17+ Program Illustrating the Capacity Model and Bounded Queue

This program has **two independent parts in purpose**:

1. **Ideal capacity model**: takes a 1.5 CPU quota and 30 ms CPU time/request to compute expected throughput and backlog. It is **not a real CPU benchmark**.
2. **Bounded queue test**: uses a `ThreadPoolExecutor` with one worker and queue capacity of two tasks. A `CountDownLatch` intentionally holds the worker so we deterministically verify the queue fills up and one request gets rejected.

**Specifically:** `-XX:ActiveProcessorCount=2` in the run command simply keeps the CPU count output **stable when testing on JDK 24**; it **does not simulate a 1.5 CPU cgroup quota**. The 1.5 quota in the model section is a **hypothetical input**, not the machine's real quota.

Save as **`CpuQuotaQueueDemo.java`**:

~~~java
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class CpuQuotaQueueDemo {

    public static void main(String[] args)
            throws InterruptedException {

        System.out.println("activeProcessors="
                + Runtime.getRuntime().availableProcessors());

        // Hypothetical capacity model; does not measure real CPU quota.
        double quotaCores = 1.5;
        double cpuMillisPerRequest = 30.0;
        double idealCapacity =
                quotaCores * 1000.0 / cpuMillisPerRequest;

        double lowArrival = 40.0;
        double highArrival = 70.0;

        System.out.printf(Locale.ROOT,
                "idealCapacityRps=%.1f%n", idealCapacity);
        System.out.printf(Locale.ROOT,
                "lowDemandRatio=%.0f%%%n",
                lowArrival / idealCapacity * 100.0);
        System.out.printf(Locale.ROOT,
                "highDemandRatio=%.0f%%%n",
                highArrival / idealCapacity * 100.0);
        System.out.printf(Locale.ROOT,
                "backlogGrowthRps=%.1f%n",
                highArrival - idealCapacity);
        System.out.printf(Locale.ROOT,
                "backlogAfter10s=%.0f%n",
                (highArrival - idealCapacity) * 10.0);
        System.out.printf(Locale.ROOT,
                "littleLawL=%.1f%n", lowArrival * 0.1);

        // Queue test independent of the CPU model above.
        CountDownLatch workerStarted = new CountDownLatch(1);
        CountDownLatch releaseWorker = new CountDownLatch(1);
        AtomicInteger completed = new AtomicInteger();

        ThreadPoolExecutor pool = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(2),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            // First task keeps worker busy until main releases it.
            pool.execute(() -> {
                workerStarted.countDown();
                try {
                    releaseWorker.await();
                    completed.incrementAndGet();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });

            workerStarted.await();

            // Worker is busy; next two tasks sit in the queue.
            pool.execute(completed::incrementAndGet);
            pool.execute(completed::incrementAndGet);

            System.out.println("queuedBeforeRelease="
                    + pool.getQueue().size());

            int rejected = 0;
            try {
                pool.execute(completed::incrementAndGet);
            } catch (RejectedExecutionException ex) {
                rejected++;
            }
            System.out.println("rejected=" + rejected);

            releaseWorker.countDown();
            pool.shutdown();

            boolean terminated =
                    pool.awaitTermination(10, TimeUnit.SECONDS);
            System.out.println("terminated=" + terminated);
            System.out.println("completed=" + completed.get());
        } finally {
            releaseWorker.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### Compile and Run

~~~bash
javac CpuQuotaQueueDemo.java
java -XX:ActiveProcessorCount=2 CpuQuotaQueueDemo
~~~

**`stdout` tested twice on HotSpot JDK 24:**

~~~text
activeProcessors=2
idealCapacityRps=50.0
lowDemandRatio=80%
highDemandRatio=140%
backlogGrowthRps=20.0
backlogAfter10s=200
littleLawL=4.0
queuedBeforeRelease=2
rejected=1
terminated=true
completed=3
~~~

Explanation:

1. `activeProcessors=2` comes from the JVM flag; **not proof the container has a hard quota of 2 CPUs**.
2. `idealCapacityRps=50.0` = 1.5 × 1000 / 30, the **ideal CPU upper bound**.
3. `lowDemandRatio=80%` and `highDemandRatio=140%` compare arrivals against hypothetical capacity.
4. `backlogGrowthRps=20.0` and `backlogAfter10s=200` hold only under the **continuous overload model, no drops/rejections, constant capacity**.
5. `littleLawL=4.0` uses 40 RPS and **100 ms mean latency** in **a separate steady-state example**.
6. `queuedBeforeRelease=2`: worker is held by latch, two tasks wait in the queue of capacity 2.
7. `rejected=1`: submitting the fourth task is rejected by `AbortPolicy`.
8. `terminated=true`, `completed=3`: after releasing the worker, the three accepted tasks finish and the pool shuts down within the experiment timeout.

**Do not interpret the queue test as a CPU throttling measurement.** Here the first task waits on a latch to create deterministic queue state, not "consuming real CPU." Measuring real CPU constraints and tail latency requires a load generator, a quota-configured container, and time-series metrics.

### Without `ActiveProcessorCount`

Run:

~~~bash
java CpuQuotaQueueDemo
~~~

The `activeProcessors=...` line will depend on the JVM, OS affinity/cgroups, and runtime configuration. Other model/queue-test lines still aim for deterministic output, yet do not use that active processor count as a real quota measurement.

## 12. Proper Load Testing to See Quota Impact on Latency/Throughput

An effective experiment needs **multiple offered load levels** and **multiple CPU limit levels**.

### What to Keep Fixed?

- **Same JDK build**, GC, and critical parameters.
- Same application version, classpath, dependencies.
- Same machine/node class, network route, and downstream.
- Same payload mix, read/write ratio, data, and cache hit rate.
- Same warm-up procedure so JIT, caches, and connection pools reach a representative state.
- Independent load generator powerful enough that **it** is not the bottleneck.

### Which Parameters to Vary?

Suggested experiment matrix:

| Test group | CPU limit (example) | Offered load | What to observe |
| --- | --- | --- | --- |
| A | 500m | Ramp up from low to high | Throughput flattening point and onset of throttling |
| B | 1000m | Same load pattern | Differences in throughput/p95/p99/queue |
| C | 1500m | Same load pattern | Linear improvement or another limit? |
| D | 2000m | Same load pattern | Is CPU no longer the bottleneck? |

**This is an illustrative plan, not a measurement report.** For each config, run long enough to capture both steady-state and overload phases, and repeat experiments to avoid concluding from a single run.

### Steps to Follow

1. **Baseline**: check CPU requests/limits, JVM active processors, container cgroups, memory, and GC.
2. **Warm-up**: run long enough to reduce cold class-loading/JIT noise.
3. **Load step**: increase offered load in steps, holding each step long enough.
4. **Measure**: record arrivals, completions, goodput, errors, timeouts, p50/p95/p99, queue depth/wait, in-flight, active threads, CPU usage, throttling, and GC.
5. **Find knee**: the point where throughput starts flattening while tail latency/queues surge.
6. **Overload short test**: verify queue bounds, 429/503, timeouts, retries, circuit breakers; avoid losing data or crashing the database.
7. **Recovery**: reduce load and observe whether queues drain and latency recovers within SLO.
8. **Compare**: repeat with different CPU limits and worker settings, keeping the environment comparable.

**You do not need to push production until it crashes** to find saturation. Use staging or controlled load tests; bound overload levels and set stop conditions.

## 13. Open-Loop, Closed-Loop, and Coordinated Omission

Two common ways to generate load:

**Closed-loop**: a client sends a new request **after the previous request completes**, with a fixed number of client threads/concurrency.

- Easy to implement.
- Yet when the server slows down, the sending rate **automatically drops**.
- Can **hide tail latency** because the load generator pauses sending while waiting.

**Open-loop / constant arrival rate**: dispatches requests on an arrival schedule relatively independent of server response time.

- Useful for seeing what happens when users keep sending **70 RPS** while the server handles only about **50 RPS**.
- Needs enough client-side concurrency to avoid self-throttling.
- Measure timeouts, queueing, and **coordinated omission** carefully.

**Coordinated omission** occurs when a measurement tool omits periods where the system stalled because it stops issuing new work while waiting. Latency results can look prettier than the true experience under offered load.

When evaluating **p95/p99 under CPU throttling**, document the load generation model and measure from the client/edge side so backpressure, timeouts, and pre-server queueing impacts are not missed.

## 14. Measuring CPU Time/Request: Why Does It Matter?

The CPU capacity formula in section 5 is useful only when `S_CPU` is known.

Distinguish:

- **Wall-clock response time**: e.g., 100 ms, which may comprise 30 ms of CPU and 70 ms waiting on I/O/queues.
- **CPU time**: actual CPU milliseconds consumed by the system for the request.
- **CPU utilization**: total CPU time consumed over a time interval.

If you plug 100 ms wall-clock into `S_CPU` for an I/O-bound workload, predicted capacity can be **severely underestimated**. Conversely, ignoring CPU spent on GC, logging, encryption, serialization, or downstream processing inside the same container makes capacity estimates overly optimistic.

### How to Measure in Practice

- APM distributed tracing to break down time across queues, app, and downstreams.
- JFR / profilers as permitted by the environment to locate CPU hotspots, allocations, and GC.
- Process/container CPU usage over time, divided by completed requests as an **estimate of CPU seconds/request** during steady state without heavy background jobs.
- CPU profiles on critical code paths, measuring serialization/parsing, TLS, or compression if executed in-process.

**Do not use a short sample to conclude exact CPU time/request** while the system is warming up, running background jobs, or mixing request classes with vastly different demands.

## 15. Throttling, Queueing, and GC: Separating Causes

When p99 rises, multiple causal paths are possible:

~~~text
(a) CPU quota → throttling → workers wait for CPU → queue wait ↑
(b) Request surge → queue depth ↑ → timeouts ↑ even without throttling
(c) GC pause → workers paused → latency ↑
(d) DB/network slowdown → I/O wait ↑ → queues/in-flight ↑
(e) Lock contention → blocked threads ↑ → throughput drops
(f) Retry storm → offered load rises → system increasingly overloaded
~~~

**How to cross-reference metrics:**

| Signal | Direction of explanation |
| --- | --- |
| CPU usage near quota + rising throttling + rising p99 | CPU budget/parallel bursts may be the bottleneck |
| Low CPU + growing queue + high DB latency | Possible downstream/connection pool bottleneck |
| GC pauses coinciding with p99 spikes | Investigate allocation/heap/GC |
| Growing queue and flat throughput | Service capacity near ceiling or workers stuck |
| Accepted requests keep rising while goodput drops | Overload/retries/errors; backpressure needed |
| Rising rejections, bounded queue | System is enforcing overload policy; check client retries and SLO |
| JVM CPU count changed after flag yet throttling didn't drop | Flag changes heuristics, not kernel quota |

**Do not use simple correlation to assert a single root cause.** High p99 and rising throttling might appear together because of a traffic burst; examine the timeline, CPU demand, queues, and other signals.

## 16. Designing Backpressure and Timeouts

When arrivals exceed capacity, **unbounded queues simply turn overload into latency and memory pressure**.

A controlled design approach:

1. **Bounded concurrency**: cap work items executing concurrently per CPU/IO budget and downstream capacity.
2. **Bounded queue**: cap waiting requests, calculated from the latency budget.
3. **Request deadlines**: stop doing work that has lost value after timeout/cancellation.
4. **Rejection semantics**: return 429/503 or appropriate retry signals instead of letting clients wait indefinitely.
5. **Retry budgets**: prevent retry storms from creating new arrivals while the service is saturated.
6. **Load shedding**: prioritize critical work if business tiers exist.
7. **Autoscaling**: add capacity before queues grow huge, while evaluating startup time and backend limits.

### Choosing Queue Size from Latency Budget

Suppose a server completes at most `µ = 50 RPS` and you want **ideal queue wait time** not to exceed 200 ms. A rough estimate:

\[
Q_\text{max} \approx \mu \times W_\text{queue,target}
= 50 \times 0.2 = 10
\]

The figure **10 tasks** is a starting point for discussion, **not a guarantee of p99 under 200 ms**. Queue scheduling, multiple workers, service-time distribution, prioritized tasks, and bursts all affect latency. Load testing and real deadlines are required.

A larger queue can occasionally absorb short bursts, yet if arrival rate exceeds capacity **continuously**, a large queue merely prolongs the time before failure and increases response time.

## 17. HPA, Scale-Up, and Scale-Out Under CPU Quota

**Scaling up CPU limit** can reduce throttling and raise CPU-bound capacity when the node has resources, yet:

- Cannot overcome bottlenecks in databases/caches/networks.
- Does not automatically fix unbounded queues or retry storms.
- Raising the limit may change JVM heuristics and GC thread counts on a fresh startup.
- Gains may be nonlinear due to memory bandwidth, lock contention, and cache behavior.

**Scaling out replicas** can increase total capacity if requests are distributed and workloads are largely independent. However, examine:

- Pod startup/warmup time.
- Readiness checks and traffic routing.
- Downstream connection quotas.
- Shared database bottlenecks.
- Autoscaler cooldown and metric lag.
- HPA CPU targets rely on requests; consider scaling on **queue length, in-flight, RPS per pod**, or SLO-aligned latency when CPU does not represent the bottleneck.

**Warning:** P99 is a crucial target metric, yet not always an ideal direct signal for fast HPA scaling. Using steadier leading indicators combined with SLO evaluation can help.

## 18. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Container limit 1.5 CPU means 1.5 dedicated physical cores." | It is a CPU-time budget per CFS period, not pinning. |
| "`availableProcessors()=2` means 2 full CPUs continuously." | It is an integer the JVM uses for heuristics, possibly rounded from a 1.5 quota. |
| "`ActiveProcessorCount` increases CPU quota." | The flag only overrides active processor count, not cgroups. |
| "Request 500m and limit 1500m are the same." | Request affects scheduling/weight; limit is the hard cap when enforced. |
| "CPU shares are always a hard limit and always decide processor count in new JDKs." | Since JDK 19, active CPUs are no longer derived from shares by default; weight is not quota. |
| "CPU usage below 100% means p99 is definitely good." | Denominator may be misleading; bursts/throttling/IO/GC/queues still cause latency. |
| "20% throttled periods means 20% of requests were slowed." | That is the ratio of periods with throttling, not a request percentile. |
| "Throughput equals arrivals." | With backlog/rejections, completed goodput can be lower. |
| "Doubling thread pool doubles RPS." | CPU quota does not grow; context switching can make it worse. |
| "Unbounded queues solve overload." | They usually just accumulate latency and memory pressure. |
| "When `maximumPoolSize` is large, `ThreadPoolExecutor` will always create more threads." | With an unbounded queue, when core threads are busy, tasks queue up instead of expanding the pool. |
| "Little's Law uses p99 latency." | The standard formula uses **mean W** at steady state. |
| "Lambda > service capacity still has a steady state if the queue is infinite." | Queue grows without bound; unstable under sustained overload. |
| "Virtual threads make CPU quota vanish." | They create no extra CPU time. |
| "High CPU is a JVM bug." | May be normal workload; analyze demand, SLO, and pressure. |
| "Raising CPU limit always improves performance if DB is the bottleneck." | Does not solve downstream bottlenecks. |
| "A 30-second benchmark with cold JIT suffices for every decision." | Needs warm-up, representative load, repetition, and percentile measurements. |
| "For overload, just turn up HPA and you're done." | Startup lag, requests/limits, queues, and shared bottlenecks can block gains. |

## 19. Self-Check Exercises

### Exercise 1 — quota cores

`cpu.max` has value `150000 100000`. How many CPUs does the quota equal?

**Answer:** `150000 / 100000 = 1.5` CPU-equivalents.

### Exercise 2 — cpuset and quota

A container may run on logical CPUs `0-3` yet has only a 1.5 CPU quota. Can it consume 4 CPU-equivalents continuously?

**Answer:** Not under the quota; cpuset states where it can run, quota caps total CPU time.

### Exercise 3 — CPU request

`requests.cpu = 500m`, `limits.cpu = 1500m`. Is request a 0.5 CPU ceiling?

**Answer:** No. Request and limit serve different purposes; limit sets the CPU ceiling when enforced.

### Exercise 4 — active processors

The JVM reports 2 active processors while the real quota is 1.5 CPUs. Do these two numbers contradict?

**Answer:** Not necessarily. The JVM must report an integer for heuristics, whereas quota is a real-valued CPU-time budget.

### Exercise 5 — capacity model

CPU quota 1.5, CPU time/request 30 ms. Ideal capacity?

**Answer:** `1.5 * 1000 / 30 = 50 RPS`, before overhead and not an SLA.

### Exercise 6 — overload

Offered load 70 RPS, ideal throughput 50 RPS, no drops. Roughly how much does backlog grow after 10 seconds?

**Answer:** `(70 - 50) * 10 = 200 requests` in the continuous hypothetical model.

### Exercise 7 — Little's Law

Steady-state throughput 40 RPS, **mean response time** 100 ms. Average in-flight count?

**Answer:** `L = 40 * 0.1 = 4` requests.

### Exercise 8 — percentiles

Why not substitute p99 for W in Little's Law?

**Answer:** The formula uses **mean time**, whereas p99 is a percentile, not a mean.

### Exercise 9 — throttling ratio

In an interval there are 600 CPU periods and 120 throttled periods. What can be concluded?

**Answer:** 20% of periods experienced throttling; you cannot infer 20% of CPU time or 20% of requests were affected.

### Exercise 10 — bounded queue

A `ThreadPoolExecutor` has one busy worker, queue capacity 2, `AbortPolicy`. Submit 2 more tasks, then a third task before the worker is released—what happens?

**Answer:** Two tasks wait in the queue; the next task throws `RejectedExecutionException` when the pool is saturated.

### Exercise 11 — CPU throttling and p99

A server has rising p99 and rising `nr_throttled`; can you assert the cause is solely CPU limit?

**Answer:** Not yet. Cross-check CPU usage/quota, queue wait, GC, I/O, lock contention, and timeline.

### Exercise 12 — sizing threads

Should you create 100 CPU-bound platform threads in a 1-CPU container hoping for 100x throughput?

**Answer:** No. CPU quota still caps it; this can increase context switching and latency.

### Exercise 13 — unbounded queue

Why can default `LinkedBlockingQueue<>()` be dangerous when sustained load exceeds capacity?

**Answer:** Tasks keep queueing, increasing queue wait and memory retention. `maximumPoolSize` may also fail to scale as expected with an unbounded queue.

### Exercise 14 — HPA

Does HPA base target CPU utilization on CPU requests or CPU limits?

**Answer:** Typically **CPU requests** are used as the denominator for CPU utilization; check actual HPA/metrics configurations.

### Exercise 15 — proper testing

Which minimum metrics should be recorded when changing CPU limit from 500m to 1500m?

**Answer:** Offered load, completions/goodput, errors/timeouts, p50/p95/p99 latency, queue depth/wait, CPU usage, throttle deltas, and GC. Keep payload/environment comparable.

## 20. Diagnostic Checklist for Java Applications in Containers

1. **Identify environment**: JDK build, container runtime, Kubernetes version, Linux cgroups mode.
2. **Read `resources.requests/limits`** from the pod/container specification, without inferring from Java processor count.
3. **Confirm JVM container support** via `-XshowSettings:system`/`-Xlog:os+container` on Linux HotSpot.
4. **Read quota/period** in `cpu.max` or appropriate endpoint; determine quota cores.
5. **Read cpuset/affinity** and check for parent cgroup constraints.
6. **Measure CPU usage in cores**, without mixing with host/limit/request percentages.
7. **Measure throttle deltas**: `nr_periods`, `nr_throttled`, `throttled_usec`.
8. **Measure offered load, completed goodput, error/timeout/retry rate**.
9. **Measure p50/p95/p99 latency** from client side and per stage in traces.
10. **Measure queue length, queue wait, in-flight, and active worker counts**.
11. **Measure CPU time/request** if estimating an upper capacity bound.
12. **Cross-reference GC/JFR/tracing** to separate GC, locks, I/O, and CPU throttling.
13. **Step-load test** to find where throughput flattens and p99 rises rapidly.
14. **Verify queue bounds and rejection policy**; avoid defaulting to unbounded queues.
15. **Control retry storms, deadlines, and load shedding**.
16. **Evaluate scaling** once you know whether the bottleneck is CPU or downstream.
17. **Check the effect of `ActiveProcessorCount`**, without mistaking it for changing Linux CPU limits.
18. **Re-measure and monitor SLOs** after every change.

## 21. Summary

- **Java 10+ container-aware HotSpot** helps the JVM detect eligible Linux resource limits, yet **does not automatically solve every performance issue**.
- **Quota, cpuset, requests, JVM active processor count, and CPU utilization** are **five concepts that must be measured/interpreted separately**.
- For CPU-bound workloads, ideal capacity can be estimated as **CPU-equivalent quota / CPU time per request**; benchmarking is needed to know real capacity.
- When **arrival rate exceeds service capacity**, **queues grow** without bounds/rejection; completed throughput cannot keep rising indefinitely.
- **p95/p99 latency, queue wait, and throttling** can deteriorate right as throughput starts flattening. Do not rely solely on CPU%.
- **Little's Law** relates **mean concurrency = throughput × mean latency** at steady state; do not substitute p99 for mean.
- **`ThreadPoolExecutor` bounded queues, deadlines, and rejection/backpressure** help the system handle overload gracefully.
- **Increasing Java threads or `-XX:ActiveProcessorCount` does not raise CPU quota**. Virtual threads do not create extra CPU-bound capacity either.
- **Evaluate with real load**, across multiple CPU limit levels and offered load levels, while controlling for GC, I/O, and downstreams.

### Official and Current References

1. [Oracle Java SE 26 — Java launcher, `-XX:ActiveProcessorCount`, `-XX:-UseContainerSupport`, `-XshowSettings:system`, and `-Xlog:os+container`](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — container awareness and observation/tuning flags.
2. [OpenJDK — JDK-8146115: Docker container resource configuration](https://bugs.openjdk.org/browse/JDK-8146115) — background on container awareness introduced in Java 10.
3. [Oracle JDK 19 Release Notes — CPU Shares Ignored When Computing Active Processor Count](https://www.oracle.com/java/technologies/javase/19-relnote-issues.html) — critical change so `cpu.shares` is not treated as a hard CPU count on modern JDKs.
4. [Linux Kernel — Control Group v2 CPU interface](https://docs.kernel.org/admin-guide/cgroup-v2.html) — `cpu.max`, `cpu.stat`, `cpu.weight`, `cpu.pressure`, and quota/period.
5. [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU requests and limits.
6. [Kubernetes — Control CPU Management Policies on the Node](https://kubernetes.io/docs/tasks/administer-cluster/cpu-management-policies/) — quota enforcement and CPU affinity/pinning.
7. [Java SE 26 — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — unbounded/bounded queues, `maximumPoolSize`, rejection handlers.
8. [Java SE 26 — `Runtime.availableProcessors()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Runtime.html#availableProcessors()) — processor count reported by the JVM to the application.
9. [OpenJDK — Current Linux `active_processor_count` implementation](https://github.com/openjdk/jdk/blob/master/src/hotspot/os/linux/os_linux.cpp) — how HotSpot evaluates explicit overrides, affinity, and cgroup quotas.
