# Purging Old Records

In production, Spring Modulith can record publications of application events to each listener so it knows which listeners have completed and which publications need recovery. Over time, the number of publication records grows alongside event traffic. If every completed record is kept indefinitely, registry tables and indexes grow steadily, increasing database storage, backup, query, and maintenance costs.

Purging old records is the controlled process of deleting records whose retention period has expired. For the Event Publication Registry, the candidates typically targeted for cleanup are completed publications past their retention window. Incomplete publications may still require retries, resubmission, or incident investigation; deleting them merely because they are old can destroy the trail needed to recover events. Therefore, purging must depend on processing state, record age, audit requirements, and the system's retention policy.

Within the `SPRING_MODULITH_APPLICATION_EVENTS` module, registry purging is part of operating the event lifecycle. It must remain separate from retention for the broker, outbox, inbox, event store, and business data because each record type serves a different purpose and retention period.

## Objectives

After this lesson, you will be able to:

- Distinguish completed publications from still-incomplete publications before purging.
- Build a retention policy based on completion time, retry windows, and audit requirements.
- Plan purges with dry runs, batch sizes, and execution time limits.
- Use Spring Modulith's supported APIs rather than depending on internal registry schemas.
- Avoid race conditions with running listeners or publications being retried.
- Separate archiving, registry purging, and broker/outbox/inbox retention.
- Deploy safe cleanup jobs in multi-instance environments.
- Monitor retained, archived, deleted, and overdue publication counts.
- Test purging, backup/restore, and post-incident recovery.

## 1. Why purge old records?

The Event Publication Registry stores information about which listeners an event was published to and the completion status of each publication. In systems with many events, many listeners, or high traffic, publication counts grow quickly. A single event handled by multiple listeners can generate multiple publication records; thus, record counts do not necessarily equal business event counts.

Without a retention policy, completed data continues accumulating. This can cause:

- Growing database table and index sizes.
- Longer backup, restore, and replication times.
- Administrative or incomplete-publication queries scanning larger datasets.
- Higher maintenance, vacuum/compaction, and storage costs.
- Retaining metadata longer than permitted by data protection policies.

Purging aims to keep registry records long enough to support retries, investigations, and operations, and then remove records that no longer carry operational value. Deleting earlier is not automatically better: if retention is too short, operations may lose traceability for completed publications when an issue is discovered late.

## 2. Classifying records before cleanup

Not every old record is eligible for deletion. First, distinguish the state and role of each data group.

| Data group | Meaning | Typical policy |
|---|---|---|
| Completed publication | Listener finished per registry semantics | Retain for the retention window, then archive or purge |
| Incomplete publication | Listener has not been marked completed | Keep for retry, resubmission, or investigation |
| In-flight publication | Listener is currently executing or recently claimed | Do not purge; avoid contending with workers |
| Event/business history | Historical business data or event store | Separate retention per domain and audit rules |
| Outbox record | Records queued or sent to transport | Clean up per delivery state and outbox policy |
| Inbox/deduplication record | Proof an event was applied by a consumer | Retain long enough to block replays/duplicates within the supported window |
| Broker message | Messages remaining in topics/queues or logs | Retention per broker config and replay requirements |

Completed publications are the most common purge candidates, though retention and audit rules still apply. Incomplete publications should never be auto-deleted simply because `publishedAt` is old. A long-lived incomplete publication may indicate a persistently failing listener, misconfiguration, or an inactive dependency; alert on it and treat it as an incident.

## 3. Building a retention policy

A retention policy must answer three questions: which records are retained, for how long, and who is authorized to change the policy. Never use one blanket number for the registry, broker, inbox, and business history.

A policy for completed publications can consider:

- Time elapsed since the listener completed (`completedAt`), not solely when the event was published.
- The maximum time operations typically need to investigate a past error.
- Supported retry/resubmit windows and replay windows.
- Audit, regulatory, or customer contract requirements.
- Sensitivity of metadata stored in publications.
- Database capacity and record growth rates.

Illustrative policy examples:

| Record type | Illustrative retention | Purge condition |
|---|---:|---|
| Internal completed publication | 14 days | Completed and not part of an active incident investigation |
| Critical completed publication | 90 days | Archived if required by audit |
| Incomplete publication | Do not auto-delete by age | Dispose only after retry, resubmission, or formal business resolution |
| Reconciliation/audit record | Per dedicated audit policy | Approved copy persisted and retention expired |
| Inbox/deduplication | Longer than maximum replay window | No valid replayable messages remain within the supported window |

The figures above are purely illustrative examples of grouping. Define retention from your application's actual SLAs, replay windows, compliance requirements, and data profile. If an event can be replayed after 60 days, keeping inbox records for only 7 days can cause replays to trigger duplicate side effects.

Use UTC timestamps (`Instant`) and a consistent clock source. Clearly define the cutoff as "completed before current time minus retention" and handle clock skew across instances. Never use local dates from the job runner host if the system spans multiple time zones.

## 4. Computing the cutoff from completion time

For completed publications, retention should be measured from when the publication was marked completed. For example, an event published on day 1 might only finish on day 10 after multiple retries. If retention were 30 days from `publishedAt`, the record could be purged on day 31 even though it completed only 21 days earlier. If the goal is to preserve evidence after completion, use `completedAt`.

Cutoff rule:

\[
cutoff = now_{UTC} - retentionDuration
\]

Only records meeting all conditions are candidates:

```text
publication.status == COMPLETED
publication.completedAt < cutoff
publication is not under an open incident/hold
```

If the registry implementation of the version in use does not expose fields or APIs matching that exact model, use the abstractions and semantics supported by that version. Never infer state from column names or query Spring Modulith's internal database schema directly to issue delete statements.

## 5. Never delete incomplete publications

Incomplete publications may still need handling by `IncompleteEventPublications` or a dedicated recovery procedure. Deleting these records makes the system forget the listener has not finished, destroys registry resubmission capability, and hampers investigation.

For incomplete publications older than expected thresholds:

1. Identify event type, listener, publish time, and publication age.
2. Check the latest exception, dependency health, and listener configuration.
3. Determine whether the listener is running, stuck, or stopped by a restart.
4. Check whether the event can be resubmitted safely and whether the listener is idempotent.
5. Retry/resubmit within recovery budgets and policies.
6. If automatic recovery fails, escalate to manual intervention or an audited compensation workflow.
7. Close out the record's lifecycle only with an explicit decision on business outcome and required evidence.

Never use purging as a shortcut to clear backlogs or zero out dashboards. A drop in incomplete counts caused by deletion is not proof that events were processed.

## 6. Using Spring Modulith APIs to manage publications

The Event Publication Registry is a Spring Modulith abstraction. Storage details and schemas can change across versions or configured persistence modules. When removing completed publications, prefer the publication-management API exposed by your Spring Modulith version—such as the API for completed publications where available in that version.

Never write `DELETE FROM EVENT_PUBLICATION ...` based on assumptions about internal table names, column names, or status enums. Doing so can bypass lifecycle callbacks, archival behavior, transaction semantics, or break across schema changes between versions. If the application owns a separate retention table of its own, manage that table through an application repository; do not conflate it with the internal registry schema.

To decouple policy from specific APIs, you can define an application service facade:

```java
import java.time.Instant;

public interface CompletedPublicationRetention {

    long countEligibleBefore(Instant cutoff);

    int purgeCompletedBefore(Instant cutoff, int batchSize);
}
```

This is an application-defined interface, not a built-in Spring Modulith API. Its implementation should invoke the appropriate API supported by the library version and select only completed publications matching the cutoff. A facade keeps jobs, metrics, and tests decoupled from persistence details.

## 7. Planning purges with a dry run

Before deleting, run a dry-run mode to inspect eligible record counts, time ranges, and projected impact. A dry run mutates no data; it catches bad cutoffs, overly short retention settings, or anomalous volumes.

A dry-run report should include:

- Execution timestamp and UTC cutoff.
- Retention duration and policy version.
- Count of eligible completed publications.
- Count of overdue incomplete publications (reported only, never purged).
- Count of records excluded from purge due to legal or incident holds.
- Estimated space reclaimed if the database reports reliable metrics.
- Batch size and run time limits.

Example output:

```text
PurgeDryRun
  startedAt: 2026-11-25T10:00:00Z
  cutoff: 2026-11-11T10:00:00Z
  retention: PT336H
  eligibleCompleted: 128450
  incompleteOlderThanThreshold: 37
  heldForInvestigation: 12
  plannedBatchSize: 1000
  action: REPORT_ONLY
```

Numbers are illustrative. Never include sensitive payloads or personal data in reports. Provide counts and scope identifiers sufficient for operations to sign off on the plan.

## 8. Purging in bounded batches

Deleting a large volume of records in one transaction can hold locks for long periods, bloat transaction logs, trigger replication lag, or disrupt listener queries. Split work into small batches and commit after each batch.

Example job using the application facade:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class CompletedPublicationPurgeJob {

    private final CompletedPublicationRetention retention;
    private final Clock clock;

    CompletedPublicationPurgeJob(
            CompletedPublicationRetention retention,
            Clock clock) {
        this.retention = retention;
        this.clock = clock;
    }

    @Scheduled(cron = "${app.events.purge.cron:0 30 2 * * *}")
    void purge() {
        Duration keepFor = Duration.ofDays(30);
        int batchSize = 1_000;
        int maxBatchesPerRun = 10;
        Instant cutoff = clock.instant().minus(keepFor);

        for (int batch = 0; batch < maxBatchesPerRun; batch++) {
            int deleted = retention.purgeCompletedBefore(cutoff, batchSize);
            if (deleted < batchSize) {
                break;
            }
        }
    }
}
```

`CompletedPublicationRetention` and its implementation are application abstractions. This example illustrates cutoff calculation and batch looping; the implementation must ensure each batch runs in a short transaction, deletes only eligible completed records, and bounds total runtime or batch count per execution. In production, avoid unbounded loops when backlogs are large; cap `maxBatchesPerRun` and continue on the next scheduled run.

`Clock` is injected for deterministic cutoff testing. Enable scheduling and configure cron expressions in the agreed operational time zone. If Spring Modulith or its persistence module already provides a corresponding cleanup mechanism, prefer the version-documented mechanism and wrap it with the application's retention policy.

## 9. Avoiding race conditions with listeners and recovery jobs

Purges running concurrently with listeners can encounter records marked completed just as candidates are selected. If queries filter only on `publishedAt`, a job could delete a record still being processed or not yet past retention since completion.

Safeguards:

- Select only publications confirmed as completed.
- Measure age from completion time if policy is based on post-processing duration.
- Re-check eligibility criteria before deleting within the batch transaction.
- Never delete publications currently claimed or marked as processing if the implementation tracks that state.
- Use registry APIs with lifecycle-consistent semantics instead of raw internal table manipulation.
- Prevent purge jobs and recovery/resubmit jobs from operating on the same records without coordination.
- Use a fixed cutoff across an entire run so later batches do not expand scope unexpectedly.

In multi-instance environments, each instance may trigger the same scheduled job. Use a distributed lock, leader election, or an external scheduler so only one worker coordinates purging at a time. Even if a cleanup implementation is designed to be idempotent and batch-safe, verify concurrent execution behavior before allowing multiple instances to run in parallel.

## 10. Archiving before purging when audits require it

Not every system needs to archive completed publications. If the registry stores only operational metadata with no long-term audit mandate, purging after retention may suffice. If historical proof is needed, archive minimal metadata into an application-managed archive store before deleting.

Archived records can retain:

- Event ID or publication identifier.
- Listener ID or consumer name.
- Event type and schema version.
- Publish and completion timestamps.
- Processing outcome and correlation ID.
- Migration/incident reference, if applicable.
- Payload digest if reconciliation is needed, rather than copying sensitive payloads.

Archives need their own retention, access controls, encryption, backups, and deletion procedures. If archiving and purging span two separate systems, design archiving idempotently: purge source records only after confirming the archive record is durably persisted. You can use an `ARCHIVED` state or per-batch manifests to recover if the job stops mid-run.

Never archive secrets, tokens, full payloads, or personal data when audits only require metadata. Apply data minimization principles and enforce deletion rules per the organization's data protection policy.

## 11. Separating retention across registry, broker, outbox, and inbox

Storage layers have distinct lifecycles. Deleting a record in the registry does not delete messages in the broker, nor does it clear consumer deduplication records.

| Component | Retained data | Cleanup criteria |
|---|---|---|
| Event Publication Registry | Publication state per listener | Completed and past retention; incomplete handled separately |
| Broker topic/queue | Pending messages or retained logs | Broker retention, acknowledgements, and replay windows |
| Outbox | Outbound events and delivery state | Delete only after confirmed delivery and audit/replay window expiry |
| Inbox/deduplication | Applied event IDs | Retain longer than any possible redelivery/replay window |
| Event store | Domain event history | Historical retention policy and state-rebuild requirements |
| Projection | Read state built from events | Snapshot/rebuild policy and business requirements |
| Audit archive | Operational/business evidence | Regulatory retention and access controls |

In particular, never purge the inbox on the same schedule as the registry if the broker or operators can still replay older messages. Once an inbox record is deleted, a consumer may treat a replayed event as new and repeat side effects. Inbox retention must span the maximum window during which messages can be redelivered or replayed under operational policy.

## 12. Data protection and legal holds

Retention is not purely a storage problem. Publication metadata may contain event types, listeners, timestamps, aggregate identifiers, or customer-related information. Classify data and set retention based on intended purpose.

Before purging, check:

- Does the record belong to an open incident, audit, or legal hold?
- Is there an incomplete investigation or reconciliation request?
- Does the record contain personal data or sensitive fields?
- Does an archive need minimal records to satisfy audit obligations?
- Is there an approval workflow for retention policy changes?

Legal holds or incident holds must be explicitly encoded in candidate selection criteria. Do not rely on an untracked manual list outside the job. Record who placed the hold, why, when, and who is authorized to lift it.

## 13. Controlling and observing cleanup jobs

A purge job is a production workload; it needs metrics, logs, timeouts, and alerts like any other job.

Monitor:

- Completed publications eligible under the cutoff.
- Records archived and purged per batch.
- Overdue incomplete publications, always tracked separately from purge counts.
- Run duration and batches executed per scheduled run.
- Transaction errors, lock timeouts, and cleanup retries.
- Database size, index size, replication lag, and backup duration.
- Records retained due to incident/legal holds.
- Timestamp of the last successful purge and the cutoff applied.

Logs should include `jobRunId`, UTC cutoff, retention policy version, batch number, deleted count, archived count, and duration. Never log full payloads. If a batch fails, log which batches already committed so the next run resumes safely.

Alert when purges miss expected schedules, eligible counts spike abnormally, cleanup repeatedly hits lock timeouts, or overdue incomplete publications exceed thresholds. Do not wait to alert only when database disk is nearly full; a publication backlog can signal failing listeners long before disk space becomes an issue.

## 14. Testing purges before production

Tests must verify selection criteria and deletion bounds, not merely that the job exits cleanly.

| Scenario | What to verify |
|---|---|
| Completed publication older than cutoff | Selected and purged per policy |
| Completed publication newer than cutoff | Retained |
| Very old incomplete publication | Not purged; emits signal for investigation |
| Publication recently marked completed | Not deleted before completing retention from completion time |
| Publication under incident/legal hold | Retained |
| Batch size reaches limit | Each batch commits separately without exceeding limit |
| Job stops mid-batches | Re-running does not delete wrong records or duplicate archives |
| Two instances run concurrently | No race conditions or inconsistent processing |
| Archive succeeds but purge fails | Re-run does not create uncontrolled duplicate archives |
| Registry schema/API changes after upgrade | Cleanup continues using supported APIs |
| Inbox retention shorter than replay window | Test detects duplicate side-effect risk |
| Backup/restore | Records needed for recovery remain restorable per policy |

Unit tests can use a fixed `Clock` to verify cutoff and batch policies. Integration tests should use the actual registry persistence implementation to verify completed/incomplete states. Test multi-instance execution or distributed locks in integration environments if deployments run multiple replicas.

Before enabling live purges, run a dry run against production-like data, check counts and cutoffs, and roll out with small batches. Watch locks, replication lag, and run times before raising batch size.

## 15. Safe purge runbook

A production runbook can follow these steps:

1. Confirm retention policy and approvers.
2. Check registry health, incomplete publications, recovery backlogs, and incident holds.
3. Choose a fixed UTC cutoff and execute a dry run.
4. Compare eligible counts against forecasts; halt on anomalous variances.
5. Confirm archive readiness if policy requires archiving.
6. Enable purging with small batches and a per-run time cap.
7. Monitor DB locks, replication lag, deleted counts, and incomplete counts.
8. Stop the job on unexpected errors; committed batches must be identifiable.
9. Verify remaining record counts, archives, and dashboards after completion.
10. Save a report with `jobRunId`, cutoff, policy version, and outcomes.

If you discover a purge mistakenly deleted publications needed for recovery, stop the job immediately, locate remaining backups/archives, and assess which events remain unprocessed. Do not blindly replay every event simply because registry records are missing; first reconcile consumer state and idempotency to avoid repeating side effects.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting all old records by `publishedAt` | Can delete incomplete or recently completed publications | Purge only completed records and measure retention from completion time |
| Deleting incomplete publications to shrink backlog | Destroys recoverability and hides failing listeners | Retain them, alert, and run dedicated recovery |
| Deleting directly from internal registry tables | Bypasses lifecycle semantics and couples to internal schema | Use APIs supported by Spring Modulith |
| Purging everything in one transaction | Long locks, transaction log bloat, and replication lag | Small batches, short transactions |
| Letting every instance run cleanup independently | Contention and duplicate work | Distributed lock or single coordinated job |
| Skipping dry runs | Bad cutoffs go unnoticed before deletion | Report eligible counts and require approval |
| Archiving after purging | Evidence lost if archive step fails | Archive durably first, then purge |
| Purging inbox on the same schedule as registry | Replays can trigger duplicate side effects | Size inbox retention to cover replay/redelivery windows |
| Lacking legal/incident holds | Deletes data needed for active investigations | Integrate holds into purge selection criteria |
| Lacking job observability | Cleanup stalls or fails silently | Metrics, logs, alerts, and runbooks |

## 17. Old record purging workflow

```mermaid
flowchart TD
    A[Read retention policy] --> B[Select completed publications before cutoff]
    B --> C[Exclude incident/legal holds]
    C --> D[Dry run and report eligible count]
    D --> E{Approved?}
    E -->|No| F[Make no data changes]
    E -->|Yes| G[Archive if required by policy]
    G --> H[Purge in bounded batches]
    H --> I[Reconcile deleted/archived counts]
    I --> J{Errors or mismatch?}
    J -->|Yes| K[Stop job and investigate]
    J -->|No| L[Record audit and metrics]
```

Purging old records must rely on explicit state checks and retention policies. Keep incomplete publications for recovery, select only completed publications past their retention period, exclude incident/legal holds, run dry runs, and delete in bounded batches. Use the registry API supported by your Spring Modulith version, keep registry retention separate from broker/outbox/inbox retention, and track outcomes through metrics and audits. The goal is to prune expired operational data while preserving retry, investigation, and replay capabilities throughout the system's committed support window.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html#_event_publication_registry)
- [Spring Modulith API — CompletedEventPublications](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/CompletedEventPublications.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
