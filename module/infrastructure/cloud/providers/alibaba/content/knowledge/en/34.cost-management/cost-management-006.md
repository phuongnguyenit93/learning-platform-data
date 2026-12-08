# Combining Auto Scaling and Off-Hours Environment Shutdown Schedules

While learning and deploying applications on Alibaba Cloud, development (`dev`), testing (`test`), staging (`staging`), and demo environments typically only serve users during working hours. Yet ECS instances or worker nodes often keep running nights and weekends while generating zero useful transactions. Conversely, blindly stopping every VM at 18:00 to cut costs can trigger **Auto Scaling to spin instances back up**, lose temporary data, break CI/CD pipelines, or fail to bring environments back up in time the next morning.

This lesson belongs to the **Cost Management** chapter of module `CLOUD_PROVIDERS_ALIBABA`. Guided by safe design and operations on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and ApsaraDB RDS to containers, serverless, event integration, and observability—the goal is building a policy that **scales capacity up when needed, shrinks or stops resources when idle, and measures real cost savings** without degrading committed service levels.

Two related mechanisms are **not equivalent**:

- **Auto Scaling (ESS):** adjusts the count of ECS or supported resources in a **scaling group** via schedules (scheduled tasks) or measured conditions (event-triggered/target tracking tasks). Scale-in typically **removes or releases group-managed instances** per lifecycle rules, rather than merely halting the OS.
- **CloudOps Orchestration Service (OOS):** schedules **start/stop** actions on standalone ECS or supported resource types, with specific stop modes and billing behaviors. Never manually stop instances controlled by Auto Scaling or an ACK node pool via OOS, because the controller will recreate instances or replace nodes.

**Key takeaway:** reducing instance counts, putting VMs into `Stopped`, and actually halting compute billing are **three different outcomes**. Real savings require knowing **who owns the instance lifecycle**, the billing mode, which data must persist, and verified results on the bill.

## Learning Objectives

After this lesson, learners can:

1. Distinguish scheduled scaling, metric-based scaling, scheduled start/stop, and automatic scale-to-zero; choose the right technique per workload.
2. Design schedules for dev/test environments around local time, workdays, holidays, maintenance windows, and `keep-alive` exceptions.
3. Coordinate **minimum, maximum, and expected instance counts** with scaling rules so schedules and metrics do not fight each other.
4. Use OOS to stop **pay-as-you-go** ECS instances in Economical Mode when eligible, verifying which charges continue.
5. Ensure ECS/ACK, applications, CI/CD, RDS, OSS, storage, and networking **drain and start** in a safe order.
6. Calculate **instance-hours**, forecast savings, and verify via Expenses and Costs, resource tags, and monitoring.
7. Build guardrails, rollback workflows, and a lab proving environments start on schedule, scale under load, and stay off outside hours.

## 1. System Scenario and Optimization Challenge

Suppose an organization runs four environments:

| Environment | Purpose | Active Hours Needed | Initial Policy |
|---|---|---|---|
| `prod` | Customer orders, payments, event processing. | 24/7 per SLO. | Maintain safe minimum capacity; Auto Scaling adjusts to traffic, **never auto-scales to 0**. |
| `staging` | Release testing, integration, UAT. | Primarily workdays; occasional night tests. | Scheduled baseline + event-based scaling; exceptions for active test runs. |
| `dev` | Team or individual developer environments. | Monday–Friday, e.g., 09:00–18:00 Vietnam time. | Can scale groups to 0 or stop standalone ECS off-hours after verifying workloads. |
| `performance-lab` | Periodic load tests. | Per approved test schedule. | Provision before tests; monitor and release automatically afterward. |

Resources across these environments may include ECS (running Spring Boot), ACK workers, ALB, VPC, NAT Gateway, RDS, OSS, SLS, and backups/snapshots. Not everything saves money merely by stopping ECS:

- **Compute:** billed by usage duration or purchase commitment; can drop on scale-in or specific stop modes.
- **Disks and data:** system/data disks, snapshots, OSS objects, RDS storage, and backups have separate billing lifecycles.
- **Networking:** EIPs, NAT Gateways, ALBs, and data transfer can keep billing based on configuration.
- **Platform:** ACK management fees, managed databases, telemetry, and add-on services can persist even at zero pods/instances.
- **Licenses/commitments:** subscriptions, reserved capacity, or savings plans may carry fixed costs that do not vanish when VMs stop.

### 1.1. Relationship Between Controllers

~~~mermaid
flowchart TD
  CI[CI/CD + work schedule] --> POLICY[Policy controller / approved schedule]
  POLICY -->|Scheduled tasks| ESS[Auto Scaling group]
  POLICY -->|Scheduled start/stop| OOS[CloudOps Orchestration Service]
  METRIC[CloudMonitor: CPU / QPS / metric] -->|Event triggered| ESS
  ESS --> ECS[ECS in scaling group]
  OOS --> SOLO[Standalone dev/test ECS]
  ACK[ACK HPA + node autoscaling] --> NODES[ACK managed node pools]
  RDS[(RDS / OSS / SLS / backup)] -. depends on .-> ECS
  RDS -. depends on .-> SOLO
  FIN[Expenses and Costs + tagging] -. measures cost .-> POLICY
  OBS[ARMS / CloudMonitor / SLS] -. health + alerts .-> POLICY
~~~

**Avoid having multiple controllers mutate the same resource:** an ECS instance inside an ESS scaling group may be auto-recovered/recreated if capacity drops; calling OOS `StopInstance` directly on that member is not a reliable way to shut down a scaling group. Likewise, ACK nodes are managed through node pools and the cluster autoscaler and must be operated at the workload/node-pool tier.

### 1.2. Selecting Strategy by Resource Type

| Resource Type | Preferred Solution | Why? | Checks Required |
|---|---|---|---|
| Stateless ECS in ESS scaling group | Scheduled task adjusting minimum/expected capacity; metrics manage elastic burst. | Centralizes desired state through the owning controller. | Scale-in policy, warm-up, tags, lifecycle hooks, `min=0` support. |
| Standalone dev/test ECS | OOS scheduled start/stop using Economical Mode when eligible. | Preserves instance identity and disks while cutting off-hour compute. | Pay-as-you-go/VPC, supported family, restart stockout risk. |
| ACK worker nodes | Kubernetes workload scaling + ACK node autoscaling/node pool policies. | Pod scheduling and node lifecycles are coupled. | HPA `minReplicas`, PDBs, DaemonSets, local storage, cluster fees. |
| Dev/test RDS | Evaluate OOS stop/start **only for eligible RDS types**. | Stopping a DB cuts some fees differently from ECS. | Engine, edition, billing, backups, storage, HA, restart behavior, SLA. |
| OSS, snapshots, backups | Lifecycle/retention policies, storage class and size tuning. | No "stop OSS" switch equivalent to stopping ECS. | RPO/RTO, compliance, retrieval, API/egress fees. |
| ALB/NAT/EIP/SLS | Tune specs or release when truly unused via IaC/change review. | Baseline fees can persist even with 0 backends. | DNS/network dependencies, log retention, rebuildability. |
| Event/serverless workloads | Native event/concurrency scaling. | Avoids keeping idle VMs running for sparse tasks. | Startup latency, concurrency, timeouts, quotas, per-invocation pricing. |

## 2. Scheduled Scaling and Metric-Based Scaling Complement Each Other

ESS supports **scheduled tasks** that trigger a scaling rule at a set time or directly adjust a scaling group's **Minimum, Maximum, and Expected Number of Instances**. It also supports event-triggered / target tracking tasks adjusting capacity when CPU or other metrics cross thresholds.

### 2.1. Understanding Minimum, Maximum, and Expected Capacity

| Attribute | Meaning | Effect on Shutdown Schedules |
|---|---|---|
| `MinSize` / Minimum Instances | Floor ESS must maintain. | If left at 1, the group cannot stay steadily at 0. |
| `MaxSize` / Maximum Instances | Ceiling the group may scale up to. | Caps cost/quota during business hours and off-hours. |
| `ExpectedNumber` / Expected Instances | Target instance count when enabled on the group. | Scheduled tasks update this to drive capacity up or down. |
| `Scaling rule` | Step or target-tracking rules driven by metrics. | Allows elastic bursts above baseline within min/max. |
| `Scheduled task` | Task executing at fixed/recurring times. | Shifts baseline between business hours and off-hours. |
| `Cooldown` / warm-up | Prevents thrashing and waits for instances to initialize. | Must be budgeted into pre-workday startup schedules. |

Per **Auto Scaling – Overview of scheduled tasks** (17/07/2026), if a scaling group **did not enable Expected Instances at creation**, scheduled tasks can only configure min/max; if **expected instances is enabled**, setting min/max in a task also requires setting expected, or the activity may be rejected. Inspect the actual group configuration before applying templates.

### 2.2. Base + Elastic Capacity Pattern

Instead of letting CPU rules and scheduled tasks fight over desired count, split responsibilities:

- **Scheduled task:** sets the **minimum baseline** for work hours and off-hours.
- **Target tracking/event-based scaling:** expands/contracts **elastic capacity** above baseline within min/max.
- **Cost guardrail:** bounds upper limits, instance types, regions, and total spend.

Example `staging` needing 2 ECS during UAT hours and bursting up to 5 during tests:

| Phase | Min | Expected | Max | Metric-Based Scaling |
|---|---:|---:|---:|---|
| Before UAT | 0 | 0 | 2 | Disabled or policy-gated; if active, could trigger scale-out. |
| 08:30–18:30 workdays | 2 | 2 | 5 | Scales out under load and never scales in below 2. |
| After UAT | 0 | 0 | 2 | Must prevent stale metrics/alarms from relaunching unwanted nodes. |

Official **Best practices for coordinating scheduled and event-triggered tasks** (17/07/2026) warns that updating only **Expected Instances** can be overwritten by target-tracking/event tasks before scaling finishes. The recommended pattern sets **both Minimum and Expected Instances** to protect the baseline while event tasks expand above it.

**Caution:** setting `min=0` and `expected=0` **does not guarantee staying at zero** if an active event-triggered rule can still raise `expected`. To reliably stay at 0 off-hours, add trigger guardrails—such as tightening max on schedule where valid, pausing event tasks via workflow, or separating groups by purpose. Verify afterward that the group does not self-relaunch.

### 2.3. Never Apply a Rigid Zero Rule to Production

In `prod`, scaling to 0 breaks SLOs. An ALB backend group must maintain healthy replicas, AZ fault tolerance, and capacity for background traffic or unannounced webhooks. Thus the typical choice is a **non-zero floor + scheduled baseline + elastic burst**. Dev/test environments with predictable schedules can use `min=0`, provided they **prewarm before work hours** and support manual on-demand start.

~~~mermaid
flowchart LR
  WK[Work hours / UAT] --> BASE[Scheduled task sets min + expected]
  LOAD[CPU / QPS / custom metric] --> BURST[Event-triggered scaling]
  BASE --> GROUP[ESS Group]
  BURST --> GROUP
  GROUP --> CAP[Actual capacity: within min/max]
  CAP --> HEALTH[Verify ECS + ALB + app]
  HEALTH -. alert .-> WK
~~~

## 3. Scheduling: Local Time, Holidays, and Startup Buffers

### 3.1. Example Schedule in Vietnam

Suppose a team works **Monday–Friday, 09:00–18:00 (Asia/Ho_Chi_Minh, UTC+7)**. The environment needs 20 minutes to provision ECS, boot Spring Boot, connect to RDS, and pass synthetic API checks. A practical schedule is:

| Local Time | Action | Goal |
|---|---|---|
| **08:40** | Scheduled scale-out / OOS start. | Allow warm-up buffer before 09:00. |
| **08:40–09:00** | Boot, readiness, smoke tests, sync secrets/configs. | Environment healthy when users arrive. |
| **09:00–18:00** | Target tracking/Auto Scaling by metrics and policy. | Adjust capacity to load within budget bounds. |
| **18:00–18:20** | Wait for CI/CD/tests to finish, drain connections, persist state. | Avoid cutting active sessions/transactions. |
| **18:20** | Scheduled scale-in or OOS stop. | Cut off-hours compute. |
| **Off-hours / weekends** | Hold approved floor, monitor alarms and exceptions. | Prevent unintended relaunches while retaining emergency override. |

The **08:40/18:20** times are illustrative and depend on actual usage; a scaling task firing does not mean the application is immediately **Ready**.

### 3.2. Auto Scaling Cron Uses UTC

Auto Scaling's **Overview of scheduled tasks** specifies 5-field cron expressions (minute, hour, day-of-month, month, day-of-week) evaluated in **UTC+0**, requiring conversion from local time.

Example daily marks (prior to filtering Saturday/Sunday):

~~~text
08:40 Asia/Ho_Chi_Minh  = 01:40 UTC  -> 40 1 * * ?
18:20 Asia/Ho_Chi_Minh  = 11:20 UTC  -> 20 11 * * ?
~~~

**Do not blindly deploy daily crons if the goal is weekdays only.** Use weekly recurrence (Monday–Friday) or verify the exact day-of-week syntax against current UI/documentation; inspect weekday numbering, holiday calendars, and *Execution Time Preview* before enabling. Some docs use different weekday conventions, so never guess solely from Linux crontab habits.

- If teams operate in time zones with **DST**, plan schedule adjustments around daylight saving transitions; fixed UTC does not automatically track local DST shifts.
- For Auto Scaling cron tasks, **first execution** and **recurrence end time** must align; docs specify `Executed At` cannot exceed **90 days** from task creation/modification. Check how the platform handles recurrence for long-running tasks.
- A single cron scheduled task runs **at most once every 5 minutes**; do not abuse rapid crons to simulate event-based scaling.
- Account for **public holidays, weekend load tests, night shifts, customer demos, and migrations**. Require an owner-approved time-bound exception that automatically reverts to the standard policy.

### 3.3. Precedence Rules When Schedules and Metrics Collide

Shutdown schedules and metric scaling can enter a tug-of-war:

~~~text
18:20 scheduled task sets expected=0
18:20:30 event-triggered task sees high CPU from end-of-day batch
18:21 Auto Scaling raises expected/instances
18:30 controller tries to shut down again
... resources thrash up and down, causing errors and wasted spend ...
~~~

**Resolution:** define explicit order and ownership:

1. Off-hours with **no needed traffic**: pause batches/tests safely, lower HPA/metric triggers, or cap capacity per ESS capabilities. Verify the group converges to 0 without relaunching.
2. Off-hours with **legitimate tests or background jobs**: do not force 0; retain baseline instances or move jobs to scheduled serverless/workers per SLA.
3. Work hours: set min/expected to prewarm, then let metric scaling expand above baseline under load.
4. When on-call **overrides** the schedule during an incident: use a tracked override flag/record with owner, reason, TTL, and audit log. Never permanently break the schedule for a one-off demo.

**Remember:** Auto Scaling is the desired-state controller. Mixing a scale-down schedule with manual `StopInstance` calls on group members violates ownership boundaries.

## 4. Practice A: Scheduled Tasks on an Auto Scaling Group

This option suits **ESS-managed ECS groups**. Steps below follow 2026 Auto Scaling console capabilities; exact tab names may vary. Practice on a lab scaling group holding no production data first.

### 4.1. Prepare the Scaling Group

1. **Inspect the current group:** account, region, VPC/vSwitch, security groups, instance configuration, launch template, tags, health checks, Min/Max/Expected Instances, and scaling rules. Operate only on resources with clear owners.
2. **Verify workload nature:** instances are stateless or persist data to OSS/RDS/NAS with proper backups. Never rely on unique data living solely on a member instance's local disk.
3. **Check billing and costs:** ECS may be pay-as-you-go, subscription, or spot; group scale-in behaves differently from Stop. Review lifecycle/release policies, disk retention, load balancer registration, and warm-up.
4. **Define bounds:** active hours, min/max instance counts, zone/instance-type limits, budget, provisioning time, and resources that stay alive off-hours.
5. **Automate app readiness:** startup scripts/launch templates, secret injection, dependency startup, ALB health checks, and logging/monitoring. If new instances need manual setup, scale-to-zero schedules will break recovery.

### 4.2. Create Pre-Workday Scheduled Scale-Out

In **Auto Scaling console → Scaling Groups → select group → Scaling Rules and Tasks / Scheduled Tasks → Create Scheduled Task**:

1. Give a searchable name: `dev-shop-ess-start-workday`.
2. Select `Scaling Method = Configure Number of Instances in Scaling Group` if supported.
3. For lab groups with Expected Instances enabled, set **Minimum = 2, Expected = 2**, and Maximum high enough for bursts (e.g., 4 or 5) per group validation.
4. Set `Executed At` to **08:40 Vietnam time** converted per UI timezone/cron settings, recurring on workdays.
5. Set the scheduled task retry window per policy and define on-call alerts if scale-out fails.
6. Verify **first run, recurring next run, and policy impact**, then check scaling activities and ECS instances to confirm execution.

If the group **did not enable Expected Instances** at creation, omit expected fields from the template above; adjust min/max or scaling rules as permitted by docs, ensuring 2 instances reach Ready after warm-up. Confirm exact options for your group type.

### 4.3. Create Scheduled Scale-In and Verify Convergence

Create a second task `dev-shop-ess-stop-workday`:

- Run at **18:20 on workdays**, after the drain window.
- For environments permitting scale-to-zero, set **Minimum = 0, Expected = 0** and an appropriate Maximum cap. To reliably block off-hours scale-out, check event-triggered policies and max bounds—never assume updating `expected` guarantees zero.
- For environments needing a background worker, set **Minimum = 1, Expected = 1** to keep serving scheduled jobs.
- Enforce stop preconditions: no critical running jobs, no unique local disk state, workload readiness allows scale-in, and backups exist.

**Crucial distinction:** on scale-in, ESS can remove or release ECS instances per group/lifecycle rules. That is **not the same** as stopping an ECS instance and retaining its instance ID + system disk in Economical Mode. For instance-stored data, verify storage/lifecycle policies; never enable scale-to-zero if losing a member instance loses data.

### 4.4. Coordinating Target Tracking / Metric Scaling

Example CPU target tracking with Min=2 during work hours and Max=5:

| Time | Min | Initial Expected | CPU Metric | Expected Behavior |
|---|---:|---:|---|---|
| 08:40 | 2 | 2 | Low | Prewarm 2 ECS. |
| 10:00 | 2 | ≥2 | High | ESS scales out to 3–5 per policy. |
| 16:00 | 2 | ≥2 | Low | ESS scales in, never below 2. |
| 18:20 | 0 | 0 | High due to lingering job | **Conflict possible**; must handle job/metric task. |
| 19:00 | 0 | 0 | Idle | Group settles at 0 if no rule raises it. |

Do not treat `CPU < 30%` as proof an environment is safe to shut down. Active build jobs, held test sessions, crons, queue backlogs, or long transactions may still be running. Measure **active business work** and enforce graceful draining before cutting capacity.

### 4.5. Idempotency and Failure Recovery

- Give scheduled tasks **stable logical names/purposes** instead of creating duplicate tasks on every CI/CD run. Use IaC/state or reconciliation to update existing tasks.
- Stopping jobs does not prove capacity actually dropped; verify **actual instance count, scaling activities, and ALB backend health**.
- On quota or zone stockout errors, configure approved multi-AZ instance types/vSwitches, extend prewarm windows, or adjust design.
- For alerts when instance count drops below baseline, separate **work hours** from **off-hours** to prevent nightly false alarms.
- For incidents, provide a **manual override** with scoped permissions and TTL; never delete scheduled tasks without an audit trail.

## 5. Practice B: OOS Scheduled Stop/Start for Standalone ECS

For dev/test instances **outside scaling groups and node pools**, Alibaba Cloud **CloudOps Orchestration Service (OOS)** automates scheduled start/stop. Per OOS docs updated September 2026, scheduled startup/shutdown tasks support **ECS and selected ApsaraDB RDS instances** per service capabilities, with schedule, timezone, stop mode, and rate control options.

### 5.1. ECS Economical Mode: When Does It Actually Save Money?

| ECS State | Compute Billing | Storage / Network / Risks |
|---|---|---|
| `Running`, pay-as-you-go | Billed per compute specification. | Disks, EIPs, snapshots, and add-ons bill separately. |
| `Stopped`, **Standard Mode** (pay-as-you-go) | **Compute charges can continue** as if running. | Data and capacity retained; restarts are usually more reliable. |
| `Stopped`, **Economical Mode** (eligible pay-as-you-go) | Stops vCPU/memory/GPU and eligible compute charges per rules. | **Disks, EIPs, snapshots**, and other components continue billing; system-assigned public IPs may change on start. |
| `Stopped`, subscription | Subscription cost remains tied to prepaid term; stopping does not refund fees. | Dependent storage/network fees remain; stopping does not cut committed compute spend. |
| ECS **released** | Compute billing stops for released instance. | Releases system/data disks, metadata, and data per release policy; never use as a data-preserving stop. |

**Economical Mode eligibility** per ECS docs: **pay-as-you-go** instance (including applicable spot cases), **inside a VPC**, instance family **without local disks**, and **not using persistent memory**. When stopped in this mode, compute capacity returns to the region's pool; if stock runs out, **restart can fail** (`OperationDenied.NoStock`). System-assigned ECS public IPs may be released and change on restart; EIPs retain their network identity per config yet continue incurring charges.

**Common mistake:** running `shutdown`, `halt`, or `poweroff` inside the OS **does not trigger Economical Mode**; you must stop via **ECS console/API/CLI or OOS** with the right stop mode. Also do not assume Economical Mode took effect merely because the Stop API returned success: for ineligible instances, the platform may fall back to Standard Mode without throwing that error; verify actual stop mode afterward and check real billing.

### 5.2. Creating a Schedule in OOS

Safe workflow per **CloudOps Orchestration Service – Scheduled startup/shutdown**:

1. **Tag standalone ECS instances** approved by owners, e.g., `environment=dev`, `auto_schedule=true`, `owner=platform-lab`. If selecting by tags, restrict tag-editing permissions so unauthorized users cannot pull production instances into scope.
2. Open **OOS → Common O&M Tasks → Scheduled startup/shutdown → Create**.
3. Enter **Task Name**, select **Execution Cycle**, **Task Type** (`Startup Before Stop` or `Stop Before Startup`), **Time Zone**, **Shutdown time**, **Startup time**, and end date.
4. Select **Resource Type = ECS**, targeting verified instances by tag or explicit list in the target region. For multi-region setups, check **Quick Setup → scheduled startup/shutdown**.
5. Choose **Stop Mode = Economical Mode** if instances are eligible and the environment accepts restart risk; otherwise use Standard Mode without **claiming Economical Mode compute savings**.
6. Under **Advanced Options**, set rate control/concurrency/batching and error thresholds to avoid bulk stop/start storms.
7. Save the task, inspect **Execution Time Preview**, **Pending Executions**, and **Historical Executions**; pilot on one lab VM before expanding.
8. After each cycle, verify instance state, stop mode, app health, and billing to confirm the task achieved its goal.

**Note:** OOS handles scheduled API invocations, not OS-internal service recovery. Configure `systemd`/container runtimes/Java services and startup dependencies so booted VMs recover cleanly without manual intervention.

### 5.3. CLI Example to Understand Stop Mode (Do Not Run on Production)

Below is an **API illustration** from ECS documentation. Run only on lab instances you own once you understand the impact:

~~~bash
# Replace with lab region and instance ID; Stop genuinely interrupts workloads.
aliyun ecs StopInstance \
  --RegionId cn-hangzhou \
  --InstanceId i-example-lab-instance \
  --StoppedMode StopCharging \
  --ForceStop false \
  --DryRun false
~~~

- `StoppedMode=StopCharging` requests Economical Mode, whereas `KeepCharging` selects Standard Mode.
- `ForceStop=false` performs a graceful OS shutdown; avoid force-stopping by default to prevent unflushed data loss.
- `StopInstance` is **asynchronous**: `Stopping` is not yet `Stopped`. Poll `DescribeInstances` or `DescribeInstanceStatus` to confirm.
- Cost savings occur only when **Economical Mode** actually takes effect, not simply seeing `Stopped`. After starting, verify inventory, IP addresses, health checks, and dependency connectivity.

### 5.4. Restart Risks

| Risk | How to Detect | Prevention |
|---|---|---|
| No capacity for instance type/AZ | `OperationDenied.NoStock` or start fails. | Prewarm earlier; keep pre-approved alternate instance types/AZs. |
| Public IP changes | Health checks/DNS/clients still hit old IP. | Use EIP or ALB/DNS abstractions; account for remaining fees. |
| Service fails to auto-start | ECS `Running` yet API health fails. | `systemd` restart policies, cloud-init, secret/config checks, readiness probes. |
| Disk full or fsck needed | Boot/service fails post-shutdown or patching. | Monitor CloudMonitor/logs; check storage and backups beforehand. |
| CI/CD or tests need evening access | Users report aborted tests. | Provide TTL-based overrides and request workflows; avoid cutting active jobs. |
| Unique state stored locally | Interrupted/lost data from improper stop. | Back up, externalize state, and use Standard Mode or exclude from stopping. |

**Clear distinction:** a **standalone ECS stopped in Economical Mode** retains system/data cloud disks and private IPs per rules, whereas an **instance scaled in/released by ESS** follows group lifecycle rules and can lose disks. Never use "stop" and "scale-in" interchangeably in runbooks.

## 6. ACK and Dependencies: Scaling Applications Differs from Scaling Nodes

An **ACK** architecture has at least two elastic layers:

1. **Workload/pod scaling:** Deployment replicas or HPA scaling based on CPU, traffic, or custom metrics.
2. **Node scaling:** ECS node counts adjusting in node pools as Pod scheduling demand and cluster policies allow.

Saving money off-hours requires controlling **both**. If HPA keeps 10 pods running at night, the node autoscaler will keep or re-add nodes. If the node pool is forced to 0 while Deployments still demand 10 pods, pods fall into `Pending` and the cluster autoscaler tries provisioning nodes again.

### 6.1. Safe Off-Hours Scale-Down Sequence in ACK Dev/Test

1. Snapshot state: namespaces, Deployments, ReplicaSets, HPA, node pools, `PodDisruptionBudget`, pending jobs, storage/PVCs, and services.
2. Wait for CI/CD, migrations, integration tests, and queue consumers to finish by deadline; allow owners to request `keep-alive`.
3. Stop new work intake or enter maintenance mode, draining gracefully so in-flight transactions finish cleanly; verify drain and backups.
4. Adjust **desired replicas / HPA `minReplicas`** of **approved workloads** down or to 0. Manually patching `Deployment.spec.replicas` will be overwritten by HPA/GitOps; coordinate through controllers and declarative state.
5. Let ACK node autoscaling shrink nodes or adjust pool policies via supported mechanisms; **never stop worker ECS nodes directly with OOS**.
6. Inspect `Pending` pods, node lifecycle, load balancer health, and resource group state. Never delete nodes holding local/`hostPath` data or stateful workloads without migrating data first.
7. Off-hours, monitor for unexpected node launches, ECS instance-hours, logs, and alerts triggered by intentional scale-down.

Per 2026 **ACK node pool** docs, when a node pool scales in, the platform can **release ECS nodes and lifecycle-bound disks**, permanently wiping local disk data. Store durable state in properly managed PVCs/storage backends, never relying solely on `hostPath` for business state.

### 6.2. Next-Morning Startup Sequence

1. Verify RDS/Redis/OSS data dependencies and network connectivity are ready; start dependencies first if scheduled separately.
2. Restore node pool policies/capacities and wait for ECS nodes to join and become `Ready`.
3. Restore HPA/replica targets to business-hour levels; check image pulls, secrets, configs, DNS, and readiness.
4. Wait for rollouts to reach `Available`, smoke-test APIs through ALB, and run a safe synthetic transaction.
5. Re-open traffic/test runners, confirm fresh metrics/alerts arrive, and alert on-call if readiness misses the morning deadline.

### 6.3. Components You Cannot Simply Assume Are "Switchable Off"

| Component | Caution |
|---|---|
| ACK control plane / managed components | Cannot be stopped like arbitrary ECS workers; cluster/management fees may persist. |
| CoreDNS, CNI, monitoring, ingress controllers | Usually required for cluster boot and operation; never scale to 0 if critical functions break. |
| Persistent Volumes / NAS / OSS | Have independent lifecycles, charges, and permissions; never delete data just to drop nodes. |
| RDS/Redis | Stopping breaks active callers, backups, and tests; requires ordering and engine-specific policies. |
| ALB/NAT/EIP | May continue billing even with zero backend nodes; changes require IaC/review. |
| HPA, GitOps/ArgoCD, KEDA (if used) | Controllers reconcile replicas back up if declarative desired state is unchanged. |
| CronJobs, scheduled tests, MQ consumers | Can wake workloads off-hours; need matching schedules or explicit pauses. |

Cost optimization is not "as few pods as possible," but **the right resources at the right time without losing recoverability**.

## 7. Stopping Databases and Ordering Dependencies Safely

OOS documents scheduled startup/shutdown for **ECS and ApsaraDB RDS**. That **does not mean every RDS edition/engine/billing mode can be stopped** or that stopping eliminates all charges. Verify start/stop support and billing rules for the **exact instance** before scheduling it.

Example dev/test environment:

~~~mermaid
flowchart TD
  subgraph Down["Off-hours shutdown"]
    A[Stop accepting new tests/jobs] --> B[Wait and drain requests]
    B --> C[Flush data, verify backups]
    C --> D[Scale down apps/consumers]
    D --> E[Stop ECS and eligible resources]
    E --> F[Stop DB last if supported]
  end
  subgraph Up["Pre-workday startup"]
    G[Start DB/cache/dependencies]
    G --> H[Wait for health and schema]
    H --> I[Start ECS or scale nodes]
    I --> J[Wait for app readiness + smoke test]
    J --> K[Open CI/CD and traffic]
  end
~~~

For **stateful** services (RDS, data on ECS), verify backups/snapshots match RPO, no active transactions remain, and no cron jobs fire post-shutdown. OSS and serverless/event pipelines lack a stop switch; you may need to pause producers/consumers or drain event backlogs when business hours resume.

**Data warning:** if off-hours producers keep pushing messages into RocketMQ while consumers scale to 0, backlogs and fulfillment latency grow. If SLAs mandate 15-minute processing, you **cannot** simply leave consumers off for 14 hours. Keep a baseline worker, use event-driven Function Compute where suitable, or revise the SLA via business sign-off.

### 7.1. Why Orchestrated Ordering Beats Two Independent Clocks

If "DB stops at 18:00" and "app stops at 18:20," the app throws continuous database errors for 20 minutes, triggering alerts and retry storms. Conversely, if "app starts at 08:40" and "DB starts at 09:00," the app fails morning readiness.

Use a **multi-step runbook with postcondition checks**: stop workloads before dependencies, start dependencies before workloads, verify health at each step, and include timeouts/fallbacks. If separate scheduled tasks are used, leave generous buffers, monitor states, and handle holiday or OOS job delays safely.

### 7.2. Valid Exceptions

| Exception | Handling |
|---|---|
| QA running overnight automation | Time-bound `keep_alive_until` override with owner, reason, and expiry. |
| Early-morning customer demo | Prewarm earlier and run synthetic checks ahead of the demo. |
| Pre-holiday migration or backup | Block scale-in until the job completes and gets signed off. |
| Production incident needing staging for debugging | On-call holds staging temporarily without breaking long-term schedules. |
| Multi-timezone testing teams | Schedule per team/workload rather than hardcoding 18:00 Vietnam time. |
| Unbacked-up or non-rebuildable stateful resources | Exclude from shutdown schedules until data safety prerequisites pass. |

## 8. Security and Guardrails for Automated Stop/Start

A shutdown schedule is **mutation automation with blast radius**. A bad policy or mistyped tag can halt production, trigger cascading failures, or cause data loss. Manage cost automation under formal change management.

### 8.1. Tagging and Resource Selection Criteria

Example organizational tag standard:

~~~yaml
# DESIGN POLICY ONLY; not a valid OOS/ESS configuration file.
resource_classification:
  required_tags:
    environment: [dev, test, staging, production]
    owner: "team-identifier"
    cost_center: "FINOPS-CODE"
    managed_by: [ess, oos, ack, terraform]
  opt_in_schedule:
    auto_schedule: "true"
    schedule_profile: "vn-office-hours"
  protected_tags:
    business_critical: "true"
    data_persistence: "stateful"
    skip_auto_stop: "true"
    keep_alive_until: "timestamp-with-timezone"
  exclusion:
    - "environment == production"
    - "business_critical == true"
    - "skip_auto_stop == true"
    - "owner is missing"
    - "resource is in active incident / maintenance"
~~~

This is only a **policy concept**, not YAML natively executed by cloud consoles. Enforce it via custom checks, IAM restrictions, and lab testing. Tag `environment=dev` **alone is insufficient** to permit stopping; require **explicit opt-in** (`auto_schedule=true`), allowlists, or owner-approved policies.

Controls to enforce:

- **Tag spoofing:** principals able to edit tags must not pull critical instances into OOS scheduler scope without approval.
- **Environment promotion:** if a `dev` ECS is temporarily pressed into a production incident, the scheduler must recognize its protected status before stop time.
- **New resources:** auto-created ECS or ACK nodes may lack proper tags; enforce tagging in IaC/launch templates and detect drift.
- **Ownerless resources:** default to **do not auto-stop** until classified, rather than guessing "must be forgotten."
- **Override TTL:** off-hours exceptions must auto-expire and log reason/approver so environments do not stay running indefinitely.

### 8.2. RAM Least Privilege and Auditing

Separate roles by duty:

| Role | Permissions to Consider | Should Not Have |
|---|---|---|
| `schedule-admin` | Create/edit/enable/disable OOS or ESS scheduled tasks for approved targets. | Broad unrelated account-admin rights. |
| `schedule-execution-role` | Start/Stop target ECS or adjust ESS groups per exact supported actions/resources. | `AdministratorAccess` or arbitrary RDS/OSS deletion rights. |
| `schedule-auditor` | Read tasks, execution history, scaling activities, and billing. | Stop/scale or IAM modification permissions. |
| `emergency-override` | Keep environments running temporarily per on-call procedure. | Permanent unaudited rights or default grants to CI runners. |

- Use **RAM roles/STS** and service-linked roles supported by OOS/ESS; never hardcode AccessKey Secrets in CronJobs or shell scripts.
- Scope permissions **by account, region, resource IDs/tags, and API action where supported**; check individual service/action resource-level permission support.
- Separate production and dev/test accounts via Resource Directory where appropriate, ensuring clear start/stop boundaries.
- Enable **ActionTrail** and OOS/ESS logs to see who edited schedules, ran tasks, started/stopped which resources, errors, and request IDs.
- Alert on `StopInstance` or scaling-group edits **outside approved windows**, and whenever someone deletes or suspends a scheduled task without a change request.

**Approval rule:** major scale-downs, bulk OOS stops, ECS releases, or RDS/ACK reductions require rollback plans and owners, especially in staging environments gating releases.

### 8.3. Pre-Action Decision Logic

~~~mermaid
flowchart TD
  A[Schedule triggers] --> B[Read account, region, tags, owner, active jobs]
  B --> C{Resource in approved scope?}
  C -->|No| D[Skip + alert for classification]
  C -->|Yes| E{Incident, override, or active test running?}
  E -->|Yes| F[Keep running, log reason + TTL]
  E -->|No| G{Stateful data or managed by another controller?}
  G -->|Yes| H[Route to proper runbook/controller]
  G -->|No| I[Drain + stop/scale via proper API]
  H --> J[Verify postconditions]
  I --> J
  J --> K{State and cost aligned?}
  K -->|Yes| L[Record outcome + metrics]
  K -->|No| M[Escalate / safe rollback]
~~~

In production designs, `active_jobs` should not rely on a single race-prone flag. Use reliable job leases or states, grace periods, and intake locks before draining. Checking "no job right now" and stopping immediately invites race conditions where a job starts mid-step. When multiple schedulers exist, use locks or unified orchestration.

## 9. Calculating Savings: Compute-Hours Are Not the Whole Bill

### 9.1. Basic Cost Model

Consider a `dev` group of **3 identical pay-as-you-go ECS instances**. For simplicity, assume compute costs **USD 0.25/instance-hour** and retained cloud disks cost **USD 0.03/instance-hour**. Both unit rates are **strictly for this synthetic exercise**, **not Alibaba Cloud pricing**.

There are 168 hours in a week. Running 24/7:

\[
H_{\mathrm{baseline}} = 3 \times 168 = 504\ \text{instance-hours/week}
\]

Suppose policy requires 10 hours/day (including warm-up + drain) across 5 workdays:

\[
H_{\mathrm{scheduled}} = 3 \times 10 \times 5 = 150\ \text{instance-hours/week}
\]

Instance-hours avoided:

\[
H_{\mathrm{saved}} = 504 - 150 = 354
\]

\[
\text{Compute Saving Rate} = \frac{354}{504}\times100\%
\approx 70.24\%
\]

Compute charges in the example:

- **Before schedule:** \(504 \times 0.25 = 126.00\) USD/week.
- **After schedule:** \(150 \times 0.25 = 37.50\) USD/week.
- **Hypothetical compute savings:** **USD 88.50/week**.

If cloud disks remain retained all week at the hypothetical USD 0.03/instance-hour:

\[
C_{\mathrm{disk}} = 3 \times 168 \times 0.03 = 15.12\ \mathrm{USD/week}
\]

| Item | 24/7 Run | Scheduled |
|---|---:|---:|
| Compute | USD 126.00 | USD 37.50 |
| Retained cloud disks | USD 15.12 | USD 15.12 |
| **Sum of two hypothetical items** | **USD 141.12** | **USD 52.62** |
| **Difference** | | **USD 88.50 (~62.7%)** |

This example excludes ALB, EIP, snapshots, NAT, OSS, RDS, SLS, backups, data transfer, licenses, taxes, discounts, and commitments. **Never claim "70.24% total bill reduction"** from a 70.24% compute saving alone.

For OOS stopping ECS in Economical Mode, assuming eligibility and config hold, **compute billing** can drop for stopped hours while **disks/EIPs** keep billing. For Standard Mode or subscriptions, the compute savings above **do not apply**. For ESS scale-in/release, storage may also drop, yet lifecycle and data preservation rules apply—do not compare them identically to instances keeping permanent disks.

### 9.2. Adjusting the Formula for Actual Bills

With real billing data, evaluate:

\[
C_{\mathrm{before}} =
C_{\mathrm{compute}}+C_{\mathrm{storage}}+
C_{\mathrm{network}}+C_{\mathrm{platform}}+
C_{\mathrm{other}}
\]

\[
\text{Net Savings} =
C_{\mathrm{before}} -
C_{\mathrm{after}} -
C_{\mathrm{extra\ automation/restore}}
\]

Where `extra automation/restore` can include OOS task charges, snapshots, extra logs, network/data transfer, prewarm/restore resources, and engineering verification time. Never assume OOS tasks carry a fixed universal price: check feature pricing for your account/region.

**Avoid two flawed comparisons:**

1. Comparing a low-traffic scheduled week to a peak-traffic unscheduled week and crediting the entire delta to the scheduler. Compare equivalent traffic/weeks and adjust baselines for seasonality.
2. Looking only at ECS `Stopped` counts in the console without checking **actual billing items/savings**; Standard Mode can keep charging compute.

### 9.3. Recommended KPIs

| Metric | Purpose | How to Verify |
|---|---|---|
| `scheduled_resource_hours` | Hours resources are genuinely needed. | From approved schedules and workload activity. |
| `actual_running_instance_hours` | Actual compute-hours consumed. | Resource state history + billing usage, by instance type. |
| `overnight_running_hours` | Hours running outside permitted windows. | Alerts by tag/account/region and OOS/ESS history. |
| `scheduled_task_success_rate` | Whether start/stop tasks executed cleanly. | OOS execution status or ESS scaling activities. |
| `economical_mode_coverage` | Share of stopped ECS using the right mode. | `DescribeInstances`/console and invoices. |
| `morning_readiness_slo` | Whether environments reach Ready on time. | Synthetic API/ACK readiness/ALB health before 09:00. |
| `auto_scaling_relaunches` | Whether controllers relaunched scale-to-zero instances. | ESS events, off-hours instance counts. |
| `cost_per_environment` | Spend across dev/test/prod by owner. | Expenses and Costs + cost center tags. |
| `cost_per_test_run` | Cost per CI/integration/performance run. | Billing, runner duration, resource count, job ID. |
| `manual_override_hours` | Hours kept running via exceptions. | Override records with TTL and owner. |

These metric names are a **proposed measurement schema**, not built-in metrics across every product. Build a **before/after** dashboard in local time tracking desired vs. actual instances, scaling activities, ECS state/mode, OOS job status, ALB health, and delayed billing spend.

## 10. Observability and Alerting When Schedulers Miss Targets

A cost-aware design needs two symmetrical alert pairs:

- **Availability alert:** environment failed to start or reach Ready **before business hours**.
- **Waste alert:** environment stayed active **off-hours** without a valid exception.

| Alert | Symptom | Action |
|---|---|---|
| Morning startup failed | Scheduled task failed, ECS `Stopped`, ACK nodes not `Ready`. | Inspect task history, quotas, stock, OOS/ESS roles, and dependencies. |
| App not ready post-start | ECS `Running` yet ALB unhealthy, synthetics fail. | Check startup logs, systemd, containers, RDS/Redis/secrets/DNS. |
| Failed evening scale-down | Expected/actual stays high, OOS failed, or workload busy. | Check overrides/jobs; scale down safely without killing active transactions. |
| Controller relaunches instances off-hours | ESS scaling activities after scheduled scale-in. | Inspect metric/event tasks, Min/Max/Expected, and ACK/HPA/GitOps. |
| Stopped yet compute bill didn't drop | ECS `Stopped` yet compute charges persist. | Check Standard vs. Economical Mode, subscriptions, and billing latency. |
| RAM/OOS lost permissions | `AccessDenied`, tasks fail to run. | Check role/trust/policy, credentials, and ActionTrail; avoid broad Admin grants. |
| Data lost on instance stop | Jobs or app data missing post-scale-in. | Trigger backup/restore runbook and incident review; halt further scaling. |
| Cost didn't meet forecast | ALB/EIP/NAT/RDS/SLS/storage still billing; new resources created. | Analyze bill by service/region/tag; update cost model. |

CloudMonitor, ARMS, SLS, and **Expenses and Costs** complement each other. When ECS is intentionally stopped, missing CPU metrics is not an outage; alerting rules must recognize **scheduled shutdown windows**. Conversely, missing metrics on an ECS scheduled to run at 09:00 requires immediate investigation.

### 10.1. Separating Task Status from Business Readiness

An OOS execution reporting `Success` only confirms `StopInstance`/`StartInstance` APIs succeeded—it does not guarantee:

- ECS reached `Stopped` in the **intended stop mode**.
- RDS or dependencies finished starting up.
- Spring Boot completed migrations/configs and readiness probes.
- ALB health and synthetic APIs pass.
- Billed spend dropped as modeled.

Add **postcondition checks** after automation: target entity state, readiness/synthetic probes, and cost trends. If any postcondition fails, do not mark the schedule fully healthy and route to an owner.

### 10.2. Startup Storm Overhead

Booting 30 ECS instances and hundreds of pods simultaneously at 08:40 can trigger:

- ECS API throttling or AZ stock exhaustion.
- Docker image pull bursts saturating network/registries.
- Spring Boot/JVM warm-ups and connection pools slamming RDS.
- Startup scripts running migrations/tests concurrently.
- ALB health lag causing 502/503s as users log in.

**Mitigations:** cap OOS task concurrency, prewarm in batches, jitter startups, bound connection pools and autoscaling quotas, and gate traffic on health checks. Balance an extra 10–20 minutes of prewarm cost against operational reliability.

## 11. Incident Runbooks for Schedule Failures

### 11.1. Monday Morning: Dev Environment Not Up on Time

**Trigger:** past committed readiness time, synthetic APIs fail, ECS count short, or ACK pods Pending. **Owners:** platform/on-call and service owner.

1. **Identify scope:** account, region, scaling group, OOS execution ID, scheduled task, override flag, and expected count.
2. **Check schedule:** recurrence/UTC/timezone, holidays, first execution date, enabled/disabled state, execution history, and IAM errors.
3. **Check capacity:** group Min/Max/Expected, scaling activities, ECS stock/quotas, instance types, vSwitch/AZ, SGs, EIPs, and launch template.
4. **Check dependencies:** RDS/Redis not Ready? ACK nodes Ready while pods `CrashLoopBackOff`? Secrets, registry, ALB health, or DNS broken?
5. **Recover:** if OOS Economical Mode hits stockout, retry or switch to pre-approved alternate instance type/zone. If a scheduled group misses target, adjust via the **ESS controller**, not by creating rogue un-tracked instances.
6. **Assess impact:** if blocking a critical release, escalate and log downtime without masking the "startup failed" alert.
7. **Verify:** full ECS/ACK replicas Ready, healthy services, passing synthetic API and safe business test; log actual readiness timestamp.

**Avoid:** spamming `StartInstance` on `OperationDenied.NoStock`, force-rebooting RDS in unknown states, or spinning up personal-account VMs and forgetting their bills.

### 11.2. After Hours: ECS Still Running Despite Schedule

**Trigger:** rising `overnight_running_hours`, bills not dropping, or task says `Success` while ECS remains `Running`.

1. Check exact account/region/tags and instance ownership; new instances may miss task filters.
2. Inspect **ESS actual vs. expected/min**, metric scaling rules, and overlapping schedules; check if HPA/ACK created new workloads.
3. For standalone ECS, check OOS execution history, stop mode, returned errors, and instance system events; a task timeout doesn't prove stop failed.
4. If valid CI/test jobs or overrides are active, log the **reason** and expiration. Never kill active work solely because CPU looks low.
5. If truly idle, shrink capacity via the owning controller with drain and verification.
6. Reconcile hourly/service bills the next day due to billing lag; do not conclude solely from a console snapshot.

### 11.3. Scheduled Scale-In Caused Data Loss or Dropped Transactions

This is a **reliability incident**, not merely a cost-optimization glitch.

1. Immediately halt capacity-reduction automation on similar resources and identify affected data sources.
2. Preserve logs and evidence: ESS scaling activities, resource IDs, job traces, OOS executions, CI/CD runs, retention/backups.
3. Check backups/snapshots/OSS/RDS and restore points; do not run tasks that could delete remaining disks/instances.
4. Work with app owners/DBAs/IC to choose recovery points, rollbacks, or compensating transactions. Never assume recreating an instance with the same name restores lost local data.
5. Re-enable schedules only after testing proves state is externalized, draining finishes cleanly, and scale-in preserves data.

### 11.4. Holding an Environment Temporarily for Incidents or Demos

Use **time-bound overrides**:

~~~yaml
# Governance record template, not directly executable OOS syntax.
environment: staging
resource_owner: platform-team
override:
  active: true
  reason: "Emergency regression verification"
  approved_by: "incident-commander"
  keep_alive_until: "2026-12-01T03:00:00Z"
  incident_or_change_id: "INC-LAB-123"
  allowed_cap: 5
  budget_limit_usd: 25
  notify_on_expiry: true
~~~

Notify owners before TTL expires; upon expiration, revert to the **desired schedule** if idle, still executing preflight/drain checks. Never abruptly kill an active transaction just because the override clock ticked past expiry.

## 12. IaC Design: Schedules as Part of Desired State

Do not click OOS schedules into the console behind IaC's back, or manage custom cron jobs alongside separate ESS scheduled tasks. An auditable design includes:

- **Source of truth:** environment configs (owner, timezone, workdays, baseline, peak max, exclusions, budget).
- **Controller ownership:** ESS scheduled tasks for scaling groups; OOS scheduled start/stop for standalone ECS; ACK node/workload controllers for Kubernetes.
- **Plan/approval:** changes to Min/Max, OOS target filters, stop modes, or recurring schedules require review and testing.
- **Drift detection:** diff live schedules against IaC to catch out-of-band console edits.
- **Reconciliation:** CI retries update existing scheduled tasks by ID rather than creating duplicates.
- **State/history:** record schedule IDs, task runs, resource IDs, tag filters, versions, approvers, and post-check outcomes.
- **Cost verification:** track actual ECS runtime/counts, instance families, billing details, leftover services, and cost centers.

Example **logical configuration contract** that a pipeline or policy service could translate into SDK/ROS/Terraform resources:

~~~yaml
apiVersion: finops.platform.example/v1
kind: EnvironmentSchedule
metadata:
  name: shop-dev-office-hours
spec:
  account: "lab-nonprod"
  region: "ap-southeast-1"
  timeZone: "Asia/Ho_Chi_Minh"
  recurrence:
    days: ["MON", "TUE", "WED", "THU", "FRI"]
    prewarmAt: "08:40"
    drainAt: "18:00"
    stopAt: "18:20"
  targets:
    essScalingGroups:
      - logicalName: "shop-dev-workers"
        officeHours:
          min: 2
          expected: 2
          max: 5
        offHours:
          min: 0
          expected: 0
          max: 2
        guardEventTriggeredScaling: true
    standaloneEcs:
      tagSelector:
        environment: "dev"
        auto_schedule: "true"
      stopMode: "Economical"
  guardrails:
    excludeProduction: true
    requireOwner: true
    requireApprovedBackup: true
    maxOverrideHours: 24
    requireDryRunPreview: true
    requireMorningSmokeTest: true
~~~

**Never deploy this raw YAML as a Kubernetes manifest, Terraform resource, or OOS template**: it is an **internal design schema** with no built-in controller. Production implementations must translate it to service-specific APIs/DSLs with strong typing, validation, and proper timezone/cron conversion.

### 12.1. Why Preflight Checks Are Needed Before Apply

A plan should reject configurations that:

- Target `environment=production` with `offHours.expected=0` lacking an approved exception/SLO record.
- Point OOS directly at ECS instances belonging to an ESS group or ACK node pool.
- Request Economical Mode for subscriptions or ineligible instance families.
- Have `min > expected`, `expected > max`, or min/max unsupported by the group API.
- Schedule shutdown before CI/CD/tests end or before jobs can checkpoint.
- Reference under-privileged IAM roles, undefined stop modes, overly broad target selectors, or out-of-scope regions.
- Lack budget caps, owners, rollback paths, recovery tests, or morning readiness alerts.

**Guardrails only work when enforced** by pipelines or controllers. Comments inside YAML never prevent destructive changes outside production.

## 13. Lab Exercise: Cutting Costs on Dev/Test Environments

**Context:** the `shop-dev` team runs an ESS group of up to 4 stateless ECS instances for integration tests, one standalone dev ECS, and one test RDS used during work hours. Target active hours are **09:00–18:00 Monday–Friday, Asia/Ho_Chi_Minh**, ready before 09:00. Use **sandbox/lab accounts and synthetic data**; never shut down production.

### 13.1. Step-by-Step Tasks

1. **Inventory:** list accounts, regions, ESS groups, standalone ECS, ACK nodes (if any), RDS, OSS, EIP, ALB, disks, backups, environments, and cost centers. Flag **controller-managed** and **stateful** resources.
2. **Classify:** choose ESS scheduled scaling for the group, OOS for standalone ECS. For RDS, assess engine/billing before deciding whether to stop; retain OSS/backups per retention rules.
3. **Design schedule:** table local time, UTC, Mon–Fri recurrence, holidays, prewarm/drain windows, and overrides. Preview the next two executions to verify weekdays/dates.
4. **Set group capacity:** define work/off-hour Min/Expected/Max, metric rules, and safeguards preventing unintended off-hour scale-out.
5. **Configure OOS:** set tag allowlist, stop mode, timezone, start/stop times, and rate control. Never target ESS-managed ECS.
6. **Practice scale-out:** run the lab task per supported workflow or test schedule, wait for ECS/ACK Ready, and pass a synthetic request.
7. **Practice scale-down:** finish tests, drain requests, verify zero active jobs, confirm ESS contracts to target capacity, and verify standalone ECS enters the right stop mode.
8. **Safe fault injection:** simulate OOS task failure, ESS stockout, disabled scheduled task, or off-hours event scale-out; document alerts and recovery.
9. **Measure costs:** use the instance-hours model and billing details to compare a baseline week against a scheduled week, separating compute/storage/network/platform.
10. **Report:** document policies, rollback plans, 09:00 readiness, hours saved, and net cost. Clean up lab resources and remove temporary schedules.

### 13.2. Test Matrix

| Test | Condition / Simulated Fault | Mandatory Postcondition |
|---|---|---|
| ESS prewarm | Scheduled task fires at 08:40. | Desired capacity set accurately; app Ready before 09:00. |
| Workday load burst | Controlled CPU/QPS spike. | Scales up within Max without losing Min baseline. |
| Off-hour scale-in | No active jobs at 18:20. | Group returns to policy target without accidental event relaunch. |
| Off-hour override | Owner has valid test and TTL. | Capacity preserved, audited, reverts to standard schedule after TTL. |
| OOS Economical Mode | Eligible VPC pay-as-you-go ECS. | `Stopped` in right mode; compute billing drops after lag. |
| Standard Mode | ECS stops without Economical mode. | Never claim compute savings while charges persist. |
| Capacity shortage on start | Mock `NoStock` response. | Alert fires and pre-approved fallback type/AZ triggers; no infinite retries. |
| State on ACK node | Pod uses `hostPath`/local data. | Never scale in until data is externalized/backed up. |
| RDS slow to start | DB starts slower than app. | Traffic stays gated until dependencies + smoke tests pass. |
| Disabled scheduled task | No execution next day. | Alert fires and owner restores; never silently stays 24/7. |
| Holiday/weekend | Holiday or Sat/Sun. | Schedule stays off unless exception/demand exists. |
| Wrong timezone | Cron entered as 08:40 UTC instead of 01:40 UTC. | Preview catches the 7-hour shift prior to rollout. |
| Permission drift | OOS role loses permissions. | Task reports `AccessDenied`, escalates; never grant broad FullAccess. |
| Cost mismatch | ECS stopped yet compute bill stays flat. | Diagnose stop mode/billing method/storage charges before reporting. |

### 13.3. Evaluation Criteria

- **Safety:** never touches production, preserves data, never overrides external instance controllers.
- **Controller boundaries:** ESS and OOS never fight over the same instance lifecycle.
- **Schedule accuracy:** local/UTC conversions, prewarm/health buffers, workdays, and exceptions aligned.
- **Real optimization:** groups scale per policy, eligible standalone ECS stop in Economical Mode; bills separate compute from residual charges.
- **Stability:** event tasks respect baselines, morning readiness holds, scale-out caps and startup storm controls work.
- **Verifiability:** captures OOS execution IDs, ESS scaling activities, before/after counts, readiness/synthetic checks, and billing evidence.
- **Operability:** runbooks, alerts, RAM least privilege, tags, budget/override TTLs, and cleanup verified.

## 14. Pitfalls to Avoid

**"Stopping ECS stops all fees."** False for Standard Mode or subscriptions; even Economical Mode continues billing cloud disks, EIPs, and other services.

**"Just set expected=0 at night."** Event-triggered rules can overwrite `expected` or scale capacity back up. Manage min/max, rule ownership, and actual state.

**"We have Autoscaling, so schedules aren't needed."** Metric autoscaling doesn't know nobody needs the environment off-hours; high `MinSize` keeps nodes running all night. Schedules adjust known baselines.

**"Use OOS to stop every ECS tagged environment=dev."** Some belong to ESS/ACK and get recreated or disrupted. Check controllers and require explicit opt-in.

**"Linux `shutdown` stops compute billing."** OS shutdown never triggers ECS Economical Mode. Only console/API/OOS stops using supported stop modes do.

**"ACK can scale nodes to 0 without checking pods."** HPA, DaemonSets, Pending pods, node autoscalers, and PDBs can block scale-in or force scale-out; node scale-in can also destroy local disk data.

**"Stopping RDS is just like stopping a VM."** RDS is a managed data service with backup/HA/engine/billing rules and callers; verify support, RPO/RTO, and start/stop ordering.

**"Starting at 09:00 means usable at 09:00."** Provisioning, health checks, image pulls, JVM startup, DB readiness, and stockouts take time. Prewarm early and verify readiness.

**"Cutting instance count 70% cuts the bill 70%."** Storage, networking, platform fees, discounts, and one-time costs do not drop proportionally. Report savings only after billing reconciliation.

**"Cost cutting lets us zero out everything."** Service SLAs, data safety, security monitoring, and backups outrank minor savings. Some environments require baselines or must never auto-stop.

## 15. Production-Ready Implementation Checklist

- [ ] Every environment has an explicit owner, timezone, schedule, exception rules, and cost center.
- [ ] Inventoried resource types, accounts, regions, billing modes, owning controllers, and data persistence.
- [ ] OOS/ESS scopes use explicit opt-in, excluding production and critical resources.
- [ ] ESS Min/Max/Expected verified; scheduled rules align cleanly with event-triggered/target tracking rules.
- [ ] OOS `StopInstance` never targets ESS group members or ACK node pools.
- [ ] ECS Economical Mode eligibility, public IP impact, and restart stock risks verified.
- [ ] ACK HPA/node autoscaler, queue workers, CronJobs, and GitOps reconcile desired state on schedule.
- [ ] RDS/Redis/OSS/ALB/NAT/EIP/backups have independent policies and are never stopped improperly.
- [ ] Schedules convert local/UTC accurately, handling weekends/holidays with startup previews.
- [ ] Prewarm, drain, graceful shutdown, ordered start/stop, and pre-traffic smoke tests enforced.
- [ ] RAM least privilege/STS, ActionTrail, OOS/ESS logs, and schedule-tamper alerts active.
- [ ] TTL overrides, approvals, and post-incident rollback workflows established.
- [ ] Dual alerts active for missed morning readiness and unexpected off-hours running instances.
- [ ] Dashboards track actual running hours, compute/storage/network/platform costs, and cost per environment.
- [ ] Rehearsed startup failures, `NoStock`, disabled tasks, metric conflicts, slow RDS, and missing permissions.
- [ ] Lab cleaned up, obsolete schedules removed, and policy reviews scheduled as demand evolves.

## 16. Official References

Use these sources to verify current syntax, operations, and limits by service, instance type, region, and billing method. Never use synthetic lesson unit prices in real Alibaba Cloud quotes.

1. [Alibaba Cloud Auto Scaling – Overview of scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-8) (updated 17/07/2026): min/max/expected, recurrence, and UTC cron.
2. [Alibaba Cloud Auto Scaling – Configure the numbers of instances by scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-the-maximum-minimum-and-expected-numbers-of-instances-by-using-scheduled-tasks): scheduled capacity adjustments.
3. [Alibaba Cloud Auto Scaling – Best practices for scheduled and event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-scheduled-and-event-triggered-tasks) (updated 17/07/2026): expected count conflicts and base + elastic capacity.
4. [Alibaba Cloud Auto Scaling – Scheduled scaling for ECS instances](https://www.alibabacloud.com/help/en/auto-scaling/getting-started/scheduled-automatic-scaling-of-ecs-instances): examples for scaling rules and scheduled tasks.
5. [Alibaba Cloud CloudOps Orchestration Service – Scheduled startup/shutdown](https://www.alibabacloud.com/help/en/oos/getting-started/start-or-shut-down-ecs-instances-at-a-scheduled-time) (updated 04/09/2026): ECS/RDS, timezone, stop mode, rate control.
6. [Alibaba Cloud OOS – Reduce costs with scheduled startup and shutdown](https://www.alibabacloud.com/help/en/oos/use-cases/scheduled-startup-and-shutdown) (updated 20/08/2026): tags, multi-region setup, and execution history.
7. [Alibaba Cloud ECS – Economical mode for pay-as-you-go instances](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) (updated 20/07/2026): eligibility, continuing charges, restart and public IP risks.
8. [Alibaba Cloud ECS – Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) (updated 28/04/2026): stop modes and billing impacts.
9. [Alibaba Cloud ECS – StopInstance API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-stopinstance) (updated 14/09/2026): `StoppedMode`, `ForceStop`, and asynchronous state.
10. [Alibaba Cloud ACK – Auto scaling overview](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-overview/): workload scaling vs. node scaling.
11. [Alibaba Cloud ACK – Scale a node pool](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/scale-a-node-pool) (updated 21/09/2026): expected nodes, node release, and disk lifecycle.
12. [Alibaba Cloud ACK – Enable node autoscaling](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/auto-scaling-of-nodes): min/max, scheduling, and scale-in risks.
13. [Alibaba Cloud Expenses and Costs – Billing troubleshooting](https://www.alibabacloud.com/help/en/user-center/bill-solution-troubleshooting-manual-for-common-consumer-bill-questions): diagnosing why ECS costs stay flat post-stop.
