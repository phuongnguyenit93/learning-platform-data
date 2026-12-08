# Spot Instances and Handling Compute Interruptions on Alibaba Cloud

In the **CLOUD_PROVIDERS_ALIBABA** module, learners explore how to build and operate applications on Alibaba Cloud: accounts, RAM, VPC, ECS, OSS, databases, containers, serverless, event integration, monitoring, and cost management. This lesson in the **Compute Scaling and Selection** chapter addresses low-cost compute options that come with one critical trade-off: **Spot virtual machines can be reclaimed right in the middle of processing work**.

**ECS Spot Instances** utilize spare ECS compute capacity. Spot compute pricing fluctuates with supply and demand and can be substantially cheaper than Pay-as-you-go. In exchange, Spot fits only when systems can **recover, replace, retry, and avoid losing state**. Alibaba Cloud emits an interruption event typically around **5 minutes** ahead; afterward, the instance is either **released** or **stopped in economical mode**, depending on the mode chosen at creation.

This lesson follows a running scenario: a learning platform must transcode lecture videos, generate thumbnails, and process student data. A queue holds jobs; Spot ECS workers pick up jobs, read inputs from OSS, save checkpoints, write outputs to OSS, and update the database. When a worker is reclaimed mid-job, the system must hand off work to another worker **without losing videos, charging twice, or sending duplicate notifications**.

> **Core rule:** Spot is **ephemeral compute**, never the sole home of important data. Durable state belongs in OSS, databases, or durable queues; applications must be able to resume from checkpoints.

## 1. Learning objectives

After this lesson, you can:

- Compare **Subscription**, **Pay-as-you-go**, and **Spot Instances**, including pricing, reclamation risk, runtime control, and suitable workloads.
- Explain **market price**, **bid price**, **Automatic Bid**, **Set Maximum Price**, **1 Hour** protection period, and **None**.
- Distinguish **Release** from **Stop in Economical Mode**; describe impacts on instances, system/data disks, static public IPs, EIPs, snapshots, and bills.
- Detect impending reclamation notices using **Instance Metadata Service (IMDS)**, **DescribeInstances / OperationLocks**, and **CloudMonitor system events**.
- Design **graceful shutdown**, checkpoints, retries, queue leases, idempotency, and artifact handling within a short warning window.
- Build **Auto Scaling** with an On-Demand baseline, diversified Spot pools/Zones/instance types, and fallback logic.
- Estimate **cost per completed job**, factoring in reworked compute, storage, networking, monitoring, and supplemental Pay-as-you-go usage.
- Practice simulating an interruption in a controlled manner and verify job continuation on a replacement instance.

## 2. Spot compared with other ECS purchase options

| Criterion | Subscription | Pay-as-you-go | Spot Instance |
| --- | --- | --- | --- |
| Billing | Upfront by term | Postpaid by usage | Postpaid at fluctuating Spot price |
| Compute unit price | Suited for steady long-term load | Standard flexible pricing | Can save **up to 90%** compared to equivalent Pay-as-you-go |
| Reclamation risk under Spot rules | No | No | Yes, after protection period if price/inventory conditions fail |
| Bid ceiling | N/A | N/A | **Automatic Bid** or **Set Maximum Price** |
| Continuity | Per designed lifecycle and availability | Per designed lifecycle and availability | No guarantee of retaining compute for the full job |
| Typical workloads | 24/7 APIs, baseline infra, steady load | Core services, variable load, high flexibility | Batch, CI, rendering, transcoding, stateless workers |
| Risk mitigation | HA, backups, monitoring | HA, backups, monitoring | **Checkpoints, idempotency, automated replacement, and fallback** |

While running, a Spot instance delivers the full performance of its **chosen instance type**; the discount does not mean identical CPU/memory configs run slower on purpose. The main challenge is not machine speed—it is **the risk of reclamation**.

### 2.1. Market price and bid price

- **Market price** is the supply-and-demand Spot rate for a specific instance type and Zone, fluctuating over time.
- **Bid price / Maximum Price** is the highest rate a buyer agrees to pay, **not** a fixed flat charge.
- If you cap at **0.10 USD/hour** while hypothetical market price is **0.07 USD/hour**, compute is billed at **0.07**, not automatically 0.10.
- If market price rises above your cap after the protection window, the instance can be reclaimed; **insufficient inventory** can also trigger reclamation even when price stays below your cap.
- **Automatic Bid** accepts the current market Spot price; it avoids reclamation **due to low bid caps**, but **cannot prevent reclamation caused by ECS inventory shortages**.

Example prices are **hypothetical for learning billing mechanics**, not real Region/Zone quotes. Check **Spot Advisor** and the ECS purchase console for live prices, history, release rates, and current supply.

### 2.2. Protection period: 1 Hour vs. None

Per current ECS Spot creation options:

| Instance Usage Duration | Behavior | Notes |
| --- | --- | --- |
| **1 Hour** | Provides a **1-hour protection window at creation**, free from Spot reclamation during this window | After 1 hour, the instance **can keep running**; it does not auto-release at minute 60 |
| **None** | No protection window; can be reclaimed whenever price/inventory changes | Usually cheaper than 1 Hour, with no runtime guarantee |

The protection window **is not an SLA for the entire job**. For an 8-hour job, checkpoints are still mandatory even with 1 Hour selected. For 3–5 minute jobs, None may be ideal if jobs can retry and wait tolerance permits.

### 2.3. How Spot billing works

Spot compute is metered **by the second** at each interval's market price and billed per cycle. Spot instance type fees exclude extras such as disks, snapshots, image/license fees, or public bandwidth by default.

\[
C_{\text{compute}}
= \sum_{i=1}^{n} \text{marketPrice}_i \times \frac{\text{seconds}_i}{3600}
\]

This is a **modeling formula** when rates are expressed per hour. Total system cost also covers OSS storage/requests, NAT/EIP, snapshots, logs, databases, queues, retries, and supplemental On-Demand workers. Lower compute rates do not automatically guarantee a lower total bill.

## 3. Spot lifecycle and reclamation behavior

~~~mermaid
stateDiagram-v2
  [*] --> Requested: Purchase Spot
  Requested --> Running: Eligible price and inventory
  Requested --> Failed: Creation requirements unmet
  Failed --> [*]
  Running --> Protected: Selected 1 Hour
  Running --> Eligible: Selected None
  Protected --> Eligible: Protection period expires
  Eligible --> Eligible: Price/inventory still valid
  Eligible --> PendingReclaim: Price exceeds bid or stock shortage
  PendingReclaim --> Released: Release Mode
  PendingReclaim --> EconomicalStopped: Stop in Economical Mode
  EconomicalStopped --> Running: Restart succeeds if price/capacity available
  EconomicalStopped --> Migrate: Cannot Start, recover elsewhere
  Released --> [*]
~~~

### 3.1. Approximately 5-minute advance warning

Alibaba Cloud publishes the **system event** `Instance:PreemptibleInstanceInterruption` when a Spot instance is scheduled for reclamation, roughly **5 minutes** before reclaim action. A Spot instance pending release can be detected via:

- `OperationLocks.LockReason = Recycling` from the `DescribeInstances` API.
- Metadata path `instance/spot/termination-time` queried from inside the ECS.
- CloudMonitor event `Instance:PreemptibleInstanceInterruption`.

**Never assume 5 minutes guarantees 300 full seconds remaining once your app sees the notice.** Event channels have latency, polling can fail, and checkpointing can run slow. Designs must stay safe even if **no warning arrives at all** and the instance vanishes abruptly.

### 3.2. Release vs. Stop in Economical Mode

| Component | **Release** | **Stop in Economical Mode** |
| --- | --- | --- |
| Compute vCPU/RAM/GPU | Reclaimed | Reclaimed |
| Instance | Deleted on reclaim lifecycle | Transitions to Stopped (Economical Mode) |
| System disk/data disk | May be released with instance; can be retained if **Release With Instance** is disabled where supported | Retained, may continue incurring storage charges |
| Static public IP/bandwidth attached to ECS | Reclaimed | Reclaimed; IP may change after restart |
| Standalone EIPs, snapshots | Independent lifecycles and charges; verify associations | May be retained and continue billing |
| Ability to restart old machine | No, must launch a new ECS | Can attempt Start, **not guaranteed** due to price/inventory |
| Best suited for | Stateless workers with externalized state | Needing disk retention/restart attempts while accepting ongoing fees |

**The interruption mode is chosen at creation and cannot be changed afterward** per current ECS documentation. You cannot wait for a notice and then switch `Release` to `Stop`.

### 3.3. Retaining data via disks, snapshots, and custom images

ECS documentation highlights three protection approaches:

1. **Never keep unique critical state solely on Spot.** Store recoverable work in OSS, databases, and durable queues.
2. **Retain disks:** adjust **Release With Instance** or `DeleteWithInstance=false` on eligible disks. Post-reclaim, retained disks stay billed; a retained system disk can only be attached as a **data disk** on another ECS per supported procedures.
3. **Snapshots/custom images:** create snapshots and custom images before restoration is needed. Images are Region-scoped; replicate cross-Region where supported. Snapshots alone do not guarantee transaction-level database consistency.

In Stop mode, disks survive, yet the ECS may fail to restart if inventory is gone. **Fallback plans must support running work on a different instance**, not just clicking Start.

## 4. Choosing Spot-friendly workloads

| Workload | Recommendation | Explanation and conditions |
| --- | --- | --- |
| Image resizing, video transcoding, rendering | **Highly suitable** | Splittable jobs, OSS input/output, safe retries |
| Authorized ETL, analytics, crawlers | **Suitable** | Checkpoint by partition/batch; bounded retries |
| CI/CD builds, test suites | **Suitable** | Reproducible builds, artifacts published to durable storage |
| ML fine-tuning/training | **Conditional** | Save model/optimizer checkpoints, resume by step, budget retries |
| Stateless web/API | **Conditional** | On-Demand baseline, ALB, multi-Zone, shared session store |
| Long-lived WebSockets | **Risky** | Needs reconnect, resume, and graceful draining |
| Self-managed RDS or primary DB | **Not recommended** | Compute/disk loss risk; needs stronger HA/backup guarantees |
| Single queue or metadata coordinator | **Not recommended** | Loss disrupts all workers |
| Data/security keys stored only on local disk | **Unsuitable** | Permanently lost if instance is released |
| Fixed-deadline jobs intolerant of interruption | **Only with fallback** | Must ensure alternative capacity completes on time |

### 4.1. "Spot-ready" checklist

An application should be:

- **Restartable:** able to restart from inputs/checkpoints without relying on the lost VM's RAM.
- **Idempotent:** re-running the same job never causes duplicate payments, emails, webhooks, or corrupt outputs.
- **Small units:** work divided into moderate chunks that commit incrementally.
- **External state:** OSS/RDS/SMQ or durable services act as source of truth, never `/tmp`.
- **Horizontally scalable:** workers can be added/removed without manual state migration.
- **Graceful termination:** on notice, stops claiming new work and finishes/checkpoints active work.
- **Observable:** tracks backlog, retries, release counts, checkpoint age, and cost per completed job.
- **Fallback-capable:** switches to On-Demand or wait policies per SLO if Spot runs out.

### 4.2. What can and cannot stay on local disk

| Data | Suitable for Spot local disk? | How to guarantee recovery |
| --- | --- | --- |
| Rebuildable caches/temp files | Yes | Safe to lose |
| Active transcoding video segment | Yes while running | Commit completed segments to OSS |
| Customer original files | No | Store in OSS before enqueuing job |
| Job state, leases, progress | Not as sole source of truth | Store in DB/queue |
| Final completed outputs | Not locally only | OSS + manifest/version + commit |
| Secrets, AccessKeys | Never store permanently | RAM role/STS/secret manager |
| Model weights/optimizer state | Temporary copy only | Periodically checkpoint to durable storage |

## 5. Reference architecture: replaceable Spot workers

~~~mermaid
flowchart TB
  CLIENT["Users"] --> API["API/ALB — On-Demand baseline"]
  API --> JOBDB["RDS: Job state, lease, attempt"]
  API --> QUEUE["SMQ: Pending jobs"]
  QUEUE --> SG["Spot worker group — ECS/ACK"]
  SG --> OSS["OSS: input + checkpoint + artifacts"]
  SG --> JOBDB
  ESS["Auto Scaling: multiple types + Zones"] --> SG
  ESS --> OD["On-Demand fallback worker"]
  QUEUE --> OD
  OD --> OSS
  OD --> JOBDB
  NOTICE["IMDS + CloudMonitor Spot notice"] --> DRAIN["Graceful handler"]
  DRAIN --> SG
  MON["CloudMonitor / SLS / alarms"] -.-> QUEUE
  MON -.-> ESS
  MON -.-> NOTICE
~~~

Independent component roles:

- **API** accepts requests and returns `jobId` without blocking on a specific Spot worker.
- **Queue** durably holds jobs with lease/visibility timeouts so un-ACKed jobs are reassigned.
- **Spot worker** reads inputs from OSS, processes step-by-step, writes periodic checkpoints, and updates metadata.
- **Auto Scaling (ESS)** maintains target compute counts across multiple instance types/Zones with policy fallback.
- **On-Demand baseline** handles critical capacity when Spot inventory runs dry.
- **CloudMonitor/IMDS** warns of impending ECS loss; it does not replace lease-timeout detection when a worker dies silently.

### 5.1. Job lifecycle states

~~~mermaid
stateDiagram-v2
  [*] --> Pending: Job created
  Pending --> Leased: Worker acquires lease
  Leased --> Running: Processing begins
  Running --> Checkpointed: Save durable checkpoint
  Checkpointed --> Running: Continue
  Running --> Committing: Upload complete artifact
  Committing --> Completed: Idempotent status commit
  Completed --> [*]
  Running --> Retryable: Worker lost or interrupted
  Checkpointed --> Retryable: Worker lost
  Retryable --> Pending: Lease timeout / requeue
  Running --> Failed: Exceeded retry budget
  Failed --> DLQ: Needs investigation
~~~

Never treat "OSS upload + DB commit + queue ACK" as **one atomic transaction**. If an instance dies mid-sequence, the job may be redelivered. Use **at-least-once processing + idempotency keys/conditional commits**, rather than claiming exactly-once by default.

## 6. Detecting impending reclamation notices

### 6.1. Three primary data sources

| Source | Data to inspect | Scope | Limitations |
| --- | --- | --- | --- |
| **Instance Metadata (IMDS)** | `instance/spot/termination-time` | Inside the Spot ECS itself | 404 usually means no scheduled notice yet; timeout/401/403 are separate errors |
| **ECS DescribeInstances** | `OperationLocks.LockReason = Recycling` | External controller/SDK | Needs RAM permissions and rate control to avoid API quota limits |
| **CloudMonitor System Event** | `Instance:PreemptibleInstanceInterruption` | Centralized monitoring/alerts/consumers | Requires configured rules, delivery channels, and deduplication |
| **SMQ (formerly MNS)** | Interruption notices from event sources | Notification queue for handlers | Messages may redeliver; handlers must be idempotent |

### 6.2. Checking termination-time via IMDSv2 on Linux

Alibaba Cloud Instance Metadata Service listens on internal address `100.100.100.200`. With IMDSv2 token enforcement, this script fetches a short-lived token and checks reclamation time. **Run only inside authorized ECS instances**, never from personal hosts outside the VPC.

~~~bash
#!/usr/bin/env bash
# spot-notice-check.sh — check only, DO NOT stop/release ECS.
set -euo pipefail
META="http://100.100.100.200"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

# Token TTL example: 60 seconds.
if ! TOKEN="$(curl -fsS --connect-timeout 1 --max-time 3 \
  -X PUT "$META/latest/api/token" \
  -H 'X-aliyun-ecs-metadata-token-ttl-seconds: 60')"; then
  echo "ERROR: Failed to obtain IMDS token." >&2
  exit 2
fi

# Omit curl -f because HTTP 404 is an expected state to distinguish.
if ! CODE="$(curl -sS --connect-timeout 1 --max-time 3 \
  -o "$TMP" -w '%{http_code}' \
  -H "X-aliyun-ecs-metadata-token: $TOKEN" \
  "$META/latest/meta-data/instance/spot/termination-time")"; then
  echo "ERROR: IMDS query timeout/network failure." >&2
  exit 2
fi

case "$CODE" in
  200)
    echo "INTERRUPTION_PENDING: $(cat "$TMP")"
    exit 10
    ;;
  404)
    echo "NO_INTERRUPTION_NOTICE"
    exit 0
    ;;
  *)
    echo "ERROR: unexpected IMDS HTTP $CODE" >&2
    exit 2
    ;;
esac
~~~

Interpreting results:

- **HTTP 200:** returns a **UTC timestamp** like `2015-01-05T18:02:00Z` indicating projected reclamation time. Start the graceful handler **immediately**; do not sleep until the timestamp.
- **HTTP 404:** no reclaim notice scheduled at check time; **not a guarantee** of safety for hours ahead.
- **Timeout, 401, 403, 5xx:** token/IMDS/network query error—never treat as "no notice." Monitor and retry with backoff.
- **Exit code 10:** merely an **illustrative script convention** signaling pending reclamation; callers running under `set -e` must handle code 10 explicitly.

A production watcher can poll every 5–10 seconds for responsiveness while controlling overhead and errors. Pair with external **CloudMonitor** alerts so you do not rely solely on a local watcher that could crash alongside the instance.

### 6.3. Control-plane events

In **CloudMonitor**, create an event-triggered alert rule for `Instance:PreemptibleInstanceInterruption`, then:

1. Scope by Region/resource group or environment tags so lab and production never mix.
2. Route to operator channels or consumers such as **SMQ** per service capabilities.
3. Log `InstanceId`, `RegionId`, source timestamp, arrival timestamp, and deadline, then invoke the handler **logically once**.
4. The controller may double-check via `DescribeInstances` for `OperationLocks` containing `LockReason=Recycling`.
5. If an event never arrives, jobs must still **retry on lease expiration**; never treat notices as the sole mechanism saving data.

Never call `ReleaseInstance` as a way to "handle a notice." The goal is **saving state and handing off work**, not prematurely killing an ECS before checkpoints finish.

## 7. Graceful termination runbook with ~5 minutes

### 7.1. Order of operations

1. **Mark Draining** in coordinator; stop claiming new jobs; fail readiness if serving web traffic.
2. Log `jobId`, `instanceId`, and `terminationTime` centrally (no secrets).
3. If the current job is nearly done and remaining deadline permits, finish it; if long, checkpoint/commit completed segments.
4. Upload checkpoints/outputs to OSS or durable storage and **verify upload success**.
5. **ACK the queue only when the job finishes and commits durably**. Unfinished jobs return to the queue via lease expiration or clean release.
6. Flush metrics, close files and connections, and exit cleanly within the remaining deadline.
7. Coordinator/ESS launches a replacement worker; the new worker resumes from the valid checkpoint.

Never count on getting a full 300 seconds: delayed notices, network congestion, or stalled I/O can consume most of the window.

| Reference window after notice | Priority work | What to verify |
| --- | --- | --- |
| 0–15 seconds | Stop intake, mark Draining | Zero new jobs claimed |
| 15–150 seconds | Finish short unit or checkpoint | Checkpoint valid per schema and version |
| 150–240 seconds | Upload + commit progress + release lease | Another worker can resume |
| 240–300 seconds | Cleanup, telemetry, and buffer | Never depend on the final few seconds |

This is an **engineering budget set by the team**, not an Alibaba Cloud SLA guaranteeing exactly 300 seconds.

### 7.2. Worker pseudocode handling notices and retries

~~~python
# PSEUDOCODE: illustrates flow, not a standalone runnable program.
class SpotWorker:
    draining = False

    def on_interruption_notice(self, termination_time):
        if self.draining:
            return  # duplicate notice, do not run handler twice
        self.draining = True
        self.stop_claiming_jobs()
        self.mark_not_ready()

        job = self.current_job()
        if job:
            checkpoint = self.snapshot_progress(job)
            uri = self.upload_checkpoint_to_oss(checkpoint)
            self.record_checkpoint(job.id, uri)
            self.release_or_expire_lease(job.id)  # do not ACK unfinished job

        self.flush_logs()
        self.close_resources()
        self.exit_cleanly()

    def handle_job(self, job):
        if self.is_completed(job.id):
            self.ack(job)
            return
        result = self.process_from_checkpoint(job)
        uri = self.upload_result_to_oss(result)
        self.commit_result_once(job.id, uri)
        self.ack(job)  # ACK only after durable data commit
~~~

Production code must explicitly handle **upload failures, DB commit failures, lease expirations, SIGTERM signals, timeouts, and duplicate events**. If upload succeeds but DB commit fails, the next worker must reconcile artifacts by job/version. A function named `commit_result_once` is safe only if the backend provides **atomic conditional updates** or equivalent duplicate protection.

### 7.3. Notes for HTTP, WebSockets, ACK, and GPU

- **Stateless HTTP:** pull backend from ALB/NLB or flip readiness, wait for active requests per draining timeout, and bound app stop duration.
- **WebSockets/streaming:** clients must reconnect/resume from an offset since Spot can vanish mid-session; draining cannot keep WebSockets alive forever.
- **ACK/Kubernetes:** combine node draining, `preStop`, `terminationGracePeriodSeconds`, readiness probes, and controllers. **PodDisruptionBudget does not prevent forced Spot node loss**, so apps must remain fault-tolerant.
- **GPU training:** checkpoint model weights, optimizer state, scheduler state, and data cursor so compatible instances can resume.

## 8. Designing durable checkpoints and queues

### 8.1. What should a checkpoint contain?

| Field | Example | Purpose |
| --- | --- | --- |
| Job ID | `job-2026-0042` | Job identifier and idempotency key |
| Attempt/generation | `7` | Prevents stale workers from overwriting newer ones |
| Input version | OSS key + version/hash | Prevents resuming against modified inputs |
| Progress | Segment `128/300` | Resumes right after completed work |
| Checkpoint URI | `checkpoints/job-.../step-128.json` | Reads durable state |
| Worker/lease | ID, lease expiration | Reduces double-processing |
| Schema version | `2` | Checks compatibility across code upgrades |
| Artifact manifest | Segment list and checksums | Avoids re-running committed segments |

~~~json
{
  "jobId": "job-2026-0042",
  "attempt": 7,
  "input": {
    "bucket": "training-input-example",
    "key": "videos/course-17/original.mp4",
    "version": "immutable-v1"
  },
  "progress": { "segment": 128, "total": 300 },
  "checkpoint": {
    "bucket": "training-output-example",
    "key": "checkpoints/job-2026-0042/attempt-7/step-128.json",
    "schemaVersion": 2
  },
  "status": "CHECKPOINTED"
}
~~~

Buckets and keys here are **sample data**, not live resources. Checkpoints must not contain AccessKeys/passwords. If checkpoints describe sensitive data, enforce RAM/KMS/encryption and retention policies.

### 8.2. Checkpoint frequency

Too infrequent checkpoints lose substantial work on reclamation; too frequent checkpoints waste I/O, storage, and bandwidth.

Suppose each checkpoint takes `t_c = 10 seconds` on an interval `T = 5 minutes`. If interruption timing distributes roughly uniformly across intervals, average lost work is around **T/2 = 2.5 minutes**. This is a **theoretical estimate**, not a guarantee, since interruptions can strike while writing a checkpoint.

For video, commit **per segment**. For ML, checkpoint by step/epoch and test optimizer recovery. Tune frequency to each pipeline's **RPO** and **RTO** rather than staring only at the 5-minute notice window.

### 8.3. Queues, idempotency, and race conditions

Common pitfall: a worker finishes uploading output to OSS but is reclaimed **right before ACKing the queue**. The queue redelivers the job; if the next worker uploads another copy or fires the same webhook, duplicates occur.

Required safeguards:

1. Stable **idempotency key** per job, storing state with compare-and-set/versioning.
2. **Object keys scoped by job and attempt** or content hash; publish a "completed" manifest only after verifying all artifacts.
3. ACK queue **after** durable commit; if un-ACKed, accept redelivery and handle idempotently.
4. Renewable leases/visibility timeouts for long jobs; monitor expired leases for silent worker crashes without notices.
5. **Fencing tokens/attempt generations** so stale workers cannot overwrite results once reassigned.
6. **Dead-letter queue (DLQ)** once retry budgets exhaust to prevent infinite loops.
7. **Outbox/dedupe** for webhooks/emails or external effects; never assume queues guarantee exactly-once.

### 8.4. Suitable state stores

| Data | Recommended store | What to avoid |
| --- | --- | --- |
| Original media, outputs, checkpoints | OSS with clear object keys and lifecycles | Storing solely on Spot local disk |
| Job metadata, leases, status | RDS/PolarDB/Tair per durability needs | JSON sitting on one ECS |
| Queues and DLQs | SMQ or appropriate MQ | DIY queues in Spot RAM |
| Shared POSIX files | NAS where suitable | Mounting one read-write ext4 cloud disk onto multiple VMs without a cluster FS |
| Secrets/credentials | RAM roles/STS/KMS | Root AccessKeys in images or shell history |
| Logs & audit | SLS, CloudMonitor, ActionTrail | Keeping logs solely on releasable VMs |

## 9. Mixed Auto Scaling: Spot and Pay-as-you-go

### 9.1. Steady baseline and elastic capacity

Alibaba Cloud **Auto Scaling (ESS)** creates, replaces, and shrinks ECS inside a **scaling group** per configuration and policy. A widely used strategy is **mixed capacity**:

- **Pay-as-you-go baseline:** minimum instance floor so processing never halts completely when Spot runs dry.
- **Spot surplus:** additional Spot ECS to boost throughput and reduce average compute cost.
- **Multiple pools:** diverse qualified instance types and multiple vSwitches/Zones to avoid single-source dependency.
- **Fallback:** supplement with Pay-as-you-go when Spot cannot be bought or is being reclaimed.
- **Replacement:** once Spot recovers, temporary On-Demand instances can swap back to Spot per policy and job-handling design.

~~~mermaid
flowchart TD
  W["Queue backlog rises"] --> ESS["Auto Scaling scale-out"]
  ESS --> BASE{"On-Demand baseline met?"}
  BASE -->|"No"| ON["Launch Pay-as-you-go"]
  BASE -->|"Yes"| SPOT{"Spot pool has stock?"}
  SPOT -->|"Yes"| SC["Launch Spot: multi-types/Zones"]
  SPOT -->|"No, fallback enabled"| OD["Supplement Pay-as-you-go"]
  SPOT -->|"No, fallback disabled"| WAIT["Under-capacity: backlog waits"]
  SC --> HEALTH["Bootstrap + readiness + claim jobs"]
  OD --> HEALTH
  ON --> HEALTH
  HEALTH --> NOTE{"Spot notice?"}
  NOTE -->|"Yes"| DRAIN["Draining + checkpoint"]
  DRAIN --> ESS
~~~

**ESS maintains capacity per inventory and configuration; it does not preserve active job progress.** Replacement VMs still must pull images, start services, assume RAM permissions, attach networking, and pass readiness.

### 9.2. Scaling policies to understand

| ESS policy | Role | Notes |
| --- | --- | --- |
| **Priority** | Prioritizes vSwitches in listed order, falling back across Zones if eligible | Does not optimize directly for price or release rate |
| **Distribution Balancing** | Spreads instances across Zones | Reduces single-Zone blast radius, does not eliminate reclaim risk |
| **Cost Optimization** | Prioritizes lowest-vCPU-price types, optionally favoring Spot | Check balance, startup times, and fallback rules |
| **Custom Combination Policy** | Controls On-Demand baseline, Spot ratio, instance types, and Zones | Fits apps with clear SLAs and cost ceilings |

Notable ESS configuration fields per docs:

| Option | Function | Risk if misunderstood |
| --- | --- | --- |
| `OnDemandBaseCapacity` | Minimum Pay-as-you-go ECS count | Setting 0 risks losing 100% of capacity |
| `OnDemandPercentageAboveBaseCapacity` | On-Demand share of capacity above baseline | Not the On-Demand share of the **entire** group |
| `SpotInstancePools` | Number of lowest-priced Spot type pools among candidates | Picking only one type raises stockout risk |
| `SpotInstanceRemedy` | Permits launching replacements for Spot instances pending reclaim | New launches still depend on stock and bootstrap time |
| `CompensateWithOnDemand` | Fills Spot shortages with Pay-as-you-go | Can raise bills; set budget alerts |
| `CapacityOptions.SpotAutoReplaceOnDemand` | Considers replacing fallback On-Demand with Spot when recovered | Must drain jobs before swapping workers |

These are **reference configuration/API field names**. Do not paste this table verbatim into an API request because formats and support vary by API version, group type, and policy. In the console, corresponding labels may appear as **Enable Supplemental Spot Instances**, **Use Pay-as-you-go Instances to Supplement Spot Capacity**, and **Replace Pay-as-you-go Instance with Spot Instance**.

### 9.3. Spot Advisor and capacity diversification

**Spot Advisor** displays **real-time prices, historical prices, historical discounts/release rates, and recommended instance type combinations**. Pool selection workflow:

1. Define minimum requirements: vCPU, RAM, CPU architecture, GPU, network, image, and app compatibility.
2. Filter **multiple qualified ECS instance types**, never just the cheapest single option.
3. Compare release rates and per-Zone pricing; avoid single high-reclaim types and single Zones.
4. Pick multiple vSwitches while accounting for network connectivity, latency to OSS/RDS, and data residency.
5. Configure Pay-as-you-go fallback and max instance caps; measure launch success rates rather than assuming endless provider supply.
6. Re-evaluate when app specs, quotas, or market volatility shift.

**Diversification reduces risk rather than eliminating it.** Correlated Spot reclaims can still occur during broad shortages. Non-interruptible services require baselines and recovery paths outside Spot.

## 10. Hands-on lab: creating Spot instances and testing interruption handling

### 10.1. Safe lab scope

Prepare inside an authorized account/Region:

- A VPC/vSwitch and security group opening only required ports—no unnecessary public SSH/RDP.
- A **lab OSS bucket** for inputs, checkpoints, and outputs; zero real customer data.
- A test queue (SMQ/MNS or durable mock queue in an isolated environment) plus job metadata store.
- A **Spot ECS** with a least-privilege IAM/RAM role, file-processing tools in the image, and a checkpoint-capable worker app.
- A **replacement mechanism**: another Pay-as-you-go worker or fallback scaling group.
- CloudMonitor event alert for `Instance:PreemptibleInstanceInterruption` wired to a verified channel.
- Budgets, `owner`/`environment` tags, cleanup plan, and billing checks.

**Never assume you can force Alibaba Cloud to emit a real Spot reclamation notice on your schedule.** Distinguish testing **real notices when they happen**, **simulated interruption events injected into your lab handler**, and **instance crash tests** via deliberate lab stop/release. Those three tests prove different things.

### 10.2. Step 1 — Create a Spot ECS

In **ECS Console -> Instances -> Create Instance -> Custom Launch**:

1. Select Region, VPC/vSwitch, and a stocked instance type informed by Spot Advisor.
2. Under **Billing Method**, choose **Spot Instance**.
3. Choose **Instance Usage Duration** as **1 Hour** or **None** per test goals. Do not mistake 1 Hour for a hard TTL.
4. Choose **Maximum Price: Use Automatic Bid** or **Set Maximum Price**.
5. Choose **Instance Interruption Mode = Release** for workers holding no critical local data, or **Stop in Economical Mode** if retaining disks while accepting restart risk.
6. Verify **Release Disks with Instance**, disk size/type, image, security group, RAM permissions, and extra charges.
7. Launch the ECS, confirm `Running`, and record `InstanceId`, `RegionId`, `ZoneId`, bid, and mode for later reconciliation.

If selecting Release with auto-released disks, anything stored solely on disk can vanish. Test OSS uploads and recovery **before** launching long jobs.

### 10.3. Step 2 — Run a segmented job

Simulate a 300-segment video job; each completed segment uploads/checksums and writes a checkpoint. Pseudocode:

~~~text
jobId := "lab-video-001"
totalSegments := 300
start := lastDurableCheckpoint(jobId) + 1

for segment in start..totalSegments:
    if draining: break
    artifact := transcodeSegment(segment)
    uploadAndVerifyToOSS(jobId, segment, artifact)
    commitCheckpoint(jobId, segment, inputVersion, attemptGeneration)

if allSegmentsDurable(jobId):
    commitManifestOnce(jobId)
    markCompletedOnce(jobId)
    acknowledgeQueueMessage(jobId)
else:
    leaveJobRetryableOrReturnLease(jobId)
~~~

**Not directly executable code.** Production versions need lease/heartbeat loops, OSS error handling, DB transactions, and shutdown timeouts.

### 10.4. Step 3 — Enable events and verify metadata

In **CloudMonitor -> System Events -> Event-triggered Alert Rules**, create a rule for Spot interruption events; specify Region, recipients, delivery channels, and consumer permissions.

On the Spot ECS, run `spot-notice-check.sh` from Section 6. When **no** notice exists, `404` is a **valid passing result**. Record check timestamps, HTTP codes, and notification readiness. Never fabricate a fake alarm and claim Alibaba Cloud actually reclaimed Spot.

### 10.5. Step 4 — Inject a simulated event into the handler

In lab, **invoke the notice handler directly** with `interruption_pending=true`:

1. Let the worker reach segment 80.
2. Flip `draining`; verify the worker claims no new jobs.
3. Wait for upload/checkpoint completion; verify OSS holds the checkpoint/segment matching input version and attempt.
4. Stop the test worker once durable state is saved; launch a new worker.
5. Verify the new worker claims the job and **resumes from the last valid checkpoint**, avoiding re-processing all 80 committed segments.
6. Inject the same notice twice and confirm no duplicate cleanup/ACK or duplicated outputs occur.
7. Simulate a checkpoint upload failure and verify the job **is not marked Completed**, retries from the prior checkpoint, and raises an alert.
8. Log elapsed time, reworked segments, retry rate, and final status.

**Deliberately stopping or releasing the lab ECS** tests **crash/restart**, not a real Spot reclaim event, and does not verify the 5-minute notice pipeline. Before releasing, verify no needed lab disks/artifacts remain unbacked-up.

### 10.6. Step 5 — Test ESS fallback

Create a separate lab scaling group with:

- Pay-as-you-go baseline, e.g., `2` instances.
- Multiple Spot instance types and at least two Zones where possible.
- Budget-aligned minimum/desired/max capacity.
- `CompensateWithOnDemand` per SLO, plus supplemental Spot options as needed.
- Automated bootstrap checking image/config, RAM role, queue endpoint, and OSS permissions.

Increase backlog within lab limits and watch instance creation. When Spot is unavailable, observe **whether On-Demand fallback triggers** and track waiting jobs. Never attempt to induce stockouts through abusive behavior or wasteful capacity hoarding.

### 10.7. Step 6 — Clean up resources

Confirm all jobs completed or saved for replay; inspect OSS, queues, and databases before cleanup. Shrink/disable the scaling group, delete lab Spot instances, and check retained disks, snapshots, EIPs, log retention, OSS objects, and SMQ for lingering charges. **Never delete resources shared** with other environments.

## 11. Realistic cost estimation and break-even analysis

### 11.1. Hypothetical model: 3 On-Demand + 9 Spot

Suppose a system needs **12 workers** running **10 hours/day × 30 days**; **hypothetical** compute prices for the same instance type:

- Pay-as-you-go: **0.20 USD/hour**.
- Average Spot: **0.07 USD/hour**.
- Baseline **3 Pay-as-you-go**, plus **9 Spot**.

Using 100% Pay-as-you-go:

\[
C_{\text{all OD}} = 12 \times 10 \times 30 \times 0.20 = 720\ \text{USD}.
\]

Maintaining the mix continuously:

\[
C_{\text{mixed}} =
(3 \times 0.20 + 9 \times 0.07) \times 10 \times 30
= 369\ \text{USD}.
\]

**Hypothetical compute savings = 351 USD, or 48.75%.** These are not official rates or guaranteed forecasts. Spot prices fluctuate, and during Spot shortages the group may substitute Pay-as-you-go.

If 20% of total hours across the 9 Spot slots fall back to Pay-as-you-go, additional compute cost in the model is:

\[
9 \times 10 \times 30 \times 20\% \times (0.20-0.07)
= 70.20\ \text{USD}.
\]

Bringing total compute to **439.20 USD** before other charges. Jobs redone repeatedly can drive costs substantially higher.

### 11.2. Calculating cost per completed job

\[
C_{\text{effective}} =
C_{\text{compute}}
+ C_{\text{checkpoint}}
+ C_{\text{retry}}
+ C_{\text{fallback}}
+ C_{\text{storage/network}}
+ C_{\text{observability}}.
\]

Key metrics to watch:

- `Cost per completed job` or `USD per processed video-hour`.
- `Release count per 1,000 instance-hours` by Zone/instance type.
- `Checkpoint overhead`, seconds/MB per save.
- `Work redone after interruption`, retry rate, and DLQ counts.
- `Time to resume` after losing an old machine.
- `Spot fulfillment rate` and On-Demand fallback hours.
- `Backlog age` and SLO miss count.

Never compare Spot USD/hour alone. If an ultra-cheap instance type routinely loses 60 minutes of work, total cost per completed job can exceed a steadier Spot type or Pay-as-you-go.

### 11.3. Budget controls

- Set **max capacity** and budget alerts so Auto Scaling never scales unboundedly.
- Evaluate Spot price/stability in Spot Advisor rather than blindly picking the cheapest type.
- Audit **surviving cloud disks, snapshots, and EIPs** after Stop in Economical Mode or Release.
- Cap OSS checkpoint retention, SLS log retention, retry limits, and artifact versions.
- Track costs by **tags**: team, project, environment, pipeline, and owner.
- Schedule cleanup of lab VMs/disks right after exercises.

## 12. Monitoring, operations, and security

### 12.1. Recommended dashboard

| Group | Metric/event | Operational question |
| --- | --- | --- |
| Spot interruption | `Instance:PreemptibleInstanceInterruption`, `Recycling` | How many machines are about to be lost, and in which Zone? |
| Capacity | Desired/Running/Healthy ECS, spot/on-demand split | Is there enough compute to meet SLOs? |
| Queue | Pending jobs, oldest age, retries, DLQ | Are jobs stuck or looping in retries? |
| Checkpoint | Checkpoint age, upload failures, resume time | Can work recover after losing a machine? |
| Application | CPU/GPU, RAM, throughput, error rate | Bottlenecked in app code or short on workers? |
| Storage | OSS 4xx/5xx, latency, object checksums | Is durable persistence failing? |
| Cost | Spot market price, On-Demand fallback hours, disks/EIPs | Real savings or hidden costs? |
| Security | RAM/API changes, access anomalies, leaked credentials | Privilege escalation or leaked secrets? |

Test alerts **end-to-end**: event -> rule -> subscriber -> handler -> checkpoint -> worker replacement. Having a CloudMonitor rule without a running consumer leaves the system unprotected.

### 12.2. Least privilege and secret management

- Attach an **instance RAM role** to workers, scoped strictly to read needed input OSS prefixes and write allowed checkpoint/output prefixes.
- Never embed root or long-lived RAM user AccessKeys in images, user data, configs, or checkpoints.
- Give controllers only needed **ECS/CloudMonitor/ESS read** permissions; separate and audit permissions that edit scaling groups or create/delete instances.
- Protect queues and DBs with security groups, private endpoints, TLS encryption, credential rotation, and app-level RBAC.
- Enable KMS/encryption at rest per data sensitivity, remembering checkpoints may reference sensitive data.
- Record ActionTrail for cloud API edits, SLS/app logs for jobs, and CloudMonitor for events.

### 12.3. Troubleshooting matrix

| Symptom | Likely cause | Investigation steps |
| --- | --- | --- |
| Spot creation fails | No inventory, low bid, wrong Zone/type, quota | Add types/Zones, raise bid sensibly, fall back to On-Demand |
| Spot reclaimed despite Automatic Bid | Inventory exhausted | Automatic Bid only removes low-bid risk; it does not reserve stock |
| Selected 1 Hour yet still lost machine later | Protection window expired | Check creation timestamp and reclamation notice |
| Metadata returns HTTP 404 | No reclamation scheduled at query time | Keep polling; do not treat as uptime guarantee |
| Metadata returns 401/403/timeout | Token, IMDS policy, proxy, or network failure | Inspect token/endpoint; monitor query failures |
| `OperationLocks=Recycling` | Already pending reclaim | Trigger graceful handler, log deadline and job state |
| CloudMonitor event missing | Rule missing, wrong Region/filter, broken subscriber | Test alert pipeline; verify events and IAM |
| Stop in Economical Mode fails to restart | Out of inventory or high market price | Restore onto another ECS using disk/snapshot/image |
| Static public IP changed after Stop | Old IP was reclaimed | Never hardcode that IP; use LB/DNS/EIP per design |
| Job ran twice | Lease timeout/queue redelivery/uncompleted ACK | Idempotency keys, fencing, conditional commits |
| Output in OSS yet job still Pending | Worker died between upload and DB commit | Reconcile by object version/manifest; commit idempotently |
| Job retry loses hours of progress | Missing durable checkpoints | Checkpoint periodically to OSS; test resume |
| ESS fails to replenish fast enough | Spot out of stock, slow image/bootstrap, quota | Diversify pools, shrink bootstrap, add fallback and baseline |
| Still billed after Stop | Surviving disks/EIPs/snapshots/OSS | Inspect Billing and per-resource lifecycles |
| Multi-Zone still loses many Spot at once | Correlated supply reclamation | Diversify instance types; keep On-Demand baseline |
| Job slow despite many workers | DB/OSS/queue throttling or lock contention | Measure non-compute bottlenecks; scale the right tier |

**Investigation order:** identify `jobId`/`instanceId` -> check notice and timestamps -> verify checkpoint/OSS/lease -> inspect ESS state and stock -> review retries, error rates, and backlog -> reconcile costs/retention.

## 13. Scenario exercise and verification criteria

### Context

An online learning platform processes **20,000 videos/day**. Jobs take 2 to 90 minutes. Target: 95% of jobs finish within 4 hours, zero lost original uploads, and never fire the "completed" webhook twice. Currently 10 Spot ECS exist. Each worker stores progress only in `/tmp`; when multiple Spot instances are reclaimed simultaneously, jobs vanish without a trace.

### Tasks

1. Classify **API, database, queue, original videos, intermediate segments, output artifacts, and checkpoints** into On-Demand/managed services or Spot.
2. Design the **SMQ -> Spot worker -> OSS -> DB -> ACK** flow with idempotency and DLQ.
3. Choose **1 Hour** or **None**, explaining why both still require checkpoints for 90-minute jobs.
4. Compare **Release** vs. **Stop in Economical Mode** on data, restartability, and cost.
5. Present three notice mechanisms: IMDS `termination-time`, `DescribeInstances`/`Recycling`, and CloudMonitor events.
6. Design graceful shutdown within a 5-minute window; propose checkpoint intervals for long jobs.
7. Configure ESS logic with **3 On-Demand baseline + up to 9 Spot**, multiple instance types/Zones, and fallback.
8. Simulate worker loss right after OSS upload but before ACK. Prove retries do not emit duplicate webhooks.
9. Compute hypothetical compute costs for 100% Pay-as-you-go vs. a 3/9 mix; factor in retry/OSS/queue overhead.
10. Design a dashboard covering backlog age, checkpoint age, release rate, resume time, and cost per completed job.
11. Draft a worker RAM policy permitting only input reads and output/checkpoint writes without broad admin grants.
12. Record test evidence: final checkpoint, simulated event timestamp, old worker exit, new worker resume, and job Completed.

### Passing criteria

| Area | PASS evidence |
| --- | --- |
| Compute | Steady baseline independent of Spot availability alone |
| Lifecycle | Distinguishes bid, market price, 1 Hour, notice, Release/Stop |
| Events | IMDS 200/404/error handled properly; CloudMonitor event has consumer |
| State | OSS/DB/queue act as durable source of truth, not solely local disk |
| Recovery | Retry/resume works from checkpoint; commits are idempotent |
| Scaling | Multiple Spot pools/Zones and On-Demand fallback when needed |
| Finance | Costs computed per completed job, including overhead/retries |
| Security | Least-privilege RAM, no long-lived AccessKeys stored |
| Testing | Distinguishes simulated notice, crash tests, and real Spot reclaim |

### Self-check questions

1. Do Spot instances have slower CPU/RAM than Pay-as-you-go of the same instance type?
2. Does Automatic Bid guarantee an instance will never be reclaimed?
3. Is `1 Hour` a maximum runtime limit or a protection window?
4. Roughly how far in advance are Spot interruption notices typically issued?
5. Can Instance Interruption Mode be modified after creating a Spot instance?
6. What does HTTP 404 from IMDS termination-time mean?
7. Why should an 8-hour job not wait for a notice before creating checkpoints?
8. Why can ACKing the queue before committing output lose results?
9. Why is idempotency still required even when ACKing after commit?
10. Does Auto Scaling guarantee preserving the old worker's RAM state?
11. Why measure cost per completed job instead of Spot USD/hour alone?
12. What can Stop in Economical Mode continue billing for?

**Answer guidance:** (1) No, instance type performance is fundamentally equivalent; (2) no, inventory can still run out; (3) initial protection, not expiration; (4) roughly 5 minutes; (5) no; (6) no reclamation scheduled at check time; (7) risk losing hours of work if notice fails to arrive or checkpoint runs slow; (8) job marked done before output is durable; (9) crash between commit and ACK causes redelivery; (10) no; (11) retries/fallback/storage add cost; (12) retained disks, EIPs, snapshots, and remaining services.

## 14. Summary and official references

**Spot Instances reduce compute costs by tapping spare ECS capacity, trading off against reclamation risk.** Good design treats Spot workers as **replaceable**: detect notices, stop claiming new work, checkpoint to OSS, ACK after commit, retry idempotently, diversify Spot instance types/Zones via Auto Scaling, and maintain an On-Demand baseline when SLOs demand it. Measure success by **recovery time, backlog, and cost per completed job**, not hourly discount percentages alone.

### Official Alibaba Cloud docs for current version reference

- [ECS — What is a Spot Instance?](https://www.alibabacloud.com/help/en/ecs/user-guide/what-is-a-spot-instance)
- [ECS — Create a Spot Instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-spot-instance)
- [ECS — Spot Instance billing](https://www.alibabacloud.com/help/en/ecs/spot-instance)
- [ECS — Detect and handle Spot interruption](https://www.alibabacloud.com/help/en/ecs/user-guide/query-the-interruption-events-of-preemptible-instances)
- [ECS — Retain and restore Spot data](https://www.alibabacloud.com/help/en/ecs/user-guide/preemptible-instance-data-retention-and-data-recovery-after-interrupt-reclamation)
- [ECS — System events](https://www.alibabacloud.com/help/en/ecs/user-guide/summary)
- [ECS — Spot Advisor](https://www.alibabacloud.com/help/en/ecs/user-guide/spot-instance-advisor)
- [ECS — Process interruption notifications with SMQ](https://www.alibabacloud.com/help/en/ecs/user-guide/receive-and-process-spot-instance-interrupt-notifications)
- [Auto Scaling — Scaling policies, Spot and Pay-as-you-go](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy)
- [Auto Scaling — Spot training with checkpoint recovery](https://www.alibabacloud.com/help/en/auto-scaling/use-cases/use-spot-instances-to-save-on-large-model-tuning-costs)
- [ECS — Instance types and billing](https://www.alibabacloud.com/help/en/ecs/instance-types)
