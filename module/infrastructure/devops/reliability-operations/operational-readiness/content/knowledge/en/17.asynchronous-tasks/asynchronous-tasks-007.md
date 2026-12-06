# Preparing Controlled Message Replay and Reconciliation

When a consumer fails, messages land in a dead-letter queue (DLQ), a dependency goes down, or processing logic is patched, operations teams often need to re-run incomplete messages. Replaying can recover missed work, yet can also create duplicate transactions, send notifications twice, overwrite newer state with older data, or overload a newly recovered dependency.

Message replay is therefore a risky operational activity. Before proceeding, the team must know which messages are being re-run, why the prior attempt failed, whether current logic is compatible, which side effects might repeat, what processing rate is safe, and how to verify final outcomes. Reconciliation compares post-replay state against authoritative sources of truth to catch missing, duplicated, or inconsistent records.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, teams must demonstrate they can replay messages through a process with explicit scope, limits, approvals, observability, and stop controls. Operational Readiness Review (ORR) evaluates retry/DLQ policies, idempotency, ordering, replay tooling, reconciliation, and runbooks. The goal is recovering work while protecting data correctness and business journeys.

## 1. Distinguishing retry, redrive, replay, and reconciliation

These terms are often swapped carelessly yet describe different operations. Standardize terminology across runbooks and operational tooling.

| Concept | Meaning | Common scenario |
|---|---|---|
| Retry | Re-attempting a failed execution, usually within an automated flow | Dependency timeout or transient error |
| Redrive | Moving messages from a failure store such as a DLQ back into processing | Root cause causing DLQ entries has been fixed |
| Replay | Re-emitting a stored set of messages or events from a defined position/scope | Recovering a consumer, rebuilding projections, or reprocessing a data range |
| Reprocess | Re-evaluating data using updated logic or a new handler version | Fixing a transformation bug or updating projections |
| Reconciliation | Comparing and aligning state across systems/authoritative sources | Verifying transactions after replay; finding gaps or duplicates |

Retries are typically automated, bounded responses to likely transient faults. Replays are intentional operations across larger sets or archived messages. Redrives normally target DLQs. Reconciliation verifies results and may trigger separate remediation workflows.

Do not label every retry a replay. Retry budgets, backoff, and circuit breakers belong at the request/message layer; replays additionally demand approvals, explicit scoping, rate caps, checkpoints, and reconciliation.

## 2. Identifying message lifecycle and failure points

Before replaying, understand what stages a message completed and whether side effects may have already occurred. A message can fail before processing, mid-processing, or after committing side effects but before acknowledgement is recorded.

~~~mermaid
flowchart TD
    A[Producer publishes message] --> B[Broker accepts message]
    B --> C[Consumer receives]
    C --> D[Validate and process]
    D --> E[Commit side effect]
    E --> F[Acknowledge / commit offset]
    D -->|retryable failure| G[Retry with backoff]
    G --> C
    D -->|permanent or exhausted| H[Dead-letter queue]
    H --> I[Inspect and classify]
    I --> J[Approved redrive / replay]
    J --> C
    F --> K[Reconcile outcome]
~~~

This diagram is a generalized model. Some brokers commit offsets by batch or partition; other queues delete messages upon acknowledgement. The order of committing side effects vs. acknowledging governs duplicate risk.

### States to distinguish

- **Unreceived:** Broker has not delivered the message to a consumer.
- **Received, unprocessed:** Message sits in a worker or prefetch buffer.
- **In progress:** Consumer has started executing logic.
- **Side effect not yet applied:** Safe to retry if no external changes occurred.
- **Side effect applied, unacknowledged:** High risk of reprocessing and duplicates.
- **Acknowledged/committed:** Broker considers the message finished; replay requires deliberate action.
- **Retry pending:** Message awaits its next attempt.
- **DLQ:** Message isolated after errors or exhausted retries.
- **Replayed:** Message re-injected into a processing flow under a replay ID.
- **Reconciled:** Outcome compared against truth and accepted or routed to exception handling.

Never infer business state solely from broker state. An acknowledged message can still represent failed side effects if the application acked prematurely; an unacknowledged message may have already completed its transaction before process crash.

## 3. Classifying root causes before reprocessing

Replaying messages before resolving their root cause generates fresh failures, extra load, and secondary DLQ floods. Classify errors and pick matching actions.

| Error category | Example | Pre-replay remediation |
|---|---|---|
| Transient | Timeouts, connection resets, rate limits | Confirm dependency recovery; apply proper retry/backoff |
| Overload | Consumer lag, DB saturation, provider quotas | Shed/reduce load, cap concurrency/rates, verify capacity |
| Invalid data | Missing required fields, bad schemas, out-of-range values | Fix source or execute an audited data-correction workflow |
| Logic defect | Handler or mapping bug | Fix code, test, confirm reprocessing version |
| Schema incompatibility | Producer sent newer version unknown to old consumer | Deploy compatible consumer or run controlled transform |
| Auth/permissions | Expired credentials, missing ACLs | Restore least-privilege access; verify audits and secrets |
| Dependency permanently gone | Retired API, deleted resource | Choose mapping/compensation or close per business decision |
| Poison message | Payload consistently crashes or times out consumers | Quarantine, investigate, fix data/logic before redrive |

Each error category demands a clear decision: automated retry, wait for dependency, fix data, deploy new logic, partial redrive, business compensation, or approved skip. Never replay blindly as a gamble.

### Confirming root causes are resolved

Before redriving, verify:

- Dependencies are healthy and have spare capacity.
- Consumer version fixes the underlying bug.
- Schemas/contracts are compatible with historical payloads.
- Credentials and permissions function properly.
- Payloads are uncorrupted and contain valid data.
- Prior side effects have been accounted for.
- Existing retry storms or backlogs are under control.

If prior side effects cannot be determined, query authoritative sources or reconcile before resending.

## 4. Defining replay scope

Replays need a well-defined, explainable, and reproducible message set. Too broad a scope widens blast radius; too narrow a scope misses related messages or breaks business ordering.

### Scoping methods

Select by:

- DLQ name or queue/topic.
- Message ID or business correlation ID.
- Producer, consumer group, or subscription.
- Partition and offset range.
- Event type or schema version.
- Event timestamp or ingest timestamp.
- Tenant, account, or business category.
- Incident/change ID or failure reason.
- Batch/run ID or data source.

Do not scope solely by timestamps if producer clocks are unreliable or messages arrived late. In event streams, offsets locate stored positions better than wall clocks, though partitions and retention must be checked.

### Inclusion and exclusion criteria

Specify:

- Criteria admitting messages into the replay set.
- Criteria excluding already-completed or compensated messages.
- How duplicate messages are handled.
- How incompatible-schema messages are handled.
- How per-key/aggregate ordering is preserved.
- How messages outside the nominal window belonging to the same transaction are handled.

Preview the replay set before running: total counts, counts by status/error reason, affected tenants/partitions, time bounds, and a few sampled payloads under authorized access.

### Snapshotting the replay set

Whenever possible, create an immutable manifest or snapshot of messages/offsets to replay. Snapshots preserve exact initial scope even if new failures continue entering the DLQ during execution.

Manifests can capture:

- Replay ID.
- Source and destination.
- Filter criteria.
- Message counts and partition/offset ranges.
- Snapshot timestamp.
- Manifest checksum or digest.
- Creator, reviewer, and incident/change ID.
- Counts of succeeded, failed, skipped, and pending items.

Never edit an approved manifest directly without creating a new revision and audit entry.

## 5. Preflight checks before replay

Preflight verifies safety conditions before injecting messages back into processing. Treat it as a mandatory gate for manual or wide-scope replays.

Preflight checklist:

1. Incident or change record defines goal and owner.
2. Root cause is classified and resolved.
3. Consumer versions and schemas are compatible.
4. Dependencies have sufficient capacity and quota.
5. Message set is previewed, snapshotted, and approved.
6. Prior side effects are identified.
7. Idempotency/deduplication is enabled and tested.
8. Ordering requirements are confirmed.
9. Rate limits, concurrency, and batch sizes are set.
10. Pause/stop controls are verified.
11. Dashboards, alerts, and runbooks are active.
12. Reconciliation plan and owner are ready.

For replays impacting payments, personal data, access rights, or irreversible transactions, require business/security/data-owner sign-off before execution.

### Dry-run and preview

Dry-runs should determine matching message counts, validate schemas, decrypt/inspect payloads within authorized environments, check idempotency keys, predict side effects, and estimate load. If handlers support a validate-only mode, run it to catch data errors prior to committing.

Dry-runs do not replace live testing. They may miss race conditions, external provider quirks, or handler side effects. Document explicitly what the dry-run did not verify.

## 6. Idempotency and duplicate prevention

In at-least-once systems, brokers redeliver messages after timeouts, crashes, or lost ACKs. Replays heighten the likelihood of repeated processing. Consumers must guard side effects so multiple deliveries of the same logical operation yield a single business outcome.

### Idempotency keys

An idempotency key stably identifies a business operation. For example, a payment request might use a payment intent ID or transaction request ID. When a consumer receives a replay with the same key, it retrieves the prior result rather than creating a second transaction.

An idempotency record generally needs:

- Key and namespace scope.
- Message ID and business operation ID.
- Payload hash or fields defining equivalent requests.
- Status (`processing`, `completed`, `failed`, `unknown`).
- Side-effect outcome or transaction reference.
- Created/updated timestamps and retention.
- Consumer/handler version if needed for traceability.

Do not universally treat message ID as the idempotency key. Producers may assign new message IDs for the same business operation; conversely, one message may be redriven repeatedly while representing a single business operation.

### Handling unknown states

A dangerous scenario:

1. Consumer calls a payment provider.
2. Provider captures funds.
3. Request times out before the consumer saves the result or ACKs the message.
4. Replay re-sends the payment command.

Without an idempotency key or status-lookup API, the customer can be double-charged. Whenever prior side-effect status is unknown, query the provider or ledger before re-executing.

### Interpreting "exactly-once" accurately

Brokers may offer certain exactly-once guarantees inside specific transaction or stream-processing scopes. That never automatically extends to external APIs, email gateways, payment providers, or independent databases. External systems require idempotency, deduplication, transactional outbox/inbox patterns, or reconciliation.

Never claim "exactly-once" in readiness docs unless the guarantee genuinely covers all business side effects.

## 7. Preserving ordering and aggregate consistency

Some messages process independently; others require ordering. Order creation must precede shipment confirmation, and account balance updates must follow account sequence.

### Identifying ordering keys

Specify aggregates/keys requiring order protection:

- Order ID.
- Account ID.
- Customer ID.
- Inventory item ID.
- Partition key.

If same-key messages require ordering, replays should maintain that order or use sequence/version-aware handlers to detect out-of-order arrivals.

### Partition-based replay

In partitioned logs, replaying by partition and offset preserves intra-partition order. However, cross-partition order is generally unguaranteed. If business rules require global order, implement dedicated sequencing or orchestration; never assume timestamps establish exact ordering.

### Handling old events arriving after newer state

An older message can be replayed after an aggregate has already processed newer events. Handlers must check version/sequence or current state before applying updates, or else replays risk overwriting newer state with stale values.

Options:

- Skip events with sequences below already-applied state.
- Rebuild projections from a controlled starting point.
- Replay the entire aggregate in sequence.
- Route conflicting events to reconciliation.
- Run compensation if business requires.

Choose handling per event semantics. Do not drop an older event simply for having an earlier timestamp if it still needs to complete audit history or execute a valid side effect.

## 8. Choosing the right replay strategy

Not all failed messages require the same replay method. Select based on broker architecture, message types, and business risk.

| Strategy | How it works | Key controls |
|---|---|---|
| DLQ redrive | Moves DLQ messages back to the processing queue/topic | Preserve metadata, cap batches, prevent infinite redrive loops |
| Re-publish copy | Creates fresh message copies from archives and publishes | Preserve original ID/correlation and attach replay ID |
| Offset rewind | Consumer re-reads from an earlier offset | May replay many messages; manage checkpoints and side effects |
| Event-store replay | Re-reads historical events to rebuild projections | Verify event versions, ordering, and projection-only isolation |
| Selective replay | Replays only messages filtered into a manifest | Filter criteria must be reproducible and auditable |
| Full replay | Replays an entire stream or wide range | Heavy load, ordering, duplicates, and schema compatibility |
| Reprocess with new handler | Evaluates old payloads under updated logic | Track handler version and verify semantic shifts |

### DLQ redrive

DLQs store messages failing after retries or policy rejections. Before redriving:

- Confirm why messages entered the DLQ.
- Group by error type and schema version.
- Separate poison messages from transient failures.
- Check whether messages were partially processed before entering the DLQ.
- Start with small batches and monitor outcomes.
- Retain originals or archive per retention rules.

Never redrive an entire DLQ if unresolved data or logic defects remain inside it.

### Offset rewind

On log-based systems, rewinding consumer offsets re-reads a message range. Record current offset, target start offset, partition, consumer group, and new checkpoints. If other workers share the consumer group, resetting offsets affects the whole group.

Before rewinding, determine which side effects occurred within that range and confirm consumer idempotency. Afterward, monitor offset progress, lag, and processed counts.

### Event-store replay

Rebuilding projections from an event store should generally avoid re-triggering external side effects. Separate projection rebuilds from handlers sending emails, charging payments, or creating shipments. Use dedicated replay modes or projection-only handlers to suppress external actions.

## 9. Rate limits, concurrency, and batching

Replays can create sharp load spikes across databases, APIs, brokers, and providers. Tune speeds to available headroom alongside live production traffic.

Limits to define:

- Messages/second.
- Batch size.
- Consumer concurrency.
- Concurrent partitions processed.
- Downstream dependency request rate.
- Connection pool and worker capacity.
- Queue depth and oldest message age.
- Maximum duration for a replay window.
- Retry counts allowed during replay.

### Calculating safe replay rates

Suppose a dependency has measured capacity of 800 requests/second. Normal production uses 500 requests/second, and the team reserves 150 requests/second for headroom. Replay should consume at most roughly 150 requests/second under those conditions, before factoring in traffic volatility and competing workloads. This calculation is illustrative; real caps must derive from load tests and live metrics.

Never raise replay rates simply because queue depth seems slow to shrink. If dependency latency or error rates begin climbing, throttle or pause the replay before triggering a secondary outage.

### Batching and checkpoints

Run replays in bounded batches and write checkpoints once batch results are verified. Checkpoints should capture:

- Processed range.
- Succeeded/failed/skipped counts.
- Next offset or cursor.
- Replay ID and handler version.
- Timestamp, actor, and evidence.

If a replay stops, it can resume from the checkpoint without blindly re-running the entire scope. However, checkpoints are safe only when side effects are accounted for and idempotency works.

### Adaptive rates

Rates can adjust dynamically based on:

- Dependency latency/error rates.
- Database connection pools and CPU/IO.
- Broker lag and consumer utilization.
- Provider quotas/rate limits.
- New retry and DLQ spikes.
- User-facing SLIs and error budgets.

Adaptive rate controllers need upper/lower bounds and bounded step sizes. Never let noisy metrics oscillate replay speeds wildly.

## 10. Retry policies and backoff

Automated retries belong to likely transient failures. Cap attempts, total durations, and retryable error classes.

### Exponential backoff and jitter

Exponential backoff widens wait times after failures; jitter randomizes delays so consumers do not retry in lockstep.

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

This formula is illustrative. Systems may choose full jitter or equal jitter to bound intervals. Account for retries across clients, gateways, SDKs, and consumers; layered retries multiply call volumes.

### Retryable vs. non-retryable

| Error | Typical policy |
|---|---|
| Timeout/network reset | Bounded retry after checking unknown side effects |
| HTTP 429/rate limit | Honor `Retry-After`; reduce speed |
| Transient HTTP 5xx | Retry with backoff if idempotent |
| Validation error | No automatic retry; isolate and fix data/contract |
| Authentication/authorization | Fail fast; fix credentials/policies |
| Schema incompatible | Stop and escalate to owner; deploy compatible consumer |
| Permanent resource not found | Business resolution, compensation, or closure |
| Poison payload | Isolate; never loop endlessly |

### Retry budgets

Retry budgets cap total retry attempts or retry ratios in a time window. Once exhausted, messages route to a DLQ or manual review per policy, preventing retry storms from further degrading dependencies.

Manual replays must not bypass retry budgets. Separate replay budgets can be used if documented and monitored.

## 11. Poison messages and DLQ management

A poison message repeatedly crashes handlers or triggers unsafe behavior. Causes include corrupt payloads, unsupported schemas, oversized data, logic bugs, or specific dependency faults.

### Analyzing poison messages

- Inspect headers, schema version, and payload metadata.
- Identify the producer and emission timestamp.
- Compare against successful messages of the same type.
- Check handler versions and dependencies at failure time.
- Verify whether partial side effects occurred prior to failure.
- Check for sensitive or malicious payload content.
- Classify as data, logic, contract, or dependency defect.

Never paste sensitive payloads into tickets or public chats. Use access-controlled references and redacted logs.

### Essential DLQ metadata

Retain:

- Original message ID.
- Correlation/causation IDs.
- Business operation ID.
- Original topic/queue and partition/offset.
- First-seen, last-attempt, and dead-letter timestamps.
- Retry counts and error classification.
- Consumer/handler version.
- Schema version.
- Replay count/history.
- Incident/reference ID if applicable.

Keep original payloads immutable where policy permits. If patching payloads is needed, generate a corrected copy linked to the original message with audit trails rather than silently mutating originals.

### Decisions for unprocessable messages

Some messages lose business validity or cannot be fixed. Options include:

- Redrive after fixing root cause.
- Correct data via an approved workflow and redrive the new copy.
- Execute compensation or an alternate business task.
- Mark permanently rejected with documented reason and owner.
- Retain for investigation or audit compliance.

Never clear a DLQ simply to tidy dashboards. Closing messages requires documented outcomes and evidence.

## 12. Post-replay reconciliation

Broker-level replay success does not prove business state is correct. Consumers can ACK messages while side effects fail, duplicate, or misapply updates. Reconciliation compares processed results against authoritative sources.

### Authoritative sources of truth

Depending on the domain, authoritative sources include:

- Payment ledgers or provider transaction statuses.
- Order databases and event histories.
- Inventory ledgers.
- Account balances/financial ledgers.
- Durable outbox or transaction tables.
- Protected audit logs.

Never use caches or aggregated dashboards as the sole source of truth for transaction reconciliation.

### Reconciliation checks

- **Completeness:** Does every business operation in scope have a final outcome?
- **Uniqueness:** Did any operation produce unintended multiple side effects?
- **Consistency:** Do states align across systems?
- **Ordering:** Were events applied in valid order?
- **Totals:** Do sums, quantities, or control totals match?
- **Referential integrity:** Are order/payment/shipment links valid?
- **Freshness:** Does reconciliation use sufficiently up-to-date data?
- **Exceptions:** Do mismatches have assigned owners and tracking states?

### Payment reconciliation example

Suppose 10,000 payment result messages are replayed. The broker reports 9,980 ACKed and 20 failed. That does not prove 9,980 payments are accurate. Reconciling payment operation IDs against the ledger/provider reveals:

- 9,950 operations match one successful transaction.
- 20 operations remain pending and require provider status queries.
- 8 operations were already recorded before replay; consumer idempotency prevented duplicates.
- 2 operations lack provider records and route to manual review.
- The 20 failing messages stay in the DLQ with error classifications.

These figures are illustrative. Real reconciliation must rely on actual data and approved business rules.

### Reconciliation outcomes

Each operation should resolve to an explicit state:

- Matched/confirmed.
- Replayed and verified.
- Duplicate suppressed.
- Pending external confirmation.
- Compensated.
- Rejected with reason.
- Manual investigation.

Never close a replay run while unknown operations remain if policy requires full reconciliation.

## 13. Compensation and business remediation

Not every side effect can be undone by replay or rollback. Sent emails, captured funds, shipped parcels, or granted permissions may require compensating actions.

### Compensation vs. rollback

Rollback restores prior versions or configs. Compensation executes a new business action to balance or correct a prior outcome—for example, refunding a double-captured payment per policy rather than merely deleting a message.

### Compensation workflow

1. Identify the original operation and completed side effects.
2. Check authoritative sources and final states.
3. Choose a business-approved compensating action.
4. Generate a compensation operation ID linked to the original operation.
5. Ensure compensation itself is idempotent.
6. Execute within approved rate limits and permissions.
7. Reconcile the compensation outcome.
8. Save audit logs and notify stakeholders if needed.

Never attempt to use replay to reverse side effects. Irreversible actions require manual or business exception workflows.

## 14. Schema and handler version management during replay

Messages produced by older producer builds may be replayed days or weeks later. Current consumers must understand older schemas or apply explicit transformations.

Before replaying, verify:

- Message schema versions.
- Consumer versions and compatibility matrix.
- Deprecated or semantically changed fields.
- Whether default values alter data meaning.
- Whether event types are still supported.
- Whether migrations/transforms preserve data integrity.

### Backward/forward compatibility

- Backward compatibility: newer consumers read older schema messages.
- Forward compatibility: older consumers handle newer schema messages within agreed contracts.
- Full compatibility: bidirectional within schema contract bounds.

Never assume current consumers handle all historical messages. When transformations are required, preserve source payloads, transform versions, output digests/references, and validation results.

### Replaying with a new handler version

When replaying to fix a bug, document the handler version. Identical payloads can yield different outcomes under new logic. Determine:

- What semantic changes are expected?
- Must old projections/state be rebuilt?
- Are external side effects disabled during replay mode?
- Must old vs. new outputs be compared before committing?
- Can a small canary batch run first?

If replaying strictly to rebuild read models, decouple it from handlers that send emails, trigger payments, or create shipments.

## 15. Security, access control, and auditing in replay

Replays can access historical payloads containing personal, financial, or sensitive data. Replay tooling requires strict access controls and full auditing.

Controls to enforce:

- Only authorized roles may create or execute replays.
- Separate permissions for preview, approve, execute, pause, and delete.
- Scope limits by tenant, partition, and queue.
- Strong authentication and time-bound privileges for emergencies.
- Mask/redact payloads displayed in UIs or logs.
- Exclude secrets from replay manifests and command histories.
- Audit requester, approver, actor, timestamps, and scope.
- Retain replay manifests and outcomes per policy.
- Provide stop mechanisms and revoke temporary privileges upon completion.

Never use broad-admin shared replay tools where per-queue/topic and per-operation permissions can be enforced. In multi-tenant datasets, verify filters never pull one tenant's messages into another's scope.

## 16. Observing a replay run

Replays need dedicated dashboards and alerts so on-call engineers see speed, progress, errors, and system impact.

### Metrics to track

| Metric | Meaning |
|---|---|
| Replay selected count | Messages in the approved manifest |
| Replay processed/succeeded/failed | Progress and outcomes |
| Replay rate | Messages/second replayed |
| Replay remaining | Unprocessed message count |
| Retry count | Reprocessing attempts |
| DLQ ingress/egress | Newly failed vs. redriven messages |
| Consumer lag/oldest age | Backlog and processing delay |
| Dependency latency/error | Impact on databases/providers |
| Idempotency hit/duplicate suppressed | Duplicate actions prevented |
| Reconciliation matched/unmatched | Reconciliation outcomes |
| Compensation count | Compensating actions executed |
| Pause/stop events | Pauses and their reasons |

Dashboards should filter by replay ID, incident ID, consumer, queue/topic, and handler version. Never look solely at aggregate consumer throughput, as normal production traffic can mask replay impact.

### Alerts during risky replays

- Dependency latency/errors breach thresholds.
- Replay rate exceeds approved cap.
- DLQ ingress rises instead of dropping.
- Duplicates or idempotency conflicts spike.
- Consumer lag/oldest age climbs abnormally.
- Unmatched reconciliation records exceed thresholds.
- Replay stalls without progress for a set period.
- Replay runs outside approved windows or manifest scope.

Every alert needs an owner and clear action: throttle rate, pause, stop, escalate, or initiate reconciliation.

## 17. Runbook for controlled message replay

Runbooks must cover everything from replay request through reconciliation closure. On-call engineers should never have to guess broker commands or business rules mid-incident.

### Phase A: Request and classification

1. Create an incident, change, or replay request ID.
2. Record reason, impact, and replay goal.
3. Identify message source, consumer, and failure window.
4. Classify root cause and confirm remediation.
5. Identify side effects that may have already occurred.

### Phase B: Preparation

1. Preview message set and generate a manifest.
2. Verify schema/handler compatibility.
3. Confirm idempotency and ordering protections.
4. Check dependency capacity and quotas.
5. Set batch size, rate limit, and concurrency.
6. Prepare dashboards, alerts, and stop conditions.
7. Identify authoritative reconciliation sources and owners.
8. Obtain approvals commensurate with risk.

### Phase C: Execution

1. Run a small batch or canary.
2. Verify broker outcomes and side effects.
3. Check dependency latency, errors, and SLIs.
4. Ramp rates gradually if guardrails hold.
5. Record checkpoints and per-batch stats.
6. Pause immediately on threshold breaches or detected duplicates/corruption.

### Phase D: Reconciliation and closure

1. Compare operation IDs against authoritative sources.
2. Classify matched, duplicate, pending, compensated, and unmatched outcomes.
3. Assign owners to unresolved exceptions.
4. Confirm any remaining DLQ messages have clear reasons.
5. Revoke temporary replay permissions.
6. Archive manifest, timeline, metrics, and approvals.
7. Close the replay run once completion criteria pass.

## 18. Example: replaying order confirmation messages

A database connectivity outage caused failures in the `OrderConfirmed` consumer. Some messages retried repeatedly and moved to a DLQ. After database recovery and consumer patching, the team must redrive messages to update fulfillment projections and send confirmation notifications.

**Classification:** The team identifies a transient database connection outage compounded by a retry-handling bug. Logs reveal some messages may have committed order state before consumer crashes. Thus, they cannot assume DLQ messages had zero side effects.

**Scope:** They snapshot a message list filtered by incident ID, event type, and order ID. Messages already showing matching fulfillment events are excluded; ambiguous cases route to pre-replay reconciliation.

**Preflight:** The updated consumer supports older schemas. Idempotency keys combine order ID, event type, and business version. Email notifications maintain separate idempotency to avoid double-sending. Replay rate is capped against database and email provider capacity.

**Execution:** A small canary batch runs first to verify projections and notifications. Once passing, checkpointed batches redrive while dashboards track replay rate, DLQ counts, DB latency, suppressed duplicates, and unmatched orders.

**Reconciliation:** Order state, fulfillment projections, and notification delivery logs are cross-checked. Completed orders are marked matched; missing projections are processed; previously sent notifications are deduplicated; unknown cases route to manual review.

**Closure:** The team archives the replay manifest, consumer version, succeeded/failed/skipped counts, reconciliation results, and open exceptions. Temporary replay privileges are revoked and runbooks updated.

This demonstrates why broker ACKs or successful redrives alone never prove accurate order state. Side effects must be verified and reconciled per operation against authoritative sources.

## 19. Replay plan template

The YAML template below illustrates scoping, limits, ownership, and reconciliation. Bracketed values must be filled from actual systems and approvals.

~~~yaml
message_replay:
  replay_id: "RPL-2026-017"
  incident_id: "INC-2026-204"
  source:
    type: "dead-letter-queue"
    name: "order-confirmed-dlq"
    consumer: "fulfillment-worker"
  selection:
    manifest: "[immutable manifest reference]"
    criteria:
      incident_id: "INC-2026-204"
      event_type: "OrderConfirmed"
    selected_count: "[preview count]"
    excluded_count: "[excluded count]"
  diagnosis:
    root_cause: "Database connection exhaustion"
    remediation_verified: true
    handler_version: "[consumer version]"
  safety:
    idempotency_key: "order_id:event_type:business_version"
    ordering_key: "order_id"
    schema_compatibility_verified: true
    external_side_effects_reviewed: true
  limits:
    batch_size: "[approved count]"
    max_messages_per_second: "[tested rate]"
    max_concurrency: "[tested concurrency]"
    stop_on_dependency_error_rate: "[threshold]"
    stop_on_reconciliation_mismatch: true
  approvals:
    requested_by: "[role]"
    approved_by: "[role]"
    data_owner: "[role]"
  execution:
    started_at: "[timestamp]"
    checkpoint: "[checkpoint reference]"
    succeeded: 0
    failed: 0
    skipped: 0
    status: "planned"
  reconciliation:
    source_of_truth: "order-database"
    matched: 0
    unmatched: 0
    duplicate_suppressed: 0
    manual_review: 0
  closure:
    owner: "[service owner]"
    evidence: "[reconciliation report]"
    status: "open"
~~~

This template is illustrative, not a universal broker schema. Never store sensitive payloads, credentials, or tokens in manifests; use access-controlled references.

## 20. Evidence required in Operational Readiness Review

ORR must verify the team can replay messages without repeating side effects, overloading dependencies, or corrupting business state.

| Topic | Evidence to review | Evaluation question |
|---|---|---|
| Message lifecycle | State transitions, ack/commit behavior, and failure modes | Could messages trigger side effects before failing? |
| Retry/DLQ | Retry policy, backoff, max attempts, and DLQ metadata | Are transient errors separated from poison messages? |
| Replay scope | Selection criteria, manifests, and previews | Do operators know exactly which messages will replay? |
| Root cause | Incident analysis and remediation evidence | Are root causes resolved prior to redrive? |
| Idempotency | Keys, dedupe stores, retention, and duplicate tests | Can replays trigger side effects twice? |
| Ordering/schema | Partitions/keys, sequences, and compatibility matrix | Can older messages overwrite newer state? |
| Rate/capacity | Load tests, rate limits, concurrency, and stop conditions | Could replays overload dependencies? |
| Tool/access | Roles, approvals, audits, and replay command history | Who can preview, approve, execute, or pause? |
| Observability | Replay dashboards, lag, DLQ, duplicates, and dependency metrics | Can on-call see progress and system impact? |
| Reconciliation | Sources of truth, reports, and exception owners | How do we verify final business correctness? |
| Compensation | Business procedures and idempotent compensation records | How are irreversible side effects handled? |
| Runbook/testing | Dry-runs, canaries, pause/resume, and failure drills | Have procedures been rehearsed? |
| Retention/audit | Original payload references, manifests, and replay history | Can we audit who ran what and why? |

### Minimum readiness criteria

Before service handover, demonstrate:

- Retry, redrive, replay, reprocess, and reconciliation are clearly distinguished.
- Message lifecycles and pre-ACK side effects are understood.
- DLQs retain sufficient metadata for triage and traceability.
- Replay scopes have criteria, previews, and immutable manifests.
- Root causes are resolved before replaying.
- Idempotency/deduplication is tested against real side effects.
- Ordering and schema compatibility are verified.
- Rates, batches, concurrency, checkpoints, and stop conditions are defined.
- Replays can be paused/stopped and safely resumed from checkpoints.
- Dashboards/alerts track progress, dependencies, and duplicates.
- Reconciliation defines sources of truth, outcomes, and owners.
- Compensation workflows cover irreversible side effects.
- Replay permissions enforce approvals, audits, and time limits.
- Runbooks and drill evidence are handed over.

If idempotency is missing or prior side effects are unknown, replays risk creating duplicates. Record this as a readiness risk requiring remediation before permitting business-impacting redrives.

## 21. Common mistakes

**Redriving the entire DLQ immediately after dependency recovery.** DLQs can contain poison messages, bad payloads, or already-applied messages. Classify and preview before redriving.

**Infinite retries.** Retry storms overload dependencies and mask permanent failures. Enforce retry budgets, backoff, and DLQs.

**Ignoring prior side effects.** Timeouts do not prove operations failed. Query authoritative sources and enforce idempotency.

**Using message ID as idempotency key for every flow.** Producers may emit new messages for the same operation. Use appropriate business operation keys.

**Replaying without preserving order.** Older events can overwrite newer state. Define aggregate keys, partitions, and sequences.

**Triggering external side effects during projection replays.** Rebuilding read models could resend emails or payments. Isolate projection-only handlers.

**No rate limits.** Replays can overload databases and providers. Enforce batching, concurrency caps, adaptive rates, and stop conditions.

**Editing original payloads without audits.** Destroys traceability of initial data. Preserve originals and link transformed versions.

**Trusting broker ACKs alone.** ACKs do not guarantee accurate business state. Reconcile against authoritative sources.

**Closing replays with unknown states remaining.** Unresolved transactions carry ongoing risk. Assign owners and track to resolution.

## 22. Review wrap-up checklist

Before ORR signs off on replay and reconciliation readiness, verify:

- Message lifecycles and side-effect states are documented.
- Retryable/non-retryable errors and retry budgets are defined.
- DLQs retain metadata, payload references, and failure histories.
- Replays enforce incident/change IDs, owners, scope, and approvals.
- Message sets are previewed, snapshotted, and reproducible.
- Root causes are verified fixed before replay.
- Idempotency/deduplication protects all side effects.
- Ordering keys, sequences, and schema compatibility are defined.
- Replay rates, batches, concurrency, and checkpoints are bounded.
- Pause/stop/resume controls are tested.
- Dashboards and alerts track replay progress, dependencies, DLQs, and duplicates.
- Reconciliation uses authoritative sources and checks completeness, uniqueness, and consistency.
- Compensation has owners and audit trails for irreversible side effects.
- Replay privileges are least-privilege, approved, and audited.
- Runbooks, test evidence, and ORR records are complete.
- Unresolved exceptions have explicit owners, deadlines, and statuses.

A replay completes only once messages are processed within approved scope and business outcomes are verified. Controlled procedures allow teams to recover interrupted work, prevent duplicate side effects, protect dependencies, and catch discrepancies through reconciliation. When scope, pace, access, and outcomes are fully recorded, replay becomes a verifiable operational capability rather than a risky manual intervention.
