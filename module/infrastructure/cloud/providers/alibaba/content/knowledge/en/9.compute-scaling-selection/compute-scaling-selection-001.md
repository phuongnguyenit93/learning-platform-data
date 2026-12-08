# Auto Scaling and Scaling Group Design

When an application on **Alibaba Cloud ECS** receives low traffic at night but multiplies several times during peak hours, keeping a fixed number of servers can lead to two undesirable outcomes: **resource exhaustion** during traffic spikes or **wasted cost** during low traffic. **Auto Scaling (ESS)** automatically adjusts the number of compute resources within configured limits and conditions. However, simply turning on a "high CPU adds machines" rule is not enough for reliable operations: you must design the **scaling group**, maintain consistent instance configurations, measure the right load signals, coordinate with the load balancer, distribute across multiple Availability Zones, manage instance lifecycles, and protect data during scale-in.

This lesson belongs to the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module. Throughout this module, learners build and operate applications on Alibaba Cloud—covering account/RAM, VPC, ECS, OSS, databases, containers, serverless, and event integration—while addressing security, scalability, monitoring, and cost. The focus of this lesson is designing an **ECS scaling group behind an Application Load Balancer (ALB)** for an e-commerce API, with full capability to scale out, scale in, and self-heal when instances fail.

**Scope:** This lesson focuses on Auto Scaling for **ECS-type scaling groups**. Auto Scaling also supports **ECI-type scaling groups**; scaling Pods in ACK via Horizontal Pod Autoscaler (HPA), scaling nodes via Kubernetes autoscaler components, and serverless scaling are related mechanisms but are not identical to ECS scaling groups.

## 1. Learning objectives

After this lesson, learners can:

1. Explain **scaling group**, **scaling configuration/launch template**, **scaling rule**, **scaling activity**, **scheduled task**, **event-triggered task**, **desired capacity**, and **lifecycle hook**.
2. Choose minimum, maximum, and target instance counts based on load metrics, RPS, latency, deployment zones, budget, and availability requirements.
3. Design an ECS group running across multiple **zones/vSwitches** in a VPC, connected to an ALB server group or supported load balancing product.
4. Distinguish **simple/step scaling**, **target tracking**, **predictive scaling**, and **scheduled scaling**; select appropriate CloudMonitor metrics.
5. Understand the impact of **cooldown**, instance startup time, **health checks**, and **scale-in protection** on stability.
6. Manage images, bootstrap, RAM roles, OSS, databases, secrets, persistent data, and connection draining before scale-in.
7. Verify scale-out/scale-in behavior using activity history, metrics, and controlled load testing.
8. Estimate costs for ECS, storage, ALB, networking, CloudMonitor/SLS, and using Spot instances based on interruption tolerance.

## 2. How does Auto Scaling work?

**Auto Scaling** monitors the number of instances in a group and executes **scaling activities** when triggered by events or rules. An activity can create new ECS instances, register backends with a load balancer, remove instances from the group, and stop/release resources according to lifecycle policies.

~~~mermaid
flowchart LR
    M["CloudMonitor metrics / schedule / API"] --> T["Task or Scaling Rule"]
    T --> G["ECS Scaling Group"]
    C["Launch template / scaling configuration"] --> G
    G --> A["Scale-out: create ECS from config"]
    G --> B["Scale-in: remove ECS per policy"]
    A --> L["ALB server group / service"]
    B --> L
    L --> O["Health checks, logs, metrics"]
    O --> M
~~~

**Auto Scaling does not automatically infer all application demand.** It only executes conditions configured by the operations team and service rules. If you choose the wrong metric, lack quota, or have a broken startup image, the system may fail to scale in time even though the scaling group is in the **Enabled** state.

### 2.1. Essential components to understand

| Component | Meaning | Example |
|---|---|---|
| **Scaling group** | Logical boundary containing resources and scaling rules | `sg-orders-prod` in Singapore VPC |
| **Instance configuration source** | Template for creating new ECS instances: launch template, scaling configuration, or supported source | Image `orders-v2.3`, RAM role, disk, security group |
| **Minimum number** | Minimum number of instances Auto Scaling tries to maintain | `2`, to avoid a single point of failure |
| **Maximum number** | Upper limit of instances the group can maintain | `12`, capping cost/downstream load |
| **Expected / desired capacity** | Target count the group tries to maintain when the target capacity feature is enabled | `4` at the current time |
| **Scaling rule** | Action to increase/decrease/set instance count | Add `2` ECS instances or hold target CPU |
| **Event-triggered task** | Uses CloudMonitor metrics/alarms to trigger a rule | CPU > 65% over multiple intervals |
| **Scheduled task** | Runs a rule at a predetermined time | Scale up before a sale opens |
| **Scaling activity** | Specific execution record with ID, status, and reason | Create 2 ECS, 1 ECS failed due to insufficient inventory |
| **Lifecycle hook** | Holds instances in a waiting state during scale-out/in to run extra tasks | Initialize app or drain connections |
| **Health check** | Detects unhealthy instances using the group's mechanism | ECS leaves the Running state |
| **Cooldown period** | Limits consecutive scale requests from event-triggered tasks | Wait 300 seconds after an activity |

**API terminology:** Many Alibaba Cloud documents and CLI tools use the `ess` prefix for Auto Scaling; APIs such as `CreateScalingGroup`, `DescribeScalingGroups`, `DescribeScalingInstances`, and `DescribeScalingActivities` support automation and verification.

### 2.2. A scaling group is not a load balancer

A scaling group adjusts **ECS count and lifecycle**. **ALB/CLB** receives requests, checks backend health, and distributes traffic. When the group is linked to the proper backend server group/load balancer type, ECS instances can be added to or removed from the backend pool via the built-in integration. However:

- A newly existing ECS **does not mean the API is ready to serve**.
- A backend may be `Healthy` per ALB health check yet fail complex business logic; the check endpoint must be properly designed.
- The scaling group may see ECS as `Running` while ALB marks the backend `Unhealthy`. **These are two different checks**.
- If load balancer integration uses the wrong VPC, server group, port, or security group, traffic will not reach new ECS instances.

You must monitor **compute health**, **backend health**, and **request outcomes** rather than looking only at total instance count.

## 3. Sizing: min, max, and desired capacity

### 3.1. Minimum, maximum, and expected instance count

Suppose an API runs on ECS with:

~~~yaml
# Illustrative design model, NOT YAML that Auto Scaling Console can import directly.
scalingGroup:
  name: sg-orders-prod
  type: ECS
  region: ap-southeast-1
  minInstances: 2
  maxInstances: 12
  desiredInstances: 4
  cooldownSeconds: 300
  vpc: vpc-orders-example
  vSwitches:
    - vsw-orders-zone-a
    - vsw-orders-zone-b
~~~

Interpretation:

- `min=2`: the group must try to keep at least two instances (subject to state, quota, inventory, and billing).
- `max=12`: cannot scale indefinitely just because CPU keeps rising.
- `desired=4`: when the expected capacity feature is enabled, the group attempts to bring the count to 4 unless policies/tasks change desired and/or min/max constraints apply.
- **Desired is not the instant actual count.** Instances may be `Pending`, `InService`, `Removing`, or failing provisioning.

Modifying min/max can trigger scaling to satisfy boundaries. Therefore, verify changes from Console/API rather than treating capacity adjustments as "just editing numbers in metadata."

### 3.2. Sizing by actual processing capacity

Do not look at vCPU count and guess how many RPS each ECS handles. Build a load-test environment equivalent to production to measure one ECS with real image, runtime, connection pool, and downstream dependencies.

Example benchmark results:

| Parameter | Illustrative result |
|---|---:|
| ECS instance | 2 vCPU, 4 GiB RAM |
| Throughput near system limit | 250 requests/second |
| Target utilization for headroom | 60% |
| Target throughput/instance | 150 requests/second |
| Expected peak | 1,000 requests/second |
| Calculated instances | `ceil(1000/150) = 7` |
| Buffer while one instance is replacing | `+1 = 8` instances |

Illustrative formula:

\[
N_{\mathrm{steady}} = \left\lceil
\frac{R_{\mathrm{peak}}}{R_{\mathrm{safe\ per\ instance}}}
\right\rceil,\qquad
N_{\mathrm{plan}} = N_{\mathrm{steady}} + N_{\mathrm{buffer}}
\]

The number 8 in the example is a **starting point for testing**, not a guaranteed figure. If the database only supports 700 RPS, scaling ECS to 8 machines **will not** allow the API to serve 1,000 RPS; it may even exhaust the connection pool.

### 3.3. Setting max based on system capacity and cost

**Maximum** must reflect at least three constraints:

1. **Budget:** maximum allowed machines, instance types, storage, and egress fees.
2. **Downstream capacity:** database connection pools, RDS max connections/QPS, message queues, and API rate limits.
3. **Quotas/inventory:** ECS limits, vCPU/instance counts, EIP/ENI/vSwitch IP quotas, and per-zone stock availability.

If `max=12` but quota only allows 8 ECS, scaling may fail on the 9th machine. If the database caps at 400 connections and each ECS has a pool of 80, 12 ECS could open up to 960 connections. Before raising max, adjust pools or distribute connections properly.

### 3.4. Setting min for fault tolerance

Min=1 may be cheap for a lab but does not satisfy recovery requirements when an instance fails. Min=2 in **the same zone** reduces single-machine failure risk but cannot survive a full-zone outage. For better resilience, select vSwitches across **multiple zones**, design instance distribution accordingly, and test losing a zone.

**Min=2 does not automatically guarantee one machine per zone.** You must verify zone distribution strategies, actual instance counts, and allocation policies when inventory changes.

## 4. Designing VPC, vSwitch, zone, and security groups

For an ECS scaling group, **the VPC is fixed at creation time and cannot be changed later** per Auto Scaling documentation. The VPC's vSwitches determine where new ECS instances are created. Selecting vSwitches across multiple zones enables scaling out when one zone runs out of inventory.

~~~mermaid
flowchart TB
    I["Client / DNS"] --> ALB["Public or internal ALB"]
    subgraph VPC["VPC 10.60.0.0/16"]
      subgraph ZA["Zone A"]
        VSA["vSwitch A"]
        EA["ECS A1 / A2"]
        VSA --> EA
      end
      subgraph ZB["Zone B"]
        VSB["vSwitch B"]
        EB["ECS B1 / B2"]
        VSB --> EB
      end
    end
    ALB --> EA
    ALB --> EB
    EA --> DB["ApsaraDB RDS / OSS / Redis"]
    EB --> DB
    ESS["Scaling group + launch template"] -. "Create/remove ECS" .-> EA
    ESS -. "Create/remove ECS" .-> EB
~~~

*Logical example:* ALB and downstream resources must be deployed in an appropriate topology/VPC. Arrows do not replace route tables, security groups, and health checks.

### Pre-enablement network checklist

| Item | Question to answer |
|---|---|
| **VPC/VSwitch** | Do all vSwitches belong to the group's VPC? Are multiple suitable zones included? |
| **CIDR/IP capacity** | Do subnets have enough free IPs for `maxInstances` and other resources? |
| **Security group** | Can ALB call the ECS application port? Can instances reach OSS/RDS/STS? |
| **NAT/EIP** | Does ECS need outbound Internet to pull packages, or are OSS/private endpoints already available? |
| **RAM role** | Does ECS use an instance RAM role/STS with proper permissions, with no long-lived AccessKeys baked into the image? |
| **DNS/service discovery** | Do backends find RDS/Redis/OSS via stable endpoints rather than hardcoded IPs of other ECS instances? |
| **Multi-zone** | If Zone A lacks inventory, can the group still launch instances in Zone B? |
| **Network ACL** | Are inbound/outbound and response traffic permitted per ACL semantics? |

**An instance with a valid image that cannot download dependencies at startup due to a missing NAT/route will never become a ready backend.** Package as many components as possible into the image/container artifact, minimize external network dependencies at startup, and use internal service endpoints as supported by Alibaba Cloud.

## 5. Instance configuration and launch template: ECS consistency

Auto Scaling can only add machines reliably if **every new ECS has a consistent configuration**. Configuration sources include **launch template**, **scaling configuration**, and creating from an existing ECS per Console features.

| Attribute | Design significance |
|---|---|
| **Instance type / instance attributes** | vCPU, RAM, architecture, price, and per-zone availability |
| **Image** | OS, application build, and monitoring agents |
| **System/data disks** | Disk category, size, encryption, snapshots, and data policy |
| **Security group** | Ingress/egress rules matching load balancer and downstream services |
| **RAM instance role** | Permissions to read configs/secrets/OSS using temporary credentials |
| **User data/bootstrap** | Run idempotent initialization tasks, service registration, readiness verification |
| **Instance name/tags** | Distinguish production/staging, owner, cost center, application version |
| **Billing method / purchase strategy** | Pay-as-you-go, Spot (if suitable), cost/inventory priority rules |

### 5.1. Immutable images and fast startup

A group can create a new ECS in minutes, but if bootstrap has to install hundreds of packages, download source code, run database migrations, and warm caches from scratch, actual time-to-serve can be much longer.

**Recommendations:**

- Build a pre-tested **custom image** or application artifact before scaling.
- Put image ID/version into CI/CD; update templates with review and rollback.
- Configure the application via secure environment/config services; do not write secret keys into images.
- Keep bootstrap **idempotent**: re-running must not corrupt system state.
- Do not run **sensitive data schema migrations from every new ECS**; migrations should have a separate orchestrated workflow.
- Use a readiness endpoint that truly verifies the app can serve traffic, not just that the process is running.

### 5.2. Minimal bootstrap example

Suppose the image already includes the `orders-api` binary/service. This `cloud-init` pseudocode only illustrates the concept; adapt it to your OS, packages, and organization secrets mechanism:

~~~yaml
#cloud-config
# Illustrative only, contains no tokens or AccessKeys.
write_files:
  - path: /etc/orders-api/config.properties
    permissions: "0640"
    content: |
      app.environment=production
      app.port=8080
runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, orders-api]
  - [systemctl, restart, orders-api]
~~~

Production configurations also need disk mounts, log agents, file permissions, data endpoints, RAM policies, health checks, and startup verification. If secrets must be fetched from a secrets management service, use a RAM role and appropriate SDK; do not put secrets in user data.

### 5.3. Changing the template does not immediately update running ECS instances

When attaching a new launch template/scaling configuration, **ECS instances created from the previous version are not necessarily updated immediately**. You must establish a product-supported **rolling replacement/instance refresh** workflow or proactively replace machines in batches with health checks.

Do not mix old and new image versions indefinitely if the application introduces API/schema contract changes. Track instance ID <-> image version and backend ratios per version during rollout.

## 6. Scaling strategies and rule types

There is no single best policy for every application. You must combine demand predictability, startup speed, and signal stability.

### 6.1. Simple scaling: controlled add/remove operations

A **simple scaling rule** performs straightforward actions such as **Add N instances**, **Remove N instances**, or **Adjust to N instances**. It can be triggered manually, by an **event-triggered task**, or by a **scheduled task** depending on product capabilities.

Example:

- When average CPU > 65% over a sufficiently long interval: execute rule **Add 2 ECS**.
- When average CPU < 25% persistently: execute rule **Remove 1 ECS**.

**Risk:** CPU fluctuates due to batch jobs, GC, log indexing, or instance startup, and does not always correspond to request volume. Using close thresholds (add at 55%, remove at 50%) easily causes continuous add/remove cycles (*flapping*).

### 6.2. Step scaling: reacting by threshold breach magnitude

**Step scaling** adjusts instance counts based on ranges of metric breach when triggered. Design example:

| Observed average CPU | Hypothetical action |
|---|---|
| 60–70% | Add 1 ECS |
| 70–85% | Add 2 ECS |
| Above 85% | Add 4 ECS |

Thresholds are illustrative only; attaching step scaling to rules/event tasks must follow the service's interface and limits. Step scaling reacts faster to large spikes, but risks over-provisioning if the metric jumps for reasons that scaling out cannot fix.

### 6.3. Target tracking: maintaining a target metric

A **target tracking scaling rule** adjusts capacity to keep a metric near a target (e.g., 50–60% average CPU or another supported metric). Easy to apply when load distributes evenly and scaling out actually reduces per-instance load.

However, target tracking does not guarantee holding the exact target value every second; metric delay, provisioning time, min/max limits, and downscaling safety affect outcomes.

### 6.4. Predictive scaling: anticipating recurring load patterns

**Predictive scaling** analyzes historical data to forecast future demand per feature capabilities. Useful when traffic repeats hourly/daily; it cannot accurately predict every viral spike or new marketing campaign.

Review the forecast model, actual history, and supported product schedules, and test before relying on predictive scaling for SLA targets. When historical data is insufficient, scheduled tasks timed to campaigns can be more transparent.

### 6.5. Scheduled scaling: suited for scheduled load

A website that consistently receives heavy traffic from 19:00–23:00 can:

1. **19:00:** set `desired=8` or execute a rule scaling up to 8 before peak hours.
2. **23:30:** scale back to `desired=3` if metrics and business processes allow.
3. Keep monitoring event-triggered rules for unexpected off-schedule spikes.

**Scheduled tasks and event-triggered tasks are not mutually exclusive**, though they can conflict over capacity targets. When designing, establish priority policies, min/max boundaries, cooldowns, and post-campaign hold periods.

### 6.6. Strategy selection table

| Load type | Preferred rule | Additional controls |
|---|---|---|
| Web/API with short-term traffic fluctuations | Target tracking / event-triggered simple | Min/max, cooldown, ALB health check |
| Scheduled flash sale | Scheduled + event-triggered | Pre-scale before event, scale down after queue drains |
| Workload with recurring history | Predictive (if suitable) + guardrails | Compare forecast against real metrics |
| Queue-based batch jobs | Custom metric queue depth / backlog per worker | Idempotent processing, distribution, and acknowledgment |
| Low-CPU I/O-bound API | Requests/latency/queue or suitable business metric | Do not rely on CPU alone |
| Test/dev environment | Scheduled or manual | Min=0 only if design allows shutdown, cost control |

## 7. CloudMonitor: selecting metrics and trigger conditions

Auto Scaling **event-triggered tasks** use **CloudMonitor** to observe metrics. 2026 documentation describes two approaches: using built-in **system metrics** or **custom metrics** exported by your system per integration capabilities.

### 7.1. CPU is not the right signal for every application

| Metric | When to use | Limitations |
|---|---|---|
| **CPU utilization** | Web services where CPU scales roughly linearly with requests | Cache misses or network/disk/DB bounds can spike latency while CPU stays low |
| **Memory utilization** | RAM-constrained, GC/OOM-prone workloads | Requires reliable metrics; high RAM usage does not always mean more machines are needed |
| **Network bandwidth** | Proxies/file transfers where network is the bottleneck | Easily inflated by internal egress or retries |
| **ALB request rate / backend utilization** | Web/API with evenly distributed requests | Verify supported metrics and conditions in the service |
| **Queue depth / backlog per worker** | Job workers processing asynchronously | Requires custom metric export, tracking consumption rate and peaks |
| **p95 latency / error rate** | User-facing SLO metrics | Usually a **guardrail** or alert rather than a standalone scale trigger, due to many root causes |

**Metric design:** pick a metric causally linked to capacity, evaluate across multiple consecutive intervals, and add guard conditions to avoid scaling on noise.

### 7.2. Simple API policy example

Simulate group `sg-orders-prod` with:

- `min=2`, `max=12`, initial desired `4`.
- Scale-out: group average CPU > 65% for 3 consecutive intervals, execute **Add 2**.
- Scale-in: group average CPU < 30% for 6 consecutive intervals, **Remove 1**.
- Default cooldown: **300 seconds**.
- Minimum redundancy requirement: keep 2 ECS across available zones.

These thresholds are a **proposed design**, not product defaults or guarantees. CloudMonitor granularity, consecutive count, and specific condition support must be verified in Console/API. A 65% CPU threshold is unsuitable for a backend bottlenecked by a DB connection pool.

### 7.3. What does cooldown actually block?

According to Auto Scaling documentation, **cooldown** primarily applies to new scale requests coming from **CloudMonitor event-triggered tasks** after a previous scaling activity finishes. **Manual** actions, **scheduled** actions, min/max modifications, and certain APIs may still proceed during cooldown.

Therefore, the statement "a 300-second cooldown blocks every scaling action in the group" is **false**. It is not an absolute lock protecting the application from multiple actors altering capacity simultaneously.

Ways to prevent oscillation concurrently:

- Set a clear gap between scale-out and scale-in thresholds.
- Scale out quickly, scale in conservatively (more intervals and fewer instances per step).
- Match cooldown to **startup + warmup time**.
- Monitor concurrent scaling activities and all active task types.
- Do not scale in while long requests, unfinished jobs, or large queue backlogs remain.

## 8. Instance lifecycle: from provisioning to serving to removal

A **scaling activity** creating a new ECS does not mean the ECS immediately enters ALB to receive traffic; initialization and verification steps occur.

~~~mermaid
sequenceDiagram
    participant Task as Policy / event
    participant ESS as Auto Scaling
    participant ECS as ECS instance
    participant Hook as Lifecycle hook / bootstrap
    participant ALB as ALB health check
    Task->>ESS: Trigger scale-out
    ESS->>ECS: Create instance
    ECS-->>ESS: Instance Starting / Running
    ESS->>Hook: Pending Add (if hook exists)
    Hook->>ECS: Configure, warm up, readiness test
    Hook-->>ESS: Hook complete / timeout
    ESS->>ALB: Register backend
    ALB->>ECS: Health check
    ALB-->>Task: Backend Healthy once ready
~~~

**The exact sequence** depends on group type and load balancer integration, but the core principle is that ECS must complete bootstrap/readiness before serving. Without an appropriate lifecycle hook or readiness check, a new backend may receive traffic prematurely.

### 8.1. Lifecycle hooks

A **lifecycle hook** can pause scale-out or scale-in:

- **Scale-out:** holds ECS in a pending state to finish installation, registration, readiness checks, or cache warming before entering service.
- **Scale-in:** grants time to drain requests, deregister workers, finish jobs, emit notifications, or update tracking systems.

According to 2026 documentation, lifecycle hook timeouts are configurable from **30 to 21,600 seconds (6 hours)**, and a scaling group supports up to **10 lifecycle hooks**. When a hook times out, the service proceeds according to the **hook's default result/configuration**; never assume a script will run indefinitely until completion.

You can integrate **Simple Message Queue (SMQ, formerly MNS)** to receive notifications and have an automation component complete the hook; ensure proper permissions, retries, and idempotency.

### 8.2. Scale-in protection and instance selection

During scale-in, Auto Scaling selects instances based on the **instance removal policy** and related conditions. **Instance protection** can prevent scaling in a machine while it must be retained, but do not apply protection indefinitely to most machines or the group will struggle to shrink.

Examples where a server is currently:

- Executing an uninterruptible settlement batch.
- Holding long-lived WebSocket connections.
- Running a non-checkpointable job.
- Processing local data not yet flushed to OSS/DB.

A more sustainable solution is **externalizing state off instances**, using queues/leases, graceful shutdown, idempotency, and smart draining; protection is only a supplementary control.

### 8.3. Manually attached instances and ownership

Auto Scaling can contain **group-created ECS instances** or **manually attached ECS instances**. Scale-in behavior differs:

- Auto Scaling-created ECS instances are managed by the group and can be **released** when removed.
- Manually attached ECS instances that **delegate lifecycle management** to the group can be released during scale-in.
- Manually attached ECS instances **without delegated lifecycle management** may only be removed from the group while the machine keeps running and incurring charges.

Verify lifecycle management attributes before enabling scale-in policies. Do not attach a machine holding critical data to a group without understanding its release behavior.

## 9. Health checks and self-healing

Auto Scaling documentation describes the **scaling group health check** as primarily tracking ECS status—for example, an instance no longer `Running` is deemed unhealthy. When enabled, the system can remove and replace unhealthy instances via the group's mechanism.

**ALB health checks** measure application backend status; a `Running` ECS can still return HTTP 503 or fail to open its port. Therefore configure:

1. **ECS health:** Auto Scaling detects stopped machines.
2. **ALB backend health:** readiness endpoint returns the expected code within acceptable latency.
3. **Application health/SLO:** error rate, p95 latency, throughput, queue lag, and error logs.
4. **Replacement policy:** when a backend fails persistently, define supported traffic-shifting/remediation and instance-replacement mechanisms rather than assuming Auto Scaling automatically replaces every unhealthy backend.

### Designing `/health` and `/ready`

A Spring Boot application may expose:

- `/actuator/health/liveness`: process is alive; does not fail on transient dependency hiccups.
- `/actuator/health/readiness`: application can accept new requests after initialization and essential dependency checks.
- Metrics `http.server.requests`, CPU/memory, and pools/queues to evaluate load.

If the liveness check directly depends on the DB and the DB blips, all instances could restart simultaneously. If the readiness check returns 200 before caches are warmed or business ports are open, ALB may send traffic too early.

**Select health check method/path/timeout/threshold carefully** to match load balancer behavior. Avoid placing heavy downstream checks inside every health check request.

## 10. Safe scale-in: data, sessions, and in-flight jobs

Scale-out is usually easier than scale-in because scale-in can **terminate a serving ECS instance**. A system designed with a "pets" mindset (unique stateful machines) is unsuitable for arbitrary elasticity.

### 10.1. Separating state

| State living on ECS | Risk during scale-in | Design approach |
|---|---|---|
| Temporary file uploads | Files lost when machine is released | Upload directly to OSS; use presigned URLs or controlled pipelines |
| In-memory HTTP sessions | Users logged out / flows broken | Use Redis/DB session store or appropriate tokens |
| Unfinished jobs | Partial processing / duplicates on retry | Use queues, leases, checkpoints, idempotency |
| Local logs | Loss of incident evidence | Ship logs centrally to SLS |
| Local config/secrets | Drift across instances | Use config management, RAM roles, and secret manager |
| Running DB migrations | Schema conflicts / downtime | Run migrations via independent orchestration |
| Long-lived TCP/WebSockets | Connection resets when instance is removed | Connection draining and client reconnect/backoff |

### 10.2. Recommended scale-in workflow

1. Scaling policy decides to reduce capacity.
2. Select target instance per removal policy/protection.
3. Stop sending new requests via load balancer; wait for **connection draining** per product capabilities.
4. Signal worker to stop claiming new jobs; finish or return unfinished jobs.
5. Flush required logs/metrics/temporary data to durable services.
6. Complete the lifecycle hook cleanly or follow designed timeout/fallback behavior.
7. Remove from group; if group-managed, the ECS instance may be released.
8. Verify SLOs and resource counts after scale-in.

**There is no guarantee these steps occur in this exact order if unconfigured.** This is a **recommended runbook** that must be mapped onto lifecycle hooks, ALB deregistration delay, SIGTERM handlers, and supported product integrations.

## 11. Multi-zone, purchase strategies, and Spot instances

### 11.1. Why multiple vSwitches improve availability

A scaling group configured with vSwitches across two or more Availability Zones can launch instances in a zone with available inventory when another zone is out of stock, or distribute according to zone-balancing policies. However:

- Instance types can run out of stock in a zone.
- A vSwitch can exhaust IP addresses.
- One zone may hold more ECS instances than another if policies are not configured.
- ALB backends and network paths must support the actual topology.

Allow several **equivalent instance types** by CPU/RAM/architecture that have been tested with the app; avoid locking into a single type/zone, which risks scale-out failure.

### 11.2. On-demand vs. Spot

| Capacity type | Strengths | Risks |
|---|---|---|
| **Pay-as-you-go ECS** | No long-term commitment, suited for variable scaling | Higher unit price than committed models if running continuously |
| **Subscription/Reserved capacity** | Can be more economical for steady baseline under contract terms | Less flexible if frequent scale-in is required |
| **Spot instance** | Potentially lower price, suited for interruption-tolerant workloads | Subject to reclamation/interruption under Spot mechanics |
| **Mixed purchase policy** | Combines steady baseline with cheaper capacity | Must test replacement, inventory availability, and distribution |

For an ordering API, keep an **on-demand baseline** to meet SLOs and use Spot for burst capacity if features and the app tolerate interruption. Never make an entire production group depend solely on Spot for cheap pricing without testing capacity reclamation.

### 11.3. Handling inventory shortages

When scale-out fails because a zone/type is out of stock:

1. Check **Scaling Activity History** and exact error codes.
2. Verify whether multiple vSwitches/zones are selected.
3. Check instance type/attribute allowlists, quotas, and billing status.
4. Review configured instance/zone priority and fallback policies.
5. Measure system recovery time using existing capacity; raise the baseline if RTO is not met.

Do not assume "having an Auto Scaling rule" guarantees the cloud can always provision a new instance immediately.

## 12. Monitoring scaling activities, auditing, and alerting

A healthy scaling system should expose at least:

| Dashboard | Metrics or data | Purpose |
|---|---|---|
| **Capacity** | Desired, InService, Pending, Removing, min/max | Detect failure to reach target capacity |
| **Activity** | Succeeded, Failed, Rejected, provisioning duration | Verify whether rules actually add/remove machines |
| **Compute** | CPU, memory, network, disk, errors/timeouts | Evaluate scaling triggers |
| **ALB** | Healthy backend count, request rate, 4xx/5xx, latency | Verify service health post-scaling |
| **Database** | Connection count, QPS, latency, throttling | Catch bottlenecks pushed downstream |
| **Cloud costs** | ECS instance-hours, Spot usage, disks, ALB, egress | Prevent unexpected bills |
| **Audit** | Changes to scaling group, template, rules, and RAM roles | Trace administrative actions |

### 12.1. Scaling Activity History is primary evidence

When failures happen, open **Auto Scaling Console -> Scaling Groups -> group -> Scaling Activities** (menu names may vary). Inspect:

- Activity timestamp and **Activity ID**.
- Triggering task/rule, number of instances requested to add or remove.
- Status: **Succeeded**, **Failed**, **Rejected**, or intermediate states.
- Failure reason: quota, insufficient inventory, missing permissions, image, vSwitch IP, instance type, or billing.
- List of created/removed ECS instances, zones, and timestamps.

**A CloudMonitor threshold breach alone does not prove the group scaled successfully.** Cross-check against activity records and actual instance counts.

### 12.2. Auditing via ActionTrail

**ActionTrail** helps trace administrative operations such as creating/editing scaling groups, modifying rules, attaching/detaching ECS instances, or changing security groups and launch templates. When an incident follows a deployment, correlate **UTC timestamp + account/region + ScalingGroupId + ActivityId + RequestId** with application logs and change tickets.

Administrative audit logs do not replace **Log Service (SLS)** for request/application logs or **CloudMonitor** for load metrics.

### 12.3. Recommended alerts

- Repeated **Failed/Rejected scaling activities** within a time window.
- **Desired exceeds InService** longer than the startup SLO.
- **ALB healthy backend count** drops below safety threshold.
- **High CPU/latency/queue** even after the group hits `maxInstances`.
- **Instance stuck in Pending** due to bootstrap or image error.
- **Abnormal instance count surge** or forecasted budget overrun.
- **Frequent Spot capacity reclaims** or inability to replace reclaimed capacity.

Alert thresholds must be calibrated to baselines rather than reusing one threshold across all environments.

## 13. Cost: Auto Scaling is free, resources are not

According to 2026 Alibaba Cloud Auto Scaling documentation, **the Auto Scaling service itself is free of charge**. The resources consumed by the group are what generate costs.

| Component | Common billing basis | Impact when scaling |
|---|---|---|
| **ECS instance** | Instance type, usage duration, billing method | Scales up/down with instance count, excluding separate commitments |
| **System/data disk** | Capacity, storage tier, snapshots, backups | May continue billing even when ECS stops depending on configuration |
| **Public network/EIP/NAT** | Public bandwidth, data transfer, EIP or gateway count | May increase with instance count/egress |
| **ALB/CLB** | Instance/capacity, connections/traffic per product | Does not necessarily drop when ECS scales in |
| **RDS/Redis/OSS** | Instances, storage, requests, traffic | May increase as scaled-out apps generate more load |
| **CloudMonitor/SLS** | Metric/log ingestion, storage/queries per tier | More ECS instances can generate more logs |
| **SMQ/notification/automation** | Requests, messages, auxiliary services if used | Tied to lifecycle hooks/alerting |

### 13.1. Instance-hours model

For a homogeneous pay-as-you-go ECS group, estimate compute cost:

\[
C_{\mathrm{compute}} \approx
\sum_{h=1}^{H} N_h \times P_{\mathrm{instance/hour}}
\]

Where `N_h` is the **equivalent ECS count used during hour h** and `P` is the actual unit price by region, instance type, billing method, and pricing terms. Sum separately for mixed instance types/Spot.

Illustrative example **not using real Alibaba Cloud prices**:

- 8 hours/day: 8 ECS.
- 16 hours/day: 2 ECS.
- Total: `8×8 + 16×2 = 96 instance-hours/day`.
- Keeping 8 ECS all day: `8×24 = 192 instance-hours/day`.
- Savings in **compute instance-hours** is roughly **50%**, before accounting for associated resource fees.

This percentage is **not a 50% reduction in total bill**: ALB, storage, network, RDS, and other charges still remain.

### 13.2. Scaling in does not wipe out all charges

If Auto Scaling removes an ECS instance but retains data disks, snapshots, paid images, or EIPs per policy, charges may continue. Manually attached ECS instances **without delegated lifecycle management** can be removed from the group **without being released**, continuing to incur compute charges.

Verify **ECS billing**, disk lifecycle, public IP/EIP, quotas, and resource sources before assuming "only 2 ECS running at night" in cost projections.

### 13.3. Cost guardrails

- Set **max capacity** based on budget and downstream capacity.
- Periodically reconcile instance counts and activity history against Billing.
- Apply **tags** for cost center, environment, and workload.
- Separate steady baseline from variable capacity; evaluate Spot based on interruption tolerance.
- Configure budget alerts before hitting limits; audit operator changes to quotas/rules.
- Test hitting max scaling: implement degradation strategies, queuing/backpressure/rate limiting instead of endlessly adding machines.

## 14. Reference design: multi-AZ e-commerce API

**Business requirements:**

- Transaction API serves ~200 RPS normally, 1,000 RPS at peak.
- Target p95 latency under 300 ms at tested load.
- Zero data loss when an ECS instance is released.
- Must survive a single-instance failure while continuing service.
- Planned flash sale from 19:00–23:00.
- Data lives in RDS/Redis/OSS, not persisted on ECS local disks.

### 14.1. Recommended architecture

~~~mermaid
flowchart LR
    USER["Web / Mobile clients"] --> DNS["DNS / WAF if used"]
    DNS --> ALB["ALB HTTPS"]
    ALB --> A["ECS Zone A"]
    ALB --> B["ECS Zone B"]
    A --> RDS["RDS / Redis / OSS"]
    B --> RDS
    CM["CloudMonitor"] --> ESS["ESS Scaling Group"]
    SCH["Scheduled Task"] --> ESS
    ESS -. "Scale + register/deregister" .-> A
    ESS -. "Scale + register/deregister" .-> B
    A -. "App logs" .-> SLS["SLS"]
    B -. "App logs" .-> SLS
~~~

### 14.2. Starting configuration table

| Component | Recommended value | Rationale |
|---|---|---|
| Region | Singapore (example) | Matches lab VPC/backend |
| Group type | ECS | Application runs on ECS |
| VPC | `vpc-orders-example` | Cannot be changed after creation |
| vSwitch | Two vSwitches in two zones | Reduces zone and inventory risk |
| Instance spec | 2 vCPU/4 GiB per benchmark | Must re-load-test before production |
| Launch source | Versioned image/launch template | Uniform app and bootstrap |
| Security group | Accept required traffic only from ALB | Restricts direct exposure |
| RAM instance role | Scoped to OSS/config/log per workload | Keeps static AccessKeys out of images |
| Min/Max/Desired | 2 / 12 / 4 | Redundancy, cost cap, and baseline |
| Scale-out | CPU > 65% over multiple intervals -> Add 2 | Responds to rising load |
| Scale-in | CPU < 30% long enough -> Remove 1 | Reduces flapping |
| Scheduled | Raise capacity before 19:00, lower after 23:00 | Anticipates flash sale |
| Cooldown | 300 seconds initially | Re-tune based on actual warmup |
| ALB health | GET `/ready` or suitable endpoint | Routes traffic only when app is ready |
| Scale-out hook | Bootstrap/readiness/warmup | Prevents premature traffic to backend |
| Scale-in hook | Drain and finish in-flight work | Prevents dropped requests/jobs |
| Logs/alerts | SLS + CloudMonitor + activity notifications | Visibility and investigation |

**Do not use this table as a default production standard.** If 1 ECS handles up to 150 RPS with headroom, a 1,000 RPS peak requires ~7 ECS before redundancy buffer. A scheduled target of 8 or cap of 12 must be validated via load testing and database capacity.

## 15. Hands-on lab: create a scaling group and test scale-out/in

**Lab context:** a demo API on ECS with an approved ALB and VPC. The team wants to verify Auto Scaling can launch consistent ECS instances, put healthy instances into service, and remove instances per rules.

**Prerequisites:** learners have permissions to view/create scaling groups, ECS/launch templates, vSwitches/security groups, CloudMonitor, and load balancers. **Creating ECS instances incurs charges**; if budget or permissions are not granted, complete only the design and simulated data analysis without enabling an actual group.

### Part A — Input inventory

| Parameter | Value from lab |
|---|---|
| Account / RAM role | … |
| Region / VPC ID | … |
| Two vSwitch IDs and zones | … |
| ECS security group / RAM role | … |
| ECS image / launch template version | … |
| ALB instance + server group | … |
| Application and health check path | … |
| ECS quota / available vSwitch IPs | … |
| Budget and resource limits | … |

### Part B — Create group via Console

1. Go to **Auto Scaling Console -> Scaling Groups -> Create Scaling Group**.
2. Select region/VPC and group type **ECS**.
3. Choose instance configuration source: **Scaling Configuration** or **Launch Template**, ensuring proper image/instance spec/security group/RAM role/bootstrapping.
4. Select vSwitches across **multiple zones**, previewing ECS creation conditions.
5. Set min/max/desired according to lab budget (e.g., min 1, max 3, desired 1); do not copy production numbers if the lab has small quotas.
6. Associate the supported ALB/CLB server group, verifying listener/backend port/health check.
7. Enable the scaling group; wait for the instance to reach state and inspect activity history.
8. If only simulating, stop before enabling and document the proposed configuration and risks.

**Tip:** if the Console requires configuring an instance source after group creation, complete the scaling configuration/launch template **before expecting** the group to auto-launch ECS instances.

### Part C — Add rules and event-triggered tasks

Create two **simple scaling rules** for the lab:

- `scale-out-plus-1`: add 1 ECS.
- `scale-in-minus-1`: remove 1 ECS, never below min.

If a CloudMonitor metric source exists from the lab workload, you can create an event-triggered task with a justified CPU threshold; avoid generating heavy load on shared environments. Use **manual execute rule** when permitted to test scaling first, then enable automation.

### Part D — Inspect activities via CLI (optional)

If Alibaba Cloud CLI is configured with an appropriate **read-only Auto Scaling** RAM role, you can inspect:

~~~bash
# Example run with lab account; never hardcode AccessKeys.
aliyun ess DescribeScalingGroups --RegionId ap-southeast-1

# Use actual ScalingGroupId from the output above.
aliyun ess DescribeScalingInstances \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example

aliyun ess DescribeScalingActivities \
  --RegionId ap-southeast-1 \
  --ScalingGroupId asg-example
~~~

`asg-example` is a placeholder, **not** an existing ID. Parameter names/formats must match the current CLI and API version. If CLI access is not granted, view **Scaling Activities** in the Console to complete verification.

### Part E — Test scenarios

| Test | Action | Expected result |
|---|---|---|
| **Baseline** | Enable group with desired=1 | Group creates matching ECS and activity succeeds |
| **Scale-out** | Execute `scale-out-plus-1` | 2 ECS running if quota/inventory allow |
| **ALB health** | Inspect backend group | New ECS transitions to Healthy once app is ready |
| **Scale-in** | Execute `scale-in-minus-1` | Returns to 1 ECS, old backend removed safely |
| **Min guardrail** | Evaluate scale-in rule while at min | Does not drop below min |
| **Max guardrail** | Evaluate scale-out request exceeding max | Does not exceed max; may be rejected/capped |
| **Simulated bootstrap error** | Analyze sample activity and logs | Identifies timeout/readiness failure, does not mistake ECS Running for app Ready |
| **Budget** | Review instance-hours and remaining resources | Identifies disk/EIP/ALB charges if any |

Do not perform destructive load tests, force-stop production instances, or modify live policies without approval. **After the lab**, stop automation, delete billable instances/resources created per policy, and confirm no orphaned disks/EIPs/alerts/Logstores incur unwanted costs.

### Part F — Technical report

Required report template:

~~~text
Scaling Group: sg-orders-lab / ScalingGroupId=<actual>
Account / Region / VPC / Zones:
Image / Launch Template version:
Min / Max / Desired before test:
Rule + CloudMonitor metric:
Scale-out activity ID, status, elapsed time:
New ECS instance IDs + image version:
ALB backend health after scale-out:
Scale-in activity ID, instance selection, drain result:
Min/max guardrail result:
ECS instance-hours and remaining billable resources:
Observed issues + evidence:
Rollback/Cleanup:
~~~

**Passing criteria:** learners demonstrate a **consistently configured group**, verified scale-out/in **Activity IDs**, ALB routing only to ready backends, respected min/max limits, zero business data loss during scale-in, and controlled lab costs.

## 16. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Enabling Auto Scaling automatically knows when the app needs more machines." | You must choose metrics, rules, min/max, templates, and test them. |
| "Desired=8 means 8 ECS are currently serving." | Desired is the target; check provisioning status and ALB health. |
| "Low CPU means the application is not overloaded." | DB, network, thread pools, or queues may be bottlenecked despite low CPU. |
| "Cooldown blocks all types of scaling." | Primarily blocks event-triggered scaling; manual/scheduled and other actions can still run. |
| "ECS Running means the backend is Healthy." | OS/process startup and application health checks are separate layers. |
| "Scale-in only pauses the machine temporarily so local data stays intact." | Group-managed instances can be released along with ephemeral data. |
| "Two ECS in one zone provide zone fault tolerance." | Multiple zones and an appropriate allocation policy are needed. |
| "Raising max will always succeed in creating machines." | Quotas, inventory, vSwitch IPs, images, RAM roles, and billing can block creation. |
| "Adding ECS always lowers latency." | Downstream DB/APIs, locks, queues, and caches may be the bottleneck. |
| "Auto Scaling is free so elastic scaling costs nothing." | ECS, disks, ALB, networking, logging, and other resources are still billed. |
| "Disabling the group means zero bills." | Running or retained resources may still incur charges; audit inventory. |
| "ACK HPA is the same as ECS Auto Scaling." | HPA scales Pod replicas; ECS scaling groups scale ECS resources. |

## 17. Self-assessment questions and analysis exercises

1. A group has min=2, max=10, desired=4; two ECS just booted but have not passed readiness. Which metric do you report to SRE as current serving capacity?
2. Average CPU is only 20% while p95 latency tripled; what must be measured before adding ECS?
3. Do two vSwitches in the same zone provide redundancy if that zone fails completely?
4. Why should database migrations not run directly from user data on every new ECS?
5. What are the differences between a scaling configuration, a launch template, and a running instance?
6. An event-triggered scale-out rule just finished with a 300-second cooldown. Can a scheduled task run during this window? Why?
7. ECS is `Running` but ALB marks it `Unhealthy`. Which layers do you inspect first?
8. Why can scaling in a queue worker cause duplicate job processing? What is the solution?
9. If Spot capacity is reclaimed during a flash sale, how do you preserve SLAs and avoid slow failover?
10. Auto Scaling can cut instance-hours by 50% while reducing the total bill by only 20%. Why?
11. A scaling activity repeatedly fails with insufficient stock in Zone A. What do you adjust besides raising max?
12. If the application holds long-lived WebSocket connections, design the lifecycle hook and draining flow for scale-in.

### Sizing exercise

Suppose benchmarks show one ECS handles **180 RPS** at acceptable p95 latency and the system wants **20% headroom**. Expected peak is **900 RPS**, and the database handles at most 1,200 RPS.

\[
R_{\mathrm{safe}} = 180\times 0.8 = 144\ \text{RPS}
\]

\[
N=\left\lceil 900/144\right\rceil=7
\]

Adding one redundancy instance brings the count to **8 ECS**. Propose **min, max, desired**, a multi-zone plan, a pre-peak scaling schedule, and budget bounds. Clearly explain why max must consider database capacity/connection limits and budget rather than just the calculated 7 ECS.

## 18. Official Alibaba Cloud documentation

Refer to these when deploying in practice; menu names, APIs, region/edition support, quotas, pricing, and policy behavior may change.

1. [What is Auto Scaling](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling): service concepts and capabilities.
2. [How Auto Scaling works](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/how-auto-scaling-works): capacity management, health, and trigger workflows.
3. [Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group): instance config source, min/max, VPC/vSwitch, and cooldown.
4. [Create and manage scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules): simple/step/target tracking/predictive rules and limits.
5. [Event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-11): CloudMonitor system/custom metrics.
6. [Scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-8): time-based actions.
7. [Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period): cooldown scope and exceptions.
8. [Lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-10): scale-out/in pending states, timeouts, and custom tasks.
9. [Manage lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-lifecycle-hooks): creating/editing hooks and SMQ/MNS integration.
10. [Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview): activity execution and states.
11. [Instance lifecycle in a scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-lifecycles): group-created vs. manually attached ECS and release scenarios.
12. [Auto Scaling billing rules](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/billing-rules): free service, billed underlying resources.
13. [Auto Scaling quick reference](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/quick-reference): Console/API reference for `DescribeScalingGroups`, `DescribeScalingActivities`, and related operations.

**Summary:** a **well-designed scaling group** does more than add ECS instances. It requires **consistent machine templates**, **appropriate limits**, **reliable load signals**, **multi-zone placement when needed**, **accurate health/readiness checks**, **safe scale-in**, **clear dashboards and auditing**, and **controlled budgets**. The operations team must re-measure processing capacity and test real scaling behavior before relying on Auto Scaling to protect SLAs.
