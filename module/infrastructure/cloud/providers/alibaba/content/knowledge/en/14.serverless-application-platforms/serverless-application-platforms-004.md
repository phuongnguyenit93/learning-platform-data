# Function Timeout, Memory, Concurrency, and Cold Start on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Explain the lifecycle of an invocation and a function instance in **Alibaba Cloud Function Compute (FC 3.0)**, distinguishing **cold start**, **warm invocation**, **instance initialization**, and **handler execution**.
2. Design **execution timeouts** aligned with API SLAs, trigger deadlines, retry policies, and downstream service deadlines; avoid confusing FC's 24-hour max timeout with HTTP client timeouts.
3. Choose appropriate **memory (RAM)**, **vCPU**, temporary disk, and package size to prevent OOMs, CPU bottlenecks, and budget overruns.
4. Distinguish **request concurrency**, **instance concurrency**, **instance quota**, **burst rate**, **reserved capacity**, and how to estimate scale-out.
5. Understand causes of cold starts across Java/Spring Boot, Python/Node.js, Custom Runtimes, and Custom Containers; evaluate trade-offs of **Minimum Instances**, hibernation, and startup optimization.
6. Apply retries, idempotency, queues, rate limits, RDS protection, and thread-safety rules when one instance serves concurrent requests.
7. Use Function Compute monitoring, request logs, instance-level metrics, SLS/CloudMonitor, and load tests to choose configurations with evidence.
8. Operate an OSS image-processing system and a Spring Boot API on FC meeting latency, availability, security, and cost-control goals.

## 1. Context: Serverless Does Not Mean Resourceless

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate applications on Alibaba Cloud across ECS, VPC, OSS, databases, containers, and serverless. With **Function Compute**, applications do not directly manage a fixed pool of ECS nodes: the platform provisions function instances automatically when requests or events arrive. However, **functions still need CPU, RAM, execution time, network connections, and concurrent request capacity**, so misconfiguration leads to timeouts, throttling, or higher bills.

Two examples:

- **OSS image processor:** Customers upload images to OSS; an OSS event triggers a function to resize and write the new image to a target bucket. A very large image can trigger OOM; 5,000 nearly simultaneous uploads can hit burst quotas.
- **Spring Boot API on Custom Container/Custom Runtime:** An HTTP trigger receives invoice-creation requests. The Java app may take several seconds to boot the JVM on cold start; heavy traffic can exhaust the RDS connection pool even while FC CPU has headroom.

### 1.1. Request Processing Chain

~~~mermaid
flowchart TD
    E["HTTP request / OSS event / Message Queue"] --> T["FC trigger / invocation gateway"]
    T --> Q{"Instance with free capacity?"}
    Q -- "Yes" --> W["Warm instance: handle immediately"]
    Q -- "No" --> LIMIT{"Quota and scale-out rate allow?"}
    LIMIT -- "No" --> TH["429 / throttling / queue & retry"]
    LIMIT -- "Yes" --> C["Create instance: prepare code/image"]
    C --> INIT["Start runtime + initializer"]
    INIT --> HANDLER["Handler or web server"]
    W --> HANDLER
    HANDLER --> DEP["RDS / OSS / API / network"]
    DEP --> RESP["Response / event result"]
    RESP --> IDLE["Instance reuse / hibernation / release"]
~~~

**FC's controller provisions instances**, while the runtime invokes your code. With a **built-in runtime**, code runs via a handler; with **Custom Runtime/Custom Container**, an app-provided HTTP server receives requests per the runtime protocol. Accordingly, optimizing **startup** and **instance concurrency** differs by runtime.

### 1.2. Durations That Must Not Be Lumped Together

| Quantity | Start/end | Matters for |
| --- | --- | --- |
| **Cold start duration** | From needing a new instance until runtime and code are ready | First-request latency, scale-out |
| **Initializer duration** | Lifecycle hook running before the handler | Model loading, connection pools, SDK init |
| **Execution duration** | Invocation/handler run time measured by FC | Timeout, billing, throughput |
| **End-to-end latency** | Client sends request until full response is received | UX, SLOs, upstream timeouts |
| **Queueing delay** | Event waiting for processing due to load/quotas | Async backlog, event freshness |
| **Idle/hibernation time** | Instance idle but still retaining resources | Minimum Instances cost |

With sync HTTP, users experience the **sum** of cold start + service processing + network/client overhead; FC's timeout and browser/API Gateway/ALB timeouts **do not necessarily match**. With async, callers can receive HTTP **202 Accepted** before the handler finishes.

## 2. Choosing Function Types/Runtimes Before Tuning Parameters

Per Function Compute 3.0 docs updated in 2026, the main groups are:

| Function type | Code/runtime | Instance concurrency | Cold start profile |
| --- | --- | --- | --- |
| **Event Function – Built-in Runtime** | Node.js, Python, Java, etc. with standard handler | Does not support multi-concurrency per instance like Custom Runtime | Package usually small; no need to boot own HTTP server |
| **Web Function – Custom Runtime** | ZIP/JAR with HTTP server (e.g., Spring Boot) | Supports 1–200 per config and limits | Must start server/JVM/dependencies |
| **Function – Custom Container** | OCI image from Container Registry | Supports 1–200 if workload/runtime fit | May require image pull and container boot; often slower than small packages |
| **GPU Function** | GPU runtime/container, inference | Per GPU specs and mode | Model loading and GPU init can be very long |

**Do not set instance concurrency = 50 on a Java built-in handler expecting it to act like a multi-request web server.** Per FC docs, configuring multiple concurrent requests per instance is currently aimed at **Custom Runtime** and **Custom Container**. Actual parallel throughput still depends on threads/event loops/GIL, memory, and CPU.

**FC 3.0** is recommended for new projects; older **FC 2.0** tutorials or legacy console screenshots still show different service-level provisioning and terminology. Before applying a pattern in practice, check that you are using **FC 3.0**, the function type, and the runtime version.

### 2.1. Deployment Choices for Spring Boot

A Spring Boot application that runs an HTTP server can be deployed to **Custom Runtime** or **Custom Container** rather than forcing it into a built-in Java handler. Trade-offs:

- **Custom Runtime:** ZIP/JAR package where the startup command launches the server; no image pull required. Ensure entrypoint, port, health/startup, and HTTP handling match FC.
- **Custom Container:** Bundles the full JRE, native libraries, and image; ideal when images are already used in ACK/ECS, though large images increase startup time.
- **Built-in Java Runtime:** Write handlers against FC's API; fits event processing where a full Spring Boot web server is unnecessary.

Never pick a runtime just because the team already has a Dockerfile. For a simple image-resizing function, a lightweight package generally beats a full Spring Boot framework on cold starts and cost.

## 3. Timeout: Real Deadlines Instead of Bumping One Number

### 3.1. Function Compute Execution Timeout

FC 3.0 allows setting **Execution Timeout** when creating or editing a function:

| Parameter | Value per 2026 docs | Notes |
| --- | --- | --- |
| **Default timeout** | **60 seconds** in common creation flows | May vary by template/runtime; always verify in console |
| **Minimum timeout** | **1 second** | API configuration |
| **Maximum timeout** | **86,400 seconds = 24 hours** | Not a timeout supported by every HTTP proxy |
| **Initializer hook timeout** | Up to **300 seconds** | Distinct from handler invocation timeout |
| **Custom Runtime startup** | HTTP server must be ready within startup limit; docs cite **120 seconds** | Distinct from business request deadline |

When an invocation exceeds **Execution Timeout**, FC **terminates execution** and returns an error. If the function was uploading to OSS or committing an RDS transaction, the caller **cannot infer the operation definitely failed** from a timeout alone; partial writes or downstream commits may have finished right before termination.

### 3.2. A Request Often Has Multiple Timeouts

~~~mermaid
flowchart LR
    CLIENT["HTTP client\nclient timeout"] --> EDGE["API Gateway/ALB\nupstream timeout"]
    EDGE --> FC["FC function\nexecution timeout"]
    FC --> DB["RDS/query\nstatement timeout"]
    FC --> OSS["OSS SDK\nconnect/read timeout"]
~~~

**Principle:** Configure **per-hop timeouts** around a shared **business deadline**. If a client waits at most 8 seconds, a 10-minute function timeout will not get a response back on time, and can leave pointless background work running after the user has left.

| Layer | Illustrative lab value | Objective |
| --- | --- | --- |
| Client timeout | 8 seconds | UX does not hang excessively |
| API proxy/ALB timeout | Product-dependent, assume 7 seconds | Do not hold connections indefinitely |
| FC business deadline | 6 seconds | Actively return error/accepted before proxy timeout |
| HTTP SDK connect timeout | 0.5–1 second | Fail fast if connection cannot open |
| HTTP SDK request timeout | 2–3 seconds | Do not exhaust deadline budget |
| DB query timeout | 2 seconds | Protect connection pool |

Numbers in the table are **lab assumptions**, not Alibaba Cloud ALB/API Gateway defaults. Verify actual timeouts/max timeouts on each service. Desired ordering varies with abort/cancel and retry behavior; the goal is **requests not outliving the user's deadline indefinitely**.

### 3.3. Choosing Sync vs. Async for Long Tasks

| Task | Suitable mode | Why |
| --- | --- | --- |
| Read catalog, check price, confirm status | **Synchronous HTTP** | User needs immediate result |
| Resize large images, OCR, render reports | **Async invocation / event** | Avoid blocking the browser |
| Batch thousands of OSS files | **OSS event + queue/async workflow** | Concurrency limits, retries, DLQ |
| Long-running jobs needing status tracking | **Asynchronous Task** and status store | Track progress and survive disconnects |
| Multi-step workflows with dependencies | **Serverless Workflow/Flow** or suitable orchestrator | Retries, checkpoints, step coordination |

HTTP triggers default to **synchronous**. For request-level async, pass header **X-Fc-Invocation-Type: Async** per docs to receive **202 Accepted** when accepted; this response **does not mean business work succeeded**. With async, maintain a job ID, status, callbacks/destinations, or a polling endpoint.

**Trigger limit note:** Certain **custom event source triggers** enforce a maximum **5-minute** push timeout at the trigger layer, even if the function supports longer execution. Never assume "FC max 24 hours" means every event source waits 24 hours. Check actual limits on OSS/EventBridge/SMQ/RocketMQ/API Gateway and use async queues where needed.

### 3.4. When Timeouts Occur

Common causes:

1. **Cold start:** Slow JVM/server boot, image pull, or heavy initializer.
2. **CPU bound:** Image conversion, compression, encryption, PDF/OCR needing more CPU.
3. **I/O bound:** Slow RDS queries, slow OSS transfers, API calls with retries.
4. **Contention:** High per-instance concurrency saturating thread/connection pools.
5. **Network:** DNS, VPC, security groups, misconfigured NAT/routes, or connect timeouts.
6. **Algorithm:** Huge loops, unchunked batches, recursive invocations.

Investigation workflow: grab the **request ID**, separate cold-start vs. handler duration, measure dependency latencies, and inspect CPU/memory metrics and retry logs. Only increase Execution Timeout when the task **legitimately needs more time**—do not mask hangs or deadlocks.

### 3.5. Protecting Data on Timeouts or Retries

Suppose an invoice-creation function runs:

~~~text
1. Receive request order_id=O-123
2. Insert invoice row in RDS (succeeds)
3. Upload PDF to OSS (finishes)
4. Timeout before returning HTTP 200
5. Client retries the same order_id
~~~

Without idempotency, the retry can create **two invoices** or overwrite files. Safer design:

- Use an **idempotency key**/unique constraint in RDS.
- Record explicit state **PENDING → PROCESSING → COMPLETED/FAILED**.
- Name OSS objects using the job/order ID rather than random filenames per retry.
- Verify existing outcomes (HEAD/DB row) before re-executing side effects.
- On timeout, inspect actual state rather than automatically assuming failure.

Timeouts bound resource usage and UX; **they are not transaction rollbacks**.

## 4. Memory, CPU, and Temporary Storage: Three Distinct Limits

### 4.1. Why Increasing Memory Can Speed Up a Function

A function instance has a **memory limit** and **vCPU allocation**. RAM holds code, runtime, input buffers, allocations, and data structures; CPU governs decoding, compression, encryption, JSON parsing, or Java JIT. In FC, RAM and vCPU follow **ratio constraints**, so check both when scaling specs.

Per the 2026 **Instance types and specifications** page, elastic CPU instances have these bounds:

| Resource | Documented range | Notes |
| --- | --- | --- |
| **vCPU** | **0.05 to 16 cores** | 0.05-core step |
| **Memory** | **128 to 32,768 MB** | 64 MB step; not all CPU/RAM pairs are valid |
| **vCPU : memory (GB)** | Between **1:1 and 1:4** | Must satisfy instance configuration constraints |
| **Temporary disk CPU instance** | **512 MB (default) or 10 GB** as supported | Not durable storage |
| **Maximum function runtime** | **86,400 seconds** | Resource limit, does not keep client connections alive |
| **Temporary disk GPU instance** | Up to **60 GB** per limits page | GPU specs and billing differ |

Actual limits depend on **CPU/GPU instance type**, Region, active features, and quotas. For a video function needing 20 GB of scratch space, picking 32 GB RAM **does not automatically raise temporary disk to 20 GB**.

### 4.2. Memory Consists of Multiple Components

~~~mermaid
flowchart TB
    MEM["Memory limit of one function instance"] --> BASE["Runtime: JVM / Python / Node.js / OS"]
    MEM --> CODE["Application, dependencies, loaded classes"]
    MEM --> HEAP["Heap, request buffers, response buffers"]
    MEM --> POOL["Connection pools, caches, threads"]
    MEM --> OTHER["Native memory, mmap, direct buffers"]
~~~

With **Spring Boot**, setting the JVM heap too close to the memory limit triggers off-heap OOMs: Metaspace, thread stacks, JIT code cache, direct buffers, and native libraries still consume RAM. Leave **headroom**.

Lab example for a **2,048 MB memory limit**:

~~~text
JVM heap target:             1,000 MB
Metaspace/native/thread:       350 MB
Buffers/caches:                250 MB
Request spike margin:          250 MB
Remaining safety reserve:      198 MB
Total planned:               2,048 MB
~~~

This is a **design assumption for discussion**, not a universal JVM formula. Measure actual RSS and heap/native memory under load, tune GC, and check for OOMs.

### 4.3. Distinguishing OOM, Disk-Full, and CPU Saturation

| Symptom | Related limit | How to verify |
| --- | --- | --- |
| Process killed/restarted, **Out of Memory** | Memory limit | FC request/instance logs, memoryUsageMB, memoryLimitMB |
| `/tmp` write fails, **No space left on device** | Temporary disk | Inspect temp dir, file sizes, and disk setting |
| Latency climbs with high CPU | vCPU/CPU time | cpuPercent/cpuQuotaPercent, profiling |
| 429 while RAM has headroom | Instance/concurrency quota | Throttles, instance count, scale-out rate |
| Timeout despite low CPU | I/O wait, network, downstream | Trace RDS/OSS/API, pool waits |
| Slow start after deploy | Init + code/image size | Cold start metrics, startup logs |

**OOM is not always a catchable handler exception.** When the runtime/container is terminated by the system for exceeding memory, the process can vanish before logs or error handlers flush. Use **instance-level metrics**, checking **Max memory usage** and request logs.

### 4.4. Streaming Large Files Instead of Loading Into RAM

**Bad** for multi-GB OSS files:

~~~python
# PSEUDOCODE: illustrates anti-pattern, not a full FC handler.
data = oss_client.get_object(bucket, key).read()
result = process_all_at_once(data)  # holds full input and output in RAM
oss_client.put_object(out_bucket, out_key, result)
~~~

**Better** when the algorithm supports streaming:

~~~python
# PSEUDOCODE: exact multipart upload API depends on OSS SDK.
source = oss_client.get_object(bucket, key)

with create_temp_file() as tmp:
    while True:
        chunk = source.read(1024 * 1024)  # 1 MiB
        if not chunk:
            break
        tmp.write(transform_chunk(chunk))

    tmp.flush()
    tmp.seek(0)
    multipart_upload_stream(oss_client, out_bucket, out_key, tmp)
~~~

**Important:** The second example still writes to temporary disk, so it **does not solve** files larger than disk quota. Images requiring full decoding can consume RAM many times the compressed JPEG/PNG file size. Calculate **uncompressed pixels × channels × bytes per channel** plus algorithm peak memory. For huge workloads, tile images, stream multipart without local buffering, store in NAS/OSS, and pick appropriate function specs or processing services.

### 4.5. Memory Formula for Image Processing

An **8,000 × 6,000 pixel**, 8-bit RGBA image occupies an uncompressed pixel buffer of roughly:

\[
M_{\text{raw}} = 8{,}000 \times 6{,}000 \times 4 \text{ bytes}
              = 192{,}000{,}000 \text{ bytes} \approx 183 \text{ MiB}.
\]

If the library holds **input + output + intermediate buffers**, peak RAM can exceed **3x** the raw buffer, before counting runtime and encoder overhead. Thus an **8 MB** JPEG does not mean the function only needs 8 MB of RAM.

### 4.6. Memory and Concurrency Must Be Evaluated Together

With instance concurrency = **1**, one image is processed at a time. Raising it to **5** allows five large images simultaneously in one process, driving peak memory up sharply:

\[
M_{\text{required}} \approx M_{\text{base}}
 + k \cdot M_{\text{per request}}
 + M_{\text{shared buffers}},
\]

where **k** is the actual number of accepted concurrent requests. This is a **rough estimate**, since caching/memory reuse may behave nonlinearly while GC/native allocations cause unexpected spikes.

Example:

~~~text
M_base:             400 MB
M_per_request:      250 MB
Concurrency k:        5
Estimated memory: 1,650 MB + overhead

At 1,024 MB memory: high OOM risk.
At 2,048 MB memory: has headroom, must load test.
~~~

Raising **k** only makes sense when the workload benefits from sharing an instance without demanding heavy RAM/CPU per request.

### 4.7. Controlling CPU and Memory in a Java Custom Container

For Spring Boot on Custom Container:

- Enable container-aware JVM settings and size heap against **total memory limit**, never setting **-Xmx** equal to the full limit.
- Measure JVM RSS, committed heap, GC pauses, thread count, and connection pool metrics.
- Avoid background schedulers running redundantly across every FC instance.
- Keep HTTP server startup fast; avoid running schema migrations on startup in every instance.
- Allocate enough vCPU for JIT/classloading; under-provisioned CPU slows cold starts and CPU-bound handlers.
- Test profiles like **1 GB/1 vCPU**, **2 GB/1 vCPU**, **2 GB/2 vCPU** only when console-valid, measuring latency/cost instead of defaulting to max RAM.

**CPU and RAM do not scale speed linearly.** A function waiting 800 ms on RDS will see little gain from extra vCPU; optimizing SQL, indexes, network paths, or connection reuse matters more.

### 4.8. Temporary Disk, `/tmp`, and State

FC may reuse instances, so files in **/tmp** or process-local caches can survive across invocations on the same instance; **they are not guaranteed** to exist on new instances. The platform reclaims/rebuilds instances after idle periods, deploys, timeouts, or OOMs.

Never use `/tmp` as a **permanent datastore**. Write important data to **OSS, NAS, RDS**, or an appropriate store. When reading/writing `/tmp`:

- Use unique filenames per request/job ID to avoid collisions.
- Clean up temp files in **finally**, bounding disk usage.
- Do not leave unencrypted PII/secrets sitting across invocations.
- With per-instance concurrency >1, avoid race conditions when requests access the same path.
- If files can exceed disk quota, stream directly or use external storage.

## 5. Sizing by Benchmark, Not Guesswork

Suppose a CPU-bound thumbnail function runs under various profiles:

| Hypothetical profile | Average duration | Peak memory | Estimated billable CPU+RAM usage |
| --- | --- | --- | --- |
| **0.5 vCPU / 1 GB** | 1.8 s | 640 MB | Slow; cheaper or costlier depending on unit rates |
| **1 vCPU / 1 GB** | 1.1 s | 640 MB | Faster; higher CPU allocation |
| **1 vCPU / 2 GB** | 1.1 s | 640 MB | No noticeable duration gain |
| **2 vCPU / 2 GB** | 0.75 s | 650 MB | Pays off if algorithm parallelizes |

**Figures above are purely illustrative**, not FC benchmarks. Choose based on request/GB-s/vCPU-s pricing, p50/p95/p99 latency, OOMs, CPU utilization, request volume, and headroom.

Optimization workflow:

1. Define **SLOs**: e.g., p95 latency under 2 seconds, errors under 0.1% at standard load.
2. Start with baseline **concurrency = 1** if the app is not yet understood.
3. Run the same input set across multiple valid RAM/vCPU profiles.
4. Measure request duration, initialization, CPU quota, peak memory, disk, network, and outputs.
5. Compute costs from actual metrics rather than memory spec alone.
6. Run spike tests to measure quota throttling; pick a config with headroom.
7. Roll out via canary/alias and roll back if metrics degrade.

Only raise RAM with evidence of OOM/GC pressure or latency speedup offsetting cost; only raise CPU with evidence of CPU saturation/compute-bound work.

## 6. Concurrency: Three Levels Not to Confuse

### 6.1. Request Concurrency, Instance Concurrency, and Instance Count

**Request concurrency (C):** number of invocations executing simultaneously across an entire function or qualifier.

**Instance concurrency (k):** maximum invocations **a single function instance** processes simultaneously. Per 2026 FC docs, the supported range is **1–200**, primarily for **Custom Runtime** and **Custom Container**.

**Instance count (N):** number of active function instances in the same scope. This count is capped by function-level quotas, account/Region quotas, and scale-out speed. When multiple functions share an account quota, load on one function can impact others.

~~~mermaid
flowchart TB
    REQ["Incoming requests: 120 requests/s"] --> ROUTER["FC scheduler"]
    ROUTER --> I1["Instance #1\nk <= 10"]
    ROUTER --> I2["Instance #2\nk <= 10"]
    ROUTER --> I3["Instance #3\nk <= 10"]
    ROUTER --> MORE["More instances until quota"]
    I1 --> RDS["RDS: shared downstream capacity"]
    I2 --> RDS
    I3 --> RDS
    MORE --> RDS
~~~

**Increasing per-instance concurrency does not increase an instance's RAM/CPU.** Multiple requests share CPU, heap, thread pools, file descriptors, and database connections. Raising k from 1 to 20 can cut instance count while driving up latency and OOM errors on CPU-heavy requests.

### 6.2. Little's Law: Estimating Concurrency from Throughput and Duration

In steady state, approximate with:

\[
C \approx \lambda \times T,
\]

where:

- **C:** average concurrent invocations.
- **λ:** invocations per second (requests/s).
- **T:** average processing time (seconds); **do not substitute p95 directly for the mean** when computing the average.

Example: a web function handles **120 requests/s**, average duration **0.5 seconds**:

\[
C \approx 120 \times 0.5 = 60 \text{ concurrent requests}.
\]

With **k = 10**, ideal minimum instances:

\[
N_{\text{ideal}} = \left\lceil \frac{C}{k}\right\rceil
                 = \left\lceil \frac{60}{10}\right\rceil = 6.
\]

This is an **estimate**, not a promise the scheduler will always keep exactly 6 instances. Cold starts, traffic bursts, uneven distribution, retries, long-tail latency, per-instance QPS, and autoscaling policies may require more. Production capacity needs headroom, using **p95/p99** separately from the mean formula to evaluate tail-latency risk.

### 6.3. When Should You Increase Instance Concurrency?

| Workload | Effect of raising k | Recommendation |
| --- | --- | --- |
| **I/O-bound HTTP API**, waiting heavily on OSS/RDS/APIs | Can raise utilization and lower instance count | Try k=5/10/20, measure p95 and pools |
| **CPU-bound** such as image encoding or OCR | Requests contend for CPU on same instance; duration rises | Start with low k; raise vCPU or scale out |
| **Memory-heavy** such as high-res image processing | Peak RAM grows per concurrent request | Keep k small or increase RAM with evidence |
| **Java Spring Boot web app** | HTTP thread pool serves concurrently | Cap request threads, connection pools, heap |
| **Node.js custom runtime** | Async I/O via event loop scales well | Blocking JS work stalls the whole instance |
| **Python custom runtime** | Helpful for I/O/worker processes | GIL limits parallel CPU in one CPython process |
| **GPU inference** | Batch/concurrency boosts throughput but uses more VRAM | Benchmark GPU latency, memory, throughput |

**k=200 is a configuration ceiling, not an optimal value.** For a Spring Boot app querying RDS, raising k from 10 to 200 when HikariCP only has 10 connections leaves 190 requests waiting on connections and timing out.

### 6.4. Instance Quotas, Burst, and Scale-Out Rate

FC documentation updated in 2026 shows **varying default quota values across doc pages and policies**: the **Quotas and limits (2026-09-07)** page lists **300 max instances/account/Region** in Quota Center; some sync/scale guides still cite **100 instances**. **The actual Quota Center value for your account/Region is authoritative**—never hardcode 100 or 300 in production designs.

Separate:

1. **Account-level instance quota:** total concurrent instances across functions in a Region.
2. **Function-level maximum instances:** cap on a single function to protect budgets and downstreams.
3. **Reserved instance quota/capacity allocation:** protects a critical function's quota share when sibling functions spike, if supported.
4. **Scale-out burst:** new instances provisioned immediately when traffic spikes.
5. **Instance growth rate:** new instances added per minute after the initial burst.

Per scale-out documentation dated **2026-09-04**:

| Region group | Documented burst limit | Instance growth rate |
| --- | --- | --- |
| China (Hangzhou/Shanghai/Beijing/Zhangjiakou/Shenzhen) | 300 | 300 instances/minute |
| Other documented Regions | 100 | 100 instances/minute |

These are **burst/growth limits**, not **total maximum instances**. Actual Regions/instance types/quotas can differ, and GPU scale-out is slower. Requests exceeding serving capacity can receive **HTTP 429/ResourceExhausted (throttling)**; async events are queued/retried per policy.

### 6.5. Example of 429 Despite Theoretical Concurrency Headroom

Suppose a custom runtime function has:

~~~text
Instance concurrency k = 10
Function max instances    = 20
Theoretical in-flight cap = 200

A spike of 500 concurrent requests arrives in 1 second.
→ 200 requests can be served once all 20 instances are Ready.
→ Excess requests may wait/429/retry depending on invocation mode.
→ During scale-out, cold starts and burst limits also apply.
~~~

Even at 200 concurrent requests, if p95 duration grows due to CPU/DB contention, throughput drops. **Max instances** is a resource safeguard, not a pre-provisioned count.

### 6.6. Protecting RDS from Concurrency Spikes

A web function with k=10, N=30, and HikariCP maxPoolSize=10 can open up to:

\[
\text{DB connections upper bound}
\approx N \times \text{pool size}
= 30 \times 10 = 300,
\]

**before counting** ECS, ACK, reporting, and monitoring consumers hitting the same RDS. RDS has hard connection and throughput limits; raising max instances to 100 turns that upper bound into 1,000 connections.

Mitigations:

- Lower **HikariCP maximumPoolSize** to fit concurrency and the RDS budget; do not copy a 50-connection config from ECS.
- Reuse/pool connections at **instance scope** when suitable; do not open a new connection per HTTP request.
- Set query timeouts, transaction timeouts, and statement timeouts.
- Apply backpressure/queues when backends saturate; do not immediately retry every RDS error.
- Use transactions/unique constraints/idempotency keys when updating the same records.
- Split read/write workloads and cache appropriately without sacrificing required consistency.
- Cap function max instances based on **RDS capacity**, even if FC quota allows more.

### 6.7. Global State and Thread Safety

FC can **reuse instances** across invocations; global objects, in-memory caches, and SDK clients persist across requests. With **k > 1**, multiple requests can access them **concurrently**.

**Safe for controlled sharing:**

- OSS SDK clients or RDS connection pools documented as thread-safe.
- Immutable app configuration with no per-request state.
- Thread-safe metric exporters/loggers.

**Never share:**

- Mutable user sessions, currentOrderId, or authorization context in singletons/globals.
- Shared mutable buffers or hardcoded temp file paths across requests.
- Non-thread-safe transaction/connection objects used concurrently.
- In-memory state as the **business source of truth**, because instances can be reclaimed.

Java pseudocode illustrating unsafe vs. safer request state:

~~~java
// UNSAFE: Spring singleton stores user state on a shared field.
class UnsafeOrderHandler {
    private String currentOrderId;
    void handle(String orderId) {
        this.currentOrderId = orderId;  // Another request can overwrite it.
        process(this.currentOrderId);
    }
}

// BETTER: scope state to the invocation.
class SaferOrderHandler {
    void handle(String orderId) {
        String requestOrderId = orderId;
        process(requestOrderId);
    }
}
~~~

Conversely, **k=1 does not prove race-freeness** if the runtime spawns background threads or code runs async tasks. Test concurrency on the real Custom Runtime/Container.

### 6.8. Avoiding Recursive Invocations and Runaway Costs

Dangerous example:

~~~text
OSS event bucket A → function F
function F writes output into the same bucket/prefix triggering OSS events
→ Function F keeps invoking itself via new events
→ Repeated invocations, throttling, rising bills
~~~

Prevent with **separate source/output prefixes**, event filters matching only inputs, idempotency keys, and max-instance caps/alerts. Concurrency quotas act as a **cost circuit breaker**, not a fix for loop bugs.

## 7. Cold Start: When It Happens and How to Measure It

### 7.1. What Is a Cold Start?

A **Cold start** occurs when FC must prepare a **new function instance** before running an invocation: allocating host/container, fetching code or image, starting the runtime/JVM/HTTP server, running initializers, and loading app resources. Invocations routed to a ready **warm instance** avoid most of this overhead.

~~~mermaid
sequenceDiagram
    participant R as Request
    participant FC as FC Scheduler
    participant I as New Instance
    participant H as Handler
    R->>FC: Invoke function
    FC->>I: Allocate + prepare code/container
    I->>I: Start runtime, load classes/models
    I->>I: Initializer hook (if present)
    FC->>H: Route request when Ready
    H-->>R: Response
    Note over R,H: Cold start + handler time + network
~~~

**A warm start does not mean all background work from the previous invocation finished.** FC can freeze/hibernate instances between invocations. Runtime environments and global clients may stay alive, but unfinished background tasks or timers may be paused; never rely on "fire and forget" background threads after returning from the handler.

### 7.2. Situations Prone to Cold Starts

1. Function has been idle for a while and on-demand instances were reclaimed.
2. Traffic spike demands **more new instances** beyond existing warm ones.
3. Deploying a new code version or changing instance config (memory/CPU/env vars).
4. Instance recreated after timeout, OOM, crash, or platform load balancing.
5. New container image, heavy dependencies, JVM class loading, or model downloads.
6. Function configured with **Minimum Instances = 0** and no instances currently warm.

An Alibaba Cloud FAQ updated April 2026 notes on-demand idle instances are typically reclaimed after **3–5 minutes**, though this is an implementation observation, **not a guaranteed lifetime**. Never write apps relying on a global variable still existing 3 minutes later.

### 7.3. Decomposing Cold Starts to Optimize Effectively

~~~text
Cold start cost
  ├── Infrastructure allocation / runtime sandbox
  ├── Download and unpack code or pull container image
  ├── Start JVM/Node/Python/HTTP server
  ├── Load dependencies/classes/configuration
  ├── Initializer: initialize SDK, DB pool, model, caches
  └── Ready to receive invocation
Warm request cost
  ├── Dispatch to existing instance
  ├── Handler logic + downstream I/O
  └── Serialize/write response
~~~

Do not "optimize" cold starts by raising timeouts when **p95/p99 latency** is the real issue. Clients still wait too long even if the function eventually succeeds. Measure init/cold-start time separately from handler time, then target the largest component.

### 7.4. Heavy Impact of Cold Starts on Java/Spring Boot

Spring Boot startups perform many steps:

- JVM loads classes and runs JIT warmup.
- Framework scans components/auto-configurations and builds the bean graph.
- Starts HTTP server, security filters, metrics, tracing.
- Connects RDS, Redis, OSS/SMQ clients and reads configs.
- Loads native libraries/models/dictionaries if present.

Optimizations:

| Change | Potential benefit | Trade-off |
| --- | --- | --- |
| Remove unused dependencies | Smaller JAR/image, faster classpath/startup | Requires regression testing |
| Disable unneeded auto-configs | Less init work | Might disable a needed feature |
| Defer work unneeded on first request | Shorter startup | Unready tasks must not break requests |
| Move schema migrations to pipeline | Avoid every instance migrating DB | Needs deploy choreography |
| Choose sufficient vCPU | Faster startup/GC/JIT | CPU cost may rise |
| Reuse SDK clients/DB pools | Less setup per request | Connection caps and thread safety |
| Slim/multi-stage OCI image | Faster image pull/startup | Needs supply-chain scanning |
| AOT/native image where suitable | Can slash JVM startup | Build complexity, native behavior checks |
| Minimum Instances | Reduces cold requests within baseline | Billed even when idle |

**Do not preload an entire 10 GB catalog into every function instance** just to save a few queries. Startup time and RAM can spike severely, pushing initial requests into timeouts. Bound cache sizes and set invalidation policies.

### 7.5. Custom Runtime/Custom Container: Startup Command Must Be Exact

In **Custom Runtime**, FC starts the HTTP server via startup command or entrypoint; docs note the server must be ready within **120 seconds** for runtime startup. Wrong commands, missing execute permissions, binding the wrong port, or slow framework boots cause requests to fail before the handler runs.

Rules:

- Use an **explicit startup command** and reproducible build artifacts/images.
- Ensure the app binds the exact **port** FC provides (verify the relevant custom runtime guide).
- Log **Process start**, **HTTP listening**, and **Ready** milestones without logging secrets.
- Verify image architecture/entrypoint/executable permissions and keep base images small.
- With Java, handle shutdown signals and in-flight requests cleanly when instances are released.

**Execution Timeout does not substitute for startup timeout or initializer timeout.** When startup fails, raising the handler timeout will not fix a bad binary path or a Spring ApplicationContext exception.

### 7.6. Initializer and PreStop Hooks

**Initializer** is a lifecycle hook that runs on instance initialization **before the handler receives requests**, suited for creating SDK clients, loading metadata, small models, connection pools, or warming baseline caches.

**PreStop** is called before an instance stops under supported conditions, useful for flushing buffers and closing connections. Do not assume PreStop always runs on crashes/timeouts/OOMs; use persistent stores for guaranteed data.

Illustrative **Node.js Custom Runtime lifecycle** example:

~~~javascript
// PSEUDOCODE, signature/entrypoint must match the runtime version in use.
let ossClient;

export async function initialize(context) {
  // Create one client reused per instance.
  ossClient = createOssClientFromTemporaryCredentials(context);
}

export async function handler(event, context) {
  // Never store caller-specific data in global variables.
  return await processRequest(event, ossClient);
}

export async function preStop() {
  await flushTelemetryWithDeadline();
}
~~~

**This is pseudocode**, not a deployment-ready FC snippet; built-in handlers, custom runtime HTTP servers, and hook signatures vary by language. Consult the Java/Node/Python hook docs and credential policies before implementing.

The **Initializer hook runtime limit is up to 300 seconds** per quotas. Never run multi-minute batch migrations inside it; hook failures prevent the instance from receiving traffic. PreStop also has its own time limit (check current docs).

## 8. Reducing Cold Starts with Minimum Instances and Scaling Policies

### 8.1. On-Demand vs. Keeping Pre-Warmed Instances

In **FC 3.0**, **Elastic Instances** scale with traffic. With **Minimum Instances = 0**, a pure on-demand model experiences cold starts whenever no warm instance exists. Setting **Minimum Instances > 0** keeps a minimum number of instances prepared, reducing startup latency **within that capacity**.

| Configuration | Benefit | Drawback |
| --- | --- | --- |
| **Minimum Instances = 0** | Lowest cost when traffic is sparse | First request after idle/spike can be cold |
| **Minimum Instances = 1** | One warm instance ready | Retention charges; can still exceed k |
| **Minimum Instances = 5** | Larger warm concurrent baseline | Higher idle fees; still cold above baseline |
| **Scheduled Minimum Instances** | Raises baseline ahead of peak hours | Needs forecasting and timezone/schedule ops |
| **Metric-based scaling** | Adjusts baseline to observed demand | Reaction lag, configuration complexity |

For CPU elastic instances, 2026 docs use **Minimum Instances + shallow hibernation** for pre-warming. **Provisioned Instances** on newer instance-type pages now focus on **GPU functions/dedicated resource pools**, while older docs broadly termed pre-warmed capacity provisioned. When coordinating with ops teams, specify **FC version/instance type and exact console field names** to avoid confusion.

### 8.2. Minimum Instances Does Not Eliminate All Cold Starts

Suppose:

~~~text
Minimum Instances = 3
Instance Concurrency k = 10
Theoretical warm request capacity = 30 in-flight requests

A burst of 100 simultaneous requests arrives:
  30 requests can enter warm capacity
  70 remaining requests need new instances/queue/throttling
  → cold starts still occur on the overflow
~~~

If small RAM/CPU prevents an instance from effectively running k=10 concurrently, actual warm capacity is **under 30**. For tight latency SLOs, size reserves from load tests rather than k × N formulas alone.

### 8.3. Hibernation and Idle Charges

Per **FC Billing Overview 2026**, instances retained via Minimum Instances can enter **Shallow Hibernation** when idle, reducing charges:

- **vCPU in idle/hibernation state:** docs note **no vCPU charge** in this state.
- **Memory:** retaining RAM in idle state still incurs memory charges per tariff.
- **GPU:** has reduced idle charges compared to active, at rates varying by GPU series.

Thus **Minimum Instances = 1 is not free** merely because no requests arrive. A high-memory function kept at Minimum Instances **24/7** still generates meaningful charges. Pricing also depends on Region/instance type, Free Tier, request counts, active/idle duration, and other features.

### 8.4. Scaling Policy Configuration and Lifecycle

In FC 3.0 Console, per docs dated **2026-07-08**:

1. Open **Functions → Create Function**, select Region and instance config.
2. Under **Scaling Policy**, configure **Minimum Instances** during creation if needed.
3. For an existing function, open **Function Details → Scaling Policy → Elastic policy** to edit.
4. Set **scheduled** or **metric-based** elastic policies if required by the workload.
5. Inspect **Monitoring Metrics / Minimum Instances** to verify how many instances were held warm over time.
6. To stop baseline retention charges, set **Minimum Instances = 0** or remove unneeded policies.

**Minimum Instances** binds to an **alias or LATEST** per product limits. When releasing a new version, check which qualifier holds the alias, traffic routing, and policy; never assume instances warmed for an old version automatically warm the new version.

### 8.5. Calculating Baseline Warm Instances

Example peak traffic **60 req/s**, average handler time **0.4s**, k=8:

\[
C_{\text{avg}} = 60 \times 0.4 = 24,
\quad
N_{\text{ideal}} = \lceil 24/8 \rceil = 3.
\]

Adding a 30% capacity buffer:

\[
N_{\text{baseline}} \approx \lceil 3 \times 1.3 \rceil = 4.
\]

This is an **illustrative model**, not a required provisioned count. If traffic bursts to 300 req/s, cold starts still happen. Measure peaks/bursts over time, p99 startup, connection pools, and quotas.

### 8.6. Is Manual Ping Pre-Warming Reliable?

Sending HTTP pings every few minutes **does not guarantee** FC keeps that instance forever or routes real traffic to it. Excessive pings also incur invocation fees and may accidentally trigger business logic.

Better practices:

- Optimize startup first.
- Use **Minimum Instances/scheduled policies** when justified by latency SLOs and budget.
- Size min baselines using **measured traffic evidence**, instead of setting 10 instances "just to be safe."
- Load test both the **cold path** and the **warm path**.

### 8.7. Code/Config Changes Trigger Fresh Cold Starts

Deploying a new version or updating env vars, RAM/CPU/concurrency, or container images forces FC to spin up new instances. Therefore:

- Run smoke tests after every deploy.
- Use aliases/versions for canary traffic to reduce blast radius.
- Watch p95/p99 latency during rollout, not just error counts.
- Verify min-instance policies **attach to the right version/alias** and check overlap costs for old/new versions during transition.
- Avoid changing unrelated settings simultaneously so regressions remain attributable.

## 9. Synchronous, Asynchronous, Retries, and Backpressure Under Load

### 9.1. FC Does Not Auto-Retry Synchronous Calls

Per **Retry mechanism (2026)** docs:

- **Synchronous invocation:** FC **does not auto-retry** failed handlers. Clients may retry per client SDK/HTTP policy, so the server must still be idempotent.
- **Asynchronous invocation:** FC can **retry** handler errors per configured policy and message lifetime. Docs cite a default of **3 retries** on handler errors, adjustable within limits, with separate backoff for throttling.
- **Event source triggers:** Sources (SMQ, RocketMQ, Kafka, OSS, EventBridge...) have distinct delivery, batching, fault-tolerance, and retry rules. Do not conflate them with FC async invocation retries.

~~~mermaid
flowchart TD
    UP["OSS upload / Queue event"] --> TRIGGER["Trigger"]
    TRIGGER --> ASYNC["Async invocation"]
    ASYNC --> GATE{"Instance capacity available?"}
    GATE -- "No" --> BACKOFF["Queue & retry/backoff\ncheck TTL"]
    GATE -- "Yes" --> HANDLER["Function handler"]
    HANDLER --> DONE{"Succeeded?"}
    DONE -- "Yes" --> RESULT["Record completed; callback/event"]
    DONE -- "No" --> RETRY{"Retry budget left?"}
    RETRY -- "Yes" --> BACKOFF
    RETRY -- "No" --> DLQ["Failure destination / DLQ / alarm"]
    BACKOFF --> GATE
~~~

**At-least-once** is the safe design assumption for event/queue pipelines. Since events can be redelivered, avoid non-idempotent side effects:

- Build keys like **bucket + objectKey + versionId/event ID** to distinguish inputs.
- Persist processing status using **RDS unique keys** or conditional storage operations.
- Never write outputs back into a prefix firing the same trigger without anti-recursion filtering.
- Set max retries, event TTL, and failure destinations.
- Log request IDs and job IDs in logs and output object metadata.

### 9.2. Why Aggressive Retries Collapse Systems

Suppose RDS is overloaded and 100 invocations fail queries. If all 100 immediately retry **3 times**, RDS absorbs 300 more connections/queries, slowing recovery.

Use **exponential backoff with jitter**, cap retry counts, and distinguish **retryable** errors (transient timeouts, 429) from **non-retryable** errors (invalid input, missing object from bad request, authentication failed). For async triggers, align trigger-level and FC retry/DLQ settings to prevent multi-layer retry amplification.

### 9.3. Protecting Systems via Max Instances, Queue Depth, and Batch Size

| Control | Benefit | Risk if misconfigured |
| --- | --- | --- |
| **Function max instances** | Prevents exceeding RDS capacity/budget | Throttling/queue backlogs |
| **Instance concurrency** | Cuts instance count on I/O-heavy loads | Memory/thread pool contention |
| **Minimum Instances** | Cuts cold starts at baseline | Idle charges |
| **Queue/batch size** | Batches events and smooths traffic | Overly large batches cause timeouts/partial failures |
| **Retry + DLQ** | Improves event recovery | Duplicate work, queue age, rising bills |
| **SDK/downstream timeouts** | Stops connections hanging forever | Too low causes false timeouts |
| **API rate limiting** | Shields backend from abuse | Can block valid users during spikes |

For heavy CPU/video jobs, a queue + capped instances is often far more reliable than blindly raising FC quotas. To avoid long queue backlogs, monitor **age of oldest message**, pending counts, timeout/error rates, and SLA completion times.

## 10. Observability: Distinguishing Cold, Warm, OOM, Timeout, and Throttling

### 10.1. Logging by Request ID and Instance ID

When debugging FC, capture at least:

| Field | Why it matters |
| --- | --- |
| **requestId** | Traces a specific invocation |
| **function name/version/alias** | Confirms which artifact actually ran |
| **instanceId** | Separates warm instances from fresh ones |
| **coldStart/initDuration** when available | Quantifies startup overhead |
| **handlerDuration/end-to-end latency** | Separates slow logic from network overhead |
| **memoryUsageMB/memoryLimitMB** | Spots memory pressure/OOMs |
| **cpuPercent/cpuQuotaPercent** | Spots CPU saturation |
| **concurrentRequests** | Measures per-instance load |
| **throttles/429/ResourceExhausted** | Identifies quota/scale-rate limits |
| **status/error type** | Timeout, handled error, unhandled crash |
| **jobId/orderId/objectKey** | Correlates business records and retries |

Use **SLS (Simple Log Service)**, CloudMonitor, and FC dashboards per project permissions. Never log **AccessKeys, STS tokens, Authorization headers, cookies, or personal data**.

### 10.2. Instance-Level Metrics in FC

**Instance-level metrics (2026-08-04)** docs provide fields:

~~~text
cpuPercent
cpuQuotaPercent
memoryUsageMB
memoryLimitMB
rxBytes
txBytes
rxTotalBytes
txTotalBytes
concurrentRequests
hostname
~~~

Example:

~~~text
function = thumbnail-worker
memoryLimitMB = 2048
memoryUsageMB = 1830
cpuPercent = 145
cpuQuotaPercent = 100
concurrentRequests = 8
~~~

Interpretation: memory has tight headroom; CPU is near/over quota as metered by FC; concurrency 8 may be too high for encoding. Check p95 duration, GC/worker counts, and error rates, and test k=2/4 instead of raising to 20.

**`cpuPercent` can exceed 100% in metrics** due to preemption/measurement mechanics and differs from a fixed vCPU count. Do not compare 145% directly to a 1-core ECS VM without understanding **cpuQuotaPercent** in the docs.

### 10.3. Request-Level and Function-Level Metrics

A minimal dashboard:

| Metric | Purpose | Reference lab threshold |
| --- | --- | --- |
| **Invocations/RPS** | Load level | Compare against traffic baseline |
| **p50/p95/p99 duration** | Tail latency, SLO | Alert if p95 > 1.5× baseline |
| **Cold start count/latency** | Slow first-request ratio | Compare cold vs. warm per version |
| **Errors/timeouts** | Processing quality | Alert on sudden spikes |
| **Throttles/HTTP 429** | Quota/scale saturation | Any 429 beyond budget |
| **Active/idle instances** | Scaling and idle cost | Compare against minimum instance policy |
| **Memory peak/OOM** | RAM sizing | Alert near limit |
| **CPU utilization** | vCPU bottleneck | Compare with quota and p95 |
| **Async backlog/age** | Event freshness | Per job SLA |
| **RDS connection count** | Downstream protection | Stay inside connection budget |
| **OSS request failures** | Dependency health | 4xx permissions vs. 5xx transient |

Exact metrics depend on FC version, logging enabled, and SLS permissions. **Request-level metrics** and **instance-level metrics** must be enabled per docs if not already collected; do not assume the console captures every field by default.

### 10.4. `X-Fc-Log-Result` When Concurrency > 1

Per **Instance concurrency (2026-08-21)** docs, when **Instance Concurrency > 1**, FC **does not return request execution logs in the `X-Fc-Log-Result` HTTP response header**, even if the client requests tail logs. Because multiple requests share an instance, logs for a single request cannot be isolated in the header that way.

Therefore:

- Log **requestId, traceId, jobId** in every log entry.
- Centralize logs via SLS/observability systems.
- Never rely on response-header tail logs as your sole debug method when concurrency is enabled.
- Ensure logger/trace context does not bleed across threads or async tasks.

### 10.5. Empirically Identifying Cold-Start Requests

Example test plan:

1. Record timestamp and ID of the **first request after deploy**.
2. Send several sequential requests and record durations for the warm path.
3. Run a request spike within quota to force new instances.
4. Compare p95/p99, new instance counts, and initialization logs.
5. Wait idle longer than several minutes and invoke again; however, **this does not guarantee** a cold start occurred.
6. Enable Minimum Instances=1 in the lab and repeat the same test.
7. Compare latency differences, instance counts, and billable idle duration.

Never claim cold starts are eliminated based on three calls from one client; the scheduler may hit a warm instance in small tests.

### 10.6. Tracing I/O: Cut Latency Before Raising Memory

A Spring Boot API execution:

~~~text
End-to-end duration = 1800 ms
  100 ms: controller/auth
  950 ms: RDS query
  600 ms: OSS GET
  150 ms: serialization/network
~~~

Adding vCPU helps very little when **RDS and OSS take 1,550 ms**. Inspect SQL indexes, connection reuse, internal OSS endpoints, SDK call counts, and payloads. When backends are slow, raising instance concurrency drives more concurrent load into RDS/OSS and causes more failures.

**Measure first, fix the real bottleneck, measure again** is far more reliable than bumping timeouts or memory across the board.

## 11. Billing, Budgets, and Choosing Between FC and ECS/ACK/SAE

### 11.1. Main FC Cost Components

Per **Function Compute Billing Overview 2026**, charges can include:

- **Request fees** per invocation per active product/pricing model.
- **Active elastic instance usage** by vCPU, memory, and execution duration.
- **Idle/Shallow Hibernation resources** when Minimum Instances > 0, especially retained memory.
- **GPU provisioned/dedicated capacity** for GPU workloads.
- **Outbound Internet traffic, VPC-related resources, NAT/EIP**, per configuration.
- **SLS logs, CloudMonitor, NAS, OSS operations, ACR image storage, and downstream services**.

Actual pricing varies by **Region, instance type, tiers, time period, billing edition, and subscriptions/coupons**. Do not quote a fixed USD/GB-s price for every account.

### 11.2. Cost Model for Comparing Configurations

For an active CPU function, a rough comparison model is:

\[
\begin{aligned}
\text{Active CPU usage} &\approx \sum_i \text{vCPU}_i \times t_i,\\
\text{Active memory usage} &\approx \sum_i \text{GB}_i \times t_i,\\
\text{Total cost} &\approx C_{\text{active CPU}} + C_{\text{active memory}}\\
  &\quad + C_{\text{idle memory}} + C_{\text{requests}} + C_{\text{network/logs/dependencies}}.
\end{aligned}
\]

**This is a comparison model, not an official invoice**: billing granularity, hibernation states, minimum billing windows, GPU rules, and free tiers change final numbers. Always verify against FC Billing Overview and the billing console.

### 11.3. Raising Instance Concurrency Can Save Money, Not Always

Suppose three **I/O-bound** requests each take 10 seconds:

~~~text
k = 1:
  Instance A: 10 s
  Instance B: 10 s
  Instance C: 10 s
  Total active instance duration ≈ 30 instance-seconds

k = 10:
  One instance runs three requests concurrently
  Total active instance duration ≈ 10 instance-seconds
~~~

With fixed memory/CPU and non-contending requests, higher k can reduce billable instance duration. **However**, if concurrency pushes per-request latency from 10 to 30 seconds due to CPU/RDS contention, savings evaporate. Benchmarks must compare latency, error rate, and real price together.

### 11.4. Minimum Instances: Trading Money for Latency

An API receiving 1 request/minute with a p99 requirement under 500 ms may not fit pure on-demand if Java cold starts take 2–5 seconds. Minimum Instances can cut cold starts at the price of idle memory fees.

Conversely, a nightly report job that does not need sub-second responses can keep **Minimum Instances = 0** and run async. Latency goals determine cost-effectiveness.

### 11.5. When to Choose FC, SAE, ECS, or ACK?

| Model | Best fit | Considerations |
| --- | --- | --- |
| **FC on-demand** | Event-driven, variable traffic, short or async jobs | Cold starts, concurrency quotas, retries |
| **FC Minimum Instances** | Latency-sensitive APIs wanting serverless ops | Idle charges, scale-out overflow |
| **Serverless App Engine (SAE)** | Long-running Java/Spring Boot web apps managed at app level | Min replicas/scale-to-zero, rollouts, product pricing |
| **ECS** | Long-running custom stacks, deep OS/network needs, steady load | VM management, patching, capacity ops |
| **ACK** | Containerized microservices needing Kubernetes orchestration | Cluster complexity, node pools/ALB, ops |

No option wins for every workload. A steady 24/7 HTTP API often fits SAE/ACK/ECS better than holding many FC instances warm continuously; sparse OSS thumbnail events benefit from on-demand FC.

### 11.6. Budget Protection

1. Apply **resource groups and project/environment/owner/costcenter tags**.
2. Set **maximum instances** to stop infinite trigger loops from exploding bills.
3. Configure alerts on request spikes, throttles, duration, errors, and idle instance usage.
4. Use **Budget/Cost Management** per account/product and sensible log retention.
5. Audit Min Instances after peak events; return to 0 if warm capacity is no longer needed for SLAs.
6. Budget for **retries, failure storms, large payloads, networking, and NAS/OSS**, not just handler CPU.
7. For GPU and provisioned capacity, monitor resource pool charges even when zero inference requests arrive.

## 12. Security and Reliability as Functions Scale

### 12.1. RAM Roles and Credentials

Function Compute can receive **temporary credentials** via an **execution role/RAM role** to access OSS, RDS, and supported Alibaba Cloud services. **Never hardcode AccessKeys** in code/images or print secrets to request logs. Scope permissions to actual resources:

| Function | Needed permissions | Must not grant |
| --- | --- | --- |
| **image-resizer** | OSS GetObject on source prefix, PutObject on target prefix | OSS full admin / all buckets in account |
| **invoice-generator** | OSS PutObject to invoices/, RDS via proper network and identity | DeleteBucket or modifying RAM policies |
| **report-reader** | OSS GetObject on reports, no write | PUT/DELETE just for convenience |
| **maintenance-job** | Only approved API permissions | Ownerless wildcard admin |

For Custom Containers or Spring Boot, use credentials provided via the **FC execution role/SDK credential provider** rather than long-lived account AccessKeys. Distinguish **HTTP caller authorization** (inbound request) from **function permissions calling OSS/RDS** (outbound).

### 12.2. Securing HTTP Triggers

HTTP triggers offer built-in authentication modes and can sit behind API Gateway/ALB. If a function accepts order data:

- Verify tokens/signatures/API credentials at the edge or inside the app per policy.
- Enforce orderId/tenant-level authorization; never assume knowing the function URL grants access.
- Rate-limit and cap payload sizes to curb abuse and costs.
- Validate JSON schemas and file types/contents; never parse unbounded input.
- Write audit events without logging secrets/PII.

**Built-in HTTP trigger domains are documented for testing, not as stable production custom domains.** For public products, use an enterprise custom domain and Region-appropriate security/ICP configurations.

### 12.3. VPC, RDS, and OSS Network Paths

If a function must reach **private RDS** or VPC resources, configure supported FC VPC connectivity, VPC, vSwitches, and security groups. Verify routing, DNS, and ACLs; do not assume a VPC-attached function automatically has outbound Internet access. Reaching external APIs may require a **NAT Gateway** or outbound path, adding cost.

A function **timing out on RDS** may not lack CPU/RAM—causes include:

- Wrong VPC/vSwitch/SG or database port.
- DNS/route unable to reach the RDS endpoint.
- Instance scale-out causing a connection storm.
- TLS handshake/certificate issues, DNS caching, or connection pool leaks.
- High RDS CPU/connections/locks or unindexed SQL.

Investigate latencies, traces, and network metrics before setting the function timeout to 1 hour.

### 12.4. No Guarantee of Cross-Invocation State

FC may reuse global variables and `/tmp`, but instances can be destroyed/reconstructed anytime per service policy. Therefore:

1. **Never store shopping carts or transaction state** solely in global variables.
2. Never allow user A's data in a singleton to leak to user B when **concurrency > 1**.
3. Close or bound connection pools, file descriptors, and open HTTP sockets.
4. Finish transactions before the handler returns; never "fire and forget" RDS writes in background threads.
5. Use OSS/RDS/Redis with proper consistency and retention.
6. For long-running jobs, persist checkpoints and status so retries can resume after timeouts/crashes.

### 12.5. Deployment and Rollback

Changing timeout, memory, CPU, concurrency, or min instances is a **production change**:

- Record baseline/version of the function and qualifier/alias.
- Use aliases/canary rollouts when available.
- Verify startup, memory headroom, and billing after deploy.
- Keep **max instances** caps protecting RDS and budgets.
- Maintain rollback configs and artifacts; avoid changing code + CPU + concurrency + RDS settings all at once unnecessarily.
- When shutting down lab features, remove triggers and min-instance policies per ownership to prevent recurring bills.

## 13. Diagnosing Timeout, Memory, Concurrency, and Cold Start

| Symptom | Likely cause | Verification / action |
| --- | --- | --- |
| First request after idle slow; later requests fast | Cold start | Cold-start/init logs, compare warm requests, optimize startup |
| All requests slow | Handler, DB, OSS, or CPU/GC | Tracing, p95, cpuPercent, RDS slow queries |
| Function times out at 60 s | Default Execution Timeout or hung handler | Timeout config, request logs, dependency deadlines |
| Function keeps running after client timeout | Upstream/client deadline shorter than FC timeout | Align deadlines, cancellation/idempotency |
| Custom Runtime not ready | Bad startup command, wrong bind port, boot > startup limit | Startup logs, entrypoint, HTTP listener |
| OOM/process exits unexpectedly | RAM limit/heap/native buffers too high | memoryUsageMB, JVM RSS/heap, lower k or raise RAM |
| Disk full processing images | Insufficient temporary disk | Disk setting, temp cleanup, streaming |
| Raising RAM does not cut latency | I/O-bound RDS/OSS or separate CPU bottleneck | Trace, vCPU quota, SQL/OSS calls |
| Raising InstanceConcurrency raises 5xx | Thread safety/pool/OOM contention | Load test, roll back k, pool metrics |
| 429/ResourceExhausted | Function/account quota, burst/rate limit | Quota Center, Throttles metric, concurrency |
| 429 on initial spike below total quota | Burst/growth rate, cold start | Scale-out docs, pre-warm/smoothing |
| Async queue backlog grows | Low processing capacity or high retries | Queue age, pending, function errors |
| Event processed twice | At-least-once delivery/retry | Idempotency key, unique constraint |
| Function invokes itself repeatedly | OSS output re-triggers same trigger | Prefix filter, function max instances |
| One user sees another's state | Shared mutable global state reused/concurrent | Code review, isolate request data |
| RDS Too many connections | Instance count × pool size too high | RDS connection count, cut pool/max instances |
| MinInstances=1 still cold under high load | Warm capacity saturated | k × min instances, overflow demand |
| High idle cost with Minimum Instances enabled | RAM retained in hibernation | Billing, min policy, schedule |
| Missing X-Fc-Log-Result | concurrency >1 does not support tail header logs | Use SLS and requestId |
| Cold-latency spike on new deploy | Fresh instances booting/JVM/image pull | Canary/version startup metrics |
| WebSocket drops on long connection | Execution timeout or idle connection timeout | Reconnect logic, ping/pong, TTL |
| Random timeouts calling OSS | Missing network/retries/circuit breaker | OSS SDK timeouts, retry budget, trace |

### 13.1. Seven-Step Isolation Flow

~~~mermaid
flowchart TD
    A["Request error / high latency"] --> B{"HTTP 429?"}
    B -- "Yes" --> Q["Quotas, burst, max instances, k"]
    B -- "No" --> C{"OOM / process restart?"}
    C -- "Yes" --> M["RAM, native buffers, concurrency"]
    C -- "No" --> D{"Cold first request?"}
    D -- "Yes" --> W["Image/code size, startup, initializer, min instances"]
    D -- "No" --> E{"Timeout?"}
    E -- "Yes" --> T["Deadlines, network, RDS, OSS, CPU"]
    E -- "No" --> H["Logic, auth, input, downstream status"]
    Q --> OBS["Logs, metrics, load test"]
    M --> OBS
    W --> OBS
    T --> OBS
    H --> OBS
~~~

1. Collect **requestId, timestamp, version/alias, and client error**.
2. Determine whether the invocation is **sync or async** and which layer emitted the error.
3. Check for **429, timeout, OOM, startup error**, or application exception.
4. Inspect FC function metrics and **instance-level CPU/memory/concurrency**.
5. Read traces/logs for OSS/RDS/HTTP dependencies.
6. Reproduce with identical input/config in the lab; change **one variable at a time**.
7. Re-measure p95/p99, throttles, errors, and cost; update runbook/rollback docs.

### 13.2. Avoid "Quick Fixes" with Side Effects

- **Setting timeout to 24 hours on every API:** holds resources hostage without fixing hung dependencies.
- **Maxing out memory:** unlikely to speed up an API waiting on RDS.
- **Setting concurrency=200:** saturates CPU/heap/thread pools and degrades tail latency.
- **Leaving Minimum Instances=20 forever:** drives heavy idle memory charges.
- **Opening HTTP triggers unauthenticated for testing:** invites abuse and budget burn.
- **Blasting 10,000 load-test requests into production:** causes costs and impacts RDS/customers.
- **Retrying every error immediately:** triggers retry storms and duplicate invoices/objects.
- **Using `/tmp` as a database:** data vanishes when instances are reclaimed.

## 14. Lab: Benchmarking Functions and Processing OSS Images

**Scenario:** An e-commerce app generates thumbnails when users upload images to OSS while exposing a Spring Boot API to check image status. The team wants to optimize **p95 latency, errors, throughput, cold starts, and cost**.

### 14.1. Proposed Architecture

~~~mermaid
flowchart LR
    USER["Customer"] --> API["Spring Boot API\nFC Web Function"]
    API --> DB["RDS: image_jobs"]
    USER --> OSSIN["OSS incoming/"]
    OSSIN -- "ObjectCreated event" --> EVENT["Event trigger / queue"]
    EVENT --> WORKER["FC image-worker\nasync, max instances"]
    WORKER --> OSSOUT["OSS thumbnails/"]
    WORKER --> DB
    API --> OSSOUT
    WORKER --> SLS["SLS + CloudMonitor"]
    API --> SLS
~~~

Requirements:

- **API status**: p95 under **700 ms** on warm path, user-scoped authorization; never process images inside the HTTP request.
- **Image worker**: process valid images within **120 seconds** under normal backlog, with zero duplicate outputs.
- **RDS**: maximum **100 connections** reserved for the two functions in the lab.
- **FC**: stay within preset budget; cap worker instance count, enable DLQ.
- **OSS**: output bucket uses prefix **thumbnails/**, never re-triggering the worker.

Numeric targets are **lab illustrations**, not Alibaba Cloud SLAs.

### 14.2. Task A – Parameter Design Table

Fill in proposed specs:

| Function | Invocation | Timeout | RAM/vCPU | Instance k | Min instances | Max instances |
| --- | --- | --- | --- | --- | --- | --- |
| **shop-api** | HTTP sync | 10 s | 1–2 GB, valid CPU | 5 or 10 | 0 or 1 | 10 |
| **image-worker** | OSS event async | 120 s | 2 GB and matching CPU | 1 | 0 | 5 |

This is an **assumed baseline** to be adjusted after benchmarking. Specifically:

- shop-api **k>1 only when** using a compatible Custom Runtime/Custom Container.
- image-worker can use a built-in runtime, in which case multi-instance concurrency is not enabled.
- Max instances 5 on the worker caps processing rate while protecting RDS/OSS from overload.
- Min instances=1 for the API only if justified by cold-latency SLOs and idle budget.
- If files are huge or 120 s is insufficient, split jobs/use async workflows.

### 14.3. Task B – Safe Lab Function Setup

1. Select FC 3.0, Region, and tagged resource group with owner.
2. Create **image-worker** using a suitable built-in or custom runtime to read OSS input, process, and write OSS output.
3. Create **shop-api** via Custom Runtime/Container if running a Spring Boot HTTP server.
4. Scope RAM execution roles strictly to source GetObject, target PutObject, and RDS if needed.
5. Configure VPC/vSwitch/SG to reach RDS; verify outbound OSS routing.
6. Use **incoming/** as event prefix and **thumbnails/** as distinct output prefix.
7. Configure retries/backoff and failure destinations; set max instances.
8. Enable SLS/CloudMonitor and verify log retention/costs.

Do not create live cloud resources if no authorized lab account is available; submit diagrams, IAM matrices, and a measurement plan instead.

### 14.4. Task C – Measuring Cold and Warm Baselines

Send one HTTP request to the lab API; record **requestId, latency, status, version**. Then send 10 sequential requests and compare latencies for the warm path. Wait long enough for idle reclaim and retry. If you cannot verify it was cold, do not assert it—confirm via cold-start/instance logs.

Sample recording table:

| Request | Type | End-to-end latency | Handler duration | Memory peak | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Cold (if confirmed) | Record measured | Record measured | Record | 200/4xx/5xx |
| 2 | Warm | Record measured | Record measured | Record | ... |
| 3 | Warm | Record measured | Record measured | Record | ... |
| 11 | After idle | Record measured | Record measured | Record | ... |

**Reports must separate** client latency, handler time, and init time. If the client times out before FC responds, do not classify it as an FC timeout when request logs show the handler kept running.

### 14.5. Task D – Comparing Memory/CPU Profiles

Repeat processing the same **100 lab images** across valid configs:

| Profile | RAM | vCPU | k | Observations to record |
| --- | --- | --- | --- | --- |
| A | 1 GB | 0.5 | 1 | Duration, CPU, peak RAM, errors |
| B | 2 GB | 1 | 1 | Compare vs. A |
| C | 2 GB | 2 | 1 | Compare vs. B if valid combo |
| D | 2 GB | 1 | 4 | Use only if runtime supports multi-concurrency |

Check **OOMs**, p95 duration, CPU quota, memory headroom, and active usage costs. Under profile D, if 4 large images running concurrently trigger OOM, that is evidence to lower k, not proof FC cannot scale.

### 14.6. Task E – Load Testing k and Max Instances

Execute **only in the lab** with moderate load:

1. Start at **10 req/s** for 1–2 minutes for a baseline.
2. Step up to **30 req/s**, then **60 req/s** if quota/budget allow.
3. Monitor invocations, p95/p99, CPU, memory, instance count, 429s, and RDS connections.
4. Adjust k from **1 → 5 → 10** on the Web Function if supported, holding other parameters fixed.
5. For each k, measure instance count, total active duration, cold starts, and error rate.
6. Back off load if throttling appears; do not push load indefinitely.
7. Compute C ≈ λ×T and N≈ceil(C/k) and compare with actual instances.

**Never run unbounded load tests**, because FC auto-scales while RDS and budgets still have limits. Record test timestamps, input sizes, and command harnesses for reproducibility.

### 14.7. Task F – Analyzing Timeouts and Retries

Assume image-worker encounters these cases:

| Event | Observation | Action |
| --- | --- | --- |
| 5 MB image takes 3 s | OK | Keep sensible timeout |
| 80 MB image decodes to 1 GB RAM | OOM | Cap image dimensions, stream/tile, or increase RAM |
| RDS query waits 15 s | Function timeout 10 s | Tune DB, SDK deadlines, async design |
| OSS GET fails with intermittent 503 | Retryable I/O failure | Backoff + jitter, bounded attempts |
| Invalid image input | Parse error | Do not retry endlessly; route to failure destination |
| Duplicate event for same key | Duplicate delivery | Idempotency key, unique job state |
| Worker writes output and re-triggers event | Recursive trigger | Prefix filter and max instances |

Learners must explain when **raising the function timeout** is justified versus fixing the architecture. If output upload succeeds but the invocation times out before updating RDS, retries must check output/DB state first to avoid producing duplicate results.

### 14.8. Task G – Minimum Instances and Cost

Suppose the API gets sparse traffic but requires p99 under 700 ms:

1. Compare latency at **Minimum Instances = 0** vs. **1** with identical RAM/vCPU.
2. Repeat the test after a deployment to observe cold starts on a new version.
3. Calculate active CPU/GB-seconds and idle memory-hours from real metrics.
4. Note pros/cons of **Scheduled Minimum Instances**, e.g., scaling up before 08:00 and down after 18:00.
5. Send a spike exceeding baseline capacity and explain why cold starts still occur.
6. Set a budget alert and check next month's bill after policy changes so orphaned instances are not left running.

Never claim "MinInstances is always cheaper" or "serverless is always free when idle"; charges depend on configuration and billing.

### 14.9. Task H – Lab-Level Failure Injection

Run simulations/injections **only on authorized lab functions**:

- **Timeout:** sleep in handler longer than lab timeout; log the error and prove client timeout differs from function timeout.
- **Memory pressure:** feed progressively larger inputs, stopping before impacting shared environments; inspect memoryUsageMB.
- **Concurrency spike:** lower lab max instances and trigger 429s under controlled load; confirm alarms and backoff.
- **Cold start:** deploy a new version and measure init vs. handler separation.
- **Downstream outage:** point to a mock API returning 503 instead of RDS; verify bounded retries and DLQ.
- **Duplicate event:** submit the same job ID twice; verify no duplicate output is created.

**Never run fault injection in production or send request storms against shared infrastructure.** If no lab environment is available, model numerical tables, write the runbook, and verify formulas and configuration logic on paper.

### 14.10. Deliverables and Completion Criteria

| Deliverable | Proof required |
| --- | --- |
| **Timeout policy** | Per-hop deadlines, sync/async matched to workload |
| **Memory/CPU profiles** | Table of duration, peak RAM, CPU, cost |
| **Concurrency analysis** | Calculations for C, N, k, and scoped quotas |
| **Cold-start plan** | Warm/cold measurements, rationale for Minimum Instances on/off |
| **RDS protection** | Worst-case connection math and max instances |
| **Retry/idempotency** | Duplicate events create no duplicate outputs |
| **Observability** | RequestId, metrics, SLS, throttles, backlog |
| **Security** | Least-privilege IAM, no public secrets |
| **Budget** | Estimates for active/idle charges and related OSS/RDS/SLS |
| **Recovery** | Rollback config and failure destination/runbook |

The lab passes when the learner delivers a **comparative report across at least two configurations**, drawing evidence-based conclusions explaining the timeout–memory–concurrency–cold-start relationship rather than merely listing parameters.

## 15. Fast Decision Models

### 15.1. Decision Tree When a Function Is Slow

~~~mermaid
flowchart TD
    S["Function slow / failing"] --> Q{"429 / throttling?"}
    Q -- "Yes" --> SCALE["Check quotas, burst, k, max instances, queue"]
    Q -- "No" --> O{"OOM or disk full?"}
    O -- "Yes" --> SIZE["Increase valid RAM/disk; lower k; stream"]
    O -- "No" --> C{"Only first request slow?"}
    C -- "Yes" --> COLD["Trim package/init; consider min instances"]
    C -- "No" --> IO{"CPU saturation?"}
    IO -- "Yes" --> CPU["Increase vCPU or reduce CPU-bound work"]
    IO -- "No" --> DEP["Measure RDS/OSS/API I/O and timeouts"]
    SCALE --> TEST["Load test + compare SLO + cost"]
    SIZE --> TEST
    COLD --> TEST
    CPU --> TEST
    DEP --> TEST
~~~

### 15.2. Configuration Patterns by SLO

| Workload | Timeout guidance | RAM/CPU | Concurrency | Cold-start strategy |
| --- | --- | --- | --- | --- |
| **HTTP catalog API** | Seconds, shorter than client/proxy deadline | Per measured p95 CPU/memory | k>1 if I/O-bound custom runtime | Min Instances if p99-sensitive |
| **OSS thumbnail** | Sized to file size/algorithm, async | Enough RAM for decoded pixels | Usually low k if CPU/RAM-heavy | Min 0 for sparse traffic |
| **Scheduled report** | Minutes, with queue/checkpoints | Sized to job size | k=1 or controlled batching | Min 0, startup acceptable |
| **RDS-heavy API** | Short SQL/transaction deadlines | Moderate RAM/CPU | Constrained by DB pool | Min per traffic; max protects RDS |
| **GPU inference** | Per model and latency SLO | GPU/VRAM, model load | Benchmark batch/concurrency | Pre-provisioned GPU capacity where appropriate |
| **WebSocket session** | Per connection TTL and runtime limits | Connections/threads/FDs | Per session constraints | Min/affinity and reconnect policy |

**Do not use a 24-hour timeout as the default** for every job. It is a **technical ceiling**, not user expectations or downstream durability. Long jobs need external state, checkpoints, retries, and controlled cancellation.

## 16. Self-Check Questions

**1. How does a cold start differ from a warm invocation?**

A cold start prepares a function instance and initializes the runtime/code before handling the request; a warm invocation runs on a ready instance, avoiding most startup latency.

**2. Does FC 3.0's maximum timeout mean browsers wait 24 hours?**

No. 86,400 seconds is an FC resource limit; HTTP clients, ALB/API Gateway, and triggers have their own timeouts/limits.

**3. Why does increasing Execution Timeout not fix RDS `connection refused`?**

Connection failures stem from network/SG/DB credentials/DB unavailability; waiting longer does not resolve the cause and keeps resources tied up.

**4. When timing out after a successful OSS PUT but before the HTTP response, what can a retry cause?**

It can write the object/DB record twice. Use an idempotency key and check actual state before retrying.

**5. With a 2 GB memory limit, is setting Java heap `-Xmx2g` safe?**

No. The JVM uses Metaspace, thread stacks, direct buffers, native libraries, and OS overhead; leave RAM headroom.

**6. Can a 10 MB JPEG require much more than 10 MB of RAM during resizing?**

Yes. Uncompressed pixel data can take hundreds of MB, plus output and intermediate buffers.

**7. When is increasing instance concurrency beneficial?**

When workloads are I/O-bound (spending most time waiting) and the runtime supports multiple concurrent requests while CPU/RAM/pools still have headroom.

**8. Does Instance concurrency = 200 mean a function always runs 200 requests fast in parallel?**

No. It is a config ceiling for supported runtimes; actual throughput depends on CPU/RAM, threads, and downstream services.

**9. Why does concurrent invocations ≈ request rate × average duration?**

That is Little's Law in steady state. Always use **average duration**, never arbitrarily substituting p95.

**10. If a function has k=10 and max instances=20, what is its theoretical capacity?**

Up to roughly **200 in-flight requests** once all instances are ready and the workload utilizes k; excluding bursts, other quotas, and resource bottlenecks.

**11. Is default max instances 100 or 300?**

Different 2026 docs cite different defaults; take the **live quota in Quota Center** for your account/Region and inspect per-function limits. Never hardcode defaults.

**12. Why can a function return 429 even after increasing timeout?**

429 relates to quotas/scale-out/concurrency saturation, not needing extra execution seconds.

**13. Why does Minimum Instances = 1 not eliminate cold starts for all requests?**

When traffic exceeds one instance's capacity, the scheduler must spin up new instances or throttle; MinInstances only maintains a warm baseline.

**14. Is a function with Minimum Instances > 0 free when there are no requests?**

No. Idle/hibernation incurs retention charges, especially for memory; check current billing docs.

**15. Why is cron-pinging a function every minute not a guaranteed cold-start solution?**

The scheduler can still reclaim/reconstruct instances and does not guarantee later requests land on that instance; pings also generate charges.

**16. Does FC's synchronous invocation auto-retry?**

No, not under FC's synchronous mechanism. Clients or upstream layers may retry, so handlers still must be idempotent.

**17. What risks do async retries introduce?**

They can cause duplicate processing, grow backlogs, and add load to RDS/OSS; use DLQs, backoff, and deduplication.

**18. Why avoid storing an in-progress order in a global variable?**

Instances can be reclaimed, and when concurrency > 1, global mutable state can be overwritten or read by other requests.

**19. Why is `X-Fc-Log-Result` unsupported when k > 1?**

Because logs from multiple requests sharing one instance cannot be cleanly isolated in a tail response header; use SLS and requestId.

**20. When should you use SAE/ECS/ACK instead of FC?**

For long-running, steady-traffic workloads, Kubernetes/OS needs, or when keeping many FC warm instances is less cost-effective; evaluate workload and total cost.

## 17. Glossary

| Term | Meaning |
| --- | --- |
| **Function Compute (FC)** | Serverless platform running functions on events/requests |
| **Invocation** | One execution trigger of a function |
| **Handler** | Entrypoint processing an invocation |
| **Custom Runtime** | User-supplied HTTP server runtime packaged as ZIP/JAR |
| **Custom Container** | Function packaged as a container image |
| **Cold start** | Preparing an instance/runtime before handling an invocation |
| **Warm invocation** | Request handled by an already-ready instance |
| **Initializer / PreStop** | Lifecycle hooks before first request and before shutdown under supported conditions |
| **Execution Timeout** | Max duration an invocation can run inside FC |
| **Deadline** | Time by which app/client expects completion |
| **OOM** | Out Of Memory, exceeding memory limit |
| **vCPU / CPU quota** | Compute resource allocation and CPU quota of an instance |
| **Temporary disk** | Non-persistent scratch storage capacity |
| **Request concurrency** | Total requests executing simultaneously |
| **Instance concurrency (k)** | Max concurrent requests handled by one instance |
| **Instance count (N)** | Number of active instances provisioned by FC |
| **Burst / growth rate** | Immediate instance creation burst and per-minute growth capacity |
| **Function max instances** | Scale-out cap for a specific function |
| **Account/Region quota** | Overall account limit within a Region |
| **Minimum Instances** | Minimum elastic instances kept pre-warmed |
| **Shallow Hibernation** | State retaining partial resources when an instance is idle |
| **Provisioned GPU capacity** | Pre-allocated GPU resource pool for stable latency/capacity |
| **Little's Law** | Steady-state approximation C = arrival rate × average duration |
| **SLO / p95 / p99** | Service level objectives and latency percentiles |
| **Backpressure** | Shedding/limiting incoming load when downstream saturates |
| **Throttling / HTTP 429** | FC rejecting/limiting further invocations due to quotas |
| **Retry / DLQ** | Re-attempting on failure / destination for failed events |
| **Idempotency** | Reprocessing the same request produces no duplicate side effects |
| **SLS** | Alibaba Cloud Simple Log Service |
| **CloudMonitor** | Alibaba Cloud metrics and alerting service |
| **RAM role / STS** | Temporary-credential identity for accessing cloud services |
| **FC 3.0 / FC 2.0** | Generations of Function Compute APIs/consoles and management models |

## Official References

The documents below are from the **Alibaba Cloud Documentation Center**, prioritizing **2026** updates. Console UI, limits, and billing vary by Region, function type, runtime, and account; for **instance quotas**, always check your live **Quota Center** rather than relying on static examples.

1. [Function Compute – User Guide (FC 3.0 / FC 2.0)](https://www.alibabacloud.com/help/en/functioncompute/user-guide-new).
2. [Function Compute – CPU and GPU instance types and specifications](https://www.alibabacloud.com/help/en/functioncompute/instance-types-and-specifications).
3. [Function Compute – Quotas and limits](https://www.alibabacloud.com/help/en/functioncompute/limits-of-usage).
4. [Function Compute – Configure instance concurrency](https://www.alibabacloud.com/help/en/functioncompute/configure-the-concurrency-of-a-single-instance).
5. [Function Compute – Instance scaling limits and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules).
6. [Function Compute – Configure function-level quotas](https://www.alibabacloud.com/help/en/functioncompute/overview-of-configuring-the-maximum-number-of-on-demand-instances).
7. [Function Compute – Strategies for optimizing cold start](https://www.alibabacloud.com/help/en/functioncompute/best-practice-for-reducing-cold-start-latencies).
8. [Function Compute – Minimum Instances and elastic policies](https://www.alibabacloud.com/help/en/functioncompute/configure-launch-snapshot-and-auto-scaling-rules).
9. [Function Compute – Billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc).
10. [Function Compute – Function creation and timeout configuration](https://www.alibabacloud.com/help/en/functioncompute/creating-an-event-function).
11. [Function Compute – Why functions time out](https://www.alibabacloud.com/help/en/functioncompute/what-can-i-do-if-my-function-exceeds-the-timeout-period-1).
12. [Function Compute – Troubleshoot function timeout](https://www.alibabacloud.com/help/en/functioncompute/function-time-out-after).
13. [Function Compute – Synchronous invocations and concurrency](https://www.alibabacloud.com/help/en/functioncompute/synchronous-invocations).
14. [Function Compute – Asynchronous invocation and retry policies](https://www.alibabacloud.com/help/en/functioncompute/fc-asynchronous-invocation).
15. [Function Compute – Retry mechanism](https://www.alibabacloud.com/help/en/functioncompute/error-handling-1-2).
16. [Function Compute – HTTP trigger overview](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview).
17. [Function Compute – Advanced custom event trigger features](https://www.alibabacloud.com/help/en/functioncompute/advanced-features-of-triggers).
18. [Function Compute – Instance-level metrics](https://www.alibabacloud.com/help/en/functioncompute/instance-level-metrics).
19. [Function Compute – Lifecycle hooks for custom runtimes](https://www.alibabacloud.com/help/en/functioncompute/lifecycle-hooks-for-function-instances-in-a-custom-runtime).
20. [Function Compute – Java runtime documentation](https://www.alibabacloud.com/help/en/functioncompute/java/).
21. [Function Compute – Instance isolation and runtime reuse](https://www.alibabacloud.com/help/en/functioncompute/overview-of-instance-isolation).
22. [Function Compute – Shared security responsibilities](https://www.alibabacloud.com/help/en/functioncompute/shared-responsibilities-1).

**Remember:** The four knobs **timeout – memory/CPU – instance concurrency – cold start** interact. Long timeouts do not fix bottlenecks; huge RAM does not fix slow networks/RDS; high concurrency does not equal high throughput; Minimum Instances cut cold starts while increasing idle costs. Choose the **right runtime**, measure **cold/warm + p95/p99 + resource use**, protect downstreams with **quotas/idempotency/backpressure**, and tune using **real SLOs and billing**.
