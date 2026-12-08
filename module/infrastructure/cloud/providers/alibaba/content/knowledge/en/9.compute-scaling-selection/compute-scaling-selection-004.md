# Cooldown, Warm-up, and Handling Instance Count Oscillation on Alibaba Cloud

## 1. Why do Auto Scaling systems easily oscillate?

An online learning platform on Alibaba Cloud may only need two **Elastic Compute Service (ECS)** machines when few students are online, yet need eight machines during online exam hours. Auto Scaling can add or remove machines based on metrics and scaling rules. If designed without accounting for startup lag, noisy metrics, and safe instance draining time, the ECS group will continuously cycle **scale-out -> scale-in -> scale-out** without making the application any more stable.

This phenomenon is commonly called **scaling oscillation**, **flapping**, or **thrashing**. Consequences include:

- Many new ECS instances are provisioned and then reclaimed before meaningfully absorbing load.
- Caches, JVM JIT, thread pools, and database connections must repeatedly re-initialize.
- HTTP 5xx errors or p95/p99 latency spike when newly added machines are not yet healthy or removed machines still hold active requests.
- Higher compute, disk, log, and operational costs even though successful request throughput does not increase.
- CloudMonitor data arrives with delay, causing policies to misread the impact of the previous scaling action.

In the **CLOUD_PROVIDERS_ALIBABA** module, this lesson belongs to the **Compute Scaling and Selection** chapter, directly tying into ECS, VPC, RAM roles, OSS, databases, containers, serverless, monitoring, and cost control.

**Learning objectives:** After this lesson, learners can distinguish cooldown from warm-up, understand the limits of each Alibaba Cloud scaling rule type, design hysteresis and evaluation windows, set capacity floors, protect scale-in, measure Spring Boot startup times, load-test, and diagnose oscillation with evidence.

## 2. Components in a scaling control loop

### 2.1. Scaling group and scaling rules

A **scaling group** manages a set of ECS instances or supported scalable resource types. The group defines **Minimum Number of Instances (MinSize)**, **Maximum Number of Instances (MaxSize)**, desired capacity settings when applied, vSwitches/zones, and how backends register with a load balancer.

A **scaling configuration or launch template** describes new instances: family/vCPU/RAM, image, disks, vSwitch, Security Group, instance RAM role, user data, and supported options.

A **scaling rule** defines the capacity adjustment logic. Per 2026 Auto Scaling documentation, ECS groups support four main types:

| Rule type | Purpose | Notable mechanism |
| --- | --- | --- |
| Simple scaling | Add, remove, or set an explicit instance count | Can configure rule-level cooldown on simple rules |
| Step scaling | Adjust in steps based on metric threshold breach magnitude | Supports Instance Warmup Time |
| Target tracking | Adjust to keep a metric near a target value | Has warm-up, scale-out/in evaluation counts, and stabilization logic |
| Predictive scaling | Forecasts load from history to adjust boundaries/scheduled capacity per product capabilities | Helps pre-provision before predictable load |

**ECI-type scaling groups** do not share the exact same rule scope as ECS-type groups. Do not copy an ECS configuration straight to ECI without verifying compatibility and quotas.

### 2.2. States that are not synonymous

An instance created by Auto Scaling passes through distinct milestones:

~~~mermaid
flowchart LR
    METRIC["CloudMonitor receives load samples"] --> ALERT["Alarm condition met"]
    ALERT --> ACT["Scaling activity starts"]
    ACT --> ECS["ECS provisioned / Running"]
    ECS --> BOOT["User data, JVM, app bootstrap"]
    BOOT --> READY["Readiness and LB healthy"]
    READY --> SERVE["Serving load steadily"]
    ACT -. "Activity completes per workflow" .-> COOL["Event-triggered cooldown"]
    ECS -. "Excluded from metrics per supported rules" .-> WARM["Instance warm-up"]
~~~

Dashed lines represent **separate timing mechanisms**, not mandatory sequential steps.

- **Running:** VM and OS are active; the Java application may not be listening on its port yet.
- **Ready:** Spring Boot passes its readiness check; the LB can route requests per health policy.
- **Warming:** the new instance is not yet treated as a stable metric/capacity source by supported rule types.
- **Scaling activity complete:** resource creation/reclamation reaches completion in Auto Scaling.
- **Cooldown:** restricts subsequent scaling requests after an activity for applicable trigger sources.

**There is no rule saying warm-up = cooldown.** Warm-up is a parameter about **instance/metric** stability; cooldown is a rule throttling **activity triggers** from events.

## 3. What does cooldown actually do?

### 3.1. Applicable scope in Alibaba Cloud

Alibaba Cloud's **Cooldown period** documentation (updated **2026-07-23**) describes cooldown as a lockout window after a scaling activity that changes instance count completes. During this window, Auto Scaling **rejects new scaling requests sent by CloudMonitor event-triggered tasks**.

Key facts to remember:

1. A scaling group has a **Default Cool-down Time**.
2. A **simple scaling rule** can define its own **Cooldown Time**; if omitted, the group default applies.
3. If both group and simple rule define values, the rule's cooldown takes precedence for that activity.
4. The cooldown timer starts when **the last instance is successfully added to or removed from the group** in a count-changing activity. If an activity does not change the machine count, no new cooldown starts under that rule.
5. **Manual execution**, **scheduled tasks**, min/max changes, or corresponding API calls **are not blocked by cooldown in this way**.
6. Disabling and re-enabling a scaling group can **reset an active cooldown**.

**Common misconception:** "During cooldown, no add/remove machine actions can happen at all." This is false because cooldown applies selectively by trigger source.

**Rule-type note:** the **Cooldown** parameter in the CreateScalingRule API applies only to **simple scaling rules**. Step and target tracking rules have their own parameters and behaviors; do not assume they use the Cooldown field identically to simple rules.

### 3.2. Cooldown timeline example

Suppose the group default is **300 seconds**, simple rule Add2 sets **600 seconds**, and CloudMonitor triggers Add2:

~~~text
10:00  High CPU, CloudMonitor triggers Add2.
10:01  ECS creation activity begins.
10:05  Last ECS added successfully; activity completes.
10:05  600-second cooldown starts, expected to end around 10:15.
10:08  New request from event-triggered task -> rejected due to cooldown.
10:10  Appropriate scheduled/manual action -> not blocked solely by cooldown.
10:15  New CloudMonitor requests can be evaluated under current rules.
~~~

These are **illustrative timestamps**, not a guarantee that provisioning takes four minutes or alarms fire to the exact second. When investigating, rely on the real account's scaling activity history.

### 3.3. Too-short vs. too-long cooldown

| Design | Benefit | Risk |
| --- | --- | --- |
| Too short | Faster reaction to subsequent alarms | Back-to-back activities while backend/metrics are still unstable |
| Appropriate | Time to observe the effect of the activity | Still requires measuring time-to-ready and metrics |
| Too long | Fewer alarm-driven activities | New spikes may wait too long before scaling out |
| Zero | No pause enforced by this parameter | Easy flapping in systems with noisy metrics |

Because cooldown can delay **CloudMonitor-driven scale-out requests as well**, do not lengthen cooldown indefinitely just to cut bills. Balance SLOs, boot times, and burst recovery needs.

## 4. Warm-up: when does a new instance deliver real capacity?

### 4.1. ECS boot vs. Spring Boot readiness

A new ECS instance typically must:

1. Be provisioned in an eligible vSwitch/zone; attach ENI, disks, and Security Group.
2. Boot OS, execute cloud-init/user data.
3. Fetch configs/secrets via instance RAM role if needed; start Java.
4. Initialize Spring Context, connection pools, caches, and dependencies.
5. Return successful readiness; pass ALB/CLB health checks.
6. Receive traffic and reach steady CPU, latency, and throughput under load.

**ECS Running does not equal Spring Boot Ready.** Checking only whether port 8080 is open can still let the LB send traffic to a cold-starting VM, causing errors and metric oscillation.

### 4.2. Instance Warmup Time by rule type

Auto Scaling documentation describes **Instance Warmup Time** for **step scaling** and **target tracking**, via the API parameter **EstimatedInstanceWarmup**.

During this period, the new instance is in the scaling group, but its metrics **are excluded from the aggregated metrics** used by the rule per product mechanics. Warming instances are also excluded from **base capacity** in applicable scaling calculations.

Official doc example: a group has 2 steady instances and adds 5 instances with a 300-second warm-up. If another scale-out calculation is evaluated while those 5 machines are still warming, the system can use the **2 steady instances** as the baseline instead of assuming all 7 machines are at full capacity.

Read carefully: warm-up governs **monitoring data and capacity calculations**; actual rule execution still depends on other conditions. Do not infer that every rule is always allowed to scale again during warm-up, nor that all rules are locked throughout it.

**Simple scaling rules lack the same warm-up parameter** as step/target tracking. With simple rules, compensate via cooldown, alarm evaluation counts, health checks, and capacity buffers.

### 4.3. Measuring actual warm-up instead of copying 300 seconds

Sample measurement run:

| Run | ECS Running | Spring Boot Ready | LB healthy | Metrics stabilized |
| --- | ---: | ---: | ---: | ---: |
| Test A | 50 s | 142 s | 171 s | 218 s |
| Test B | 55 s | 158 s | 190 s | 247 s |
| Test C | 48 s | 151 s | 181 s | 236 s |

These numbers are **completely hypothetical** measured from ECS creation start. From this, the team can test a **270–300 second** warm-up, then validate across more boots, zones, and load levels.

Factors that shift warm-up duration:

- Oversized images, container image pulls, or downloading packages from the Internet.
- Java class loading, JIT, GC, Spring Context, and migrations.
- Slow RDS/Redis/OSS responses or connection pools opening too many connections simultaneously.
- Insufficient vSwitch IP capacity or ECS type stockouts in the selected zone.
- LB health checks requiring multiple consecutive passes before marking healthy.
- Secret fetching, IAM roles, or unready network endpoints.

**Too short a warm-up** injects unstable samples into calculations. **Too long a warm-up** excludes useful machines from calculations too long. Choose the value using real baselines and tests.

### 4.4. Readiness differs from warm-up and cooldown

| Mechanism | Question it answers | What it does not guarantee |
| --- | --- | --- |
| Spring Boot readiness | Is the app ready to handle requests? | Does not ensure policies compute metrics accurately |
| LB health check | Can traffic be routed to this backend? | Does not set scaling group cooldown |
| Instance warm-up | Should the new instance's metrics/capacity be counted yet? | Does not make application code boot faster |
| Cooldown | Should new CloudMonitor scaling requests be accepted right now? | Does not prove backends are healthy |

Proper design requires managing **all four** rather than expecting any single parameter to solve everything.

## 5. Why does instance count oscillate?

### 5.1. Auto Scaling is a controller with lag

~~~mermaid
flowchart LR
    LOAD["Demand: RPS / jobs"] --> MEASURE["CloudMonitor metrics"]
    MEASURE --> POLICY["Scaling rule"]
    POLICY --> CHANGE["Create / remove ECS"]
    CHANGE --> CAP["Capacity effective after bootstrap"]
    CAP --> MEASURE
    DB["Database / Cache / Queue"] -. "Affects signals" .-> MEASURE
~~~

Controller inputs are observed **after** system state changes. If every high-CPU reading adds machines while newly added machines take several minutes to serve, the controller may request more machines before seeing the effect of the prior step.

### 5.2. Root causes to distinguish

- **Tight thresholds:** scale-out at CPU > 60%, scale-in at < 59%; minor noise reverses direction.
- **Short evaluation window:** a single sample triggers an action.
- **Warm-up metrics not excluded:** idle newly booted machines artificially pull average CPU down.
- **Aggressive scale-in:** removing too many ECS at once overloads remaining machines and triggers scale-out again.
- **Metric uncoupled from capacity:** total requests do not drop per instance when ECS are added, or DB is the bottleneck.
- **Cold-start and health checks:** LB backends aren't healthy yet; total capacity differs from serving capacity.
- **Conflicting policies:** CPU target tracking, CPU simple alarms, and scheduled desired capacity all drive the same group.
- **Missing, delayed, or outlier metrics:** decisions made on unstable snapshots.

Inspect **ECS counts, healthy backends, per-instance CPU, RPS, p95/p99, queue lag, and activity history** on one shared timeline.

### 5.3. Hysteresis: separating scale-out and scale-in thresholds

**Hysteresis** places two conditions far enough apart so minor fluctuations do not immediately reverse scaling direction.

Example for a test ECS group using **simple rules**:

~~~text
Scale-out:
  Average CPU >= 70% for 3 consecutive 60-second periods
  -> Add 2 ECS

Scale-in:
  Average CPU <= 30% for 12 consecutive 60-second periods
  -> Remove 1 ECS

Scaling group:
  MinSize = 2
  MaxSize = 10
  DefaultCooldown = 300 seconds

Simple scaling rules:
  Add2: Cooldown = 300 seconds
  Remove1: Cooldown = 600 seconds
~~~

These are **illustrative thresholds**, not default optimal configs. Remove1's cooldown could block a scale-out alarm if a spike returns right after scale-in; test sensitivity and fallback plans.

### 5.4. Fast scale-out, conservative scale-in

Most live APIs suffer damage when under-provisioned during a spike, whereas keeping an extra ECS briefly mostly affects cost. Common strategy:

1. Scale out promptly when multiple samples confirm high CPU/QPS.
2. Scale in slowly when load stays low long enough and backlog is empty.
3. Remove instances in small steps to avoid shifting excessive load onto survivors.
4. Maintain **MinSize** for baseline operations and HA.
5. Pre-scale on schedule if class/exam hours are known in advance.
6. For long jobs, do not scale in purely on low CPU while the queue still holds tasks.

These are design principles, not a guarantee that every app needs identical thresholds or durations.

## 6. Choosing rules to prevent flapping

### 6.1. Simple and step scaling

**Simple scaling** fits explicit adjustments: add two ECS or remove one ECS. It can use group/rule cooldowns and event-triggered tasks with consecutive alarm periods.

**Step scaling** fits workloads where different overload levels demand different actions—for example, CPU 80–90% adds 2 machines, above 90% adds 3 machines per valid rules. Step scaling supports warm-up to exclude unstabilized metrics from decisions.

Avoid rules that **add 10 machines on a single threshold breach** without testing DB/OSS limits. Constrain MinSize/MaxSize, pricing, and rate of change.

### 6.2. Target tracking

Target tracking automatically computes counts to hold a metric near **TargetValue**, such as average CPU around 50% or ALB QPS per backend at a load-tested target.

Common parameters:

| Parameter | Effect |
| --- | --- |
| **TargetValue** | Target metric value |
| **EstimatedInstanceWarmup** | Excludes new instances from metrics/capacity per rule |
| **ScaleOutEvaluationCount** | Consecutive periods meeting scale-out condition |
| **ScaleInEvaluationCount** | Consecutive periods meeting scale-in condition |
| **DisableScaleIn** | Whether the rule can automatically remove instances |
| **MinSize/MaxSize** | Capacity boundaries managed by the group |

In Alibaba Cloud documentation examples, using 60-second monitoring periods, scale-out uses **3 consecutive periods** and scale-in uses **15 consecutive periods**. That illustrates favoring faster growth over shrinkage, not an immutable default across all regions/metrics.

Target tracking already contains stabilization logic. Do not add simple CPU alarms on top of the same CPU metric trying to "correct" counts unless controller interactions are explicitly designed.

### 6.3. Metrics must respond when capacity changes

A useful target-tracking metric reflects **load per unit of capacity**, such as average ECS CPU or ALB QPS per backend. When total load stays constant and ECS are added, per-backend metrics generally drop.

If you track **total incoming requests** without dividing by worker count, adding ECS does not lower total requests; the controller cannot infer the effect of adding capacity. For queue workers, use queue depth per worker when the platform supports suitable custom metrics.

### 6.4. Predictive and scheduled scaling

Knowing exams start at 08:00, the team can raise capacity at **07:50** or an empirically measured boot offset instead of waiting for CPU to spike at 08:03 before provisioning.

Predictive scaling relies on historical load; it works better with clear periodicity and ample history. It cannot accurately predict every anomaly. Cap costs, verify forecasts, and monitor actual SLOs.

**Cooldown does not automatically block every scheduled action.** Hence scheduled scale-in and event-driven scale-out can clash if plans lack a unified owner.

## 7. Calculating capacity needs and reaction time

### 7.1. Estimating ECS count from load tests

Suppose one Spring Boot ECS sustains **120 requests/sec** at the target SLO in testing, peak requires **600 requests/sec**, and the team plans up to **70% of tested capacity** for headroom:

~~~text
Required ECS =
  ceil(Peak RPS / (RPS per ECS at tested SLO × target utilization))

= ceil(600 / (120 × 0.70))
= ceil(7.142857...)
= 8 ECS
~~~

The result **8 ECS** is a hypothetical calculation, not an Alibaba Cloud sizing prescription. Re-verify across request types, payload sizes, instance families, JVM GC, RDS connections, load distribution, and load balancer limits.

### 7.2. Why raising MaxSize is not enough

Suppose a group has 2 baseline machines and traffic spikes from 150 to 600 RPS in 30 seconds while ECS provisioning and Spring Boot startup take 4 minutes. Even with MaxSize = 20, **needed capacity will not appear immediately**.

Time from spike to useful backend capacity includes:

~~~text
T_effective_capacity ~
  monitor sampling + consecutive evaluation
  + scaling queue + ECS provisioning
  + user-data / JVM bootstrap
  + LB health checks
  + application stabilization
~~~

Components may overlap and vary with load; this formula is an analytical framework, not an official SLA sum.

Practical mitigations:

- Keep enough base capacity to absorb bursts during boot time.
- Use scheduled/predictive pre-scaling for known peaks.
- Shrink bootstrap time: baked golden images, pre-installed dependencies, lean Spring Boot startup.
- Use CDN/OSS for static files to offload CPU/IO from ECS.
- Eliminate database bottlenecks; cache or batch where suitable.
- Ensure sufficient quotas, vSwitch IPs, and ECS stock across zones.

### 7.3. Application SLOs are the true objective

A group at 45% CPU with 1,500 ms p99 HTTP latency still has a problem:

- DB locks or connection exhaustion.
- Hot spots on some ECS from skewed routing.
- Repeated waits on OSS/external APIs.
- GC pauses, thread pool queues, or excessive retries.
- A newly added backend placed into the LB without sufficient warm-up.

Monitor CPU **alongside** ALB QPS, healthy backends, p95/p99, 5xx, connection pools, queue lag, and downstream latency.

## 8. Designing Spring Boot for safe scale-out/scale-in

### 8.1. Reproducible and observable bootstrap

A new instance must boot identically to older ones: same image/build, environment config, and RAM permissions. User data must be **idempotent**, have timeouts, never leak AccessKeys, and never auto-run breaking database migrations from every node.

Optimizations:

- Avoid downloading huge dependencies from the Internet on every boot.
- Use instance RAM roles for OSS/secret access instead of hardcoded keys.
- Use bounded retries for startup dependencies, never infinite loops.
- Log milestones: ECS boot, JVM start, Spring Context ready, LB healthy.
- Enable CloudMonitor and agents per configuration.
- Keep sessions external to any single ECS's memory.

### 8.2. Readiness and graceful shutdown

Illustrative Spring Boot configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true

server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

With Spring Boot Actuator on supported versions, standard health probes include:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Check exposure settings, security filters, and health groups for your exact version. **Never expose all Actuator endpoints to the Internet.** Readiness should reflect request-handling readiness without depending on non-critical services that could simultaneously yank all instances from the LB.

**Readiness does not replace Instance Warmup Time:** an ECS can enter LB rotation while its metrics are still excluded from scaling rule warm-up calculations.

### 8.3. Graceful scale-in with lifecycle hooks

~~~mermaid
sequenceDiagram
    participant AS as Auto Scaling
    participant Hook as Lifecycle Hook
    participant LB as Load Balancer
    participant App as Spring Boot ECS
    participant Q as Queue / Storage
    AS->>Hook: Scale-in activity enters wait phase
    Hook->>LB: Drain / stop sending new requests
    LB-->>App: Stops routing new sessions once drained
    App->>App: Complete in-flight requests / transactions
    App->>Q: Ack or checkpoint work
    Hook-->>AS: Complete hook / configured timeout
    AS->>App: Reclaim instance
~~~

A lifecycle hook **does not automatically perform draining**; it requires integrating actions, callbacks/heartbeats, and timeouts per product capabilities. For long requests, WebSockets, long jobs, or multipart uploads, implement reconnects, idempotency, or checkpoints.

Alibaba Cloud documentation warns that **directly stopping, deleting, or removing an instance** does not trigger lifecycle hooks like a group-managed scale-in workflow. Always test the exact orchestration path used in production.

### 8.4. Avoiding new errors during scale-in

- Scale in only if remaining ECS instances hold enough healthy capacity.
- Check queue backlogs, in-flight HTTP requests, and RDS connections.
- Configure instance removal policies accounting for zone balance and special resources.
- Never store critical state solely in the RAM of a reclaimable ECS.
- When an ECS scales in, log whether the app finished draining.
- If scale-in triggers HTTP 502/503 or lost jobs, fix lifecycle draining before shortening cooldown.

## 9. Two practical configurations: pick one, do not mix

### 9.1. Option A: simple rules to explore cooldown

| Item | Hypothetical value |
| --- | --- |
| Scaling group | learning-api-asg |
| MinSize / MaxSize | 2 / 10 ECS |
| DefaultCooldown | 300 seconds |
| Scale-out alarm | CPU >= 70%, 3 consecutive 60-second periods |
| Scale-out rule | Add 2 ECS; Cooldown 300 seconds |
| Scale-in alarm | CPU <= 30%, 12 consecutive 60-second periods |
| Scale-in rule | Remove 1 ECS; Cooldown 600 seconds |
| Health | Spring Boot readiness + load balancer health |
| Scale-in | Tested lifecycle hook/drain |

Example after Add2 completes at 14:04:

~~~text
14:00 CPU rises and CloudMonitor begins recording.
14:03 Alarm condition met, invokes Add2 rule.
14:04 Scaling activity finishes, 300s cooldown starts.
14:06 CPU still high, next alarm request may be rejected.
14:09 Cooldown expires, new alarms can be evaluated.
14:20 CPU stays low long enough, Remove1 rule can trigger.
14:21 Scale-in activity finishes, 600s cooldown starts.
~~~

These timestamps are strictly **illustrative**. Remove1's dedicated cooldown can delay CloudMonitor-triggered scale-out if load returns quickly—a trade-off you must measure.

Simple rules lack an equivalent EstimatedInstanceWarmup parameter; you must still measure bootstrap times to choose sensible alarm windows, cooldowns, and MinSize.

### 9.2. Option B: target tracking with warm-up

| Item | Hypothetical value |
| --- | --- |
| Scaling group | ECS group 2–10 instances, integrated with LB |
| Metric | Average CPU Utilization |
| TargetValue | 50% |
| EstimatedInstanceWarmup | 300 seconds |
| ScaleOutEvaluationCount | 3 |
| ScaleInEvaluationCount | 15 |
| DisableScaleIn | false after testing graceful drain |
| Health | Readiness + LB health |
| Scale-in protection | MinSize, removal policy, lifecycle hook |

Target tracking **calculates machine counts automatically**, rather than rigidly adding one machine whenever CPU exceeds 50%. If the system is I/O-bound, consider ALB QPS/backend or a meaningful custom metric instead of CPU.

**Do not leave Option A's simple CPU alarms enabled on the same CPU metric** when testing Option B. Mixing rules makes it hard to tell what triggered a scaling activity.

### 9.3. Design record, not an API config

~~~yaml
# YAML capturing exercise choices, NOT an API schema.
lab:
  workload: "spring-boot-learning-api"
  scalingGroup:
    minimum: 2
    maximum: 10
    zones: ["zone-a", "zone-b"]
  targetTracking:
    metric: "CpuUtilization"
    targetValuePercent: 50
    estimatedInstanceWarmupSeconds: 300
    scaleOutEvaluationCount: 3
    scaleInEvaluationCount: 15
  app:
    readiness: "/actuator/health/readiness"
    ramRoleRequired: true
    gracefulDrainRequired: true
  acceptance:
    p95LatencyMsMax: 300
    http5xxPercentMax: 1
    repeatedCountFlapping: false
~~~

All numbers and SLOs are **lab assumptions**, not Alibaba Cloud defaults.

## 10. Hands-on lab: measuring warm-up, testing scale-out and scale-in

### 10.1. Preparing the environment

Build a test environment with:

1. An ECS-type scaling group and vSwitches in at least two zones if verifying HA.
2. A launch template with the Spring Boot image, Security Group, RAM instance role, and valid settings.
3. Load balancer/server group with health checks pointing to readiness.
4. CloudMonitor metrics and the scaling activity history page.
5. An approved load generator with request rate limits and error-rate kill switches.
6. Observability for Spring Boot p95/p99, CPU, HTTP 5xx, LB healthy backends, and database.

Do not run stress tests outside approved scope or let the scaling group exceed the test budget.

### 10.2. Measuring time until a new machine serves load

Record timestamps per ECS:

~~~text
t0 = Activity starts creating ECS
t1 = ECS Running
t2 = Spring Boot startup completed
t3 = readiness returns HTTP 200
t4 = Load balancer target healthy
t5 = CPU/QPS/latency stabilize under normal load
~~~

Example data:

| Test | t3 from t0 | t4 from t0 | t5 from t0 |
| --- | ---: | ---: | ---: |
| 1 | 140 s | 175 s | 220 s |
| 2 | 156 s | 192 s | 247 s |
| 3 | 148 s | 180 s | 233 s |

**Simulated data** only shows how to estimate warm-up around 270–300 seconds. Production systems require more trials across cold caches, different zones, different instance types, and realistic traffic.

### 10.3. Creating scaling rules on Alibaba Cloud

General console steps:

1. Go to **Auto Scaling -> Scaling Groups**, select region and ECS group.
2. Verify MinSize, MaxSize, vSwitches/zones, launch template, and LB association.
3. Go to **Scaling Rules and Tasks -> Scaling Rules -> Create Scaling Rule**.
4. Choose **simple** or **target tracking** per the chosen plan.
5. For simple, configure add/remove rules, CloudMonitor event-triggered tasks, and cooldowns.
6. For target tracking, configure target metric, warm-up, scale-out/scale-in evaluation counts, and Disable Scale-in.
7. Record rule ID, change date, operator, and rollback plan.
8. Verify sufficient quotas/IPs; verify RAM role and health of ECS created from the launch template.

UIs, limits, and field names can change; confirm against your product version. Avoid editing Min/Max boundaries or running unrecorded scheduled tasks mid-test, as those can bypass cooldown.

### 10.4. Load test profile

~~~text
Phase A: 10 minutes baseline load, no scaling expected.
Phase B: 15 minutes gradual ramp near current serving capacity.
Phase C: 10 minutes oscillating around target to observe hysteresis.
Phase D: 15 minutes ramp down and hold low load to test scale-in.
Phase E: Sudden spike right after a scale-in activity.
Phase F: Return to baseline load, confirm count never drops below MinSize.
~~~

Collect at one-minute or appropriate granularity:

- Request rate, concurrency, error rate, p95/p99 latency.
- Per-instance CPU, memory, GC, queue backlog.
- Total ECS, Running ECS, warming ECS, healthy backends.
- Scaling activity ID, cause, status, completion duration.
- Timestamps of CloudMonitor events rejected by cooldown, if any.
- Bootstrap/readiness durations and post-scale-in availability.

### 10.5. Evaluating behavior via timeline

| Timestamp | ECS count | Load state | Items to cross-check |
| --- | ---: | --- | --- |
| 09:00 | 2 | Baseline | Are SLOs met at MinSize? |
| 09:10 | 2 | Rising | Have enough alarm periods passed? |
| 09:13 | 2 healthy, 2 warming | High | Are new backends receiving traffic yet? |
| 09:17 | 4 healthy | High | Have average metrics stabilized? |
| 09:35 | 4 | Dropping | Is scale-in triggering too early? |
| 09:50 | 3 or 4 | Sustained low | How did lifecycle drain and 5xx behave? |
| 10:00 | 3 or 4 | Rising again | Did post-scale-in cooldown block reaction? |

This table is an **example**, not a fixed schedule; substitute real timestamps from activity history.

### 10.6. Verifying graceful scale-in

Send several requests or controlled-duration jobs, trigger capacity reduction in an isolated environment, and verify:

- LB stops routing new requests to the departing instance per configured mechanics.
- In-flight requests complete or retry with proper semantics.
- Lifecycle hook does not hang, respects timeout, and completes cleanly.
- HTTP 502/503 does not spike.
- Remaining ECS stay healthy and absorb the load.
- No uncheckpointed sessions/jobs/transactions are lost.

## 11. Measuring flapping instead of guessing

### 11.1. Operational metrics

| Metric | Why it is useful |
| --- | --- |
| Scaling activities per hour | Detects excessive churn |
| Direction reversals in window T | Detects repeated add-then-remove cycles |
| Average instance lifetime | Reveals whether machines live too briefly to be useful |
| Time-to-ready p95 | Checks alignment with warm-up parameter |
| Active/desired/healthy instance count | Reveals gap between requested and effective capacity |
| Event-triggered requests rejected | Shows whether cooldown is masking a new spike |
| Scale-in drain duration | Verifies safe instance removal |
| HTTP p95/p99, 5xx | Verifies whether users benefit from scaling |
| Queue lag, DB latency | Identifies downstream bottlenecks |
| Instance-hours / successful request | Reveals rising cost without higher serving value |

Example activity log:

~~~text
09:10 +2 ECS
09:16 -2 ECS
09:23 +2 ECS
09:30 -2 ECS

=> 3 consecutive direction reversals in 20 minutes.
~~~

This is an investigation signal, **not proof by itself that the policy is wrong** if actual workload genuinely swung. Correlate demand, errors, capacity, and warm-up alongside activities.

### 11.2. Practical alerts

- CloudMonitor lacks sufficient metrics or ECS warm-up runs too long.
- Group metric diverges sharply from individual ECS metrics.
- Healthy backend count stays below Running ECS count for extended periods.
- Scaling activities fail due to quotas, vSwitch IP exhaustion, or instance stockouts.
- Repeated scale-ins spike 5xx/p99.
- Multiple event-triggered requests blocked during an active real spike.
- Cloud costs exceed budget because capacity grows without scaling back down.

All alert thresholds must reflect **real baselines and SLOs**, never copied blindly from lessons into production.

## 12. Diagnosing and fixing root causes

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Scale-in right after scale-out | Tight thresholds, short evaluation window | Add hysteresis, slow down scale-in, review triggers |
| Average CPU drops immediately when new VM hits Running | New instance isn't serving load yet but counts in metrics | Enable warm-up for step/target tracking; inspect launch/readiness |
| ECS count keeps climbing while QPS stays flat | DB/OSS/external API saturated; bottleneck isn't ECS | Trace, tune DB pools, retries, circuit breakers |
| Slow scale-out on new spike | Cooldown blocks alarms or too few samples | Inspect activity history, test shorter control windows |
| Scale-out activity fails | Out of quota/ECS stock, no free IPs, broken image/user data | Check vSwitches, templates, quotas, and events |
| 502/503 spikes right after scale-in | Requests not drained, LB/backend removed abruptly | Lifecycle hooks, graceful shutdown, deregistration |
| Target tracking holds wrong target | Metric does not scale with capacity or missing data | Pick proper metric, verify warm-up/evaluation |
| Low CPU yet high latency | DB locks, GC, downstream timeouts | Profile and trace; do not scale in rashly |
| Scheduled task undone by CloudMonitor | Two controllers pushing capacity in opposite directions | Establish single policy owner, schedules, and floors |
| New machines hit OSS AccessDenied | Launch template missing RAM role/permissions | Fix IAM/role; never grant admin broadly |
| One zone always gets drained empty | Unbalanced removal policy/zone priority | Review zone distribution policy |
| Costs rise while p95 stays bad | Adding ECS doesn't relieve bottleneck | Optimize app/DB, cache/CDN, capacity sizing |

**Investigation sequence:** isolate flapping window -> read scaling activity/event history -> check manual/scheduled/API actions -> compare Running, Warming, Healthy, and desired -> inspect CPU/QPS/p99/DB/queues -> change one variable -> re-run same load profile -> record evidence and roll back if worse.

### 12.1. Counterproductive "fixes"

**Setting a massive cooldown.** May cut activity count but prolongs under-capacity during sudden bursts.

**Setting warm-up to 0.** Unready machines can skew metrics/capacity per policy.

**Raising MaxSize indefinitely.** If RDS is the bottleneck, this just leaves more ECS waiting and inflates bills.

**Disabling health checks.** The load balancer can route requests to unready backends.

**Deleting instances directly instead of group scale-in.** Bypasses lifecycle hooks and drops jobs.

**Creating multiple overlapping CPU rules.** Competing controllers make tracing difficult.

**Lowering MinSize to 0 for an always-on API without scale-from-zero design.** Leaves learners unserved during cold starts.

## 13. Availability, security, and cost

### 13.1. Designing MinSize for HA

MinSize must account for:

- Minimum machines to handle baseline load and survive instance failures.
- Multiple zones, load balancer balancing, and backend health.
- Ability to absorb bursts while new machines are still booting.
- Database connection requirements and downstream limits.
- Budgets for compute, disks, NAT/EIP, load balancers, metrics, and logs.

Keeping two ECS across two zones is a **starting point for HA exercises**, not a guarantee of full-system HA if RDS, DNS, LB, or the data layer still has a single point of failure.

### 13.2. Calculating instance-hours

Suppose **4 baseline ECS for 30 days** plus **4 extra ECS for 2 hours/day**:

~~~text
Baseline instance-hours = 4 × 24 × 30 = 2,880
Extra instance-hours = 4 × 2 × 30 = 240

Model total = 3,120 instance-hours
~~~

This is an **hour model**, not a final invoice, and excludes billing methods, disks, networking, RDS, LB, and logs. Repeated flapping can add costs without improving request success rates.

Cost savings must be judged against **SLOs, error rates, instance-hours, and useful workload served**, not merely lower ECS counts.

### 13.3. Securing every new ECS

Every Auto Scaling-created instance must have:

- VPC/vSwitch and Security Group allowing only legitimate LB -> Spring Boot flows.
- Least-privilege instance RAM role for OSS/secrets/cloud APIs.
- Maintained images and secret-free user data.
- Readiness/metrics/logs, private RDS connections, and proper TLS policies.
- No automatic public EIP/SSH exposure simply because instances are dynamically provisioned.

If a new backend fails OSS permissions, DB routing, or DNS, adding more instances only increases the failure rate. Include **business-readiness checks** in readiness probes and test launch templates thoroughly.

## 14. Deployment checklist and review questions

### 14.1. Pre-production Auto Scaling checklist

- [ ] Group has appropriate MinSize/MaxSize, vSwitches/zones, quotas, and budget.
- [ ] Launch template pins valid image, Security Group, RAM role, and disks.
- [ ] Measured time-to-running, readiness, LB healthy, and metric stabilization across multiple boots.
- [ ] Clearly distinguished group/simple-rule cooldown vs. step/target-tracking warm-up.
- [ ] Cooldown is not misunderstood as blocking manual/scheduled/API actions.
- [ ] Metrics correlate with per-instance load or use tailored logic.
- [ ] Scale-out is not triggered by a single noisy data point.
- [ ] Scale-in is slower, with evaluation windows, MinSize, and graceful drain.
- [ ] If using target tracking, verified warm-up and scale-out/scale-in evaluation counts.
- [ ] No conflicting controllers driving the same metric with opposing goals.
- [ ] Spring Boot Actuator readiness is secured and LB health checks function properly.
- [ ] Lifecycle hooks and completion timeouts tested with controlled requests/jobs.
- [ ] Tested rapid ramp-up, slow ramp-down, oscillation around target, and post-scale-in traffic return.
- [ ] Tested single-ECS/zone failure within approved scope; healthy backends still meet SLO.
- [ ] Dashboards track activity history, warming/healthy counts, p95/p99, and costs.
- [ ] Runbooks exist to tune policies and roll back when scaling causes errors.

### 14.2. Self-assessment questions

1. How do Cooldown and Instance Warmup Time differ in scope and goal?
2. In Alibaba Cloud, which scaling request source does cooldown block? Are manual and scheduled actions blocked the same way?
3. When does the cooldown timer start after a count-changing scaling activity?
4. Why is ECS Running insufficient to start receiving HTTP traffic?
5. Why can an overly long warm-up distort capacity calculations just like an overly short warm-up?
6. How do simple scaling and target tracking differ?
7. What risk does hysteresis (e.g., CPU scale-out 70%, scale-in 30%) mitigate?
8. Why are multiple consecutive low-load periods needed before scaling in?
9. How do lifecycle hooks protect requests/jobs, and why are direct stop/delete calls not equivalent?
10. If CPU is 40% while API p99 spikes sharply, should you scale in?
11. Peak 600 RPS, each ECS handles 120 RPS using 70% tested capacity: how many ECS are needed?
12. Why might scheduling extra ECS before class hours still be necessary despite Auto Scaling being enabled?
13. How do you detect flapping from activity history?
14. What risk does a long cooldown after scale-in introduce if a spike happens immediately afterward?
15. Why is measuring ECS cost without measuring successful requests incomplete?

**Suggested answers:** (1) Cooldown throttles alarm-triggered activities; warm-up excludes unstable new instance data/capacity in supported rules. (2) CloudMonitor event-triggered requests are blocked per cooldown rules; manual/scheduled are not blocked that way. (3) After the last instance is successfully added/removed in a count-changing activity. (4) JVM, app dependencies, and LB health may not be ready yet. (5) Too short uses noisy metrics; too long excludes useful machines from calculations. (6) Simple adjusts by fixed steps; target tracking steers toward a metric target. (7) Prevents reversing direction on minor noise. (8) Avoids cutting capacity during brief traffic dips. (9) Hooks grant drain time; direct ops can bypass the workflow. (10) No; investigate downstream bottlenecks and request latency. (11) 8 ECS. (12) Provisioning and bootstrap take time before capacity becomes usable. (13) Count direction reversals, ECS lifetimes, and correlate with demand. (14) Event-triggered scale-out may be delayed. (15) Cost efficiency must be evaluated alongside throughput, SLOs, and error rates.

## 15. Alibaba Cloud documentation references

Technical docs and product UIs may evolve; verify exact scaling group types, regions, and versions before deployment:

- [Auto Scaling: Cooldown period](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/cooldown-period) — cooldown, CloudMonitor scope, group/rule precedence, start timing, and manual/scheduled exceptions.
- [Auto Scaling: Target tracking scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/target-tracking-scaling-rules) — warm-up, metrics, evaluation counts, and oscillation handling.
- [Auto Scaling: Configure scaling rules](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-rules) — simple, step, target tracking, and predictive.
- [Auto Scaling: Scaling rules overview](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-2) — rule types and limits.
- [Auto Scaling: Scale-in guide](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/scale-in-guide) — MinSize, monitoring, instance removal policies, and lifecycle hooks.
- [Auto Scaling: Scaling activities](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview) — ECS scaling activity workflows.
- [CreateScalingRule API](https://www.alibabacloud.com/help/en/auto-scaling/developer-reference/api-ess-2014-08-28-createscalingrule) — distinguishing Cooldown vs. EstimatedInstanceWarmup, evaluation counts.
- [Custom target tracking based on multiple metrics](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/custom-target-tracking-scaling-rule) — designing queue-per-worker metrics and capacity allocation.

**Cooldown, warm-up, and handling instance count oscillation** form a feedback control problem with latency—not just picking a number of seconds in a console. A sound design proves newly added ECS actually serve traffic, scale-in drops zero requests, p95/p99 and error rates meet targets, and costs scale proportionally with workload value on Alibaba Cloud.
