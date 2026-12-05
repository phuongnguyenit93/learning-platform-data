# Zero-Downtime Deployment

Zero-downtime deployment is the practice of rolling out a new version of an application to production while keeping request handling and application event processing running smoothly. For Spring Modulith systems, a rollout must also ensure events continue to be emitted, publications are tracked, listeners handle both old and new events, consumers do not lose offsets, and co-existing instances do not interpret the same contract in conflicting ways.

You cannot rely on platform rolling deployments alone to achieve this. Applications must maintain cross-version compatibility during transition windows, databases need multi-step migrations, events must tolerate safe reprocessing, and shutdown procedures must allow in-flight work to finish or remain recoverable afterward.

## 1. Objectives and scope of zero-downtime deployment

A deployment counts as zero-downtime when users and integrated systems continue receiving service within defined SLO/SLA bounds. That does not mean zero errors across every request or instantaneous processing of every event. Practical objectives include:

- Never losing committed business data.
- Never losing application events or broker-confirmed messages.
- Preventing consumers from processing an event under an incompatible contract.
- Preserving recoverability if an instance terminates mid-processing.
- Limiting error bursts, latency spikes, and backlogs during rollout.
- Retaining the ability to halt a rollout or roll back when metrics breach thresholds.
- Maintaining observability from producer through listener and consumer.

Distinguish two layers:

| Layer | What must be maintained |
|---|---|
| Application availability | Instances continue serving requests, health checks, and required dependencies |
| Event continuity | Publications, broker records, offsets, retry state, and listener processing continue accurately |

An API returning HTTP 200 does not prove the event pipeline is healthy. Conversely, a few minutes of elevated consumer lag can be acceptable if events remain durably stored, the backlog can catch up, and SLAs permit it.

## 2. Choosing a deployment strategy

Common strategies have distinct characteristics:

| Strategy | How it works | Suitable when |
|---|---|---|
| Rolling deployment | Replaces old instance groups incrementally with new ones | Application is stateless and both versions are compatible during overlap |
| Blue-green | Provisions a new environment, validates it, then switches traffic | Rapid traffic cutover is needed and two environments can coexist |
| Canary | Shifts a subset of traffic or workload to the new version first | You want to limit blast radius and observe real behavior |
| Recreate | Stops the old version before starting the new version | A maintenance window exists or two versions cannot coexist |

Rolling deployment is usually the simplest option for multi-instance Spring Boot applications, but is only safe if old and new versions can read/write the database and process events concurrently during the overlap window.

Blue-green enables fast traffic cutover, yet does not automatically resolve conflicts when both environments consume the same topic or run scheduled workers. Explicitly decide which environment may produce and consume events before and after cutover.

Canary rollouts require intentional workload splitting. If both old and new versions receive events simultaneously, ensure they do not trigger duplicate side effects or update projections with conflicting semantics. HTTP traffic canarying does not automatically equate to consumer-group canarying.

## 3. Verifying compatibility between old and new versions

During a rolling deployment, two versions run concurrently. Every change must therefore be evaluated across all pairs:

- Old producer with new consumer.
- New producer with old consumer.
- Old listener with existing events in the publication registry.
- New consumer with older messages still in Kafka retention.
- New application with an expanded database schema.
- Old application with a migrated—but not yet contracted—database schema.

Before rolling out, build a compatibility matrix:

| Component | Old version | New version | Condition |
|---|---|---|---|
| Producer | Emits v1 events | Emits v1 or compatible v2 | Never force old consumers to parse unsupported payloads |
| Consumer | Reads v1 | Reads v1 and v2 | New consumer must handle older lingering data |
| Database | Uses old columns | Can read/write old and new columns | Do not drop old columns during overlap |
| Projection | Current schema | Expanded schema | Handlers carry version guards or explicit migrations |
| Retry/replay | Has pending events | Can process old events | Preserve event IDs and required upcasters |

If an overlap compatibility window cannot be established, do not roll out directly via rolling deployment. Use a new topic/schema version, migrate consumers intentionally, or schedule a controlled maintenance window.

## 4. Expand-migrate-contract for databases

Database migrations are one of the most common reasons an old version cannot coexist with a new version. Never drop or rename a column in the same deployment where new code begins using the new name.

Use a three-phase strategy:

1. **Expand:** add new columns, tables, or indexes while old code continues running normally.
2. **Migrate:** deploy code capable of reading/writing both old and new structures, backfill data, and verify results.
3. **Contract:** only after all old instances have stopped and no consumers depend on old structures, drop the legacy structures.

Example renaming `customer_name` to `customer_display_name`:

~~~text
Release A — Expand
- Add nullable customer_display_name.
- Old code continues using customer_name.

Release B — Migrate
- New code reads customer_display_name, falling back to customer_name.
- Dual-write both columns during the transition period.
- Backfill legacy rows in batches.
- Measure remaining rows missing the new value.

Release C — Contract
- Confirm all instances and jobs use the new column.
- Stop writing customer_name.
- After the rollback window closes, drop the old column.
~~~

Backfills require checkpoints, batch limits, and resumability after errors. Never run a massive single transaction on a large table if it holds long locks or disrupts production workloads.

Large indexes may need online/concurrent creation depending on the database engine. Exact syntax and constraints depend on the DBMS; test migration behavior against production-equivalent database engines.

## 5. Multi-step event contract migration

Already-published events may still sit in Kafka, archives, or incomplete publications. Changing a Java class does not rewrite historical events.

When adding fields, typically deploy tolerant consumers first before emitting the new fields. When renaming fields or changing data types, introduce the new field while keeping the old field populated throughout the transition period.

Example:

~~~json
{
  "eventId": "event-123",
  "schemaVersion": 2,
  "orderId": "order-456",
  "totalAmountMinor": 125000,
  "totalAmount": "1250.00",
  "currency": "VND"
}
~~~

During the migration window:

- New consumers read both old and new payloads.
- New producers may emit both old and new fields.
- Old consumers continue recognizing the old fields.
- Metrics track how often consumers fall back to legacy fields.
- Drop old fields only after every consumer has migrated and the replay window has closed.

For breaking changes, introduce a new event type or versioned topic. Dual-publishing must preserve a stable event identity if needed so downstream consumers do not treat two emissions as two separate business facts.

## 6. Producer and consumer rollout ordering

Rollout order must follow compatibility constraints:

| Change | Recommended order |
|---|---|
| Add optional field | Deploy tolerant consumer first, then producer emits field |
| Rename field | Consumer dual-reads first, then producer dual-writes |
| Deprecate old field | Verify consumers no longer read it, stop writing it, finally remove |
| Add enum value | Consumer handles unknown/new values before producer emits them |
| Incompatible topic/schema | Deploy new consumer ready first, then cut over producer |
| Semantics change | Publish new contract, roll out versioned consumers, plan replay handling |

Never deploy a new producer before knowing how old consumers react to the new payload. Infrequently running consumers may still read older events when restarted; factor replay jobs, analytics pipelines, and batch consumers into the rollout sequence.

For internal Spring Modulith events, listeners belong to the same artifact, yet old and new instances still coexist during a rolling deployment. Events emitted by a new instance might be picked up by listeners on an old instance if the architecture and registry permit it. Listeners must therefore stay event-compatible across the overlap window.

## 7. Safe deployment of Spring Modulith listeners

Internal listeners must handle events emitted before the deployment. When modifying signatures or semantics:

- Keep legacy listeners active until pending publications for the old contract finish.
- If event classes change incompatibly, use adapters/upcasters or support old and new versions simultaneously.
- Keep idempotency keys stable across retries and resubmissions.
- Avoid arbitrarily renaming handlers/listeners while incomplete publications still await recovery.
- Verify transaction semantics and executors used by listeners.
- Never mark an event successful merely upon placing it into an in-memory queue.

Listeners can delegate work to services cleanly:

~~~java
@Component
class OrderPaidListener {

    private final OrderProjectionService projectionService;

    OrderPaidListener(OrderProjectionService projectionService) {
        this.projectionService = projectionService;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        projectionService.apply(event);
    }
}
~~~

During a rollout, the new service version must understand events produced by the old version. If projection schemas change, use expand migrations and version guards so stale events cannot overwrite newer state.

## 8. Event Publication Registry and pending publications

The Spring Modulith Event Publication Registry tracks publications of application events to listeners along with completed or incomplete state. When deploying a new version, check incomplete publications before altering listener contracts.

A safe workflow:

1. Monitor counts and ages of incomplete publications before deploying.
2. Identify any listeners with persistent backlogs or errors.
3. Deploy a new version capable of processing legacy events.
4. Preserve registry persistence across restarts/deployments.
5. After deployment, monitor newly created publications and resubmitted publications.
6. Remove support for reading legacy events only after confirming zero pending publications remain.

The registry aids recovery of incomplete publications, but is not an event store holding complete business history. Do not rely on the registry to replay every completed event from the beginning.

If multiple application versions share the same registry database, verify listener configuration and publication matching behavior for the exact Spring Modulith version running. Never assume every handler change or deployment topology stays automatically compatible.

## 9. Rolling deployments with Kafka consumers

Kafka consumers undergo rebalances when old instances stop and new instances join the group. This is normal, though it can briefly raise latency or cause records to be redelivered.

To minimize impact:

- Configure a shutdown grace period long enough to finish in-flight records.
- Stop polling for new work once an instance begins shutting down.
- Commit or roll back active transactions before exiting.
- Commit offsets only after durable processing or handoff completes.
- Enforce idempotency to tolerate redelivery.
- Monitor rebalances, consumer lag, and processing latency.
- Ensure the new version can read every schema still within topic retention.

Never commit offsets before database commits unless an equivalent atomic mechanism guarantees safety; if a process crashes after committing offsets but before writing to the database, records can be lost from processing. Under at-least-once semantics, expect redelivery and guard side effects using an inbox or unique keys.

When using retry topics or dead-letter topics, ensure new consumers preserve source metadata, event IDs, and required ordering semantics.

## 10. Graceful shutdown and draining

When an instance receives a termination signal, it must stop accepting new work and let in-flight work complete within the allowed window.

A general sequence:

~~~text
Instance receives termination signal
              |
              v
Mark instance unready
              |
              v
Stop accepting new HTTP traffic
              |
              v
Pause/stop new event consumption
              |
              v
Wait for in-flight handlers
              |
        +-----+------+
        |            |
     Completed    Deadline reached
        |            |
        v            v
 Commit/ack       Rollback or leave
 safely           work recoverable
        |            |
        +-----+------+
              |
              v
Close connections and exit
~~~

Readiness should transition to unready before the process exits. Liveness and readiness serve distinct purposes; never mark liveness failed simply because an instance is draining, or the orchestrator may force-kill and restart it prematurely.

If handlers cannot finish before the deadline, transactions must roll back or messages must remain unacknowledged so the broker redelivers them. Never add a shutdown hook that marks in-flight events successful merely to shorten shutdown duration.

Graceful shutdown timeouts must align with the platform's termination grace period, load balancer timeouts, and maximum consumer processing durations.

## 11. Blue-green and canary for event consumers

Blue-green deployments must clarify which environment owns the consumer group. If both blue and green share one group ID, Kafka splits partitions across the two environments—which may be undesirable if you want to validate green independently before cutover.

If green uses a separate group ID for testing, green could re-read the entire history or create duplicate side effects. Choose one of these approaches:

- Run green in read-only shadow mode without executing side effects.
- Test against dedicated topics or isolated test data.
- Switch consumption ownership only after green passes readiness checks.
- Use a separate consumer group with explicit checkpoints and cutover rules.
- Run dual processing with deduplication and compare outputs if supported by the architecture.

Consumer canaries require intentional partition or subscription splitting. Never allow two versions to write into the same projection using differing computation logic without generation/version isolation.

## 12. Transactional outbox and write boundaries

When an application both writes business data and emits events to a broker, avoid states where the database commits without sending the message, or where a message is sent even though the business transaction rolled back.

A transactional outbox writes business state and an outbox record within the same database transaction. A worker or CDC publisher delivers outbox records to the broker afterward.

~~~text
Business transaction
      |
      +---- Update business tables
      |
      +---- Insert outbox record
                  |
                  v
               Commit
                  |
                  v
        Outbox publisher / CDC
                  |
                  v
               Broker
~~~

An outbox keeps the intent to publish durable across restarts. Publishers may still resend if unsure whether the broker received a record before crashing. Consumers need idempotency to handle redelivery.

Spring Modulith provides the Event Publication Registry for publications to listeners; when using externalization adapters, understand the exact transaction and acknowledgement semantics of that integration. Never assume the registry and a transactional outbox behave identically.

During rollouts, never modify outbox schemas or payloads in a single breaking step that disrupts running publisher workers. Use expand-migrate-contract and preserve readability of legacy records.

## 13. Health checks and readiness for event pipelines

Health endpoints should reflect service availability and event processing health at an appropriate granularity. Useful signals include:

- Database readiness and writability for registry/inbox tables.
- Broker connectivity when the service must publish or consume.
- Valid consumer group partition assignments.
- Consumer lag within operational thresholds.
- Incomplete publications not climbing abnormally.
- Outbox/inbox backlogs within bounds.
- Durable writability for retry/DLT targets.
- Critical dependencies not stuck in prolonged circuit-open states.

Do not automatically turn every downstream glitch into a readiness failure. If the broker is temporarily unreachable yet the application can still accept requests and durably write outbox records, serving within backlog limits may be preferable. Conversely, if the application cannot persist business data or event intent, evaluate readiness based on SLA and data-loss risk.

Separating core application health from individual pipeline health helps operators decide whether to pull an instance from traffic, pause consumers, or simply alert on dependencies.

## 14. Observing during and after rollout

Capture a pre-deploy baseline and compare metrics throughout the rollout:

| Metric | What to watch |
|---|---|
| HTTP error rate | Rising request errors or timeouts |
| Request latency | p95/p99 compared to baseline |
| Instance readiness | Ready instance count and drain duration |
| Event publish failures | Failures emitting events or in outbox publishers |
| Incomplete publications | Count and age of incomplete publications |
| Consumer lag | Backlog by topic, partition, and group |
| Event processing latency | Duration from publish to completion |
| Retry/DLT counts | Repeated failures or poison events |
| Database pools/locks | Connection saturation, lock waits, and deadlocks |
| Rebalance count | Consumer group churn |

Logs should include release version, instance ID, event ID, listener/consumer ID, correlation ID, and trace ID where appropriate. Never use high-cardinality IDs as metric labels.

Define rollout stop thresholds before starting—for example: error rate crossing threshold, publication age breaching SLA, stalled consumer lag, sudden DLT spikes, or saturated database connection pools. Exact thresholds must come from your system's baseline and SLOs.

## 15. Rolling back when the new version has issues

Rolling back a binary does not undo database migrations, already-emitted events, or messages already written to brokers. Design rollback procedures before deploying.

A safe rollback typically involves:

1. Halting the rollout while keeping healthy instances running.
2. Shifting traffic or consumer assignments back to the compatible version.
3. Retaining newly expanded schemas if the older binary still runs cleanly on them.
4. Identifying newly emitted events and verifying whether older consumers can read them.
5. Preserving pending events and offsets so the restored version can pick up processing.
6. Pausing producers or consumers per policy if needed to prevent generating more incompatible data.
7. Reconciling projections and business state after rollback.
8. Contracting database/schemas only after the rollback window closes.

If newly emitted events are incompatible with the older version, do not simply redeploy the old binary. You may need a forward-fix, conversion adapter, or intermediate compatibility consumer. Never delete emitted messages just to make an older version work.

## 16. Deployment runbook

A deployment runbook can be organized into four phases:

**Before deployment**

- Confirm producer/consumer version compatibility.
- Verify database schemas have been expanded.
- Check incomplete publications, outbox/inbox, and consumer lag.
- Confirm backups, rollback plan, and on-call coverage.
- Record baseline metrics and stop thresholds.

**During deployment**

- Execute the chosen rolling, canary, or blue-green strategy.
- Monitor readiness and graceful shutdown behavior.
- Verify new instances start cleanly and connect to dependencies.
- Watch event publishing, listener failures, rebalances, and lag.
- Never run schema contractions during the overlap window.

**After deployment**

- Verify request handling and event pipelines operate normally.
- Confirm pending publications and backlogs are draining.
- Check DLTs, retries, and deserialization errors.
- Compare metrics against baseline.
- Confirm consumer versions rolled over completely.

**After stabilization window**

- Stop dual-writes/dual-reads once conditions are met.
- Run contract migrations and clean up legacy structures.
- Revoke unused ACLs, topics, or compatibility code.
- Update runbooks, event catalog, and release records.

## 17. Testing before production deployment

Tests must simulate old and new versions running side by side:

1. Old producer emits events; new consumer reads them.
2. New producer emits events; old consumer handles them during compatibility window.
3. Expanded database schema supports both old and new binaries.
4. Backfill runs in batches while live requests and events keep flowing.
5. Listener fails before commit and publications remain recoverable.
6. Process terminates mid-handler and event redelivers without duplicate side effects.
7. Kafka consumer rebalances cleanly during rolling deployment.
8. New consumer processes older events still within retention.
9. Retry/DLT continues operating when brokers or dependencies fail.
10. Rolled-back binary still works against the expanded database schema.
11. Readiness and graceful shutdown accurately reflect draining state.
12. Canary creates no duplicate side effects alongside stable instances.

Use integration tests with real databases and brokers to verify offsets, transactions, publication registry, and idempotency. Unit tests alone cannot prove multi-instance rollout behavior.

## 18. Common causes of deployment outages

| Cause | Consequence | Mitigation |
|---|---|---|
| Dropping columns before old instances stop | Old binaries fail queries | Expand-migrate-contract |
| Producer emits new schema too early | Old consumers fail deserialization | Roll out tolerant consumers first |
| Killing processes while handlers run | Redeliveries or incomplete processing | Graceful draining and idempotency |
| Committing offsets before database writes | Lost side effects on crash | Commit after durable processing/handoff |
| Two versions processing the same event | Duplicate side effects or projection conflicts | Consumer ownership, inbox, and version guards |
| Unintentionally sharing group ID across blue/green | Unplanned partition splitting | Explicit group and cutover design |
| Unbounded retries | Backlog and dependency load surge | Backoff, max attempts, and quarantine |
| Rolling back code without checking emitted events | Old consumers cannot parse new messages | Contract compatibility and forward-fix plan |

## 19. Zero-downtime deployment checklist

Before starting a rollout, verify:

- Deployment strategy (rolling, blue-green, or canary) fits the topology.
- Both versions can coexist throughout the transition window.
- Database migrations follow expand-migrate-contract.
- Event contracts are compatible or versioned/topic-migrated.
- New consumers read legacy events and old consumers are not forced to parse unsupported payloads.
- Internal listeners and externalized consumers have a plan for pending publications.
- Kafka consumers implement graceful shutdown, proper offset policies, and idempotency.
- Consumer group/partition ownership in blue-green or canary setups is explicit.
- Outbox/inbox/registry persistence survives restarts.
- Readiness, liveness, and drain behavior are properly configured.
- Metrics, baselines, alerts, and rollout stop thresholds are in place.
- Rollback does not rely on reversing data or deleting emitted events.
- Mixed-version coexistence and restart/rebalance tests have passed.
- Schema contractions and legacy cleanup wait until after the compatibility window closes.

Zero-downtime deployment for Spring Modulith systems requires coordinating application, database, and event pipeline lifecycles. By maintaining cross-version compatibility, executing multi-phase migrations, draining listeners/consumers cleanly, and keeping publications and messages recoverable, operations teams can release new versions into production without disrupting business flows.
