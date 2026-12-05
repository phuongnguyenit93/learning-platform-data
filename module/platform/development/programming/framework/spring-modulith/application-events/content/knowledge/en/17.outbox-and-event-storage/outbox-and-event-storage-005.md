# Deleting or Archiving History

In the SPRING_MODULITH_APPLICATION_EVENTS module, application events help Spring Modulith modules communicate via events, reducing direct dependencies and maintaining clear business boundaries. The Event Publication Registry stores event delivery status to listeners so the application can tell whether a publication is completed or still incomplete. As the system runs over time, the number of these records grows; therefore, you must decide which records can be deleted, which should be retained, and which history must be moved to a separate store.

The key principle is to choose policies based on the data's purpose. Operational history used for recovering event delivery has a different lifecycle from business history used for auditing or lookup.

## 1. Distinguishing Event Delivery History from Business History

| Data type | Purpose | Appropriate policy |
| --- | --- | --- |
| Event Publication Registry | Track event publications to each listener target; identify whether a publication is completed or still incomplete to support recovery | Retain incomplete publications; retain completed publications for an operational window and then delete them |
| Audit log or business history store | Answer who did what, at what time, and how the business entity changed | Retain according to business, audit, regulatory, and data protection requirements |
| Event store for replay | Store events with identifiers and schema versions to rebuild state or replay through a controlled workflow | Manage as a separate data store with versioning, access control, and explicit retention policies |

The Event Publication Registry is a reliability-tracking mechanism for event delivery. An event may be sent to multiple listeners, and each publication target needs its corresponding processing state. When a listener succeeds, the publication is marked completed. If a listener fails or the process stops partway through, incomplete publications can be used for inspection and resubmission.

The registry should not be treated as a business audit ledger or a long-term event store. Its purpose is to track event delivery and processing. Records may be deleted per retention policies; payload structures may also change as the application upgrades. If the business needs multi-year change history or controlled replay, store that data in a dedicated model.

## 2. Deciding When to Delete and When to Keep

Include only completed publications in cleanup scope. Incomplete publications must be kept until the listener succeeds or the operations team explicitly resolves the root cause. Do not manually mark publications completed just to clean up the table, because doing so can hide an unprocessed event.

Retention duration for completed publications should exceed the time the operations team typically needs to investigate incidents. Consider error detection time, service recovery time, user support timelines, and reconciliation requirements. For example, 30 days can be a starting point for one system, though it is not a universal default suitable for every business domain.

| Status | Condition | Action |
| --- | --- | --- |
| Completed, within retention | Listener processed successfully and record is still inside the investigation window | Keep in the registry |
| Completed, past retention | No longer needed for recovery or investigation from the registry | Delete; if long-term trail is required, archive appropriate records to a separate history store first |
| Incomplete | Listener failed, has not run, or application stopped before completion was recorded | Keep, monitor record age, retry, or investigate |
| Long-term audit or replay required | Business requirement independent of event delivery lifecycle | Store in a separate audit log or event store; do not depend on registry retention |

Before setting retention, answer three questions:

1. How long does the operations team need to inspect completed publications for incident investigation?
2. When a listener stays down longer than expected, what is the retry and manual remediation window?
3. Is there a requirement to store payloads or metadata for auditing, reconciliation, or replay?

If the third answer is yes, explicitly define which fields must be retained. Do not copy entire payloads by habit if only event ID, event type, timestamp, listener target, and processing outcome are needed. Payloads may contain personal data or sensitive business information.

## 3. Cleaning Up Completed Publications with Spring Modulith

Spring Modulith provides EventPublicationRegistry to manage publication lifecycles. You can schedule periodic cleanup and invoke the method to delete completed publications older than a given duration. The example below illustrates a daily job; retention is configured per environment:

~~~java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.modulith.events.EventPublicationRegistry;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
class CompletedPublicationCleanup {

    private final EventPublicationRegistry registry;
    private final Duration retention;

    CompletedPublicationCleanup(
            EventPublicationRegistry registry,
            @Value("${app.events.retention.completed-publications:30d}")
            Duration retention) {
        this.registry = registry;
        this.retention = retention;
    }

    @Scheduled(cron = "${app.events.cleanup-cron:0 0 3 * * *}")
    void clean() {
        registry.deleteCompletedPublicationsOlderThan(retention);
    }
}
~~~

Configuration example:

~~~yaml
app:
  events:
    retention:
      completed-publications: 30d
    cleanup-cron: '0 0 3 * * *'
~~~

The application must enable scheduling via appropriate configuration, such as @EnableScheduling. In a multi-instance environment, each instance may trigger the same schedule. If the job is expensive or requires only one instance running at a time, use distributed locking or leader election suited to your infrastructure.

The registry's deletion method is designed for completed publications. Avoid writing direct SQL DELETE statements against the publication storage table because raw SQL can bypass state rules or persistence provider implementation details. Use the API provided by your application's Spring Modulith version.

## 4. Archiving History Before Deletion

When long-term audit trails are required, build an independent archive step prior to the purge job:

1. Identify the storage purpose: auditing, reconciliation, operational analytics, or replay. Each purpose requires different field sets and retention periods.
2. Select stable metadata, such as event ID, event type, timestamp of occurrence, publication target, completion timestamp, correlation ID, and processing outcome. Store payloads only for a specific reason.
3. Write the data to a separate store with appropriate access controls, encryption, and retention limits.
4. Verify record counts, identifiers, and readability of archived data.
5. Only after archiving succeeds should the retention job be allowed to delete the corresponding publications from the registry.

Archiving metadata does not automatically enable replay. If events must be replayed, the archive must retain decodable payloads, event identifiers, schema versions, and a controlled replay workflow. Re-invoked listeners must be idempotent or have deduplication safeguards, since replay can cause the same business operation to be delivered to a listener multiple times.

For audit logs, model events in business language. For instance, instead of merely recording that a listener completed, an audit record should describe the business action such as an order being confirmed, the actor, and the affected entity. This keeps history meaningful even if internal event structures or listener lists change.

## 5. Observability and Exception Handling

Cleanup is an operational job and should be observed like any other background task. Monitor at a minimum:

- Count of incomplete publications and age of the oldest incomplete publication.
- Count of completed publications retained in the registry and storage volume.
- Timestamp of the last cleanup run, success/failure status, and execution duration.
- Count of archived or deleted records, if the storage layer exposes these metrics.
- Errors during archiving or cleanup, so purging can halt for investigation.

Alert when incomplete publications exceed age thresholds aligned with processing SLAs. When cleanup fails, preserve data intact and retry after resolving the root cause. Logs should prioritize event ID, event type, target, and correlation ID; avoid logging full payloads since they may expose sensitive data.

## 6. Pitfalls to Avoid

- Deleting all old publications by publication date without checking completion status.
- Shortening retention below the time needed to detect, retry, and investigate incidents.
- Marking unprocessed publications as completed solely to reduce row counts.
- Using the Event Publication Registry as a long-term audit history source.
- Deleting publications before verifying that archive copies were written and read back successfully.
- Replaying from an archive without verifying schema versions and listener idempotency.

## Conclusion

Keep incomplete publications until processing finishes; keep completed publications long enough for operational needs and then clean them up per retention policy. When long-term history is needed, archive necessary business data into a separate store before deleting. This separation lets the Event Publication Registry continue serving reliable event delivery while ensuring auditing, reconciliation, and replay requirements have an appropriate storage home.
