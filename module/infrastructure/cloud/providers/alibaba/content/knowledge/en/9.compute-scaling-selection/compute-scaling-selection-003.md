# Scheduled, Threshold, and Target Tracking Scaling on Alibaba Cloud

## 1. Objectives and problem statement

In the **Compute Scaling and Selection** chapter of the **CLOUD_PROVIDERS_ALIBABA** module, we can already deploy applications on ECS, organize networking with VPC, place backends behind ALB/NLB, store objects in OSS, and use data services. The next task is **adjusting compute capacity to match real demand**: avoiding resource shortages during peak hours while not paying for idle servers all day.

This lesson focuses on three methods:

1. **Scheduled scaling:** proactively changing the instance count at known times.
2. **Threshold / event-triggered scaling:** executing a rule when a metric crosses above or below a threshold.
3. **Target tracking scaling:** automatically adjusting the instance count to keep a metric near a target value.

In Alibaba Cloud, the **Auto Scaling** service can adjust the number of **ECS** or **Elastic Container Instance (ECI)** instances in scaling groups per configuration. This lesson uses **ECS scaling groups** as the primary example. Auto Scaling does not change the **vCPU/RAM** of individual existing ECS instances; that belongs to instance type selection/modification or other tools.

After this lesson, learners can:

- Explain scaling group, instance configuration, scaling rule, scheduled task, and event-triggered task.
- Distinguish **minimum**, **maximum**, **expected**, and **actual** instance counts.
- Choose scheduled, threshold, or target tracking policies for different traffic patterns; know when to combine them.
- Design CloudMonitor metrics, evaluation windows, cooldown, instance warmup, and safe scale-in handling.
- Estimate capacity and cost from load schedules, and understand why scale-out does not happen instantaneously.
- Verify configuration validity across load balancer, VPC, RAM, health checks, and ECS lifecycles.
- Practice sandbox deployment, controlled load testing, and root-cause analysis when scaling does not match expectations.

**Scope:** This lesson explains controlling **instance count**, not vCPU/RAM sizing, container autoscaling architecture, or database tuning. Console button names, quotas, available metrics, and rule capabilities depend on scaling group type, region, and service version; verify against current Alibaba Cloud documentation before deployment.

## 2. Scale-up and scale-out are not the same

**Scale-up (vertical scaling)** increases a single machine's specs, such as upgrading an ECS from 2 vCPU/8 GiB to 4 vCPU/16 GiB. Depending on instance type and product policies, this may require stopping the machine, changing type, or re-initializing.

**Scale-out (horizontal scaling)** adds replicas, such as scaling from two ECS to six ECS, usually via **Auto Scaling** and a load balancer. **Scale-in** removes replicas when load drops.

| Perspective | Scale-up | Scale-out |
| --- | --- | --- |
| Unit of adjustment | Resources of one instance | Number of instances |
| Suitable applications | Hard to distribute, special licensing, some stateful workloads | Stateless web/API, workers, load-sharable services |
| Limits | Size ceiling, type-change downtime | Quotas, per-AZ capacity, boot time, app must support multiple replicas |
| High availability | One powerful machine remains a single point of failure | Replicas can span multiple AZs |
| Tools | Instance type selection, resource-type orchestration | Scaling groups, rules, schedulers, and monitoring |
| Risks | Incompatible type change, higher cost without fixing bottleneck | Session state, database connection spikes, topology shifts, premature scale-in |

**Scheduled/threshold/target Auto Scaling** belongs to **horizontal scaling**. If each ECS is bottlenecked by a single-threaded task, adding replicas only helps if work can be split into independent tasks/requests. If the database is already at its IOPS ceiling, adding API replicas may overload the database further.

## 3. Components of Alibaba Cloud Auto Scaling

For a rule to work effectively, you need more than an expression like "CPU > 70%".

| Component | Role | Example |
| --- | --- | --- |
| **Scaling group** | Group of instances for the same workload and count constraints | ECS group running Spring Boot API |
| **Instance configuration source** | Configuration source when creating new instances | Scaling configuration, launch template, or supported source |
| **Minimum instances** | Floor the group must maintain | 2 |
| **Maximum instances** | Ceiling limiting expansion and cost/risk | 12 |
| **Expected instances** (if enabled) | Target instance count maintained by the group, updatable by scaling mechanisms | 4 |
| **Scaling rule** | Defines how to change count or target metric | Add 2 ECS, step rule, CPU target 55% |
| **Scheduled task** | Executes an action at a specific time/recurring schedule | 08:30 on weekdays |
| **Event-triggered task** | Monitors CloudMonitor metrics and triggers rules on conditions | High CPU for three consecutive periods |
| **Scaling activity** | Record of one add/remove instance event or limit change | Added two ECS at 09:05 |
| **Health check / lifecycle** | Ensures instances join, leave, and serve traffic properly | Backend healthy before receiving requests |
| **Load balancer / server group** | Distributes requests to serving backends | ALB server group for API |

According to Alibaba Cloud documentation, a scaling group and an instance configuration source are mandatory; rules/tasks are additional mechanisms for automation as needed. For ECS, Auto Scaling integrates with ALB/CLB or supported integrations; do not assume all load balancer or backend types configure identically.

### 3.1. Minimum, maximum, expected, and actual

Suppose:

~~~text
minimum = 2
maximum = 12
expected = 4
actual = 4
~~~

The expected instance count satisfies:

\[
N_{\min} \leq N_{\text{expected}} \leq N_{\max}
\]

If a rule tries to scale to 15 while **maximum = 12**, the scaling group cannot exceed the ceiling that way. If target tracking wants to reduce to 1 while **minimum = 2**, the group cannot scale in below 2.

**Actual** can temporarily differ from **expected** due to instance provisioning, health checks, lifecycle hooks, insufficient capacity, quota errors, or an active scaling activity. Do not diagnose a failure solely from a momentary mismatch between the two numbers.

**Expected instances is optional**: if a group does not enable this feature at creation, certain target count operations via scheduled tasks are unavailable. When designing, confirm whether the group uses expected count or only min/max and scaling rules.

### 3.2. Workflow from metric to backend

~~~mermaid
flowchart LR
    Traffic["Users / workload"] --> LB["ALB or queue"]
    LB --> App["Serving ECS"]
    App --> Metric["CloudMonitor / custom metrics"]
    Metric --> Policy{"Scheduled / threshold / target tracking"}
    Policy --> AS["Auto Scaling group"]
    AS --> EC2["Create, add, or remove ECS"]
    EC2 --> Ready["Bootstrap + health check"]
    Ready --> LB
~~~

The diagram shows logical control flow; a **scheduled task** does not wait for metrics to trigger, while **target tracking** consumes metrics. For queue workers, the load balancer may be replaced by a queue and consumer process.

## 4. Before enabling autoscaling: the application must be horizontally scalable

No policy can fix an application designed to run only on a single machine.

### 4.1. Externalizing state from removable ECS instances

An ECS in a scaling group can be created or reclaimed without preserving a fixed identity. Therefore:

- **Web sessions** must not live solely in one ECS's memory if requests can hit another replica; use a shared session store or stateless design where appropriate.
- **File uploads** should go to OSS or a designed shared storage system, not solely onto a replica's local disk.
- **Long jobs** need checkpoints, visibility timeouts, leases, or retry/idempotency mechanisms; scale-in must not lose work.
- **Database migrations** must run via a controlled pipeline, not by letting every new ECS run competing migrations.
- **Secrets/credentials** should use RAM roles and secure distribution rather than hardcoding AccessKeys in images or startup scripts.
- **Logs and telemetry** must ship to centralized systems; when an ECS is removed, local logs may be gone.

### 4.2. Creating a new ECS must be reproducible

The instance configuration/launch template should specify the right architecture image, instance type or candidate list, VPC/vSwitch, Security Group, disks, tagging, bootstrap, and required parameters.

A typical launch flow:

~~~mermaid
flowchart TD
    A["Auto Scaling needs more instances"] --> B["Select type/AZ/vSwitch with capacity"]
    B --> C["Create ECS from image / template"]
    C --> D["Start app, agents, secure config"]
    D --> E{"Readiness & health check pass?"}
    E -->|Yes| F["Receive LB traffic or pick up jobs"]
    E -->|Not yet| G["Do not route production traffic; investigate"]
    F --> H["CloudMonitor gets data to evaluate load"]
~~~

Provisioning an ECS, pulling container images, running Java startup, registering with the load balancer, and passing health checks can take several minutes. If traffic spikes in 30 seconds while cold start takes 8 minutes, **pure threshold scaling may react too late**. Proactive buffers or schedules are required.

### 4.3. High availability and capacity

To survive a single-AZ failure, the scaling group must have vSwitches/zones and backends eligible to launch instances across multiple AZs where supported. Merely setting **minimum = 2** does not guarantee two ECS instances reside in different AZs; verify multi-zone distribution settings and actual placement.

Prepare multiple compatible instance types in the launch template to reduce AZ stockout risk, but do not pick incompatible CPU/architectures for your image or binaries.

## 5. Scheduled Scaling

**Scheduled scaling** executes an action at a predefined time, once or recurring. It suits traffic patterns that are **predictable by clock or business calendar**.

Examples:

- An e-commerce platform with daily peaks from 09:00–18:00.
- A reporting system processing data at 01:00 daily.
- Online classes on a fixed timetable.
- Marketing campaigns with a known launch time.
- Accounting systems facing month-end load spikes.

### 5.1. Two ways to act on a schedule

Auto Scaling documentation describes two common options:

1. **Run an existing simple scaling rule:** at the scheduled time, add/remove N instances, change by percentage, or adjust to a fixed count per the rule.
2. **Configure the scaling group's instance counts:** update **minimum**, **maximum**, and **expected** (if expected count is enabled) on schedule.

Scheduled tasks **do not mean** you can select any rule type: per current documentation, the *Run existing rule* option in scheduled tasks supports **simple scaling rules**; target tracking rules have their own event-triggered mechanism.

### 5.2. Scheduling scale-up before traffic arrives

Suppose peak hours begin at **09:00**, and a new ECS takes 6–8 minutes to boot and pass health checks. If scheduled for 09:00, new capacity may only become ready after users have already flooded in.

A preparation schedule:

| Illustrative time | Desired baseline | Action |
| --- | ---: | --- |
| 00:00–08:45 | 3 ECS | Maintain off-peak capacity |
| 08:45 | 8 ECS | Scheduled scale-out before traffic |
| 09:00–18:00 | Minimum 8 ECS | Allow load-based rules to scale higher if needed |
| 18:30 | Return to minimum 3 ECS | Scheduled baseline reduction, allowing gradual scale-in |
| Off-hours | 3 ECS | Keep load-based rules active for anomalies |

Schedules must be based on **measured bootstrap time** plus a safety buffer, rather than a fixed arbitrary offset for all applications.

### 5.3. Timezones, holidays, and recurring schedules

When configuring recurring scheduled tasks:

- Verify the timezone used by Console/API; never assume local time is UTC or vice versa.
- Check the cron syntax/limits supported by Auto Scaling; do not blindly copy Linux cron expressions if formats differ.
- Account for holidays, exception campaigns, and recurrence end dates.
- Verify whether a corresponding **scale-in scheduled task** is needed to release capacity after peak hours.
- Monitor failed tasks, retries, and actual counts rather than just checking that the schedule was created.

**Strength:** can proactively provision capacity before metrics climb.

**Limitation:** schedules have no awareness of unannounced campaigns, sudden traffic surges, or system incidents; inaccurate forecasts still result in over- or under-provisioning.

## 6. Threshold / Event-triggered Scaling

For unpredictable load, use **CloudMonitor** to track metrics and create **event-triggered tasks** that invoke a **scaling rule** when conditions match.

Example policy:

~~~text
If group average CPU > 70% for 3 consecutive intervals:
    Add 2 ECS (simple rule)

If group average CPU < 30% for 10 consecutive intervals:
    Remove 1 ECS (simple rule)
~~~

This is a **logical learning example**, not a literal importable config. Verify metric units, statistical methods, consecutive counts, trigger types, rules, and quotas in the Console.

### 6.1. Components of a trigger

| Parameter | Question | Illustrative example |
| --- | --- | --- |
| Metric | What is measured? | ECS Average CPU Utilization |
| Statistical method | Average/Maximum/Minimum? | Average |
| Reference period | Over what window are metrics aggregated? | 1 minute |
| Comparator/threshold | Trigger condition? | CPU > 70% |
| Triggered After | How many consecutive periods? | 3 periods |
| Effective period | When is the rule active? | All hours |
| Triggered rule | What action executes when met? | Add 2 ECS |
| Cooldown/warmup | When is the next action evaluated? | Per rule/group configuration |

If metrics arrive with delays or missing data points, a trigger may not fire in time. Inspect CloudMonitor dashboards and **event history** rather than assuming metrics arrive instantaneously.

### 6.2. Simple scaling and step scaling

**Simple scaling rule:** performs one straightforward action, such as:

- Add 2 instances.
- Remove 1 instance.
- Increase/decrease by a percentage.
- Set to a specific instance count.

**Step scaling rule:** specifies different adjustment sizes depending on the magnitude of threshold breach, when supported by the scaling group type.

Example **expressing intent**:

| Overload magnitude above threshold | Proposed step |
| --- | --- |
| Slightly above threshold | +1 ECS |
| Significantly high | +3 ECS |
| Very high | +5 ECS |

Step ranges, breach intervals, and instance calculation rules must follow current Auto Scaling syntax. Do not assume Step Scaling behaves identically for ECS and ECI: current documentation notes **ECS-type** supports simple, step, target tracking, and predictive; **ECI-type** only supports simple and target tracking within that rule set.

### 6.3. Hysteresis to prevent flapping

If scale-out happens at CPU > 60% and scale-in at CPU < 60%, metrics hovering around 60% can cause the group to repeatedly add and remove instances (**flapping**).

Better practice:

- **Scale out faster**, e.g., above 70% for 3 periods.
- **Scale in conservatively**, e.g., below 35% for 10–15 periods.
- Apply appropriate warmup/cooldown.
- Limit rate of change and maintain a minimum for fault tolerance.

These figures are **illustrative values**; tune them to bootstrap times, actual traffic, and SLOs.

### 6.4. Which metrics are worth using?

CPU is a common starting point when each request consumes relatively steady CPU. However:

- Database-bound APIs can bottleneck while **CPU is low**.
- Queue workers need to watch **backlog and processing rate**.
- HTTP servers may track **QPS per backend**, error rates, and latency.
- Memory-bound apps need memory or cache pressure; target tracking on memory depends on monitoring agents/group types and configuration.
- Network-bound workers need bandwidth/packet rates or supported product metrics.

Never pick a metric simply because it is easy to collect. The metric must correlate with **processing capacity improved by adding replicas**, otherwise autoscaling will add machines pointlessly.

## 7. Target Tracking Scaling

A **target tracking scaling rule** takes a CloudMonitor metric and a **target value**, then adjusts the instance count to keep the metric near the target. Instead of manually declaring "CPU > 70% -> +2", operators declare "try to maintain average CPU around 55%".

Example:

~~~text
Scaling group:      api-prod
Metric:             ECS Average CPU Utilization
Target:             55%
Minimum instances:  3
Maximum instances:  16
Scale-in:           enabled
Instance warmup:    based on actual initialization time
~~~

Auto Scaling handles count adjustments and manages event-triggered tasks under target tracking. According to documentation, creating a target tracking rule automatically generates **two event-triggered tasks** for scale-out and scale-in; they are managed by the rule rather than manually edited as standalone event-triggered tasks.

### 7.1. Estimating the required instance count

If work is evenly distributed across instances and CPU scales proportionally with per-instance load, a **mathematical estimate** illustrates the control direction:

\[
N_{\text{estimated}} \approx \left\lceil N_{\text{current}}\times\frac{M_{\text{current}}}{M_{\text{target}}}\right\rceil
\]

Suppose:

- Currently running **6 ECS**.
- Measured average CPU is **78%**.
- Target is **55%**.

\[
N_{\text{estimated}}\approx\left\lceil6\times\frac{78}{55}\right\rceil
=\lceil8.51\rceil=9
\]

Intuitively, roughly 9 instances may be needed to lower per-instance load. **This is not Alibaba Cloud's exact internal algorithm**: actual results depend on metric history, min/max, warmup, rounding rules, scaling activity states, supported conditions, and load-balancing evenness.

### 7.2. Suitable metrics for target tracking

A good metric typically:

1. **Reflects overall load** of the group.
2. **Decreases when adding useful instances** under constant total work, or rises proportionally when instances are removed.
3. Is collected reliably and consistently.
4. Does not increase solely because a machine was added if that action cannot serve the demand.
5. Has a target translatable to capacity and SLOs.

Alibaba Cloud documentation describes target tracking metrics by group type, including **ECS Average CPU Utilization**, internal/public traffic, **ALB QPS per Backend Server**, and certain memory metrics when agents/configs meet requirements. For ECI, available metrics and measurement differ from ECS. **Custom target tracking metrics** via Hybrid Cloud Monitoring may be used for advanced cases.

Queue example:

\[
BacklogPerInstance=\frac{QueueActiveMessages}{RunningInstanceCount}
\]

If the target backlog is **10 messages/instance** and the queue holds **180 waiting messages**, roughly **18 workers** are needed if per-worker throughput holds. However, custom metrics must be registered and configured per product capabilities; do not assume every queue automatically appears in Auto Scaling's metric dropdown.

### 7.3. How target tracking differs from threshold scaling

| Aspect | Threshold | Target tracking |
| --- | --- | --- |
| Input | Alarm threshold and scaling rule | Metric and target value |
| Operator decides | How many instances to add/remove per rule/step | Metric level to maintain |
| Control events | Manually create event-triggered tasks and bind rules | Auto Scaling manages associated tasks |
| Needs manual hysteresis? | Usually yes | Service has stabilization/warmup mechanisms; still needs tuning |
| Best suited for | Specific conditions, special scenarios | Metrics with a stable relationship to capacity |
| Risks | Flapping, conflicting rules, over- or under-adjustment | Wrong metric or overly low target causing wasteful scaling |

Per documentation, only **one target tracking rule per metric type** can be created in a scaling group. Do not attempt to edit the generated event-triggered tasks directly: those tasks are managed under the lifecycle of the target tracking rule.

### 7.4. More conservative scale-in than scale-out

Target tracking generally needs to respond quickly to rising demand, whereas scaling in too fast can cut capacity while requests are still running. The service provides stabilization checks and **instance warmup**, yet the application still requires draining, graceful shutdown, session persistence, and queue retries.

Some target tracking configurations allow disabling scale-in to use target tracking strictly for scale-out while managing reductions separately. That is an operational option, though without an alternative capacity reduction process, costs can grow unchecked.

### 7.5. Target tracking does not guarantee an exact number every minute

CPU values can oscillate around the target due to uneven request routing, varying memory/CPU across instance types, metric lag, warmup, and integer instance counts. In very small groups, removing a single instance significantly shifts per-instance load, so the system may hold steady rather than scaling in.

**Missing metrics or insufficient data** can also prevent target tracking from executing scaling activities; monitor input metric streams rather than checking only that the rule is Enabled.

## 8. Comparing the three methods in one table

| Criterion | Scheduled | Threshold | Target tracking |
| --- | --- | --- | --- |
| Trigger | Clock/schedule | Metric crosses threshold | Metric deviates from target |
| Predictability | Requires knowing time windows | No advance time knowledge needed | No advance time knowledge needed |
| Proactiveness | Adds capacity before load arrives | Reacts after metric breaches threshold | Continuously adjusts toward target per service mechanics |
| Core configuration | Time, simple rule or min/max/expected | Metric, threshold, window, rule | Metric, target, min/max, warmup |
| Strengths | Handles known peaks, easy cost budgeting | Easy to explain, fits custom conditions | Reduces manual step-size tuning |
| Weaknesses | Wrong forecasts, poor with unexpected traffic | Prone to flapping or slow reaction | Relies on metric scaling linearly with capacity |
| Example | Add ECS before 09:00 | CPU > 75% for 3 periods -> +2 | Keep CPU around 55% |
| Combination | Sets baseline capacity | Supplements on special triggers | Scales elastically above baseline |

**No single choice is "best" for every problem.** Workloads with regular peaks and unexpected spikes often need **scheduled base + dynamic scaling**, whereas a 01:00 batch job with steady duration may need only scheduled scaling.

## 9. Combining scheduled with target tracking without conflicts

This is a critical consideration with **Expected Instances**.

Suppose a group has min=3, max=16, expected=3. At 08:40, a scheduled task changes only **expected=8**. During the interval before expected=8 fully takes effect, target tracking might observe low CPU and trigger a scale-in or reset expected to the current machine count. As a result, the pre-peak schedule gets overridden.

Alibaba Cloud documentation recommends a coordinated pattern:

> **Scheduled tasks manage the baseline; target tracking/event-triggered rules manage elastic capacity above the baseline.**

### 9.1. Designing hourly baselines

Example for a group supporting expected count:

| Time | Min | Expected | Max | Meaning |
| --- | ---: | ---: | ---: | --- |
| Off-hours | 3 | 3 | 16 | Keep minimum 3 ECS |
| 08:40 | 8 | 8 | 16 | Establish baseline before peak |
| 09:00–18:00 | 8 | >=8 based on load | 16 | Target tracking can scale above 8 |
| 18:30 | 3 | 3, then load-adjusted | 16 | Lower floor, release capacity when unneeded |

The two scheduled tasks set **minimum and expected together** (where supported by group and method), rather than changing expected alone. With min=8, target tracking cannot scale in below 8 during hours requiring capacity.

**Note:** When lowering min and expected at the end of the day, if load remains high, target tracking may quickly add instances back; this is protective application behavior, not a failed scheduled task. Once load drops, capacity returns gradually depending on rules and session state.

### 9.2. Invariant rule

\[
Minimum\ Instances\le Expected\ Instances\le Maximum\ Instances
\]

If a scheduled task updates min to 10 while expected=8, or expected to 20 while max=16 without adjusting bounds properly, the task may fail. Do not let two automated processes modify min/max/expected independently without a unified owner and objective.

### 9.3. Why is changing expected alone risky?

Current documentation warns that event-triggered rules can overwrite expected during the lag window after a scheduled change, especially as target tracking continuously evaluates state. Therefore, establish an explicit **capacity floor** or use the recommended coordination mechanism for the group type.

Never treat scheduled tasks and target tracking as completely independent controllers: they act on the same scaling group and must share min/max limits and capacity plans.

### 9.4. When to combine threshold with target tracking?

They can be combined when separate metrics serve distinct objectives, such as:

- CPU target tracking keeps compute utilization steady.
- A separate event-triggered task monitors a critical backlog metric during batch windows.
- A scheduled task reserves capacity for marketing calendars.

However, if rules conflict—one trying to reduce ECS while another adds immediately—the system can oscillate and waste money. Designate a **primary source of truth for capacity**, define min/max, and prioritize business handling with appropriate metrics.

## 10. Cooldown, warmup, and instance lifecycle

### 10.1. Why do scaling activities not take effect instantly?

A scale-out goes through:

~~~text
Alarm or scheduled task
  -> Auto Scaling evaluates and starts activity
  -> Select instance type/AZ/vSwitch
  -> Create ECS, attach disk/network
  -> Boot OS, cloud-init, or bootstrap
  -> Load config, start application
  -> Register backend and pass health check
  -> ECS actually receives traffic, metrics gradually stabilize
~~~

Looking only at created ECS count can mislead you into thinking capacity is ready. Distinguish **actual instance count**, **InService instances**, **healthy backend count**, and **effective request capacity**.

### 10.2. Cooldown and warmup

**Cooldown** is a control period preventing scaling activities from firing repeatedly in an unstable manner, per policy/rule. **Instance warmup** is the window during which a new instance should not fully influence scale-decision metrics because it is still starting up or warming into load.

Distinct concepts:

| Mechanism | What it protects | Common mistake |
| --- | --- | --- |
| Cooldown | Prevents consecutive add/remove actions too quickly | Setting too long, slowing reaction |
| Warmup | Prevents treating an unready new ECS's low metrics as full capacity | Too short causes over-scaling, too long slows reaction |
| Health check | Ensures backend can serve traffic | Checking only TCP port open while app isn't ready |
| Lifecycle hook | Allows setup/cleanup steps during instance lifecycle | Waiting too long in hook, missing timeout handling |
| Connection draining | Lets active connections finish when removing a backend | Terminating instance immediately, dropping jobs/streams |

**Do not reuse the same number** for cooldown/warmup/health interval out of habit. Measure p95 bootstrap time, ALB healthy confirmation time, job duration, session timeout, and metric behavior.

### 10.3. Safe scale-in

When Auto Scaling wants to remove an ECS:

1. Stop accepting new requests/jobs if the app supports it.
2. Use supported load balancer deregistration/connection draining or lifecycle hooks.
3. Wait for in-flight work to finish or checkpoint.
4. Ensure data, logs, and session state are not lost.
5. Only then terminate the instance per approved lifecycle.

Verify the **scale-in policy** choosing which ECS to remove, instance protection modes, handling of externally attached instances, and specific hooks. Never put an ECS holding unique data or an app incapable of safe shutdown into an auto-terminating group.

## 11. Selecting the right metric for each workload

### 11.1. Spring Boot REST API behind ALB

If each request consumes relatively steady CPU, start with **ECS Average CPU Utilization target = 55–60%**. If the API is I/O-bound, consider **ALB QPS per Backend Server** (per supported features) or a custom metric tied to queue/backpressure.

Also measure:

- p50/p95/p99 latency.
- HTTP 5xx, timeouts, healthy backend count.
- Average and peak CPU, RSS/heap RAM, GC pauses.
- Database active connections, query latency, and saturation.
- Network/IOPS, ECS count, and cost.

**Low CPU + high latency** often indicates database or downstream API stalls; adding ECS usually won't help, so investigate root causes first.

### 11.2. Queue-processing background worker

Total queue length may keep rising even as workers scale up because incoming traffic also grows; total length does not necessarily reflect per-worker load. A meaningful metric is:

\[
BacklogPerWorker=\frac{ActiveMessages}{HealthyWorkers}
\]

Still measure **message age**, processing time, error rate, retries, and per-worker throughput. For long jobs, scale-in must ensure proper checkpoints and visibility timeouts.

You can use threshold scaling on queue depth or **custom target tracking** if integrated metrics meet requirements and are supported in your environment.

### 11.3. Event consumer / streaming

If consumers are bounded by partition/shard counts, scaling instances beyond partition count may yield zero throughput gain. Before setting an aggressive low target that scales workers endlessly, inspect event partitioning, downstream rate limits, and consumer group structure.

### 11.4. Self-managed databases

Scaling ECS instances running a database is not a simple "add replicas" operation like a web server; it involves replication, leader/follower roles, consistency, backups, and data permissions. For ApsaraDB RDS, compute scaling uses dedicated database service features—**never blindly apply ECS Auto Scaling API groups to RDS**.

### 11.5. ECS vs. ECI/Kubernetes

Auto Scaling can manage ECS or ECI groups per product specs, while **Kubernetes Horizontal Pod Autoscaler (HPA)** scales Pod counts and cluster/node autoscalers adjust node capacity. They are not the same control loop:

- HPA: application replicas at the Pod level.
- ECS Auto Scaling: ECS instance replicas in a group.
- Cluster autoscaler/node scaling: node capacity to schedule Pods.
- ECI: container instances depending on group or workload mechanisms.

Prevent controllers from fighting over the same capacity source or using incompatible metric units.

## 12. Designing min/max for load, quotas, and service levels

### 12.1. Calculating instance count from load testing

Suppose one API ECS sustains **350 RPS** while still meeting target p95 latency. Forecast peak is **2,000 RPS**.

Estimated instance count:

\[
N_{\text{basic}}=\left\lceil\frac{2000}{350}\right\rceil=6
\]

If you need redundancy for one failed instance while handling peak, test whether the **remaining 5 or 6 instances** carry the load, then set minimum/expected/max accordingly. Simple formulas never replace load testing because multiple instances share databases, caches, and networks.

If spare capacity is needed to absorb sudden spikes before autoscaling catches up, raise the baseline above the theoretical minimum.

### 12.2. Minimum and HA requirements

An application needing short RTO may set **minimum >= 2** across multiple AZs. Yet surviving an AZ failure requires checking backend distribution, remaining capacity in the surviving AZ, and failover behavior—not just N.

### 12.3. Maximum and quotas

Maximum must consider:

- **ECS quotas**, vSwitch IP quotas, ENIs, cloud disks, and related limits.
- Instance type stock availability per AZ; an allowlist of fallback types may be needed.
- ALB/NLB/CLB server group/backend limits and downstream capacity.
- Budgets for compute, Internet traffic, logging, and database connections.
- Risk of faulty metrics causing runaway scale-out.

Setting maximum = 50 in Console **does not guarantee 50 ECS can actually be created**: real-world capacity and quotas can block scale-out.

## 13. Integrated example: scheduled baseline plus CPU target tracking

### 13.1. Context

A retail system deploys a Spring Boot API behind ALB with multi-AZ ECS instances. Forecast:

- 00:00–08:40: low load, **3 ECS** suffice.
- 09:00–18:00: baseline load requires **8 ECS**.
- Occasional unscheduled flash sales spike CPU.
- SLO p95 latency under 200 ms, zero downtime tolerated on single-ECS failure.
- Boot, configuration, and health check of a new ECS take ~**7 minutes** per sandbox metrics.

**Reference design:**

- Group: **min 3**, **max 16**, expected 3 off-hours.
- **08:40:** scheduled task sets **min 8 and expected 8**.
- **18:30:** scheduled task restores **min 3 and expected 3**.
- Target tracking: **ECS Average CPU Utilization ~55%**.
- Backend: ALB server group with health check and proper deregistration/draining.
- Dashboard: InService ECS count, healthy backends, CPU, p95 latency, errors, RPS, and cost.

Do not schedule the increase at 09:00 when bootstrap is known to take 7 minutes.

~~~mermaid
flowchart TD
    Schedule["Scheduled tasks: hourly baseline"] --> AS["Auto Scaling group (3..16 ECS)"]
    Cloud["CloudMonitor average CPU"] --> TT["Target tracking 55%"]
    TT --> AS
    AS --> ECS["ECS across AZs"]
    ALB["ALB HTTPS"] --> ECS
    ECS --> RDS["ApsaraDB RDS"]
    ECS --> OSS["OSS"]
~~~

### 13.2. Simulated timeline table

| Time | Illustrative load/metric | Minimum | Expected/actual projection | Reason |
| --- | --- | ---: | --- | --- |
| 08:00 | Low CPU | 3 | 3 ECS | Off-hours |
| 08:40 | Peak not started yet | 8 | Ramping to 8 | Schedule sets baseline |
| 09:05 | CPU ~48–55% | 8 | ~8 | Ready for load |
| 12:10 | CPU ~78% | 8 | Target tracking may scale >8 | Noon spike |
| 13:00 | CPU drops near target | 8 | Holds or scales down gradually, not below 8 | Prevents premature scale-in |
| 18:30 | Load drops | 3 | May gradually scale in | Lower baseline and let rules react |
| 23:00 | Low CPU | 3 | 3 ECS | Maintain HA baseline |

This is an **illustrative projected scenario**, not a real Auto Scaling execution log. Final counts depend on actual rules, metrics, warmup, quotas, and group state.

### 13.3. What if a flash sale happens ahead of schedule?

Scheduled tasks do not know about surprise events, but target tracking can still scale out above the off-hours baseline. If a massive flash sale hits too abruptly, there will still be a wait window for new instances, risking errors or slow responses. Mitigate with extra capacity buffers, caching/rate limiting, queuing, or advance campaign notices to update schedules.

### 13.4. What if metrics are insufficient?

Target tracking relies on complete CloudMonitor metrics. If agents fail, backend targets aren't registered properly, or metrics aren't published, rules cannot react as planned. Alert on **missing metric data** and anomalies in capacity and SLOs.

## 14. Estimating scheduled scaling cost

Suppose you could keep **8 ECS** running 24 hours a day, vs. using schedules:

- Off-hours: **3 ECS for 16 hours**.
- Peak hours: **8 ECS for 8 hours**.

Scheduled **instance-hours**:

\[
3\times16+8\times8=112\ \text{instance-hours/day}
\]

Keeping 8 ECS all day:

\[
8\times24=192\ \text{instance-hours/day}
\]

Relative reduction in **instance-hours**:

\[
\frac{192-112}{192}\times100\%\approx41.7\%
\]

**This is not a promise of 41.7% savings on the total bill**: target tracking may add instances during spikes, provisioning/scale-in timing lags schedules, and ECS billing by type/purchase model, disks, load balancers, Internet egress, logs, and databases still incur costs. With prepaid subscriptions, scaling in instances does not automatically yield proportional savings.

A total cost model:

\[
Cost_{\text{total}}=Cost_{\text{compute}}+Cost_{\text{storage}}+Cost_{\text{network}}+Cost_{\text{LB}}+Cost_{\text{monitoring}}+\ldots
\]

For time-billed compute, multiply total instance-hours by the effective unit price of each ECS type. Check **Billing/Cost Management** and account/region pricing, discounts, EIPs, disks, and quotas before deployment.

Per Alibaba Cloud documentation, the **Auto Scaling** service itself carries no separate fee; organizations pay for the resources it provisions/manages and companion services. This **does not mean autoscaling is cheap by default**: a misconfigured rule can spin up unnecessary ECS instances.

## 15. Sandbox hands-on guide

**Prerequisites:** Learners have an authorized account, VPC/vSwitch, suitable ECS templates, a test app with a health endpoint, and an approved budget. Without a sandbox, complete the design configuration/simulated timeline; never modify production groups without change control.

### 15.1. Step 1 — Prepare a replicable application

- Build an image or launch template capable of auto-starting the service.
- Use organizational RAM roles/credentials; never put plaintext secrets in scripts.
- Ship logs centrally; store essential state outside ECS.
- Expose a readiness endpoint such as **/health/ready**.
- Ensure Security Groups/VPC permit ALB-to-backend traffic and ECS-to-dependency traffic.

### 15.2. Step 2 — Create an ECS scaling group

Learning parameters example:

~~~yaml
# THIS IS A DESIGN DOCUMENT, NOT YAML IMPORTABLE INTO ALIBABA CLOUD.
scaling_group:
  name: api-sandbox
  type: ECS
  minimum_instances: 2
  maximum_instances: 8
  expected_instances: 2
  architecture: x86_64
  source: approved-launch-template
  zones: [az-a, az-b]
  backend_group: alb-api-backends
  health_check: /health/ready
~~~

**Expected instances** applies only if that feature is enabled. The placeholder field names above aid discussion and are **not** official API parameters.

### 15.3. Step 3 — Create scheduled tasks

Create two test schedules spaced far enough apart to observe behavior:

1. **Scale-out:** at time T1, set minimum and expected to 4 ECS.
2. **Scale-in:** at T2, set minimum and expected back to 2 ECS.

Verify each task saves the right timezone and recurrence. If using "Run existing rule", remember scheduled tasks bind to **simple scaling rules** per current capabilities; do not attach target tracking directly like a simple rule.

### 15.4. Step 4 — Create threshold rules

Use CloudMonitor event-triggered tasks:

- CPU > 70% for several consecutive periods -> simple rule adds 1–2 ECS.
- CPU persistently low for a longer window -> simple rule removes 1 ECS.

Use these only in separate comparison labs, or disable them when switching to target tracking so two controllers do not fight over CPU without coordination. Verify trigger period, event condition, rule, and cooldown.

### 15.5. Step 5 — Create a target tracking rule

Set target **ECS Average CPU Utilization = 55%** or another Console-supported compatible metric. Configure warmup to real boot time, reasonable min/max, and verify scale-in enabled/disabled as intended.

Upon creation, verify the system-generated event-triggered tasks bound to the rule. Do not edit target-tracking-managed tasks as standalone tasks.

### 15.6. Step 6 — Run controlled load tests

Send traffic strictly to the **sandbox endpoint**. Use organization-approved load tools (JMeter, k6, or equivalent) and ramp gradually; never generate destructive requests or flood production.

Record:

| Timestamp | Test RPS | Avg CPU | ECS InService | Healthy backends | p95 latency | Scaling activity |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| T0 | Baseline | ... | ... | ... | ... | None |
| T1 | Light ramp | ... | ... | ... | ... | Per metric |
| T2 | High ramp | ... | ... | ... | ... | Scale-out if eligible |
| T3 | Post-warmup | ... | ... | ... | ... | Stable |
| T4 | Load drop | ... | ... | ... | ... | Scale-in if eligible |

Record only actually measured values; do not validate rule accuracy from a few illustrative numbers.

### 15.7. Step 7 — Test negative and failure cases

- When CPU barely exceeds the threshold for one short period, does the rule scale? Why?
- At maximum capacity, does scale-out breach the ceiling?
- When scheduled min is 4, does target tracking try to shrink to 2?
- While a new ECS is booting and not yet ready, does it receive production traffic?
- When stopping a test ECS, does the system detect failure and preserve minimum count?
- When metric data goes missing, what alerts fire and how does the system protect itself?
- During scale-in, how are in-flight jobs and HTTP sessions preserved?

After finishing, revert test resources to approved states and delete unneeded instances/groups to avoid lingering charges.

## 16. Verifying results: proper scaling is more than launching enough ECS

An experiment passes when you verify:

1. **Control plane:** tasks/rules are in the right state, scaling activities log outcomes, zero quota/capacity errors.
2. **Instance lifecycle:** ECS instances are created and InService, bootstrapping is clean, cloud-init/app show no errors.
3. **Data plane:** backends are healthy and actively serving requests/jobs.
4. **SLOs:** throughput, p95/p99 latency, and error rates stay within bounds.
5. **Feedback loop:** CPU/QPS/queue metrics move in the right direction as instances are added/removed.
6. **Security:** new ECS inherit proper SGs/RAM roles; no public ports opened or secrets stored in images.
7. **Cost:** instance-hours, EIP/disk/LB, and related fees stay within budget.
8. **Rollback:** tasks/rules can be disabled and min/expected reverted safely.

### 16.1. Effectiveness evaluation example

Suppose after scaling from 4 to 6 ECS, average CPU drops from 75% to 50%, yet p95 latency climbs from 180 ms to 400 ms. Auto Scaling appears to have succeeded on CPU, yet **the service objective still failed**. Inspect database connections, queueing, caches, networking, dependency errors, and ALB configuration.

Never optimize scaling group metrics in isolation while ignoring end-user SLAs/SLOs.

## 17. Troubleshooting: why isn't Auto Scaling behaving as expected?

| Symptom | Possible cause | Investigation steps |
| --- | --- | --- |
| Scheduled task didn't run | Wrong timezone/recurrence, task disabled, invalid time | Check task status, schedule, and scaling activities |
| Scheduled task ran, instance count unchanged | Expected not enabled, invalid min/expected/max bounds, quota/capacity | Inspect group config and activity errors |
| Scaled up on schedule, immediately scaled down | Target/event task overrode expected or min wasn't raised | Design baseline using min+expected together |
| CPU crossed threshold, no scaling | Not enough consecutive periods, metric lag, inactive task, disabled rule | Inspect CloudMonitor and task state |
| Target tracking silent | Missing data, wrong metric/server group, infeasible target | Inspect metric history and rule config |
| Scaling activity failed | Out of quota, instance type out of stock, vSwitch out of IPs, missing permissions | Inspect error message and fallback types/AZs |
| Instance created, backend Unhealthy | Bootstrap error, SG, port, health path, wrong image | Check instance logs/health checks |
| Scaled out heavily, latency unchanged | DB, downstream, network, or session hotspot | Run tracing and saturation analysis |
| Continuously scaling up and down | Close thresholds, bad cooldown/warmup, noisy metric | Tune hysteresis, targets, and stabilization |
| Scale-in causes client errors | Sessions/jobs cut off prematurely, missing draining | Lifecycle hooks, graceful shutdown |
| No scale-in despite low CPU | High min, scale-in disabled, instance protection, insufficient periods | Check min, rule, protection, scaling activities |
| Right instance count, too expensive | Target too low, min too high, slow scale-in, leftover disk/EIP charges | Compare load profile, budget, and resource cleanup |
| Fails in only one AZ | Instance type stockout, VSwitch/SG/route error | Compare zone placement, quotas, and backend health |

### 17.1. Troubleshooting flow

~~~mermaid
flowchart TD
    A["Scaling behavior off expectations"] --> B{"Did task/rule trigger?"}
    B -->|No| C["Check schedule, metric, alert window, status"]
    B -->|Yes| D{"Did scaling activity succeed?"}
    D -->|No| E["Quotas, AZ capacity, image, RAM permissions, VSwitch IPs"]
    D -->|Yes| F{"ECS InService and backend Healthy?"}
    F -->|No| G["Bootstrap, health check, SG, app logs"]
    F -->|Yes| H{"Did SLOs and metrics improve?"}
    H -->|No| I["Downstream bottlenecks, config, warmup, and rules"]
    H -->|Yes| J["Reconcile costs, capacity, and runbooks"]
~~~

**Do not "fix" issues by raising maximum endlessly or opening Security Groups wide.** Read scaling activity details, CloudMonitor metrics, and application logs to find the exact failing layer.

## 18. Security and operations for elastic compute

A scaling group has authority to launch multiple ECS instances. If a template or permission is misconfigured, the mistake propagates across all new replicas. Therefore:

- Apply **least-privilege** RAM policies for operators creating/editing groups, scaling rules, and launch templates.
- Separate application runtime roles from control-plane operator roles; avoid root AccessKeys.
- Keep images patched, review cloud-init/user data, and keep plaintext secrets out.
- Use private vSwitches and tight Security Groups; do not assign EIPs to every instance if traffic only enters through ALB.
- Enforce configuration controls and audit changes to tasks/rules/min/max.
- Alert on **maximum reached**, **insufficient healthy instances**, **scaling failure**, **metric missing**, and **budget exceeded**.
- Review OSS/RDS permissions, network egress, and database connections as replica counts grow.
- Assign rule owners and review dates so temporary campaign tasks do not linger indefinitely.

Scaling can add machines faster than an operations team can inspect manually. **Reproducible configuration and automated observability are design requirements, not afterthoughts.**

## 19. Scenario exercises and guidance

### 19.1. Scenario A — Predictable daily traffic surge

An online training app peaks from 19:00–22:00; provisioning an ECS takes 10 minutes.

**Question:** Which policy should be used and when should scale-up occur?

**Guidance:** Use scheduled scaling to establish baseline capacity before 19:00 (e.g., 18:45–18:50 per boot measurements), combined with target tracking or thresholds for unexpected spikes. Lower the baseline after 22:00 without shrinking if live load stays high.

### 19.2. Scenario B — Unpredictable traffic

An API receives random traffic where CPU cost scales roughly linearly with RPS.

**Guidance:** Start with CPU target tracking or ALB QPS/backend per supported capabilities; set min for HA, max per quotas/budget, and warmup per startup time. Track p95 latency and error rates to validate the target value.

### 19.3. Scenario C — High latency with slow database

App CPU is 35%, p95 latency is 900 ms; database is near 100% IOPS.

**Guidance:** Do not scale out API ECS just because latency is high. Investigate/optimize database queries, pools, caching, or upgrade database capacity. CPU Auto Scaling will not fix downstream bottlenecks.

### 19.4. Scenario D — Flapping around 60% CPU

Scale-out rule triggers at CPU > 60%, scale-in at < 60%, both using one evaluation period.

**Guidance:** Separate thresholds with hysteresis (e.g., 70% and 35%), increase evaluation periods for scale-in, and tune cooldown/warmup. Alternatively, evaluate target tracking for better built-in stabilization if the metric fits.

### 19.5. Scenario E — Unstable scheduled + target tracking

At 08:40 scheduler sets expected=8, but at 08:41 the group still has 3 instances and target tracking resets expected down because CPU is low.

**Guidance:** Configure the scheduled task to set **min=8, expected=8** together on expected-enabled groups rather than changing expected alone; check min<=expected<=max constraints and other automations.

### 19.6. Scenario F — Queue workers failing to scale properly

Queue backlog grows while worker CPU sits at 20% due to I/O waits.

**Guidance:** CPU does not reflect backlog. Use queue depth/age, throughput per worker, or backlog per worker with tailored logic; avoid scaling past downstream limits, cap concurrency, and test idempotency on scale-in.

## 20. Production readiness checklist

- [ ] Application can scale out/in without relying solely on local state.
- [ ] Images/launch templates are reproducible and use RAM roles/secrets securely.
- [ ] Scaling group has correct VPC/vSwitch/AZ, SG, instance types, and config source.
- [ ] Minimum satisfies HA; maximum aligns with quotas, downstream capacity, and budget.
- [ ] Expected instances is used appropriately per group feature state.
- [ ] Scheduled tasks have accurate run times, timezones, recurrences, and matching scale-in tasks.
- [ ] Threshold tasks have valid metrics, reference periods, triggered-after counts, and rules.
- [ ] Target tracking uses a metric reflecting per-instance load and a justified target.
- [ ] No conflicting rules fight each other; scheduled min/expected coordinate with dynamic rules.
- [ ] Warmup, cooldown, health checks, connection draining, and lifecycle hooks align.
- [ ] ALB/backends only route traffic to ready ECS instances.
- [ ] Tested for spikes, missing metrics, AZ/instance failures, and hitting max capacity.
- [ ] Monitoring covers healthy backends, actual/InService instances, RPS, latency, errors, and costs.
- [ ] Rollback runbooks and owners exist for temporary schedules/resources.

## 21. Official references

The following Alibaba Cloud pages explain the features discussed. Verify exact specs for **ECS/ECI type, region, and Console/API** before production deployment:

1. [What is Auto Scaling?](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/what-is-auto-scaling) — Auto Scaling scope, core components, and billing principles.
2. [How Auto Scaling works](https://www.alibabacloud.com/help/en/auto-scaling/product-overview/how-auto-scaling-works) — scheduled, dynamic, fixed, health, and mixed modes.
3. [Auto Scaling workflow](https://www.alibabacloud.com/help/en/auto-scaling/getting-started/usage-process) — scaling group, instance configuration, and scaling rules.
4. [Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules) — simple, step, target tracking, predictive, and group-type conditions.
5. [Configure scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scheduled-tasks) — schedules, recurrence, simple rules, and modifying min/max/expected.
6. [Configure scaling group counts using scheduled tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/configure-the-maximum-minimum-and-expected-numbers-of-instances-by-using-scheduled-tasks) — min<=expected<=max constraints.
7. [Event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-11) and [Configure event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-event-triggered-tasks) — CloudMonitor alarms, statistical periods, and triggers.
8. [Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules) — target metrics, warmup, scale-in, and rule-managed event tasks.
9. [Coordinating scheduled and event-triggered tasks](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-scheduled-and-event-triggered-tasks) — resolving conflicts between scheduled expected and target tracking.
10. [Custom target tracking metric](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/custom-target-tracking-scaling-rule) — composite metrics such as backlog per instance.
11. [Create an ECS scaling group](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-an-ecs-scaling-group) — minimum/maximum, launch templates, and instance selection.
12. [Instance lifecycle](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-lifecycles) — instance states, hooks, and scale-in.

**Conclusion:** Scheduled scaling proactively prepares for predictable loads; threshold scaling reacts to metric conditions; target tracking adjusts capacity to hold a target load level. When **minimum/expected/maximum**, metrics, warmup, and lifecycle are combined properly, these three approaches help Alibaba Cloud applications handle growth, maintain availability, and control costs without provisioning peak ECS counts permanently.
