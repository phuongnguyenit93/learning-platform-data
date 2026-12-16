# Tracking Unsynchronized Records by Policy

## 1. Why monitor synchronization backlog?

A file store can persist data durably on the local machine yet still need to synchronize it to one or more targets: a replica on another host, a backup store, a disaster-recovery storage tier, or a downstream consumer. When a record is locally committed but has not yet been acknowledged by its required targets, the system has pending synchronization work.

If operations only monitor whether the synchronization process is running, teams can miss situations where the worker is alive while the backlog grows steadily. If only a total count of unsynchronized records is tracked, a small backlog waiting for hours can be obscured by thousands of recent records waiting only a few seconds.

Proper monitoring must answer:

- How many records are currently required to synchronize under policy?
- How many records are pending, in flight, retrying, blocked, or overdue?
- Which synchronization target is slow?
- How long has the oldest record been waiting?
- Which sequences have been contiguously acknowledged, and which are missing?
- Is the backlog creation rate higher than the processing rate?
- Which policy is active, and are any exemptions permitted?

The goal is to detect synchronization policy violations early, identify the scope of impact accurately, and forecast backlog drain time.

## 2. Defining “unsynchronized” precisely

Not every record lacking a copy everywhere represents an error. A policy may require syncing to a specific replica, a quorum, a backup tier, or no external synchronization at all.

A record is considered synchronized only when all mandatory conditions in its policy are satisfied and valid acknowledgements have been received from the corresponding targets.

Distinguish these milestones:

| Milestone | Meaning |
| --- | --- |
| LOCAL_COMMITTED | Data is committed to the local file store per the durability protocol |
| LOCAL_FORCED | File contents have been forced per filesystem/provider semantics |
| SENT | Worker has sent the data to the target |
| REMOTE_RECEIVED | Target has received the bytes or request |
| REMOTE_DURABLE | Target confirms data is durably stored per contract |
| POLICY_SATISFIED | Required acknowledgements per policy are met |
| BACKUP_VERIFIED | Backup has been verified through a separate process |

A successful `send` call or completed TCP write does not guarantee data is durable at the target. Likewise, a local `force` does not prove a replica received the record.

## 3. Distinguishing sync policy from sync status

A policy describes what must be achieved; status describes a record's current state relative to that policy.

Example policy:

| Attribute | Example |
| --- | --- |
| Policy ID | critical-records |
| Policy version | 4 |
| Required targets | replica-east, backup-tier-1 |
| Acknowledgement rule | Both targets required |
| Maximum lag | 60 seconds |
| Retry policy | Exponential backoff, up to 10 attempts before alerting |
| Retention | Retain source until backup is verified |

Another policy might require only one of two replicas or permit 15-minute sync lag for lower-priority data.

Do not hardcode the “record is synced” condition in dashboards. Dashboards and workers must use the same policy version or a shared policy evaluation service to avoid inconsistent displays.

## 4. Determining policy scope

Policies can be assigned by:

- Store or data class.
- Tenant.
- Record type.
- Criticality level.
- Generation or segment.
- Synchronization target.
- Deployment environment.

A single record may need synchronization to multiple targets with different requirements. Consequently, a record's overall status must be computed from each target requirement.

Example:

| Record | Replica A | Replica B | Backup | Policy outcome |
| --- | --- | --- | --- | --- |
| R-101 | Durable | Durable | Verified | SYNCED |
| R-102 | Durable | Pending | Pending | PENDING |
| R-103 | Durable | Failed | Verified | PENDING |
| R-104 | Durable | Not required | Not required | SYNCED |
| R-105 | Blocked | Pending | Pending | BLOCKED |

Do not mark a record as synced simply because one target acknowledged it if the policy requires multiple targets.

## 5. Synchronization state model

A useful state model:

| State | Meaning |
| --- | --- |
| NOT_REQUIRED | Policy does not require syncing to this target |
| PENDING | Waiting for a worker to process |
| IN_FLIGHT | Picked up by a worker for delivery |
| ACKNOWLEDGED | Target acknowledged per contract |
| RETRY_WAIT | Transient error, awaiting retry |
| BLOCKED | Configuration, permission, data, or policy error requiring intervention |
| SUPERSEDED | Record replaced by a newer version per policy |
| EXEMPT | Approved and currently valid exemption |

Aggregate record-level status can be `SYNCED`, `PENDING`, `OVERDUE`, `BLOCKED`, or `EXEMPT`. Do not merge `RETRY_WAIT` and `BLOCKED` into one group because operational actions differ.

`EXEMPT` must include a reason, approver, expiration, and audit event. Never use this status to hide a failing backlog.

## 6. Counting backlog accurately

A straightforward set of counters:

- `pending_records`: records required to sync that have not satisfied the policy.
- `in_flight_records`: records currently being transmitted.
- `retry_wait_records`: records awaiting retry.
- `blocked_records`: records requiring intervention.
- `overdue_records`: records past their deadline.
- `synced_records`: records that satisfied policy within the measurement window.

Clearly define whether in-flight records are included in the pending total. A clear breakdown is:

- `backlog_total` = `PENDING + IN_FLIGHT + RETRY_WAIT + BLOCKED`, when all these states still carry a sync obligation.
- `backlog_ready` = `PENDING + RETRY_WAIT` whose retry time has arrived.
- `backlog_blocked` = `BLOCKED`.
- `backlog_overdue` = all records that have not satisfied policy and are past deadline.

Do not double-count overlapping groups such as adding overdue into `backlog_total` a second time. Document metric definitions in dashboards and alert rules.

## 7. Do not monitor counts alone

Count shows quantity, not severity. One critical record waiting 20 minutes can matter far more than 50,000 newly created low-priority records.

Recommended dimensions:

- Backlog count.
- Backlog bytes.
- Oldest record age.
- Backlog age percentiles.
- Overdue record count.
- Sequence lag.
- Time from local commit to remote durable acknowledgement.
- Creation rate and processing rate.
- Retry and blocked counts by reason code.

Never rely on average record age as the sole indicator. A small number of very old records can be hidden by averages. Use oldest age and percentiles such as p50/p95/p99.

## 8. Using sequences and watermarks to track progress

In an append-only log, each record has a monotonically increasing sequence. Each target can report acknowledged sequences.

However, the highest acknowledged sequence does not mean all lower sequences have synced. For instance, a target may have received 100, 101, and 103 while missing 102. The safe watermark is typically the highest contiguously acknowledged sequence, which is 101.

Distinguish:

- `max_acknowledged_sequence`: highest sequence with an observed acknowledgement.
- `contiguous_ack_watermark`: highest contiguous sequence where all preceding records are acknowledged or validly exempted by policy.
- `source_committed_sequence`: latest locally committed sequence.
- `sequence_gap_count`: number of unresolved gaps.

Sequence lag can be approximated as `source_committed_sequence` minus `contiguous_ack_watermark`, accounting for exempt records, separate partitions, and per-generation sequence resets.

With multiple partitions, each partition has its own watermark. Do not take the max sequence across partitions and treat it as overall progress.

## 9. Watermarks must be bound to generation and target

A watermark is meaningful only when tied to a specific store, generation, partition, and target.

Example metadata:

~~~json
{
  "storeId": "orders-main",
  "generationId": "gen-000042",
  "targetId": "replica-east",
  "partitionId": 3,
  "contiguousAckSequence": 918200,
  "maxAcknowledgedSequence": 918273,
  "updatedAt": "2026-12-09T04:30:00Z"
}
~~~

When a new generation is published or sequences reset, do not compare an old watermark directly against new sequences. Provide explicit transition mappings/checkpoints.

Watermarks must be stored durably or be reconstructible from an acknowledgement journal. If kept only in heap, a process restart can lose progress or produce inaccurate metrics.

## 10. Tracking record age and deadlines

Each sync-eligible record needs reliable timestamps:

- `committedAt`: when the record committed locally.
- `eligibleAt`: when policy starts requiring sync.
- `deadlineAt`: deadline to satisfy the policy.
- `lastAttemptAt`: most recent delivery attempt.
- `acknowledgedAt`: when the target acknowledged.
- `nextRetryAt`: scheduled next retry time.

If a policy permits a 5-minute delay after commit, violation age must be measured from `eligibleAt` or `deadlineAt` per the contract, not from `createdAt` by default.

Example:

- `committedAt` = 10:00:00.
- `eligibleAt` = 10:05:00.
- `deadlineAt` = 10:06:00.
- remote durable ack = 10:07:30.

Latency from commit is 7 minutes 30 seconds; latency past deadline is 1 minute 30 seconds. The two metrics answer different questions.

Use `Instant`/UTC and synchronized clocks. For measuring durations within a process, use a monotonic clock to prevent system time adjustments from producing negative durations or jumps.

## 11. Storing sync state per target

A record may have multiple targets progressing independently. Avoid storing only a single `synced` boolean in the record header when policies are complex.

A sync state table/ledger can contain:

| Field | Meaning |
| --- | --- |
| recordId | Record identifier |
| generationId | Generation containing the record |
| targetId | Synchronization target |
| policyId/policyVersion | Applied policy |
| state | PENDING, IN_FLIGHT, ACKNOWLEDGED... |
| attemptCount | Number of delivery attempts |
| lastAttemptAt | Most recent attempt |
| nextRetryAt | Next retry time |
| acknowledgedSequence | Sequence acknowledged by target |
| acknowledgedAt | Time of acknowledgement |
| lastErrorCode | Most recent error code |

At high volume, state can be stored per batch/segment using watermarks instead of one row per record. Even so, you must still be able to trace which record or range caused a gap.

## 12. Never mark synced before receiving a valid acknowledgement

Safe processing order:

1. Select eligible records.
2. Durably record attempt/in-flight state.
3. Send data with an idempotency key.
4. Target confirms durability per contract.
5. Write the acknowledgement to the local journal/ledger.
6. Advance the contiguous watermark once no gaps remain.
7. Only then mark the policy as satisfied.

If a record is marked synced immediately upon sending, a crash or network timeout can leave the record unstored at the target while dashboards report completion.

If the target persisted the data durably but the acknowledgement was lost, retries may resend it. Targets must support idempotency or deduplication by record ID, generation, and sequence.

## 13. Data sources for monitoring

Monitoring must read state from authoritative sources:

- Commit logs or manifests for source sequences.
- Sync journals/outboxes for eligible records.
- Acknowledgement ledgers for target states.
- Policy registries for deadlines and required targets.
- Lease/worker registries for in-flight and retry state.
- Reconciliation scans to detect drift between ledgers and actual files.

Do not rely on text logs as the single source of truth. Logs can be lost, rotated, or fail to reflect commit state.

If the sync journal is append-only, every event should carry record ID, generation, target, policy version, event type, and sequence. Replaying events must be able to reconstruct current state.

## 14. Using an outbox or sync journal to prevent lost obligations

A common bug is committing a record to the file store and only then enqueuing a task in memory. If the process crashes between the two steps, the data is committed while the sync obligation is lost.

You can record both the data and sync intent within the same commit protocol:

~~~text
Append record
     |
     v
Append sync-intent event
     |
     v
Force log / commit batch
     |
     v
Publish committed sequence
     |
     v
Worker reads sync journal
     |
     v
Send -> durable ack -> append ack event
~~~

If records and intents live in separate files, a protocol is needed so recovery can detect and reconstruct missing intents. Never assume two separate files are written atomically together.

An outbox may hold multiple events for one record if it must sync to multiple targets. Each event requires a stable idempotency key.

## 15. Measuring backlog creation and drain rates

Backlog shrinks only when the completion rate exceeds the rate at which sync obligations arise.

Track over the same time window:

- `eligible_records_rate`: new records becoming eligible per second.
- `acked_records_rate`: records acknowledged per second.
- `backlog_growth_rate`: eligible rate minus ack rate, adjusted for retries/exemptions.
- `bytes_ingress_rate` and `bytes_sync_rate`.
- `estimated_drain_seconds`: remaining backlog divided by net processing throughput.

If the eligible rate persistently exceeds the ack rate, the backlog will grow even if workers report no errors. If drain time exceeds remaining deadline margin, increase capacity or throttle ingestion.

Drain time estimates are meaningful only when throughput is reasonably stable. When blocked records exist or multiple targets run at different speeds, calculate separately per group.

## 16. Grouping by target, partition, and priority

A single store-wide total cannot locate bottlenecks. Group using bounded dimensions:

| Dimension | Operational question |
| --- | --- |
| targetId | Which replica/backup/consumer is slow? |
| partitionId | Which partition is congested or has gaps? |
| policyId | Which policy is being violated? |
| priority | Are critical records being delayed? |
| dataClass | Which data category is growing the backlog? |
| region | Which region has high latency? |

Avoid using record IDs, user IDs, or paths as metric labels because cardinality scales with data and overloads the monitoring backend. Specific identifiers belong in controlled logs or trace exemplars.

## 17. Retries, backoff, and poison records

Retries must distinguish transient errors from non-self-healing errors:

| Error | Behavior |
| --- | --- |
| Timeout/network reset | Retry with exponential backoff and jitter |
| Target rate limit | Honor retry-after and limit concurrency |
| Target unavailable | Retry and alert on lag/deadline |
| Authentication expired | Refresh credentials per policy |
| Access denied | `BLOCKED` and alert for intervention |
| Unsupported format | `BLOCKED` or quarantine |
| Checksum mismatch | Do not retry indefinitely; investigate integrity |
| Payload exceeds limit | Quarantine or handle per policy |

A repeatedly failing record can block the contiguous watermark indefinitely even when subsequent records are acknowledged. Surface the oldest blocked record, reason code, and sequence gap.

Never skip a poison record just to advance the watermark. If policy allows skipping, there must be an audited exemption/tombstone, and the watermark must clearly show that the sequence was exempted under policy.

## 18. Policy changes must have clear versions and effective times

Policies change when adding targets, modifying deadlines, or altering quorums. A policy update can cause a sudden backlog spike even if data remains unchanged.

Every policy should specify:

- `policyId` and `policyVersion`.
- `effectiveFrom`/`effectiveUntil`.
- Selector identifying applicable records.
- Target requirements.
- Deadlines and retry rules.
- Exemption rules.
- Migration rules for records committed prior to the policy change.

When a new policy takes effect, determine whether it applies retroactively to older records. If so, monitoring must separate newly created backlog from policy changes from backlog caused by slow workers.

Do not overwrite old policies and lose history. Retain versions to explain why a past record was considered compliant at that time.

## 19. Java example modeling policy and per-target sync state

A Java 17 example using `record` to represent policy and per-target status:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

enum SyncState {
    NOT_REQUIRED,
    PENDING,
    IN_FLIGHT,
    ACKNOWLEDGED,
    RETRY_WAIT,
    BLOCKED,
    SUPERSEDED,
    EXEMPT
}

record SyncPolicy(
        String policyId,
        int version,
        Set<String> requiredTargets,
        long maxLagSeconds) {
    SyncPolicy {
        Objects.requireNonNull(policyId, "policyId");
        requiredTargets = Set.copyOf(requiredTargets);
        if (policyId.isBlank() || version <= 0 || maxLagSeconds < 0) {
            throw new IllegalArgumentException("Invalid policy");
        }
    }
}

record TargetSyncStatus(
        String targetId,
        SyncState state,
        int attempts,
        String generationId,
        int policyVersion,
        long recordSequence,
        long acknowledgedSequence,
        Instant acknowledgedAt,
        String lastErrorCode) {
    TargetSyncStatus {
        Objects.requireNonNull(targetId, "targetId");
        Objects.requireNonNull(state, "state");
        Objects.requireNonNull(generationId, "generationId");
        if (targetId.isBlank() || generationId.isBlank()
                || attempts < 0 || recordSequence < 0
                || acknowledgedSequence < 0) {
            throw new IllegalArgumentException("Invalid sync status");
        }
        if (state == SyncState.ACKNOWLEDGED && acknowledgedAt == null) {
            throw new IllegalArgumentException("ACK requires acknowledgedAt");
        }
    }
}

final class SyncPolicyEvaluator {
    static boolean isSatisfied(
            SyncPolicy policy,
            String expectedGeneration,
            long recordSequence,
            Set<TargetSyncStatus> statuses) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(expectedGeneration, "expectedGeneration");
        Objects.requireNonNull(statuses, "statuses");
        if (expectedGeneration.isBlank() || recordSequence < 0) {
            throw new IllegalArgumentException("Invalid record identity");
        }

        for (String requiredTarget : policy.requiredTargets()) {
            boolean acknowledged = statuses.stream().anyMatch(status ->
                    status.targetId().equals(requiredTarget)
                            && status.state() == SyncState.ACKNOWLEDGED
                            && status.generationId().equals(expectedGeneration)
                            && status.policyVersion() == policy.version()
                            && status.recordSequence() == recordSequence
                            && status.acknowledgedSequence() >= recordSequence
                            && status.acknowledgedAt() != null);
            if (!acknowledged) {
                return false;
            }
        }
        return true;
    }

    static boolean isOverdue(
            SyncPolicy policy,
            Instant eligibleAt,
            boolean policySatisfied,
            Instant now) {

        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(eligibleAt, "eligibleAt");
        Objects.requireNonNull(now, "now");
        if (policySatisfied) {
            return false;
        }
        return now.isAfter(eligibleAt.plusSeconds(policy.maxLagSeconds()));
    }
}
~~~

This example matches ACKs against the exact record sequence, generation, and policy version; `isOverdue` evaluates `maxLagSeconds` from `eligibleAt`. Production code must still verify that ACKs represent durable acknowledgements under the target's contract and handle nulls/duplicates per the actual schema. `EXEMPT` exemptions require separate approval evidence; never infer them from a missing target in the status set.

In large stores, do not stream across all statuses for every record in a hot loop. Use indexes keyed by record/target or aggregate state updated from the journal.

## 20. Computing deadline breaches consistently

A record is considered overdue when:

- It remains in the set requiring synchronization.
- The applicable policy version defines a deadline.
- It has not satisfied the acknowledgement rule.
- Current time has passed `deadlineAt`.

Do not mark a record overdue if it has a valid exemption or has been superseded under policy. Do not ignore `BLOCKED`: blocked records can still breach deadlines and should be reported separately.

Recommended metrics:

- `sync_overdue_records`: records not satisfying policy that are past deadline.
- `sync_deadline_breaches_total`: transitions from compliant to in-breach.
- `sync_oldest_pending_age_seconds`: age of the oldest pending record.
- `sync_oldest_blocked_age_seconds`: age of the oldest blocked record.

To avoid repeatedly counting breaches on every poll, use a counter for state-transition events and a gauge for currently breaching records.

## 21. Reconciliation between file store and sync ledger

Monitoring should not trust the sync ledger blindly. Ledgers can miss events due to crashes, bugs, or write failures.

A periodic reconciliation job can:

1. Read manifests/commit logs from a consistent snapshot.
2. Identify records/ranges requiring sync under the policy version.
3. Read the sync journal and acknowledgement ledger.
4. Find committed records missing a sync intent.
5. Find ACKs present without watermark advancement.
6. Find records marked synced where target evidence is missing.
7. Emit repair events or alerts per policy.

Reconciliation must not modify live data automatically without an approved repair protocol. Reports should include generation, sequence range, and mismatch counts.

For large file stores, scan by segment with checkpoints, throttle I/O, and avoid holding store-wide exclusive locks for long periods.

## 22. Designing meaningful metrics

A reference metric set:

| Metric | Type | Meaning |
| --- | --- | --- |
| sync_records_pending | Gauge | Records awaiting sync |
| sync_records_in_flight | Gauge | Records currently in transit |
| sync_records_retry_wait | Gauge | Records waiting for retry |
| sync_records_blocked | Gauge | Records needing intervention |
| sync_records_overdue | Gauge | Records past deadline |
| sync_backlog_bytes | Gauge | Backlog size in bytes |
| sync_oldest_pending_age_seconds | Gauge | Age of oldest pending record |
| sync_oldest_blocked_age_seconds | Gauge | Age of oldest blocked record |
| sync_eligible_total | Counter | Total records becoming eligible |
| sync_acknowledged_total | Counter | Total records validly acknowledged |
| sync_attempts_total | Counter | Total delivery attempts |
| sync_failures_total | Counter | Failures by reason class |
| sync_ack_latency_seconds | Histogram | Time from eligible to durable ACK |
| sync_sequence_lag | Gauge | Source sequence minus contiguous watermark |
| sync_reconciliation_mismatches | Gauge | Discrepancies between store and ledger |

Metric names are examples. Establish a consistent convention and define units, reset behaviors, labels, and aggregations.

## 23. Avoiding high cardinality and information leaks

Metric labels should have bounded value sets:

- `store`.
- `target`.
- `partition` if partition count is bounded.
- `policy_class`.
- `priority`.
- `environment`.

Do not use record IDs, arbitrary tenant IDs, paths, exception messages, or payloads as labels. Systems with a fixed set of tenants may group tenants on dedicated dashboards, provided cardinality is bounded and access is controlled.

Details of failing records should go into structured logs or incident reports with appropriate access controls. Redact sensitive data and never log file contents.

## 24. Alerting on SLOs and trends, not just a single count threshold

Useful alerts combine multiple signals:

- A critical record breaches its deadline.
- Oldest pending age exceeds threshold.
- Overdue count increases across multiple windows.
- Positive backlog growth rate persists.
- Sequence watermark stalls.
- Retries or blocked counts spike.
- Reconciliation detects missing intents.
- Estimated drain time exceeds remaining time before deadline.

Example severity tiers:

| Level | Illustrative condition | Action |
| --- | --- | --- |
| Info | Slight backlog growth with low oldest age | Monitor throughput |
| Warning | Oldest age nears deadline or drain time rises | Inspect target and workers |
| Critical | Critical records overdue or watermark stalled for long | Incident; act immediately |
| Data integrity | Ledger mismatches commit log or ACK generation mismatch | Halt related cleanup/retention and investigate |

Concrete thresholds must come from actual policies and SLOs. Do not copy generic numbers across workloads.

## 25. Dashboards for operators

Dashboards should quickly answer:

1. What is the total current backlog?
2. How many records are overdue or blocked?
3. Which target is slowest?
4. Which partition/policy owns the oldest pending record?
5. Is the watermark advancing?
6. Does ACK throughput exceed the eligible rate?
7. How long is the backlog expected to take to drain?
8. Have any policy changes occurred recently?

A sensible layout:

- Top row: pending, overdue, blocked, backlog bytes.
- Time-series charts: eligible rate, ack rate, backlog growth.
- Target table: watermark, sequence lag, ack latency, last successful ack.
- Policy table: deadline breaches by policy class.
- Incident list: oldest blocked/pending items and reason codes.

Overview dashboards should not list every record ID. Access-controlled drill-down links can open detailed logs or reports.

## 26. Diagnosing growing backlogs

Common symptom patterns:

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Pending rises, ack rate is 0 | Worker stopped or target unreachable | Worker heartbeat, network, target health |
| In-flight grows continually | Hung requests or unreleased timeouts | Request age, thread dumps, timeouts |
| Periodic retry spikes | Rate limiting or flaky target | Retry-after, latency, error codes |
| Single partition lags heavily | Hot partition or sequence gap | Partition distribution, oldest record |
| Watermark stalls while max ACK rises | Gap at an older sequence | Missing sequences and poison records |
| Blocked rises after deploy | Policy/credential/format change | Policy version, KMS/ACL, release |
| Backlog rises after policy rollout | Many existing records became eligible | Policy effective time and selector |
| ACK rises without pending dropping | Ledger aggregation or dedup bug | Record-level state and reconciliation |

Do not simply increase worker counts when backlog grows. If the bottleneck is target rate limits, adding workers can worsen failure rates.

## 27. Testing monitoring and metric accuracy

Monitoring also needs tests:

- Records excluded from policy are not counted in backlog.
- Eligible records are counted exactly once.
- ACK from one target does not mark a record synced if another target is still required.
- Out-of-order ACKs do not advance the contiguous watermark past a gap.
- Retries do not create duplicate records or inflate eligible counts.
- `EXEMPT` and `SUPERSEDED` records are removed from backlog per policy.
- New policy versions take effect at the specified time.
- Restarts do not lose backlog or reset watermarks.
- Missing ledger events are detected by reconciliation.
- New generations do not mistakenly reuse old generation watermarks.
- Clock skew does not produce negative record ages or incorrect deadlines.
- Metric cardinality does not grow with record IDs.

Use fake clocks for deadline tests and integration tests against real file stores/journals for commits, restarts, and reconciliation.

## 28. Runbook for policy-breaching backlogs

A runbook may include:

1. Identify affected store, target, partition, and policy version.
2. Inspect the oldest pending/blocked record and sequence gaps.
3. Verify the source commit log and sync intent.
4. Check target health, network, credentials, and quotas.
5. Check worker throughput, concurrency, and retry schedules.
6. Identify poison records or unsupported formats.
7. If scaling capacity, verify the target can absorb the load.
8. Requeue or repair using idempotent operation IDs.
9. Exempt or skip only when permitted by policy and approved.
10. Run reconciliation after remediation.
11. Verify the contiguous watermark advances and overdue counts fall.
12. Document incident timeline, root cause, and preventive actions.

Never delete the sync journal or reset watermarks to zero out dashboards. Doing so only masks sync obligations and can cause data loss.

## 29. Controlling retention and cleanup using sync state

A file or segment may not be eligible for deletion even if its local snapshot is old. If policy requires backup or replica confirmation prior to cleanup, retention must check sync state.

Conditions may include:

- All required targets have durably ACKed.
- Backups are verified.
- No reader pins or recovery dependencies remain.
- New generation is published.
- Retention window has expired.
- No legal hold or incident hold is active.

Never substitute `maxAcknowledgedSequence` for the contiguous watermark. Never delete a segment solely because newer records have synced if gaps remain at older sequences.

Cleanup should use the exact same policy version and sync-evidence source as monitoring. If dashboards report synced while cleanup uses different logic, the two systems may make conflicting decisions.

## 30. Production readiness checklist for monitoring

| Question | Required evidence |
| --- | --- |
| Does policy specify required targets? | Policy ID/version and target list |
| Is durable ACK clearly defined? | Contract per target |
| Is local commit separated from remote sync? | Distinct state milestones |
| Is state tracked per target? | Sync ledger/journal |
| Are pending, retry, blocked, and overdue counted? | Metric definitions |
| Are oldest age and ack latency measured? | Histograms/gauges |
| Does watermark enforce contiguous semantics? | Gap-aware calculation |
| Is watermark bound to generation/partition/target? | Explicit metadata |
| Do policy changes have versions/effective times? | Policy history |
| Are retries and poison records classified? | Reason codes and runbooks |
| Is there reconciliation against the commit log? | Job and mismatch reports |
| Do metrics have bounded cardinality? | Label allowlist |
| Are alerts based on SLOs/deadlines? | Verified alert rules |
| Do dashboards break down by target/partition? | Dashboard drill-downs |
| Does cleanup verify sync evidence? | Shared policy evaluation |
| Have restarts, gaps, and out-of-order ACKs been tested? | Integration test reports |

Tracking unsynchronized records must reflect actual policy obligations rather than merely counting queued files or requests. When every record carries a policy version, target requirements, sequence, and deadline; acknowledgements are recorded only after durable target confirmation; watermarks handle gaps properly; and reconciliation cross-checks the commit log, operations can detect growing backlogs, pinpoint slow targets, and protect data before retention or cleanup prematurely touches unsynchronized records.
