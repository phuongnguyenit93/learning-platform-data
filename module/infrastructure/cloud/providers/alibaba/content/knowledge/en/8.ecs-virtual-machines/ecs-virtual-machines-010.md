# Configuration Changes, Stopping Instances, and Application Impact on Alibaba Cloud ECS

## 1. Context and Objectives

When operating **Elastic Compute Service (ECS)** on Alibaba Cloud, an apparently simple command like **Stop**, **Restart**, or **Change Instance Type** can stop an API from accepting requests, drop user sessions, break database connections, or alter public IP addresses. Conversely, leaving idle ECS instances Running adds unnecessary cost. Therefore, managing ECS configurations requires combining an understanding of resource states, application availability, data preservation, and billing mechanics.

This lesson belongs to the **ECS Virtual Machines** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, along the path of building and operating applications on Alibaba Cloud from access control, VPC, ECS, OSS, and RDS to containers, serverless, and event integration. The focus here is **configuration changes, stopping instances, and application impact**, including selecting safe change methods, pre-change preparation, post-change validation, and recovery upon failure.

After studying this lesson, you will be able to:

1. Distinguish **Running, Stopping, Stopped, and Starting** states from **application health**.
2. Distinguish **Restart**, **Stop/Start**, **Force Stop**, **Release**, and replacing an instance with a new machine.
3. Explain the impact of changing instance type (vCPU/RAM), bandwidth, cloud disks, and image/OS.
4. Choose between **Standard Mode** and **Economical Mode**, accounting for restart availability, IP addresses, and billing.
5. Plan ECS changes with backups, quota checks, traffic draining, rollback, and verification.
6. Analyze impacts on Spring Boot APIs, RDS, OSS, ALB, Auto Scaling, and stateful workloads.
7. Perform sandbox labs for configuration changes and stop/start while recording metrics, states, and costs.

## 2. Identifying ECS Resources and State Layers Properly

An ECS instance combines an instance type (vCPU, RAM, and I/O capacity), image/OS, system disk, optional data disks, network settings (vSwitch/ENI/Security Group), private/public IPs, metadata, role, and billing method.

Never equate a single ECS with the entire application. Services may depend on RDS, Redis, OSS, DNS, ALB, and network services. The **Running** state only indicates the instance is running at the infrastructure layer; the application can still fail if the JVM has not started, the database is unreachable, certificates expired, or readiness checks fail.

| Layer | State / Signal | Question to Answer |
|---|---|---|
| ECS control plane | Running, Stopping, Stopped, Starting | Can the instance currently accept management commands? |
| Operating system | boot, kernel, filesystem, network agent | Has the OS booted and initialized all devices? |
| Application | process, systemd, HTTP health, readiness | Is the service accepting requests yet? |
| Data | filesystem mount, DB connections, transactions | Are data and dependencies available? |
| Network | private IP, EIP, Security Group, routes, DNS | Can users and services reach the right machine? |
| Availability | ALB backend healthy, 5xx rate, latency | Can real users complete transactions? |
| Cost | instance type, disks, EIP, snapshots, data transfer | When state changes, which components still accrue charges? |

### 2.1. Simplified Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create ECS
    Pending --> Starting
    Starting --> Running: Boot succeeded
    Running --> Stopping: Stop
    Stopping --> Stopped: Shutdown complete
    Stopped --> Starting: Start
    Running --> Running: Restart / change-induced reboot
    Stopped --> [*]: Release
    Running --> [*]: Release per API conditions
~~~

This diagram is simplified for learning lifecycle concepts; ECS includes additional states, API conditions, and specific release workflows. **Restart is not a zero-downtime state transition**: the node stops serving requests while the OS reboots. An API call returning accepted also does not guarantee the machine is Running or passing HTTP health checks yet.

### 2.2. Comparing Easily Confused Operations

| Operation | ECS Still Exists? | Application Interrupted? | Normal Cloud Disk Data | Key Notes |
|---|---|---|---|---|
| Normal Restart | Yes | Yes | Preserved, though must flush/shut down cleanly | Use to reboot OS or apply changes |
| Force Restart | Yes | Yes, potentially abrupt | Risk of losing unflushed data and corrupting filesystems | Use only when normal restart fails |
| Stop Standard | Yes | Yes, until Start | Cloud disks retained | Compute continues billing per active model |
| Stop Economical | Yes | Yes, until Start | Cloud disks and private IP retained | Compute reclaimed; Start may fail, static public IP released |
| Start | Yes | Service needs startup time | Data intact on retained disks | Requires post-boot health checks; startup can fail |
| Change Instance Type | Yes | Usually requires Stop/Restart | Usually preserves image, app, data | Requires family/zone compatibility, quotas, drivers |
| Release | No | Permanently stopped on that instance | Depends on which disks delete with instance; local disks lost | Cannot recover a released instance |

**Release is not equivalent to Stop.** When temporarily pausing a workload, choose a stop mode. When a project ends, plan to clean up both the instance and any remaining billable resources.

## 3. Changing Instance Type: vCPU and RAM

An **instance type** is a predefined combination, such as a general-purpose type with 2 vCPUs and 8 GiB RAM, or another family with different CPU/RAM ratios and network/disk performance. By ECS design, **you cannot add 1 vCPU alone while leaving everything else unchanged**: you must select a supported instance type.

### 3.1. When Should You Change Configurations?

| Signal | Hypothesis | Action to Consider |
|---|---|---|
| CPU consistently above threshold, latency rising | Compute bottleneck | Profile app, optimize, or upgrade instance type |
| Memory near exhaustion, OOM killer/JVM crash | Insufficient RAM or memory leak | Analyze heap, fix leaks; increase RAM if needed |
| Disk IOPS/bandwidth capped | Low disk or instance I/O cap | Measure both disk and instance caps; switch disk/type |
| Resources consistently underutilized | Over-provisioned | Measure peak hours and downsize to smaller type |
| Too many requests, single machine is a SPOF | Limits of vertical scaling and availability | Consider adding ECS + ALB/Auto Scaling instead of just resizing |

Increasing vCPU/RAM **does not automatically resolve** bottlenecks in databases, external APIs, locking, thread pools, or memory leaks. Inspect CloudMonitor, application logs, and p95/p99 latency before deciding.

### 3.2. Pay-as-you-go vs. Subscription Differences

| Aspect | Pay-as-you-go | Subscription |
|---|---|---|
| Type change workflow | Usually stop instance, change type, and start again | Has upgrade/downgrade workflow requiring restart to take effect |
| Valid states | Running or Stopped per rules; excludes Spot for standard workflows | Running or Stopped; subject to family, term, and promotion rules |
| Post-change billing | Billed at new type rate from effective billing moment | Price difference, term, upgrade/downgrade rules, and discounts |
| Resource availability | New type must be in stock in the zone and compatible family | New type must appear on supported list and satisfy order terms |
| Disruption risk | Stop/Start during the change | Restart required to activate; some operations can be scheduled |

**Rule:** confirm current type, family, zone, billing method, and state before opening the Console. The console's configuration selector reflects real-time availability. Never assume every type can switch across any generation, zone, or billing method.

### 3.3. Compatibility Constraints

When changing ECS generations (for instance, from Virtio-based types to newer NVMe-based instances), OS disk names may change. Configurations in **`/etc/fstab`**, bootstrap scripts, or apps hardcoding **`/dev/vdb`** can fail after reboot. Instead of hardcoding device names, use **filesystem UUIDs** or stable identifiers.

Also verify:

- Does the image and OS support the target instance type, drivers, or CPU architecture?
- Does application licensing bind to core counts, NICs, or hardware IDs?
- Does the new instance type change network bandwidth, PPS, connection, or disk IOPS limits?
- Do GPUs, local disks, or bare-metal architectures impose special constraints?
- Do Security Groups, ENIs, private IPs, metadata/roles, and data disk attachments remain intact under the specific transition?
- Will this change cause Terraform/IaC to **replace** the instance rather than modify it in place?

**Never use instance type changes as a way to change regions.** Moving across regions or accounts requires provisioning new resources and migrating images/data with separate networking/DNS plans.

## 4. Changing Cloud Disks: Capacity vs. Filesystem and Performance

ECS instances typically have a **system disk** for the OS and **data disks** for application data. Increasing cloud disk capacity does not mean Linux/Windows can immediately use the new space.

### 4.1. Two Layers Must Expand

1. **Cloud disk capacity:** increase capacity in the ECS Console/API (e.g., 40 GiB → 80 GiB). Standard cloud disks **only support expansion**, not direct shrinking.
2. **Partition + filesystem:** once ECS exposes a larger disk, the OS still sees the old partition/filesystem size until expanded. Cloud Assistant can assist on supported OSes, or administrators can expand manually with disk tools.

~~~mermaid
flowchart LR
    D["ECS Cloud Disk\n40 GiB"] --> EXPAND["Resize disk in Console\n80 GiB"]
    EXPAND --> P["OS: partition may still be 40 GiB"]
    P --> FS["Expand partition / LVM / filesystem"]
    FS --> DONE["App can use new capacity"]
~~~

Before resizing: verify Disk ID, exact partition, filesystem type, LVM/RAID, complete a snapshot, and assess workload impact. Never run partitioning commands without positively identifying the device.

**Read-only inspection** examples on Linux:

~~~bash
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,UUID
df -hT
findmnt
sudo blkid
~~~

Depending on ext4, XFS, LVM, or NVMe partitions, expansion commands differ. Some older kernels/OSes require **offline resizing** or restarts. On Windows, rescan disks and run **Extend Volume** in Disk Management when partition layout allows.

### 4.2. More Capacity Does Not Automatically Mean Faster Disk Speed

I/O performance depends on **disk category, performance level, capacity, instance type IOPS/throughput caps**, and the application. If the instance type caps IOPS below the disk's capability, raising ESSD PL alone may not speed up the app. Measure I/O latency, queue depth, throughput, and actual caps before upgrading.

**A pre-resize snapshot** allows recovery to near the operation time, yet does not guarantee transactional consistency for an actively writing database. For critical data, take application/DB-aware backups and test restores.

## 5. Changing Image or Operating System Carries Higher Risk Than Changing CPU

Changing an image or OS may involve **OS migration**, **replacing the system disk**, or **re-initializing a disk**; do not lump them together as the same operation.

| Operation | System Disk Data | Data Disk Data | Impact |
|---|---|---|---|
| Change instance type | Normally preserved | Normally preserved | Requires reboot and driver/service checks |
| OS migration via supported tools | Aims to preserve data per migration rules | Scenario-dependent | Verify OS/app before and after |
| Replace system disk / Replace Operating System | **Old system disk released; data erased** | Usually retained, though requires remount and compatibility check | Must redeploy app; back up beforehand |
| Re-initialize system disk | Restored to initial image state; post-creation changes lost | Usually retained | Cannot be treated as a simple restart |

For example, suppose a Java server stores uploads at **`/var/uploads`** on the system disk. Replacing the system disk without moving uploads to OSS/a data disk or taking backups will permanently lose those files. Taking a system disk snapshot before OS changes is vital preparation; an old snapshot is not always usable as a direct rollback button onto a brand-new system disk.

**Operational principle:** OS and application configurations should be reproducible from scripts/images/IaC; important business data belongs on storage services with independent backups and retention policies, such as RDS, OSS, or properly managed cloud disks.

## 6. Stopping ECS: Standard Mode vs. Economical Mode

When selecting **Stop** in the ECS Console, Alibaba Cloud lets you choose a stop method and, for eligible instances, a **Stop Mode**. These are two separate choices:

- **Stopped By = Stop:** requests a graceful OS shutdown.
- **Stopped By = Force Stop:** cuts power abruptly, akin to pulling the plug; risks losing unflushed data and corrupting filesystems.
- **Stop Mode = Standard Mode:** keeps compute resources reserved while stopped; corresponding charges continue per contract/resource type.
- **Stop Mode = Economical Mode** (formerly *No Fees for Stopped Instances*): reclaims certain compute resources to cut costs, introducing capacity and public IP risks.

### 6.1. Comparing Retained Resources When Stopped

| Component | Standard Mode | Eligible Economical Mode |
|---|---|---|
| ECS instance ID | Retained | Retained |
| vCPU/RAM/GPU/FPGA capacity | Capacity allocation kept | Reclaimed; must be reallocated on Start |
| Private IP | Retained | Retained |
| Static/system-assigned public IP | Retained | **Released**; Start may assign a new IP |
| Associated EIP | Retained and may continue billing | Retained and may continue billing |
| System/data cloud disks | Retained and billed per attributes | Retained and billing continues |
| Snapshots | Retained per retention | Retained per retention, billed separately |
| Image license | Billing may continue | Certain license charges pause per policy |
| Application service | Stops serving | Stops serving |
| Restart certainty | Compute kept, low risk of capacity failure | **May fail to Start if type stock is exhausted** |

**Economical Mode supports only eligible instances**, typically pay-as-you-go VPC instances, including certain Spot instances; machines with local disks or persistent memory may be ineligible. Verify in the Console and documentation for your exact instance type.

### 6.2. Impact on Network Addresses

VPC **private IPs** are preserved across normal stop/start cycles per ECS documentation. However, if an ECS uses a **system-assigned static public IPv4**, Economical Mode releases that address. The next Start may assign a **different public IPv4**.

Consequences:

1. DNS A records pointing to the old public IP will break.
2. Partners whitelisting the old public IP will reject connections.
3. Scripts or clients hardcoding the public IP will fail to reach the server.
4. IP-targeted monitoring/alerts may raise false alarms.
5. An IP change does not remove the need to verify Security Groups, routes, TLS, and apps after Start.

For workloads needing a stable public address, consider an **Elastic IP Address (EIP)**. Because EIPs are standalone resources, they can still incur fees while ECS is stopped. For multi-node apps, route public traffic through **ALB/NLB** rather than pointing clients at a single ECS.

### 6.3. Is Shutting Down Inside the OS the Same as Economical Mode?

No. Running a **shutdown** command inside Linux/Windows does not automatically trigger Economical Mode. To apply that billing mode, initiate Stop via the **ECS Console**, API, or supported automation tools.

Example command inside the OS:

~~~bash
# Linux: check service status before issuing shutdown.
systemctl status shop-api.service
sudo shutdown -h now
~~~

This command only illustrates OS shutdown. Do not run on production without a maintenance window and handling for in-flight requests. To save pay-as-you-go compute costs with Economical Mode, use ECS-supported stop actions and confirm the selected mode at invocation.

### 6.4. Non-Negotiable Conditions When Saving Costs

Because Economical Mode releases vCPU/RAM, an ECS may **fail to Start due to zone stock depletion**, such as **`OperationDenied.NoStock`**. Therefore, avoid this mode for workloads without recovery plans or needing guaranteed startup at a fixed time.

Better-suited cases:

- Dev/staging servers running only during business hours.
- Long-term test machines with flexible startup windows.
- Stateless workers rebuildable via images/IaC if a type goes out of stock.
- Sandboxes scheduled to stop overnight with an owner responsible for handling Start failures.

Cases requiring caution:

- Single-node production APIs.
- Machines holding critical sessions, files, or queues solely in RAM/local disks.
- Partner integrations requiring stable public IPs while using system-assigned IPs.
- Systems with strict multi-minute RTO SLAs.

## 7. Billing After Restart, Stop, and Release

**Do not equate Stopped state with zero charges.** ECS bills typically encompass instance type, system/data disks, public bandwidth/EIP, image licenses, snapshots, traffic, and attached services.

| Cost Component | Running | Stop Standard | Stop Economical | Release |
|---|---|---|---|---|
| Pay-as-you-go compute | Billed | Usually still billed | **Compute billing pauses** per eligibility | Stops billing for released instance |
| Subscription ECS | Paid upfront by term | Term does not pause | Not applicable like pay-as-you-go | Per expiration/cancel rules; no default refund |
| Retained system/data disks | Billed | Billed | Billed | Retained disks still billed; deleted disks stop |
| Standalone EIP | Billed per config | May still be billed | May still be billed | Retained EIPs still billed |
| Snapshots | Billed by stored size | Still billed | Still billed | Retained snapshots still billed |
| Public outbound traffic | Billed on usage | Usually none while stopped | None while stopped | None from released instance |

Exact details depend on billing method, region, EIP/disk configuration, and current billing policies. For pay-as-you-go, **Stop Standard** keeps compute and related fees running; **Economical** can pause compute/eligible image licenses and system-assigned public bandwidth, while **disks/EIPs/snapshots still accrue fees**. Stopping a subscription instance does not extend its paid term.

### 7.1. Why Do Bills Still Arrive After Release?

Upon releasing an ECS, several associated resources have independent lifecycles:

- **Independent data disks** not set to delete with the instance detach and remain.
- **EIPs** disassociate and persist.
- **Manual snapshots** follow their own retention.
- **OSS buckets**, RDS, SLS, ALB, NAT Gateways, DNS, and other services are not deleted just because an ECS is released.
- Billing records can lag, so compare consumption timestamps against invoice periods before assuming charges are newly generated.

Audit sequence: **instance ID → disk IDs → EIP allocation IDs → snapshots → dependent services → billing details**. Document which items are kept for backups and who owns their ongoing storage charges.

## 8. Restart and Force Restart: Protecting Data and Applications

An **ECS Restart** may be required to activate a new instance type, hostname, or infrastructure changes. Per ECS documentation, **rebooting inside the OS is not equivalent to Restart from the Console/API** when platform changes await activation. Use whichever method the specific configuration change requires.

### 8.1. Risks During Restart

- In-flight requests on the ECS may be aborted.
- Active TCP, WebSocket, gRPC streams, and in-RAM sessions are lost.
- Background jobs, scheduled tasks, and message consumers may stop mid-transaction.
- Buffered/cached memory not yet flushed to disk can be lost during a forced restart.
- Applications take time to boot, connect to RDS/Redis, and warm up before becoming healthy.
- On a single-ECS system, a restart means total service downtime.

### 8.2. Graceful Shutdown Sequence

~~~mermaid
flowchart TD
    NOTICE["Confirm change window and owner"] --> DRAIN["Stop new requests / drain ALB backend"]
    DRAIN --> WAIT["Wait for in-flight requests, jobs, and transactions to finish"]
    WAIT --> SAVE["Flush logs, checkpoint, verify backups"]
    SAVE --> STOP["Restart / Stop ECS via proper method"]
    STOP --> BOOT["Start / wait for Running and OS boot"]
    BOOT --> APP["Verify app ready, DB, filesystem, metrics"]
    APP --> TRAFFIC["Return backend to traffic"]
~~~

For Java/Spring Boot applications managed by systemd, configure automatic startup:

~~~ini
[Unit]
Description=Shop API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=shop
WorkingDirectory=/opt/shop
ExecStart=/usr/bin/java -jar /opt/shop/shop-api.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
~~~

This is a minimal template; adjust runtime, JVM flags, secrets, user, and security hardening for production. **`systemd` enabled** ensures the process starts at boot, but does not prove RDS is reachable or the API is healthy. Pair with readiness checks and bounded retries.

In Spring Boot, enable **graceful shutdown** so active requests finish cleanly:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
~~~

Timeouts across the app, systemd, and load balancer must align; a `TimeoutStopSec` shorter than the app's graceful shutdown cuts it off mid-request. For jobs/consumers, ensure retries/idempotency and commit acknowledgments only after processing succeeds to avoid lost or duplicate work.

### 8.3. Normal vs. Force Operations

**Normal Restart/Stop** gives the OS and services time to free resources, flush disks, and close transactions. **Force Restart/Stop** acts like a sudden power loss: use it only when the OS hangs and normal methods fail after weighing the risks.

Never use Force as a "trick to speed up deployments." Before forcing a stateful machine, evaluate backups, corruption recovery, and recovery duration. Afterward, inspect journal/filesystems, DB integrity, application logs, and transactions.

## 9. Impact on Surrounding Services and Architecture

### 9.1. Single-Node Web/API ECS

Clients pointing directly at one ECS experience an **endpoint outage** during stop and boot. DNS still resolves, yet TCP/HTTP calls time out or return connection refused; retrying clients can trigger duplicate actions if APIs are not idempotent.

To minimize downtime:

- Run **at least two instances across appropriate zones** behind an ALB/NLB with health checks.
- Perform **rolling changes**: drain and upgrade node A, verify, then change node B.
- For major or risky instance type changes, **provision a new node** from image/IaC, cut traffic over, then retire the old node.
- Avoid storing user state solely in node RAM; use an external store or proper session design.
- Ensure health checks validate real processing readiness rather than just "TCP port open."

### 9.2. ECS and ALB

When ECS serves as an ALB backend:

1. Identify which ECS instances or IPs belong to the server group.
2. Stop routing new requests to the target node via drain/disable.
3. Wait for connection draining or in-flight request completion.
4. Execute Stop/Restart/Resize.
5. Once Running, verify port listening, readiness, and ALB backend healthy status.
6. Re-enable traffic only after all checks pass.

Never assume ALB guarantees zero downtime if there is only one backend, health checks are too lenient, or all backends are stopped simultaneously.

### 9.3. ECS, RDS, and Stateful Data

Changing an application ECS does not stop RDS, though abruptly terminating the app mid-transaction can cause:

- Database transaction rollbacks;
- Broken connection pools requiring re-establishment;
- In-flight jobs being reprocessed or lost without durable queues;
- Unsynced temporary OS files;
- Unflushed in-app cache state.

Proper design uses transactions, idempotency keys, durable queues/outboxes where needed, timeouts, and retries with backoff. If the ECS **itself hosts a self-managed database**, follow DB-consistent backup procedures before snapshots/restarts and maintain a recovery plan.

### 9.4. ECS, OSS, Containers, Auto Scaling, and Events

- **OSS** is independent of ECS; committed objects remain intact when ECS stops. In-flight uploads or image jobs may abort, so persist progress/checkpoints.
- **ACK containers** running on worker ECS nodes: stopping a node disrupts every pod scheduled on it. Drain the node via Kubernetes, respecting PodDisruptionBudgets, replicas, persistent volumes, and pod rescheduling capacity.
- **Auto Scaling Groups** may detect an unhealthy instance and replace it; manually stopping an instance can cause it to be removed from the group or trigger replacement policies. Coordinate maintenance with Auto Scaling, cooldowns, and lifecycle hooks.
- **Event-driven workers:** in-flight messages need retries and idempotency. Stopping ECS stops only the consumer, not the queue or event source receiving messages.
- **EIP and NAT:** changing public IPs can break partner whitelists; workloads requiring fixed outbound IPs need controlled egress designs.

### 9.5. Workload Impact Matrix

| Workload | Restart/Stop Impact | Minimum Preparation |
|---|---|---|
| Multi-replica stateless HTTP API | One backend temporarily unhealthy | Drain, keep sufficient replicas, verify readiness |
| Single HTTP API | Entire service stops accepting traffic | Maintenance window or add a second node |
| Queue-reading batch worker | In-flight jobs interrupted, retried | Checkpoints, ack-after-commit, idempotency |
| Self-managed database on ECS | Write outage and corruption risk if Forced | DB-aware backup, graceful shutdown, recovery plan |
| ACK worker node | Pods impacted, must reschedule | Drain, PDBs, sufficient cluster capacity |
| Bastion/management host | Active admin path lost | Alternate admin path, verify IAM/VPC |
| Dev/staging server | Developers temporarily paused | Notify users, Economical Mode if suitable |
| ECS with static public IP | IP may change on Economical Stop | Use EIP or announce DNS/allowlist updates |

## 10. Safe ECS Configuration Change Runbook

In production, ECS changes must be managed as auditable **changes**. The plan must specify risks, timing, impact, and recovery steps before clicking Console buttons.

### 10.1. Step 1 — Confirm Scope

Gather:

| Field | Example | Why Needed |
|---|---|---|
| Ticket and owner | `CHG-2026-108`, `team-commerce` | Approval traceability |
| Instance ID | `i-xxxx` (illustrative) | Prevent acting on the wrong host |
| Region, zone | `ap-southeast-1`, supported zone | Target right resource, check type availability |
| Billing method | Pay-as-you-go | Choose proper resize flow and Stop Mode |
| Current and target type | 2 vCPU/4 GiB → 4 vCPU/8 GiB | Determine effect and cost |
| Disks | System disk, data disk IDs | Plan backups and data safety |
| Network | VPC, vSwitch, private IP, public IP/EIP | Assess DNS/allowlists |
| Dependencies | ALB server group, RDS, OSS, queues | Plan draining and dependency checks |
| Downtime | 5–15 min internal estimate, must measure | Align maintenance window; never treat as Alibaba Cloud SLA |
| Rollback | Old type still available; image/snapshot; blue/green | Recover if change fails |
| Verification metrics | 5xx, health, latency, CPU/RAM, error logs | Determine change success |

**Never treat the restart duration in the table as an Alibaba Cloud SLA.** Actual time depends on OS, workload, configuration, image, and resource state.

### 10.2. Step 2 — Diagnose the Reason for Changing

Before scaling up, collect baseline and peak metrics:

- CloudMonitor: CPU, memory (if agent/metrics supported), disk IOPS/latency, network throughput.
- Application: RPS, p95/p99, JVM GC pauses, heap, error rate, thread pool saturation.
- RDS: connection usage, query latency, slow queries, lock contention.
- ALB: backend health, target response time, 4xx/5xx.
- Cost: runtime hours, instance/disk/bandwidth spend, remaining budget.

For instance, if CPU is 20% and RAM is 90% due to a heap leak, upgrading CPU/RAM only postpones the crash. If CPU hits 85% for 10 minutes at end-of-day while latency remains healthy, an immediate upgrade may be unnecessary. Good changes state a **measurable hypothesis**, e.g., "increase RAM to prevent OOM at 300 RPS," with a metric to verify it.

### 10.3. Step 3 — Prepare Backups and Recovery

1. Identify where data resides: cloud disks, local disks, OSS, RDS, or memory.
2. Verify **fresh snapshots** of system/data disks per policy, accounting for fees and completion time.
3. For active databases or files, perform application-consistent backups and verify restore ability rather than relying solely on live snapshots.
4. Store IaC definitions, image IDs, package/app versions, service configs, and secrets securely.
5. Confirm the target instance type is selectable, within quotas, and OS/driver-compatible.
6. Confirm an alternate admin channel, such as authorized ECS Workbench or Session Manager.
7. Define traffic halt/restore procedures, rollback triggers, and decision owners.

### 10.4. Step 4 — Execute the Change

Example **changing instance type on a pay-as-you-go ECS** via Console:

1. Open **ECS Console → Instances**, select the right region and instance ID.
2. Choose **All Actions → Upgrade/Downgrade → Change Instance Type** (menu labels may vary).
3. Pick a compatible target type and review estimated pricing.
4. If Running, drain the app first, then perform **Stop** as prompted; for type changes, usually pick **Standard Mode** to keep compute and minimize capacity-shortage risk on Start.
5. Confirm the instance reaches **Stopped**, apply the type change per prompts.
6. Click **Start**, wait for **Running**, and verify OS, devices, disk mounts, and application.
7. Run smoke tests, inspect health/metrics, and restore traffic only once checks pass.

For **subscription ECS**, the Console may schedule a restart or require stop/start depending on upgrade/downgrade rules; pricing and effective timing differ from pay-as-you-go. Follow the matching flow, save order confirmations, and track restart-required events. Per documentation, some changes take effect only after an ECS Console/API Restart; an in-OS reboot may not apply underlying platform changes.

### 10.5. Step 5 — Post-Change Verification

Never stop checking simply because the Console reads **Running**. A verification checklist should include:

| Check | How to Verify | Pass Criterion |
|---|---|---|
| ECS status | Console/`DescribeInstanceStatus` | Running with no pending modification tasks |
| CPU/RAM | `lscpu`, `free -h`, `Get-CimInstance` on Windows | OS sees expected specs |
| Disks | `lsblk`, `df -hT`, Disk Management | Disks, partitions, filesystems intact and mounted |
| Network | `ip addr`, routes, DNS, EIP, SG | Network paths match design |
| App process | `systemctl`/Task Manager, app logs | Process stable, no crash loops |
| Health | GET readiness or ALB health | Backend healthy |
| Data dependencies | RDS, OSS API, queue connectivity | Core business operations work |
| User journey | Smoke test login, browse, simulated order | Zero 5xx/corruption, no real live transactions |
| Performance | CPU/RAM, p95 latency, GC, RPS | Meets change goals |
| Billing | Cost page by instance ID/resource | New type/charges align with estimate |

An ECS with a new type but a **broken device name in `/etc/fstab`** may fail to boot. An ECS that boots without the Java service auto-starting will return application errors. Checks must span from infrastructure up to business journeys.

### 10.6. Step 6 — Monitor and Close the Change

Observe for an appropriate soak window after enabling traffic: error rates, latency, CPU/RAM, I/O, network, JVM memory, database connections, logs, and billing. If errors cross agreed thresholds, execute rollback/remediation per runbook. Mark the change **Completed** only when measurable criteria pass and operations signs off.

## 11. Workflow for Pausing and Restarting Dev/Staging Environments

Scenario: a pay-as-you-go staging ECS only needs to run from 09:00 to 18:00 on weekdays. The team wants to cut costs without losing data.

### 11.1. Pre-Checks Before Using Economical Mode

- ECS is in a VPC, type supports the mode, and has no local-disk/persistent-memory blockers.
- Critical data lives on cloud disks/OSS/RDS with backups.
- No production users depend on exact Start timing.
- Public endpoints do not rely on a system-assigned public IP that changes on Start.
- Fallback plan exists for **`NoStock`** or switching to another valid type.
- No critical overnight jobs will be missed.
- Other billable items such as RDS, EIPs, snapshots, ALB, and OSS still bill independently.

### 11.2. Controlled Shutdown

1. Notify staging users of downtime; disable running test pipelines.
2. Verify backups, let the app finish in-flight requests, and flush logs.
3. In the ECS Console, select **Stop → Normal Stop → Economical Mode** if eligible.
4. Watch transition **Running → Stopping → Stopped**.
5. Confirm compute billing pauses under the applied mode, while listing disks/EIPs/snapshots that continue billing.
6. Configure scheduled startup tasks and alerts if Start fails.

Alibaba Cloud **CloudOps Orchestration Service (OOS)** supports scheduled Start/Stop for tagged ECS instances. You can schedule non-production environments, verifying task timezones, RAM permissions, target tag filters, and Stop Mode settings.

### 11.3. Restart Procedure

1. Trigger Start via Console/OOS/API; if `NoStock` occurs, check zone capacity/types and fallback options.
2. Wait for Running, log into the OS, and confirm systemd services started.
3. Inspect private IP and public IP; update DNS/allowlists only if required by setup.
4. Run health/readiness and staging smoke tests.
5. Re-open test pipelines only after criteria pass and logs flow to monitoring.

**Fallback scenario:** if unable to Start due to resource shortage, avoid infinite retry loops. Switch to an available compatible instance type or rebuild a replacement from image/backups per plan, and notify stakeholders of endpoint changes.

## 12. Automation and APIs: Submitted Command != Completed Action

ECS APIs are typically asynchronous:

| API / Operation | Purpose | Post-Call Verification |
|---|---|---|
| `DescribeInstances` / `DescribeInstanceStatus` | Read instance state and metadata | Confirm exact ID/region and status |
| `StopInstance` / `StopInstances` | Stop machine, optionally choosing mode | Poll until `Stopped` |
| `StartInstance` / `StartInstances` | Start machine | Poll until `Running`, then app health |
| `RebootInstance` / `RebootInstances` | Reboot ECS | Wait for stable state, OS, and app |
| `ModifyInstanceSpec` | Change type/supported specs | Verify activation after required Stop/Restart |
| `ResizeDisk` | Increase cloud disk capacity | Verify disk size, then grow filesystem |
| `CreateSnapshot` | Create cloud disk snapshot | Wait for completion and verify recovery plan |
| `DeleteInstance` | Release ECS | Verify target, backups, and resource retention first |

Orchestration pseudocode—**not copy-paste API commands**:

~~~text
instance = describe_instance(account, region, instance_id)
assert instance.owner == approved_owner
assert change_approved and backup_verified
assert target_type in compatible_types(instance)

drain_traffic(instance)
wait_inflight_requests(timeout=300)
verify_app_quiesced_and_backup()

if instance.billing == "PayAsYouGo":
    stop_instance(instance_id, mode="STANDARD")
    wait_until_instance_state("Stopped")
    change_instance_type(target_type)
    start_instance(instance_id)
else:
    submit_change_following_subscription_flow(target_type)
    restart_via_ecs_when_required()

wait_until_instance_state("Running")
verify_os_cpu_memory_disks_network()
verify_application_readiness()
verify_rds_oss_dependencies()

if all_checks_pass:
    return_traffic(instance)
    monitor_metrics()
else:
    execute_prepared_rollback()
~~~

Real implementations need timeouts, retry limits, logging, idempotency against duplicate runs, least-privilege RAM scopes, billing/type/OS/region checks, and user-impact schedules. **Never retry create, delete, or modify commands solely on an HTTP timeout** without first checking the actual state of the previous request.

## 13. Safe Rollback and Instance Replacement

### 13.1. New Instance Type Underperforms or Fails

If the new type boots yet the application is unhealthy:

1. Stop routing traffic to the faulty node; capture logs to find root cause.
2. Check OS drivers, disk naming, systemd, JVM, memory flags, networking, and dependency connectivity.
3. If incompatible, revert to the previous type if available and supported by billing/change rules; note this is **a new modification that may incur charges**.
4. Boot and re-run full health/smoke tests.
5. If still broken, launch a replacement instance from image/backup or shift traffic to healthy available nodes.

Do not treat reverting instance type as an instant guaranteed rollback: the old type may be out of stock, require stop/reboot, or carry different billing.

### 13.2. Rolling Back Disk or OS

Rolling back a cloud disk via snapshot restores the **entire disk to the snapshot timestamp**, losing any writes made afterward. On a system disk, certain OS settings revert too. Do this only after deciding which data can be discarded or confirming newer application backups exist.

If you only need a few files, consider creating a **temporary disk from the snapshot**, attaching it to a rescue machine, and copying the needed files. That avoids reverting the entire disk containing newer updates.

When replacing an OS via replace system disk, the **old system disk is released**; prepare recovery from snapshots/images and app redeployment rather than expecting an undo button.

### 13.3. Blue/Green Instead of Modifying Live Machines Directly

~~~mermaid
flowchart LR
    LB["ALB"] --> BLUE["Blue: old-config ECS"]
    LB -. "Shift traffic after checks" .-> GREEN["Green: new type/image ECS"]
    BLUE --> DB["Shared RDS/OSS"]
    GREEN --> DB
    GREEN --> HC["Readiness / Smoke test"]
~~~

Launch a fresh ECS with the target image and configuration, connect dependencies, run tests, and shift backend/traffic at the ALB. On failure, route traffic back to the healthy Blue ECS. This minimizes single-machine resize downtime, at the trade-off of parallel runtime cost and requiring compatible data/schema handling.

If the release includes backward-incompatible DB schema changes, rolling back traffic will not restore the database/schema. Design backward-compatible migrations and separate database rollback plans.

## 14. Network and Bandwidth Changes Also Affect Applications

Changing instance type is not the only configuration change on ECS. Edits to **public bandwidth, EIP, private IP, Security Group, or ENI** can drop connections even without an OS restart.

| Operation | Possible Impact | Key Verification |
|---|---|---|
| Increase/decrease public bandwidth | Changes outbound limit/cost; cutting too low causes timeouts | Peak traffic, billing, partner SLAs |
| Convert static public IP to EIP | Changes public address lifecycle and billing | DNS, whitelists, routes, security |
| Unbind/rebind EIP | Temporary loss of public connectivity | Cutover plan, IP/ports, DNS TTL |
| Edit Security Group | Can instantly cut off SSH, APIs, or RDS | Cross-check allowlists and backup admin access |
| Edit vSwitch/ENI or routes | Can alter routing and outbound source IP | Bidirectional connectivity, DNS, NAT/ALB |
| Edit DNS records or hostname | DNS caching keeps clients on old address | TTL, certificates, service discovery |
| Change private IP (where supported) | Breaks service endpoints and internal consumers | App configs, DB allowlists, discovery |

Avoid combining multiple network edits with CPU/RAM resizing unless executing a single designed migration. Isolating changes makes root cause clear if errors arise. For ECS instances referenced by private IP, prefer service discovery or ALB over hardcoding IPs across services.

### 14.1. Boundary Between Infrastructure and Application Layers

Increasing public bandwidth will not speed up slow SQL queries. Upgrading to a stronger instance type will not fix a Security Group blocking RDS ports. Choose the right modification from measured **latency, throughput, CPU/RAM, disk, and network** metrics at each layer.

## 15. Monitoring, System Events, and Troubleshooting Table

### 15.1. Signals to Track

| Signal | Source | Response |
|---|---|---|
| ECS status Stopping/Stopped/Starting | ECS Console/API | Track progress and target state |
| CPU, memory, network throughput | CloudMonitor/agent | Evaluate new type and resource faults |
| Disk IOPS, latency, space, mounts | CloudMonitor, OS tools | Detect bottlenecks and resize filesystems |
| Application 5xx, p95 latency | SLS/APM/app logs/ALB | Confirm user-facing impact |
| ALB backend unhealthy | ALB console/health check | Drain, keep traffic off faulty nodes |
| OOM, kernel panic, filesystem errors | OS journal/serial console | Check compatibility and boot failures |
| ECS maintenance events | ECS system events/notifications | Plan restarts and configure maintenance behavior |
| ActionTrail instance edits | ActionTrail | Trace who or what triggered changes |
| Compute, disk, EIP costs | Billing/Cost Analysis | Compare pre- and post-change charges |

Alibaba Cloud generates **system events** for certain configuration and maintenance actions. For example, an event requiring restart to activate a spec change shows timing/progress. Per documentation, some pending restarts have deadlines and may be enforced by service policy afterward; do not assume a pending restart can sit indefinitely. Watch scheduled maintenance alerts and operational contacts.

### 15.2. Troubleshooting Matrix

| Symptom | Causes to Check | Resolution Direction |
|---|---|---|
| Target instance type missing in Console | Incompatible family, zone out of stock, billing restriction | Check supported types, zone, image, quotas |
| Instance type changed, OS still shows old CPU/RAM | Change not active until ECS Restart | Check task state; restart via Console/API per workflow |
| ECS won't Start after Economical Stop | Compute reclaimed, `NoStock`, overdue payment | Check API error; try another type or wait per plan |
| Public endpoint lost after Start | Static public IP changed after Economical Stop | Check new IP, update DNS/allowlists; consider EIP |
| ECS Running, API returns 502/503 | Java service didn't start, readiness fails, RDS/OSS broken | Check systemd, logs, ALB health, network, and DB |
| ECS stuck in Stopping | Slow OS shutdown, I/O, OS updates, or kernel hang | Check screenshot/console and logs; wait reasonably; Force only if necessary |
| After generation upgrade, won't boot or disk missing | Drivers/NVMe device names, `fstab`, unsupported OS | Use rescue console, switch `fstab` to UUID, controlled rollback |
| Cloud disk grew, `df -h` unchanged | Partition/filesystem not expanded | Check `lsblk`, filesystem type, run proper grow steps |
| SSH/RDP fails after network edit | SG, routes, public IP, OS firewall, stopped service | Inspect network-to-OS path; use backup admin path |
| App data corrupted after Force Stop | Unflushed cache, DB transactions, or filesystem error | Restore from backup and verify integrity |
| Bill remains high while ECS Stopped | Standard Mode or ongoing disk/EIP/snapshot fees | Verify stop mode and break down billing line items |
| ECS Released, bills continue | Remaining EIPs, disks, snapshots, supporting services | Reconcile resource inventory with billing and retention |
| Auto Scaling replaces node during maintenance | Instance marked unhealthy or ASG action fired | Coordinate ASG lifecycle hooks, instance protection, and maintenance plan |

### 15.3. Ordered Root-Cause Approach

1. **Confirm instance ID, account, and region** to avoid investigating the wrong host.
2. Inspect **ECS status, tasks, and system events** to see what step is active.
3. Inspect **OS boot, disk mounts, and network interfaces**.
4. Inspect **systemd/processes, logs, and readiness**.
5. Inspect **ALB, RDS, OSS, queues, and dependencies**.
6. Compare **before/after metrics** against your original hypothesis.
7. Execute rollback/Force/restore only after understanding data impact and recording the decision.

Example: if **HTTP 503** begins after a type change and the node is Running while Java failed to start, troubleshoot systemd/JVM first. If an ECS lacks a public IP after Economical Mode, do not change RAM or disks to fix a network issue.

## 16. Practical Scenario: Upgrading `shop-api` from 2 to 4 vCPUs

A Spring Boot service handles ~150 requests/second on two ECS instances behind an ALB. Each node has 2 vCPUs/4 GiB RAM. Peak CPU hits 90%, p95 latency rises, and RDS has spare capacity. The team wants to test 4 vCPUs/8 GiB.

### 16.1. Selected Approach

- Upgrade one ECS at a time so one backend remains serving.
- Prefer ECS-level restart mechanisms so hardware changes take effect.
- Store application sessions in a shared store, independent of node memory.
- Run smoke tests on the first node before touching the second node.
- Monitor healthy backend counts to stay above minimum capacity.
- Verify that if the remaining single backend cannot handle live load, add a temporary node or shed load first instead of taking half the cluster offline.

~~~mermaid
flowchart TD
    METRIC["Measure CPU / p95 / 5xx pre-change"] --> CHECK["Back up, check quotas, type, and rollback"]
    CHECK --> A["Drain ECS-A from ALB"]
    A --> AUP["Stop/Change Type/Start ECS-A"]
    AUP --> AHEALTH{"Is A healthy and metrics stable?"}
    AHEALTH -->|No| ROLL["Keep A out of traffic, fix or roll back"]
    AHEALTH -->|Yes| BACK["Return ECS-A to ALB"]
    BACK --> B["Drain and resize ECS-B"]
    B --> BHEALTH{"Is B healthy?"}
    BHEALTH -->|No| ROLL
    BHEALTH -->|Yes| MON["Monitor p95, CPU, errors, costs"]
~~~

**Failure scenario:** after resizing, ECS-A reports Running yet the JVM hits OOM due to mismatched JVM flags/heap or an incompatible I/O driver. Do not immediately stop ECS-B. Keep ECS-B serving, inspect logs, fix or roll back ECS-A, and proceed only with proof that A is stable.

### 16.2. Evaluating Results with Data

| Metric | Before (Assumed) | Post-Change Target (Assumed) | Meaning |
|---|---|---|---|
| Peak CPU per node | 90% | Under 70% at identical load | New type provides compute headroom |
| p95 latency | 900 ms | Under 450 ms | Improved user experience |
| HTTP 5xx | 0.8% | Under 0.2% | Service quality |
| Healthy backends | 2 | Never below approved maintenance floor | Availability control |
| Daily compute cost | Current bill | Within approved budget | Performance/cost trade-off |

These are **hypothetical numbers**, not Alibaba Cloud benchmarks. In real evaluations, compare under matching load and time windows, account for database/network influence, and document the added cost.

## 17. Sandbox Lab: Stop, Start, and Configuration Changes

**Prerequisites:** Pay-as-you-go ECS in a sandbox account using VPC and standard cloud disks, holding no real data, with a budget, owner, and proper permissions. If no sandbox account is available, complete the design, predictions, and Console walkthrough on paper without creating billable resources.

### Part A — Initial Inventory

1. Record region, zone, instance ID, type, billing method, RAM role, VPC, vSwitch, private IP, and static public IP/EIP if any.
2. Record system/data disk IDs, sizes, and whether release-with-instance is enabled.
3. On Linux, record output from read-only commands:

~~~bash
uname -a
lscpu
free -h
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,UUID
df -hT
ip -br addr
ip route
systemctl --failed
~~~

4. If a sample app runs, record HTTP health and active processes.
5. Define recovery criteria: instance Running, service auto-started, sample data intact, IP/routes valid.

### Part B — Comparing Stop Standard and Economical

1. Predict which components keep billing and which addresses persist in both modes.
2. Create a **snapshot** per class policy or verify data backups.
3. Perform **Stop Standard** via Console, watch transition to Stopped, test HTTP, and confirm it stops serving.
4. Start again; check OS, app health, IPs, and disk status.
5. If the type supports it and no critical data/dependencies exist, repeat with **Stop Economical**.
6. Observe differences across private IP, static public IP, and EIP, noting disk/snapshot/EIP charges can still continue.
7. If Start fails with `NoStock`, record the error and mitigation plan rather than Force-stopping or releasing needlessly.

### Part C — Changing Instance Type Within Scope

1. Pick a compatible target instance type in the Console and inspect new pricing.
2. Review the workflow, take backups, and pick a maintenance window.
3. Stop Standard if required, confirm Stopped, change type, and Start again.
4. Compare `lscpu`/`free -h` and metrics before/after; verify systemd, networking, and filesystems.
5. Record the downtime window and what happens if the old type is unavailable during rollback.

**Do not demonstrate Force Stop live**: analyze the risks and model on paper. Force Stop adds no learning benefit worth the data-loss risk.

### Part D — Disk Resize Planning Exercise

If provided a backed-up test cloud disk, preview the capacity resize action in the Console. Document the two steps **`ResizeDisk`** and **Expand partition/filesystem**. Use `lsblk`/`df -hT` to prove why growing a cloud disk does not automatically grow the filesystem.

Run partitioning commands only once an instructor confirms Disk ID, filesystem, backup, and restore path. Never reformat a populated disk just to finish an exercise.

### Part E — Release and Reconciliation

1. Stop the application and ensure test data is either disposable or backed up.
2. Check dependent resources; release the ECS per sandbox permissions and policy.
3. List remaining disks, snapshots, EIPs, OSS objects, or other services.
4. Inspect billing by region/resource ID after the billing cycle updates.
5. Mark resources released and assign owners for any retained backups.

**Pass criteria:** distinguish Stop Standard/Economical/Release; explain IP and billing impacts; prove the OS detects the new instance type after restart; log downtime and app health; document rollback steps; and reconcile remaining disks and charges.

## 18. Self-Check Questions

1. How do ECS Running and application healthy differ?
2. How does Restart from the ECS Console/API differ from rebooting inside Linux when applying a new instance type?
3. Why does changing vCPUs usually change RAM simultaneously via instance types?
4. Which checks are needed before switching to an instance type in a different family/architecture?
5. After resizing a cloud disk from 40 to 80 GiB, why does `df -h` still show 40 GiB?
6. Why isn't a cloud disk snapshot automatically an application/DB-consistent backup?
7. What does Standard Stop retain, and how is it billed?
8. What does Economical Stop release? Why can Start fail with `NoStock`?
9. Do private IP, static public IP, and EIP behave the same during Economical Stop?
10. Why drain a node from the ALB before restarting?
11. If an ECS runs a batch consumer, how should in-flight messages and retries be handled?
12. How is Force Stop riskier than Normal Stop?
13. How does Release differ from Stop regarding instance ID, system disk, and cost?
14. Why can bills still appear after Release for EIPs/snapshots/data disks?
15. With two ECS instances serving an API, why upgrade one node at a time and keep spare capacity?
16. What should you do if a new type activates yet the app is unhealthy?
17. Why does a system need a backup/rollback plan before changing images/OS?
18. Can Economical Stop be used for a single-node production service needing a multi-minute RTO? Which constraints must be checked?

**Hints:** (1) infrastructure state vs. business request readiness; (2) only ECS-layer restarts activate certain platform changes; (3) fixed type bundles; (4) zone, drivers/NVMe, OS, licenses, quotas; (5) partition/filesystem unexpanded; (6) active writes may lack transactional consistency; (7) retains compute and usually keeps billing; (8) reclaims compute and static public IP, Start depends on stock; (9) private IP/EIP kept while static public IP may change; (10) avoid dropping active requests; (11) checkpoints, idempotency, ack-after-commit; (12) lost buffers and possible FS corruption; (13) release deletes resources per options; (14) independent billing lifecycles; (15) keep service available; (16) drain, logs, rollback or replacement node; (17) replacing system disk wipes old data; (18) `NoStock`/IP risks and needing an RTO-compliant recovery path.

## 19. Official Alibaba Cloud Documentation

The documents below serve as references to verify features, limits, and procedures for your Alibaba Cloud ECS version. Regional availability, instance families, disk types, billing, and Console UI may change. In live deployments, verify against the exact resource and operation date.

- [ECS configuration change overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes): changing instance type, bandwidth, limits, and effective timing.
- [Change the instance type of a pay-as-you-go ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance): Stop Standard, resize, restart.
- [Upgrade or downgrade a subscription ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances): term-based resize, restart, and fee rules.
- [Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance): Normal/Force, Standard/Economical, and impacts.
- [Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode): released resources, IPs, billing, and Start failure risks.
- [Restart an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances): normal vs. forced restart, applying configuration changes.
- [Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance): disks/EIP/snapshots, billing, and release protection.
- [Resize a disk (Linux)](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks) and [Resize a disk (Windows)](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-windows-cloud-disks): increasing disk capacity and expanding filesystems.
- [Block storage performance](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance): IOPS, throughput, instance/disk limits.
- [Replace the operating system (system disk)](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance): system disk data loss and recovery.
- [ECS system events](https://www.alibabacloud.com/help/en/ecs/user-guide/summary): maintenance and restart events.
- [Reduce costs with scheduled startup and shutdown](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-scheduled-startup-or-shutdown-feature-to-reduce-costs): OOS and Stop/Start schedules.
- [Instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52): states, configuration changes, and ECS lifecycle.

To operate safely, tie every ECS change to a **measurable goal, designated owner, downtime plan, backup, application verification, and cost reconciliation**. Stop, Restart, and Release carry distinct consequences; choose based on your workload's data, availability, and recovery requirements.
