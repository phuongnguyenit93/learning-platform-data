# Rolling Back Consumers Without Losing the Ability to Process Already-Created Messages

## 1. Why is rolling back a consumer different from rolling back a typical API?

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observability, data compatibility assurance, and rollbacks on Kubernetes or cloud platforms. In queue and background job systems, producers and consumers deploy independently. A consumer can roll back to an older version while queues still hold messages emitted by a new producer.

Here lies the critical distinction: **rolling back a consumer binary does not revert the message broker to a prior state**. Already-published messages remain in queues, logs, or dead-letter queues; in-flight messages may remain unacked/uncommitted; committed offsets do not automatically rewind. If consumer N cannot parse payloads or semantics emitted by producer N+1, rolling back the consumer can strand backlogs, trigger endless retries, or wrongly drop messages.

For example, producer N+1 adds enum `AWAITING_PAYMENT` to event `OrderUpdated`. Consumer N knows only `PENDING`, `PAID`, and `FAILED`. When consumer N+1 fails and the team rolls back to N, new messages still sit in the queue. Consumer N may crash deserializing, push messages to the DLQ, or misprocess states. Stopping the new consumer and starting the old one does not fix compatibility for already-created messages.

After this lesson, you can:

- Distinguish rolling back consumer code from reverting message state and processing progress.
- Build producer/consumer compatibility matrices for messages already sitting in queues.
- Preserve messages, offsets/acks, ordering, and processing state when stopping or swapping consumers.
- Design backward-compatible, idempotent, replayable consumers.
- Establish safe rollback, pausing, retry, DLQ, and backlog recovery workflows.
- Test scenarios where consumer N processes messages created by producer N+1.

## 2. Three independent states to protect

During consumer rollbacks, treat the system as three separate state layers:

1. **Code version:** whether consumers run binary N or N+1, active feature flags, and which workers pull messages.
2. **Broker state:** pending messages, in-flight/delivered messages, acks/commits, retries, offsets, partition assignments, and DLQs.
3. **Business state:** whether databases updated, external side effects fired, downstream events emitted, and idempotency markers saved.

Rolling back code alters only the first layer. Brokers and databases do not automatically roll back. Before reverting consumers to N, determine which messages N+1 produced, which are in flight, and which side effects already occurred.

```mermaid
flowchart TD
    P[Producer N / N+1] -->|Publish| B[(Broker / Queue / Log)]
    B -->|Deliver| C[Consumer N+1]
    C -->|Commit / Ack| B
    C -->|Write / side effect| D[(Database / external service)]
    R[Roll back code to N] --> C2[Consumer N]
    B -->|Existing messages remain| C2
    C2 -->|Must understand schema and semantics| D
```

A safe rollback ensures zero messages are dropped, none are confirmed before durable persistence, and a compatible consumer remains able to read them. Furthermore, reprocessing messages must never create out-of-policy duplicate side effects.

## 3. Distinguishing delivery, acknowledgement, and processing progress

Brokers differ mechanically, though shared concepts apply:

- **Ready/pending:** published messages not yet processed by consumers.
- **In-flight/unacked:** messages delivered by the broker without final acknowledgement yet.
- **Ack:** consumer confirms message processing per broker semantics.
- **Offset/commit:** in log brokers like Kafka, consumers store processed positions; offsets track reading progress, not the messages themselves.
- **Retry:** messages redelivered after failure or per retry policy.
- **Dead-letter queue (DLQ):** storage for messages unprocessable under policy after retry limits or specific conditions.
- **Replay:** reprocessing messages from queues, logs, archives, or DLQs.

Avoid using "ack" and "commit offset" as if all brokers share identical semantics. RabbitMQ typically acknowledges individual deliveries; Kafka tracks partition offsets. Managed queues often use visibility timeouts or receipt handles. Runbooks must match your exact broker and client library.

### 3.1. Acking/committing too early loses processing

If consumers confirm messages before writing databases or finishing durable side effects, crashes between ack and completion lose work. The broker treats the message as done and never redelivers; business actions vanish.

Under at-least-once semantics, confirm only after successful processing and durable state persistence. Crashing after DB write but before ack/commit risks redelivery; hence consumers must be idempotent or use inbox/deduplication to prevent duplicate processing.

### 3.2. Committing offsets too late also has consequences

Finishing work without committing offsets/acks causes messages to redeliver on restarts or rebalances. This is normal under at-least-once delivery; design side effects to tolerate duplicates.

### 3.3. Never commit to skip unreadable messages just to shrink backlogs

When N cannot parse new messages, committing/acking to skip them loses business events. Instead, isolate by pausing partitions/queues, bounding retries, parking messages in DLQs retaining payloads and metadata per policy, or deploying compatibility consumers. Discard messages only with explicit business approval, evidence, and audit logs.

## 4. Message compatibility across queue lifespans

Consumers may encounter messages far older than the active producer version. Queue retention, retry delays, DLQ retention, archives, and replays extend contract lifespans well beyond deployment windows.

| Message source | When it can appear | What rolled-back consumers must support |
| --- | --- | --- |
| Producer N pre-rollout | Still in queue or retries | Read legacy schemas and legacy values |
| Producer N+1 during Canary | Emitted prior to rollback | N reads new messages or uses compatibility adapter/consumer |
| Consumer N+1 retries | Reappear post-rollback | Handle partially attempted messages without duplicate side effects |
| Pre-release DLQ | Replayed days later | Parse still-supported historical schemas |
| Scheduled/delayed messages | Mature post-rollback | Stay compatible with publish-time payloads and versions |
| Event archive/replay | Replayed during investigations | Consumers or upcasters understand stored schema versions |

Useful rule: **new consumers should read old messages; new messages should emit only once every potential consumer understands the new format and semantics**. To roll back consumers safely to N, N must read any N+1 messages emitted within the rollback window, or systems must retain/transform new messages.

## 5. Designing event schemas so old consumers are not caught off guard

### 5.1. Prefer additive changes

Easier-to-keep-compatible changes:

- Add optional fields with clear defaults.
- Add metadata without altering existing field meanings.
- Keep existing event types and semantics unchanged during overlap.
- Introduce new event versions or topics for major semantic shifts.
- Let consumers ignore unknown fields when unrelated to business decisions.

Changes that easily break old consumers:

- Renaming or removing fields actively read by consumers.
- Changing field types or units.
- Adding enum values lacking old-consumer fallbacks.
- Changing an event's meaning while keeping the same event type.
- Changing partition keys or ordering semantics.
- Making optional fields required while old producers still emit.

Adding fields is not automatically safe. If a new field alters monetary totals, permissions, or state calculations, old consumers ignoring that field will compute wrong results. Classify fields by impact.

### 5.2. Additive event example

Event N:

```json
{
  "event_type": "OrderUpdated",
  "schema_version": 1,
  "event_id": "evt-1001",
  "order_id": "ORD-1001",
  "status": "PENDING"
}
```

Event N+1 adding an optional field:

```json
{
  "event_type": "OrderUpdated",
  "schema_version": 2,
  "event_id": "evt-1002",
  "order_id": "ORD-1001",
  "status": "PENDING",
  "delivery_window": null
}
```

If consumer N ignores `delivery_window` and status semantics remain intact, new messages still process cleanly. Verify actual parsers: strict schema validators often reject unknown fields.

### 5.3. New enums require explicit plans

If N+1 adds `AWAITING_PAYMENT`, consumer N may:

- Reject messages as invalid enums.
- Fall into an incorrect default branch.
- Assign wrong states or drop transactions.
- Loop retries and block partitions/queues.

Solutions:

1. Upgrade consumers to recognize new enums before producers emit them.
2. Keep producers emitting backward-compatible values during overlap.
3. Use separate event types/versions or topics when semantics are incompatible.
4. Translate messages via tested adapters/upcasters if legacy consumers must stay supported.

Never map unknown enums to `FAILED`, `PENDING`, or other defaults lacking business justification. Bad fallbacks corrupt financial or order states.

## 6. Producer/consumer matrix before allowing rollback

Suppose producers and consumers have versions N and N+1. Map all possible combinations:

| Producer | Consumer | Requirement |
| --- | --- | --- |
| N | N | Baseline behavior passes |
| N | N+1 | New consumer reads old messages |
| N+1 | N | Old consumer reads new messages, or producer has not emitted new formats/semantics |
| N+1 | N+1 | New behavior passes and handles business rules |

Once N+1 publishes new messages, rolling back consumers to N is safe only if cell `N+1 → N` holds or a verified alternative exists. You cannot delete messages from brokers merely because new consumers crashed.

### 6.1. Expanding the matrix across message lifecycles

Add lifecycle checks:

| Message state | Consumer N | Consumer N+1 | Verification |
| --- | --- | --- | --- |
| Undelivered message | Can it read? | Can it read? | Deserialization and validation |
| In-flight message | Can it resume post-restart? | Can it finish pre-shutdown? | Ack/commit and graceful shutdown |
| Retried message | Handles attempt metadata? | Preserves idempotency? | Retry count, backoff, deduplication |
| DLQ message | Readable/replayable? | Readable/replayable? | Historical schemas and replay policy |
| Processed but uncommitted | Tolerates redelivery? | Tolerates redelivery? | Idempotent side effects |

## 7. Stopping consumers safely before rollback

Avoid killing processes mid-message unless incidents require emergency halts and in-flight state is recoverable. Use graceful shutdown to bound risk.

Reference sequence:

1. Stop taking new messages or pause consumers/partitions.
2. Stop polling/fetching additional messages and halt concurrency scaling.
3. Wait for active handlers to finish within configured drain timeouts.
4. For finished handlers, durably persist side effects then ack/commit per broker semantics.
5. For unfinished handlers, skip ack/commit; let brokers redeliver or schedule retries per policy.
6. Close connections/sessions and confirm no old instances remain active in the group/queue.
7. Audit in-flight/unacked counts, lag, offsets, and transaction state before deploying binary N.

If drain times out, terminate cleanly. Unconfirmed messages redeliver via broker mechanics. Audit prior side effects carefully; if DB commits succeeded pre-crash without acks, redelivery causes duplicates without idempotency.

### 7.1. Never blindly scale consumers to 0

Scaling to 0 pauses processing, yet verify how brokers retain messages, visibility timeouts, and whether other consumers pull from the same queue/partition. Scaling down queues with tight SLAs grows backlogs. Bound pause durations and watch oldest message age.

### 7.2. Prevent two versions from racing on the same messages

Running N and N+1 concurrently in one consumer group/queue lets brokers distribute messages across both. Only allow this when versions are compatible and share semantics. For strict isolation, use separate consumer groups/queues or versioned routing while preventing unintended duplicate execution.

## 8. Preserving offsets, acknowledgements, and in-flight state

### 8.1. With Kafka or log/offset brokers

Consumer groups persist offsets per partition. Rolling back binaries inside the same group normally keeps the group ID and committed offsets so N resumes from saved progress. Never reset offsets to "start over" without a replay and idempotency plan.

Checks:

- Do committed offsets reflect durably processed messages?
- Could auto-commit advance offsets before handlers finish?
- Does consumer shutdown commit final offsets at the right point?
- Could rebalances redeliver in-flight records?
- Does consumer N understand new-schema records sitting beyond the committed offset?
- Should specific partitions pause so one poison-message partition does not stall the whole group?

Committing offsets before DB writes loses work on crash. Writing DB before crashing pre-commit causes reprocessing. Pair with idempotency/inbox or appropriate transactional semantics.

### 8.2. With RabbitMQ or acknowledgement brokers

Consumers ack individual deliveries upon success. Closing channels/connections with unacked deliveries prompts brokers to requeue and redeliver. Check:

- Are acks sent strictly after durable side effects?
- Does the consumer use manual ack or auto-ack?
- Does prefetch cap in-flight counts?
- Can nack/requeue trigger hot loops?
- Do DLX/DLQ and retry queues preserve required metadata?

Auto-ack makes brokers mark messages complete upon delivery, prior to application processing. For reliable workloads, use manual acknowledgement and idempotency.

### 8.3. With managed queues using visibility timeouts

Managed services hide messages for a visibility window. Failing to delete/ack before expiry causes messages to reappear. Processing longer than visibility timeouts causes concurrent duplicates. Extend visibility appropriately or split work while guarding side effects via idempotency.

Broker mechanics differ; never copy-paste Kafka offset runbooks straight onto RabbitMQ or managed queues. Document exact semantics for your broker.

## 9. Idempotency and duplicate suppression

Rollbacks and restarts increase redelivery frequency. Consumers must guarantee rerunning the same message creates no extra transactions or corrupt state.

Common controls:

- Every message carries a stable `event_id`.
- Persist inbox/deduplication rows in the same transaction as business updates.
- Enforce unique constraints on `(consumer_name, event_id)` or equivalent business keys.
- Pass idempotency keys to external APIs when supported.
- Enforce conditional state transitions, e.g., shifting `PENDING` to `PAID` once.
- For off-DB side effects, use outbox/saga/compensation and reconciliation.

Conceptual transaction example:

```sql
BEGIN;

INSERT INTO consumer_inbox (consumer_name, event_id, processed_at)
VALUES ('billing-worker', 'evt-1002', CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Apply business updates only if the inbox insert created a new row.
-- Checking affected rows / RETURNING depends on database and driver.

COMMIT;
```

Illustrative SQL. Real implementations must inspect insert results inside the transaction before triggering side effects; skip updates if the event already existed. Never execute external payments/emails outside the transaction before writing the inbox, as crashes in between create duplicates.

Idempotency does not negate ordering. Distinct events for the same order still require proper sequencing or version/state transition guards.

## 10. Ordering, partitions, and consumer groups

Some workflows require per-aggregate event ordering, e.g., `OrderCreated` before `PaymentCaptured`, then `OrderShipped`.

During rollback:

- Preserve aggregate partition keys or routing keys.
- Never move queued messages to another queue in ways that scramble ordering without planning.
- Drain in-flight messages before changing consumer assignments.
- Avoid dual consumer groups applying side effects to the same events unless intentionally independent subscribers.
- On failing messages, consider pausing partitions or using parking lots so healthy partitions keep flowing without breaking aggregate order.

Kafka guarantees order per partition, not across an entire topic. RabbitMQ queues preserve delivery order, though retries/requeues, multiple consumers, and priorities can reorder completion. Managed brokers have distinct ordering limits. Verify exact semantics before designing retries.

## 11. Retries, backoff, DLQs, and parking lots

Not every error should retry indefinitely. Schema mismatches do not resolve themselves by retrying binary N repeatedly. Hot retries amplify load and stall valid messages behind them.

Error classification:

| Error class | Examples | Usually appropriate action |
| --- | --- | --- |
| Transient | DB timeout, network reset, rate limit | Retry with backoff/jitter, capped attempts |
| Permanent data | Missing required field, malformed payload | Isolate, DLQ/parking lot, investigate producer or adapter |
| Version incompatibility | New enum/schema unknown to consumer N | Pause/route to compatible consumer; no hot retries via N |
| Business rejection | Invalid state transition | Record business outcome per policy; no infinite retries |
| Poison message | Single record crashes handlers repeatedly | Isolate message, preserve metadata, avoid blocking queue |

### 11.1. DLQs must preserve replayability

A useful DLQ retains:

- Original payload or safe payload reference.
- Event ID, schema version, event type, and partition/key.
- Creation time, delivery time, retry count, and last error.
- Consumer version, build ID, and trace/correlation ID.
- Source metadata, topic/queue, and offset/sequence if applicable.
- DLQ routing reason and investigation status.

DLQs also require retention limits, access controls, encryption, and size caps. Never dump sensitive data into open debug logs.

### 11.2. Controlled replay

Prior to replay:

1. Identify a consumer version supporting the messages' schemas and semantics.
2. Check whether messages already executed partial side effects.
3. Rely on idempotency keys or processing state to suppress duplicates.
4. Select scope, replay rate, and ordering.
5. Track succeeded, failed, and remaining counts.
6. Confirm replay will not fire unintended production payments/emails/webhooks.

Never replay an entire DLQ directly into main queues immediately after deploying a new binary. Validate a small batch, check invariants, and ramp throughput gradually.

## 12. Safe consumer rollback strategies

Choose based on root cause and compatibility of queued messages.

### 12.1. Roll back binary while preserving broker state

Applies when N understands all queued messages and side effects are protected. Gracefully stop N+1, preserve group/queue identity and offset/ack state, deploy N, and monitor redeliveries and backlogs.

### 12.2. Roll back code behind a compatibility adapter

If N cannot directly parse N+1 schemas, deploy adapters/upcasters translating new payloads into representations N understands. Adapters must preserve semantics, not merely rename fields. Test absent fields, new enums, and untranslatable values. Depending on architecture, adapters run at consumer ingress or in pre-queue transform steps.

### 12.3. Pause new messages and hold backlog

If producer N+1 emitted unreadable messages for N, pause consumers or route new messages to a separate queue/version. Persist messages durably and keep processing compatible old messages if safely separable. Then deploy a compatibility consumer or fix producers. Bound pause duration while tracking retention and message age.

### 12.4. Roll forward consumer instead of rolling back

If N+1 already generated massive volumes of incompatible messages N cannot safely handle, preserve broker state, ship a hotfix on N+1, and continue processing. Often far safer than trapping old consumers in crash/retry loops. Choose based on fixability and severity.

### 12.5. Split topics/queues by schema version

For major semantic shifts, introduce versioned topics/queues or new event types. Consumer N continues reading legacy queues; compatible consumers read new queues. Bridges/adapters translate where needed. Plan routing, ordering, deduplication, and legacy queue retirement.

No single strategy fits every case. Mandatory rules: never ack-drop unprocessed messages, never lose offsets/progress unexpectedly, and never feed incompatible messages to crashing consumers repeatedly.

## 13. Step-by-step consumer rollback runbook

Reference runbook:

1. **Trigger incident/release hold:** halt producer/consumer rollout expansion and notify owners.
2. **Assess scope:** identify topic/queue, producer version, consumer version, schema version, partitions, and timestamp of first impacted message.
3. **Preserve messages:** never purge queues, ack-skip messages, or arbitrarily reset offsets; retain metadata and broker state.
4. **Halt incompatible inflow:** pause producer emission, route to versioned topics, or pause consumers depending on root cause.
5. **Drain consumer N+1:** stop polling, await active handlers, ack/commit properly; leave incomplete messages for broker redelivery.
6. **Audit business state:** reconcile processed events, inbox/dedup rows, DB transactions, and external side effects.
7. **Evaluate N compatibility:** run compatibility tests on real captured/protected message samples.
8. **Choose rollback or hotfix:** roll back to N if compatible; otherwise use adapters, compatibility consumers, or roll forward.
9. **Start at low concurrency:** verify messages parse and process cleanly before scaling workers up.
10. **Monitor backlog and errors:** watch queue depth, oldest message age, lag, retries, DLQ, processing rates, and business invariants.
11. **Replay/catch up:** process isolated messages in batches with idempotency and ordering controls.
12. **Close incident:** document root cause, message schemas, version matrix, and preventive actions.

### 13.1. Actions forbidden before assessment

- Purging queues or emptying DLQs to shrink backlogs.
- Resetting offsets to beginning or skipping offsets past failing messages.
- Enabling auto-ack so consumers appear unstuck.
- Hot-requeueing poison messages endlessly without backoff.
- Running N and N+1 concurrently on shared side effects without ownership/idempotency.
- Bulk-replaying messages into production without verifying duplicates and schemas.

## 14. Kubernetes rollout example

Suppose `billing-worker` runs N+1 with 4 replicas consuming `order-events`. After detecting a bug, the team wants to revert to image N.

First, verify cluster context and workload state:

```bash
kubectl config current-context
kubectl -n billing get deployment billing-worker -o wide
kubectl -n billing get pods -l app=billing-worker -L version -o wide
kubectl -n billing rollout history deployment/billing-worker
```

Shutdown behavior depends on worker implementation. Applications should trap SIGTERM to stop polling, drain active handlers, commit/ack finished messages, and close broker clients. Kubernetes `terminationGracePeriodSeconds` must cover draining; if too short, Pods are killed mid-work.

Illustrative manifest fragment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-worker
  namespace: billing
spec:
  replicas: 4
  selector:
    matchLabels:
      app: billing-worker
  template:
    metadata:
      labels:
        app: billing-worker
        version: n-plus-1
    spec:
      terminationGracePeriodSeconds: 90
      containers:
        - name: worker
          image: registry.example.com/billing-worker@sha256:REPLACE_WITH_IMMUTABLE_DIGEST
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
```

Illustrative fragment only. A `preStop` sleep does not drain messages itself or replace in-app shutdown handlers. Set grace periods based on max processing times, broker timeouts, and consumer close semantics. Never copy verbatim without testing.

Once N compatibility with queued messages is verified, roll back the Deployment:

```bash
kubectl -n billing rollout undo deployment/billing-worker
kubectl -n billing rollout status deployment/billing-worker --timeout=180s
kubectl -n billing get pods -l app=billing-worker -L version -o wide
```

`rollout undo` only reverts the Pod template. It does not revert queues, offsets, DLQs, or side effects. Before running it, confirm consumer N understands schemas and semantics of existing messages.

## 15. Scenario walkthrough: producer emitted new events prior to consumer rollback

An order system has:

- Producer N+1 emitting `OrderStatusChanged` schema version 2.
- Consumer N+1 processing the queue, hitting a memory leak.
- Consumer N knowing only schema version 1 and enums `PENDING`, `PAID`, `FAILED`.
- Over 20 minutes, producer N+1 published 12,000 messages, 800 carrying enum `AWAITING_PAYMENT`.
- Queue uses at-least-once delivery and consumers write DB before acking.

You cannot simply roll consumers back to N. First stop producers from emitting new enums or route v2 messages into durable holding storage. Drain consumer N+1; reconcile events written to DB but unacked to prevent duplicate processing. Check whether the 800 new messages can safely convert to a compatible state or need a consumer hotfix. If `AWAITING_PAYMENT` semantics cannot safely map to an old enum, never coerce it into `PENDING` if doing so corrupts business logic.

Options:

1. Patch consumer N into a compatibility build supporting both schemas 1/2 and the new enum, deploying it instead of plain N.
2. Hold schema 2 messages in a durable topic/parking queue, process schema 1 messages with N, then process new messages with a compatible consumer.
3. Roll forward N+1 with a memory-leak hotfix keeping consumer compatibility intact.
4. Use a tested adapter converting schema 2 to schema 1 if semantics are preserved.

After starting consumers, ramp concurrency slowly while monitoring lag, retries, DLQ, oldest message age, DB writes, and duplicates. Resume producer emission only once active consumers support the new schema and enum.

## 16. Testing rollbacks before production

A meaningful rollback test replays messages emitted by the new version through the old consumer.

### 16.1. Message fixture suite

Prepare fixtures covering:

- Valid schema N messages.
- Schema N+1 messages with new optional fields.
- N+1 messages with new enum values.
- Missing fields, nulls, unknown fields, and boundary values.
- Duplicate messages sharing an event ID.
- Aged DLQ or heavily retried messages.
- Ordered message chains for the same aggregate.
- Messages with partially applied side effects.

Mask sensitive data and run against sandbox dependencies. Annotate fixtures with schema version, producer version, and expected behavior.

### 16.2. Test scenario

1. Run producer N+1 to generate new messages.
2. Stop consumer N+1 while pending and in-flight messages exist.
3. Run consumer N against that backlog.
4. Verify compatible messages process cleanly.
5. Verify incompatible messages are preserved/isolated, never ack-dropped.
6. Crash consumer after DB commit before ack/offset commit; restart and verify idempotency.
7. Replay DLQ messages and check ordering/duplicates.
8. Measure queue lag, processing rate, and catch-up duration.
9. Verify business invariants and external side effects.

### 16.3. Acceptance gates

Rollback tests pass only when:

- Zero messages are lost from bad acks/commits.
- Old consumers handle all permitted schemas/semantics cleanly.
- Unsupported messages are isolated recoverably.
- Duplicate deliveries trigger zero unintended duplicate side effects.
- Ordering and partition ownership meet business rules.
- Backlogs catch up within operational bounds.
- Evidence accounts for all processed, pending, and DLQ messages.

## 17. Monitoring during and after rollback

Observe broker, consumer, and business outcomes together.

| Category | Indicators | Questions to answer |
| --- | --- | --- |
| Queue health | Queue depth, partition lag, oldest message age | Is backlog growing and how long has the oldest waited? |
| Delivery | In-flight/unacked, redeliveries, visibility timeouts | Are messages looping or getting stuck? |
| Consumer | Processing rate, error rate, restarts, concurrency | Is N processing stably? |
| Offset/ack | Commit progress, ack/nack, rebalances | Is progress saving only after durable persistence? |
| Retry/DLQ | Retry counts, DLQ inflow/outflow, poison messages | Are schema errors or poison messages piling up? |
| Data | Inbox duplicates, transaction failures, invariants | Are business operations missing or duplicated? |
| Dependencies | DB latency/locks, API quotas, caches, storage | Is the rolled-back consumer overloading dependencies? |
| Versions | Producer version, consumer version, schema version | Which version pairs are exchanging messages? |

Dashboards must break down messages by schema version and producer version. Aggregate consumer error rates alone obscure bugs affecting only new message variants.

Alert on oldest message age, steadily climbing lag, DLQ spikes, retry loops, consumer restarts, and schema mismatches. Base thresholds on SLAs, retention, processing speeds, and business latency tolerances.

## 18. Practice exercise: rolling back a consumer after producer N+1 emits messages

An `invoice-worker` service ran consumer N+1 for 30 minutes. Producer N+1 emits `InvoiceIssued` schema version 2, adding field `tax_breakdown` and enum `PARTIALLY_SETTLED`. Consumer N+1 begins leaking memory and needs rollback. Queue contents:

| Message type | Count | State |
| --- | ---: | --- |
| Schema v1 | 7,000 | Pending |
| Schema v2 with only new optional field | 2,200 | Pending |
| Schema v2 with enum `PARTIALLY_SETTLED` | 300 | Pending |
| In-flight | 40 | Delivered, unacked |
| DLQ | 12 | Pre-release failures |

Consumer N understands only schema v1 and enums `ISSUED`, `PAID`, `CANCELLED`. Consumers write DB before acking. Producers will continue emitting v2 unless stopped.

Create a plan to:

1. Determine whether direct rollback to N is safe.
2. Classify the 2,200 additive-field messages versus the 300 new-enum messages.
3. Handle the 40 in-flight messages when stopping N+1.
4. Guarantee DB-committed-but-unacked messages never create duplicate invoices.
5. Choose how to hold or process N+1 messages N cannot understand.
6. Decide when producers must halt emitting new schemas/enums.
7. Set monitoring and queue resumption conditions.
8. Design tests proving rollback loses zero messages.

### Reference solution approach

Do not roll back directly to consumer N before verifying parser and enum handling. The 2,200 additive-field messages are compatible only if N's parser ignores unknown fields; test fixtures against the real N binary. The 300 `PARTIALLY_SETTLED` messages are incompatible if N rejects or misprocesses the enum. Never map it to `PAID` or `ISSUED` if semantics differ.

Pause producer emission of new schemas/enums or route v2 messages into a durable parking queue. Drain consumer N+1: stop polling, let active handlers finish, ensure DB-committed messages ack/commit properly, and let incomplete messages redeliver. Use an inbox keyed by event ID to stop duplicates in the DB-committed-but-unacked window.

Then deploy a compatibility consumer understanding schemas v1/v2 and the new enum, or hold v2 messages for a hotfixed N+1. Run at low concurrency while monitoring queue lag, oldest age, retries, DLQ, invoice counts, and monetary totals. Resume producers only after active consumers support the new schema. Replay the 12 DLQ messages under a separate procedure after identifying prior bugs and verifying idempotency.

## 19. Pre-rollback consumer checklist

### Message compatibility

- [ ] Producer versions and schema/event versions of queued messages are identified.
- [ ] Consumer N has been tested against messages created by producer N+1.
- [ ] Enums, new fields, nulls/defaults, and semantics are verified.
- [ ] Historical, delayed, retried, and DLQ messages are included in checks.
- [ ] If N is incompatible, adapters, compatibility consumers, or parking queues are prepared.

### Broker and progress

- [ ] Broker ack/commit/offset/visibility timeout semantics are verified.
- [ ] Consumers stop polling/fetching prior to shutdown.
- [ ] In-flight messages drain or safely return for broker redelivery.
- [ ] No queue purging, ack-skipping, or arbitrary offset resets occur.
- [ ] Consumer group/queue identities and partition assignments are preserved per plan.

### Data and side effects

- [ ] DB commits and ack/offset commits follow safe ordering.
- [ ] Idempotency/inbox duplicate guards are verified.
- [ ] Payments, emails, webhooks, and external side effects have idempotency or reconciliation.
- [ ] Ordering and aggregate ownership remain preserved.
- [ ] Retry, DLQ, parking, and replay plans exist.

### Operations

- [ ] Producers stopped or bounded incompatible schema/semantic emissions.
- [ ] Rollback vs. hotfix chosen per compatibility matrix.
- [ ] Dashboards track lag, oldest age, retries, DLQ, versions, and schemas.
- [ ] Owners, pause durations, and resumption gates are defined.
- [ ] Evidence confirms zero lost messages, zero bad acks, and intact business invariants.

## 20. Key operational principles to remember

Rolling back a consumer neither erases published messages nor automatically reverts offsets, acks, or side effects. Before reverting to N, determine producer versions, schema versions, and pending/in-flight/retry/DLQ message states; then prove N can process new messages or provide compatible adapters/consumers. When unable to process safely, preserve messages durably and pause/route deliberately rather than ack-skipping or hot-retrying.

Build idempotent consumers, preserve required ordering, drain gracefully, and test DB-commit-without-ack windows. Resume producers and backlogs only once compatibility, data, dependencies, and guardrails pass. A successful rollback returns to a code version capable of continuing all valid queued messages without losing events or triggering faulty side effects.
