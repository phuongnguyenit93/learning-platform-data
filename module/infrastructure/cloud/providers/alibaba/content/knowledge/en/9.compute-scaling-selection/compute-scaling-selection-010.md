# Evaluating GPU and Specialized Compute for Batch Processing on Alibaba Cloud

## 1. Context and objectives

An e-commerce platform may need to process 500,000 product images nightly, generate multi-size thumbnails, run AI object detection, sanitize logs, or train recommendation models. Unlike real-time user-facing APIs, these tasks typically have **bounded inputs, terminate upon completion, carry deadlines**, and can be split into independent work units.

This lesson, **"Evaluating GPU and Specialized Compute for Batch Processing"**, belongs to the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It bridges VPC/ECS/OSS/RDS with containers, serverless, event processing, monitoring, and cost control. The focus is not "GPUs are always faster than CPUs," but **choosing the right hardware, operating model, and job architecture to finish workloads on time at a sensible cost**.

After this lesson, learners can:

1. Distinguish batch processing, online serving, streaming, and distributed HPC workloads.
2. Identify workloads needing compute-optimized CPUs, memory-optimized instances, GPUs, bare metal, or HPC clusters.
3. Compare ECS GPU, GPU containers on ACK/ECI, PAI-DLC, Elastic High Performance Computing (E-HPC), and ECS Auto Scaling.
4. Evaluate **GPU compute, VRAM, CPU/RAM, storage I/O, networking, dependencies, quotas, and regions** before selecting instances.
5. Design a batch pipeline using OSS and a queue/orchestrator with checkpoints, retries, and safe replayability.
6. Build benchmarks with identical data and SLAs; compute **cost per verified output** instead of looking solely at hourly rates.
7. Propose Spot/Pay-as-you-go plans, capacity fallbacks, operational monitoring, and resource cleanup.

**Scope:** hardware and job orchestration. This lesson does not aim to turn a simple Java/Spring Boot workload into a machine learning problem; GPUs are only an option when computational traits truly warrant them.

## 2. Understanding "batch processing" properly

Batch processing runs a bounded set of tasks at a scheduled or triggered time without requiring instant per-HTTP-request responses. Examples:

- Converting 100,000 JPEG images to WebP overnight.
- Running inference on images/videos with a trained model and writing metadata to OSS/RDS.
- Aggregating logs from OSS into end-of-day reports.
- Training ML models over several hours with periodic checkpoints.
- Rendering 3D frames, solving scientific equations, or running Monte Carlo simulations.
- Running ETL, compression/decompression, or encryption across millions of files.

| Load type | Characteristics | Suitable compute design |
|---|---|---|
| Online API | Per-request latency, runs continuously | ECS/ACK/Function Compute with autoscaling and health checks |
| Independent batch | Many files/records, finishes before deadline | Elastic CPU/GPU workers, ECS/ECI/ACK Jobs |
| Dependent batch | Stage A -> B -> C, per-step retries | Workflow/DAG + scheduler + persisted state |
| AI training | Models, large datasets, GPU/VRAM, checkpoints | ECS GPU, PAI-DLC, E-HPC if HPC requirements apply |
| Tightly coupled HPC | High-speed inter-process/MPI communication | E-HPC, SCC/bare metal, specialized network and storage |
| Continuous streaming | Continuous events, time windows | Stream/event services and steady consumers; split batches only where fitting |

**Traits favoring GPUs:** large vector/matrix math, ample parallelizable data, efficient GPU kernels, and batches large enough to amortize startup and CPU-to-GPU copy overhead.

**Traits disfavoring GPUs:** small job counts, heavy I/O relative to compute, branch-heavy/sequential logic, fetching millions of tiny files over the network, tiny models, or code/libraries lacking GPU acceleration.

### 2.1. Metrics needed before selecting machines

| Metric | Example | Role |
|---|---|---|
| Input volume | 500,000 images/day, 2 TiB data | Sizing throughput and storage |
| Deadline | Finish within 4 hours | Calculating minimum workers |
| Parallelism unit | 1 image/job, 500 images/shard | Choosing queues and job granularity |
| Compute profile | JPEG decode, resize, inference | Measuring CPU/GPU vs. I/O share |
| Peak memory / VRAM | 12 GiB host RAM, 8 GiB VRAM | Selecting instance types |
| Percentile runtime | p50 300 ms, p95 1.5 s/file | Conservative capacity sizing |
| Data locality | OSS Singapore, ECS Singapore | Reducing latency, egress, and bottlenecks |
| Recovery budget | Tolerates re-running 2% of jobs | Guiding Spot, checkpoints/retries |
| Success definition | Accurate outputs, zero missing/duplicates | Designing idempotency and data verification |
| Cost budget | Spend per 100,000 files | Comparing options by outcome |

Never calculate node counts solely from **total data size / theoretical bandwidth**. Real throughput depends on data loading, warm-up, batch sizes, code efficiency, bad files, and retries.

## 3. Compute families to compare

Alibaba Cloud offers many options; family names, GPU generations, and availability change by **region, zone, quota, and time**. Consult *Instance families* and *ECS instance type selection* pages before deciding.

| Group | Examples | Strengths | Limits to evaluate |
|---|---|---|---|
| General-purpose ECS | **g** family or suitable universal **u** | Balanced CPU/RAM | No CUDA GPUs |
| Compute-optimized ECS | **c** family / high-frequency **hfc** | High CPU throughput, multi-threaded tasks | Cannot replace GPUs for large tensor compute |
| Memory-optimized ECS | **r** family | Large datasets, caches, in-memory processing | High RAM, though CPU/I/O can still bottleneck |
| Local storage/big data | Supported **i** / **d** families | Fast local I/O, data-intensive | Local disks differ in lifecycle/risk from ESSD; limited type changes |
| GPU compute ECS | **gn**, e.g., gn7i, gn7e, gn8is, gn9gc | ML training/inference, CUDA, rendering/GPGPU | VRAM, GPU-hour cost, quotas, drivers, CPU/GPU ratio |
| vGPU/shared GPU | Supported **vgn/sgn** | Splits GPUs for light/graphics workloads | Isolation, throughput, and GPU access differ from full GPUs |
| GPU bare metal / SCC | Suitable **ebmgn**, **scc** | Massive workloads, high-speed interconnects/HPC | Cost, topology, and operational overhead |
| ECI GPU | Elastic Container Instance specifying GPU instance type | Short-lived container batches, low node management | Supported instance types/drivers vary by region |
| PAI-DLC | Managed GPU AI training jobs | Training workflows, distributed frameworks | Built for AI; not a default fit for arbitrary ETL |
| E-HPC | Slurm/OpenPBS cluster schedulers, E-HPC Instant | HPC/batch queues, job scheduling, shared compute | Cluster, queue, filesystem, and data design |
| ACK GPU nodes | Kubernetes Jobs on GPU nodes | Leverages container ecosystem and job scheduling | ACK operations, device plugins, quotas, node lifecycles |

### 3.1. Distinguishing GPU families to avoid false expectations

In GPU ECS docs, **gn7i** carries **NVIDIA A10 (24 GiB VRAM/card)** and **gn8is** carries **NVIDIA L20 (48 GiB/card)** in supported regions, while other families offer different GPU memory and compute specs. Never infer capabilities from the **gn** prefix alone; inspect the exact instance type to verify:

- Physical **GPU count**, GPU model, and VRAM **per card** (you cannot blindly sum VRAM if a model lacks sharding).
- Supported precisions (FP32/FP16/BF16/FP8), Tensor Cores, and CUDA/framework versions.
- vCPUs, host RAM, network bandwidth/PPS, disk IOPS, and ENI limits.
- GPU/node interconnects like NVLink or RDMA/eRDMA if the workload truly requires them.
- Supported drivers, OS images, stock availability, and billing/instance-modification restrictions.

**Critical example:** a model needing 32 GiB VRAM in a single process will not automatically run across **two 24-GiB GPUs**. Verify model/tensor parallelism, partitioning, quantization, or pick a GPU with sufficient single-card VRAM.

Newer GPU generations do not automatically yield lower **cost per job**: decode speed, batch size, CPU<->GPU transfers, and hourly rates all drive the outcome.

### 3.2. Batch Compute service lifecycle update

The **legacy Alibaba Cloud Batch Compute (BatchCompute) service retired on 2026-05-15** per official announcement. Alibaba Cloud recommends migrating to **E-HPC Instant Computing**. Therefore, **do not base new designs on legacy BatchCompute**; when reading older tutorials mentioning it, map features onto currently supported E-HPC/PAI/ACK/ECI services.

## 4. Choosing CPU vs. GPU by algorithmic traits

Having many files does not make GPUs the right choice. Examine what fraction of runtime can actually be accelerated and the cost of moving data.

### 4.1. End-to-end timing model

For one data shard:

\[
T_{\text{job}} = T_{\text{queue}} + T_{\text{provision}} + T_{\text{stage}} + T_{\text{preprocess}} + T_{\text{compute}} + T_{\text{write}} + T_{\text{verify}}
\]

Where:

- **Queue/provision:** waiting for instances/GPUs, starting containers, pulling images/drivers.
- **Stage/preprocess:** reading OSS, decoding images, tokenizing, normalizing data.
- **Compute:** CPU or GPU executing the core algorithm.
- **Write/verify:** writing durable outputs, checking completeness, metadata, and checksums.

GPUs accelerate only the steps offloaded to the GPU. If **80% of runtime is spent reading OSS and decoding on CPU**, making GPU compute 10x faster still yields modest overall speedup.

Following **Amdahl's Law**:

\[
S_{\text{max}} = \frac{1}{(1-p)+p/s}
\]

Where \(p\) is the parallelizable/offloadable fraction and \(s\) is its speedup. If 60% of work runs 8x faster on GPU, **ideal total speedup** is only \(1/(0.4+0.6/8) \approx 2.1\times\), **before subtracting data copy and startup time**. Never buy expensive GPUs based solely on isolated kernel microbenchmarks.

### 4.2. Workload selection table

| Scenario | Expected bottleneck | What to test first? |
|---|---|---|
| Log compression/decompression, JSON parsing, basic ETL | CPU, memory, or storage I/O | Compute-optimized ECS / Spark for large datasets |
| Heavy hashing, encryption, branching | CPU or specialized accelerators | Benchmark CPU first; use GPU only if libs support it |
| Simple image resizing | JPEG decode/encode, I/O | Multi-threaded CPU; GPU only for huge batches with optimized libs |
| Bulk image/video inference | Tensor compute, VRAM | ECS GPU/ACK/ECI GPU; benchmark batch sizes |
| Model fine-tuning/training | GPU compute, VRAM, gradient sync | PAI-DLC, GPU ECS, or dedicated HPC |
| Massively vectorized Monte Carlo | Parallel compute | GPU or vectorized CPU; verify numerical precision |
| Tightly coupled MPI | Low-latency network, collective ops | E-HPC/SCC; verify interconnect topology |
| Sorting/graph datasets exceeding RAM | Memory, disk bandwidth | Memory-optimized / big-data families first |
| Rendering many independent frames | GPU/CPU render engine | GPU/CPU pools + Spot, per-frame checkpoints |
| Very brief, rare jobs | Startup overhead | ECI/Function Compute/warm ECS pool depending on runtime |

### 4.3. When is GPU the wrong choice?

- Libraries run CPU-only; GPU drivers are installed yet code never launches GPU kernels.
- Datasets sit in millions of tiny objects requiring excessive network round trips.
- Batch sizes are too small, starving GPUs while waiting for CPU data feeding.
- Models exceed VRAM, forcing constant swapping/data transfers.
- GPU instance CPU/RAM cannot keep up with preprocessing worker threads.
- Workloads require exact precision/data types unsupported by accelerators.
- High hourly GPU fees outweigh runtime speedup.
- Spot GPUs lack steady capacity, causing wait and retry times to miss deadlines.

**Decisions must rely on end-to-end benchmarks**, never peak TFLOPS or high GPU utilization numbers alone.

## 5. Choosing batch services by management level

Hardware answers "what runs the job"; the **orchestration platform** answers "what provisions machines, splits jobs, retries, monitors, reclaims, and recovers from node loss."

| Solution | Choose when | What the team manages |
|---|---|---|
| **ECS + scripts + queue** | Small workloads, high environment control, initial PoC | Images, packages, OS, GPU drivers, startup, shutdown, retries, instance lifecycles |
| **ECS Auto Scaling + queue** | Many homogeneous workers, fluctuating demand | Queue-driven scaling signals, bootstrap, termination, Spot fallback |
| **ACK Kubernetes Job + GPU node pool** | Team already runs K8s, containerized jobs, needs quotas/namespaces/scheduling | Cluster, GPU drivers/device plugins, node pools, Pod scheduling, cleanup |
| **Elastic Container Instance (ECI) GPU** | Short container jobs without maintaining worker nodes | Selecting GPU instance types, images, resources, startup latency, quotas |
| **PAI Distributed Training (DLC)** | PyTorch/TensorFlow single-/multi-node ML training | Datasets, images, models, training configs, checkpoints, convergence checks |
| **E-HPC / E-HPC Instant** | Scientific simulations, MPI/Slurm/OpenPBS, multi-resource batch queues | Cluster accounts, job scripts, storage, MPI/networking, data distribution |
| **Function Compute** | Light/short event-driven jobs not needing specialized GPUs | Function timeouts, memory, concurrency, and runtime limits |
| **SCC/bare metal/specialized ECS** | Huge HPC needing strict topology and peak performance | Hardware fit, scheduling, quotas, and cost |

**No single product optimizes every batch.** Using PAI-DLC to compress plain JSON logs forces unnecessary AI-training orchestration overhead; deploying Kubernetes for a quarterly Python script adds more ops burden than value.

### 5.1. Traditional ECS or Auto Scaling

For many independent tasks, each ECS worker pulls a message from a queue, downloads OSS input, processes, and writes output. **Auto Scaling (ESS)** adds or removes instances when policies/metrics trigger; it scales **ECS/ECI instance counts**, not the vCPU/RAM of a running instance. For batches, base alarms/signals on backlog and job duration instead of CPU utilization alone.

Pros: full control over OS, C/C++ libraries, drivers, and local caches. Cons: you must build worker lifecycles, logging, draining, job tracking, and failure/Spot-reclaim handling.

**Auto Provisioning** helps launch a batch of ECS across multiple types/zones/billing methods in one call for better fill rates, yet **it is neither a job queue nor a workflow scheduler**. You still need a queue for state and retries.

### 5.2. Kubernetes Jobs on ACK

Use when apps are containerized and the team operates ACK. Kubernetes Jobs handle run-to-completion, parallelism/completions, retries, and active deadlines. For GPUs, nodes need drivers, device plugins/scheduling support, and explicit GPU resource requests.

Illustrative **Kubernetes Job** assuming the image and GPU node pool are ready:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: render-shard-042
  namespace: batch
  labels:
    application: image-pipeline
    environment: staging
spec:
  backoffLimit: 2
  ttlSecondsAfterFinished: 86400
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: renderer
          image: registry.example.com/batch/renderer:1.2.0
          imagePullPolicy: IfNotPresent
          args: ["--input-manifest", "oss://example-input/manifests/042.json",
                 "--output-prefix", "oss://example-output/rendered/042/"]
          resources:
            requests:
              cpu: "4"
              memory: "16Gi"
            limits:
              cpu: "4"
              memory: "16Gi"
              nvidia.com/gpu: "1"
~~~

**Important:** image, OSS endpoints, and arguments are illustrative, not turnkey production config. Real setups need Pod RAM roles/authorization, networking, temporary credentials, GPU device plugins, namespace quotas, and output verification. With **ECI GPU Pods**, GPU model/driver support depends on region and type—never assume one generic spec works everywhere.

Kubernetes **Job succeeded** only indicates the container exited cleanly per controller rules; **it does not prove outputs are valid or complete**. Workers must verify counts, checksums, and schemas before marking completion.

### 5.3. PAI-DLC for AI training

**Platform for AI (PAI) – Deep Learning Containers (DLC)** runs single-node/distributed training jobs on matching compute with PyTorch, TensorFlow, job/log management, and configurable fault tolerance/checkpointing. Teams focus on training code and compute rather than provisioning every node manually.

Typical workflow:

1. Prepare versioned datasets in OSS or supported storage.
2. Select PAI workspace, network, image/framework, GPU spec, and worker count.
3. Define training entrypoint, checkpoint path, logs, and metrics.
4. Submit job; monitor status, GPU utilization, loss/accuracy, and distributed training stats.
5. Persist model artifacts, configs, and metadata to durable storage.
6. Stop or release compute/quotas promptly to halt charges.

**Do not confuse distributed training with independent parallel replicas:** distributed training requires gradient/parameter synchronization, interconnect bandwidth, and data sharding. Scaling from 1 to 8 GPUs rarely yields an 8x speedup; synchronization and batch scaling limit gains.

### 5.4. E-HPC for specialized batch/HPC

**Elastic High Performance Computing (E-HPC)** organizes compute nodes, shared storage, and schedulers like **Slurm or OpenPBS** (per version/features). Jobs declare resource requests, queues, states, and distribution rules. E-HPC Instant Computing is Alibaba Cloud's recommended successor following BatchCompute retirement.

Example **Slurm job script**, assuming an existing cluster with GPU nodes and GPU scheduler support:

~~~bash
#!/bin/bash
#SBATCH --job-name=batch-inference
#SBATCH --partition=gpu
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gpus=1
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x-%j.out

set -euo pipefail
module load cuda   # Use only if the cluster defines this module
python /shared/jobs/infer.py \
  --manifest /shared/manifests/shard-042.json \
  --output /shared/results/shard-042/
~~~

Slurm submission commands (on a scheduler-equipped cluster):

~~~bash
sbatch jobscript.slurm
squeue -u "$USER"
sacct -j <JOB_ID> --format=JobID,State,Elapsed,ExitCode
~~~

Adjust **partition**, module commands, shared filesystem paths, and GPU syntax to your cluster. OpenPBS clusters use different script directives and submission commands than Slurm. This script **cannot** run on a bare ECS instance without E-HPC.

## 6. Batch pipeline using OSS, queues, and elastic compute

A common architecture uses OSS for durable data, **Simple Message Queue (SMQ, formerly MNS)** or an equivalent queue for task distribution, elastic workers for processing, and OSS for outputs, with RDS/Tablestore tracking job metadata.

~~~mermaid
flowchart LR
    SRC["OSS input\nimages, videos, datasets"] --> INGEST["Manifest / Job submitter"]
    INGEST --> Q["SMQ / queue\nTask IDs, never stuff huge files in messages"]
    Q --> SCALE["Scheduler + scaling policy"]
    SCALE --> CPU["CPU worker pool"]
    SCALE --> GPU["GPU worker pool"]
    CPU --> OSS["OSS output\nversioned & idempotent"]
    GPU --> OSS
    CPU --> META["Job metadata store"]
    GPU --> META
    META --> OBS["SLS / CloudMonitor\nalerts, audit, cost"]
    Q -. "retry / dead-letter" .-> DLQ["DLQ + operator review"]
~~~

Core flow:

1. **Job submitter** enumerates inputs and writes an immutable manifest: job ID, input object keys/versions, checksums, algorithm version, and output prefix.
2. Create tasks/shards with deterministic IDs; enqueue **references**, not raw file payloads.
3. Scheduler routes to CPU/GPU pools per manifest tags or benchmark profiles.
4. Workers claim tasks and access OSS via temporary role credentials.
5. Workers read inputs, process, and write outputs to **staging paths or versioned object keys**.
6. Verify outputs (count/checksum/schema) and commit **Succeeded** idempotently.
7. Retry transient failures with caps; route unrecoverable data/logic errors to DLQ for triage.
8. Scale down as the queue drains; reclaim compute gracefully without deleting half-written outputs.

### 6.1. Why manifests and idempotency matter

Message queues normally provide **at-least-once delivery**: a task can arrive again if a worker crashes or times out before ACK. Simply "pull message and write output" risks duplicates.

Example:

~~~json
{
  "jobId": "product-images-2026-11-29",
  "shardId": "042",
  "algorithmVersion": "resize-webp-v3",
  "inputs": [
    {"bucket": "shop-assets-input", "key": "raw/sku-1001.jpg", "version": "v1"},
    {"bucket": "shop-assets-input", "key": "raw/sku-1002.jpg", "version": "v3"}
  ],
  "outputPrefix": "processed/resize-webp-v3/shard-042/",
  "attempt": 1
}
~~~

This is an illustrative internal payload, **not a mandatory SMQ schema**. Match the `version` field to real bucket object versioning if enabled, or use checksums/manifest versions.

Principles:

- **jobId + shardId + algorithmVersion** uniquely identifies one logical unit of work.
- Derive deterministic output keys supporting conditional PUTs or commit markers; avoid piling up duplicate copies across retries.
- ACK only after output verification and commit.
- If a worker crashes after writing output but before ACK, retries must detect the committed result instead of re-incurring uncontrolled writes/charges.
- Enforce **Pending -> Running (lease) -> Succeeded/Failed** using compare-and-set/transactions where supported.
- For multi-stage batches, record dependencies cleanly so downstream stages never read uncommitted outputs.

## 7. Data and networking can outweigh GPU speed

### 7.1. Place compute close to data

Place **compute and OSS in the same region** whenever data policies allow. Running GPUs in Region A against a dataset in Region B incurs cross-region latency and egress charges that can wipe out compute gains.

For large datasets:

- Use **internal/VPC OSS endpoints** with proper RAM permissions when co-located in the same region per service docs.
- Tune read/write concurrency, request/throughput limits, and object sizes.
- Read reasonably sized **shards** instead of issuing millions of sequential GETs on kilobyte files.
- For multi-epoch workloads, consider **staging data onto ESSD or local/parallel filesystems**, ensuring cleanup afterward.
- For multi-node training, shared filesystems/CPFS or high-throughput data stores often beat having every rank re-download the same OSS object.
- Persist critical outputs to **OSS or durable storage**, never solely onto ephemeral disks exposed to Spot reclamation.

### 7.2. Avoiding CPU starvation on GPU instances

Image pipelines run read -> JPEG decode -> resize/crop -> normalize -> copy to GPU -> inference -> copy back -> encode/write OSS. With too few CPU cores, **`nvidia-smi`** may show under 20% GPU utilization even though the GPU itself is starved.

Optimize systematically:

1. Use **profiling** to break down CPU decode, disk I/O, network, GPU kernels, and copies.
2. Increase prefetching and data-loader workers within RAM/I/O limits.
3. Batch similar inputs rather than feeding 1 image per GPU kernel call.
4. Offload preprocessing steps to GPU **when supported libraries exist** and outputs match accuracy specs.
5. Evaluate pinned memory, async data transfers, and CUDA streams where hardware/frameworks support them.
6. Re-measure **end-to-end files/sec**, not just GPU utilization.

Pushing GPU utilization from 30% to 90% achieves nothing if completed files/hour, accuracy, or cost/record fails to improve.

### 7.3. Data governance and permissions

- Input buckets generally need only **GetObject/ListObjects** on allowed prefixes.
- Output buckets need **PutObject** on exact prefixes; grant DeleteObject only with explicit approval.
- Never embed AccessKeys in container images, job scripts, logs, or notebooks; use **RAM roles/STS**.
- Encrypt data, backups, and checkpoints per sensitivity; manage keys via KMS where required.
- Keep workers in private VPC/subnets with minimal Security Groups—never expose SSH/public IPs on all GPU workers.
- Tag resources with **owner, application, environment, cost-center, jobId, expires-at** for traceability and cleanup.
- For personal data, enforce retention limits on intermediates, outputs, checkpoints, and logs; never treat test datasets as indefinitely usable.

## 8. Benchmarking CPU vs. GPU before deciding

A benchmark is valid only with **identical data, identical algorithm, identical precision, and identical start/stop boundaries**. Never compare GPU kernel-only timing against CPU end-to-end download + decode + upload.

### 8.1. Benchmark workflow

1. Pick a representative sample: small/large files, normal/edge cases, p50/p95 complexity, and realistic malformed file rates.
2. Freeze code, framework, driver, CUDA/cuDNN, weights, precision, random seeds, images, and manifests.
3. Measure separately: **queue wait**, **image pull**, **model load**, **OSS reads**, **preprocessing**, **compute**, **output writes**, and **verification**.
4. Run CPU and GPU on identical inputs; validate outputs via checksums/schemas and AI accuracy metrics.
5. Measure cold vs. warm caches; repeat across runs to see variance over time and regions/zones.
6. On GPU, sweep batch sizes, data-loader workers, concurrency, and precisions.
7. Measure failure rates, retries, output accuracy, and storage/log/network fees.
8. Compare **makespan**, **throughput**, and **cost per 1,000 verified outputs**.
9. Approve for production only after proving deadline compliance with buffer for retries/stockouts.

| Metric | Meaning |
|---|---|
| Throughput | Valid objects/tokens/frames per second |
| Makespan | Time from job submission until all outputs commit |
| GPU utilization/VRAM | Whether GPUs stay fed and memory fits |
| CPU usage/host memory | Whether decode, data loading, or preprocessing bottlenecks |
| Disk/network/OSS throughput | Tracks data staging and persistence speed |
| Retry/failure | Rerun counts or bad outputs |
| Data quality | Checksums, schemas, inference accuracy, reproducibility |
| Cost per successful item | Economic comparison metric |
| Time-to-ready | Wait for capacity, instance launch, image pull, and model load |

### 8.2. Safe inspection tools

On GPU machines with valid NVIDIA drivers, inspect state with **read-only** commands:

~~~bash
nvidia-smi

# GPU utilization and VRAM (sampled every 5 seconds).
nvidia-smi --query-gpu=index,name,utilization.gpu,memory.used,memory.total,power.draw \
  --format=csv -l 5

nproc
free -h
df -h
uptime
~~~

If sysstat is installed, use `iostat`/`sar`; for training, use PyTorch/TensorFlow profilers or exporters such as DCGM. **`nvidia-smi` shows the driver's maximum supported CUDA version**, not necessarily the image's CUDA Toolkit/libraries. On compatibility errors, check **`torch.version.cuda`**, frameworks, drivers, and GPU architectures.

90% GPU utilization does not guarantee high throughput or cost efficiency, and high VRAM usage may just be framework caching. Always pair utilization metrics with **verified items completed**.

### 8.3. Choosing batch size and VRAM

GPU memory holds the model, tensors, activations, buffers, and runtime overhead; training adds gradients/optimizer states, and LLM inference adds KV cache. Never size VRAM from disk model file size alone.

- Small batch: kernel launch/copy overhead dominates; GPU stays underutilized.
- Increasing batch: throughput rises until saturation, while VRAM and per-batch latency grow.
- Oversized batch: CUDA out-of-memory errors, failed transfers, or kernel crashes.
- Mixed precision/quantization: cuts VRAM usage, subject to accuracy checks and GPU/framework support.

**Rule:** sweep multiple batch sizes, recording peak VRAM, throughput, errors, and correctness—never default blindly to the largest batch that barely fits.

## 9. Evaluating cost per outcome, not hourly rate

Total pipeline cost includes:

\[
C_{\mathrm{total}}=C_{\mathrm{compute}}+C_{\mathrm{storage}}+C_{\mathrm{network}}+C_{\mathrm{requests}}+C_{\mathrm{orchestration}}+C_{\mathrm{observability}}+C_{\mathrm{retry}}
\]

\[
C_{\mathrm{per\ success}}=\frac{C_{\mathrm{total}}}{N_{\mathrm{verified\ outputs}}}
\]

Account for **provisioning, queueing, image/model downloads, and retries** per product billing rules. Likewise, cheap compute waiting hours for scarce GPU stock can miss deadlines.

### 9.1. Hypothetical numerical example

Suppose **50,000 images** with a 3-hour deadline. Rates and speeds below are **purely hypothetical for exercise math**, not Alibaba Cloud pricing. Assume independent workers, fast storage, and identical output quality.

| Scenario | Time per image/worker | Workers | Rate/worker-hour | Startup overhead | Estimated makespan | Estimated compute cost |
|---|---|---:|---:|---:|---:|---:|
| 8 CPU workers | 2.4 seconds | 8 | 0.60 USD | 0 | 4.17 hours | 20.00 USD |
| 12 CPU workers | 2.4 seconds | 12 | 0.60 USD | 0 | 2.78 hours | 20.00 USD |
| 2 GPU workers | 0.4 seconds | 2 | 3.60 USD | 10 minutes | 2.95 hours | 21.20 USD |

Per-image GPU speed is **6x faster** than CPU, yet 2 GPU workers cost **more than 12 CPU workers** in this hypothetical model. 8 CPU workers look cheaper per machine count yet **miss the deadline**; both 12 CPU and 2 GPU meet it. If quotas block launching 12 CPU workers, GPUs may make sense; conversely, adding model download time and OSS fees could shift the winner further.

These numbers omit uneven task skew, failures, and retries. **Never treat example tables as real benchmarks or unit prices.** Pull live regional pricing for target instance types at decision time.

### 9.2. Decision ranking order

1. Eliminate options failing **security, correctness, licenses/drivers, or deadlines**.
2. Compare **cost per verified output** among remaining candidates.
3. Add headroom for data growth, retries, and stockouts.
4. Verify **region/zone, quotas, billing methods, bandwidth, and data transfer fees**.
5. Factor in ops effort: managing an entire cluster for one brief job rarely beats managed services.
6. Record benchmarks, assumptions, and versions; re-evaluate when code, models, GPUs, or prices change.

## 10. Spot GPUs, capacity availability, and fault-tolerant design

**Spot ECS** uses spare compute capacity with fluctuating prices and reclamation risk if market prices exceed bids or stock runs out. Per current ECS docs, interruption notices typically arrive **shortly beforehand—often around five minutes** before release. Never rely solely on notices to guarantee checkpoints.

| Criterion | Spot | Pay-as-you-go |
|---|---|---|
| Price | Significant potential savings, fluctuating | Standard rate per billing mode at runtime |
| Capacity | Can run out of stock or be reclaimed | Still subject to quotas/availability |
| Deadlines | Requires buffers and fallback | Better suited for guaranteed baseline |
| Data | Outputs/checkpoints must live off-node | Still requires backups and recovery |
| Workloads | Independent shards, rendering, inference, checkpointed training | Stateful batches, tight deadlines, hard-to-retry jobs |
| Operations | Handles notices, retries, fallback scaling | Fewer preemptions, normal hardware faults still happen |

**Hybrid strategy:** keep a Pay-as-you-go core covering mandatory work, burst onto Spot when available, and trigger Pay-as-you-go fallback or pre-approved quotas if Spot dries up.

### 10.1. Checkpoints and idempotency

On a 4-hour job saving only at the end, a Spot reclaim at hour 3 wastes nearly all paid compute. Design:

1. Split large jobs into small retryable shards (by image count, frames, epochs, or steps).
2. Write each shard's **durable output to OSS** and commit status only once verified.
3. For training, save **model, optimizer, and scheduler states** to durable storage periodically.
4. On reclaim notice, **drain**: stop claiming new tasks and flush checkpoints within remaining time.
5. Retry only uncommitted shards; deterministic shard IDs + algorithm versions prevent duplicate outputs.
6. Enforce retry budgets and DLQs; never retry schema errors forever.
7. When a new worker boots, resume from manifest/checkpoint; never expect old local disks to survive.

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running: Worker claims task
    Running --> Succeeded: Verify output & commit
    Running --> Retrying: Crash / timeout / reclaim
    Retrying --> Queued: Retries remain
    Retrying --> Failed: Retry budget exhausted
    Running --> Failed: Unrecoverable error
    Succeeded --> [*]
    Failed --> [*]
~~~

ECS Spot offers **Release** mode and, where supported, **Stop in Economical Mode**; the latter keeps disks/snapshots/EIPs yet cannot guarantee restart if stock runs out or market prices exceed bids. Never leave critical data solely on ephemeral disks/releasable instances.

### 10.2. Capacity fallback

- Verify **per-zone/region availability, instance types, and GPU quotas** before launch.
- Qualify multiple equivalent types matching actual **VRAM, precision, driver, and network** needs.
- Span multiple zones in the same region if workflow and data locality permit.
- Keep CPU-only preprocessing on CPU pools instead of blocking on scarce GPUs.
- Include **time-to-ready** (provisioning, image pulls, model loads).
- As deadlines near, trigger reserved/Pay-as-you-go capacity per policy rather than hoping Spot stock returns.
- Never assume substitute GPU types deliver identical throughput; benchmark every alternative.

## 11. Sizing workers and backlog-driven scaling

For batches, **CPU or GPU utilization alone cannot predict deadline compliance**. You need remaining task count, per-task duration, and time remaining.

Simple estimate when each worker handles up to \(k\) concurrent tasks:

\[
N_{\mathrm{workers}} \approx
\left\lceil
\frac{B \times t_{\mathrm{task}}}
{k \times (D - T_{\mathrm{startup}} - T_{\mathrm{reserve}})}
\right\rceil
\]

Where:

- \(B\): remaining backlog tasks.
- \(t_{\mathrm{task}}\): benchmarked processing time per task on the target worker type.
- \(k\): effective concurrency per worker (capped by CPU/GPU/VRAM limits).
- \(D\): time left until deadline.
- \(T_{\mathrm{startup}}\): provisioning, image pull, model load.
- \(T_{\mathrm{reserve}}\): buffer for failures, skew, and retries.

This is a **rough estimate** ignoring contention, tail task durations, and quota caps. For heavy-tailed tasks, use p95/p99 distributions and queue simulations to avoid under-sizing.

### 11.1. Scaling control metrics

| Metric | Role |
|---|---|
| Visible queue depth | Unclaimed waiting tasks |
| In-flight/leased tasks | Claimed tasks not yet committed |
| Arrival rate | New tasks entering per second |
| Completion rate | Valid outputs committed per second |
| Oldest message age | Wait time of oldest task; detects stalling backlogs |
| Provision time | Time from worker request to ready state |
| Effective concurrency | Actual parallel tasks per worker |
| Spot interruption rate | Worker loss rate per operational window |
| Deadline forecast | Projected finish time at current throughput |

**Scale out** when backlog grows and forecasts breach deadlines, capped by budget and quotas. **Scale in** as queues drain using a **drain lifecycle**: workers stop claiming tasks, commit active ones, and release or expire leases safely. Killing workers purely on low CPU risks dropping batches mid-flush.

### 11.2. Splitting CPU preprocessing from GPU inference

Split pools often beat running the whole pipeline on GPU instances:

~~~mermaid
flowchart LR
    IN["OSS raw objects"] --> Q1["Queue: decode/preprocess"]
    Q1 --> CPU["CPU pool\nnormalize, resize, package"]
    CPU --> STAGE["OSS intermediate / manifests"]
    STAGE --> Q2["Queue: GPU inference"]
    Q2 --> GPU["GPU pool\nbatch inference"]
    GPU --> OUT["OSS result + verified metadata"]
    CPU -. "metrics & logs" .-> OBS["CloudMonitor / SLS"]
    GPU -. "metrics & logs" .-> OBS
~~~

Benefits: CPU pools scale independently on I/O/decode, GPU pools scale on tensor compute, and expensive GPUs never sit idle waiting on preprocessing. Trade-offs: **intermediate storage, double read/write I/O, extra stages, and added failure paths**. Split only when benchmarks prove net gains exceed overhead.

## 12. Controlled GPU batch deployment runbook

### 12.1. Preflight

| Check | Mandatory questions |
|---|---|
| Business | Job ID/owner, deadline, input volume, correctness criteria? |
| Data | OSS bucket/region, classification, checksums, retention, output keys? |
| Compute | CPU/GPU type, VRAM, driver/framework, quotas, stock availability? |
| Network | VPC/vSwitch, routes to OSS, Internet needs, SGs? |
| Security | RAM role, scoped input/output permissions, KMS, secret-free logs? |
| Scheduler | ECS/ACK/ECI/PAI/E-HPC, retries, DLQ, checkpoints, worker TTL? |
| Cost | Budget, pay-as-you-go/Spot, caps, alerts, rollback paths? |
| Observability | Job metrics, GPU metrics, task counts, dead letters, logs? |
| Cleanup | How are VMs, disks, caches, and logs cleaned up on finish/fail/timeout? |

### 12.2. Rollout workflow

1. **Register manifest:** job ID, algorithm version, input versions/checksums, output prefix, deadline, owner, and cost center.
2. **Run CPU baseline** on a small sample. If using GPUs, launch 1 GPU instance to verify drivers, CUDA framework, and correctness before scaling.
3. **Benchmark** per Section 8; log throughput, output validity, startup, staging, and cost.
4. **Approve plan:** compute type, max count, region, budget, and Spot fallback.
5. **Apply least privilege**, immutable image/container digests, and private networking.
6. **Submit one test shard** and verify files, checksums, logs, metadata, and idempotency.
7. **Scale by backlog** within approved max capacity. Monitor GPUs, OSS/RDS, queues, and deadline forecasts.
8. **Handle failures:** backoff-retry transient errors, quarantine malformed inputs, checkpoint on Spot notices.
9. **Reconcile outputs:** verify shard totals, manifests, and final outputs rather than trusting process exit codes alone.
10. **Clean up:** scale pools to 0 or release temporary resources, retain outputs/checkpoints per policy, and reconcile bills.

### 12.3. Retryable worker pseudocode

~~~text
function process(shard):
    key = (shard.jobId, shard.shardId, shard.algorithmVersion)

    if committed_output_exists(key):
        acknowledge(shard)
        return

    lease = acquire_lease(key, bounded_timeout)
    if not lease:
        retry_later(shard)
        return

    try:
        inputs = fetch_and_verify_objects(shard.manifest)
        outputs = transform(inputs, pinned_code_and_model_version)

        write_outputs_to_versioned_or_staging_keys(outputs)
        verify_outputs_count_checksum_schema()
        commit_manifest_once(key, output_locations)

        acknowledge(shard)
    catch transient_error:
        record_attempt_and_retry_with_backoff()
    catch invalid_input:
        quarantine_and_record_failure()
    finally:
        release_lease_if_owned()
~~~

This is pseudocode, not a specific product API. **Commit and ACK must guard against race conditions** if multiple workers reprocess a shard. Leases need timeouts so crashed workers never lock jobs forever.

### 12.4. Stopping jobs and cleanup

- Stop pushing new inputs to the queue; inspect in-flight tasks.
- On graceful stop, let active tasks finish or checkpoint; on emergency cancel, retain tracking so aborted tasks can replay.
- Summarize successes/failures; capture bad objects in DLQs or reports.
- Shut down GPU pools once queues empty; never leave expensive GPUs idling overnight after scripts finish.
- Release unneeded EIPs, temp disks, image caches, and temporary workers/clusters; **never delete shared OSS inputs/outputs or other projects' clusters**.
- Reconcile compute, storage, network/request, and log bills; document optimizations for future runs.

## 13. Dedicated observability for GPU/HPC batches

### 13.1. Four observability layers

1. **Business/job:** submitted, queued, running, succeeded, failed, completed records, deadline forecast.
2. **Compute:** GPU SM utilization, used/peak VRAM, CPU, host RAM, disk I/O, network, node health, GPU/ECC errors.
3. **Data:** OSS GET/PUT rates, latency, read errors, checksums, total bytes processed, data skew.
4. **Cost/governance:** billed GPU-hours, real Spot savings, idle capacity, cost center, budget, quota usage.

Combine **CloudMonitor**, **Simple Log Service (SLS)**, scheduler/PAI/ACK logs, and GPU exporters where supported. On NVIDIA GPUs, use NVIDIA DCGM exporter or Alibaba Cloud/ACK-supported tooling while minding namespaces and permissions. Never assume all GPU metrics come pre-enabled on a fresh ECS.

### 13.2. Useful alerts

| Alert | Example condition | Action |
|---|---|---|
| Deadline at risk | Projected completion passes deadline | Scale eligible pool or shed low-priority inputs |
| GPU idle but billed | Prolonged low utilization with active backlog | Inspect data loader, I/O, drivers, scheduling |
| GPU OOM | CUDA allocation failed | Shrink batch size; inspect model/VRAM and leaks |
| High queue age | Oldest message waiting too long | Inspect worker capacity and stuck leases |
| Retry storm | Continuous spike in retries | Diagnose systemic bug; halt infinite retries |
| Spot interruption burst | Multiple workers reclaimed | Activate Pay-as-you-go fallback |
| OSS bottleneck | High 429/5xx/timeouts or request latency | Apply backoff/jitter; tune shard size and concurrency |
| Cost overrun | Forecast exceeds budget | Halt scale-out; investigate idle nodes, duplicates, egress |
| Silent partial success | Job finished yet outputs missing | Reconcile manifests against committed outputs |
| Stale checkpoints | No fresh checkpoint within policy window | Inspect workers and storage before reclaim risk grows |

Calibrate thresholds to **measured baselines**. Low GPU utilization is not automatically a bug during CPU-heavy prep; conversely, 100% GPU utilization does not prove outputs are valid.

## 14. Common troubleshooting table

| Symptom | Hypothesis | Checks / fixes |
|---|---|---|
| Cannot create GPU ECS/ECI | GPU stockout, quota/region, or billing restriction | Check zones, quotas, compatible fallback types |
| Container cannot see GPU | Wrong device plugin/driver/runtime/resource request | Verify GPU node, plugin, and `nvidia.com/gpu` limits |
| `nvidia-smi` fails | Driver missing or kernel mismatch | Use supported image/driver; verify versions before editing |
| PyTorch reports CUDA unavailable | CPU-only framework image or CUDA/driver mismatch | Check framework build, `nvidia-smi`, runtime, device mount |
| CUDA out of memory | Oversized batch/model/activations/fragmentation | Lower batch size, test mixed precision, pick higher VRAM |
| Low GPU utilization | Waiting on OSS, CPU decode, tiny files | Profile data loader, prefetch, local staging, sharding |
| Throughput flat when adding GPUs | Sync overhead, I/O, CPU, tiny batches, network | Measure strong/weak scaling and comm overhead |
| E-HPC job stuck Pending | Insufficient nodes, bad partition/queue/resource spec | Check scheduler, GPU count, quotas, policies |
| ACK Job Failed/BackoffLimitExceeded | Non-zero exit, OOM, OSS permission, Spot loss | Check Pod logs, describe, events, output/queue |
| Job finished yet output missing | Premature ACK, incomplete manifest, retry race | Audit committed outputs/chunks and idempotency |
| Spot task loses progress | Saved only to local disk or sparse checkpoints | Write to OSS; shrink shards/checkpoint intervals |
| Slow input downloads | Cross-region, OSS request overhead, network path | Co-locate compute with data, stage files, tune parallelism |
| Unexpected bill spike | Idle GPUs, duplicate retries, egress, disks/logs | Reconcile billing by `jobId`; purge nodes/caches/resources |
| Wrong accuracy on GPU | Precision difference, nondeterminism, preprocessing mismatch | Check tolerances, seeds, libraries, and model versions |
| Worker scale-in drops jobs | Missing drain/lease timeout | Lifecycle hooks, checkpoints, controlled retries |

Diagnostic flow: **job manifest -> scheduler/queue -> node allocation -> driver/framework -> input I/O -> compute -> output commit -> billing**. Fix one layer at a time and re-measure.

## 15. Three compute selection scenarios

### 15.1. Nightly image processing

An online shop processes 300,000 images/day, resizing multiple resolutions and tagging products before 06:00. Recommendation:

- Use a **CPU pool** for decode/resize if benchmarks show CPU is cheaper with sufficient throughput.
- Use a **GPU pool** for image embedding/inference, sizing batches to fit VRAM.
- Co-locate inputs/outputs in same-region OSS, metadata in DB, and distribute shards via queue.
- For independent shards, use ECS Spot/ECI Spot with retries; retain a Pay-as-you-go baseline when deadlines tighten.
- Track verified images/hour, output quality, and cost per 1,000 images.

Never throw GPUs at an entire job just because one step uses AI; split stages only when gains outweigh I/O and pipeline complexity.

### 15.2. Training a recommendation model

Dataset lives in OSS; multi-epoch training needs GPUs and checkpoints. Recommendation:

- Start with **PAI-DLC** if the team wants less cluster admin on supported frameworks/hardware.
- Size GPUs by **VRAM, precision, dataset, and network**; validate single-node before scaling multi-node.
- For distributed training, inspect gradient sync, interconnects, scaling efficiency, and node-failure checkpoints.
- Save versioned checkpoints alongside loss/accuracy metrics; never judge solely by job exit status.
- Use Spot only if training resumes cleanly and tolerates progress loss between checkpoints.

### 15.3. Multi-process MPI scientific simulation

CFD or molecular simulation where ranks communicate continuously. Recommendation:

- Use **E-HPC** with Slurm/OpenPBS and matched CPU/GPU, networking, and shared storage.
- Benchmark both **strong scaling** (fixed problem split across more nodes) and **weak scaling** (fixed work per node).
- Inspect inter-node latency, CPU/GPU placement, and collective operations.
- Never replace a tightly coupled MPI cluster with 100 independent queue workers if ranks must synchronize tightly.
- Enforce checkpoints/timeouts and scheduler resource quotas so one job never monopolizes all GPUs for days.

## 16. Hands-on lab: choosing GPU vs. CPU for image batching

**Lab context:** 20,000 images stored under an OSS prefix need thumbnails generated and a classification model run (if GPUs are available). 2-hour deadline. The goal is a justified decision—**not forcing GPU usage**.

### Part A — Requirements analysis

1. Define input sizes, resolution distribution, corrupt file counts, output sizes, and accuracy requirements.
2. Define deadline, malformed-file handling, retention, and rerun tolerance.
3. Separate decode/resize from inference; estimate CPU, RAM, VRAM, and I/O needs.
4. Pick compute region/zone close to OSS and check expected availability/quotas.
5. Record owner, cost center, budget, and bucket access policy.

### Part B — Zero-cost paper benchmark

Hypothetical numbers:

| Metric | CPU | GPU |
|---|---:|---:|
| Time per image (including I/O) | 2.0 s | 0.5 s |
| Rate per worker/hour (hypothetical) | 0.50 USD | 3.00 USD |
| Pool startup time | 3 minutes | 12 minutes |
| Image retry rate | 1% | 1% |

1. Compute processing duration for 20,000 images using 4 CPU workers vs. 2 GPU workers.
2. Evaluate whether the 2-hour deadline is met (factoring startup and retries).
3. Calculate simple compute cost over billable duration; note excluded fees.
4. If GPU wins, identify which stage uses the GPU and how much VRAM it needs.
5. Double the assumed I/O wait time and observe how the winning choice can flip.

### Part C — Sandbox trial when authorized

1. Verify IAM roles, networking, and non-sensitive demo data; check **ECS Price Calculator** and quotas before provisioning.
2. Launch one CPU worker first, run a 100–1,000 image sample, and record end-to-end benchmarks.
3. Only with explicit GPU approval and budget, launch 1 GPU worker or eligible ECI/PAI job; verify drivers and correctness.
4. Collect CPU/GPU/VRAM, startup, OSS read/write, job success, and cost metrics.
5. Create manifests/shards and deliberately replay one shard to prove idempotency.
6. Simulate worker failure in sandbox logic tests; verify zero missing or duplicate outputs.
7. Compile metrics and write a decision covering **compute type, worker count, Spot usage, fallback, and scale thresholds**.

**Never run live GPU provisioning commands in production or accounts lacking approved budgets.** Design and benchmark sections can be completed purely with hypothetical figures.

### Part D — Cleanup and reconciliation

- Wait until all outputs are verified; never delete inputs or checkpoints used by active jobs.
- Stop schedulers/queue consumers and scale workers to 0.
- Release lab ECS/ECI nodes and temporary resources; inspect disks, EIPs, snapshots, logs, image caches, and charges.
- Retain benchmark reports and manifests per policy; list any lingering billed items.

**Passing criteria:** side-by-side CPU/GPU table on identical data, deadline/cost calculations from assumptions, clear justification, pipeline diagram, retry/checkpoint design, and cleanup plan.

## 17. Self-assessment questions

1. When does GPU batch processing outperform CPU? Give two cases where GPUs bring no benefit.
2. Why can benchmarking kernel compute time alone lead to picking the wrong GPU?
3. Does the VRAM of two 24-GiB GPUs automatically combine into 48 GiB for one model?
4. How do ECS GPU, ECI GPU, ACK GPU Jobs, PAI-DLC, and E-HPC differ?
5. What role does OSS play in batch pipelines, and why must outputs live durably?
6. Why can a message/job be processed twice even when the queue works properly?
7. How do idempotency keys and commit markers prevent duplicate outputs?
8. What can cause 10% GPU utilization while a queue is full?
9. Why does the lowest hourly rate not necessarily yield the lowest cost per output?
10. What costs outside GPU/CPU compute must be included?
11. Under what conditions can Spot ECS be reclaimed, and how should checkpoints be designed?
12. If Spot GPUs run out near a deadline, what fallback options exist?
13. Why can scaling batches solely on CPU utilization fail?
14. When an ACK Job hits `Succeeded`, why must output objects still be verified?
15. Does a multi-process MPI problem fit independent worker queues?
16. If adding GPUs fails to speed up training, what should you inspect?
17. Why should legacy BatchCompute not be selected for a new deployment in 2026?
18. What evidence must a benchmark report capture before buying production GPUs?

**Hints:** (1) massive parallelism with library support; I/O-bound/sequential loads rarely gain; (2) omits staging/preprocessing/output writes; (3) no, unless model sharding is supported; (4) node control and scheduler/AI workflow differ; (5) survives worker reclamation; (6) at-least-once delivery and timeouts; (7) deterministic keys and single atomic commit; (8) data loader, network, startup, oversized I/O, tiny batches; (9) throughput/overhead/retries determine makespan; (10) disks, OSS requests, network, logs, orchestration, retries; (11) bid/inventory; checkpoint to OSS; (12) alternate types/zones, Pay-as-you-go, CPU pool if viable; (13) backlog/deadline is the real target; (14) exit 0 does not guarantee complete output; (15) needs E-HPC and low-latency inter-process networking; (16) communication, I/O, CPU, data skew; (17) retired 2026-05-15; (18) datasets, accuracy, metrics, costs, quotas, startup, versions, failure rates.

## 18. Official references

Specs, driver versions, GPU models, supported regions, and prices change over time. Verify Console availability, pricing, and specs on the **exact deployment date** instead of copying example numbers.

- [ECS instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/instance-families/): identifying compute, memory, storage, GPU, bare metal, and SCC families.
- [GPU ECS instance families](https://www.alibabacloud.com/help/en/ecs/user-guide/gpu-accelerated-compute-optimized-and-vgpu-accelerated-instance-families-1): GPU models, VRAM, vCPU/RAM, network, and compatibility per family.
- [GPU FAQ](https://www.alibabacloud.com/help/en/egs/support/gpu-faq): drivers, CUDA, and GPU troubleshooting.
- [Provisioning ECS instances](https://www.alibabacloud.com/help/en/ecs/user-guide/provisioning-methods-of-ecs-instances): Auto Provisioning, Auto Scaling, and batch instance creation.
- [Spot instances billing](https://www.alibabacloud.com/help/en/ecs/spot-instance) and [Spot instance creation](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-spot-instance): pricing, bids, interruptions, and release/stop modes.
- [Batch Compute retirement announcement](https://www.alibabacloud.com/help/en/batchcompute/product-overview/batch-compute-discontinuation-and-migration-notice): BatchCompute retirement timeline and E-HPC Instant path.
- [E-HPC job submission](https://www.alibabacloud.com/help/en/e-hpc/e-hpc-next/user-guide/submit-jobs-new): submitting and managing jobs with Slurm/OpenPBS.
- [E-HPC scheduler configuration](https://www.alibabacloud.com/help/en/e-hpc/e-hpc-1-0/user-guide/configure-scheduler-settings): schedulers, queues, and compute allocation.
- [PAI-DLC overview](https://www.alibabacloud.com/help/en/pai/what-is-dlc) and [Create a training job](https://www.alibabacloud.com/help/en/pai/create-a-training-task): single-/multi-node AI training, quotas, and checkpoints.
- [ECI GPU instance](https://www.alibabacloud.com/help/en/eci/user-guide/create-an-instance-by-specifying-the-gpu-type): GPU containers by instance type.
- [ECI billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances) and [Spot ECI pods](https://www.alibabacloud.com/help/en/eci/user-guide/create-a-preemptible-elastic-container-instance-2): billing and preemption for container jobs.
- [ACK GPU sharing component](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/install-and-use-ack-ai-installer-and-the-gpu-inspection-tool): GPU sharing/scheduling conditions and node limits.
- [Auto Scaling overview](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): instance-count scaling, lifecycles, and alerts.
- [OSS synchronization](https://www.alibabacloud.com/help/en/oss/developer-reference/synchronize-oss-objects-to-your-computer): data sync, permissions, and ossutil.

**Conclusion:** start from **deadlines, algorithmic traits, and cost per valid output**; use GPUs only when end-to-end benchmarks prove value. ECS, ACK, ECI, PAI-DLC, and E-HPC provide varying levels of control and orchestration, yet every resilient batch system requires **externalized data storage, replayable tasks, checkpoints, per-job observability, and prompt compute cleanup upon completion**.
