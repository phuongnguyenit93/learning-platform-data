# Choosing ECS, ECI, ACK, and Serverless by Workload on Alibaba Cloud

A system can run in several ways on Alibaba Cloud: **Elastic Compute Service (ECS)** provides virtual machines, **Elastic Container Instance (ECI)** provides serverless container runtime without server admin, **Container Service for Kubernetes (ACK)** orchestrates multiple containers, and **Function Compute (FC)** executes code on requests or events. These options **are not one-to-one substitutes**: ACK is an orchestration layer, ECS/ECI/ACS are compute provisioning forms, and Function Compute is an event-driven programming and operational model.

This lesson belongs to the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. These options can serve Spring Boot APIs, OSS file processing, batch/ETL, ECS/RDS services, container microservices, serverless, AI, and event-driven applications. Selection criteria include **workload characteristics, response time, availability, self-management level, security, and total cost of ownership**.

> **Context as of November 2026:** Alibaba Cloud announced that effective **2025-02-17**, new users cannot create **legacy ACK Serverless clusters**. New projects needing nodeless Kubernetes should evaluate **Container Compute Service (ACS)** or **ACK Managed Pro integrated with ECI/ACS**. Existing ACK Serverless clusters follow documented continuation rules. Product availability, instance families, and pricing vary by region, account, and service version.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish VMs/IaaS, serverless containers, Kubernetes orchestration, and event-driven functions.
2. Select ECS, ECI, ACK, ACS, or FC for 24/7, batch, scheduled, microservices, AI, legacy, or event-processing workloads.
3. Explain how **ECS Auto Scaling**, **Kubernetes HPA/node autoscalers**, **ECI/ACS virtual nodes**, and **FC concurrency scaling** operate differently.
4. Compare CPU/memory provisioning, cold starts, networking, storage, IAM, quotas, observability, data durability, and HA.
5. Build cost models using **VM-hours**, **container vCPU-memory-seconds**, **ACK management fees**, and **FC CU/invocations**, including companion services.
6. Run a quantitative PoC before making production decisions.

## 2. Identify the exact managed unit

| Platform | Deployment unit | User manages | Provider manages | When to use |
| --- | --- | --- | --- | --- |
| **ECS** | VM and guest OS | OS/patching, app, middleware, backups, network policies | Physical infra and hypervisor | Need OS control, legacy software, long-lived VMs |
| **ECI** | Container group (ECI instance) | Container image, runtime config, CPU/memory, app | Underlying server/OS, container execution env | Standalone jobs/containers, bursts, no host management |
| **ACK Managed** | Cluster, Deployment, Pod, Job, node pools | K8s workloads, RBAC/network/storage, worker ECS nodes | Managed Kubernetes control plane | Multi-container systems needing K8s |
| **ACS** | Kubernetes-compliant Pod/serverless cluster | Workloads, Kubernetes manifests, resources/identity | Cluster/node infra under ACS model | Serverless K8s for new projects |
| **Function Compute 3.0** | Function, trigger, code/custom container | Code, config, events, timeouts, auth, retries | Underlying compute capacity/runtime | Event/request-driven logic, sparse or bursty traffic |

**Serverless does not mean "no servers."** It means users do not directly provision and patch underlying servers. Users still manage **access control, latency, app versions, cost, retries, and data**. ECI and ACS **are serverless too**, not just FC.

### 2.1 Initial decision tree

~~~mermaid
flowchart TD
  W["Workload to deploy"] --> OS{"Needs OS admin or special kernel/drivers?"}
  OS -->|Yes| ECS["ECS"]
  OS -->|No| K8S{"Needs Kubernetes API, Helm, controllers?"}
  K8S -->|Yes| NODE{"Want to manage ECS worker nodes?"}
  NODE -->|Yes| ACK["ACK Managed + ECS nodes"]
  NODE -->|No| ACS["ACS or ACK Pro + virtual ECI/ACS"]
  K8S -->|No| EVENT{"Independent event/request with bounded runtime?"}
  EVENT -->|Yes| FC["Function Compute 3.0"]
  EVENT -->|No| IMG{"Has container image and job lifecycle?"}
  IMG -->|Yes| ECI["ECI"]
  IMG -->|No| POC["Evaluate ECS/FC/ECI or other managed services"]
~~~

This diagram only **screens candidates**. FC supports container/web functions; ECS can run Docker; ECI can run inside K8s via virtual nodes—never apply blindly.

## 3. Four decision questions more important than product names

1. **Is the workload continuous or intermittent?** Running 24/7 with steady CPU differs completely from 20 minutes nightly or 3 bursts/day.
2. **What runtime environment does the program need?** Does it require OS root, privileged processes, custom drivers, GPUs/local disks, or simply an OCI image/JAR/code?
3. **Is the application stateful?** Where must sessions, checkpoints, uploads, databases, and business data live when a VM/Pod/function is replaced?
4. **What are the SLOs and ops team capabilities?** RTO/RPO, p95/p99 latency, cold-start tolerance, Kubernetes expertise, security, and monitoring.

### 3.1 Requirements matrix

| Constraint | Leans toward | Extra metrics to measure |
| --- | --- | --- |
| Needs root/SSH, OS packages, or per-host licensing | **ECS** | Patching policy, backups, security, instance types |
| Already running many microservices with Helm/K8s | **ACK** | Cluster/node cost, SRE skills, Pod scheduling |
| Single batch container that runs and exits | **ECI** | Image pull time, resource quotas, storage |
| Trigger a brief few-second function on OSS upload | **FC** | Event retries, timeouts, cold starts, idempotency |
| Kubernetes without operating worker nodes | **ACS** or ACK Pro with virtual compute | Pod compatibility, regions, feature limits |
| Large GPU/model kept warm 24/7 | **ECS GPU/ACK GPU** | Model loading, GPU utilization, network, VRAM |
| Sparse traffic, near zero for many hours | **FC** or batched ECI jobs | Min-instance cost, startup lag |
| Steady all-month load, high utilization | **ECS** or ACK on ECS | Subscription/commitments vs. PAYG, ops cost |

## 4. ECS: compute as virtual machines

An **ECS instance** has an **instance type**, **image**, **storage**, and **network**; inside a VPC it binds to a vSwitch/zone, ENI/private IP, security group, disks, and optionally an **instance RAM role**.

**Strengths:**

- Full control over guest OS, JVM tuning, middleware, filesystems, and background daemons.
- Broad instance families for CPU/memory/GPU, optimizing bandwidth and IOPS per workload.
- Purchase options include **Subscription**, **Pay-as-you-go**, **Spot**, and savings plans/commitments per policy.
- Pairs with **ALB + Auto Scaling** to add, replace, or remove ECS via metrics and launch templates/images.

**Limitations:**

- You handle OS patching, hardening, log agents, backups, software upgrades, and SSH/RDP governance.
- Always-on VMs still bill compute when idle; stopping in **Standard Mode** does not automatically stop all charges.
- Scale-out incurs VM provisioning, image boot, cloud-init, ALB registration, and readiness time.
- Data on a single ECS's system/local disk has no automatic business replication or disaster recovery.

### ECS architecture suited for always-on APIs

~~~mermaid
flowchart TB
  USER["Client"] --> ALB["Public ALB"]
  subgraph VPC["VPC Singapore"]
    ALB --> A["ECS A Zone 1"]
    ALB --> B["ECS B Zone 2"]
    AS["Auto Scaling + Image"] -.-> A
    AS -.-> B
    A --> DB["RDS HA"]
    B --> DB
  end
~~~

**Example:** a Spring Boot API with steady load needing a warm JVM, OS customization, and VM ops capability. ECS + ALB + dual zones + Auto Scaling is a strong candidate, provided sessions/data sit off-instance. A single Running ECS does not make an HA architecture.

## 5. ECI: containers without managing ECS workers

**Elastic Container Instance** runs a **container group** containing one or more resource-sharing containers. Users select the container image, CPU/memory, storage, security group, and network; Alibaba Cloud supplies underlying compute.

### 5.1 When ECI shines

- Finite image/video jobs, ETL, integration tests, and CI/CD runs.
- Standalone containers that do not justify maintaining a Kubernetes cluster.
- Traffic bursts needing extra container capacity inside an existing Kubernetes cluster via virtual nodes.
- Workloads packaged as OCI images with libraries/binaries needing zero host OS management.

### 5.2 ECI lifecycle and billing

| ECI state | Meaning | Compute billed per docs? |
| --- | --- | --- |
| **Scheduling** | Searching for/allocating compute | No |
| **Pending** | Compute allocated; pulling image/initializing container | **Yes** |
| **Running** | Container(s) executing | **Yes** |
| **Restarting/Updating/Terminating** | Transitional phases | Yes, per respective rules |
| **Succeeded/Failed/Expired** | Terminal: job finished, failed, or reclaimed | No further compute billed |
| **ScheduleFailed** | ECI creation failed | No |

ECI bills **pay-as-you-go by the second** for allocated resources, typically **vCPU + memory** or a specific **ECS instance type**; docs note unsupported vCPU/memory combos **round up** and bill at the rounded supported spec. Extras may include **image/data caches, expanded temporary storage, EIP/NAT, OSS/NAS/disks, and logs**.

**Do not equate "2 minutes of container CPU work" with "billed for exactly 2 minutes"**: Pending image pulls and certain transitions are billable. Nor does ECI auto-repeat Succeeded jobs; use an external scheduler/controller or Kubernetes Job/CronJob.

### 5.3 Using ECI with Kubernetes

ECI integrates with **ACK** via **virtual kubelet/virtual nodes**: the scheduler places eligible Pods onto ECI without adding ECS worker nodes. This cuts idle node waste, though:

- Host-level features (`privileged`, `hostPath`, DaemonSets, host networking, local disks) do not behave identically to ECS nodes.
- Verify image registries, network paths, IP quotas, container limits, and regional availability.
- Pods needing durable data must use **OSS, NAS, managed disks, or external data services**, never temporary filesystems.

### 5.4 Example ECI job design

~~~yaml
# PSEUDO CONFIG: design blueprint, not an ECI OpenAPI payload.
job_name: thumbnail-batch
container_image: "registry.example.com/media/worker:1.3.0"
resource:
  vcpu: 2
  memory_gib: 4
region: ap-southeast-1
network:
  vpc: "<vpc-id>"
  vswitch: "<vsw-id>"
  security_group: "<sg-id>"
input: "OSS input prefix"
output: "OSS output prefix"
retry_policy: "Bounded, idempotent"
credentials: "Least-privilege runtime identity; no baked-in AccessKey"
~~~

**Lab verification:** run the job, inspect logs/exit code, measure Pending/Running durations, verify OSS output, inspect billable resource quantities, and clean up ECI post-run.

## 6. ACK: Kubernetes orchestration is not a single compute type

**ACK Managed** provides an Alibaba Cloud-operated Kubernetes control plane. Application teams manage **Deployments, Jobs/CronJobs, StatefulSets, HPA, RBAC, networking, storage** and choose underlying Pod compute.

### 6.1 Deployment models to distinguish

| Model | Pod compute | Best suited for |
| --- | --- | --- |
| **ACK Managed Pro + ECS node pool** | Team-selected/managed ECS worker nodes | Production microservices, full K8s ecosystem, 24/7 nodes |
| **ACK Managed Basic + ECS** | ECS workers, different cluster management tier | Small/lab clusters where policy and SLA fit |
| **ACK Pro + ECI virtual node** | On-demand ECI Pods | Burst Jobs, cutting idle node overhead |
| **ACK Pro + ACS compute** | ACS serverless Pod compute via integration | Adding serverless K8s capacity |
| **ACS cluster** | Serverless Kubernetes-compliant Pods; no ECS node management | New projects wanting serverless Kubernetes |
| **Legacy ACK Serverless cluster** | Serverless container capacity | Not for creating new clusters for first-time users since 2025-02-17 |

Per docs, **ACK Dedicated** (self-managed control plane) stopped accepting new broad creations on **2024-08-21** (CloudBox excepted); do not choose it by default for new projects.

### 6.2 HPA, node autoscalers, and virtual nodes

~~~mermaid
flowchart TD
  M["CPU/RPS metrics"] --> HPA["HPA adjusts replicas"]
  HPA --> POD["New Pods"]
  POD -->|Node has capacity| ECS["ECS worker"]
  POD -->|Insufficient nodes| CA["Node autoscaler"]
  CA --> ECS
  POD -->|Virtual node configured| VIRT["ECI / ACS serverless Pod"]
  ECS --> READY["Readiness / Service / Ingress"]
  VIRT --> READY
~~~

- **HPA** changes **Pod replica count** on metric breaches; it does not create physical machines.
- **Node autoscaling** adds/removes **ECS nodes** for unschedulable Pods, subject to quotas, stock, vSwitches, disks, and boot times.
- **Virtual ECI/ACS nodes** supply **Pod compute** on demand, reducing always-on ECS node counts.
- A **Running Kubernetes Deployment** does not replace readiness probes, NetworkPolicies, PodDisruptionBudgets, persistent storage, or data backups.

### 6.3 Illustrative K8s workload manifest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/orders/api:1.8.0
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 10
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-api-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-api
  minReplicas: 3
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

This is a **generic Kubernetes manifest**; it neither provisions a cluster nor guarantees execution without metrics-server, registry credentials, CNI, node capacity, or Services/Ingress. CPU-based HPA requires active metrics and Pod resource requests.

### 6.4 ACK cost and operations

ACK Managed Pro charges a **cluster management fee** atop ECS worker fees; cloud resources like NAT, ALB/CLB, EIP, disks, SLS, and ECI/ACS Pods bill under their respective services. Managed Basic has a different management fee structure while underlying resource fees still apply. Factor in SRE effort for Kubernetes upgrades, node pools, add-ons, security policies, CNI networking, and CSI storage.

**Never spin up a cluster just for one tiny cron job** if K8s features are unneeded; conversely, an org running dozens of microservices with Helm, HPA, job controllers, and SREs can lower app ops overhead with ACK despite cluster fees.

## 7. Application serverless: Function Compute 3.0

**Function Compute (FC)** is a **fully managed event-driven** service. Code/runtimes or container images execute on **HTTP requests**, **OSS events**, message queues, logs, or scheduled timers per supported triggers.

### 7.1 Use cases

- OSS upload -> generate thumbnails, extract metadata, or tag images.
- Authenticated HTTP webhooks; process JSON and persist to RDS/Tablestore.
- Order/log/message event consumers with retries, DLQs, and idempotency.
- Short scheduled tasks without paying for a 24/7 VM.
- Web functions/AI inference on demand when latency, GPU, memory, and timeouts fit.

### 7.2 Scale-to-zero, concurrency, and cold start

- FC provisions compute per invocation; with **minimum instances = 0** and zero requests, default billing generally incurs no compute charges for idle functions.
- Setting **minimum instances > 0** or reserved/resident capacity still bills for idle instances. Never claim "FC is always free with zero requests."
- **Concurrency** sets simultaneous requests handled per instance; proper tuning boosts utilization while excessive concurrency risks CPU/memory contention.
- Cold starts depend on runtime, image, networking, dependencies, and DB connection setup. For large Spring Boot/JVM apps or AI models, **measure p95/p99 cold starts** rather than assuming milliseconds.
- FC enforces **instance burst limits, scaling rates, execution timeouts, request size limits, and quotas**; verify regional docs and execution modes.

### 7.3 HTTP triggers and event triggers

~~~mermaid
flowchart LR
  HTTP["HTTP Client"] --> H["FC HTTP Trigger"]
  OSS["OSS ObjectCreated"] --> E["FC Event Trigger"]
  MQ["Message Queue"] --> E
  H --> F["Function logic"]
  E --> F
  F --> DATA["OSS / RDS / Tablestore"]
  F --> LOG["SLS / monitoring"]
~~~

For **HTTP triggers**, enforce authentication (signatures/JWT/bearer or another auth layer), lock down public endpoints where needed, and use custom domains/HTTPS. Leaving **No Authentication** on private data handlers creates severe exposure.

For **event triggers**, events may replay; use **idempotency keys**, bounded retries, DLQs, poison-message handling, and separate side effects from commits. FC never backs up business state itself; persist to OSS/RDS or external stores.

### 7.4 Comparing FC and ECI

| Aspect | FC | ECI |
| --- | --- | --- |
| Logic unit | Function or web function | Container group |
| Typical entry | Triggers/events/HTTP invocations | Container jobs/APIs/Kubernetes Pods |
| Packaging | Runtime code or custom containers | Container-image centric |
| Short lifecycles | Ideal if timeout/resource limits fit | Suits longer jobs/containers and heavy binaries |
| Resource allocation | FC scaling/concurrency policies | Explicit vCPU/memory or instance type |
| Billing | CU, active/idle/min capacity/invocations | vCPU-memory/instance type × billable seconds |
| Stateful tasks | External services | External services |

**Rule of thumb:** a 1-second image processor triggered by an OSS event -> try FC first; a heavy ffmpeg container taking 30 minutes per video with large temp disk -> try ECI/ACK Jobs first. Always verify timeouts, startup, quotas, costs, and temp storage limits.

## 8. Practical workload selection table

| Workload | Characteristics | Top candidate | Notes |
| --- | --- | --- | --- |
| Legacy Windows/Linux app | OS services, kernel/drivers, host licenses | **ECS** | Patching, backups, SG, network |
| 24/7 Spring Boot API, a few services | Steady load, warm JVM needed | **ECS + ALB + Auto Scaling** | ACK also viable if K8s already adopted |
| Many K8s microservices | Helm, HPA, namespaces, rollouts | **ACK Managed Pro** | SRE skill, node pools, control-plane fee |
| Bursty containers / standalone jobs | OCI image, finite run, intermittent | **ECI** | Quotas, Pending billing, image pulls |
| Jobs on existing Kubernetes | CronJob/Job, K8s scheduling | **ACK Job on ECS/ECI/ACS** | Network/storage/Pod lifecycle |
| New Kubernetes without node management | K8s API, serverless Pods | **ACS** | Check compatibility/region; avoid legacy ACK Serverless |
| OSS ObjectCreated -> thumbnail | Short event-driven work | **FC** | Idempotency and retries |
| Scheduled report, few mins/day | Brief non-persistent runs | **FC timer** or **ECI Job** | Timeouts, image/dependencies |
| Always-connected stream consumer | Continuous, stateful offsets | **ECS or ACK** | Backpressure, offset checkpoints |
| Multi-hour GPU training | Heavy compute, checkpoints | **ECS GPU / ACK GPU** | GPU quotas, disk/network |
| Sparse GPU inference | Per-request, matching model size | **FC GPU or ECI GPU** | Cold starts/VRAM/warm policies |
| Primary database | Stateful, HA/backups | **Managed RDS/PolarDB** first | Avoid self-hosting DBs needlessly |
| Ultra-sparse traffic | Zero load most of the time | **FC** or **job-triggered ECI/ACS** | Warm capacity carries fees |
| Steady load, high utilization | Full-month compute usage | **ECS/ACK on ECS nodes** | Subscription/savings plans vs. opex |

**There is no universal truth that "ACK always beats ECS" or "serverless is always cheaper."** The right platform satisfies the workload within acceptable cost and operational risk.

## 9. Estimating capacity before choosing a platform

A fair comparison begins with **request volume, processing duration, concurrency, CPU/memory, and wait times**—never by staring at one VM's list price.

### 9.1 HTTP APIs: concurrent connections and replicas

By Little's Law, for a steady-state system over the same measurement scope:

~~~text
Average concurrency ≈ Average RPS × Average_response_time_seconds

Example:
  RPS = 400
  Average response time = 0.20 s
  Average in-flight requests ≈ 400 × 0.20 = 80
~~~

Do not plug p95/p99 into this formula instead of the average; p95/p99 serve as **latency SLO targets**, not mathematical means. **80 in-flight requests do not require 80 vCPUs**, since requests spend time waiting on I/O or DB queries.

Suppose load tests measure one replica **safely handling 100 RPS** while meeting p95/p99 latency, error rates, and RDS limits:

~~~text
Min replicas = ceil(400 RPS / 100 RPS/replica) = 4

Target with 25% headroom = ceil(4 × 1.25) = 5 replicas
~~~

If running 5 Pods on ACK while the node pool holds space for only 3 Pods, HPA raising replicas leaves 2 Pods **Pending** rather than conjuring capacity. If FC concurrency quota sits below peak, traffic throttles. On ECS, keep at least 5 eligible instances (or multiple tested replicas per VM) distributed across multiple zones.

### 9.2 Batch jobs: total vCPU-hours

Suppose **300 jobs**, each using **2 vCPU for 4 minutes**:

~~~text
Total CPU = 300 jobs × 2 vCPU × 4 minutes
          = 2,400 vCPU-minutes = 40 vCPU-hours

To finish within 30 minutes (0.5 hours):
  minimum effective capacity needed = 40 / 0.5 = 80 vCPU
~~~

80 vCPU is a **theoretical lower bound** assuming perfect parallelism, 100% CPU efficiency, and zero overhead. Add **memory, OSS fetch time, queue throughput, startup, retries, and RDS connection limits**. For periodic batches, evaluate ECI/ACS or ACK + virtual nodes if quotas allow; for round-the-clock jobs, ECS/ACK may win on cost.

### 9.3 FC: rate/concurrency and retries

Measure **invocation duration, configured vCPU/memory/disk/GPU, concurrency per instance, on-demand/provisioned modes, and errors/retries**. When traffic jumps from 100 to 10,000 events/minute, ask not only "will FC auto-scale?" but also:

- Are regional max burst and growth rates sufficient?
- Can RDS connection pools withstand concurrent connections from many function instances?
- If an event retries three times, will it create three orders or three thumbnails?
- How long will the queue take to drain post-incident backlogs?
- Does cold-start p99 stay within bounds?

For continuous streams, steady consumers on ACK/ECS may fit better than invoking functions per message; still run an FC PoC if native event integrations offer clear wins.

## 10. Measuring and comparing total cost

### 10.1 Cost lines you cannot overlook

| Platform | Compute meter | Commonly overlooked charges |
| --- | --- | --- |
| ECS | Instance type × retained duration per billing method | Cloud disks, snapshots, public traffic, EIP, ALB, NAT, image licenses |
| ECI | Requested vCPU/memory or instance type × billable seconds; Pending billed | Image/data caches, temp storage, registry egress, NAT/EIP, OSS/NAS |
| ACK Pro on ECS | Cluster management fee + ECS worker node hours | ALB/CLB, NAT, EIP, disks/PVCs, monitoring, logs, burst scaling |
| ACK on virtual ECI/ACS | Management fee (if applicable) + serverless Pod compute | Container storage/network, underlying service quotas and billing |
| ACS | Pod resource specification × duration, subject to spec rounding | VPC, ALB, logs, storage, registry |
| FC 3.0 | CU/resource usage across vCPU, memory, disk, invocations, GPU if used | Min/resident idle fees, OSS/RDS/MQ, NAT, logs, bandwidth |

**ECI does not bill solely for actual CPU used:** docs bill on **requested vCPU and memory** or ECS instance type, with potential spec rounding. **ACS** bills Pod compute from resource limits per its rules. **FC 3.0** converts resource usage into **Compute Units (CU)**, distinguishing elastic active/idle/minimum and resident capacity. **ACK Pro** adds a **cluster management fee** on top of ECS nodes and cloud services.

### 10.2 Hypothetical example: 2-hour daily job

A job runs 2 hours/day for 30 days, requiring 2 vCPU/4 GiB during execution.

~~~text
Job hours per month = 2 × 30 = 60 hours
24/7 VM hours per month = 24 × 30 = 720 hours

Hypothetical unit prices (NOT Alibaba Cloud price tables):
  ECS VM = 0.10 USD/hour
  ECI container = 0.12 USD/hour

Running ECS 24/7:
  720 × 0.10 = 72.00 USD compute/month

Spawning ECI only during jobs, assuming 60 billable hours:
  60 × 0.12 = 7.20 USD compute/month

Hypothetical compute difference: 64.80 USD/month
~~~

Never conclude ECI always saves 90% from this math alone: add **Pending/image pull time**, disks/caches, networking, failures/retries. ECS could use **Stop Economical Mode** where eligible, Spot, savings plans, or share one VM across jobs; if jobs run nearly 24/7, results invert.

### 10.3 Total Cost of Ownership (TCO)

~~~text
Monthly_TCO =
    Compute_fee
  + Cluster_management_fee
  + Disk_snapshot_and_backup
  + ALB_NAT_EIP_Internet_egress
  + Data_services_RDS_OSS_MQ
  + Monitoring_logs_security
  + Operations_labor_and_incident_risk
~~~

Engineering budgets must compare **same region, same workload, same SLO, same observation period, and identical data configs**, including deployment, patching, and incident-response labor. An option with lower compute fees that causes longer downtime or demands specialized ops staff can carry a higher TCO.

## 11. Security, networking, and data across platforms

### 11.1 Network paths matter as much as compute

- **ECS:** VPC/vSwitch, private IP, security groups, routes; ALB or EIP for public exposure.
- **ECI:** VPC/vSwitch/security group, container registry/image pulls; Internet egress may require EIP/NAT depending on topology.
- **ACK:** configure CNI, Kubernetes Services/Ingress, network policies/SGs, and node/virtual-node egress. A Running Pod does not guarantee a working route to RDS.
- **FC:** configure VPC integration when accessing private resources; public HTTP triggers need authentication, custom domains, and traffic controls.

Reading OSS within the same region should use **internal endpoints**; routing via NAT/EIP can incur transfer and processing fees. Never assume public networking is free by default in serverless platforms.

### 11.2 Identity and secrets

| Platform | Preferred authorization method | Avoid |
| --- | --- | --- |
| ECS | RAM instance role with temporary STS credentials | Long-lived AccessKeys in images/cloud-init |
| ECI | Runtime role or ECI-supported role/secret mechanisms | Hardcoded tokens in Docker images |
| ACK | RRSA/Workload Identity for Pods where supported; separate node role | Sharing admin node roles across all Pods |
| FC | Scoped function execution role granting only needed resources | Granting AdministratorAccess to every function |

If an API only reads one OSS prefix, restrict read access to that bucket/prefix—never grant delete or RAM admin permissions. Across multiple services/namespaces, avoid shared credentials; audit via ActionTrail and access logs.

### 11.3 Stateful workloads and backups

**Stateful does not force running on ECS.** You can run StatefulSets/PVCs on ACK or connect to RDS/OSS/NAS from ECI/FC, provided you design **data lifecycles and restores**. Never store business data in ephemeral container/function filesystems.

- Transactional data: managed RDS/PolarDB with appropriate HA/backups.
- Objects: OSS with versioning/lifecycle rules as needed.
- Sessions/caches: Redis/managed store if multi-replica access is required.
- Long jobs: checkpoints/durable queues so retries neither restart from scratch nor double-write.
- Disaster recovery: specify **RPO/RTO**; multiple Pods/instances never make an un-replicated database HA.

## 12. Performance, scaling, and observability

| Signal | ECS | ECI | ACK | FC |
| --- | --- | --- | --- | --- |
| Capacity | CPU/memory/disk, network, instance type | Spec vCPU-memory, vCPU quota | Node allocatable, Pod requests, HPA | Configured CPU/memory, concurrency, quotas |
| Startup | VM boot, cloud-init | Image pull, container start | Pod schedule + image/node start | Runtime init/cold start |
| Health | ECS health, OS/app readiness, ALB | Pod status, exit code, app logs | Node Ready, Pod readiness, controller health | Errors, timeouts, successful invocations |
| Scaling | Auto Scaling activities | ECI creation/termination | HPA, node autoscaler, virtual nodes | Instances, burst/growth limits |
| Latency | ALB p95/p99, network | Job duration, container init | Pod p95/p99, scheduling queue | Duration, cold-start p99 |
| Cost | VM hours/disks/egress | vCPU-memory seconds, Pending | Cluster/nodes/Pods/network | CU/invocations, idle/min |

### 12.1 Controlled load testing

1. **Baseline:** run identical datasets and code/images across candidates.
2. **Steady load:** measure p50/p95/p99, error rates, CPU/memory, instance/Pod counts, and cost per request.
3. **5–10x burst:** track time to reach capacity, queue backlogs, throttling, and DB connections.
4. **Cold scenario:** scale to 0/idle when applicable, then measure cold latency on the first request and initial burst.
5. **Failure:** kill a Pod/VM/container in lab; verify retries or replacements lose zero data.
6. **Scale-in:** verify graceful shutdown, connection draining, queue acks, and in-flight task handling.
7. **Billing:** reconcile consumption per product, Internet transfer, and lingering disks/logs.

**Running does not equal app-ready**: ECS needs OS/app health; K8s needs readiness; ECI needs process/exit tracking; FC needs business-response checks. Compare on **successful transactions and latency SLOs**, not raw instance counts.

## 13. Hybrid architectures combining multiple compute models

You do not have to force one compute model across an entire system:

~~~mermaid
flowchart TB
  USER["Mobile / Web"] --> LB["ALB or API ingress"]
  LB --> API["orders-api: ECS / ACK"]
  API --> DB["RDS"]
  API --> MQ["Message Queue"]
  MQ --> FC["FC: short event handling"]
  MQ --> JOB["ECI / ACK Job: heavy batch"]
  OSS["OSS ObjectCreated"] --> FC2["FC: metadata / thumbnail"]
  JOB --> OSS
  FC --> DB
  FC2 --> OSS
~~~

Suggested split: 24/7 APIs stay on warm replicas, FC handles webhooks/OSS events, ECI handles heavy batches, and RDS/OSS store business data. Still, hybrid architectures add operational surface area. Small teams should split platforms only when measurable gains in **cost, latency, scalability, or ownership** justify it.

## 14. Auditable decision process

### Step 1 — Write a workload profile

~~~yaml
# Hypothetical assessment sheet, NOT an ECS/ECI/FC OpenAPI payload.
workload: orders-thumbnail-worker
region: ap-southeast-1
artifact: "OCI container image"
duration_seconds:
  average: 45
  max: 300
jobs_per_day: 10000
peak_concurrency: 150
resources:
  vcpu: 2
  memory_gib: 4
data:
  input: OSS
  output: "OSS + RDS"
quality:
  cold_start_tolerance_seconds: 8
  queue_drain_deadline_minutes: 15
  retryable: true
  idempotent: true
team:
  kubernetes_required: false
  os_admin_required: false
~~~

### Step 2 — Pick two viable candidates

For this profile, evaluate **FC** if single invocations fit runtime/memory/timeout/concurrency limits, and **ECI** if code is already an OCI image, jobs run long, or heavy native libraries are needed. **ACK** only pays off if Kubernetes is already in use or needed across the pipeline; spinning up a cluster for one small job requires clear justification.

### Step 3 — Run PoC on identical data

Test three profiles: **normal load, peak load, and failure/retry**. Capture:

- Cold start/Pending/boot -> readiness.
- Job duration and queue delay p50/p95/p99.
- Error rate, timeouts, duplicate business effects.
- Worker/Pod/instance counts, peak CPU/memory, quota usage.
- Cost per **1,000 transactions/objects** including network/storage/logging.

### Step 4 — Acceptance gate

~~~text
PASS if all approved business criteria succeed:
  Successful jobs >= 99.9%
  Zero duplicate outputs on retry
  p95 job_duration <= agreed SLO
  Peak queue drain <= 15 minutes
  Cost per 1,000 objects <= target budget
  Zero long-lived credentials used
  Logs, alerts, and rollback verified
~~~

These are **illustrative enterprise thresholds**, not Alibaba Cloud SLAs.

### Step 5 — Phased production rollout

Configure RAM roles and VPC/network policies, pin artifact versions/digests, run a canary, enable CloudMonitor/SLS/ActionTrail and Cost Management budgets, and ramp traffic in stages. Keep a rollback plan if image updates, scaling policies, or ingress misbehave.

## 15. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "ACK is virtual machines just like ECS." | ACK is Kubernetes orchestration; workers are typically ECS or serverless Pod capacity |
| "Only FC is serverless." | ECI and ACS also provide serverless compute for containers |
| "ECI only bills for actual CPU used." | Bills by requested spec vCPU-memory/instance type across billable time |
| "FC is always free when idle." | Min/provisioned/resident configurations incur fees per mode |
| "ACK adds CPU automatically whenever HPA creates Pods." | Requires node autoscalers or virtual compute; Pods can stay Pending |
| "New users can create legacy ACK Serverless clusters normally." | Restricted for new users since 2025-02-17; evaluate ACS/ACK Pro |
| "FC has no cold starts or quotas." | Has runtime init, execution limits, and burst/concurrency quotas |
| "One Running Pod equals HA." | Needs replicas, multi-zone placement, liveness/readiness, and DB HA |
| "Data in function/ECI `/tmp` is safe long-term." | Critical data must live on durable storage |
| "Kubernetes is free because the control plane is managed." | ACK Pro has cluster fees plus node, network, and storage bills |
| "Use Spot for all production workloads." | Spot can be reclaimed; requires fallback and externalized state/checkpoints |

## 16. Case studies and guidance

### A. 24/7 orders API

A Spring Boot app serves **600 RPS** at peak; average response time is **0.15 seconds**, requiring stable p99 behind ALB and RDS. The SRE team does not run Kubernetes.

1. Pick two candidates and explain why **ECS + ALB + Auto Scaling** can carry lower ops cost than building a new ACK cluster.
2. Calculate average concurrency via Little's Law.
3. One ECS safely handles **120 RPS** at tested SLO; calculate minimum machines plus 20% headroom.
4. Outline zone HA, RAM, SGs, RDS backups, and app monitoring.
5. When should they consider migrating to ACK?

**Hint:** concurrency ≈ **600 × 0.15 = 90**; minimum **ceil(600/120) = 5 ECS**, plus 20% headroom -> **6 ECS**. Also verify RDS/network limits and zone placement.

### B. Generating thumbnails from OSS

20,000 images/day, each taking **10 seconds single-threaded CPU**; intermittent bursts and duplicate events occur.

1. Compare FC OSS triggers vs. ECI container jobs.
2. Total single-threaded compute before parallelism = **200,000 seconds ≈ 55.6 hours/day**; explain how to pick concurrency.
3. Design idempotency keys and retry/DLQ handling.
4. Specify least-privilege OSS read/write permissions and avoiding long-lived AccessKeys.
5. If each job grows to **15 minutes** needing 20 GiB temp disk, which limits must be checked?

### C. Microservices and livestream bursts

35 containerized services using Helm/HPA/namespaces; steady baseline with 6x CPU bursts lasting 15 minutes.

1. Distinguish HPA, cluster/node autoscaling, and ECI/ACS virtual compute.
2. Propose ACK Managed Pro on an ECS baseline paired with burst capacity if compatible.
3. Explain why Pods remain Pending despite HPA raising replicas.
4. List fees for cluster, nodes, serverless Pods, ALB, NAT, disks, and logs.
5. Why not default to creating a legacy ACK Serverless cluster?

### D. End-of-day reports

Job needs 2 vCPU, 4 GiB RAM, runs **90 minutes/day**, and tolerates provisioning wait times.

1. Compute **45 hours/month** (30 days) and compare 24/7 ECS against billable ECI duration.
2. If ECS uses Stop Economical Mode off-hours, what must be checked regarding Start reliability and disk fees?
3. When already running K8s, when does an ACK CronJob on ECI/ACS make sense?
4. Specify checkpoint/timeout/retry design so failed jobs never double-write data.

**Self-assessment takeaway:** strong answers never just name a product—they provide **workload rationale, resource math, cost models, security, data dependencies, failure modes, and validation metrics**.

## 17. Official Alibaba Cloud documentation

References verified against published documentation as of **November 2026**. Check exact pricing, quotas, and regional availability in your target account before production.

- [ECS — What is ECS?](https://www.alibabacloud.com/help/en/ecs/user-guide/what-is-ecs), [Instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52), and [Billing overview](https://www.alibabacloud.com/help/en/ecs/billing-overview) — VM architecture, instance families, billing.
- [ECI — What is Elastic Container Instance?](https://www.alibabacloud.com/help/en/eci/product-overview/what-is-elastic-container-instance) — ECI container model and use cases.
- [ECI — Billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances), [Billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview), and [Pod lifecycle](https://www.alibabacloud.com/help/en/eci/user-guide/lifecycle-of-an-elastic-container-instance-2) — vCPU-memory, Pending/Running duration, fees.
- [ECI — Integrate ACK with ECI](https://www.alibabacloud.com/help/en/eci/user-guide/connection-overview) — Kubernetes virtual nodes.
- [ACK — What is ACK?](https://www.alibabacloud.com/help/en/ack/product-overview/product-introduction), [ACK Managed overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/what-is-ack), and [Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/) — clusters, controllers, node/pod scaling.
- [ACK — Billing for managed clusters](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing) and [Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services) — management fees and worker resources.
- [ACK Serverless — New-user creation restrictions](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2) — restriction notice effective 2025-02-17.
- [ACS — Product overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction) and [ACS billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules) — Kubernetes-compatible serverless container compute.
- [Function Compute — What is FC?](https://www.alibabacloud.com/help/en/functioncompute/what-is-function-compute) and [FC billing overview](https://www.alibabacloud.com/help/en/functioncompute/billing-overview-of-fc) — event-driven, CU, active/idle.
- [Function Compute — Scaling limits](https://www.alibabacloud.com/help/en/functioncompute/instance-scaling-restrictions-and-rules), [HTTP triggers](https://www.alibabacloud.com/help/en/functioncompute/http-triggers-overview), and [Trigger management](https://www.alibabacloud.com/help/en/functioncompute/manage-triggers) — concurrency, timeouts, HTTP/event integration.
