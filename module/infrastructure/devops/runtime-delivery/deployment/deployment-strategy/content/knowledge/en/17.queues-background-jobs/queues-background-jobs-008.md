# Preventing Two Versions from Running the Same Cron Schedule or Exclusive Task Simultaneously

> **Chapter:** Queues and Background Jobs  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** preventing schedulers, crons, and workers from two application versions from concurrently scheduling or executing an exclusive task during deployments; coordinating scheduler ownership, Kubernetes CronJob/Lease, distributed locks, fencing tokens, idempotency, deduplication, draining, and schedule cutover on Kubernetes or cloud platforms.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish task scheduling from task execution.
2. Explain why Rolling Updates, Blue-Green, and autoscaling can cause two versions to run the same cron or singleton task.
3. Design an authoritative scheduler owner and safely transfer ownership between old and new versions.
4. Choose Kubernetes CronJob, Lease, or distributed locks aligned with the exclusivity scope.
5. Combine locks with fencing tokens to stop stale workers from writing after losing ownership.
6. Use idempotency keys, unique constraints, and deduplication to prevent duplicate schedule creation or runs.
7. Drain running jobs and handle missed schedules, retries, and resumption during rollouts.
8. Verify no two versions execute exclusive tasks concurrently and maintain a clear recovery runbook.

## 2. Why can deployments cause cron jobs to run twice?

Cron jobs are frequently packaged alongside API or worker code. During deployments, platforms keep old and new Pods running concurrently to preserve availability. If both versions start internal schedulers, each can fire the same schedule.

For example, a service runs two replicas, each firing an internal cron at 02:00:

- Pod A running v1 schedules the daily summary task.
- Pod B running v1 also schedules the daily summary task.
- During a Rolling Update, Pod C running v2 starts before Pods A/B stop.
- Pod C also initializes its scheduler and fires the same task.
- Three processes may now execute the same summary period simultaneously.

Even if a scheduler runs once per process, running multiple processes causes multiple triggers. In Blue-Green, Blue and Green coexist during verification; if both enable schedulers, both fire schedules. Under autoscaling, newly spun-up replicas can initialize schedulers too.

```text
                 Deployment / Rollout
                         |
             +-----------+-----------+
             |                       |
          Version v1              Version v2
          old Pods                new Pods
             |                       |
        Scheduler v1            Scheduler v2
             |                       |
             +------ 02:00 ----------+
                         |
                Same scheduled task
                         |
             +-----------+-----------+
             |                       |
          Worker v1               Worker v2
             |                       |
             +---- same business data+
                         |
                 Duplicate side effect
```

Consequences can include:

- Sending emails, SMS, or webhooks twice.
- Duplicate charges, refunds, or payouts.
- Duplicate reports, invoices, or reconciliation runs.
- Concurrent state mutations, deletions, or migrations.
- Two jobs reserving inventory, releasing holds, or closing periods simultaneously.
- Overwriting each other's outputs or leaving nondeterministic data states.

**Crucial distinction:** there are two separate forms of duplication:

1. **Duplicate scheduling:** two schedulers emit two records/messages for the same scheduled slot.
2. **Duplicate execution:** two workers execute the same job or side effect even when only one message was created.

Stopping duplicate schedulers alone is insufficient if queues redeliver messages. Using worker locks alone is insufficient if two schedulers generate distinct jobs with different IDs. Safe designs control both layers.

## 3. Distinguishing scheduler, worker, and singleton task

| Component | Responsibility | Deployment risk |
| --- | --- | --- |
| Scheduler | Computes due times and creates jobs/messages | Two versions emit the same schedule |
| Queue/broker | Stores and dispatches jobs | Messages can be redelivered |
| Worker | Pulls jobs and executes logic | Two consumers may process duplicates |
| Singleton task | Task requiring a single active owner at a time | Two processes concurrently mutate shared resources |
| Leader/election | Elects one scheduler/worker leader | Old leader may not stop immediately on lease loss |
| Lock/lease | Coordinates execution ownership | Lock expires or connectivity drops mid-run |

### 3.1. Scheduler ownership

Scheduler ownership defines which process or workload holds authority to emit schedules. At any point, only one owner may create jobs for a defined schedule scope.

Owners can be:

- A Kubernetes CronJob controller creating Jobs on schedule.
- A scheduler Deployment using leader election.
- A cloud scheduler invoking an endpoint or publishing messages.
- A workflow orchestration service.
- A process elected leader via Lease/lock.

### 3.2. Worker ownership

Worker ownership defines who holds authority to execute a specific job or group of resources. Many workers can run concurrently when jobs partition cleanly; however, singleton or exclusive tasks require claiming/locking.

### 3.3. Defining the exclusivity scope

Before creating locks, identify at what scope the task is exclusive:

- **Global:** once across the entire system, e.g., accounting period close.
- **Per tenant:** tenants can run in parallel, but a single tenant cannot run twice concurrently.
- **Per account/resource:** one account or order runs one task at a time.
- **Per partition/shard:** one owner per partition; different partitions run in parallel.
- **Per scheduled occurrence:** one logical run per scheduled slot, e.g., daily report for 2026-11-30.

Lock keys must match this scope. Using a single global lock across all tenants destroys throughput; using a lock too narrow allows two jobs to collide on shared data.

## 4. Architectural rule: single scheduler emitter, controlled workers

An operable pattern separates scheduling from APIs and workers:

```text
                 Single scheduler owner
                         |
                  schedule occurrence
                         |
                 Unique job record
                         |
                      Queue
                  /      |      \
              Worker A Worker B Worker C
                  \      |      /
             Claim job / resource lock
                         |
                  Execute idempotently
                         |
                 Persist result/status
```

Schedulers can run multiple replicas for high availability, provided leader election or atomic occurrence claiming ensures only one replica emits each occurrence. Workers can scale out for throughput while claiming jobs via state/leases and idempotency.

For simple jobs, a dedicated Kubernetes CronJob can act as scheduler. For complex workflows, a scheduler service or cloud scheduler enqueues messages. Regardless of tooling, maintain a single authoritative source of occurrences and execution state.

## 5. Kubernetes CronJob: understanding `concurrencyPolicy` limits

Kubernetes CronJob provides policies governing whether Jobs created by **the same CronJob resource** may overlap:

- `Allow`: permits concurrent Jobs created by that CronJob.
- `Forbid`: skips creating a new Job if a prior Job from that CronJob is still running.
- `Replace`: replaces the running Job with a new one per controller behavior.

For exclusive tasks, `Forbid` is typically preferred. However, it carries a critical limitation:

> `concurrencyPolicy: Forbid` coordinates only Jobs belonging to the same CronJob object. Two distinct CronJob resources—such as `report-v1` and `report-v2`—do not lock each other out.

Consequently, if Blue and Green environments each deploy their own CronJob, or old/new versions use different CronJob names, both can fire simultaneously even with `Forbid`.

### 5.1. CronJob example with `Forbid`

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-settlement
  namespace: finance
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 5
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 1800
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: settlement
              image: registry.example.com/settlement@sha256:REPLACE_WITH_DIGEST
              args: ["run", "--task=daily-settlement"]
```

Illustrative manifest. Configure timezones, deadlines, resource requests/limits, service accounts, secrets, network policies, and observability for production. `startingDeadlineSeconds` bounds how late the controller may start a missed Job; past that deadline, the run may be skipped.

### 5.2. Avoid creating two independent CronJobs during version transitions

Risky pattern:

```yaml
# Old CronJob
metadata:
  name: daily-settlement-v1
spec:
  concurrencyPolicy: Forbid
---
# New CronJob
metadata:
  name: daily-settlement-v2
spec:
  concurrencyPolicy: Forbid
```

These two objects keep separate schedules and concurrency policies. Both can spawn Jobs at 02:00. Sharing schedules and setting `Forbid` creates no mutual exclusion between them.

Safer approaches keep one stable CronJob resource and update its job template once active runs are handled; or temporarily run two CronJobs backed by a shared distributed lock/unique occurrence key to block duplicate runs. Never enable two independent schedulers without coordination.

### 5.3. Suspending during schedule handover

Suspend the old CronJob before enabling a new owner:

```bash
kubectl patch cronjob daily-settlement -n finance -p "{\"spec\":{\"suspend\":true}}"
kubectl get cronjob daily-settlement -n finance
kubectl get jobs -n finance
```

After confirming the old schedule stopped spawning new Jobs and handling active Jobs per policy, update the existing CronJob's image/config or transfer ownership to the new owner. Unsuspend only after verification.

Note: suspending does not cancel already-created Jobs. Active Jobs continue running and must be inspected and drained separately. Unsuspending may trigger missed runs from the pause window depending on deadlines and controller semantics. Never assume missed schedules automatically run exactly once.

## 6. Leader election with Kubernetes Lease

If a scheduler runs in a multi-replica Deployment, use a Kubernetes Lease to elect one leader. Only the leader schedules jobs; remaining replicas stay on standby.

A Lease is a coordination object recording holder identity, renewal timestamps, and transition metadata. Leader election libraries use the Lease API to:

1. Find an unheld or expired Lease.
2. Attempt acquisition via optimistic concurrency (`resourceVersion`).
3. Renew the lease periodically while leader.
4. Halt leader actions upon losing or failing to renew the lease.
5. Allow another replica to acquire ownership after expiry.

### 6.1. Lease creation example

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: daily-settlement-scheduler
  namespace: finance
spec:
  holderIdentity: ""
  leaseDurationSeconds: 30
```

Illustrative object; leader election libraries typically manage `acquireTime`, `renewTime`, `leaseTransitions`, and `holderIdentity`. Never roll a naive GET-then-UPDATE election without optimistic concurrency.

### 6.2. Least-privilege RBAC

The scheduler ServiceAccount needs permissions to read/create/update the Lease in its namespace. Never grant cluster-wide admin rights just to manage one Lease:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: scheduler-lease
  namespace: finance
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["daily-settlement-scheduler"]
    verbs: ["get", "update", "patch"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: scheduler-lease
  namespace: finance
subjects:
  - kind: ServiceAccount
    name: settlement-scheduler
    namespace: finance
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: scheduler-lease
```

Namespace, ServiceAccount, and resource names must match the cluster. If the Lease is pre-created, `create` permissions can be dropped. Verify RBAC using the Pod's actual identity before deployment.

### 6.3. Leases do not automatically stop stale processes

A process can experience long pauses, API server disconnects, or stop-the-world GC pauses. Its Lease expires and a new leader is elected, yet the old process resumes executing when it unfreezes.

Therefore, applications must:

- Stop creating schedules immediately upon losing leadership.
- Re-verify leadership before emitting each occurrence.
- Cancel or abort uncommitted work upon losing ownership where possible.
- Never assume leadership-loss callbacks fire on time.
- Enforce fencing tokens at critical data stores if stale leaders could cause harm.

Leases elect leaders; fencing protects resources from stale leaders.

## 7. Distributed locks and fencing tokens for exclusive tasks

For jobs requiring exclusivity across Pods, clusters, or regions, store locks in a shared atomic system: databases, coordination services, or lock services. Understand the failure modes of your chosen lock store.

### 7.1. Locks with TTL

A lock typically holds:

- Lock key defining exclusivity scope.
- Owner ID identifying the holding process.
- Expiry/lease time enabling recovery if the owner dies.
- Renewal mechanism while the job still runs.
- Release mechanism upon completion.
- Fencing token or epoch to reject stale owners.

Example lock key for a reconciliation run:

```text
lock_key = "daily-settlement:2026-11-30"
owner_id = "pod-uid-or-worker-instance"
```

If scoped per tenant:

```text
lock_key = "daily-settlement:" + tenant_id + ":" + business_date
```

Do not use reusable hostnames as owner identities without appending a unique process or run ID.

### 7.2. Why TTL alone is insufficient

Suppose worker A acquires a 30-second lock and pauses for 60 seconds. The lock expires, worker B acquires it and starts running, then A wakes up and resumes writing data. Both A and B execute concurrently even though the lock service lists only B as owner.

This is the stale owner problem. TTLs alone cannot force a frozen process to stop executing.

### 7.3. Fencing tokens

A fencing token is an epoch number monotonically incremented on every lock grant. Target storage accepts writes only from the current token or one higher than previously seen.

Example:

- Worker A receives token 41.
- A pauses and its lock expires.
- Worker B receives token 42.
- Database/resource records token 42.
- A wakes up and sends a write with token 41.
- Storage rejects the stale write because 41 < 42.

Tokens must be validated directly at the storage/side-effect boundary. Merely logging tokens or passing them without downstream verification provides no true fencing.

### 7.4. Database lease table example

Conceptual data model:

```sql
CREATE TABLE task_lease (
  lock_key       text PRIMARY KEY,
  owner_id       text NOT NULL,
  lease_until    timestamptz NOT NULL,
  fencing_token  bigint NOT NULL
);
```

Acquiring and renewing must run inside transactions or atomic conditional updates verifying expired leases or current ownership while incrementing `fencing_token` on new ownership. Exact syntax varies by database. Never use separate non-atomic SELECT then INSERT/UPDATE calls without locks/constraints, as two workers can both believe they acquired the lock.

Protected resources must store the highest accepted token and reject writes carrying lower tokens. If a database cannot enforce tokens on write paths, consider scoped transaction/advisory locks ensuring the holding session persists throughout execution.

### 7.5. PostgreSQL advisory locks

For short tasks where all workers connect to the same PostgreSQL primary, advisory locks can coordinate exclusivity:

```sql
-- Session-level lock: held on the same database connection.
SELECT pg_try_advisory_lock(742001);

-- Execute task only if result is true.
-- After completion:
SELECT pg_advisory_unlock(742001);
```

Advisory locks do not create job records and do not replace idempotency. Maintain the exact connection throughout lock ownership; closing the connection releases the lock. Choose collision-free keys consistent across versions. For long tasks, database failovers, or connection pools, understand topology behavior; never acquire a session-level advisory lock and return the connection to a pool before unlocking.

## 8. Idempotency and deduplication per scheduled occurrence

Locks prevent concurrent runs within a scope, yet do not prevent every form of repeated execution—for example, a scheduler publishing twice after missing an ACK, queues redelivering after visibility timeouts, or workers crashing post-side-effect pre-ACK.

Therefore, every occurrence needs a stable identifier.

### 8.1. Generating occurrence keys

Derive keys from schedule name, scheduled timestamp, and business scope:

```text
occurrence_key =
  schedule_name + ":" + scheduled_time_utc + ":" + scope_id
```

Example:

```text
daily-settlement:2026-11-30T19:00:00Z:tenant-42
```

Omit `scope_id` for global schedules. For per-tenant schedules, tenant ID is mandatory. Normalize timestamps to UTC or a defined business timezone; never build keys from actual worker start times, because retries start at different times.

### 8.2. Unique constraints on job records

Store job occurrences in a database with a unique key:

```sql
CREATE TABLE scheduled_run (
  occurrence_key text PRIMARY KEY,
  schedule_name text NOT NULL,
  scheduled_at timestamptz NOT NULL,
  scope_id text,
  status text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
```

Old and new schedulers may both attempt inserting an occurrence. The unique constraint guarantees only one row succeeds. The loser reads the existing record and creates no duplicate logical job. This blocks duplicate scheduling at the data tier.

### 8.3. Worker claiming and idempotent side effects

Workers claim jobs via conditional updates or leases. Thereafter, all side effects require idempotency keys or transactional outboxes:

- Persist job state and results in transactions.
- Attach occurrence keys to emitted events.
- Deduplicate consumers by event ID.
- Pass idempotency keys on payment/provider API calls where supported.
- Never ACK messages before processing state commits.
- When external side effects and DB cannot share a transaction, use outbox/inbox patterns and reconciliation.

Never assume queues provide end-to-end exactly-once guarantees. Real systems are typically at-least-once; idempotency and deduplication remain essential safeguards.

### 8.4. Locks and idempotency solve different problems

| Mechanism | What it prevents | What it does not solve alone |
| --- | --- | --- |
| Leader election | Multiple schedulers emitting simultaneously | Stale leaders and duplicate workers |
| CronJob `Forbid` | Overlapping Jobs within one CronJob | Two distinct CronJob resources |
| Distributed lock | Concurrent ownership at a point in time | Crash replays and stale processes lacking fencing |
| Fencing token | Stale owners writing after losing ownership | Duplicate occurrences without unique keys |
| Unique occurrence key | Two schedulers creating the same schedule slot | Distinct jobs colliding on the same resource |
| Idempotency/dedup | Replaying the same action without repeating side effects | Distinct conflicting tasks on shared resources |

Good designs layer complementary controls instead of expecting one lock to solve everything.

## 9. Scheduler cutover during new version deployments

Transitioning schedulers from v1 to v2 requires sequencing. The goal is zero windows where both emit schedules and zero silent gaps skipping schedules.

### 9.1. Recommended pattern: separate scheduler and versioned workers

Where feasible, isolate schedulers into dedicated workloads:

- Scheduler Deployment/CronJob manages schedules and emits occurrences.
- Worker Deployment processes queued tasks.
- API Deployments never start internal schedulers.
- Scheduler owner uses leader election/unique occurrences.
- Workers use locks/idempotency for exclusive tasks.

When deploying API v2, schedulers do not multiply with API Pods. When upgrading schedulers, ownership transfers through an explicit procedure.

### 9.2. Protected overlap handover

If old and new schedulers must run concurrently for validation, allow both only to evaluate schedules while funneling occurrence creation through shared unique constraints/idempotency keys. Never let both emit un-deduplicated messages.

Cutover steps:

1. Deploy v2 with scheduler disabled or in dry-run mode.
2. Compare v2 schedule calculations against v1 without firing real jobs.
3. Audit active v1 jobs and drain policies.
4. Pause v1 scheduler or revoke leadership.
5. Confirm v1 no longer holds emission authority.
6. Grant scheduler authority to v2.
7. Let v2 emit subsequent occurrences; unique keys prevent duplicates across retries/overlaps.
8. Observe at least one representative cycle.
9. Remove v1 scheduler and old permissions only after stability is confirmed.

If zero gaps are mandatory, use leader handoff or a shared occurrence store so v2 resumes from recorded watermarks. Define exact time boundaries and handling for schedules due during handover.

### 9.3. Handling in-flight jobs from the old version

Do not kill v1 Pods abruptly while running uninterruptible tasks. Before stopping:

- Stop pulling new jobs.
- Wait for active jobs within the drain timeout.
- If unable to finish, persist checkpoints and resumable state.
- Revoke leases after confirming workers stopped or fencing tokens invalidated stale authority.
- Ensure v2 is compatible with payloads/checkpoints created by v1.

If v1 and v2 use incompatible job schemas, keep v2 from reading old jobs until adapters/compatibility exist. Maintain v1 consumers for legacy messages during drain while v2 handles new messages.

## 10. Handling crons under Rolling Update, Blue-Green, and Canary

### 10.1. Rolling Update

During Rolling Updates, old and new Pods coexist. If every Pod starts a scheduler:

- Multiple schedulers can fire the same schedule.
- New Pods may start firing before old Pods terminate.
- Readiness does not equal scheduler ownership.
- `maxSurge`/`maxUnavailable` control Pod counts, not singleton scheduling.

Solutions:

- Separate schedulers from API/worker Deployments.
- Enforce leader election/Leases or shared locks.
- Allow only the leader to emit, rechecking authority per occurrence.
- Enforce unique occurrence keys to block duplicates.
- Drain workers on SIGTERM and reject new jobs upon losing leadership.

Never put singleton cron logic inside startup hooks of every API replica.

### 10.2. Blue-Green

Blue and Green coexist during verification and cutover. Never enable schedulers in both environments simultaneously without shared coordination.

Safe approach:

- Blue currently owns scheduling.
- Green deploys with scheduling disabled.
- Test Green via dry-run or isolated test schedules.
- At cutover, pause/drain Blue and transfer leadership/ownership to Green.
- Confirm Green emits the next occurrence and Blue lacks authority.
- Scale down or delete Blue only afterward.

If Blue and Green both run workers, workers still need shared job/resource locks and idempotency. Shifting HTTP traffic does not automatically shift queue ownership.

### 10.3. Canary

Canaries normally route a traffic percentage to new versions, but percentage splits do not apply cleanly to global schedulers. Running 5% of schedulers on v2 and 95% on v1 risks dual runs or split behavior.

Canary calculation logic via shadow/dry-run mode:

- v1 executes real side effects.
- v2 ingests equivalent inputs and computes expected results only.
- Compare outputs and metrics.
- Once verified, perform a clean one-time ownership transfer to v2.

For tenant-partitioned jobs, migrate a cohort of tenants to v2, giving each tenant one explicit owner and tenant-scoped lock/occurrence keys. Never let v1 and v2 process the same tenant simultaneously.

## 11. Queue workers: preventing two versions from processing the same job

Even with a single scheduler, v1 and v2 workers may subscribe to the same queue during Rolling Updates. This is fine if both are compatible and the queue dispatches each message to one consumer; however, messages can still redeliver if workers crash or miss ACKs.

### 11.1. Mixed-version contract compatibility

During rollouts, queues hold messages from both v1 and v2. Ensure:

- Payloads/schemas are versioned.
- New consumers parse legacy payloads across the support window.
- New producers avoid required fields old consumers reject.
- Retries/DLQs share contracts or pass through adapters.
- Semantics of existing event types never mutate without versioning.
- Legacy messages drain before retiring v1 consumers.

### 11.2. Graceful shutdown and drain

When a worker Pod receives SIGTERM:

1. Mark worker unavailable for new jobs.
2. Stop polling/consuming or pause partitions.
3. Finish active jobs within grace limits, or durably checkpoint state.
4. Commit offsets/ACK only after durable persistence.
5. Release locks/leases if still held.
6. Exit before `terminationGracePeriodSeconds` expires.

If jobs outlast shutdown windows, implement checkpoints/resumption or split jobs into smaller steps. Never ACK before committing side effects, and never set visibility timeouts shorter than execution durations without heartbeats/extensions.

### 11.3. Partition ownership and consumer groups

With partitioned brokers, consumer groups assign partitions among workers. Deploy rebalances can shift partitions from v1 to v2. Handle:

- Old consumers stopping intake and committing valid offsets.
- New workers resuming from committed offsets.
- Guarding in-flight work against duplicate side effects.
- Routing keyed jobs to consistent partitions when ordering matters.
- Fencing/epochs blocking stale consumers from committing post-revocation.

Consumer groups do not replace idempotency. Offset commits and database side effects are not atomic together unless appropriate transactional mechanisms apply.

## 12. Handling missed schedules, timezones, and DST

Pausing schedulers for cutover can skip one or more occurrences. Define policies per schedule:

- **Skip:** ignore overdue occurrences.
- **Catch up once:** run once to bring state current.
- **Catch up all:** execute every missed slot sequentially; suitable only when each period must run individually.
- **Coalesce:** merge multiple missed slots into one consolidated run.
- **Manual review:** await operator decision.

Never let scheduler v2 auto-catch-up missed slots if v1 already created Jobs for them. Check occurrence keys and existing run states before backfilling.

### 12.1. Timezones must be explicit

Local-time crons can encounter repeated or nonexistent hours across DST transitions. Define:

- Whether schedules run in UTC or a business timezone.
- During clock shifts, whether occurrences skip, run once, or run twice.
- Canonical IANA timezone names, e.g., `Asia/Ho_Chi_Minh`.
- Whether occurrence key timestamps represent UTC instants or business dates.
- Which timezone defines business dates for daily rollups.

Kubernetes CronJob supports a `timeZone` field on compatible cluster versions; verify cluster and controller support. Never rely on container or node default timezones, which can vary.

### 12.2. Catch-up storms

After prolonged pauses, many schedules become due simultaneously. Before resuming:

- Count missed occurrences.
- Apply skip/coalesce/catch-up policies.
- Cap concurrency and rate limits.
- Prioritize critical jobs.
- Verify database and downstream capacity.
- Rely on idempotency to avoid rerunning already-created occurrences.

## 13. Observability and proof of non-duplication

Collect metrics proving each occurrence has one scheduler owner and one effective execution.

### 13.1. Recommended metrics and logs

- `schedule_name` and `occurrence_key`.
- Scheduler version, holder identity, and leader epoch.
- `job_id`, queue message ID, and payload version.
- Worker version, Pod UID, and lease/fencing token.
- `scheduled_at`, `started_at`, `completed_at`.
- `attempt_count`, `retry_count`, and execution status.
- Lock acquisition/renewal/release outcomes.
- Duplicate suppressed count.
- Missed schedule and catch-up counts.
- Job duration, queue lag, and DLQ counts.

Never put PII or sensitive payloads into metric labels. Keep low-cardinality labels like schedule name/version/status on metrics; store granular occurrence keys in controlled logs/events.

### 13.2. Questions dashboards must answer

1. Who currently owns scheduling?
2. How many scheduler processes are active and on which versions?
3. How many job records exist for the latest occurrence?
4. Are any jobs sharing the same occurrence key running concurrently?
5. Are v1 workers still taking new jobs or merely draining old ones?
6. Have locks/Leases suffered renewal failures or takeovers?
7. Are messages redelivering, retrying, or entering DLQs?
8. Which schedules were missed during deployment?
9. Were any duplicate side effects or deduplication hits triggered?

### 13.3. Suggested alerts

- Two scheduler owners emitting for the same schedule scope.
- Abnormal spike in suppressed duplicate occurrences.
- Repeated Lease renewal failures or leadership flapping.
- Jobs exceeding runtime deadlines.
- Rising lock contention or leases expiring mid-run.
- Rising queue lag or DLQ counts.
- Expected job occurrences missing past deadline.
- Single schedule emitted multiple times in the same slot.
- Stale workers attempting writes after a new epoch was issued.

## 14. Runbook for safe scheduler handover during deployments

**Context:** settlement service v1 runs a 3-replica scheduler Deployment. v2 alters rollup logic and deploys via Rolling Update. The task must run strictly once per business date.

### Phase 1 — Prepare

1. Verify schedule name, timezone, and occurrence key format.
2. Confirm v1 and v2 share identical lock keys and occurrence stores.
3. Inspect running jobs, queue backlogs, and retries.
4. Deploy v2 with scheduling disabled or in standby mode.
5. Validate v2 schedule calculations against v1 via dry-run.
6. Verify v2 workers can read old job payloads.

### Phase 2 — Drain and transfer ownership

1. Instruct v1 to stop creating new occurrences.
2. Wait for or checkpoint active v1 jobs.
3. Revoke leadership or perform controlled Lease handover.
4. Confirm v1 no longer holds write authority.
5. Grant leadership to v2.
6. Verify the new epoch/fencing token.
7. Let v2 emit the next occurrence through the unique occurrence store.

### Phase 3 — Verify

1. Confirm only one job record exists for the business date.
2. Confirm only one worker exclusively claims the job.
3. Verify side effects use the occurrence key as their idempotency key.
4. Watch job completion and reconcile results.
5. Keep v1 in standby during the rollback window without emission rights.

### Phase 4 — Rollback if v2 fails

1. Stop scheduler v2 and revoke its leadership.
2. Drain or checkpoint running v2 jobs.
3. Confirm v2 holds no remaining write authority.
4. Restore leadership to v1 or a known-good version.
5. Inspect created occurrence states; never re-emit completed occurrences.
6. Reprocess failed jobs using the same occurrence key if semantics allow.
7. Reconcile side effects before enabling the next scheduled slot.

Never blindly scale v2 to 0 and scale v1 up without inspecting locks/leases and active jobs. Pods killed between side effects and ACK can trigger job redelivery.

## 15. Practice exercise: rolling out an exclusive cron across Rolling Update

**Context:** a billing service runs three replicas. Currently every replica starts an internal 01:00 cron to aggregate tenant usage and draft invoices. Release v2 changes the usage algorithm. The team plans a Rolling Update with `maxSurge=1` and `maxUnavailable=0`.

### Tasks

1. Analyze why three v1 replicas already risk duplicate crons and how v2 increases scheduler count during rollout.
2. Separate the scheduler from API/workers or design leader election.
3. Define lock scope: global, tenant, or tenant + business date.
4. Design a unique occurrence key per tenant and billing period.
5. Create job records with unique constraints and atomic worker claims.
6. Configure Kubernetes Lease or database locks; define lease duration, renewal, and fencing.
7. Ensure v1/v2 workers read payloads during mixed-version overlap.
8. Design graceful draining on SIGTERM.
9. Define missed-schedule and catch-up policies after schedule pauses.
10. Simulate v1 losing connectivity while holding a lock and resuming writes; prove fencing blocks the stale writer.
11. Simulate a worker crashing after drafting an invoice but before ACK; prove idempotency prevents a second invoice.
12. Deploy v2 in standby, transfer scheduler ownership, verify one occurrence, and roll back to v1.
13. Collect metrics proving zero dual owners or duplicate side effects per occurrence.

### Test matrix

| Scenario | Expected result | Evidence |
| --- | --- | --- |
| Three v1 Pods start together | Only leader emits occurrence | Lease holder/leader metrics |
| Pod v2 appears in Rolling Update | Emits nothing without ownership | Scheduler mode and audit logs |
| v1/v2 race to create occurrence | Only one row inserted | Unique constraint |
| Lease expires, old worker resumes | Writes with old fencing token rejected | DB/resource audit logs |
| Queue redelivers message | Job creates no duplicate side effects | Idempotency records |
| Worker receives SIGTERM | Stops new jobs and drains/checkpoints | Shutdown logs |
| Scheduler paused across slot | Missed occurrence follows policy | Schedule ledger |
| Rollback to v1 | Completed occurrences never rerun | Job statuses and occurrence keys |

### Self-check questions

1. **Why does CronJob `Forbid` not prevent separate v1/v2 CronJobs from running at the same time?**  
   *`Forbid` only coordinates Jobs spawned by the same CronJob resource; distinct resources do not share concurrency state.*

2. **Does leader election guarantee the old process has stopped?**  
   *No. A paused old process can wake up after lease expiry; fencing is required at protected resources.*

3. **Do locks replace idempotency?**  
   *No. Locks coordinate concurrent execution; idempotency handles replays, retries, and crashes after side effects.*

4. **Why use scheduled occurrence keys instead of actual execution start times?**  
   *Retries start at different times; scheduled occurrence keys keep a stable identity for the logical schedule slot.*

5. **Should crons run simultaneously in both Blue and Green for comparison?**  
   *Only if shadow runs emit zero side effects or both share verified coordination/dedup. Typically only one environment holds scheduler ownership.*

6. **When is it safe to delete scheduler v1?**  
   *After v2 assumes ownership, completes representative cycles cleanly, v1 jobs finish draining, and the rollback window closes.*

## 16. Pre-deployment checklist for schedulers and workers

**Scheduler ownership**

- [ ] Schedulers are separated from API replicas or protected by leader election.
- [ ] Only one owner may emit schedules per scope.
- [ ] Leaders losing ownership halt occurrence emission immediately.
- [ ] CronJob resources are never duplicated across versions or Blue-Green.
- [ ] Timezones, business dates, and missed-run policies are explicitly defined.
- [ ] Ledgers/unique keys catch duplicate occurrences.

**Locks and execution**

- [ ] Lock keys match global/tenant/resource/partition scope accurately.
- [ ] Locks implement TTLs/renewals and crash recovery.
- [ ] Write targets validate fencing tokens if stale owners pose harm.
- [ ] Workers claim jobs atomically.
- [ ] Side effects carry idempotency keys or deduplication.
- [ ] Queue redeliveries, retries, and DLQs are handled.
- [ ] Old and new workers maintain payload compatibility during mixed-version overlap.

**Deployment and rollback**

- [ ] New scheduler version starts in standby/dry-run prior to cutover.
- [ ] Active jobs drain or checkpoint.
- [ ] Ownership is revoked/granted sequentially with audit trails.
- [ ] Zero windows exist where two owners may emit schedules concurrently.
- [ ] Missed schedules catch up, skip, or coalesce per policy.
- [ ] Rollbacks never re-emit already-completed occurrences.
- [ ] Metrics confirm ownership, duplicate suppression, and side effects.

**Conclusion:** preventing two versions from running the same cron or exclusive task requires controlling both scheduling and execution. Kubernetes CronJob `Forbid` stops overlaps only within a single CronJob resource; it does not coordinate separate v1/v2 resources. Leader election or distributed locks designate owners, fencing tokens block stale writers, and unique occurrence keys plus idempotency guard against retries and redeliveries. During deployment, bring new versions up in standby, drain old versions, perform verified ownership handover, and only then enable the new schedule.
