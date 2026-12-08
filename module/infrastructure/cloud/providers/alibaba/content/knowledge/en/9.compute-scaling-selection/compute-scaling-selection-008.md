# Elastic Container Instance for Standalone Container Workloads on Alibaba Cloud

## 1. Problem statement and learning objectives

An Orders system on Alibaba Cloud must generate end-of-day sales reports, transform product images, process large CSV files, and run test suites on new releases. These workloads do not need an always-on ECS server, nor do they necessarily justify an entire Kubernetes cluster. Each run simply needs to spin up a container, process the task, save outputs, and exit.

**Elastic Container Instance (ECI)** is Alibaba Cloud's serverless container service: users supply a container image and resource specs, while the platform provisions and manages underlying compute capacity. ECI suits standalone containers, short-lived tasks, spiky workloads, and Kubernetes integration when needed. This lesson focuses on **running ECI directly via Console/OpenAPI/SDK** without requiring an ACK cluster.

Within the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, learners connect VPC, RAM, ECS, OSS, and database knowledge with serverless container execution while weighing security, reliability, observability, and cost.

**Learning objectives:**

1. Explain ECI instances/container groups and how they differ from ECS, ACK, and Function Compute.
2. Select ECI for batch jobs or standalone workers based on execution characteristics and orchestration needs.
3. Design VPC/vSwitch/Security Group networking, ACR image access, and OSS/NAS/RDS data connectivity.
4. Launch ECI via Console or `CreateContainerGroup` API; choose CPU, memory, image, command, and restart policy.
5. Track the `Pending -> Running -> Succeeded/Failed` lifecycle, collect logs, and decide safe retries.
6. Calculate real costs covering image pull time, compute, caching, storage, networking, and auxiliary services.
7. Build and test a standalone file-processing job with duplicate-execution protection.

## 2. ECI instance: a container group, not an ECS server

In ECI, an **elastic container instance** is also called a **container group**. A group can hold one or more collaborating containers—for instance, a report-processing container alongside a log-shipping sidecar. The platform manages the underlying compute; users never provision ECS nodes, patch host OSes, or manage container runtimes.

```text
Application / Console / OpenAPI / SDK
                  |
                  | CreateContainerGroup
                  v
        ECI Container Group (1 run)
        +---------------------------+
        | Container: report-worker  |
        | Sidecar: log agent (*)    |
        | CPU, memory, image        |
        | VPC / vSwitch / SG / ENI  |
        +---------------------------+
                  |
       Alibaba Cloud provisions infra
                  |
             Succeeded / Failed
```

(*) Sidecars are only needed when the architecture calls for them; many simple tasks need only **one container**.

| Characteristic | Operational implication |
| --- | --- |
| No ECS host management | No provisioning, patching, or scaling node pools just to run containers |
| Group-level resource declaration | Allocate vCPU, memory, or pick ECI-supported ECS instance types |
| Container image as input | Images live in ACR or compatible registries with versioning and pull permissions |
| VPC-native networking | Instances receive private IPs via vSwitch/ENI, governed by Security Groups and routes |
| Terminal lifecycle states | Jobs finish and transition to `Succeeded` or `Failed` |
| Ephemeral container storage | Persist required outputs to OSS/NAS/cloud disks or external data services |
| No built-in cron/scheduler | Recurring runs, dependency graphs, and multi-attempt retries require external API callers or orchestrators |

ECI can integrate with **ACK/Virtual Kubelet** to run Pods, Jobs, and CronJobs inside Kubernetes; that is **another way of using ECI**. Creating a container group directly via `CreateContainerGroup` does not automatically grant Kubernetes Deployments, Job controllers, HPA, or CronJob schedulers.

### 2.1. ECI is not Function Compute

ECI runs **container groups** with explicit resources and lifecycles; apps can be full processes, carry native binaries/libraries, or run longer jobs within product limits. **Function Compute (FC)** targets functions or serverless apps with FC-managed triggers and request/event execution. Neither requires managing nodes, yet they differ in execution model, configuration, limits, developer experience, and billing.

## 3. Choosing ECI vs. ECS, ACK, Auto Scaling, or Function Compute

| Criterion | ECS | Direct ECI | ACK using ECI | Function Compute |
| --- | --- | --- | --- | --- |
| Deployment unit | VM and host processes/containers | Container group | Kubernetes Pod/Job backed by ECI | Function or FC-modeled app |
| Server management | User operates OS/runtime | Alibaba Cloud manages host | No ECS nodes for ECI Pods, still manage K8s objects | No host management |
| Run once and exit | Self-orchestrated on ECS | **Ideal**, has terminal status | Ideal via Kubernetes Jobs | Ideal if trigger/runtime limits fit |
| Cron/scheduling | User-built cron/CI/OOS | External caller invokes ECI API | Kubernetes CronJob/controllers | FC triggers or built-in timers |
| Continuous web traffic | Self-managed processes | Possible, needs external LB, HA, scaling | Built-in K8s Service/Ingress/controllers | Appropriate HTTP/web functions |
| OS and host control | High | Limited to container config | Similar to ECI Pods | Follows FC runtime model |
| Economics | Good for steady baseline / high utilization | Strong for discrete and bursty jobs | Good when needing both K8s orchestration and serverless capacity | Strong for event-driven workloads within limits |

**Choose direct ECI when** work is already packaged as an image, inputs/outputs are well-defined, Kubernetes orchestration is unnecessary, local disk persistence is unneeded, and an external caller handles triggering/monitoring/retries. For instance, an internal API receives report requests, enqueues tasks, and a dispatcher spawns one ECI container group per batch.

**Do not choose it merely for the "serverless" label** if the app needs host customization, unsupported hardware access, local-disk state, always-warm replicas without scaling setup, or Kubernetes-native reconciliation.

## 4. Standalone tasks well suited to ECI

| Task | Input | In-container processing | Output | Notes |
| --- | --- | --- | --- | --- |
| Orders report export | Report date, job ID | Query data, aggregate CSV/Parquet | OSS file + DB status | Needs snapshot consistency and duplicate prevention |
| Image conversion | List of OSS objects | Resize/transcode | New objects on OSS | Manage concurrency and scratch disk space |
| Small/batch ETL | Objects from OSS/RDS | Parse, validate, transform | RDS/OSS/queue | Checkpoint long jobs |
| Image security scans | Image/tag/commit | Scan artifact and generate report | SLS/OSS | Avoid overly broad cloud permissions |
| Short CI tasks | Code revision, test config | Run tests in isolated image | Test report | Manage networking and secrets |
| Bursty data processing | List of independent batches | N parallel ECI jobs | Results keyed by job ID | Quotas, concurrency caps, and retries |

Good job design starts with a data contract:

```text
JobRequest = {
  jobId,
  inputUri,
  outputUri,
  version,
  deadline,
  idempotencyKey
}

JobResult = {
  jobId,
  status,
  outputUri,
  recordCount,
  errorCode,
  finishedAt
}
```

This is an **illustrative business schema**, not fixed ECI API fields. ECI creation parameters only launch the container; status conventions and idempotency belong to your application/job controller.

## 5. Sample architecture: on-demand Orders report generation

Daily, staff hit `POST /reports` to request a report export. The app must return `jobId` immediately without holding the HTTP connection open until processing finishes. A dispatcher launches ECI, tracks its state, and publishes the output file when complete.

```mermaid
flowchart TD
    U["User"] --> API["Orders API"]
    API --> JOB["Job DB / queue\njobId + idempotencyKey"]
    JOB --> ORCH["Job dispatcher\nRAM Role + ECI API"]
    ORCH --> ECI["ECI container group\nreport-worker"]
    ACR["ACR: versioned image"] --> ECI
    ECI -->|Read approved data| RDS["RDS / source data"]
    ECI -->|Write result| OSS["OSS: reports/jobId/..."]
    ECI --> LOG["SLS logs / ECI events"]
    ORCH -->|Describe status + reconcile| JOB
    U -->|GET jobId| API
```

**Recommended workflow:**

1. API authenticates the user, checks business quotas, generates a unique `jobId`, and writes `Pending` to DB/queue.
2. Dispatcher selects the tested image version, VPC/vSwitch, Security Group, CPU/memory, and RAM Role, and calls `CreateContainerGroup`.
3. ECI pulls the image from ACR and starts the container; the worker receives `jobId` and **non-secret** input/output paths via env vars or command args.
4. Worker reads authorized data from RDS/OSS, processes it, and writes output under the `jobId` prefix.
5. Dispatcher/worker updates business status once the object exists and passes checks, storing exit code, container group ID, and finish time.
6. User downloads the report via the API or a time-limited URL authorized by business rules.
7. After persisting logs and outputs, the job ends; ECI metadata retention is time-limited, so never rely on the Console as your sole history store.

### 5.1. Why not expose ECI directly as a public API?

A short-lived ECI batch job needs no public IP or Internet HTTP listener. Only the dispatcher needs create/describe permissions, and the container only needs outbound access to RDS/OSS/SLS/registry per design. If you need an always-available service, pair with Server Load Balancer/Auto Scaling or ACK, designing service discovery, backend registration, and HA explicitly.

## 6. VPC, vSwitch, Security Group, and network connectivity

ECI runs inside Alibaba Cloud networking. When creating a container group, specify the target **Region**, **vSwitch**, and **Security Group**. APIs may fall back to default VPC/vSwitch/SGs in certain cases, yet Production **should never rely on defaults**, as doing so weakens CIDR and access control.

Design example:

```text
Region R — VPC 10.42.0.0/16
  |
  +-- AZ A: vSwitch-batch-a 10.42.30.0/24
  |           ECI report job A (private IP)
  |
  +-- AZ B: vSwitch-batch-b 10.42.31.0/24
              ECI report job B (private IP)

ECI Security Group: batch-workers
  Egress -> Allowed RDS / OSS / SLS / ACR endpoints
  Ingress -> No Internet application ports opened by default
```

**Multiple vSwitches across AZs:** `CreateContainerGroup` accepts multiple vSwitch IDs (up to 10) in the same VPC to improve provisioning success if one AZ lacks capacity. **Each container group launches in one AZ at a time**; passing multiple vSwitches does not make a single job multi-AZ or auto-replicate workloads. For AZ fault tolerance, the dispatcher must explicitly retry/relaunch in another AZ with idempotency safeguards.

### 6.1. Outbound connectivity

| Need | Approach | Notes |
| --- | --- | --- |
| ECI reads/writes private RDS | ECI inside VPC with matching routes | SG/whitelist, TLS, DB auth, connection limits |
| ECI accesses private ACR | Choose internal/VPC image endpoint when supported | VPC ACLs and pull permissions must match |
| ECI accesses OSS/SLS | Use regional endpoint and identity | RAM Role, request signing, network path |
| ECI downloads Internet packages | NAT Gateway/SNAT or EIP as needed | Traffic charges, security exposure, timeouts |
| ECI accepts Internet requests | Attach EIP/LB where supported | Unnecessary for pure batch jobs; widens attack surface |

**VPC alone is not full security:** having a route to RDS does not mean RDS accepts connections. Check Security Groups, DB whitelists, DNS, RAM/DB permissions, and application firewalls.

**Modification restriction:** per ECI docs, an ECI instance's Security Group **cannot be changed after creation**; changing it requires recreating the instance. Pick the right network policy before launch and tie it to job revisions.

### 6.2. IP exhaustion also blocks job creation

Every ECI instance consumes an IP and networking resources from its vSwitch. When a dispatcher launches hundreds of concurrent jobs, a small subnet can run out of IPs even with plenty of CPU quota left. Forecast concurrency, free IPs, NAS/RDS capacity, NAT ports, and AZ stock. Never treat ECI as infinite compute.

## 7. Container images: ACR, versioning, and pull time

ECI needs a valid container image to run. Alibaba Cloud **Container Registry (ACR)** is the natural fit for storing Docker/OCI artifacts and managing access; external registries also work when network, credentials, and feature support align.

Best practices:

- Pin images by **digest** or immutable release tags from CI builds; avoid silently shifting `latest` tags.
- Scan vulnerabilities and verify provenance if your org has tooling; publish only tested images.
- Keep images slim, strip unneeded packages, and leverage multi-stage builds and layer caching.
- Prefer ACR VPC/private endpoints rather than pulling over the public Internet.
- With ACR Enterprise Edition, verify VPC ACLs since new registries may block all networks initially.
- For external private registries, configure supported registry credentials and secret management; never embed passwords in images or Git.

ECI supports **secret-free image pulling** from ACR depending on account/edition and RAM permissions. Same-account ACR instances may work seamlessly, whereas cross-account or custom domains require explicit role/parameter setup. Never assume external registries support secret-free pulls.

### 7.1. Image caches to shorten startup

When a job starts, **image pulling** can dominate startup duration. ECI supports **image caches** to avoid re-downloading prepared layers.

| Mode | Usage | Cost / notes |
| --- | --- | --- |
| Normal image pull | ECI pulls from registry on launch | Speed depends on network and image size |
| Automatic image cache | System finds/creates matching cache per supported feature | Auto-cache creation may be free, though oversized caches/temp storage can incur fees |
| Manual image cache | Pre-create cache before runs to optimize cold starts | Incurs temporary resource, snapshot, and disk fees when created/used |

Per ECI docs updated October 2026, **automatic image cache** is recommended for cost control; caches exceeding default storage thresholds may incur charges. For jobs running just a few minutes, image pull time **can count toward billable compute time** while ECI sits in `Pending`; slim images and caching pay off directly.

## 8. Choosing vCPU, memory, GPU, and quotas

ECI supports two compute allocation modes:

1. **By vCPU and memory:** specify `Cpu` and `Memory`, and ECI selects matching underlying specs. If your exact combination is unsupported, the platform may **round up** to a supported spec.
2. **By ECS instance type:** specify an exact instance type for special hardware such as GPUs; availability varies by Region, AZ, and inventory.

| Workload | Example starting spec | How to benchmark and finalize |
| --- | --- | --- |
| Small CSV report | 1–2 vCPU, 2–4 GiB | Measure runtime, peak memory, I/O, OOM |
| Image/video | Higher vCPU/RAM; GPU if supported and needed | Measure throughput and per-file duration |
| Read-heavy ETL | vCPU for parsing, memory for batches | Measure memory high-water mark, bandwidth, DB pressure |
| I/O-heavy tasks | Moderate CPU, matching storage/network | Measure read/write latency and cache misses |

**These specs are examples, not mandatory minimums.** A 2-vCPU, 4-GiB job running 20 minutes can still fail if objects are huge, memory exhausts, or DB connections cap out. Benchmark first, then right-size.

### 8.1. Higher concurrency does not guarantee infinite throughput

Suppose each job handles one file and the dispatcher launches 100 concurrent jobs. Aggregate demand scales linearly:

```text
CPU requested = concurrent_jobs × CPU_per_job
Memory requested = concurrent_jobs × GiB_per_job
IP count needed ≈ concurrent ECI groups (+ buffer)
DB connections ≈ concurrent_jobs × connections_per_job
```

Check **regional ECI vCPU quotas**, AZ availability, vSwitch IPs, NAT capacity, registry rate limits, and RDS/OSS limits before raising concurrency. Add max-concurrency caps and backpressure in the worker queue to prevent mass failures or runaway bills.

### 8.2. Multiple AZs boost launch success, not automatic job HA

Passing vSwitches in AZ A/B gives ECI fallback placement if one AZ runs low on stock. To **survive an AZ outage mid-job**, build checkpoints/idempotency, persist outputs externally, and let the dispatcher relaunch the container group elsewhere. Never assume ECI live-migrates running processes across AZs with state intact.

## 9. Storage: ephemeral vs. persistent data

ECI containers get temporary runtime storage; **data in the container filesystem may be lost when the instance exits or is released**. ECI docs note a default temporary storage allowance expandable for a fee. Valuable data must go to durable services.

| Storage type | Behavior | When to use |
| --- | --- | --- |
| Ephemeral storage | Temporary, tied to ECI lifecycle | Scratch files, decompression, rebuildable intermediates |
| Cloud disk | Block storage attachable per ECI specs | Workloads needing persistent filesystems per attach rules |
| File Storage NAS | Shared POSIX filesystem via NFS | Multiple jobs reading a shared dataset |
| Object Storage Service (OSS) | Object API, buckets/keys, policies; not POSIX random writes | Batch inputs/outputs, media, reports, checkpoint objects |
| RDS/DB | Transactional business state | Job metadata, result status, idempotency, structured records |

**Report processing example:**

```text
OSS: input/orders/2026-11-29.csv
              |
              v
ECI /tmp/working      <- scratch, may be lost
              |
              v
OSS: reports/<jobId>/result.csv
              |
              v
DB: jobId -> SUCCEEDED + result key
```

Never leave final outputs solely in `/tmp` and release the group. For large outputs, stream/multipart upload via SDK, verify object ETag/checksum/size, and commit business status **only after** upload succeeds.

### 9.1. Idempotency and accuracy during retries

Infrastructure can drop connectivity after a job finishes uploading **before the dispatcher receives status**. Re-running a new container group without checking existing outputs can duplicate reports or payments.

Remediation:

- Assign deterministic `jobId` and `idempotencyKey` per request.
- Key output objects by job prefix and version; publish only upon transactional state transition.
- On retry, inspect existing status and artifacts; use optimistic locks/unique constraints so only one worker "commits."
- For non-idempotent side effects (emails, payments), build outboxes/deduplication or separate workflows—never treat exit code 0 as an exactly-once guarantee.

## 10. Launching a standalone container group via ECI Console

This visual path requires no ACK cluster.

### Step 1 — Prepare

Provision a VPC and vSwitch in the lab Region, a least-privilege Security Group, an ACR repo with a tested image, an appropriate RAM Role, and an OSS bucket for outputs. Enable ECI/ACR/SLS permissions and confirm CPU quotas and budget.

### Step 2 — Choose resources

Go to **Elastic Container Instance Console -> Container Group -> Create** (UI labels may vary). Select Region, name the group e.g. `orders-report-lab-001`, and pick vCPU/memory or instance type allocation, such as `2 vCPU / 4 GiB` where supported.

### Step 3 — Define the container

Select the pinned ACR image, container name `report-worker`, tested command/args, and **non-sensitive** env vars containing `jobId` and input/output URIs. For one-off batch jobs, set **RestartPolicy = Never**.

If using init containers or sidecars, define ordering and exit conditions. An endlessly running sidecar can prevent the container group from reaching terminal state, continuing compute charges even after the main worker exits.

### Step 4 — Configure networking and permissions

Pick the VPC vSwitch, Security Group, routes to OSS/RDS/ACR, and STS RAM Role; skip EIPs unless public inbound/outbound is truly needed. For private registries, verify pull permissions and VPC ACLs.

### Step 5 — Create and monitor

Confirm settings and launch. Track states `Scheduling`, `Pending`, `Running`, `Succeeded`, or `Failed`; open Events/Logs to inspect exit codes and image pull errors. Verify OSS outputs and DB business records—never stop at `Succeeded`.

### Step 6 — Clean up

After exporting logs/evidence and verifying results, delete/release lab resources per policy. Terminated ECI jobs stop incurring compute charges at terminal status, **yet** remaining NAS/OSS data, manual image caches, disks/snapshots, SLS logs, and networking can keep billing.

## 11. Creating via OpenAPI: `CreateContainerGroup`

Using **ECI OpenAPI/SDK** fits automated job spawning. API calls work fine without Kubernetes.

### 11.1. Minimum parameters and meanings

| OpenAPI parameter | Illustrative example | Meaning |
| --- | --- | --- |
| `RegionId` | `cn-hangzhou` | Region supporting ECI and network resources |
| `ContainerGroupName` | `orders-report-001` | Group name conforming to naming rules |
| `VSwitchId` | `vsw-xxx` | Private vSwitch in VPC; multiple IDs in same VPC supported |
| `SecurityGroupId` | `sg-xxx` | Inbound/outbound policy applied to ECI |
| `Cpu` | `2` | Group vCPUs |
| `Memory` | `4` | Group memory in GiB |
| `RestartPolicy` | `Never` | Container runs until exit without endless restarts |
| `Container.1.Name` | `report-worker` | Name of first container |
| `Container.1.Image` | `registry-vpc.../orders/report:v3` | Image URI |
| `Container.1.Command.1` | `/app/report-worker` | First command element per API |
| `Container.1.Arg.1` | `--job-id=job-001` | First argument |
| `ClientToken` | Random string per create request | Ensures API-level idempotency on create retries |

Illustrative **logical parameter list** for OpenAPI Explorer/SDK, not raw literal JSON or a CLI command:

```text
RegionId                 = cn-hangzhou
ContainerGroupName       = orders-report-001
VSwitchId                = vsw-REPLACE-WITH-LAB-ID
SecurityGroupId          = sg-REPLACE-WITH-LAB-ID
Cpu                      = 2
Memory                   = 4
RestartPolicy            = Never
Container.1.Name         = report-worker
Container.1.Image        = registry-vpc.cn-hangzhou.aliyuncs.com/orders/report:v3
Container.1.Command.1    = /app/report-worker
Container.1.Arg.1        = --job-id=job-001
ClientToken              = unique-client-token-for-this-attempt
```

Add role, image registry info, env vars, volumes, or DNS settings as needed. Strings like `vsw-REPLACE...`, `sg-REPLACE...`, registry URL, and image tags **are not live resources**. In implementation, match your exact SDK version's schema (nested fields may differ from Explorer flat notation) rather than copying examples blindly into Production.

### 11.2. Launching and monitoring a job

```text
Dispatcher:
  job = createOrReadJob(idempotencyKey)
  if job already succeeded: return saved result
  if job has an active ECI id: inspect that instance first

  createRequest = buildECIRequest(job, pinnedImage, RestartPolicy=Never)
  result = CreateContainerGroup(createRequest)
  persist ECI containerGroupId and requestId

  repeat with backoff until deadline:
    state = DescribeContainerGroups(containerGroupId)
    if state == Succeeded:
      verify OSS output and application completion marker
      mark job SUCCEEDED
      break
    if state == Failed or ScheduleFailed or Expired:
      collect events / logs / exit code
      decide bounded retry or dead-letter
      break
    if state == Running or Pending or Scheduling:
      continue observing

  release/retain artifacts by policy after audit
```

This is **pseudocode**, not runnable SDK code; every call must use current APIs/params and handle request timeouts, orphan groups created when responses are lost, delayed events, or expired metadata. `ClientToken` prevents duplicate launches on create-API retries, whereas business `idempotencyKey` guards outputs across job reruns.

## 12. Lifecycle, restart policy, and terminal states

### 12.1. States to understand

| ECI state | Meaning | Compute billed? |
| --- | --- | --- |
| `Scheduling` | Platform searching for provisioning capacity | No |
| `Pending` | Allocated; preparing, pulling image, starting container | Yes |
| `Running` | Container group active | Yes |
| `Restarting`, `Updating` | Transitional operations | Yes |
| `Terminating` | Releasing, possibly waiting on `preStop` hooks | Yes per lifecycle billing docs |
| `Succeeded` | Containers completed cleanly, no restart | No |
| `Failed` | Containers exited with errors | No |
| `Expired` | Preemptible instance reclaimed | No |
| `ScheduleFailed` | Scheduling failed; system may auto-clean after retention | No |

Per 2026 ECI documentation, **compute billing starts at `Pending` and stops once the instance reaches a terminal state like `Succeeded` or `Failed`**. Failed scheduling states do not enter billable runtime; cross-check actual invoices during validation.

### 12.2. Container retries vs. business task retries

`RestartPolicy` options include `Always`, `Never`, and `OnFailure`. For one-off batch jobs:

- **Never:** container runs once; exit `0` maps to success, non-zero to failure.
- **OnFailure:** restarts failed containers within the same group; check behavior when sidecars or multiple containers exist.
- **Always:** fits some long-running daemons, **unsuitable for jobs expected to exit** since it restarts endlessly upon completion.

**An ECI instance does not respawn a new instance** once all containers terminate; restart policy applies to containers inside the group. Running tomorrow's job requires a dispatcher/scheduler to create **a new container group**. Retrying a failed job minutes later also belongs to the orchestrator with bounded attempt caps.

## 13. Security: RAM, registries, secrets, and least privilege

Separate at least three permission sets:

| Identity | Required permissions | Should not have |
| --- | --- | --- |
| Deployer / CI pipeline | Scoped create/describe/delete ECI; view VPC/vSwitch/SG | Root AccessKeys, broad account-wide privileges |
| ECI runtime role | Read input OSS, write output OSS to exact prefix, read needed secrets | `oss:*` on all buckets, `AdministratorAccess` |
| Audit team | View status, events/logs, job results | Edit networks/roles, swap runtime images |

Alibaba Cloud supports assigning a **RAM Role** to ECI so containers fetch **short-lived STS credentials**; never hardcode AccessKeys in images or env vars. Via API, specify the instance role and grant `ram:PassRole` to callers passing that role to ECI; verify exact field names and trust principals in ECI docs.

Additional controls:

1. Allow images only from trusted registries; pin versions and scan pre-run.
2. Attach SGs with zero inbound ports if jobs accept no traffic; constrain outbound as required.
3. Never print tokens, passwords, or customer data to stdout/logs.
4. Enforce TLS to OSS/RDS/APIs; scope permissions by bucket/prefix and DB user.
5. Never let HTTP callers pass arbitrary commands or registry URLs without allowlists—doing so grants code execution inside your private VPC.
6. Apply tags/metadata (`owner`, `environment`, `purpose`, `jobId`) for auditing and cost allocation.
7. Configure concurrency caps, quotas, runtime deadlines, and deletion policies to prevent resource abuse.

**Business permission example:** `report-worker` only needs read on `oss://orders-input/reports/` and write on `oss://orders-output/generated/<jobId>/`; it needs neither full bucket listing nor deletion rights over unrelated data. Certain OSS SDK calls require `ListObjects` at bucket level with prefix conditions; verify against exact SDK operations.

## 14. Monitoring, logs, and post-job error handling

A batch job can finish faster than an operator opens the Console. Always write results to **durable stores** and ship logs externally before termination.

### 14.1. Observability sources

- **ECI Console -> Container Group:** inspect state, Events, Logs, and CPU/memory/network/disk metrics per service tier.
- **`DescribeContainerGroups` and related APIs:** query container group state, container statuses, timestamps, and permitted metadata.
- **Simple Log Service (SLS):** collect container logs via built-in log config or sidecar for search/audit after ECI exits.
- **Dispatcher/job DB:** persist `jobId`, container group ID, image digest, input/output URIs, attempt number, start/end times, exit code, error category, and business outcome.
- **CloudMonitor/alerting:** alert on consecutive failures, abnormal runtimes, active ECI counts, and budget burn.

ECI lifecycle docs note terminal instance metadata is retained fully only for a limited period; after roughly an hour, only a capped set of recent records remains per Region. **Never rely on the ECI instance list for long-term execution history.**

### 14.2. Common failures and checks

| Symptom | Hypothesis | Verification |
| --- | --- | --- |
| `ScheduleFailed` or stuck in `Scheduling` | CPU/instance quota, AZ stockout, invalid resource combo | Check events, quotas, vSwitches in other AZs, resource specs |
| Stuck in `Pending` | Slow image pull, unreachable registry, huge image | Registry/VPC ACLs, image size, events, image cache |
| `ErrImagePull` | Bad image/tag/digest, missing auth, network/DNS | Test registry and ACR permissions from Region/VPC |
| `Running` long after job finished | `RestartPolicy=Always`, non-exiting sidecar, hang loop | Inspect container statuses, commands, lifecycles, and logs |
| `Failed` after seconds | Wrong entrypoint, missing env vars, permissions, or OOM | Exit code, stdout/stderr, memory metrics, and role |
| Cannot write to OSS | Role lacks permissions, wrong endpoint/Region, bucket policy, DNS | Test OSS action on exact prefix and credentials |
| DB overloaded as jobs scale | High concurrency, oversized pools, deadlocks | Metrics/connection counts; cap dispatcher concurrency |
| Output written twice | Dispatcher retried ambiguous state without idempotency | Inspect unique `jobId`, object keys, ledger, and attempts |
| `Succeeded` yet output file missing | Process exited 0 early or async upload failed | Verify output existence and completion markers |
| Bill higher than expected | Long `Pending` pulls, overprovisioning, storage/network/cache | Break down time per state, bills, and resource allocations |

### 14.3. When should you retry?

Separate **retryable infrastructure errors** (AZ stockout, transient registry timeouts, transient network blips) from **non-retryable data/app errors** (malformed CSV, code bugs, permission denials). Retry using exponential backoff with jitter, max attempts, overall deadline, dead-letter queues, and owner alerts.

Never let a `Failed` job trigger an infinite loop spawning fresh ECI groups—that inflates bills and risks corrupting data.

## 15. Performance, startup time, and availability

ECI removes host management, yet containers do not start instantaneously:

```text
Job request
  -> Queue/dispatcher delay
  -> ECI Scheduling
  -> Pull image / attach network & storage (Pending)
  -> Container initialize
  -> Application processing (Running)
  -> Upload output / exit
  -> Succeeded / Failed
```

**End-to-end latency** sums every step above. For short jobs, `Pending` image pulls can dominate total time. Improvements:

- Host images in same-Region ACR and pull via VPC registry endpoints where available.
- Trim layers/image size; never install packages at container startup.
- Use automatic image cache or pre-warmed caches for recurring latency-sensitive jobs.
- Track p50/p95 startup, runtime, and upload times instead of CPU utilization alone.
- Never fire 1,000 concurrent jobs past quotas; enforce rate limits and queue admission control.
- Pass vSwitches across multiple AZs and use supported scheduling options to boost launch success.

A single ECI job is not HA by itself: reclamation or an AZ outage loses in-memory progress; build checkpoints, retries, and idempotent outputs. **Preemptible/Spot ECI** can lower costs in eligible setups while introducing reclamation risk—use only for safely retryable jobs.

## 16. Billing by duration and job scale

2026 ECI docs describe a **pay-as-you-go** model metered per second and billed hourly. ECI charges by:

- **vCPU + memory:** based on requested specs (or system-rounded supported specs), not actual CPU consumed.
- **ECS instance type:** based on chosen compute type, useful when GPUs or specialized hardware are required.

Additional costs include image caches, expanded temp storage, disks/snapshots, NAS/OSS, EIP/NAT/public transfer, SLS, and auxiliary services.

### 16.1. Estimation formula

Under vCPU/memory billing:

```text
Cost_compute ≈ billable_seconds × (
  allocated_vCPU × price_per_vCPU_second
  + allocated_GiB_memory × price_per_GiB_second
)

Total_cost ≈ Cost_compute
  + cache/storage/snapshot
  + network/Internet
  + logs/monitoring
  + other_service_charges
```

Hypothetical example: 40 jobs/day, each **2 vCPU, 4 GiB**, spending 45s `Pending` and 255s `Running`. Estimated compute time is ~**300 seconds/job**, totaling **12,000 ECI seconds/day**. Do not count only the 255s processing phase as billable, and replace estimates with live billing/metric figures.

### 16.2. Comparing ECI against always-on ECS

An ECS left on 24/7 waiting for occasional jobs still incurs idle compute charges. ECI shines on intermittent workloads. Conversely, near-continuous high-utilization workers may cost less on ECS/ACK. Compare **Total Cost of Ownership (TCO)** rather than raw hourly vCPU rates:

| Factor | Always-on ECS | Per-job ECI |
| --- | --- | --- |
| Idle compute | Still billed | Zero compute charge when no group is running |
| Host operations | Team manages OS/patching/agents | Platform manages hosts |
| Cold start | Process/worker already warm | Scheduling + image pull + startup |
| Scaling | Requires Auto Scaling or automation | Spawns group per job; still needs dispatcher/queue |
| Auxiliary fees | Disks, networking, logging | Caches, storage, networking, logging |
| Orchestration cost | Cron/queue/worker upkeep | Dispatcher/monitor/retry upkeep |

**FinOps discipline:** verify regional price sheets, spec tiers, and usage modes; set budgets/alerts/quotas, tag jobs by owner, purge unused manual caches, and control storage retention.

## 17. Hands-on lab: running a one-off report container

**Scenario:** Orders API needs a report generated from `oss://orders-lab-input/daily/orders.csv` to `oss://orders-lab-output/reports/job-001/report.csv`. The `report-worker` app is packaged as an ACR image accepting `JOB_ID`, `INPUT_URI`, and `OUTPUT_URI`. The lab uses an isolated VPC, dummy data, and least-privilege ECI, ACR, OSS, and SLS permissions.

### 17.1. Tasks

1. **Choose compute:** justify standalone ECI over 24/7 ECS or a full ACK cluster. State when ECI would be the wrong fit.
2. **Prepare image:** build/test `report-worker` locally with a container runtime, push to ACR with an immutable tag/digest, and verify zero AccessKeys inside the image.
3. **Prepare network:** VPC/vSwitch in lab Region, Security Group allowing only needed egress, routes/endpoints to ACR and OSS; no public inbound unless required.
4. **Access control:** create an ECI RAM Role allowing read on input and write on output bucket/prefix only; deployer role gets scoped create/view/delete ECI and `ram:PassRole`.
5. **Create one ECI group:** allocate 2 vCPU, 4 GiB if available, ACR image, command/arguments, and `RestartPolicy=Never`. Record container group ID and request ID.
6. **Monitor:** log timestamps for `Scheduling`, `Pending`, `Running`, `Succeeded/Failed`, exit code, and logs; measure total duration including image pull.
7. **Accept output:** verify object exists, valid format, accurate row counts/sums, and `SUCCEEDED` record in job DB.
8. **Controlled fault injection:** test nonexistent image tag, denied OSS permission, and missing input file; verify error/exit codes and retry policy, then restore config.
9. **Test idempotency:** simulate dispatcher timeout after job completion; replay the same `jobId` and prove no duplicate writes or unintended side effects occur.
10. **Measure cost:** tabulate requested CPU/RAM, `Pending + Running` duration, storage/cache, EIP/NAT/SLS; compare against hypothetical always-on ECS for the same job volume.

### 17.2. Acceptance matrix

| Test | Scenario | Pass criteria |
| --- | --- | --- |
| T01 | Create ECI from ACR in VPC | Group created in right Region/vSwitch/SG with pinned image version |
| T02 | Run `RestartPolicy=Never` | Group reaches `Succeeded` on exit 0 without looping |
| T03 | Read OSS input and write output | Least-privilege role succeeds; valid `report.csv` generated |
| T04 | Deny out-of-scope bucket access | Unauthorized request fails cleanly |
| T05 | Nonexistent image | Pull error logged/emitted; dispatcher classifies correctly |
| T06 | Malformed input | Job fails with clear error code; no corrupt output published |
| T07 | Retry same idempotencyKey | Zero duplicate business effects; attempt counter recorded |
| T08 | Launch burst capped by concurrency limit | Stays within quota/IP/DB limits; excess jobs queued |
| T09 | Group exits and billing checked | Compute stops at terminal state; lingering auxiliary fees logged |
| T10 | Retrieve logs/metadata post-release | Traceable `jobId`, image, exit status, timestamps, and owner |

**Sample report template:**

| Job | Image version | CPU/GiB | Pending | Running | Status | Output | Cost / notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| job-001 | report:v3 | 2 / 4 | Measured in lab | Measured in lab | Succeeded/Failed | Real object URI | From bill/metrics |
| job-002 | report:v3 | 2 / 4 | Measured in lab | Measured in lab | Succeeded/Failed | Real object URI | Retry scenario |

Without quota/budget, submit a simulated design with API parameter lists, sequence diagrams, and test matrices; **never present simulated estimates as live measurements**. In lab accounts, delete groups and auxiliary resources per approved retention.

## 18. Production readiness checklist

- [ ] Workload is genuinely standalone/containerized with clear inputs and outputs.
- [ ] Direct ECI clearly distinguished from ACK Job/CronJob and FC; dispatcher/scheduler exists for recurring runs.
- [ ] Container image pinned by version/digest, scanned, and stored in a VPC-reachable registry.
- [ ] Region, vSwitch, AZ, CPU quota, free IPs, and Security Group verified.
- [ ] Zero public inbound permissions unless job requires external traffic.
- [ ] Runtime uses least-privilege RAM Role/STS; zero hardcoded AccessKeys.
- [ ] CPU/memory benchmarked; accounts for spec rounding, peak RAM, OOM, and cold starts.
- [ ] Restart policy matches job (typically `Never`); sidecars also exit cleanly.
- [ ] Durable outputs persist to OSS/NAS/RDS, never solely ephemeral container storage.
- [ ] IdempotencyKey, bounded retries, timeouts, dead-letter handling, and exit code logging implemented.
- [ ] Logs/events/metrics shipped to durable stores with audit-grade retention.
- [ ] Concurrency caps, rate limits, and alerts for quotas, failures, and budget configured.
- [ ] Cost model counts billable time from `Pending` to terminal plus storage/cache/network.
- [ ] Runbooks exist for image pull failures, quota/IP exhaustion, OSS denials, and app bugs.

## 19. Alibaba Cloud documentation references

ECI docs update by Region, service, and time. Verify when studying and deploying:

- [What is Elastic Container Instance?](https://www.alibabacloud.com/help/en/eci/product-overview/what-is-elastic-container-instance) — serverless container model and integration options.
- [The ECI workflow](https://www.alibabacloud.com/help/en/eci/getting-started/use-elastic-container-instances) — running via Console/OpenAPI/SDK or Kubernetes.
- [CreateContainerGroup OpenAPI](https://www.alibabacloud.com/help/en/eci/developer-reference/api-eci-2018-08-08-createcontainergroup) — image, CPU/memory, network, and restart policy params.
- [Specify CPU and memory](https://www.alibabacloud.com/help/en/eci/user-guide/specify-the-number-of-vcpus-and-memory-size-to-create-an-elastic-container-instance) — resource selection and ECI allocation rounding.
- [Create across multiple availability zones](https://www.alibabacloud.com/help/en/eci/user-guide/specify-multiple-zones-to-create-an-elastic-container-instance) — passing multiple vSwitches, limits, and scheduling strategies.
- [Lifecycle of an elastic container instance](https://www.alibabacloud.com/help/en/eci/user-guide/lifecycle-of-an-elastic-container-instance-1) — terminal states, billing, and metadata retention.
- [Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview) — ECI fee categories, cache, storage, and networking.
- [ECI instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances) — vCPU/memory vs. ECS instance type billing.
- [Image cache overview](https://www.alibabacloud.com/help/en/eci/user-guide/overview-of-image-caches-1) — shortening image pull times.
- [Configure security group](https://www.alibabacloud.com/help/en/eci/user-guide/assign-a-security-group-2) — inbound/outbound rules and post-creation immutability.
- [Use an instance RAM role](https://www.alibabacloud.com/help/en/eci/user-guide/use-an-instance-ram-role-by-calling-api-operations) — STS and runtime permissions.
- [Pull images from ACR without secrets](https://www.alibabacloud.com/help/en/eci/user-guide/pull-images-from-a-container-registry-enterprise-edition-instance-without-using-a-secret-2) — Registry/Account requirements and RAM setup.
- [Overview of cloud storage](https://www.alibabacloud.com/help/en/eci/user-guide/cloud-storage-overview) — cloud disks, NAS, and OSS.
- [View events and logs](https://www.alibabacloud.com/help/en/eci/getting-started/view-events-and-logs-of-an-elastic-container-instance) — observability and diagnostics.

**Deployment note:** Hostnames, bucket URIs, Image IDs, vSwitch IDs, Security Group IDs, job durations, and specs in this lesson are illustrative examples. ECI quotas, limits, and pricing vary by Region, configuration, and time. Before Production, verify features in your real account and run controlled tests; **ECI removes server management, not your responsibility for retries, data durability, security, and observability**.
