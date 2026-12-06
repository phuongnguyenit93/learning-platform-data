# Verifying Compatibility Between Function Versions, Configurations, and Event Sources

> **Chapter: Serverless Deployment.** In module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime requirements, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud. This lesson focuses on serverless deployment: verifying whether a function version, runtime configuration, and event source can safely work together within the same release.

## 1. Why Must All Three Components Be Checked?

A serverless function does not operate in isolation. Processing outcomes depend on at least three parts:

- **Function version:** code, runtime, dependencies, handler, memory, timeout, and processing logic.
- **Configuration:** environment variables, secret references, feature flags, IAM permissions, concurrency, and operational parameters.
- **Event source:** trigger type, event schema, delivery semantics, batch size, retries, filtering, ordering, concurrency, and failure destination.

A new function may run fine when invoked directly yet fail under real events because the producer changed the schema, the trigger sends larger batches, IAM no longer permits reading objects, or retries create duplicate side effects. Conversely, the event source may deliver valid data yet the new function misreads config, uses an expired secret, or assumes the wrong event order.

Example:

1. Function v1 receives an order event with a `customerId` field.
2. The producer begins emitting v2 events with `customer.id` and adds a `currency` field.
3. Function v2 is deployed, yet the event source mapping still points to v1.
4. If v1 does not understand the new schema, messages start retrying or land in the DLQ.
5. When rolling the alias back to v1, v2 events still sitting in the queue continue being delivered to the old function.

Therefore, a serverless release must verify the **combination of function + config + event contract + trigger settings**, not merely check that code deployed successfully.

## 2. Overall Compatibility Model

A typical event flow:

~~~text
Producer / upstream service
          |
          v
 Event schema + envelope
          |
          v
 Event source
 Queue / Stream / HTTP / Schedule / Object event
          |
          v
 Trigger / event source mapping
          |
          v
 Function version or alias
          |
          +----> Runtime configuration / secrets
          |
          +----> IAM identity / downstream permissions
          |
          v
 Business processing + side effects
          |
          +----> Database / API / object store
          |
          +----> Retry / DLQ / failure destination
~~~

Before releasing, check every boundary:

| Boundary | Compatibility Question |
| --- | --- |
| Producer → Event source | Does the producer send the right envelope, schema, and content type? |
| Event source → Trigger | Does the trigger support this event type, batching, filter, and delivery mode? |
| Trigger → Function | Does the actual payload match the format the function expects? |
| Function → Config | Are all required keys, data types, and defaults valid? |
| Function → Secret/IAM | Does the function have valid permissions and credentials to reach dependencies? |
| Function → Downstream | Are request/API contracts, timeouts, and idempotency compatible? |
| Function → Retry/DLQ | Are errors retried, acked, checkpointed, or sent to the DLQ with the right semantics? |

## 3. Distinguishing Function Version, Alias, and Event Source Configuration

Many serverless platforms support immutable versions or deployment slots. Terminology and semantics differ across providers; consult documentation for the platform in use.

| Component | Role | Common Changes |
| --- | --- | --- |
| Function version | Identifies a published code/runtime build | Handler, dependencies, runtime, memory, timeout |
| Alias/slot/stage | Stable name pointing to a version or deployment target | Traffic shifting, promotion, rollback |
| Runtime configuration | Values read by the application at runtime | Environment variables, feature flags, secret references |
| Event source mapping/trigger | Connects an event source to a function | Batch size, polling, filters, retries, concurrency |
| Event schema/contract | Defines payload and semantics | Fields, types, enums, event version, required/optional |
| Execution identity | Permissions used by the function while processing | Roles, policies, workload identity, resource permissions |

Do not lump everything into a single "function version." Some platforms snapshot part of configuration into a published version; trigger parameters, alias routing, or secret resolution may be managed separately. Release records should accurately capture what the platform actually versions.

### 3.1. Immutable Versions Enable Controlled Rollback

An immutable function version helps pinpoint the exact code that ran. An alias or stage can serve as a stable invocation point to:

- Gradually shift traffic to the new version.
- Keep endpoint/trigger references unchanged.
- Switch back to the previous version if gates fail.
- Decouple the function's logical name from a specific version.

However, switching an alias does not make already processed events vanish, reverse side effects, or alter schemas inside queues/streams. Queued events must still be compatible with whichever version the alias points to after rollback.

## 4. Event Contracts: Payloads and Business Meaning

An event contract is more than JSON structure. It includes:

- Event name and schema version.
- Meaning of each field.
- Required, optional, nullable, and default rules.
- Data types, units of measure, timezones, and formats.
- Valid enums and state transitions.
- Event ID, aggregate/entity ID, and correlation ID.
- Occurrence time versus emission/receipt time.
- Ordering, duplicate, and replay rules.
- Compatibility policies when adding/removing fields.

Two payloads with identical field names but different semantics are still incompatible. For instance, if `amount` was previously denominated in major currency units and a new version switches to minor units without changing the name or schema version, the function still parses it yet may record wrong transactions.

### 4.1. Illustrative Event Envelope

~~~json
{
  "id": "evt-10001",
  "type": "order.paid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T09:15:00Z",
  "producer": "checkout-api",
  "correlationId": "corr-781",
  "data": {
    "orderId": "ord-1001",
    "customer": {
      "id": "cus-201"
    },
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

This is a sample event. Real systems must explicitly define what unit `amount` uses, what timezone `occurredAt` uses, whether `id` remains stable across retries, and where schema versions are managed.

### 4.2. Adding and Removing Fields

| Schema Change | Risk | Common Rollout Approach |
| --- | --- | --- |
| Adding an optional field | Old consumers can ignore it if tolerant readers | Add first, verify consumers, then have producers emit it |
| Adding a required field | Old consumers lack a value to process | Clear semantic default or versioned event |
| Renaming a field | Old consumers may not find the field | Dual-write/dual-read phase, then deprecate the old field |
| Changing a data type | Parse/runtime error or wrong values | Create a new field or a new schema version |
| Removing a field | Old consumers may depend on it | Stop emitting, measure usage, wait out retention/replay window before removal |
| Adding an enum value | Exhaustive switches in old consumers may fail | Consumers must handle unknown values or version the event |
| Changing semantics | Business errors despite successful parsing | New contract version and consumer testing |

### 4.3. Tolerant Readers Have Limits

Consumers may ignore unknown fields, but must not ignore fields affecting money, permissions, state, or integrity. For unknown enums, choose safe behavior: controlled rejection, quarantine, or routing to a compatible handler; never guess state.

## 5. Delivery Semantics by Event Source Type

A single retry/ordering policy cannot be used across every trigger. You must identify the actual event source and the semantics guaranteed by the platform.

| Source | Typical Event Delivery | What to Verify |
| --- | --- | --- |
| Queue | Commonly at-least-once delivery | Duplicates, visibility/lease timeout, ack/delete, retries, and DLQ |
| Stream | By partition/shard or sequence | Ordering, checkpoint/offset, retry blocking, replay, and retention |
| HTTP/API | Synchronous or asynchronous invocation depending on config | Status/response contract, timeouts, caller/gateway retries |
| Object storage | Object create/update/delete notifications | Duplicates, version ID, object key encoding, event ordering |
| Scheduler/cron | Scheduled events | Missed runs, duplicate invocations, timezone, overlap, and idempotency |
| Pub/Sub/event bus | By subscription/filter/delivery policy | Retries, ack deadline, ordering key, dead-letter, and fan-out |
| Database change stream | Row/document or transaction log changes | Resume tokens, schema evolution, ordering, and snapshot boundaries |

A platform can offer different semantics depending on service and configuration. For instance, queues, streams, and event buses do not necessarily share the same ack, retry, or checkpoint mechanisms. Read the contract for the specific trigger instead of inferring from the label "event-driven."

## 6. Queue Triggers: Batching, Retries, and Visibility Timeouts

With queues, a function may receive multiple messages in one invocation. A failure on one message can cause the entire batch to be retried if the trigger does not support or has not configured partial batch responses.

Check:

- Batch size and maximum batching window.
- Function timeout relative to visibility/lease timeout.
- Maximum receive/retry count.
- Partial batch failure semantics.
- Dead-letter queue/redrive policy.
- Message retention and replay window.
- Message group/ordering key if the queue supports ordering.
- Idempotency key for each business operation.

### 6.1. Partial Batch Failure

Suppose a batch has 10 messages and the 7th message fails:

- If the function reports the entire batch failed, already succeeded messages may be redelivered.
- If the trigger supports partial batch responses, the function can report specifically which messages failed.
- If messages are acked/deleted too early before side effects commit, work can be lost.

Functions must acknowledge messages as successful only after processing and persisting required state per the contract. For partial failures, verify the exact response format and behavior of the event source mapping.

### 6.2. Timeouts and Retries

A key rule to verify is that the time a function takes to process a batch fits within the invocation timeout and aligns with the queue's visibility/lease timeout. If the visibility timeout expires before processing finishes, messages can be redelivered while the earlier invocation is still running.

Do not guess timeouts. Base them on p95/p99 processing time, batch size, cold starts, downstream latency, and retry margins; verify limits for the specific queue service.

### 6.3. A DLQ Is Not a Dumping Ground

A DLQ needs:

- An owner and alerts on message age/count.
- A triage workflow for data, code, permission, and dependency errors.
- Safe payload inspection tooling.
- Redrive/replay rules and idempotency checks.
- Appropriate retention.
- Schema compatibility when redriving old messages into a new function.

A message in the DLQ may carry an old schema or sensitive data. Do not replay in bulk before checking the consumer version and downstream side effects.

## 7. Stream Triggers: Ordering, Checkpoints, and Replay

With streams, a function typically reads per shard/partition and persists checkpoints or offsets. Error handling can affect subsequent events in the same shard/partition.

Check:

- Partition/shard key and ordering guarantees.
- When checkpoints/offsets are committed.
- Whether the function halts a shard when a record fails.
- How long retries can block subsequent records.
- Whether batch bisection or retry caps are supported.
- Which timestamp/sequence can be restarted from.
- Whether retention is long enough for rollback/repair.
- Whether parallelization factor or concurrency alters processing order.

### 7.1. Old Events Can Be Replayed After Rollback

If the new version processed part of a stream and then failed, upon switching back to the old version:

- Checkpoints may have advanced past some records.
- Failed records may be retried or replayed.
- Old records may still remain within retention.
- Downstream systems may have received side effects from the new version.

Thus, the old version must understand events that can be redelivered within the retention window. Otherwise, preserve the checkpoint/replay plan and roll forward a compatible consumer instead of rolling back blindly.

## 8. HTTP/API Triggers and Synchronous Invocations

HTTP triggers usually have clients waiting for responses. Compatibility must examine both requests and responses:

- Method, path, headers, content type.
- Required/optional fields and validation errors.
- Status codes and response bodies.
- Authentication/authorization.
- Timeouts at client, gateway, and function.
- CORS, payload size, and streaming responses if applicable.
- Client/gateway retries and idempotency.
- Rate limits and concurrency.

If a new function changes the response from 200 to 202 or alters the body structure, existing clients may fail even though the function health endpoint passes.

### 8.1. Synchronous and Asynchronous

Synchronous invocations return results to the caller. Asynchronous invocations may only confirm receipt of the event, while the function processes in the background. Both modes have different error semantics:

- With sync, callers may retry on timeout or 5xx.
- With async, the platform may retry and send to a failure destination after several attempts.
- A timeout does not prove the function did not create side effects.

Do not retry a request that creates a payment/order without an idempotency key or a way to query transaction status.

## 9. Object Storage, Schedulers, and Event Buses

### 9.1. Object Storage Triggers

Functions processing objects should check:

- Bucket/container and prefix/suffix filters.
- Object key encoding and special characters.
- Object version IDs and overwrite semantics.
- Whether events can duplicate or arrive out of order.
- Whether the object still exists when the function processes it.
- Permissions to read objects and metadata.
- File size, multipart uploads, and formats.

If an event carries only the key, the function may read an object overwritten after the event was emitted. If business logic needs the exact content at event time, use version IDs or immutable object keys.

### 9.2. Scheduler Triggers

Check:

- Timezone and daylight saving behavior if applicable.
- Whether schedules can fire twice or late.
- Whether missed invocations happen during platform outages.
- Whether two invocations can overlap.
- Whether jobs need locks/leases or per-period idempotency keys.
- Whether changing the schedule re-runs past periods.

Do not assume each scheduled tick produces exactly one invocation. Jobs must be aware of the business period and prevent duplicate processing.

### 9.3. Event Buses and Fan-Out

An event can be delivered to multiple subscriptions. Changing producer schemas can affect consumers that the releasing team does not directly manage.

Before making changes:

- Check the schema registry/contract.
- List active consumers/subscriptions.
- Identify old consumers still within retention/replay windows.
- Use versioned event types or additive changes.
- Maintain contract tests for critical consumers.
- Monitor delivery failures per subscription.

## 10. Runtime Configuration Must Be Compatible with the Function Version

A new function version may require new config keys, new data types, or new secrets. Missing config can cause the function to fail immediately on startup or only fail when a rare event branch runs.

Each config key should specify:

- Name, data type, unit, and range.
- Required vs. optional.
- Default with clear semantics.
- Function version that starts requiring it.
- Allowed environments/regions.
- Config source and revision.
- Whether restart/redeploy is needed or reload is supported.

### 10.1. Config Compatibility Matrix

| Function | Old Config | New Config | Outcome to Verify |
| --- | --- | --- | --- |
| v1 | Supported | Supported if old keys are retained | Can roll back to v1 when new config is promoted |
| v2 | Supported during migration | Supported | Main candidate |
| v1 | Missing keys v1 requires | Unsupported | Rollback may fail |
| v2 | Missing new required keys | Unsupported | Must not promote |

Do not remove old config keys in the same first release that introduces new keys if aliases/triggers can still invoke the old function.

### 10.2. Expand–Migrate–Contract for Configuration

1. Add new keys while retaining old keys.
2. Deploy a function capable of reading both.
3. Switch config sources to the new keys.
4. Verify all actively invoked versions work.
5. Wait out the rollback window and required event retention/replay windows.
6. Remove old keys in a subsequent release.

If configuration consists of environment variables snapshotted into the function version, publish a new version after updating config and record the exact revision.

## 11. Secrets, IAM, and Event Source Permissions

A function version may run under an execution role or workload identity. Event source mappings may need permissions to poll/consume; the function may need permissions to read objects, write to databases, or publish events.

Distinguish both sides:

- **Trigger/source permissions:** the platform or mapping is allowed to read events from a queue/stream/bucket.
- **Function execution permissions:** code is allowed to call downstream services and read secrets.

Check:

- Role/identity matches the environment.
- Trust policy allows the right service/trigger.
- Resource ARNs/namespaces/buckets/topics are properly scoped.
- Secret references are active and unexpired.
- KMS/key policies allow decryption if needed.
- New permissions are active by the time the function starts processing.
- Old permissions are not removed before the old version stops running.

A release can pass unit tests yet fail in production because IAM policies were not updated. Test permissions using real identities in staging or an equivalent test environment; never embed long-lived credentials in event payloads.

## 12. Trigger Configuration Is Also Part of the Release

Beyond code and config, event source mapping attributes can dramatically alter behavior:

- Batch size and batching window.
- Maximum concurrency/reserved concurrency.
- Polling/scaling configuration.
- Filter criteria.
- Retry limit and event age limit.
- DLQ or on-failure destination.
- Bisect batch and partial batch response.
- Starting position/checkpoint.
- Mapping enabled/disabled state.

Changing batch size from 1 to 100 can push a function into memory/timeout limits without a single code change. Raising concurrency can exceed database connection limits. Changing filters can cause an event type to stop being processed.

### 12.1. End-to-End Capacity Verification

Evaluate:

- Maximum function concurrency.
- Queue/stream throughput and backlog.
- Downstream connection pools/rate limits.
- Batch processing duration.
- Memory and ephemeral storage.
- Cold starts and runtime initialization.
- Retry duration and backlog recovery time.

Do not raise trigger concurrency solely to drain a backlog if downstream systems lack capacity. That can turn a manageable backlog into a database or API outage.

## 13. Version Routing, Aliases, and Progressive Delivery

On platforms supporting versions/aliases or deployment stages, you can deploy as follows:

1. Publish an immutable new function version.
2. Attach appropriate config and permissions.
3. Run direct tests on the candidate with representative payloads.
4. Shift a portion of invocations to the candidate if the platform supports weighted routing.
5. Observe errors, latency, throttling, and business outcomes.
6. Promote the alias/trigger to the new version when gates pass.

### 13.1. Canary for Synchronous Invocations

For HTTP/APIs or sync invocations with a supporting routing layer:

- Select cohorts by user/tenant/region/header.
- Attach version to logs/traces.
- Keep a stable control group.
- Compare business outcomes and errors/latency.
- Increase traffic in bounded steps.

Do not assume every serverless platform supports alias-based traffic splitting for every trigger type. Verify whether triggers invoke the alias/stage or call a version/function ARN directly.

### 13.2. Canary for Queues/Streams

Queues and streams have different semantics than HTTP. Do not arbitrarily attach two independent consumers to the same source just to split 10/90, as this can cause:

- Each consumer receiving the same messages (if using different subscriptions/groups).
- Contention or altered partition ownership.
- Broken ordering.
- Duplicate side effects.
- Inconsistent checkpoints/offsets.

Controlled ways to validate a candidate can include:

- Shadow copy/test topic if events can be safely copied.
- Cohort filtering by key/tenant.
- Versioned queues/topics and controlled producer routing.
- Weighted aliases if supported by the platform with verified semantics.
- Replaying a set of anonymized or synthetic events in an isolated environment.

Pick an approach suited to the specific queue/stream and prevent shadow consumers from generating production side effects.

## 14. Serverless Rollback Does Not Undo Processed Events

When rolling back an alias or stage to the old version:

- New invocations may go to the old version.
- In-flight invocations may still complete on the new version.
- Retried messages may be redelivered to the old version.
- Events waiting in queues/streams do not automatically change schema.
- Side effects already created by the new version persist.
- Checkpoints/offsets may already have advanced.

Therefore, rolling back a function version requires checking:

1. Does the old version understand waiting new events?
2. Is the old config still valid and are secrets still active?
3. Are the old version's IAM permissions sufficient?
4. Are trigger retry/timeout/batch settings compatible?
5. Could partially processed events be redelivered?
6. Do side effects have idempotency or reconciliation?
7. Can checkpoints/offsets resume safely?

If answers are unclear, pause triggers/promotion per the runbook, preserve events, and investigate before switching the alias.

### 14.1. In-Flight Invocations

Switching an alias does not necessarily halt running invocations. A long-running invocation may continue using the version/config resolved when it began. Check platform semantics, maximum timeout, and drain duration before revoking permissions or secrets that invocation needs.

### 14.2. Queue Backlogs After Rollback

Backlogs may contain events created while the new version was live. If producers already switched schemas, the old function may be unable to process the backlog. Three options exist:

- Maintain a consumer compatible with both old and new schemas.
- Transform/re-enqueue events through an audited migration step.
- Roll forward a consumer capable of processing the new schema.

Do not purge backlogs or replay everything without verifying duplicates and side effects.

## 15. Idempotency and Side Effects

Event sources can redeliver events. Functions must be designed so the same business event does not generate duplicate side effects.

Techniques:

- Stable event IDs.
- Idempotency keys per business operation.
- Conditional writes/unique constraints.
- Inbox/outbox pattern.
- Deduplication store with appropriate retention.
- State machines governing state transitions.
- Reconciliation with external providers.

Pseudocode example:

~~~typescript
async function handleOrderPaid(event) {
  const key = event.id;

  const claimed = await idempotencyStore.claim(key);
  if (!claimed) {
    return { status: "duplicate_ignored" };
  }

  try {
    await ledger.recordPayment({
      orderId: event.data.orderId,
      amount: event.data.amount,
      currency: event.data.currency,
      idempotencyKey: key
    });
    await idempotencyStore.complete(key);
    return { status: "processed" };
  } catch (error) {
    await idempotencyStore.releaseOrMarkRetryable(key);
    throw error;
  }
}
~~~

This is pseudocode. Claiming, committing to the ledger, and marking completion must be designed to avoid gaps that lose events or duplicate side effects. If a shared transaction is not possible, use a state machine/inbox pattern and recovery for pending states.

## 16. Compatibility Test Matrix

Before release, test multiple combinations rather than only testing the new version with new events.

| Function | Old Event Schema | New Event Schema | Old Config | New Config |
| --- | --- | --- | --- | --- |
| v1 | Must pass | Must pass if v1 still receives new events | Must pass | Must pass if rollback target uses new config |
| v2 | Must pass during migration window | Must pass | Must pass if config rollback is needed | Must pass |

Not every cell needs indefinite support. Document the compatibility window and deprecation criteria:

- v1 accepts v1/v2 schemas during producer migration.
- v2 accepts v1/v2 schemas during consumer migration.
- Old/new configs retain compatible keys for actively invoked versions.
- Old/new triggers have valid retries, batching, and permissions.

### 16.1. Edge-Case Testing

- Optional field missing.
- New field set to null.
- Unrecognized enum value.
- Out-of-order timestamps.
- Duplicate event IDs.
- Late-arriving or replayed events.
- Malformed/oversized payloads.
- Batch containing one failing record.
- Downstream timeout after side effects may have committed.
- Expired secret or denied permission.
- New config key missing or wrong type.
- Function timeout/throttling/cold start.

### 16.2. Producer–Consumer Contract Testing

Producers must verify events are emitted with the right schema/version. Consumers must verify they can read promised schemas. With multiple consumers, use a schema registry or consumer-driven contracts to see which consumers still depend on a field slated for removal.

Tests must not merely confirm JSON parses. Verify business semantics, state transitions, units, authorization, and side effects.

## 17. Observability by Function Version, Config, and Event Source

Release dashboards should separate:

| Layer | Indicators |
| --- | --- |
| Function | Invocations, errors, duration p50/p95/p99, throttles, concurrent executions, cold starts |
| Runtime/config | Init errors, config validation failures, secret access errors, config revision |
| Event source | Queue age/backlog, iterator age/lag, delivery failures, batch size, retry count |
| Retry/DLQ | Retry attempts, DLQ depth/age, redrive count, partial batch failures |
| Business | Order/payment/job completions, duplicate side effects, data mismatches |
| Downstream | DB latency/connections, API errors, rate limits, timeouts |
| Release | Function version, alias/stage, config revision, trigger mapping revision |

Attach version/config revision/event schema version to logs or traces to pinpoint failing combinations. Avoid putting sensitive event payloads or plaintext customer identifiers in metric labels.

### 17.1. Signals Requiring Pause or Rollback

- Errors/throttles rise after alias switch.
- Queue age or stream lag climbs continuously.
- DLQ grows with the same schema/exception.
- Repeated batch failures on the same record.
- Business completions drop or duplicates rise.
- Config/secret/IAM initialization failures.
- Old consumer fails to read new events.
- Downstream saturation due to concurrency/batch changes.

Missing metrics or ingestion lag must not be treated as a pass. Pause promotion when data is insufficient to evaluate critical gates.

## 18. Safe Release Workflow

### Phase A — Contract Preparation

1. Record schema/event versions and consumer inventory.
2. Identify trigger delivery semantics.
3. Verify old/new function versions against old/new events.
4. Verify config keys, secret references, and IAM permissions.
5. Check retries, batching, checkpoints, DLQ, and idempotency.

### Phase B — Candidate Release

1. Build and publish an immutable function artifact.
2. Publish the function version or deployment slot.
3. Create a compatible config revision.
4. Check execution role and trigger/source permissions.
5. Test with synthetic events or safe copies.
6. Prevent tests from creating unintended production side effects.

### Phase C — Shifting Traffic/Triggers

1. Update the alias, stage, or trigger target using the platform's mechanism.
2. Start with a small cohort/weight if the trigger type supports it.
3. Keep producer/event contracts compatible throughout the migration window.
4. Monitor function, trigger, retry, DLQ, and business metrics.
5. Increase exposure only when sample counts and gates pass.

### Phase D — Completion

1. Confirm the new consumer handles backlogs and replay windows.
2. Confirm no invocations/consumers still use the old version if preparing to retire it.
3. Only then deprecate old schemas/config keys.
4. Save release records, compatibility evidence, and rollback boundaries.

## 19. Applying Recreate, Rolling, Blue-Green, and Canary to Serverless

| Strategy | How to Apply | Considerations |
| --- | --- | --- |
| Recreate | Replace function/config/trigger target in one step or stop then switch | Can create a processing gap while trigger is disabled or new version initializes; backlogs/retries persist |
| Rolling Update | Update functions/consumers/regions or mappings sequentially | Mixed versions can exist; every version must be event/config compatible during transition |
| Blue-Green | Keep two function versions/slots, test Green separately, then switch alias/trigger | Requires controlling side effects, trigger ownership, duplicate processing, and backlogs |
| Canary | Shift a portion of invocations/cohorts to candidate and increase gradually | Depends on trigger routing support; queues/streams cannot arbitrarily split consumers |

### 19.1. Recreate

Recreate fits low-traffic functions or cases where a brief pause is acceptable. Before disabling a trigger, determine whether events are retained, dropped, retried, or expired. For queues, backlogs may grow; for schedulers, scheduled invocations may be missed depending on the platform.

### 19.2. Rolling Update

Functions/regions/consumer groups can be updated sequentially. During the mixed-version window, producers must emit events understood by every active consumer. Do not delete config keys or permissions used by the old version prematurely.

### 19.3. Blue-Green

Keep old and new function versions. Use aliases/stages or separate trigger mappings to validate the candidate. Avoid having two consumers simultaneously process one production queue without clear distribution/ownership and idempotency.

### 19.4. Canary

Best suited for HTTP invocations or platforms supporting weighted aliases. For queues/streams, use cohorts/filters/topic copies or safe replay instead of blindly duplicating consumers. Increase traffic only when business outcomes and trigger health pass.

## 20. Hands-On Exercise: Upgrading an Order Event Consumer

### Context

An `order-processor` v1 function receives events:

~~~json
{
  "eventType": "order.paid",
  "orderId": "ord-1001",
  "amount": 125000
}
~~~

The producer is preparing to emit schema v2:

~~~json
{
  "type": "order.paid",
  "schemaVersion": 2,
  "id": "evt-10001",
  "data": {
    "orderId": "ord-1001",
    "amount": 125000,
    "currency": "VND"
  }
}
~~~

Function v2 requires config key `LEDGER_API_URL` and ledger write permissions. The trigger currently reads the queue in batches of 10, retries up to 5 times, and sends failed messages to a DLQ. The release plans to roll the alias back to v1 if business gates fail.

### Tasks

1. Identify incompatibilities between event v1 and v2.
2. Design phases so v1 and v2 safely handle events during the migration window.
3. Verify config, secrets, and IAM for function v2.
4. Identify batch/retry/visibility timeout and DLQ behaviors to test.
5. Design idempotency to avoid duplicate ledger writes on retries.
6. Define conditions for rolling the alias back to v1.
7. Explain what to do if v2 schema events remain in the queue after rollback.

### Solution Hints

Schema v2 changes the envelope from top-level `eventType` and `orderId` to `type`, `schemaVersion`, and `data.orderId`; v1 cannot be assumed able to read v2. You can first deploy a compatible v1 with an adapter reading both schemas, then deploy the v2 consumer; or use versioned event topics/queues and migrate producers in phases. Never emit schema v2 before every consumer reading that queue can parse it.

Verify `LEDGER_API_URL`, secret references, and execution role permissions to call the ledger in the right environment. Test batches with failing records, partial failure semantics, timeouts, and visibility/lease settings. Idempotency keys should bind to the event ID or business payment/order operation, persisting processing state durably before acknowledging message success.

Roll the alias back to v1 only when v1 understands all events that could still be in the queue or the queue has been safely drained/transformed. If the backlog contains schema v2, keep a compatible consumer or roll forward; never revert to v1 and let messages retry infinitely. Reconcile the ledger to determine which events already generated side effects before replaying.

## 21. Hands-On Exercise: Checkpointed Stream Consumer

### Context

A function reads a stream by shard. Version v2 improves processing, yet a record with a new schema throws an exception. Some shards have already checkpointed past earlier records, while other shards are retrying batches. The team wants to switch the alias back to v1.

### Tasks

1. Identify which checkpoints/sequences have been committed.
2. Check whether v1 understands the new record schema.
3. Determine whether retries are blocking subsequent records in the shards.
4. Assess side effects of records already processed by v2.
5. Choose rollback, record transformation, or roll-forward.

### Solution Hints

Do not switch the alias before verifying checkpoints and the trigger's replay behavior. Inspect the failing record, its schema version, and subsequent records. If v1 cannot understand the new schema, an alias rollback will not resolve the poison record. You can roll forward with a compatible parser, fix the producer contract, or transform records in an audited step. Reconcile side effects of already processed records to prevent duplicates during replay. Resume processing only once checkpoint/retry state and data integrity are clear.

## 22. Compatibility Checklist for Functions, Config, and Event Sources

### Function Version

- [ ] Artifacts/runtime/dependencies have defined versions and digests.
- [ ] Handlers and input/output contracts are verified.
- [ ] Old/new function versions have a clear compatibility window.
- [ ] Memory, timeout, concurrency, and ephemeral storage are appropriate.
- [ ] Cold start and initialization behavior have been measured.

### Configuration and Security

- [ ] Config keys have schemas, types, ranges, and defaults.
- [ ] Config revisions are tied to function releases.
- [ ] Secret references are active, environment-matched, and unexpired.
- [ ] Execution roles follow least privilege.
- [ ] Trigger/source permissions and function permissions are distinct.
- [ ] Old configs are not deleted while old versions can still run.

### Event Source and Contract

- [ ] Event schemas/versions and semantics are documented.
- [ ] Producer/consumer contract tests pass.
- [ ] Delivery semantics, ordering, and duplicate behavior are defined.
- [ ] Batch size/window, timeouts, and concurrency are verified.
- [ ] Retries, ack/checkpoints, partial failures, and DLQs are tested.
- [ ] Retention/replay windows are compatible with old/new consumers.
- [ ] Scheduler/object/HTTP trigger edge cases are verified if applicable.

### Release and Recovery

- [ ] Trigger targets point to the correct function version/alias/stage.
- [ ] Canary routing is supported by the trigger/platform.
- [ ] Candidate tests create no unintended production side effects.
- [ ] Dashboards separate function version, config revision, and event schema.
- [ ] Rollback targets can handle event backlogs and in-flight invocations.
- [ ] Idempotency/reconciliation protects side effects.
- [ ] Old schemas/configs are removed only after compatibility and replay windows expire.

## Remember

In serverless, a function version is only one part of a release. Runtime configuration, secrets, IAM permissions, event schemas, and trigger settings together determine whether a function can process real events safely. Identify each source's delivery semantics, test compatibility between old/new events and old/new functions, and version both configs and trigger mappings.

Queues and streams can retry, replay, batch, or retain backlogs after rollback; switching an alias does not reverse running invocations, checkpoints, or side effects. Design idempotency, DLQs, and reconciliation before releasing. Use weighted routing for HTTP if supported by the platform; for queues/streams, control ownership, ordering, and duplicates before running parallel consumers. Promote or roll back only when the function, config, secrets, trigger, and event contract are all compatible with the current data state.
