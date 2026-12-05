# Container Resource Requests and Limits in Spring Batch Deployments

When running Spring Batch on Kubernetes, increasing thread count or worker count only helps if each container is provisioned with appropriate resources and the entire system has sufficient processing capacity. Configuring `resources.requests` and `resources.limits` determines whether a Pod gets scheduled, how it contends for CPU, its allowable memory consumption, and how the application behaves under load spikes. A Job may run smoothly on a developer laptop yet become very slow, get stuck `Pending`, or suffer `OOMKilled` in deployment if these bounds are neglected.

This lesson is part of the **Deployment** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, focusing on selecting, measuring, and operating resource requests/limits for Spring Batch workloads using multi-threaded steps, parallel steps, partitioning, or distributed workers. The goal is to build evidence-based configurations from real measurements, preserve retry/restart capability, and avoid shifting bottlenecks onto the database or external services.

## 1. Distinguishing `requests` and `limits`

Kubernetes configures resources primarily per **container** inside a Pod:

| Property | CPU | Memory |
|---|---|---|
| `requests` | CPU amount used for Pod scheduling; also governs CPU shares when containers contend | Memory amount checked by the scheduler against node capacity |
| `limits` | Maximum CPU quota a container may use via throttling; hitting it slows execution | Container memory ceiling; exceeding it can trigger an OS OOM kill |
| When using less than requests | CPU is not exclusively pinned to the container; idle capacity can be shared | Does not mean all requested memory is pre-allocated at Pod startup |
| When bursting above requests | Can consume extra CPU if the node has spare capacity and stays below limit | Can consume extra memory below limit if the node has memory; eviction remains a risk under node memory pressure |

Common units:

- `cpu: "500m"` means **0.5 CPU**; `cpu: "2"` is **2 CPUs**, in standard Kubernetes CPU units.
- `memory: "1Gi"` is **1,024 MiB**; `2Gi` is **2,048 MiB**. `Gi` uses powers of 2, whereas `G` uses powers of 10.
- A resource request is **not** a Java thread count, and a CPU limit is **not** a database connection pool setting.

For example, a container with `requests.cpu: 500m` and `limits.cpu: 2` is scheduled assuming 0.5 CPU on the node; when spare CPU is available, the container may burst up to a 2-CPU quota. If it persistently demands more CPU than its quota, threads stay alive but get throttled, lengthening total Job duration.

For memory, `requests.memory: 1Gi` and `limits.memory: 2Gi` allow usage above the request under normal conditions, but approaching or breaching the limit can kill Java before heap diagnostics are fully logged. CPU and memory therefore require different treatment: **CPU scarcity typically causes latency; exceeding memory limits kills the process**.

### Scheduler and QoS

The scheduler relies primarily on **requests** when evaluating node capacity. A Pod requesting 8Gi of memory may stay `Pending` even if the app actually needs 2Gi, if no node has 8Gi allocatable. Conversely, tiny requests make scheduling easy but create node memory pressure when many Pods burst near their limits simultaneously.

Kubernetes assigns QoS classes to Pods:

| QoS | Typical condition | Practical implication |
|---|---|---|
| `Guaranteed` | Every container sets both requests and limits for **both CPU and memory**, with request equal to limit for each resource | Clearer resource reservation; generally higher priority against eviction under node pressure |
| `Burstable` | Sets requests/limits without meeting Guaranteed criteria | Fits workloads with short bursts needing headroom |
| `BestEffort` | No CPU/memory requests or limits specified | Vulnerable to resource contention; poorly suited for critical batch jobs |

QoS does not replace monitoring memory pressure, priorities, taints/tolerations, or node eviction policies. Avoid setting requests equal to limits merely for the Guaranteed label if doing so prevents the cluster from scheduling workloads.

## 2. Why scaling Spring Batch hits container limits quickly

A Spring Batch Job does not consume CPU solely inside `ItemProcessor`. Resources are also consumed by `ItemReader`, `ItemWriter`, chunk buffers, transactions, JDBC connections, thread stacks, caches, native libraries, network I/O, and the JVM garbage collector.

| Model | Notable resource pressure | What to check before increasing concurrency |
|---|---|---|
| Single-threaded step | One thread may wait heavily on I/O; heap accumulates per chunk/batch | Actual CPU usage, query and write latency, chunk size |
| Multi-threaded step | Multiple concurrent chunks/transactions, extra thread stacks and DB connections | Reader/writer thread safety, executor size, connection pool |
| Parallel steps | Multiple pipelines running together; aggregate memory and connections rise | Whether steps overlap and which step has the highest peak |
| Local partitioning | Multiple StepExecutions in one JVM/Pod | Total concurrent workers and shared state |
| Remote partitioning / remote chunking | Multiple worker Pods with independent resource demands; manager, broker, and DB also carry load | Cluster-wide request rate, queue speed, connection counts, idempotency, retry/restart |

For example, raising an executor from 2 to 16 threads inside a Pod capped at 1 CPU can leave 16 chunks competing for CPU and database access, increasing GC pauses or transaction latency. If the writer is bottlenecked by database speed, raising CPU limits or Pod counts will not raise throughput proportionally.

A helpful mental model separates two layers:

1. **Intra-Pod concurrency**: `TaskExecutor`, parallel steps, local partitioning; all share the container's CPU and memory quotas.
2. **Inter-Pod concurrency**: remote partitioning/chunking workers; each Pod has its own requests/limits while sharing the DB, broker, storage, and cluster capacity.

Do not simply raise `spec.parallelism` on a Kubernetes Job to clone an ordinary Spring Batch Job. If multiple Pods launch the same Job logic over the same dataset without a work-division protocol, they will duplicate work or contend over the same `JobInstance`. Distributed execution requires defining partitions, worker identity, data ranges, and restart rules upfront.

## 3. Sample manifest for a Spring Batch Job

The example below uses a Pod running Spring Batch on Java 17+; values are **starting points for measurement**, not universal defaults:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-reconciliation-20261126
  namespace: batch
spec:
  backoffLimit: 1
  template:
    metadata:
      labels:
        app: invoice-reconciliation
    spec:
      restartPolicy: Never
      containers:
        - name: batch
          image: registry.example.com/finance/reconciliation:1.4.0
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60 -XX:+ExitOnOutOfMemoryError"
          resources:
            requests:
              cpu: "500m"
              memory: "1Gi"
            limits:
              cpu: "2"
              memory: "2Gi"
```

With this configuration:

- Kubernetes reserves **0.5 CPU and 1Gi memory** for scheduling the container.
- The container can burst up to **2 CPUs** when needed and available on the node; exceeding the quota triggers throttling.
- The memory limit is **2Gi for the entire container process**, covering both Java heap and off-heap memory.
- `-XX:MaxRAMPercentage=60` caps max heap at roughly 60% of the container-aware memory limit seen by the JVM—around **1.2Gi** when the JVM sees 2Gi. The remainder must still cover metaspace, direct buffers, native memory, thread stacks, and OS/process overhead.
- `-XX:+ExitOnOutOfMemoryError` tells the JVM to exit on certain Java `OutOfMemoryError` conditions; it **does not** prevent the kernel from OOM-killing the container if it breaches the cgroup memory limit.
- `backoffLimit: 1` caps how many times the Kubernetes Job controller retries after Pod failure per Job policy. Kubernetes retries **do not guarantee** Spring Batch automatically resumes from the right checkpoint.

Image paths and namespaces in the example must be replaced with real values. Production also typically requires Secrets, service account permissions, logging configuration, network policies, and a persistent database hosting `JobRepository`.

**Critical for retry/restart:** `JobRepository` must persist outside the Pod if restarts are needed after Pod death. Writers must ensure idempotency or duplicate-write protection; `JobParameters`, `JobInstance`, and partition identities must remain consistent. Generating new identifying Job parameters on every retry causes Spring Batch to treat each attempt as a brand-new run rather than resuming the failed one.

### Aligning JVM and Spring Batch resources

Never set `-Xmx` equal to the entire `limits.memory`. A JVM with a 2Gi heap inside a 2Gi container will exceed the limit once off-heap memory is included. You may use fixed `-Xmx` or `MaxRAMPercentage` depending on deployment needs, but always measure **whole-container peak memory**—never look only at heap charts.

When using a multi-threaded step, size the executor alongside CPU, memory, and DB connections. Example executor bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class BatchConcurrencyConfig {

    @Bean("batchTaskExecutor")
    public ThreadPoolTaskExecutor batchTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("batch-");
        executor.initialize();
        return executor;
    }
}
```

This bean only defines the executor. Steps must be **explicitly configured to use it**; declaring the bean does not make every step multi-threaded. In addition, readers/writers must be audited for thread safety, transaction boundaries must fit, and the DataSource connection pool must cover concurrent DB operations without exceeding database capacity.

In a container capped at 2 CPUs, `maxPoolSize=4` may work well when tasks mostly wait on I/O, yet cause heavy contention if all work is CPU-bound. Validate the number 4 with benchmarks and throttling metrics.

## 4. Determining requests and limits from measurements

A practical five-step process:

### Step 1: Measure baseline on representative data volume

Run the Job in a production-like environment matching JVM settings, schema version, DB/network latency, and data shapes. Use realistic large records, skewed distributions, and heavy queries rather than a few hundred toy rows.

Collect at minimum:

- Throughput: items or chunks completed per second; total Job and per-step durations; read, process, and write latencies.
- CPU: actual CPU usage, throttling percentage, node pressure state.
- Memory: container working set memory, post-GC Java heap, peak heap, GC pauses, and direct/native memory if used.
- I/O: query latency, active/waiting DB pool connections, broker or API latency, disk/network throughput.
- Reliability: retry/skip counts, transaction rollbacks, restart recovery speed, and output correctness.

Measure peaks during concurrent phases and stage transitions. Multi-hour averages can mask memory spikes when writers flush buffers or multiple partitions finish together.

### Step 2: Estimate requests

Choose the CPU request from the CPU typically needed to sustain target throughput under normal contention; set the memory request to reflect steady-state working memory so the Pod can be reliably scheduled onto suitable nodes.

For instance, if a worker typically consumes 0.4–0.7 CPU and 0.8–1.1Gi working set memory, you might trial `cpu: 500m` and `memory: 1Gi`, then observe stability and performance. If actual usage routinely far exceeds requests, revisit requests or Pod counts so the cluster does not become overcommitted and unstable.

### Step 3: Set limits from peaks and stability needs

For memory, reserve headroom for heap, native memory, thread stacks, buffers, and data variance. A limit barely above measured peak may fail when inputs grow or GC shifts; test with a realistic worst-case dataset.

For CPU, tight limits easily throttle bursty phases even when average CPU looks modest. Some batch workloads perform best with **explicit CPU requests and generous CPU limits**, or no CPU limit if cluster policy permits and monitoring is solid. Omitting a CPU limit does not eliminate CPU contention among co-located Pods on the same node.

### Step 4: Calculate aggregate demand across multiple Pods

For `N` identical worker Pods, considering just the worker container:

```text
Group requested CPU    = N × requests.cpu per worker
Group requested Memory = N × requests.memory per worker
Nominal CPU limit      = N × limits.cpu per worker
Nominal Memory limit   = N × limits.memory per worker
```

Running 8 workers with `500m / 1Gi` requests and `2 CPU / 2Gi` limits requires the scheduler to place **4 CPU requests and 8Gi memory requests** (excluding managers, sidecars, and other Pods). Nominal aggregate limits total **16 CPUs and 16Gi memory**, though limits **are not pre-reserved cluster capacity**. All workers could peak simultaneously and contend for node resources.

For multi-container Pods, sum all containers and account for init containers, Pod overhead, namespace quotas, and node allocatable capacity. Never compare workload demand directly against raw physical node CPU/RAM while ignoring system overhead.

### Step 5: Test before scaling up

Scale workers incrementally—such as 1 → 2 → 4 → 8—holding data shape, database, and output targets constant. Record total throughput, per-Pod CPU/memory, throttling rates, DB wait times, and error rates. Once adding Pods stops improving completion time, identify the new bottleneck before adding further resources.

## 5. Concrete sizing exercise

Suppose a system must reconcile **12 million records within 90 minutes**. Benchmarking a single worker with the manifest configuration yields a steady **450 items/second** on representative data, with peak memory under 2Gi and no DB saturation.

Minimum required average throughput:

```text
12,000,000 / (90 × 60) ≈ 2,222 items/second
```

Assuming near-linear scaling, 5 workers yield roughly 2,250 items/second—right at the edge with little margin for errors, skew, or startup time. You can **trial** 6 workers:

```text
Theoretical throughput: 6 × 450 = 2,700 items/second
Theoretical duration:   12,000,000 / 2,700 ≈ 74 minutes
CPU requests:           6 × 500m = 3 CPUs
Memory requests:        6 × 1Gi  = 6Gi
Nominal CPU limits:     6 × 2    = 12 CPUs
Memory limits:          6 × 2Gi  = 12Gi
```

These are **estimates**, not SLA guarantees. If 6 workers generate excessive DB connections, lock contention, broker queues, or I/O contention, actual throughput can be much lower. Measure under concurrent load, check partition balance, and reserve headroom for nodes, managers, monitoring, and storage.

Specifically, if Spring Batch uses partitioning, every worker must receive a distinct data slice and remain safely restartable. Adding Pods with broken data splitting can produce illusory throughput by counting duplicate records.

## 6. Diagnosing common failures

| Symptom | Causes to inspect | Remediation |
|---|---|---|
| Pod stuck `Pending`, Job doesn't start | Requests exceed node allocatable capacity; ResourceQuota, LimitRange, node selector, affinity, or taints | Check Pod events, quotas, node capacity; lower requests if measurements allow or add capacity |
| Slow Job, high CPU, no OOM | CPU-bound workload, CPU throttling from low limit, too many threads, or heavy GC | Measure throttling and CPU usage; tune CPU limit/request, pools, chunks, or algorithms |
| `OOMKilled`, exit code typically 137 | Total container memory breached cgroup limit; heap or native/buffer growth | Measure memory peak, shrink chunks/buffers/concurrency, tune heap and memory limit |
| Pod `Evicted` | Node under resource pressure; Pod may exceed memory request or exhaust ephemeral storage | Inspect eviction reason, actual requests, node capacity, and temp data usage |
| Idle CPU yet throughput doesn't improve | Waiting on database, network, broker, locks, or pool connections | Measure I/O waits, query latency, and downstream quotas before adding Pods |
| Job re-runs or writes duplicates after Pod failure | `JobParameters`/`JobRepository` or writer is not restart-safe | Use persistent metadata, stable partition identities, and idempotent writes |
| Multiple workers OOM near step end | Chunks/buffers or intermediate results grow concurrently | Inspect memory peak over time; reduce in-flight items or split stages |

**Distinguish Java heap errors from container limit kills.** Java's `OutOfMemoryError: Java heap space` reflects heap exhaustion inside the JVM; `OOMKilled` in container status indicates the kernel killed the process for breaching its cgroup memory constraint, usually without graceful cleanup. Exit code 137 only signals `SIGKILL`; combine it with `reason: OOMKilled` and cluster events to confirm OOM.

Common diagnostic commands (substitute real namespace and Job/Pod names):

```bash
kubectl get jobs -n batch
kubectl get pods -n batch -l app=invoice-reconciliation
kubectl describe pod -n batch <pod-name>
kubectl top pod -n batch --containers
kubectl get resourcequota -n batch
kubectl get limitrange -n batch
kubectl logs -n batch <pod-name> -c batch
kubectl logs -n batch <pod-name> -c batch --previous
```

`kubectl top` requires Metrics Server or a compatible metrics source; it provides a near-real-time snapshot, **not a substitute for long-term peak history**. `kubectl logs --previous` only works when a prior container instance existed in the same Pod and logs remain available. Once a Pod is deleted and replaced, consult centralized logs or cluster events.

If using Prometheus/cAdvisor or similar observability stacks, track CPU usage, CPU throttled time, container memory working set/peak, restart/OOM counts, Job duration, chunk latency, throughput, heap/GC, Hikari pool stats, and broker state. Exact metric names depend on the runtime and cluster exporter setup.

## 7. Coordinating adjustments across thread pools, chunk sizes, and external systems

Changing container resources often requires adjusting data processing parameters:

- **CPU-bound processors:** prioritize benchmarking an appropriate CPU limit and moderate worker/thread counts; if throttling is high, compare raising CPU quota against lowering concurrency.
- **I/O-bound readers/writers:** extra threads can boost throughput, but connection pools and DB/API caps must be factored in together. If the DB only permits 20 more connections, scaling Pods × threads indiscriminately won't work.
- **Large chunks:** reduce transaction count but hold more items in memory, lengthen rollbacks, and raise peak heap. Choose chunk size from measurements, especially when record sizes vary widely.
- **Remote workers:** apply the same sizing discipline separately to manager and workers; the manager may use little CPU while needing stable broker connectivity, whereas workers consume CPU/heap per partition.
- **Ephemeral storage:** Jobs writing temp files, sort spills, or staging data must also size `ephemeral-storage` requests/limits, `emptyDir`, and node disk capacity; CPU/memory metrics alone miss this load.

Downstream cap example: with 6 workers each allowed up to 4 concurrent JDBC operations, total concurrent operations can reach **24** before even counting the manager and other services. If the database can only handle 12 extra concurrent queries at acceptable latency, raising worker CPU limits won't clear DB waits. Reduce concurrency or redistribute work instead.

## 8. Cluster operations and choosing appropriate policies

When deploying multiple Jobs concurrently, check namespace-level limits too:

- **`ResourceQuota`** can cap total requests/limits or Pod/Job counts in a namespace. New Pods or Jobs may be blocked even when some nodes have free CPU.
- **`LimitRange`** can enforce min/max/default requests and limits. Admission-injected values may differ from the manifest if fields are omitted.
- **Cluster autoscaler** can provision nodes when Pods become unschedulable due to capacity, if enabled; scaling depends on node pools, quotas, and startup latency.
- **Horizontal Pod Autoscaler (HPA)** normally targets workloads like Deployments; do not treat it as an automatic controller for a finite Kubernetes Job. Scaling batch workers requires explicit controller/queue/partition design and completion rules.
- **CPU-based autoscaling** computes utilization relative to CPU requests in resource-metric HPA configs; poorly chosen requests distort autoscaling signals.

Policy-wise, `Guaranteed` works well when strict reservation is required and cluster capacity is ample; `Burstable` often suits batch jobs with periodic spikes. If you set a CPU limit, measure throttling impact on completion time; if you omit CPU limits, still monitor CPU contention and respect cluster resource policies. Memory limits must always be grounded in measurements plus headroom, because misestimating memory gets Jobs killed.

Never use infinite retries to mask resource shortages. When Pods repeatedly `OOMKilled`, Kubernetes simply replays the same failure across attempts and may hit external systems repeatedly. Job recovery must combine **bounded retry counts**, resumability via `ExecutionContext`/`JobRepository`, and verification of prior committed chunks.

## 9. Pre-production checklist

1. Measured throughput, CPU, container memory peak, heap/GC, and DB/broker latency on representative data at target concurrency.
2. Explicitly configured CPU/memory requests and memory limits on every container; evaluated CPU limits against throttling metrics.
3. Summed requests across managers, workers, sidecars, and co-running Pods; verified node allocatable capacity, namespace quotas, and headroom.
4. Aligned thread counts, chunk sizes, connection pools, and partition counts with actual resources; confirmed reader/writer concurrency safety.
5. Tested Pod kills, Job retries, skewed data, and mid-transaction worker failures; verified restart outputs have no duplicates or missing records.
6. Set up dashboards/alerts for `Pending`, `OOMKilled`, `Evicted`, sustained throttling, SLA-breaching Job duration, and DB/queue saturation.
7. Verified how `JobParameters`, `JobRepository`, and work partitions persist across Kubernetes Pod replacements.

## 10. Practice exercises

**Scenario A:** A Pod runs a multi-threaded step with 12 threads, `requests.cpu=500m`, and `limits.cpu=1`. CPU usage stays near 1 CPU, throttling spikes, and Job duration worsens when scaling from 6 to 12 threads. Compare two experiments: keeping 6 threads under the current CPU limit, versus running 12 threads with a higher CPU limit (when the node has spare capacity). Measure throughput, CPU throttling, GC, and DB latency; accept a new config only if it improves completion time without creating a new bottleneck.

**Scenario B:** Eight remote partitioning workers run concurrently, each requesting 1Gi and limited to 2Gi memory. At peak, several workers hit 1.9Gi and the node experiences memory pressure. Compute total worker requests (**8Gi**) and total limits (**16Gi**); inspect actual usage, node headroom, manager/sidecar limits, data skew, and chunk sizes. Propose adjustments to requests, concurrent worker caps, or node capacity; then test restarting a running partition to confirm zero lost or duplicated records.

Good requests/limits are the product of **load measurement → bottleneck identification → resource budgeting → re-testing**. For Spring Batch, container sizing is only complete once throughput, JVM stability, downstream resilience, and restartability are all backed by measurements.
