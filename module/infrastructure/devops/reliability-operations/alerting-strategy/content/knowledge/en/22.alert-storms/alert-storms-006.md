# Handling Notification Queues and Backlog After Recovery

When a major incident occurs, the alerting system can generate thousands of alerts and notifications in a short period. The notification gateway, chat worker, email sender, or on-call platform may become slow, rate-limited, or disconnected from providers. While the service is recovering, newer alerts may have already resolved while old notifications still sit in the queue. If workers send everything in old order without checking freshness and current state, on-call engineers will keep receiving a stream of stale failure notices.

In `DEVOPS_ALERTING_STRATEGY`, service recovery and notification pipeline recovery are two separate things to observe. The system must ensure active critical alerts still reach the right people while handling backlogged notifications according to an explicit policy. Draining a queue too fast can trigger a second notification storm, overload providers, or wake the on-call team with stale data. Draining too slowly prolongs the window where on-call engineers miss new alerts.

This lesson belongs to the **Alert Storms** chapter, focusing on managing backlogs during and after incidents. After this lesson, you can:

- Describe the notification lifecycle from alert source to provider and recipient.
- Distinguish queue depth, queue age, delivery latency, and resolved-notification backlogs.
- Estimate drain time and determine safe sending rates.
- Classify active notifications, stale notifications, duplicates, and undeliverable notifications.
- Use deduplication, idempotency, retries, backoff, and dead-letter queues properly.
- Prioritize notifications by severity, freshness, and impact.
- Prevent old backlogs from triggering a post-recovery notification storm.
- Monitor queue and provider health with actionable alerts.
- Execute runbooks for draining, replaying, expiring, and verifying recovery.

## 1. Notification Lifecycle and Where Backlogs Form

A firing alert does not mean the notification has reached the on-call engineer's device. In a common architecture, data flows through multiple components:

    Metric / log / event
            |
            v
      Alert rule engine
            |
            v
       Alertmanager
    (group / deduplicate /
       route / inhibit)
            |
            v
    Notification gateway
       or message queue
            |
            v
       Delivery workers
            |
            v
    Chat / email / pager API
            |
            v
       On-call recipient

Alertmanager may manage groups and notification retries via its own mechanism; an external notification gateway or queue may further persist and deliver events. Not every deployment has a dedicated queue. Determine accurately whether the backlog sits in Alertmanager, the gateway, broker, workers, or provider before taking action.

Backlogs typically form when incoming notification rate exceeds processing rate, workers go down, providers rate-limit requests, networks fail, or credentials expire. Backlogs can also grow when continuous retries retain failing messages.

Distinguish data types:

- **Alert state:** current status of the alert condition, e.g., firing or resolved.
- **Notification event:** a notification event created at a point in time.
- **Queue message:** a record waiting to be processed, containing enqueue time and delivery metadata.
- **Delivery attempt:** a single attempt by a worker to call the provider.
- **Provider acknowledgement:** confirmation from the provider; does not guarantee the recipient read it.
- **Recipient acknowledgement:** confirmation from the on-call engineer on the on-call platform if supported.

A message accepted by the provider does not mean the incident has been acknowledged. Similarly, a resolved alert does not automatically remove a notification already sitting in a queue unless the system has appropriate coalescing or revalidation logic.

## 2. Distinguishing Queue Depth, Queue Age, and Delivery Latency

Queue depth is the number of waiting messages. It is an easy signal to spot, yet insufficient for judging severity. A queue with 10,000 messages created in a few seconds differs from a queue with 200 messages waiting for 40 minutes.

Signals to track:

| Signal | Meaning | Operational question |
|---|---|---|
| Queue depth | Number of waiting messages | Is the backlog growing? |
| Oldest message age | Age of the oldest unprocessed message | How long have important notifications waited? |
| Enqueue rate | Rate at which messages enter the queue | How many notifications are sources generating? |
| Dequeue/delivery rate | Rate at which workers process or deliver | What is current processing capacity? |
| Delivery latency | Time from enqueue to provider acknowledgement | Are notifications arriving on time? |
| Retry rate | Rate of retry attempts | Is the provider or network failing? |
| DLQ depth | Messages moved to the dead-letter queue | Are there unrecoverable failure types? |
| Expired/stale count | Messages expired or gone stale | How many notifications are no longer useful? |

Queue depth can drop because workers deliver successfully, but also because messages are dropped or moved to a DLQ. Always cross-check depth against success counts, failure counts, expired counts, and DLQ depth.

Oldest message age is usually closer to recipient experience than queue depth. Even a small queue warrants an alert if a P1 message has waited past its deadline.

## 3. Measuring Arrival Rate, Processing Rate, and Drain Time

To determine whether a queue can self-recover, compare the arrival rate against the successful delivery rate.

Let:

- λ (lambda): rate of new messages arriving at the queue, in messages/second.
- μ (mu): rate of messages successfully processed, in messages/second.
- B: number of backlogged messages.
- T: estimated drain time.

If μ exceeds λ and rates are relatively stable, the queue shrinks at a net rate of μ − λ. Approximate drain time:

    T ≈ B / (μ - λ), when μ > λ

If sources have stopped emitting new messages, λ is near 0 and:

    T ≈ B / μ

For example, a queue holds 12,000 messages, workers successfully send 80 messages/second, and sources still emit 20 messages/second. The net reduction rate is 60 messages/second, giving a theoretical drain time of about 200 seconds. If μ is equal to or less than λ, the backlog will not shrink; reduce notification sources, scale worker capacity safely, or address whatever is throttling the provider.

This is an estimate, not a guarantee. Retries, rate limits, varying payload sizes, partition skew, and worker restarts alter actual throughput. Calculate separately per queue or priority lane if they have distinct processing capacities.

### Do Not Confuse Dequeue Rate with Delivery Success Rate

Workers may pull messages off the queue only to route them to retry or DLQ. If dashboards only measure dequeue rate, teams may think the backlog is clearing even though notifications are not being delivered. Measure at least:

- Messages accepted/enqueued.
- Delivery attempts.
- Provider accepted/success.
- Retries scheduled.
- Dead-lettered.
- Expired or suppressed by policy.

When using μ to estimate useful drain rate, use final policy-compliant completion rate rather than the rate workers read messages from the broker.

## 4. Determining Which Messages Remain Useful After Recovery

Not every backlogged notification should be resent. Evaluate the alert's current state, message age, and notification purpose.

Messages can be grouped into categories:

| Category | Example | Suggested action |
|---|---|---|
| Active and urgent | P1 still firing, unacknowledged | Prioritize immediate sending within safe limits |
| Active but superseded | Repeated firing alert with same dedup key | Merge or send only the latest state |
| Resolved before delivery | Alert stopped firing while message sat in queue | Send one resolved summary if needed for audit; expire stale firing per policy |
| Stale update notice | Repeat reminder for same incident with no new info | Coalesce or expire |
| No longer valid | Receiver deleted, route changed, incident closed | Revalidate; route for handling or expire with audit |
| Undeliverable after retries | Bad credentials or invalid payload | Move to DLQ and emit operational alert |

A message must carry enough metadata to decide: alert fingerprint or dedup key, service, severity, event status, event timestamp, enqueue timestamp, incident/reference ID, receiver, attempt count, and expiry time.

### Freshness and TTL

TTL (time to live) defines the maximum time a message remains eligible for delivery under policy. There is no single universal TTL across all notifications:

- A P1 page that is still firing may still need delivery even after a long wait, provided the alert is confirmed active and on-call has not acknowledged it.
- State-change notices may need to be retained for an audit trail.
- A stale periodic reminder usually holds no remaining value.
- An alert that resolved before delivery should generally not be sent as if the incident were still ongoing.

TTLs should reflect message type, severity, and purpose. When TTL expires, record the count, reason, and expired message type. Never silently drop messages so the team loses visibility into a notification outage window.

## 5. Checking Current State Before Replaying

After queue congestion, alert states may have changed. Replaying every message in chronological order easily sends out-of-date notifications.

A revalidation workflow might look like:

1. Read the message and validate schema, dedup key, event time, and expiry.
2. Query current alert or incident state from the authoritative source.
3. Check whether the message was already accepted by the provider.
4. Check whether the on-call engineer already acknowledged or the incident closed.
5. If the alert is still firing and undelivered, route to the priority lane.
6. If the alert has resolved, apply policy for a resolved summary or expire the stale firing notice.
7. If a newer event exists for the same dedup key, coalesce the older one per defined rules.
8. Record the decision: replay, coalesce, suppress, or expire.

Not every queue can directly query live alert state. Without a reliable API or state source, adopt a conservative policy: hold P1/P2 messages for manual inspection rather than blindly replaying stale notifications en masse.

### Handling Event Ordering

An alert may fire at 10:00, update at 10:05, and resolve at 10:12. If the queue delivers the resolved notice first and the stale firing notice afterward, the on-call engineer sees reversed state.

Use event timestamps, sequence/version numbers, or incident state so newer events are never overwritten by older ones. Within one dedup key, multiple updates can coalesce into the current state while keeping audit records if required by policy.

## 6. Deduplication, Coalescing, and Idempotency

These three mechanisms are related but distinct:

- **Deduplication:** identifies multiple messages describing the same event or alert instance to prevent duplicate sends.
- **Coalescing:** merges multiple updates into a single summary notification or keeps only the latest state.
- **Idempotency:** ensures reprocessing the same message causes no unintended additional side effects.

A dedup key can be built from stable fields such as alert fingerprint, incident ID, receiver, and notification type. Never include per-retry timestamps in the key, or every attempt becomes a distinct message.

Example notification key:

    service=checkout
    alertname=CheckoutHighErrorRatio
    environment=production
    region=ap-southeast-1
    receiver=checkout-oncall
    notification_type=firing

Avoid high-cardinality values or personal data in keys unless strictly necessary. Standardize key generation across producers and consumers so retries or replays do not cause duplicates.

### Idempotency in Delivery Workers

A worker may send a request to the provider, the provider accepts it, and the response gets lost on the network. Not knowing whether delivery succeeded, the worker may retry. If the provider supports an idempotency key, resend with the same key to prevent creating a second notification. If the provider does not support it, store delivery attempt and acknowledgement state, and recognize that end-to-end exactly-once delivery is rarely guaranteed across external systems.

Do not claim a queue delivers exactly once simply because the broker offers internal exactly-once mode. Real impact on providers and recipients still depends on APIs, networks, and how workers record outcomes.

### Coalescing After Recovery

When one incident produces many repeated updates, send a summary containing:

- Related alert or incident.
- Start time and resolved time.
- Duration of impact.
- Number of coalesced notifications.
- Current state.
- Remaining actions or runbook if the incident is still open.

Do not merge distinct incidents merely because they share the same service. Dedup keys and grouping must preserve operational boundaries.

## 7. Retries, Exponential Backoff, and Dead-Letter Queues

Retries help with transient errors like timeouts, HTTP 429, or provider 5xx responses. Continuous retries with no delay overload the provider further and tie up workers on messages that cannot succeed.

A retry strategy typically includes:

- Exponential backoff: increasing wait intervals after each failure.
- Jitter: adding randomness so workers do not retry in lockstep.
- Maximum attempts or maximum elapsed time.
- Classification of transient vs. permanent errors.
- Retry budget or cap on total retry volume.
- Dead-letter queue (DLQ) for messages exhausting retries or unprocessable automatically.

Illustrative backoff schedule:

    attempt 1: retry after 2 seconds
    attempt 2: retry after 4 seconds
    attempt 3: retry after 8 seconds
    attempt 4: retry after 16 seconds
    attempt 5: move to DLQ or delayed manual review

Real schedules need jitter, maximum caps, and alignment with provider limits. Do not rapidly retry a permanently rejected payload or a nonexistent receiver.

### Classifying Errors Before Retrying

| Error | Handling |
|---|---|
| Timeout, connection reset | Retry with backoff and jitter |
| HTTP 429 / rate limit | Respect `Retry-After` if present, reduce rate |
| Provider HTTP 5xx | Bounded retries |
| HTTP 400 from malformed payload | DLQ or fix schema; do not retry endlessly |
| HTTP 401/403 | Stop rapid retries, alert on credentials/permissions |
| Receiver does not exist | Revalidate routing, DLQ, or reassign owner |
| Message expired TTL | Expire per policy, record metric |
| Provider accepted but response lost | Retry idempotently if supported; otherwise assess duplicate risk |

### DLQs Require an Operational Process

A DLQ is not a permanent dumping ground. Every message should carry a reason code, original queue, attempt count, last error, timestamps, and incident or alert reference. Operations teams must:

1. Monitor DLQ depth and oldest message age.
2. Categorize causes by provider, schema, credentials, or receiver.
3. Fix the underlying cause before replaying.
4. Replay in small batches with rate limits and idempotency.
5. Record counts of recovered, expired, or discarded messages per policy.
6. Alert owners if the DLQ contains P1/P2 items or exceeds handling deadlines.

Do not immediately replay the entire DLQ as soon as credentials are fixed. Messages may be stale or incidents already closed; revalidate before redelivery.

## 8. Prioritizing Messages During Drain

When a queue holds mixed notification types, strict FIFO can trap a new P1 page behind thousands of stale reminders. Separate lanes by severity or purpose:

- Active, unacknowledged Critical/P1.
- Active High/P2.
- Incident updates carrying new information.
- Resolved summaries or recovery notices.
- Reminders and non-urgent notifications.

Priority should not rely solely on the severity label. Check whether the alert is still firing, the incident is open, the message is unexpired, and on-call has acknowledged.

Priority policies must prevent starvation: if the P1 lane receives continuous traffic, lower lanes must not starve indefinitely. Reserve a slice of capacity per lane or use weighted fair scheduling depending on system architecture.

### Do Not Let Resolved Messages Crowd Out Active Firing Alerts

During backlog recovery, resolved notifications can spike as services recover. If each resolved event is sent individually, on-call engineers receive thousands of clearance messages while a new active alert waits.

Mitigations:

- Batch resolved events by incident, service, or alert group.
- Send summaries in batches after critical backlogs clear.
- Keep audit events in storage rather than sending every event to a pager.
- Enforce TTLs on old reminders and superseded updates.
- Ensure new active firing alerts get policy priority.

Resolved notifications remain valuable for closing incident lifecycles and confirming service recovery. Preserve that information via summaries or incident timelines even when skipping individual messages.

## 9. Rate Limits and Safe Drain Speed

Draining a queue as fast as possible is not the right goal. Providers enforce quotas, chat rooms have limits, on-call platforms rate-limit calls, and humans have finite attention.

Drain rate must balance:

- Provider quotas and `Retry-After` headers.
- Delivery worker concurrency.
- Connections and timeouts to the provider.
- New incoming queue arrival rate.
- Message severity and freshness.
- How many notifications a person or team can absorb.
- Handling and acknowledgement time.
- Per-tenant, per-team, per-channel, or per-integration limits.

A safe approach is increasing concurrency in small steps while watching success rate, 429s, latency, retry rate, and backlog age. When providers start returning 429s or errors rise, throttle down instead of adding workers.

### Example Drain Rate Tuning

Suppose a provider allows 60 requests/second per integration. Steady traffic is 25 requests/second and new queue arrival rate is 5 messages/second. The team can start draining at 30–35 requests/second, observe responses, and step up cautiously within quota. Never set worker concurrency to immediately push 60 requests/second, because retries and new traffic share the same quota.

If one notification fans out to multiple channels, count quota against actual provider requests rather than just messages dequeued.

### Backpressure

Backpressure slows down producers or consumers when downstream cannot safely keep up. Examples:

- Rate-limiting enqueue from reminder generators.
- Coalescing duplicate notifications before enqueueing.
- Pausing non-urgent message categories.
- Reducing worker concurrency on provider rate limits.
- Using circuit breakers to pause calls to failing providers.
- Keeping P1/P2 in a dedicated lane with protected capacity.

Never drop critical alerts just to turn queue dashboards green. When shedding messages is unavoidable, apply only approved policies for coalescable or expirable message types, and record metrics and audit events.

## 10. Alerting on Notification Pipeline Health

The notification pipeline needs alerts on itself. If a queue backs up and the team only learns about it when on-call engineers complain, the alerting path lacks observability.

These example metrics represent gateway- or worker-emitted metrics, not built-in Prometheus defaults:

    notification_queue_depth{queue="pager-critical"}
    notification_queue_oldest_age_seconds{queue="pager-critical"}
    notification_enqueue_total{priority="critical"}
    notification_delivery_success_total{provider="oncall"}
    notification_delivery_failure_total{provider="oncall",reason="rate_limited"}
    notification_delivery_latency_seconds{provider="oncall"}
    notification_retry_total{provider="oncall"}
    notification_dlq_depth{queue="pager-critical"}
    notification_expired_total{priority="low"}

Use counters via `rate` or `increase` in alert rules. Inspect depth and oldest-age gauges per queue and priority.

Example backlog age alert:

    - alert: CriticalNotificationQueueTooOld
      expr: notification_queue_oldest_age_seconds{queue="pager-critical"} > 60
      for: 2m
      labels:
        severity: page
        team: alerting-platform
      annotations:
        summary: Critical notifications are waiting too long
        description: Check delivery workers, provider rate limits and queue health.
        runbook_url: https://runbooks.example.invalid/alerting/notification-backlog

The 60-second threshold is illustrative. Notification delivery targets must align with severity, on-call SLAs, and provider behavior. For P1, allowable wait times may be much shorter.

### Queue Depth and Oldest Age Alerts Complement Each Other

- Queue depth rising while oldest age stays low: likely a fresh burst with workers still clearing quickly.
- Queue depth flat while oldest age climbs: likely a stuck partition or blocked message.
- Depth falling while DLQ rises: messages are failing out, not necessarily recovering delivery.
- Delivery successes rising while oldest age stays flat: workers may be draining newer messages while a stale poison message blocks older items.
- Oldest age low while delivery latency is high: provider is responding slowly even before large queues accumulate.

Alerts need proper `queue`, `priority`, `provider`, and `owner` labels to route to the pipeline-owning team.

## 11. Handling Backlogged Notifications After Service Recovery

When service SLIs return to normal, notification queues may still hold backlogs. Service state and delivery pipeline state must be evaluated independently.

Before draining, confirm:

1. Services have recovered per SLI/SLO and alert states are updated.
2. Notification providers and network paths are stable.
3. Queue arrival rate no longer exceeds processing capacity.
4. Workers are running the right version with valid credentials.
5. Retry policies will not trigger loops or request bursts.
6. Queued messages have valid event times, enqueue times, and dedup keys.
7. Current firing alerts can be distinguished from stale resolved events.
8. An owner is responsible for deciding replay, coalesce, or expiry actions.

### Post-Recovery Drain Runbook

A practical procedure:

1. **Freeze non-essential changes:** avoid modifying routing, templates, and retry policies during drain.
2. **Snapshot initial state:** capture depth, oldest age, arrival rate, delivery success, retries, DLQ, and provider status.
3. **Classify backlog:** separate active P1/P2 firing alerts, resolved incidents, duplicates, stale reminders, and errored messages.
4. **Revalidate state:** look up live alert/incident state for messages slated for delivery.
5. **Protect the critical lane:** ensure valid active pages go out first without being blocked by low-priority backlogs.
6. **Coalesce duplicate messages:** retain the latest state per dedup key and record the merged count.
7. **Expire valueless notices:** apply TTLs and log reasons; never delete silently.
8. **Start draining slowly:** use a rate limit at or below known safe quota.
9. **Step up gradually:** increase concurrency only while success rate and provider latency stay stable.
10. **Watch DLQ and retries:** pause if permanent errors or DLQ counts spike unexpectedly.
11. **Send recovery summary:** report queue status and counts of delivered, coalesced, and expired events.
12. **Confirm completion:** queue depth and oldest age are back within thresholds, delivery success is steady, DLQ is processed, and no critical notifications were missed.

If live alert state cannot be queried, do not bulk-replay stale pages. Hold high-priority messages for controlled inspection and explicitly document data limitations.

## 12. Stale Firing, Stale Resolved, and Recovery Notices

A frequent post-outage issue is on-call engineers receiving a delayed firing notice followed immediately by resolved, or the reverse. Content and ordering must make current state unmistakable.

Policy options:

| State at drain time | Action |
|---|---|
| Alert still firing | Send current notification if undelivered/unacknowledged |
| Alert firing but already acknowledged | Update incident per policy; avoid repeat pages |
| Alert resolved and never delivered | Send summary if event requires audit or caused impact; expire stale page per policy |
| Alert resolved, firing was already delivered | Send resolved update or update incident |
| Multiple firing/resolved with same dedup key | Coalesce to latest state and timeline |
| Incident already closed | Do not reopen just from replaying stale messages; save audit record |
| Message state indeterminate | Route to manual review or DLQ; do not auto-replay en masse |

Recovery notices should list incident timeframe, affected services/regions, resolved timestamp, current status, and remaining follow-up items. Never use a resolved notice to hide the fact that a critical notification was never delivered.

### Keeping Evidence of Expired Notifications

Expiring means the message is no longer sent to recipients under policy. It does not mean deleting history. Save audit records with dedup key, alert reference, event time, enqueue time, expiry reason, policy version, and automated or approver decision.

This answers whether any critical alert expired undelivered during a provider outage.

## 13. Preventing a Second Notification Storm

Once a provider recovers, abruptly raising worker concurrency can flush thousands of messages at once, creating a brand-new storm even though services are healthy.

Safeguards:

- Keep critical and low-priority traffic in separate lanes.
- Coalesce duplicate reminders and updates by incident.
- Rate-limit per provider, tenant, team, and channel.
- Respect `Retry-After` and provider caps.
- Drain in small batches and ramp gradually.
- Cap pages per team within short windows, with policy exceptions for distinct critical alerts.
- Send summaries for resolved backlogs rather than every stale event.
- Monitor feedback from on-call platforms and recipients.
- Pause drain if providers return 429s, timeouts, or rising errors.

Do not collapse every alert for a service into a single notification. One incident can encompass distinct symptoms requiring different owners. Grouping must preserve meaningful dimensions such as `alertname`, `service`, `cluster`, or `incident` as designed.

## 14. When a Queue Partition Is Stuck or Has a Poison Message

A persistently failing message can lock a partition or worker in a retry loop. If the broker enforces per-partition ordering, a single poison message can block every message behind it in that partition.

Signs:

- Oldest message age climbs while total queue depth remains small.
- One partition shows much higher lag than others.
- Workers repeat the exact same error and message ID.
- Retry counts climb without delivery successes increasing.
- Other queues continue delivering notifications normally.

Response:

1. Identify the stuck partition, consumer group, and message ID.
2. Inspect payload, schema version, and provider error.
3. Determine whether the error is transient or permanent.
4. If permanent, move the message to DLQ using safe broker tooling.
5. Verify offset/ack advancement so the consumer resumes.
6. Confirm subsequent messages process cleanly.
7. Replay the poison message after fixing schema or receiver, if still relevant.
8. Record affected message count and outage duration.

Never arbitrarily skip offsets or purge partitions just to clear lag—important notifications can be lost without an audit trail. Offset manipulation, purges, or bulk replays must follow runbooks and authorized access.

## 15. Designing Message Schemas to Support Recovery

A notification event can store fields such as:

    {
      "message_id": "msg-01J...",
      "dedup_key": "checkout-prod-high-error-ratio-ap-southeast-1",
      "alert_name": "CheckoutHighErrorRatio",
      "service": "checkout",
      "environment": "production",
      "region": "ap-southeast-1",
      "severity": "page",
      "event_status": "firing",
      "event_time": "2026-12-01T10:12:00Z",
      "enqueued_at": "2026-12-01T10:12:02Z",
      "expires_at": "2026-12-01T10:22:00Z",
      "attempt": 2,
      "receiver": "checkout-oncall",
      "incident_id": "INC-2048"
    }

This is an illustrative schema. Do not include credentials or sensitive payloads in messages. `event_time` helps order states by occurrence; `enqueued_at` measures queue wait; `expires_at` enforces freshness policies.

Message schemas should be versioned so workers handle compatible changes safely. If a consumer does not understand a schema version, route to DLQ or a compatibility handler instead of silently ignoring important fields.

### Event Time vs. Processing Time

- Event time: when the alert state or incident event occurred.
- Enqueue time: when the message entered the queue.
- Processing time: when a worker started handling it.
- Delivery time: when the provider accepted the notification.
- Acknowledgement time: when the on-call engineer acknowledged, if reported by the platform.

These timestamps isolate queue wait, provider latency, and human acknowledgement. Never lump them all into one metric if you need to pinpoint where bottlenecks occur.

## 16. Protecting the Notification Pipeline from Self-Alerting Loops

If notification delivery fails and queue alerts go through the exact same failing queue, the system can feed its own backlog. This is a dangerous loop: pipeline fails, meta-alert fires, meta-alert gets stuck in the broken pipeline, and retries swell the backlog further.

Design an independent path or fallback:

- Use a different provider or channel for critical notification-pipeline alerts.
- Maintain a heartbeat or synthetic delivery check to an independent destination.
- Keep queue and worker metrics in a monitoring system independent of that pipeline.
- Cap meta-alert notifications and group by cause.
- Maintain a manual escalation path when primary providers fail.
- Never route delivery-failure alerts exclusively through the failing integration without a fallback.

Meta-alerts should cover queue depth, oldest age, DLQ, and delivery success, yet remain deduplicated so they do not page once per failed message.

## 17. Testing Backlogs and Recovery Behavior

Do not only test single successful deliveries. Simulate bursts, provider outages, rate limits, worker restarts, and alert state changes occurring while messages wait.

| Scenario | How to test | Expected result |
|---|---|---|
| Notification burst | Generate high alert volume in test environment | Queue depth grows controllably; oldest age is measured |
| Provider 429 | Mock rate limit and `Retry-After` | Workers throttle down without aggressive retry bursts |
| Provider 5xx/timeout | Simulate transient failures | Backoff and jitter engage properly |
| Payload 400 | Send malformed schema message | No endless retries; routed to DLQ |
| Alert resolved while queued | Resolve before worker delivery | Revalidation/coalescing/expiry follow policy |
| Multiple events with same dedup key | Send firing/update/resolved sequence | No duplicates; latest state retained |
| Worker restart | Stop and restart workers mid-processing | Zero lost messages; idempotency limits duplicates |
| Stuck partition poison message | Place malformed message at partition head | Lag detected; moved to DLQ/skipped per runbook |
| Large backlog drain | Pre-load backlog then restore provider | Drain rate steps up gradually within quota |
| DLQ replay | Fix bug then replay small batch | Valid messages delivered; duplicates controlled |
| Pipeline meta-alert | Break primary provider | Queue alert travels over independent fallback |
| Clean queue | Drain all valid messages | Depth, oldest age, and delivery latency return to targets |

Also test the case where the provider accepts a request but the response is lost. This commonly triggers duplicates if workers retry without an idempotency key or proper delivery state tracking.

## 18. Runbook Example: Provider Recovers After a 20-Minute Outage

Suppose the on-call provider times out for 20 minutes. The queue holds 9,000 messages, including still-firing pages, duplicate updates, and many resolved alerts. The provider reports recovery.

A safe handling sequence:

1. Verify provider status and run a synthetic test notification.
2. Keep worker concurrency low; do not replay the whole queue yet.
3. Capture metrics for queue depth, oldest age, retries, and DLQ.
4. Classify messages by priority, dedup key, and event status.
5. Query current alert state for P1/P2 pages.
6. Deliver still-firing, unacknowledged pages first.
7. Coalesce duplicate updates per incident.
8. Generate summaries for resolved incidents; expire valueless reminders per TTL.
9. Step up drain rate incrementally within provider limits.
10. Watch 429s, timeouts, delivery success, and oldest age after each step.
11. Inspect DLQ, resolve failing messages, and replay only still-useful ones.
12. Issue a recovery report listing delivered, coalesced, expired, and dead-lettered counts.

If a P1 resolved during the provider outage and was never delivered, whether to send a retrospective notification depends on incident policy. Even without a late page, the event must remain in the incident timeline or audit log so no incident goes untracked.

## 19. Common Mistakes

- **Watching only queue depth.** Even a small queue can hold pages waiting far too long.
- **Treating dequeue rate as delivery rate.** Messages may be retrying or heading to DLQ rather than succeeding.
- **Draining the entire backlog immediately on provider recovery.** Triggers a second storm and breaches quotas.
- **Replaying stale messages without checking alert state.** Responders receive already-resolved pages as active incidents.
- **Purging queues to make dashboards green.** Loses undelivered notifications with no audit trail.
- **Retrying malformed payloads endlessly.** Poison messages tie up workers and stall partitions.
- **No TTL.** Stale reminders and updates get delivered long after they lose value.
- **Unstable dedup keys.** Retries or replays spawn duplicate notifications.
- **Assuming end-to-end exactly-once delivery.** Providers can accept requests even when workers miss the response.
- **No separate priority lanes.** Critical pages get stuck behind reminders or resolved backlogs.
- **Sending meta-alerts through the failing provider itself.** Teams remain blind to notification outages.
- **No audit logs when coalescing/expiring.** Impossible to explain which messages were skipped.
- **Ignoring resolved notifications.** Source incidents close while responders never receive clearance updates.

## 20. Self-Check

1. Which two distinct aspects do queue depth and oldest message age reveal?
2. When can backlog drop even though delivery has not actually recovered?
3. Which rate belongs in the drain time estimation formula?
4. Why is revalidating alert state required before replaying?
5. How do deduplication, coalescing, and idempotency differ?
6. Why is end-to-end exactly-once delivery hard to guarantee across external providers?
7. Which errors should be retried versus sent to a DLQ?
8. How do you drain a backlog without creating a second notification storm?
9. Why can resolved backlogs be delivered as summaries?
10. Which metrics are needed to monitor a notification pipeline?
11. What should be done when a poison message stalls a partition?
12. What evidence must be saved when expiring or suppressing stale notifications?

**Suggested answers:** Queue depth is message count; oldest age is how long the oldest message has waited. Depth can fall when messages move to DLQ or drop, so cross-check delivery successes. Drain time divides backlog by net throughput (delivery success rate minus enqueue rate when processing exceeds arrival). Revalidation avoids sending already-resolved or acknowledged alerts. Dedup recognizes messages for the same event, coalescing merges updates, and idempotency prevents duplicate side effects on reprocessing. Providers may accept requests despite lost responses, making end-to-end exactly-once hard to guarantee. Timeouts, 429s, and 5xx can retry with backoff; bad payloads or auth errors need separate handling. Drain via priority lanes, rate limits, batching, and gradual concurrency ramps. Resolved summaries cut stale update floods while preserving timelines. Track depth, oldest age, enqueue/delivery rates, latency, retries, DLQ, and expired counts. Poison messages require identifying the partition and error, then moving to DLQ per runbook so consumers advance. Audit records need dedup key, event time, expiry reason, policy version, and decision.

Managing backlogs is part of incident recovery. When teams separate live alert state from stale notification events, measure true delivery throughput, check freshness, and drain with bounded priority lanes, systems both restore timely alerting and prevent backlogged queues from sparking a fresh alert storm.
