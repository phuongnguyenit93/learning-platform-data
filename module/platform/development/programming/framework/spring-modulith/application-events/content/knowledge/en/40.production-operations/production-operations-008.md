# Incident Runbook

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, application events let Spring Modulith modules communicate via business events, reducing direct coupling and protecting business boundaries. In production, incidents can arise in publishers, transactions, listeners, the Event Publication Registry, brokers, consumers, databases, or external dependencies. An **incident runbook** is an ordered operational guide for assessing blast radius, protecting data, restoring event flow, and confirming the system has returned to a healthy state.

A runbook should tell on-call engineers what to inspect, which evidence to gather, which actions are safe, and what conditions permit proceeding. Never start by restarting every service, deleting backlogs, or resetting offsets before understanding the root cause. Those actions can obscure evidence, lose events, or create duplicate side effects.

## 1. Objectives and scope

This runbook applies to application event flows in Spring Modulith and broker integrations such as Kafka. Depending on the architecture, an application may use the Event Publication Registry for internal transactional listeners, an outbox/inbox for durable communication, Kafka for inter-service messaging, or a combination of mechanisms.

Operational objectives:

- Detect when publishers fail to emit events or transactions fail.
- Detect abnormal spikes in incomplete publications or stalled listeners.
- Identify stopped consumers, rising lag, continuous rebalances, or uncommitted offsets.
- Distinguish transient errors, data errors, contract errors, and valid business outcomes.
- Restore processing without dropping events or duplicating side effects.
- Preserve offsets, publication records, inbox/outbox entries, and dead-letter records.
- Record decisions, timestamps, operators, and outcomes for each action.

This runbook does not replace general infrastructure incident management, database disaster recovery, security procedures, or organizational incident communication workflows. When the root cause lies outside the event pipeline, hand off to the owning system's runbook while maintaining correlation links for end-to-end investigation.

## 2. Pre-incident preparation

A runbook is only useful when on-call responders already have required access and context. Before production, verify:

| Item | Required information |
| --- | --- |
| Service and module owners | Service names, modules, owning teams, and internal escalation channels. |
| Event catalog | Event types, schema versions, producers, consumers, and criticality levels. |
| Transaction flow | Publisher transactions, listener phases, listener transactions, and persistence boundaries. |
| Publication registry | How to inspect incomplete/completed publications for the active Spring Modulith version. |
| Broker topology | Clusters, topics, partitions, consumer groups, retry topics, and DLTs. |
| Database | Datasources, migration versions, inbox/outbox tables, and backup/PITR procedures. |
| Observability | Dashboards, alerts, log searches, traces, and metric labels. |
| Recovery procedures | How to resubmit publications, replay records, handle DLTs, and verify idempotency. |
| Operational permissions | Read permissions, consumer pause/resume permissions, and approval workflows for sensitive actions. |
| Business invariants | Data conditions that must hold after recovery (e.g., an order has at most one active reservation). |

Populate your organization's deployed runbook with actual environment values. Never assume topic names, registry tables, group IDs, endpoints, namespaces, or admin commands match between staging and production.

## 3. Severity classification

Classify severity by business impact, event scope, and backlog duration, not by exception count alone.

| Severity | Typical symptoms | Action |
| --- | --- | --- |
| SEV-1 | Lost or duplicated critical transactions; multiple business flows halted; widespread data inconsistency. | Trigger incident response immediately, freeze risky changes, preserve evidence, and coordinate relevant owners. |
| SEV-2 | A critical flow disrupted; backlog growing rapidly or breaching SLA; DLT surging noticeably. | Page relevant service/broker/database teams, isolate, and perform controlled recovery. |
| SEV-3 | One consumer or one event type failing with bounded scope; workaround exists or backlog stays within SLA. | Monitor, execute runbook, and set a remediation deadline. |
| SEV-4 | Isolated warning, self-recovering glitch, or low impact. | Log, check trends, and file follow-up prevention work if needed. |

Severity may be escalated if backlog keeps growing, retention is nearing expiry, events carry business deadlines, or failures cascade to other modules. Do not downgrade severity merely because metrics briefly return to normal; verify that backlogs, side effects, and data are consistent.

## 4. Initial response workflow

Upon receiving an alert or incident report, proceed in order:

1. Acknowledge the alert, start time, and affected services/modules.
2. Identify the relevant event types, producers, listeners, or consumer groups.
3. Assess affected event count, age of the oldest event, and business SLA.
4. Check deployments, configuration changes, schema migrations, or broker changes near onset time.
5. Collect `eventId`, `correlationId`, topic/partition/offset, publication identifiers, and exception categories.
6. Assess whether data loss, duplication, or indeterminate side effects are at risk.
7. Choose the smallest-scope, reversible mitigation action.
8. Record operator, timestamp, scope, and outcome.

Before running recovery actions, capture snapshots of metrics, log queries, offsets, and publication states. When pausing a consumer or disabling a publisher, document the exact scope and how to re-enable it. Avoid changing multiple components simultaneously unless necessary, as doing so obscures which action fixed the problem.

## 5. General diagnostic tree

~~~mermaid
flowchart TD
    A[Alert: abnormal event flow] --> B{Did publisher commit?}
    B -->|No| C[Inspect request, transaction, and database]
    B -->|Yes| D{Was publication/record created?}
    D -->|No| E[Inspect registry, outbox, or publish path]
    D -->|Yes| F{Did listener/consumer receive it?}
    F -->|No| G[Inspect broker, subscription, group, and ACLs]
    F -->|Yes| H{Did handler complete?}
    H -->|Yes| I[Reconcile side effects and business state]
    H -->|No| J[Classify exception and check dependencies]
    J --> K{Safe to retry?}
    K -->|Yes| L[Bounded recovery with idempotency]
    K -->|No or unclear| M[Quarantine, reconcile, or escalate]
    L --> N[Monitor backlog and verify recovery]
    C --> N
    E --> N
    G --> N
    I --> N
    M --> N
~~~

This diagram is a guiding framework. For an event with multiple listeners, each publication can have a distinct outcome; never conclude an entire event succeeded just because one listener succeeded.

## 6. Publisher or transaction incidents

**Symptoms:** Business creation APIs return errors, publishers fail to emit events, transactions roll back, or emitted event counts are abnormally low compared to committed business transactions.

**Inspect:**

- Request and transaction failure rates by service.
- Database availability, connection pools, lock waits, deadlocks, and transaction timeouts.
- Exceptions at `ApplicationEventPublisher` call sites.
- Whether events are published within the intended transaction boundary.
- Whether a synchronous listener is propagating exceptions back into the publisher.
- Code/config changes preventing event types or payloads from being created.

**Actions:**

1. If the database or a dependency is failing, restore the dependency using its respective runbook.
2. Verify whether the business transaction committed or rolled back.
3. If the transaction rolled back, confirm business data and publication records rolled back together as designed.
4. If the transaction committed but the event is missing from its expected store, inspect the publish path, registry, or outbox.
5. Emit compensating events only after verifying the original transaction committed and no equivalent event already exists.

Never re-emit events solely because a client hit an HTTP timeout. The request may have committed before the response was lost. Look up state by business key/idempotency key before retrying.

## 7. Event Publication Registry incidents

The Spring Modulith Event Publication Registry tracks publications to transactional listeners. Publications are typically registered inside the publishing transaction and marked completed when listeners succeed according to transaction semantics. Growing incomplete publications can indicate listener failures, mid-processing crashes, or unavailable dependencies.

**Symptoms:**

- Incomplete publications climbing continuously.
- A listener holding publications older than the SLA.
- Recovery/resubmission failing to shrink the backlog.
- Publication store database unreachable.
- After deployment, a listener no longer matches the event type or fails to instantiate.

**Inspect:**

- Identify the listener identifier and event type with incomplete publications.
- Check oldest publication age, inflow rate, and recovery attempts.
- Correlate listener logs by `eventId`/`correlationId`.
- Check the publication store database and transaction commits.
- Check whether listeners catch exceptions and swallow errors.
- Check class/package renames, event type changes, or configuration changes preventing listener registration.

**Actions:**

1. Fix the listener bug or restore the dependency first.
2. Verify handler idempotency and check side effects of pending publications.
3. Use the recovery/resubmission API supported by your deployed Spring Modulith version.
4. Test with a representative publication or small batch before recovering a large backlog.
5. Monitor completed publications and business side effects after recovery.

Never modify internal registry tables directly or delete incomplete publications just to lower metrics. Never assume the registry is an event store or tracks Kafka offsets; each mechanism has its own source of truth and recovery procedure.

## 8. Listener or handler incidents

**Symptoms:** Incomplete publications, exceptions in logs, stale projections, one event type failing while others succeed.

**Classify errors before retrying:**

| Error category | Example | Handling strategy |
| --- | --- | --- |
| Transient | Timeout, connection reset, temporarily unavailable database. | Retry with backoff and limit if idempotent. |
| Contract/data | Payload violates schema, missing required field, deserialization failure. | Stop automatic retries; quarantine/DLT and investigate producer contract. |
| Business | Insufficient stock, canceled order, invalid precondition. | Handle via domain branch and emit appropriate outcome event. |
| Contention | Optimistic lock conflict, deadlock. | Inspect transactions and apply bounded retry per policy. |
| Code bug | `NullPointerException`, broken invariant. | Preserve evidence, fix code, and avoid blind retries. |
| Indeterminate | Timeout after an external system may have executed a side effect. | Reconcile external state before resending or compensating. |

**Actions:**

1. Pull a representative failing `eventId` and identify the exact handler.
2. Inspect exception type, cause chain, failure category, and timestamp.
3. Verify which side effects the listener transaction committed.
4. Fix the dependency, data, or code depending on root cause.
5. Verify using a test event or small publication batch in an appropriate environment.
6. Recover in bounded batches while monitoring duplicates and failure rates.

Never catch exceptions and merely log them if the registry mechanism relies on failure propagation. If a handler returns normally after swallowing an error, the publication may be marked completed even though business work did not finish.

## 9. Kafka broker or consumer incidents

**Symptoms:** Consumers not receiving messages, inability to join consumer groups, unassigned partitions, climbing lag, uncommitted offsets, or continuous rebalances.

**Inspect:**

- Broker connectivity, broker health, and network latency.
- Authentication, topic ACLs, and consumer group permissions.
- Topic existence, partition counts, and leader availability.
- Consumer group state, member count, and partition assignments.
- Lag per partition and age of the oldest record.
- Consumer exceptions, deserializer failures, and commit errors.
- CPU, memory, thread pools, poll intervals, and record processing durations.

**Actions:**

1. If the broker or network is degraded, coordinate with the platform team to restore connectivity.
2. If ACLs are wrong, grant least-privilege permissions to the required principals and groups.
3. If consumers are overloaded, check processing time, pools, and partition assignments before scaling.
4. If rebalances loop continuously, check heartbeats, poll intervals, excessively slow record handlers, and unstable restarts.
5. If lag climbs due to a downstream dependency, consider throttling or pausing consumers per policy to prevent cascading errors.
6. After remediation, monitor commit progress and steady lag reduction.

Never reset offsets merely to zero out lag. Resets can skip unprocessed records or redeliver records that already caused side effects. Save current offsets and verify business state before any offset modification.

## 10. Retry topic and dead-letter topic incidents

**Symptoms:** Growing retry backlogs, messages cycling across multiple stages, DLT surging rapidly, or DLT consumers failing to process records.

**Inspect:**

- Which exceptions are driving retries.
- Whether retry stages, attempt counts, and backoffs match configuration.
- Whether retry topics have active consumers and assigned partitions.
- Whether DLT messages preserve original `eventId`, key, and metadata.
- Whether DLT publishers/consumers hit authorization, serialization, or broker errors.
- Whether permanent errors such as schema mismatches are retrying continuously.

**Actions:**

1. Separate retryable errors from non-retryable errors.
2. Fix the failing dependency or contract.
3. Halt automatic replays if events could cause duplicate side effects or corrupt data.
4. Preserve DLT records and metadata; define repair/replay steps per error type.
5. Replay a small batch after verifying idempotency.
6. Monitor DLT counts and retry backlogs afterward.

DLT placement does not mean an event was handled. It is a holding area for records needing investigation or intervention. Do not clear the DLT after deploying a code fix without a replay plan or an explicit business decision to discard records.

## 11. Database, outbox, or inbox incidents

**Symptoms:** Publishers cannot write publications/outbox records, listeners cannot persist inbox/projections, connection pools exhaust, or backlogs stay flat despite healthy brokers.

**Inspect:**

- Database connectivity and primary/replica health.
- Connection pool active/idle/waiting counts.
- Slow queries, lock waits, deadlocks, and transaction timeouts.
- Disk space, WAL/log growth, and replication lag.
- Whether migration/schema versions match deployed code.
- Unsent outbox records, inbox duplicates, and unique constraint violations.

**Actions:**

1. Recover the database per the database runbook and ensure primary/replica consistency.
2. Check schema/migrations before rolling back code.
3. Verify the outbox publisher resumes picking up unsent records once the database recovers.
4. Verify inbox/deduplication prevents re-applying already-processed events.
5. Never delete records to free disk space without verifying retention and business state.
6. Monitor connection pools, transaction latency, and backlogs after recovery.

If the database experiences write errors, never try to raise connection pool sizes unboundedly. Doing so worsens database overload. Tune concurrency and resolve the root cause within database capacity.

## 12. Gathering evidence for a specific event

Every investigation should begin from a stable identifier. Gather:

| Field | Used to |
| --- | --- |
| `eventId` | Trace the exact event across retries, DLT, and replays. |
| `correlationId`/`traceId` | Link steps across a business flow or request. |
| `eventType`/`schemaVersion` | Identify the active contract and parser. |
| Producer/service version | Identify the emitting code. |
| Listener/consumer group | Identify the receiving and processing component. |
| Topic/partition/offset | Locate the record on the broker. |
| Publication identifier/status | Look up internal registry state, if applicable. |
| `attemptCount`/`firstFailedAt` | Understand retry history and failure age. |
| Business key/aggregate version | Reconcile business state and event ordering. |
| Exception type/category | Select the appropriate handling policy. |

Never log full payloads if they contain sensitive data. Use `eventId` and metadata to query authorized stores. Preserve timestamps and time zones when comparing logs across services.

## 13. Safe actions vs. controlled actions

| Action | Control level | Conditions |
| --- | --- | --- |
| Reading dashboards, logs, and metrics | Low | Use appropriate read-only permissions. |
| Querying publications or consumer groups | Low | Read-only, no state changes. |
| Temporarily raising log levels | Medium | Scope narrowly, avoid logging payloads/secrets, set a revert time. |
| Pausing a consumer group | High | Assess backlog, retention, SLA, and obtain owner approval per policy. |
| Resubmitting publications | High | Verify listener idempotency and prior side effects. |
| Replaying DLT or Kafka records | High | Record offsets/records; verify `eventId`, key, ordering, and deduplication. |
| Resetting offsets | Very high | Requires checkpoints, replay plan, and assessment of committed data. |
| Deleting publication/inbox/outbox/DLT records | Very high | Only with approved decision and recovery evidence. |
| Rolling back schemas or restoring databases | Very high | Requires backups/PITR, compatibility plan, and database owner. |

Prefer read-only actions while isolating root cause. For actions that can lose or duplicate data, obtain scope sign-off from both business and technical owners beforehand.

## 14. Safe publication recovery and replay

Before resubmitting or replaying, answer four questions:

1. Is the event durably stored with a valid payload?
2. Did prior side effects already commit?
3. Is the handler idempotent on `eventId`/business key?
4. Will replaying affect ordering or aggregate versions?

Procedure:

- Export the list of `eventId`s and source positions.
- Classify errors and fix root causes first.
- Test with one representative event or a small batch.
- Execute recovery via supported APIs/tooling, never by directly editing internal tables.
- Verify side effects, publication status, offsets, and metrics.
- Scale up batch sizes once outcomes are valid and the backlog shrinks as expected.
- Halt immediately if duplicates, out-of-order states, or rising errors appear.

For rebuildable projections, consider rebuilding into an isolated store and switching traffic after verifying data parity. For external side effects like payments or shipments, check provider state and enforce idempotency keys before replaying.

## 15. Rolling back a release or configuration

When an incident starts right after a deployment:

1. Record the deployed release version, config revision, and executed migrations.
2. Halt rollout or toggle off feature flags emitting new events, if available.
3. Verify whether older code can read schemas/events already written by newer code.
4. If compatible, roll back the artifact per deployment procedures.
5. If incompatible, keep a bridge consumer or deploy a forward-fix; never force older code to parse incompatible newer payloads.
6. Preserve emitted events, offsets, publications, inbox/outbox entries, and DLT records.
7. Verify backlogs and business invariants after rollback.

Never automatically run down-migrations after new code has written data into new columns/schemas. If a migration risked data loss, use restore/PITR or a forward-fix; a down-migration that recreates empty columns will not recover lost data.

## 16. Escalation and coordination

Escalate to the appropriate team when needed:

| Symptom | Team to engage |
| --- | --- |
| Transaction, query, lock, or database unavailability | Database/platform team |
| Broker, partition, ACL, or consumer group failures | Messaging/platform team |
| Event schema, listener, or module boundary bugs | Producer/consumer module owners |
| Payment, shipment, or external service failures | Respective dependency owners |
| Data loss/duplication or uncertain side effects | Business owner, incident lead, and relevant engineering teams |
| Credential or suspicious access issues | Security/identity team |

When escalating, include severity, onset timestamp, sample `eventId`/`correlationId`, event type, producer/consumer versions, topic/group, backlog depth/age, actions already taken, and remaining risk. Never send secrets or sensitive payloads over unauthorized channels.

## 17. Recovery verification criteria

Do not close an incident merely because alerts cleared. Verify:

- Publishers emit events consistent with committed transactions.
- Listeners/consumers process within SLA.
- Incomplete publications return to normal or have an approved exception list.
- Consumer lag and record ages decrease steadily.
- Retry topics and DLTs stop growing abnormally.
- Outbox/inbox states and offsets accurately reflect progress.
- Side effects are neither duplicated nor missing.
- Projections and business data satisfy invariants.
- Error rates, latency, dependencies, and health checks return within acceptable thresholds.
- No temporary consumer pauses, feature flags, or elevated log levels were left behind.

Maintain heightened observation for a period appropriate to traffic and SLA. If a backlog will take hours to drain completely, close the active bridge only with a monitoring plan and clear owner for the remaining tail.

## 18. Post-incident review

After recovery, document:

- Timeline from initial alert to full recovery.
- Scope of affected events, modules, tenants, and business workflows.
- Root cause and contributing factors that amplified the incident.
- Which events were retried, routed to DLT, replayed, or compensated.
- Which data was recovered or reconciled.
- Which actions helped and which introduced additional risk.
- Missing or late-firing alerts and runbook gaps.
- Action items with owners and deadlines.

Never write simply "consumer failed" or "Kafka slow." Specify concrete causality—for example, dependency timeouts rolled back listeners, incomplete publications climbed, retry consumers lacked capacity, and lag breached SLA. If root cause remains unconfirmed, state hypotheses and remaining investigation tasks clearly.

## 19. Runbook drills

Runbooks should be rehearsed periodically in staging or controlled game days:

| Drill scenario | Expected outcome |
| --- | --- |
| Stop a listener | Incomplete publications or consumer lag detected and recovered. |
| Inject dependency timeout | Bounded retries without duplicate side effects. |
| Send malformed-schema payload | Record quarantined/routed to DLT with investigation metadata. |
| Simulate brief broker disconnect | Publisher/consumer recover per policy with zero lost records. |
| Database read/write failure | Committed vs. rolled-back transactions identified and recovered properly. |
| DLT surge | Errors isolated, unsafe replays halted, controlled remediation executed. |
| Duplicate delivery | Inbox/idempotency blocks duplicate business side effects. |
| Release rollback | Legacy code compatibility verified or bridge/forward-fix activated. |

After each drill, update the runbook with real findings: time to detect, time to recover, exact commands/tools used, missing permissions, and confusing steps. Document only commands verified in the target environment; never copy production commands as if they work unchanged across every cluster.

## 20. Incident record template

Use the following template in incident tickets or incident management tools:

~~~text
Incident ID:
Severity:
Service / Module:
Start time / Timezone:
Detected by:
Producer version:
Consumer / Listener:
Event type / Schema version:
Event ID / Correlation ID:
Topic / Partition / Offset:
Publication status / Consumer group:
Backlog count / Oldest age:
DLT count:
Business impact:
Suspected cause:
Evidence links:
Actions taken (who / when / scope):
Replay / Resubmit / Compensation details:
Data reconciliation result:
Current risk:
Recovery criteria:
Next update / Owner:
Post-incident actions:
~~~

This template lets the incoming shift continue investigating without reconstructing history from scratch. Always record timezone, units, environment, and scope to prevent confusion across dashboards.

## 21. Quick on-call checklist

- Determine severity and business impact.
- Locate `eventId`, `correlationId`, event type, and producer/consumer versions.
- Check whether the publisher transaction committed or rolled back.
- Check the publication registry, outbox, or broker records.
- Check listeners, consumer groups, partitions, offsets, and lag.
- Classify exceptions before retrying.
- Preserve publications, inbox, outbox, DLT, and offsets.
- Verify side effects and idempotency before resubmitting/replaying.
- Use small, observable, reversible steps.
- Escalate to proper owners whenever data loss or duplication is possible.
- Verify business invariants and backlog levels after recovery.
- Record timeline, decisions, and follow-up actions.

An incident runbook helps operations handle event pipelines using evidence while respecting transaction, publication, broker, and business boundaries. When incidents are triaged systematically, data and offsets are preserved, recovery preserves idempotency, and outcomes are verified against business invariants, systems can recover cleanly without losing events or introducing unintended side effects.
