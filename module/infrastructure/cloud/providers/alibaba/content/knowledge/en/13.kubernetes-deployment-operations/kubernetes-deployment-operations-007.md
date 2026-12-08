# Evaluating ACK Serverless and Pod-Based Compute on Alibaba Cloud

## 1. Context, Scope, and Objectives

An e-commerce platform runs a continuously serving **Spring Boot API**, an end-of-day revenue aggregation **CronJob**, and thousands of batch image-processing tasks. With traditional Kubernetes, operations teams must provision ECS worker nodes with enough CPU/RAM, maintain node pools, patch OS images, and tune capacity. Under spiky workloads, many nodes sit idle during troughs; during sudden surges, provisioning new nodes can lag behind Pod creation demand.

**ACK Serverless** and **Pod-based compute** options shift part of node management responsibility to Alibaba Cloud. Instead of pre-provisioning VMs, you declare Kubernetes workloads and the service allocates execution compute per Pod or equivalent unit. However, **no node management does not mean zero operations**: you still must decide autoscaling policies, requests/limits, IAM, VPC, storage, image pulls, SLAs, and budget controls.

This lesson belongs to the **Kubernetes Deployment and Operations** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. It connects module knowledge across ECS, VPC, RAM, ACK, ACR, OSS, RDS, serverless workloads, monitoring, and cost control. The focus is on **architectural evaluation and choosing the right Pod compute model**, not merely clicking through cluster creation wizards.

After completing this lesson, you will be able to:

1. Distinguish **ACK Serverless clusters**, **ACK Managed/Pro with ECS nodes**, **ECI Pods on virtual nodes**, and **Container Compute Service (ACS)**.
2. Recognize the major ACK Serverless lifecycle change effective **February 17, 2025**, avoiding designing new deployments around a restricted cluster-creation path.
3. Explain how on-demand Pod compute works and the relationships among **Pod, ECI instance, virtual node, namespace, and control plane**.
4. Select the right platform for **stateless APIs, CronJobs, batch, burst traffic, stateful services, GPUs**, and node-level access needs.
5. Configure and inspect **CPU/memory requests/limits, ECI compute specifications, and ACS compute class/QoS** to avoid billing surprises.
6. Deploy Kubernetes **Deployment/Job/HPA** samples with health checks, resource bounds, and rollback strategies.
7. Design appropriate networking, storage, secrets, image registries, access controls, multi-zone placement, and resilience.
8. Estimate costs by **vCPU/GiB × billed Pod duration**, comparing against ECS node pools under measurable scenarios.
9. Analyze **Pending, ErrImagePull, quota exhaustion, OOM, slow startup**, and execute a lab with proper cleanup.

## 2. Product Lifecycle Note: ACK Serverless Creation Is Restricted for New Users

**Information current as of writing (November 29, 2026):** Per Alibaba Cloud announcements, effective **February 17, 2025**, accounts that **had never created an ACK Serverless cluster previously** can no longer use the creation console/interface for this cluster type. Existing ACK Serverless customers can continue operating existing clusters and creating additional ones within default quotas per product terms.

For new projects, two official paths are recommended:

- **Container Compute Service (ACS) cluster:** Serverless Kubernetes without worker node administration, featuring dedicated compute classes and QoS tiers.
- **ACK Managed Cluster Pro Edition + serverless compute:** Run steady baseline load on ECS node pools while using **virtual nodes (ECI or ACS Pods)** where supported to absorb traffic bursts and run batch jobs.

If your organization already holds an eligible **ACK Serverless cluster**, this lesson still applies to operating it. If your account has never created one, **do not begin labs assuming you can click Create ACK Serverless**; use an ACS cluster or ACK Pro with virtual nodes in an authorized environment. Special exceptions require contacting Alibaba Cloud support rather than assuming default access.

**Avoid naming confusion:** Legacy docs may refer to ACK Serverless as **ASK (Serverless Kubernetes)**. **ECI** is the serverless container compute resource, **ACS** is the newer serverless container product, and **ACK** is the managed Kubernetes platform. These terms are related but not interchangeable in control plane, APIs, pricing, or features.

## 3. Architectural Concepts to Distinguish

| Concept | Role | Who Manages Physical/VM Nodes? |
|---|---|---|
| Kubernetes control plane | API server, scheduler, controllers, and cluster state | Alibaba Cloud manages in ACK/ACS managed |
| ACK Managed Pro | Kubernetes cluster using ECS worker nodes and optional virtual nodes | User manages ECS node pools; cloud manages control plane |
| ACK Serverless (legacy cluster) | Kubernetes cluster needing no ECS worker pools for apps; uses ECI Pods | Alibaba Cloud provisions compute per Pod |
| ECI (Elastic Container Instance) | Isolated serverless container runtime unit, typically mapping to one Pod | Alibaba Cloud manages underlying compute |
| Virtual node / Virtual Kubelet | Represents ECI/ACS capacity as a virtual node so Kubernetes can schedule Pods | Cloud manages physical hosts behind it |
| ACS cluster | Serverless Kubernetes control plane and Pod compute by class/QoS | Alibaba Cloud |
| ACS Pods in ACK Pro | Compute supplied by ACS while orchestrated from a hybrid ACK cluster | Cloud manages ACS runtime; user manages ECS nodes |
| Kubernetes Deployment | Declares Pod replicas, rollouts, and self-healing | User configures manifests |
| HPA / CronHPA / VPA | Adjusts replicas or resource specs by policy | User owns signals and bounds |
| ACR / OSS / RDS | Registry, object storage, database | Independent managed services with separate billing and IAM |

### 3.1. Traditional ACK vs. ACK Serverless Architecture

~~~mermaid
flowchart TB
    subgraph N["ACK Managed Pro - ECS workers"]
        CN["ACK control plane"] --> SCH["Scheduler"]
        SCH --> E1["ECS Node A\nPod shop-api-1 + sidecars"]
        SCH --> E2["ECS Node B\nPod shop-api-2 + workloads"]
        SCALE["Node pool autoscaler"] -. "Scale ECS out/in" .-> E2
    end
    subgraph S["ACK Serverless - ECI-backed Pods"]
        CP["Managed Kubernetes control plane"] --> VK["Serverless scheduling/virtual nodes"]
        VK --> P1["ECI instance = Pod A"]
        VK --> P2["ECI instance = Pod B"]
        VK --> P3["ECI instance = Job Pod"]
    end
~~~

In **ECS-backed ACK**, multiple Pods share one node; the node persists and generally incurs charges for its instance lifetime even when Pods are sparse. In **ECI**, one ECI instance provides runtime isolation for **one Pod**, which can hold multiple containers (app + sidecar). It is **not** one ECI instance per container.

Note: a virtual node looks like a Kubernetes Node object, yet **it is not a Linux VM you can SSH into to install agents, kernel modules, or DaemonSets**. Debugging, monitoring, and storage must rely on supported platform integrations.

### 3.2. Hybrid Model: Choosing Which Pods Run on ECS, ECI, or ACS

~~~mermaid
flowchart LR
    USER["Users"] --> ALB["ALB / Ingress"]
    ALB --> API1["shop-api: steady ECS node pool"]
    ALB --> API2["shop-api burst: ECI or ACS Pod"]
    Q["Queue / EventBridge"] --> JOB["Job pod: ECI or ACS"]
    API1 --> RDS["RDS private"]
    API2 --> RDS
    JOB --> OSS["OSS input/output"]
    API1 --> OSS
~~~

The hybrid model makes sense when **keeping steady baseline load on cost-optimized ECS capacity** while bursting sudden spikes or short-lived batch jobs onto Pod-based compute. It requires **virtual nodes, scheduling policies, sufficient quotas, VPC/vSwitches, registry access, and application readiness**; mislabeling can send Pods to the wrong tier.

### 3.3. Distinguishing Workload Scaling from Compute Scaling

- **HPA/replicas** answers: how many Pods does the app need to serve current load?
- **Node autoscaler** answers: how many additional ECS VMs does ACK need so Pods can be scheduled?
- **ECI/ACS serverless compute** answers: can a Pod receive on-demand execution resources without launching a dedicated ECS VM?
- **VPA/right-sizing** answers: how much CPU/RAM should each Pod request?
- **Scale-to-zero** answers: can we run zero Pods when no requests or jobs exist? This requires controllers like Knative/KEDA; standard HPA **does not automatically scale a Deployment from 1 down to 0**.

Avoid the phrase "infinite autoscaling." The Kubernetes control plane, scheduler, network IPs, cloud quotas, region/zone capacity, and backend RDS all impose hard limits.

## 4. Comparing Deployment Options as of Late 2026

| Criterion | ACK Managed Pro + ECS | Existing ACK Serverless | ACS Cluster (New) | ACK Pro + ECI/ACS Virtual Node |
|---|---|---|---|---|
| Suitability status | New projects, production | Existing eligible clusters | **Evaluate first for new serverless clusters** | New projects or existing ACK clusters |
| Worker nodes | Team manages ECS node pools | No workload ECS node administration | No node administration | ECS for base load, serverless for selected Pods |
| Compute billing unit | ECS by instance/uptime and resources | ECI Pod by spec and billed duration | ACS Pod by compute class/QoS, vCPU/RAM/GPU | Combined ECS + ECI/ACS |
| Steady 24/7 load fit | Strong with tight packing, reserved/savings plans | Depends on request sizing | Depends on Pod pricing and commitments | Baseline ECS, burst Pods |
| Short/burst/batch load | Requires node headroom/autoscaling | Well suited | Well suited | Very well suited for selected workloads |
| DaemonSet/host access | Supported per cluster policy | **Major limitations** | Must verify ACS feature matrix | ECS nodes only; not applicable like real nodes on ECI |
| Capacity efficiency | Bin-packing many Pods/node | Pod-based resource allocation | Per Pod spec/class | Both bin-packing and Pod-based |
| Operational focus | OS/node images, pools, upgrades, capacity | Network/storage/observability/Pod policies | Network/storage/observability/Pod policies | Two-tier scheduling and cost governance |
| Main risks | Idle nodes, slow scale-out, node failures | Zone stock, quotas, feature gaps | QoS/class rounding, supported features | Placement accuracy and policy drift |

**Preliminary guidance:** If starting fresh and needing fully serverless Kubernetes, **evaluate ACS clusters first** given ACK Serverless creation restrictions. If already on ACK Pro and needing burst absorption, evaluate **virtual nodes** before adding another cluster. If workloads require `hostNetwork`, privileged containers, or mandatory DaemonSets, keep ECS nodes.

## 5. Analyzing Workloads to Decide on Pod-Based Compute

Never start with "is serverless cheaper?" Define workload shape and constraints first:

| Workload | Serverless Pod Benefits | Risks / Conditions |
|---|---|---|
| Spiky web/API traffic | Scales replicas without holding lots of idle ECS capacity | Startup lag, readiness, minimum replicas, DB connection storms |
| Steady 24/7 flat-load API | Eliminates node patching, not necessarily cheaper than well-packed ECS | Continuous Pod charges, oversized requests, sidecar overhead |
| Nightly aggregation CronJob | Launches Pods when running, stops compute billing on exit | Job cleanup, retries, OSS/RDS permissions, deadlines |
| Queue worker | Scales to backlog, releases Pods when queue empties | At-least-once semantics, idempotency, acknowledgements |
| Ephemeral CI runner | Isolated Pod per build/test | Privileged Docker-in-Docker limits, build caching, registry/network |
| GPU batch/inference | Allocates GPU types per Pod | Regional SKU availability, drivers, compatibility, GPU-hour cost |
| Self-managed stateful database | Avoids node ops, yet volume/zone/IO matter deeply | PVCs, data durability, failover, storage attach semantics |
| Node monitoring agent / mesh CNI | Difficult when relying on host namespaces/DaemonSets | Not all DaemonSets/`hostPath` mounts are supported |
| Ultra-low latency needing kernel tuning | Isolated runtime may not fit | No arbitrary host/kernel tuning; must benchmark |
| Many 24/7 background services | Lower O&M, yet aggregate hourly Pod price may be higher | Compare against ECS packing, savings plans, SLAs |

### 5.1. Minimum Dataset Before Deciding

Collect at least 7–14 days of metrics if the workload already exists:

- **RPS/QPS**, error rates, p50/p95/p99 latency, hourly and daily peaks.
- Per-container CPU/memory **usage, requests, and limits**; CPU throttling and OOM rates.
- Actual replica counts, idle periods, Pod **Pending** durations, and time-to-ready.
- Image size, image pull latency, pull/restart counts, and registry endpoints.
- Dependencies: RDS connections, Redis, OSS QPS, storage throughput, network latency.
- Daily Pod creations/deletions, Job runtimes, retries, sidecars/init containers.
- Current baseline spend across ECS, ACK management, SLB/ALB, NAT/EIP, NAS/OSS, logging, and registry.

**Decision criteria must be measurable**: e.g., "burst from 5 to 80 replicas within acceptable time, p95 latency under SLO, monthly spend within budget, and no reliance on disallowed host features."

## 6. Pod-Based Compute: Requests/Limits, Allocation Units, and Billing

In Kubernetes, **requests** drive scheduler placement while **limits** cap runtime consumption (CPU throttling or memory OOMKilled). On serverless runtimes, they also determine **allocated Pod specs and actual billing**.

### 6.1. How Resources Work in a Multi-Container Pod

Suppose a Pod runs a **Spring Boot API** plus a **log processor sidecar**:

| Container | CPU Request/Limit | Memory Request/Limit |
|---|---|---|
| app | 1 vCPU | 2 GiB |
| sidecar | 0.5 vCPU | 1 GiB |
| Concurrent total | 1.5 vCPU | 3 GiB |

One **ECI instance corresponds to one Pod** (app + sidecar combined), not one instance per container. Sizing a Pod requires summing **all concurrent containers**, with separate Kubernetes rules for init containers and Pod overhead. Never size solely for the app container while forgetting sidecars or init steps.

ECI supports two specification methods:

1. **By vCPU and memory:** Declared via `resources` or annotations. Unsupported sizes may be **rounded up**. For instance, per ECI docs in applicable regions, requesting 7 vCPU / 13 GiB can round up to 8 vCPU / 14 GiB; billing follows the allocated spec.
2. **By ECS instance type:** Pick a specific SKU when GPU or local disks are needed, billed at that instance type's rate.

Therefore, never assume a 1.5 vCPU / 3 GiB Pod is billed at exactly 1.5 vCPU / 3 GiB. Check valid spec tables, init container calculations, and **actual allocated specs**.

### 6.2. ECI Does Not Bill by Average CPU Usage

**ECI bills by allocated vCPU/GiB (or instance type) and billed duration**, not whether actual CPU usage was 10% or 90%. Per 2026 billing docs, billing is per second (settled hourly), starting when the runtime begins pulling images in the **Pending** phase and ending when the ECI lifecycle completes.

Consequences:

- Requesting 4 vCPU while averaging 0.3 vCPU is a reason to **right-size**, not automatic savings.
- Oversized images, slow registries, and long pulls increase startup billing.
- Completed Jobs stop compute billing, yet **NAT, EIP, disks, caches, SLS, NAS, and ALB** still accrue independent charges.
- A Deployment keeping two replicas 24/7 runs **two Pods continuously incurring charges**; "Pod-based compute" does not automatically mean scale-to-zero.

### 6.3. ECI Annotations and Spec Verification

In ACK Pro with virtual nodes, a Pod template can include:

~~~yaml
metadata:
  labels:
    alibabacloud.com/eci: "true"
  annotations:
    k8s.aliyun.com/eci-use-specs: "2-4Gi"
~~~

The label **`alibabacloud.com/eci: "true"`** targets ECI in a **hybrid ACK Managed cluster**. In legacy ACK Serverless clusters, workloads run on ECI by default without adding virtual nodes like ACK Pro. The annotation **`k8s.aliyun.com/eci-use-specs`** lets you specify up to five candidate specs in fallback order per documentation.

After Pod creation, inspect the actually allocated spec:

~~~bash
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

Look for **`k8s.aliyun.com/eci-instance-spec`** and the ECI instance ID in Pod metadata. The actually allocated spec—not merely the initial request—determines billing.

### 6.4. ACS Compute Classes and QoS

**ACS (Container Compute Service)** offers compute classes such as **general-purpose**, **performance-enhanced**, and **GPU** depending on region/support, alongside **default** and **best-effort** QoS. Per ACS Pod docs, billing sums **CPU/memory limits** across containers and rounds up to supported specs. Certain interfaces/controllers may equalize requests to limits; never apply ECI billing formulas blindly to ACS.

Example labels:

~~~yaml
metadata:
  labels:
    alibabacloud.com/acs: "true"
    alibabacloud.com/compute-class: "general-purpose"
    alibabacloud.com/compute-qos: "default"
~~~

When scheduling ACS on an **ACK Pro virtual node**, **`alibabacloud.com/acs: "true"`** selects ACS compute. In a **pure ACS cluster**, ACS is the default compute layer; select class/QoS per cluster docs.

- **Default QoS** suits services needing higher stability, though it does not replace application-level SLAs.
- **Best-effort QoS** suits retryable batch jobs; understand eviction/preemption semantics.
- **ACS GPU** may require separate allowlisting/enablement; verify quotas, regions, and availability.

**Do not confuse ACS Compute QoS with native Kubernetes QoS classes (`Guaranteed`/`Burstable`/`BestEffort`)** derived from requests/limits.

### 6.5. Sizing Checklist Table

| Signal | Risk | Remediation |
|---|---|---|
| Low memory limit | `OOMKilled`, restart loops | Measure peak RSS, JVM heap, and off-heap; raise appropriately |
| High CPU request | High cost even when idle | Right-size from p95 usage and load tests |
| Overly tight CPU limit | Throttling, latency spikes | Measure throttled time and adjust |
| Invalid ECI spec | Round-up charges or Pending | Check spec tables and `eci-instance-spec` |
| Heavy init container | Inflates effective Pod resources | Optimize init logic or move to separate Job |
| Always-on sidecars | Higher cost and lifecycle complexity | Keep only if needed, or use managed logging |
| Mismatched GPU SKU | Fails to schedule or wastes GPU | Select supported SKU and benchmark VRAM/throughput |
| No quota or budget | HPA scales Pods past budget | Set namespace ResourceQuota, `maxReplicas`, and alerts |

## 7. Placement in Hybrid Clusters: ECS Node or Virtual Node?

ACK Pro clusters combining ECS node pools and virtual nodes must clearly define **which workloads use traditional compute vs. serverless compute**. It is not random CPU balancing across nodes.

### 7.1. Direct Selection via Labels

- Add **`alibabacloud.com/eci: "true"`** in the Pod template to target ECI.
- Add **`alibabacloud.com/acs: "true"`** plus compute-class/QoS if ACS via virtual node is enabled.
- Alternatively use namespace labels, **`eci-profile`**, or ACK-supported schedulers for centralized control.

Per ACK docs, direct ECI labels carry high precedence and in certain configurations can **override native `nodeSelector`/affinity/topology spread intent**. Always verify actual scheduled nodes post-deploy rather than trusting manifests blindly.

### 7.2. Platform-Level `eci-profile`

**`eci-profile`** is a ConfigMap in **`kube-system`** used by ACK virtual nodes to match Pods by namespace/labels and inject spec, image cache, network, or ECI annotations. Updates affect **newly created Pods**; running Pods typically require rollout/recreation to pick up changes.

Only platform admins should modify `eci-profile` through change review. **Never apply an untested sample ConfigMap to production `kube-system`**, as it can redirect placement across many applications.

### 7.3. ECS-First, ECI-Burst Strategy

Example pattern:

- An ECS pool runs 4 steady `shop-api` Pods during off-peak hours.
- When load surges, HPA requests 16 Pods; hybrid scheduling routes the **12 overflow Pods onto ECI**.
- When load drops, HPA scales down per stabilization policies and surplus ECI Pods terminate.

Success prerequisites: sufficient **ALB healthy targets, vSwitch IPs, ECI/ACS quotas, RDS connection capacity**, image pulls, and HPA metrics. To implement proper ECS-first fallback, use **ACK Pro's official hybrid scheduling solution**; putting fixed ECI labels on every Pod forces **all Pods onto ECI**, rather than bursting only when ECS fills up.

## 8. Sample ECI Deployment in ACK Managed Pro

**Assumptions:** ACK Managed Pro has **ACK Virtual Node** installed, ECI is activated, namespace **`shop-lab`** exists, vSwitch/Security Groups are configured, and ACR holds the image with valid pull permissions.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-api-eci
  namespace: shop-lab
  labels:
    app: shop-api-eci
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: shop-api-eci
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: shop-api-eci
        alibabacloud.com/eci: "true"
      annotations:
        k8s.aliyun.com/eci-use-specs: "2-4Gi"
    spec:
      # Remove this block if using credential helper with another configuration.
      imagePullSecrets:
        - name: acr-pull
      containers:
        - name: shop-api
          # Replace with real registry/image before applying.
          image: REGISTRY_HOST/shop/shop-api:lab-001
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "2"
              memory: "4Gi"
            limits:
              cpu: "2"
              memory: "4Gi"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
~~~

This manifest is a **design example only**; do not deploy without replacing **REGISTRY_HOST**, image, credentials, app probes, quotas, and specs. In production, pin images by **digest** after CI checks; when using **`aliyun-acr-credential-helper`**, follow add-on guidelines rather than misconfiguring Secrets.

For Spring Boot, verify JVM heap/off-heap, Metaspace, thread stacks, TLS, sidecar memory, and overhead. Add a **`startupProbe`** if needed so liveness does not kill slow-starting Pods.

### 8.1. Deploy and Verify

~~~bash
# Create the namespace only in an authorized lab cluster.
kubectl create namespace shop-lab

# Registry credentials and networking already prepared.
kubectl apply -f shop-api-eci.yaml

kubectl -n shop-lab rollout status deployment/shop-api-eci --timeout=300s
kubectl -n shop-lab get pods -l app=shop-api-eci -o wide
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

Verify **NODE** is the expected virtual node, metadata carries **`eci-instance-spec`** and an ECI instance ID, Pod is **`Ready=True`**, the app reaches RDS/OSS, and no `ImagePullBackOff` or quota errors appear. If Pods stay Pending, read **Events** before blindly altering resources or IAM.

## 9. Sample ACS Pod Deployment in ACK Pro

When ACK Pro and add-ons support **ACS compute**, Pods can select the ACS runtime:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker-acs
  namespace: shop-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: report-worker-acs
  template:
    metadata:
      labels:
        app: report-worker-acs
        alibabacloud.com/acs: "true"
        alibabacloud.com/compute-class: "general-purpose"
        alibabacloud.com/compute-qos: "default"
    spec:
      containers:
        - name: worker
          image: REGISTRY_HOST/shop/report-worker:lab-001
          imagePullPolicy: IfNotPresent
          resources:
            requests:
              cpu: "1"
              memory: "2Gi"
            limits:
              cpu: "1"
              memory: "2Gi"
~~~

In a **pure ACS cluster**, you do not need labels switching Pods to ACS since ACS is the default compute provider; configure compute-class/QoS per cluster docs. Never assume ACS Pods bill at ECI unit prices or by usage. For ACS, total limits and spec rounding rules are critical.

### 9.1. Distinguishing Pod Requests from Billed Resources

Before finalizing cost estimates, check:

1. **Resource requests/limits in the Pod manifest.**
2. **Actual allocated spec and compute class** in product metadata/APIs.
3. **Billed seconds** from ECI/ACS billing records, not just app timestamps.
4. **Retry rate and image pull duration** on short jobs.
5. **Ancillary resource costs** such as NAT, ALB, data transfer, snapshots, and logs.

A Pod with a 4Gi memory limit using only 300Mi can still be billed at 4Gi; adjust specs to actual performance profiles to prevent waste.

## 10. HPA, CronHPA, VPA, and Scale-to-Zero Behavior

### 10.1. HPA Adjusting Replicas

Example HPA for **`shop-api-eci`**:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: shop-api-eci-hpa
  namespace: shop-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: shop-api-eci
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
    scaleUp:
      stabilizationWindowSeconds: 30
~~~

HPA requires a **working metrics pipeline**, and CPU utilization divides by CPU request; misconfigured requests cause erratic scaling. For Java APIs where CPU stays low while request queues spike, use custom metrics like **RPS/QPS, p95 response latency, or queue depth** instead of CPU alone.

### 10.2. Which Tool Fits Which Need?

| Tool | Adjusts | Example |
|---|---|---|
| HPA | Replica count | Scales 2 → 20 Pods when load rises |
| CronHPA | Replicas by schedule | Pre-scales before a flash sale |
| VPA | Recommends/updates per-Pod requests and limits | Tunes an app from 2Gi to 3Gi memory |
| Knative/KEDA (when supported) | Event/request scaling, can reach 0 | Queue worker runs only when messages arrive |
| CronJob | Spawns scheduled Jobs | Daily order reconciliation at 01:00 |
| Node autoscaler | ECS worker node count in ACK pools | Adds VMs when Pods are unschedulable |
| ECI/ACS virtual node | On-demand Pod compute | Absorbs bursts without pre-provisioning VMs |

VPA can trigger **Pod recreations** when resizing resources; never let VPA and HPA adjust CPU/memory simultaneously without resolving policy conflicts. **Standard HPA does not scale a serving Deployment from one replica down to zero**; scale-to-zero needs a supported controller and cold-start-tolerant apps.

### 10.3. CronJob: Releasing Runtime Upon Completion

Illustrative CronJob for reporting:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-report
  namespace: shop-lab
spec:
  schedule: "0 1 * * *"
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 1
  failedJobsHistoryLimit: 2
  jobTemplate:
    spec:
      backoffLimit: 2
      ttlSecondsAfterFinished: 86400
      activeDeadlineSeconds: 3600
      template:
        metadata:
          labels:
            app: report-job
            alibabacloud.com/eci: "true"
          annotations:
            k8s.aliyun.com/eci-use-specs: "1-2Gi"
        spec:
          restartPolicy: Never
          containers:
            - name: report
              image: REGISTRY_HOST/shop/daily-report:lab-001
              args: ["--report-date", "previous-day"]
              resources:
                requests:
                  cpu: "1"
                  memory: "2Gi"
                limits:
                  cpu: "1"
                  memory: "2Gi"
~~~

In **legacy ACK Serverless clusters**, ECI labels like in ACK Pro are unnecessary; in **ACS clusters**, use ACS compute class/QoS settings. Pay attention to **cluster/CronJob timezones**, deadlines, retries, and report data integrity. A Job marked `Succeeded` does not prove output integrity: verify via **OSS objects, DB transactions, or manifests** and enforce idempotency.

When ECI runs a Job, compute billing stops when the ECI lifecycle ends, yet the **Job object** persists until TTL cleanup and ancillary resources or OSS outputs continue accruing storage fees. Never treat `delete Job` as deleting business data.

## 11. Networking for Serverless Pods: VPC, vSwitch, Security Group, and Ingress

Having no managed nodes does not place Pods outside the VPC. ECI/ACS runtimes must reach **ACR to pull images**, reach **RDS/Redis/OSS** over permitted paths, and receive traffic from Services/Ingress. This is frequently where deployments stick in `Pending` or fail readiness when moving from ECS to Pod-based compute.

### 11.1. Network Topology

~~~mermaid
flowchart LR
    B["Browser"] --> ALB["Public ALB\nIngress / HTTPS"]
    ALB --> SVC["Kubernetes Service"]
    SVC --> P1["ECI / ACS Pod\nIP from vSwitch"]
    SVC --> P2["ECI / ACS Pod\nAnother AZ"]
    P1 --> RDS["RDS private"]
    P2 --> RDS
    P1 --> OSS["Appropriate OSS endpoint"]
    P2 --> OSS
    P1 --> ACR["ACR private registry"]
    P2 --> ACR
    P1 -. "Outbound if needed" .-> NAT["NAT Gateway / EIP"]
~~~

Verify each traffic direction:

| Flow | Prerequisites | Failure Symptoms |
|---|---|---|
| Pod → private ACR | VPC endpoint/DNS, pull permissions, Security Group/route | `ErrImagePull`, timeouts, unauthorized |
| Pod → public image/Internet | NAT Gateway/EIP or permitted outbound path | Image pull timeouts, DNS/connect errors |
| Pod → RDS/Redis | VPC route, SG/allowlist, DNS, credentials | Readiness failures, connection timeouts |
| Pod → OSS | Endpoint, RAM role/STS, networking | `403 AccessDenied` or timeouts |
| Client → app | Ingress, ALB, Service, targets, TLS | 502/503 or unroutable |
| Pod → SLS/metrics | Add-on/service endpoints and permissions | Missing logs/metrics despite Running Pod |
| ECI/ACS control plane → VPC | Available vSwitch IPs, quotas, policies | Pending Pods or instance launch failures |

**Never assign a public IP to every Pod** merely to pull images or reach RDS. Use private endpoints for ACR and controlled NAT for required Internet egress. When RDS enforces IP allowlists, check the **actual source CIDR and Security Group** of serverless Pods rather than assuming they share legacy ECS node IPs.

### 11.2. vSwitches and Multiple Availability Zones

When configuring an ECI profile or cluster, select vSwitches across multiple **Availability Zones** within a region for capacity and resilience. Keep in mind:

- Every Pod consumes an IP/network slot; **exhausting vSwitch IPs** breaks Pod creation even with ample CPU quota.
- Not every zone carries every ECI spec or ACS compute class.
- Cloud disks have zone and attach constraints; never treat a zone-A PVC as shareable in zone B without verification.
- RDS, NAS, ALB/Ingress, and policies must allow traffic from all selected zones.
- A `replicas=2` Deployment does not guarantee Pods land in two distinct zones unless supported placement rules are configured.

Verify multi-zone designs **empirically** using Pod metadata, zone labels/allocated specs, and safe fault injection rather than assuming multiple vSwitches equal automatic HA.

### 11.3. Service and Ingress

In ACK Serverless, **ClusterIP Services** work within documented limits. HTTP apps typically use **Ingress/ALB** or **LoadBalancer** Services with proper controllers and permissions. Key limitations on legacy ACK Serverless: **NodePort Services and `sessionAffinity` are unsupported** per product docs. Never design an API relying on `NodePort` on serverless Pods.

For sticky sessions, externalize state to Redis/session stores using secure cookies/tokens rather than expecting ECS-style `sessionAffinity`. With ALB, tune health checks, connection draining, and target registration speeds as HPA scales replicas.

## 12. Storage: Pod Exit Must Not Lose Critical Data

**Container writable layers and `emptyDir` are ephemeral.** When an ECI Pod/instance terminates, unpersisted local data disappears. For batch jobs, losing an instance mid-run wipes uncheckpointed local output.

| Storage | Intended For | Notes |
|---|---|---|
| Container writable layer / `emptyDir` | Temp files, per-run caches | Not a backup; lost on Pod deletion |
| Cloud disk PV/PVC | Block storage, low-latency IOPS data | Attachment, zone locality, access modes, CSI, disk lifecycle |
| NAS | Shared multi-Pod files, persistent files | NFS, mount permissions, capacity, and cost |
| OSS | Durable batch inputs/outputs, images, logs, artifacts | Object semantics; not a drop-in POSIX filesystem |
| RDS/Redis | Transactional state, sessions, metadata | Permissions, connection caps, consistency, backups |
| Managed SLS | Logs and request/Pod search | Retention policies and ingest/storage fees |

### 12.1. CSI Support by Storage Type

ACK Serverless CSI documentation lists:

- **Cloud disk:** Static and dynamic provisioning supported under compatible plugin/cluster conditions.
- **NAS:** Static/dynamic per CSI capabilities and supported configurations.
- **OSS:** Typically **static PV/PVC**; dynamic provisioning like disks is not supported in ACK Serverless docs.
- Dynamic disks require the right **CSI provisioner**; never assume every cluster ships all components preinstalled.

**OSS mounted via `ossfs`/FUSE does not provide full POSIX semantics.** For random writes, complex `mmap`, or databases, use block disks, NAS, or managed databases; for object outputs, calling the OSS SDK PUT/GET APIs directly is often simpler and more reliable than mounting.

### 12.2. Can StatefulSets Run on ECI/ACS?

ECI supports standard Kubernetes controllers including **StatefulSet** per integration docs, yet API support **alone does not make a production stateful system suitable**. Verify:

- PVCs/StorageClasses and disk types/zones reattach reliably across Pod recreations.
- Multi-AZ failover behavior, mount permissions, and attach/detach latency.
- Pod identities, service discovery, and local disk needs.
- IOPS, WAL/`fsync`/consistency, and backup/restore needs.
- Whether the stateful app tolerates Pod preemption, restarts, or zone shifts.

For standard business databases, prefer **ApsaraDB RDS** or managed services rather than self-hosting databases on ephemeral serverless Pods without strong justification.

## 13. Kubernetes Limitations to Check Before Migrating Workloads

ACK Serverless is Kubernetes-compatible, yet features requiring deep host access may be restricted:

| Feature / Requirement | ECI-Based ACK Serverless | Recommended Handling |
|---|---|---|
| **DaemonSet** | Unsupported per ACK Serverless docs | Use sidecars/managed logging or keep ECS nodes |
| **`hostPath`** | Disallowed | Use PVCs, NAS, or OSS instead of host paths |
| **`hostNetwork`** | Unsupported | Use Pod networking and Services |
| **Privileged containers** | Unsupported by default (conditional exceptions exist) | Drop special privileges; use minimal capabilities |
| **NodePort Service** | Unsupported | Use LoadBalancer/Ingress/ALB |
| **`sessionAffinity`** | Unsupported | External session store, stateless app |
| **Host SSH / node agents** | No node shell like ECS | `kubectl`, logs, managed telemetry |
| **Custom CNI / kernel modules** | Strictly restricted in managed runtime | Keep workload on ECS nodes |
| **GPU / local disk / Arm** | Requires matching instance type/region support | Pick supported specs and benchmark |
| **Dynamic OSS PVC** | Not dynamic like disk/NAS in ACK Serverless CSI | Static PV or OSS SDK |
| **Private ACR pull** | Requires permissions/credential helper and networking | Keep repo private; verify pull path from runtime |

**Distinguish product limits carefully:** this matrix reflects **ACK Serverless/ECI** limits; **ACS clusters** maintain their own capability matrix across versions and compute classes. Never assume ACS lacks a feature solely because legacy ACK Serverless lacked it. Always audit workloads using `privileged`, `hostPath`, DaemonSets, storage plugins, and ingress controllers before migrating.

### 13.1. PDB, Rollouts, and Pod Readiness

A Deployment with `replicas=3` and proper `readinessProbe` keeps unready Pods out of Service traffic, yet cannot guarantee zero downtime if ECI/ACS quotas run out or image pulls fail.

- **RollingUpdate `maxSurge`/`maxUnavailable`** governs replica replacement pacing during image updates.
- **PodDisruptionBudget** protects against voluntary disruptions, not runtime crashes or preemptions.
- **`readinessProbe`** should verify true serving readiness, not just an open TCP port.
- **`livenessProbe`** should avoid checking transient external dependencies that could trigger cluster-wide restart loops.
- **`terminationGracePeriodSeconds`** and graceful shutdown must align with ALB connection draining and request durations.

In ACK Serverless, new Pods may face image pull and sandbox provisioning latency; `maxUnavailable=0` minimizes disruption, provided **enough quota and budget exist for `maxSurge`**.

## 14. Pod Startup Speed: Why "Scaling in Seconds" Is Not a Default SLO

End-to-end readiness time for a serverless Pod spans several stages:

\[
T_{\mathrm{ready}} =
T_{\mathrm{schedule}} +
T_{\mathrm{provision}} +
T_{\mathrm{image}} +
T_{\mathrm{init}} +
T_{\mathrm{application}} +
T_{\mathrm{probe}}
\]

- **Schedule:** Kubernetes assigns placement and resources.
- **Provision:** ECI/ACS prepares the sandbox, networking/IP, and volumes.
- **Image:** Pulls OCI layers or attaches an ImageCache.
- **Init:** Runs init containers, bootstrap, and secret loading.
- **Application:** Starts JVM, loads config, opens RDS pools, warms caches.
- **Probe:** Readiness passes and Service/ALB registers targets.

Even if the platform spawns sandboxes quickly, a **2 GiB image over slow ACR or a 90-second JVM warm-up** delays user readiness. Measure **Pod creation → Ready → serving traffic**, not just API accept or `Pending` → `Running`.

### 14.1. ECI ImageCache

**ImageCache** pre-caches OCI image layers in snapshots for faster ECI Pod startup. Per 2026 docs:

- Automatic image cache matching/creation is supported via annotations.
- Manual ImageCaches can be created and pinned by ID to speed up large Pod scale-outs.
- Annotations apply only to **newly created Pods**; editing running Pods does not re-pull.
- Manual ImageCaches incur **snapshot/temp resource creation and storage charges**; automatic caches follow separate billing rules.
- **ImageCache does not accelerate JVM or DB warm-up.**

Example annotation (when feature is enabled):

~~~yaml
metadata:
  annotations:
    k8s.aliyun.com/eci-auto-imc: "true"
~~~

Check add-ons/CRDs, cache status, pricing, and ACR permissions before enabling in production. Avoid accumulating thousands of large ImageCaches without a retention policy.

### 14.2. Startup Benchmarking

To evaluate serverless latency, test **cold Pods without cache** and **warm Pods with ImageCache**:

| Stage | Milestone |
|---|---|
| Submit deployment/scale | Request timestamp |
| Scheduled | `PodScheduled` condition |
| Image pull started/completed | Kubernetes Events / container runtime |
| Containers started | `ContainerStarted` |
| Ready | `Ready` condition |
| ALB target healthy | LB health status |
| Client request succeeds | End-to-end HTTP smoke test |

Repeat during normal and peak hours; compare p50/p95, concurrent Pod bursts, network/ACR bottlenecks, and multi-zone behavior. Never extrapolate one small lab measurement to claim every traffic peak scales in identical seconds.

## 15. Security, Permissions, and Shared Responsibility

Serverless eliminates host OS patching, not application security, Kubernetes RBAC, or secret hygiene.

### 15.1. Four IAM and Network Layers

1. **Alibaba Cloud RAM / service-linked roles:** Grants ACK/ECI/ACS rights to provision compute, use VPCs, pull from ACR, and integrate cloud services.
2. **Kubernetes RBAC:** Controls who creates/edits Pods, Deployments, HPAs, ConfigMaps, and Secrets per namespace.
3. **Workload identity (RAM role for Pod/ServiceAccount):** Grants least-privilege `GetObject`/`PutObject` or RDS/cloud permissions per workload; prefer RRSA/STS over long-lived AccessKeys.
4. **NetworkPolicies / Security Groups:** Restricts east-west traffic, egress, and Pod → RDS/OSS/ACR paths to required ports.

A successfully scheduled Pod **does not prove** it has OSS permissions. Conversely, a Pod with the right RAM role still cannot reach RDS if a Security Group or route blocks it.

### 15.2. Protecting Images and Secrets

- Use **private ACR repositories**, sign/scan images, and pin digests instead of `:latest`.
- **`imagePullSecrets`** only authenticate registry pulls; if using the credential helper, follow its exact prerequisites.
- Never embed credentials in image layers, Dockerfiles, public ConfigMaps, or submission environment vars.
- For Kubernetes Secrets, Base64 is encoding, not encryption; enforce RBAC and at-rest KMS encryption where supported.
- Never grant `privileged` or `hostPath` just for logging; use **SLS/sidecars** suited to serverless.

### 15.3. Quotas and Preventing Runaway Bills

Implement guardrails:

- **ResourceQuota/LimitRange** per namespace to bound Pod counts and total CPU/memory.
- **HPA `maxReplicas`**, CronJob `concurrencyPolicy`, and `activeDeadlineSeconds`.
- ECI/ACS **account/region quotas**, vSwitch free IPs, and instance type stock checks.
- **Budget alerts**, owner/cost-center tags/labels, and per-product billing exports.
- Alerts on queue retry storms or continuous `CrashLoopBackOff` Pod churn.
- Avoid dev jobs with aggressive `imagePullPolicy`, infinite retries, or CrashLoops generating excessive pulls/logs/spend.

A Kubernetes CPU quota alone does not cap **NAT, data transfer, load balancers, image caches, or storage bills**; monitor those independently with quotas and alerts.

## 16. Cost Model: Per-Second Pods vs. ECS Node Pools

Avoiding idle ECS capacity makes Pod-based compute attractive for spiky workloads, yet **paying per Pod is not always cheaper for flat baseline load**. Evaluate **compute, control plane, networking, storage, registry, logs, and operational labor** separately.

### 16.1. Reference Formulas

For ECI Pods billed by vCPU/memory:

\[
C_{\mathrm{ECI\ compute}}
=\sum_i \left(v_i \cdot P_v+m_i \cdot P_m\right)t_i
\]

Where:

- \(v_i\): vCPUs actually allocated to Pod \(i\).
- \(m_i\): GiB RAM actually allocated.
- \(P_v\), \(P_m\): per-second unit prices for the region and billing plan.
- \(t_i\): billed duration of Pod \(i\), covering billed states per ECI rules.
- If selecting a specific **ECS instance type**, replace with **instance type unit price × duration** rather than adding generic vCPU/RAM rates.

For an ECS node pool:

\[
C_{\mathrm{ECS\ compute}}
=\sum_j P_{\mathrm{node},j}\times T_{\mathrm{billed},j}
\]

For ACS Pods, apply **ACS unit pricing by compute class/QoS and rounded limit specs**. Never substitute ECI rates \(P_v, P_m\) mechanically for ACS, as product tiers differ.

Total cost adds shared/ancillary layers:

\[
C_{\mathrm{overall}}=C_{\mathrm{compute}}+
C_{\mathrm{cluster}}+
C_{\mathrm{SLB/ALB}}+
C_{\mathrm{NAT/EIP/data}}+
C_{\mathrm{NAS/OSS/disk}}+
C_{\mathrm{SLS/monitoring/cache}}
\]

### 16.2. Quantitative Example (Purely Hypothetical)

Suppose an app needs **20 Pods**, each ~0.5 vCPU / 1 GiB, and a benchmarked ECS pool of **4 nodes** handles all 20 Pods plus Kubernetes overhead. Illustrative prices:

- Selected serverless Pod rate: **0.02 USD/hour**.
- One ECS node rate: **0.09 USD/hour**.
- 30-day month; **excluding** control plane, storage, network, discounts, and ops labor to isolate raw compute.

| Scenario | Serverless Pod Compute | 4-Node Always-On ECS Pool | Observation |
|---|---:|---:|---|
| 20 Pods running 1 hr/day | 20 × 0.02 × 1 = **0.40 USD/day** | 4 × 0.09 × 24 = **8.64 USD/day** | Pod-based wins strongly without steady baseline |
| 20 Pods running 12 hrs/day | **4.80 USD/day** | **8.64 USD/day** | Pod-based still cheaper if Pods scale to 0 off-hours |
| 20 Pods running 24 hrs/day | **9.60 USD/day** | **8.64 USD/day** | ECS can be cheaper for compute with tight packing |
| 20 Pods running 1 hr/day × 30 days | **12.00 USD/month** | **259.20 USD/month** | Excludes other cloud service fees |
| 20 Pods running 24 hrs/day × 30 days | **288.00 USD/month** | **259.20 USD/month** | Must still factor in node ops, control plane, extras |

**These are exercise figures, not Alibaba Cloud pricing.** The table assumes serverless Pods genuinely terminate/scale to 0 when idle, ECS stays on 24/7, all Pods share one spec, and zero packing fragmentation occurs. If baseline replicas run all day or if ECS uses cluster autoscaling to shut off idle nodes, recalculate accordingly.

Compute break-even duty cycle for 20 concurrent Pods in this hypothetical model:

\[
\text{Break-even Pod active fraction}
\approx \frac{4\times 0.09}{20\times 0.02}=90\%
\]

This is solely a **compute cost** break-even assuming dense packing onto 4 ECS nodes, not a universal threshold.

### 16.3. Actual Pricing and Billing Rules to Verify

Per Alibaba Cloud 2026 docs:

- **ECI:** Billed per second based on allocated vCPU/RAM or ECS instance type; settled hourly.
- **ACK Serverless Basic:** Charges apply for underlying cloud services consumed per current policy.
- **ACK Serverless Pro:** Cluster management fee is noted as **waived during public preview** in March 2026 docs; do not assume it stays free indefinitely.
- **ACS:** No cluster management fee per current product intro; Pod compute billed per second by compute class and QoS.
- **ACK Managed Pro:** Incurs cluster management fees plus ECS nodes and cloud services per active pricing.

Prices, discounts, quotas, and regional availability change. Production decisions must pull real rates from **Billing/Cost Center for your exact account setup**, never hypothetical exercise numbers.

### 16.4. Measuring Cost per Business Outcome

In batch workloads, optimizing billed seconds alone backfires if retries multiply:

\[
C_{\mathrm{per\ success}}=
\frac{C_{\mathrm{compute}}+C_{\mathrm{network/storage}}+C_{\mathrm{retry}}}{N_{\mathrm{jobs\ succeeded\ and\ verified}}}
\]

For instance, cutting per-Pod cost by 30% via BestEffort QoS while suffering 50% more eviction retries worsens net efficiency. For APIs, track **cost per 1,000 successful requests** within latency SLOs, not just raw cost per Pod.

## 17. Monitoring and Operating Serverless Pods

### 17.1. Key Observability Signals

| Layer | Metrics / Events | Trouble Indicators |
|---|---|---|
| Control plane | Pending Pods, scheduler latency, API errors | Pods failing to schedule or mass creation errors |
| ECI/ACS runtime | Allocated specs, instance create/start, quota failures | Exhausted stock, unsupported type/region |
| Lifecycle | Pending→Running→Ready duration, restarts | Slow cold starts, readiness failures |
| CPU/memory | Usage vs. limits, throttling, `OOMKilled` | Over- or under-sizing |
| Autoscaling | HPA desired/current replicas, missing metrics | Failing to scale with load or runaway scaling |
| Network | Free vSwitch IPs, SG/VPC DNS, EIP/NAT | Pods lack IPs or cannot reach DB/registry |
| Registry | ACR pull success, ImageCache hit/miss | Rising startup times, `ErrImagePull` |
| Storage | PVC Pending/attach latency, NAS IOPS | Mount failures or job data loss |
| Business | RPS, p95/p99, queue age, success/failure | Approaching SLO or deadline breaches |
| Cost | Pod billed seconds, allocated specs, ancillary fees | Spend diverging from forecast |

Use **CloudMonitor, SLS, Managed Service for Prometheus/ARMS** where supported by your tier, combined with Kubernetes Events and app metrics. Never assume node-exporter-style host metrics work identically to ECS worker nodes: ECI/ACS are managed runtimes with different metric collection paths.

### 17.2. Read-Only Diagnostic Commands

~~~bash
# Read-only, on the right cluster and authorized namespace.
kubectl config current-context
kubectl -n shop-lab get deploy,hpa,job,cronjob,pods -o wide
kubectl -n shop-lab get events --sort-by=.lastTimestamp
kubectl -n shop-lab describe pod <POD_NAME>
kubectl -n shop-lab logs <POD_NAME> -c shop-api --tail=100
kubectl -n shop-lab get pod <POD_NAME> -o yaml
kubectl -n shop-lab describe hpa shop-api-eci-hpa
~~~

When a Pod is Pending without any started container, **`kubectl logs`** returns nothing; inspect **Events/`describe`** and ECI/ACS instance status instead. A `Running` Pod can still be unready; inspect readiness conditions, health checks, and smoke tests.

### 17.3. Troubleshooting Matrix

| Symptom | Causes to Check | Remediation |
|---|---|---|
| Pod Pending, no ECI instance | ECI not activated, missing virtual-node add-on or RAM role | Verify cluster type, add-on, activation, and role |
| Pod Pending due to capacity | ECI/ACS quota, out-of-stock spec, region/zone | Check Events, requested spec, approved fallback types/zones |
| Pod Pending due to network | Exhausted vSwitch IPs, subnet/SG/VPC mismatch | Check available IPs, routes, and `eci-profile` |
| `ErrImagePull`/`ImagePullBackOff` | ACR hostname, credentials, registry ACL, NAT | Check exact image ref, IAM, DNS, and egress path |
| `FailedMount`/PVC Pending | StorageClass, CSI provisioner, disk zone, NAS permissions | Inspect PVC/PV Events and storage dependencies |
| Running yet `Readiness=False` | App still warming, DB/OSS unreachable, bad secrets | Check probes, app logs, network dependencies |
| `OOMKilled` | Memory limits too tight or large JVM heap/caches | Measure peak memory; tune limits and JVM flags |
| HPA not adding Pods | Missing Metrics API, bad CPU requests, quota/max cap | `describe hpa`, metrics pipeline, `maxReplicas`, quotas |
| HPA desired rises yet Ready lags | Image pull, ECI launch time, warm-up, ALB targets | Profile each startup stage; consider ImageCache |
| Job completes yet output missing | Early worker ACK, retry race, uncommitted object | Check manifests/checksums/idempotency |
| Scale-in drops live requests | Missing graceful shutdown/connection drain | Readiness, `preStop`, termination grace, ALB draining |
| 503 during flash sale | Too few ready baselines or RDS connection storm | Maintain baseline, warm-up, cap DB pools, pre-scale |
| High cost despite low traffic | Inflated requests/limits, high `minReplicas`, sidecars, retries | Right-size, audit billed specs, trim always-on Pods |
| Bills continue when Pods=0 | NAT/ALB/NAS/SLS/registry/disks/cluster fees | Audit billing line items per service |
| Error attaching daemon agent | Serverless runtime blocks DaemonSets/host access | Switch to sidecars/managed logging or move to ECS |

### 17.4. Investigation Order

1. Confirm **cluster type** (ACK Serverless, ACK Pro, ACS), region, namespace, and ownership.
2. Inspect **desired spec, labels, annotations, and Virtual Node status**.
3. Check Kubernetes **Events and Pod lifecycle**, comparing against ECI/ACS allocated specs, quotas, and VPCs.
4. Check **image, credentials, DNS**, then **volume mounts**.
5. Inspect **application logs, readiness/liveness, and RDS/OSS**.
6. Correlate **request rate, HPA metrics, and healthy backend counts**.
7. Review **billable seconds, Pod size, NAT/ALB/storage** for cost anomalies.
8. Fix one root cause, recreate Pods if needed, and re-measure; never alter IAM, resources, and networking blindly at once.

## 18. Operations Runbook and Migrating Between Models

### 18.1. Pre-Migration Assessment

Before moving an app from ECS nodes to ACS/ECI:

| Question | Required Evidence |
|---|---|
| Does it need `hostNetwork`, `privileged`, `hostPath`, or DaemonSets? | Pod manifests, DaemonSet inventory, `securityContext` |
| Does storage persist outside the Pod? | PVC/CSI/NAS/OSS/RDS and restore tests |
| Are x86/Arm, GPU, and container images supported? | Image architecture, GPU types, drivers |
| Does the VPC have sufficient IPs and routes? | vSwitch IPs, SGs, NAT, ACR/RDS reachability |
| Are Pod requests/limits accurately measured? | p95 usage, OOM history, load tests |
| Is end-to-end startup latency known? | Cold/warm Pod timings |
| Are graceful shutdown and idempotency implemented? | Integration tests and runbooks |
| Are IAM/registry credentials Pod-scoped? | RAM roles, RBAC, ACR pull tests |
| Are budgets, quotas, and guardrails approved? | Cost estimates, max replicas, ResourceQuotas |
| Is rollback viable? | Known-good digest, ECS node capacity, DB migrations |

### 18.2. Three Migration Strategies

**A. Existing legacy ACK Serverless cluster:** Continue operating within limits, keep Kubernetes components updated per guidance, and evaluate migrating to an **ACS cluster** for newer capabilities. Never tear down the old cluster before migrating storage, ingress, secrets, service discovery, and workloads.

**B. Existing ACK Pro ECS node pools:** Install **ACK Virtual Node**, verify networking, ECI activation, and quotas, run a canary workload on ECI/ACS, and compare metrics and costs before shifting larger batch/burst workloads. Retain a steady ECS baseline if economical.

**C. Fresh serverless cluster:** Provision an **ACS cluster** with VPC/ACLs/observability, validate in staging across compute classes/QoS/limits, ALB/Ingress, CSI, IAM, and backups prior to production. Only use legacy ACK Serverless if your account remains eligible per announcement.

### 18.3. Canary and Rollback

~~~mermaid
flowchart TD
    BASE["Healthy ECS/ACK\nbaseline"] --> VERIFY["Verify IAM, images,\nnetwork, storage, cost"]
    VERIFY --> CANARY["Shift partial workload to ECI/ACS"]
    CANARY --> CHECK{"Ready, latency, errors,\ncost & data OK?"}
    CHECK -->|No| ROLL["Shift traffic back to ECS/ACK baseline\nand investigate"]
    CHECK -->|Yes| GROW["Increase serverless share gradually"]
    GROW --> MON["Monitor through at least one peak cycle"]
    MON --> DECISION{"Meets SLO & budget?"}
    DECISION -->|No| ROLL
    DECISION -->|Yes| ACCEPT["Adopt architecture\nand update runbook"]
~~~

**Rollback across clusters or runtimes is more than `kubectl rollout undo`.** Ensure traffic can revert to old backends, endpoints restore cleanly, DB/data schemas stay compatible, and old image digests remain pullable. Any migration changing storage or schemas needs dedicated consistency/dual-write/cutover plans.

### 18.4. When Should You Keep ECS Nodes?

Keeping ECS nodes makes sense when:

- Workloads run steadily 24/7 and Pod-based compute costs more even after factoring in O&M.
- Workloads require DaemonSets, privileged containers, host networking, or specialized drivers.
- Topologies, GPUs, local disks, or instance families unsupported by serverless are needed.
- Strict node-level security, custom kernels, or device plugins are required.
- Multi-tenant capacity planning and node packing are already well optimized.
- Target regions/zones lack sufficient ECI/ACS quotas or compute classes.

The goal is never "maximum serverless": the goal is **meeting SLOs with least privilege and lower total operational/financial complexity**.

## 19. Decision Matrix and Alibaba Cloud Scenarios

### 19.1. Weighted Scoring Matrix

A platform team can score options across 5 criteria (1–5 scale, higher is better):

| Criterion | Suggested Weight | Required Evidence |
|---|---:|---|
| Meets SLA/SLO and availability | 30% | p95 SLOs, recovery tests, replica dispersion |
| Total cost | 25% | Real resource prices, uptime, duty cycle, ancillary fees |
| Operability and migration effort | 20% | Components managed, runbooks, on-call load |
| Kubernetes compatibility and security | 15% | Feature matrix, least privilege, secret hygiene |
| Pod startup speed and elasticity | 10% | Cold/warm load tests, quotas, scale-out latency |

An option scoring 5 on cost yet 1 on security/compatibility because it needs `hostPath` must fail hard gates regardless of weighted average. Enforce **hard gates** for security, data, SLAs, regions, and required features **before** scoring. This table is an internal decision aid, not an official Alibaba Cloud standard.

### 19.2. Case A — Always-On Spring Boot APIs

**Scenario:** Three Spring Boot microservices run 24/7 with peak traffic at 2× average and RDS persistence. Each keeps minimum replicas for HA.

Options to compare:

- **ACK Pro + ECS node pools:** Optimizes bin-packing, savings plans, and experienced node ops.
- **ACS cluster:** Minimizes O&M with per-Pod class sizing; verify 24/7 replica costs.
- **ACK Pro + ECI burst:** Steady baseline on ECS; flash-sale peaks scale onto ECI via HPA and quotas.

Pick based on **p95 latency, scaling readiness, cost per 1,000 successful requests, and recovery resilience**, not fewest VMs.

### 19.3. Case B — Batch Image Processing from OSS

**Scenario:** 50,000 images arrive in OSS nightly; workers run ~1 hour and exit, needing no custom node daemons.

Viable design:

1. Manifests carry object keys, version/checksum, and job IDs.
2. Kubernetes Jobs or workflow orchestration shard the batch.
3. Run Pods on **ECI/ACS** with benchmarked requests/limits.
4. Ack tasks only after verifying OSS outputs; design retries/idempotency for Pod loss.
5. Cap `parallelism` and quotas so workers don't overwhelm OSS GET/PUT limits.
6. Compute billing stops on Job completion; retain outputs and logs per policy.

Here **Pod-based compute excels** by eliminating overnight idle nodes. Still, if image pulls take 4 minutes for a 10-second task, startup dominates; **batch larger shards or enable ImageCache**.

### 19.4. Case C — DaemonSet-Dependent Workload

**Scenario:** A team requires a kernel-level security agent on every worker writing to `hostPath`. On ACK Serverless ECI, these features are generally unsupported.

Options:

- Keep the workload on **ACK Pro / ECS nodes** that support it.
- Replace the security/telemetry daemon with a **managed service or sidecar** if compliant.
- If considering ACS, verify the latest ACS capability matrix rather than assuming legacy ECI limits apply.
- Never disable security agents or grant `privileged` recklessly just to cut costs.

### 19.5. Case D — Multi-Zone Resilience Against a Zone Outage

**Scenario:** An app must keep at least two healthy backends if one zone loses connectivity.

Checks:

- Are multiple vSwitches across distinct zones configured with **free IPs** and ECI/ACS capacity?
- Does the scheduler actually spread Pods across zones using supported constraints?
- Do ALB/Ingress health checks route cleanly to surviving backends?
- Is the storage/data layer multi-zone available and consistent?
- Can HPA replace lost Pods quickly enough post-failure?
- Does the budget cover holding **baseline replicas** and surge capacity?

**Takeaway:** Serverless does not remove HA requirements at the database or network layers. Use multi-zone infrastructure and measured failover drills to validate RTO/RPO.

## 20. Hands-On Lab: Evaluating ECI/ACS Pods in a Lab Environment

**Objective:** Compare deploying a sample app on ECS nodes vs. Pod-based compute, recording scheduling, autoscaling, startup latency, resources, and billing behavior. This lab **does not require creating a legacy ACK Serverless cluster**, respecting the February 17, 2025 restriction.

### 20.1. Lab Prerequisites and Tracks

Choose one available track:

- **Track A — Existing ACK Managed Pro:** Platform admin enables **ACK Virtual Node** and ECI (or ACS) compute, with a dedicated lab namespace and budget.
- **Track B — Authorized ACS Cluster:** Use an ACS cluster with `general-purpose` compute class and `default` QoS per docs, adapting labels and manifests to the cluster type.
- If lacking an account, permissions, or budget, complete a **paper design lab** using YAML and hypothetical measurements; **do not purchase VMs or clusters solely for illustration**.

Never use a production account holding real data. Modify only resources in the **assigned lab namespace**; never edit cluster-wide `eci-profile` unless explicitly tasked.

### Part A — Cluster and Platform Inventory

1. Verify cluster type, version, region, owner, permissions, budget, and whether ACK Serverless creation restrictions apply.
2. Inspect compute options: ECS node pools, virtual node add-on, ECI/ACS activation, allowed vSwitches, and free IPs.
3. Record assigned ACR repository and pull method (`imagePullSecrets` or valid credential helper).
4. Test network connectivity from Pods to test ACR/RDS/OSS endpoints and verify Security Groups.
5. Create the lab namespace and apply a ResourceQuota capping total CPU, RAM, and Pods.

Illustrative lab **ResourceQuota** (apply only in the lab):

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-compute-quota
  namespace: shop-lab
spec:
  hard:
    requests.cpu: "20"
    requests.memory: "40Gi"
    limits.cpu: "20"
    limits.memory: "40Gi"
    pods: "20"
~~~

In practice, Kubernetes quotas do not replace **ECI/ACS account quotas and VPC IP capacity**; choose smaller numbers matching your budget. Create the namespace before applying the ResourceQuota.

### Part B — Deploy Both Variants

1. **ECS baseline:** Deploy the sample Deployment onto a designated ECS node pool with two replicas and measured requests/limits.
2. **ECI variant:** Use the Section 8 template if ACK Pro/ECI is supported, keeping identical image, code, requests, and probes.
3. **ACS variant:** If ACS runtime is available, use Section 9 with matching class/QoS; never compare unequal resource specs and call it a fair benchmark.
4. Inspect each Pod's node, annotations, allocated spec, and Pending/Ready timestamps.
5. Run HTTP/business smoke tests and confirm RDS/OSS connectivity.

Read-only inspection commands:

~~~bash
kubectl config current-context
kubectl -n shop-lab get pods -o wide
kubectl -n shop-lab describe deploy shop-api-eci
kubectl -n shop-lab get events --sort-by=.lastTimestamp
kubectl -n shop-lab get pod <POD_NAME> -o yaml
~~~

**Evidence:** Redacted YAML, ECI/ACS allocated specs, time-to-ready, and Ready/NotReady conditions. Never submit kubeconfigs, RAM AccessKeys, registry passwords, or full environment secrets.

### Part C — Test Scaling

1. Configure a small budgeted HPA (e.g., **min 2, max 5**).
2. Send sandbox HTTP load to the test endpoint; never target production domains.
3. Record timestamps when `desiredReplicas` rises, new Pods appear, Pending→Ready completes, and ALB marks targets healthy.
4. Stop load and observe HPA scaling down after the stabilization window.
5. Sum allocated vCPU/GiB across baseline and surge Pods and check against quotas.
6. If HPA fails to scale, inspect metrics availability and CPU requests before altering resources.

**Never run unbounded stress scripts** or spawn thousands of Pods. Measuring 2→5 Pods demonstrates mechanics without implying production scale guarantees.

### Part D — Run a Short Batch Job

1. Run a batch Job processing a few hundred synthetic OSS lab objects or simulated compute.
2. Record **time-to-ready**, container runtime, and Job `Succeeded` timestamp.
3. Verify OSS output files, counts, and checksums.
4. Retry one task in a controlled test to prove idempotency.
5. Inspect Pod state post-completion and ECI/ACS billed duration (if available).
6. If using ImageCache, measure one cold run and one warm run, noting any cache charges.

### Part E — Safe Negative Testing

| Lab Case | Expected Outcome | Evidence |
|---|---|---|
| Wrong image tag | `ErrImagePull`/manifest not found | Pod Events |
| Unauthorized private image | 401/403, `ImagePullBackOff` | Auth failure (never make repo public) |
| HPA missing metrics | Fails to scale as expected | `describe hpa` / metrics API |
| Tiny memory limit | `OOMKilled` or app crash | Container status, logs |
| Wrong StorageClass/zone PVC | Pending/`FailedMount` | PVC Events |
| Pod quota below desired | Excess Pods Pending/rejected | ResourceQuota and Events |
| Broken startup/readiness probe | Pod Running yet NotReady | Readiness/liveness events |

Never inject intentional faults onto shared or production workloads. Restore configurations after each test and confirm Pods/Services recover before moving on.

### Part F — Cost Summary and Cleanup

1. Record Pod counts, allocated specs, billed seconds, and actual regional rates if visible in Billing Console.
2. Separate ACK/ACS/ECI charges from ALB, NAT/EIP, ACR, OSS, NAS, and SLS.
3. Compute cost per 1,000 HTTP requests or per 100 successful batch outputs.
4. Scale lab Deployments to 0, stop load generators, and delete lab Jobs/HPAs/Deployments.
5. Remove any Service/Ingress/ALB created exclusively for the lab; never delete shared load balancers.
6. Clean up synthetic test data, PVCs, disks, and unused ImageCaches per retention rules.
7. Delete the lab namespace only after confirming no one else's resources remain. On shared clusters, **never delete organizational clusters, `eci-profile`, virtual nodes, or RAM roles**.
8. Reconcile bills after hourly settlement and note any lingering charged resources.

**Pass criteria:** Deliver a side-by-side ECI/ACS/ECS comparison for identical workload specs, explain why Pods landed on their runtimes, report measured time-to-ready, HPA/Job behavior, cost modeling, and a completed cleanup checklist.

## 21. Self-Assessment Questions

1. How do ACK Serverless clusters and ECS-backed ACK Managed Pro differ in operational responsibility?
2. Since February 17, 2025, which paths should new users evaluate instead of creating ACK Serverless clusters?
3. How does an ECI instance relate to a Pod containing two containers?
4. Is a virtual node a real ECS host or a managed compute integration layer into Kubernetes?
5. What does HPA adjust? What does a node autoscaler adjust?
6. Why does 10% CPU utilization not reduce an ECI bill to 10%?
7. What are the two primary ECI specification/billing selection models?
8. Why should you inspect the **`eci-instance-spec`** annotation after Pod creation?
9. What concepts does ACS use for resource accounting, and why must limits and QoS be checked?
10. Why does adding fixed ECI labels to every Pod fail to implement ECS-first fallback?
11. What conditions can leave an ECI Pod Pending even with valid Pod YAML?
12. Can serverless Pods use DaemonSets, `hostNetwork`, and `hostPath` the same way ECS nodes do?
13. Can an OSS mount replace transactional block storage in every scenario?
14. Why do multiple vSwitches alone not guarantee Pods spread across multiple zones?
15. Which stage of Pod readiness time does ImageCache optimize?
16. Does standard HPA automatically perform scale-to-zero?
17. What happens to output written to `emptyDir` when a Job Pod finishes and gets deleted?
18. Why can 503 errors occur even as HPA `desiredReplicas` increases?
19. Which charges persist even after all ECI Pods are deleted?
20. When a workload requires DaemonSets or privileged containers, which architectures fit?
21. For a 24/7 steady workload, why can an ECS node pool be cheaper than Pod-based compute?
22. What is needed to roll back an application safely from ACS/ECI to an ECS baseline?

**Answer guide:** (1) Operations teams size/patch/scale ECS nodes, whereas serverless removes node management; (2) ACS clusters or ACK Managed Pro hybrid serverless; (3) One ECI instance hosts one multi-container Pod; (4) A Virtual Kubelet/runtime integration layer; (5) Replicas vs. ECS worker nodes; (6) Billed by allocated spec and duration; (7) vCPU/memory specs or specific ECS instance types; (8) Specs may round up or select an alternative; (9) ACS compute class/QoS and rounded total limits; (10) All Pods are forced onto ECI; (11) Quotas, vSwitch IPs, unsupported types/regions, IAM, networking; (12) Not on ACK Serverless ECI per documented limits; (13) No, object semantics differ from POSIX block storage; (14) Also depends on scheduler/zone affinity and storage locality; (15) Image pull/layers; (16) No, requires dedicated controllers like KEDA/Knative; (17) Data is lost upon Pod deletion; (18) New Pods aren't Ready yet, warm-up lag, registry slowness, or RDS saturation; (19) NAT, ALB, disks, SLS, OSS, registry; (20) ACK Pro ECS node pools or replacing the agent with compliant alternatives; (21) Bin-packing, savings plans, and continuous utilization; (22) Known-good deployments, compatible data, traffic switching, and rollback runbooks.

## 22. Official Alibaba Cloud References

The links below reflect **2026 product versions**, limits, and pricing. Re-verify region availability, account eligibility, supported Kubernetes versions, pricing, and Console behavior before production use.

- [ACK Serverless overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ask-overview): architecture, ECI role, benefits, and Kubernetes limitations.
- [Announcement: ACK Serverless cluster creation for new users](https://www.alibabacloud.com/help/en/ack/product-overview/product-change-announcement-on-deprecation-of-cluster-creation-interface-for-ack-serverless-clusters): effective February 17, 2025 restriction, ACS/ACK Pro alternatives.
- [Create an ACK Serverless cluster (eligible existing users)](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/create-an-ask-cluster-2): guide and prerequisites.
- [Container Compute Service (ACS) overview](https://www.alibabacloud.com/help/en/cs/product-overview/product-introduction): newer serverless Kubernetes, compute classes, and QoS.
- [ACS Pod overview](https://www.alibabacloud.com/help/en/cs/user-guide/acs-pod-instance-overview): Pod resources, networking, image pulls, and storage.
- [ACS billing](https://www.alibabacloud.com/help/en/cs/product-overview/product-billing-rules): limits, spec rounding, and per-class costs.
- [Use ACS compute in ACK Pro](https://www.alibabacloud.com/help/en/cs/user-guide/access-acs-computing-power-in-an-ack-cluster): ACS labels in ACK.
- [Integrate ACK with ECI](https://www.alibabacloud.com/help/en/eci/user-guide/connection-overview): virtual nodes and ECI Pod runtime.
- [Schedule Pods on ECI with ACK virtual nodes](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/deploy-the-virtual-node-controller-and-use-it-to-create-elastic-container-instance-based-pods): add-on, ECI label, and verification.
- [Configure `eci-profile`](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/configure-an-eci-profile): scheduling selectors, injected annotations, and change scope.
- [ECI compute specification annotations](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/create-an-eci-pod): `eci-use-specs`, checking allocated specs, GPU types.
- [ECI instance billing](https://www.alibabacloud.com/help/en/eci/product-overview/elastic-container-instances): vCPU/GiB or instance-type pricing, billed duration.
- [ECI billing overview](https://www.alibabacloud.com/help/en/eci/product-overview/billing-overview): caches, storage, and ancillary charges.
- [ACK Serverless cluster billing](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/product-overview/ack-serverless-cluster-billing-instructions): Basic/Pro and cloud service fees.
- [ACK Serverless CSI overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/csi-overview): disk, NAS, OSS PV/PVC, and dynamic provisioning limits.
- [ECI volume overview](https://www.alibabacloud.com/help/en/eci/user-guide/overview-of-volumes): ephemeral, disk, NAS, and `ossfs`.
- [Use ECI ImageCache for Pods](https://www.alibabacloud.com/help/en/eci/user-guide/use-imagecache-to-accelerate-the-creation-of-pods-2): accelerating image pulls with caches.
- [ImageCache billing](https://www.alibabacloud.com/help/en/eci/product-overview/image-caches): manual/automatic cache pricing.
- [ACK Serverless auto scaling overview](https://www.alibabacloud.com/help/en/ack/serverless-kubernetes/user-guide/auto-scaling-overview): HPA, CronHPA, VPA, AHPA.
- [ACK virtual node scheduling solutions](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/comparison-and-introduction-of-virtual-node-scheduling-scheme-ack/): ECS-first fallback and direct labels.
- [ACK quotas and limits](https://www.alibabacloud.com/help/en/ack/product-overview/limits): cluster/Pod limits, Quota Center, and scale caps.

**Conclusion:** ACK Serverless and Pod-based compute reduce node administration—especially for batch and bursty workloads—yet **they are not automatically cheaper, limitless, or compatible with every Kubernetes feature**. For new 2026 architectures, evaluate **ACS clusters** or **ACK Pro combined with ECI/ACS virtual nodes** per product terms. Prove the right choice via **scheduling feasibility, Pod readiness, data durability, IAM/VPC controls, SLOs, and real total cost**—never merely by how many VMs were removed.
