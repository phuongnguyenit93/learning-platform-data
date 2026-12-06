# Testing When Notification Channels Are Slow, Failing, or Duplicating

An alert is only useful when it reaches the right person quickly enough for them to act. A rule can evaluate correctly and transition to Firing, yet notifications may still sit in a queue, hit a slow endpoint, fail authentication, or arrive multiple times after system retries. If you only check alert states on a dashboard, operations teams may believe the pipeline is healthy while on-call engineers never received the notification.

Notification channel testing must cover all three scenarios: slow delivery, failed delivery, and duplicate delivery. The objective is to confirm the system preserves information, handles bounded retries, avoids dropping state transitions, minimizes waking responders multiple times, and provides enough evidence for investigation when a notification provider experiences an outage.

This lesson belongs to the **Testing and Deployment** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module focuses on designing actionable operational alerts grounded in service health, SLOs, and user impact; setting thresholds, reducing noise via grouping and inhibition, routing to on-call teams, building runbooks, and testing the full alerting pipeline. Therefore, notification channel testing must evaluate the entire journey from alert rule to contact point, recipient, and acknowledgement action.

## 1. Distinguishing Alert Firing from Notification Delivery

An alerting system typically involves multiple stages:

1. Metrics or logs are collected.
2. Alert rules are evaluated and transition state.
3. Alerts undergo grouping, inhibition, or silencing.
4. Notification policies select a receiver.
5. Notifications are generated and enqueued or dispatched directly.
6. External channels receive the request.
7. Providers or endpoints confirm acceptance.
8. On-call responders see the notification and acknowledge or take action.

These steps may be handled by different components and providers. Consequently, distinguish:

- **Evaluation success:** the rule evaluated successfully.
- **Alert state:** Normal, Pending, Firing, or Resolved states per the system's model.
- **Notification accepted:** the endpoint or provider confirmed receipt of the request.
- **Notification delivered:** the notification reached its destination according to evidence provided by the channel.
- **Human acknowledged:** an on-call responder confirmed seeing the alert and took ownership.

An HTTP 200 from a webhook usually only proves the endpoint responded successfully per its API contract; it does not prove the responder read the message. Likewise, a provider API returning an acceptance code does not necessarily prove an end device displayed the notification.

Clearly specify which point is measured and name it accurately. If the system lacks end-device receipts, use statuses like `accepted_by_provider` or `delivered_to_channel` according to actual capabilities rather than labeling them `human_acknowledged`.

## 2. Defining Test Requirements Before Injecting Faults

Before testing, define delivery requirements by alert severity and channel type:

| Property | Question to Answer |
|---|---|
| Target latency | How long at most from alert Firing until the channel receives the notification? |
| Delivery success | Under normal conditions, what percentage of notifications must be accepted successfully? |
| Retry policy | Which errors are retried, how many times, and within what overall deadline? |
| Duplicate tolerance | How does the system or recipient handle a repeated notification? |
| Ordering | Must Firing be guaranteed to arrive before Resolved? |
| Durability | Are notifications preserved if workers or providers restart temporarily? |
| Escalation | When the primary channel fails, after how long and under what conditions does it fail over to a backup channel? |
| Observability | Where can queue age, retry counts, errors, and delivery status be inspected? |

Set targets by severity. A critical alert may require a backup path and tighter latency targets than a warning alert. Measure from the moment the system creates the notification event, not just when a worker begins sending.

A helpful breakdown includes:

- **End-to-end notification latency:** time from alert Firing to endpoint receiving the notification.
- **Queue delay:** time a notification waits before worker processing.
- **Provider latency:** time from sending the request to receiving the response.
- **Acknowledgement latency:** time from dispatch until the responder acknowledges, if the platform captures this data.

Separating these components reveals whether slowness stems from queues, workers, networks, providers, or on-call procedures.

## 3. Testing Slow Notification Channels

### 3.1. Simulating Controlled Latency

Create a test endpoint capable of delaying responses by specified amounts. For example, the endpoint accepts the request but returns a response only after 8 seconds. Test across multiple delay levels to find where the system starts timing out or building backlogs.

Verify:

- Is wait time bounded by a request timeout?
- Are workers held too long by a single slow endpoint?
- Do other notifications continue to be processed?
- Do queue depth and oldest notification age rise?
- Do critical alerts get stuck behind warning notifications?
- Once the endpoint recovers, does the queue drain backlog at a safe rate?

Never use a live on-call team's production endpoint to inject test latency. Use a mock server, sandbox receiver, or test channel whose recipients have been notified.

### 3.2. Distinguishing Per-Attempt Timeout from Overall Delivery Deadline

Each delivery attempt needs appropriate connection and response timeouts. In addition, the notification as a whole needs an overall delivery deadline or retry horizon. With per-attempt timeouts alone and no total cap, a notification may keep retrying long after it ceases to be useful.

Illustrative example:

- Connect timeout: 2 seconds.
- Request timeout: 5 seconds.
- Retry with exponential backoff and jitter.
- Overall delivery deadline: 10 minutes for warning channels.
- Critical alerts may fail over to a backup receiver earlier per policy.

Values must be tuned to the provider, SLAs, network latency, and operational requirements. Do not increase timeouts indefinitely just to make slow-error logs disappear; overly long timeouts tie up workers and clog queues.

### 3.3. Checking Backpressure and Priority

When channels slow down, notification creation rates can outpace delivery rates. The system must bound concurrency, queue size, and send rates to avoid adding extra load onto struggling endpoints.

Test the following scenarios:

- Queues grow continuously while workers stay busy.
- One slow receiver degrades delivery to other receivers.
- Critical notifications wait behind thousands of low-priority notifications.
- Workers hit concurrency limits and stop picking up new work.
- Queues fill up or storage cannot write more messages.
- Multiple workers retry simultaneously, overloading the provider.

Dedicated queues or priority tiers for critical alerts, per-receiver limits, circuit breakers, and rate limiting can help. Ensure priority mechanisms do not starve important lower-severity notifications or create bursts exceeding provider quotas.

## 4. Testing Failing Notification Channels

### 4.1. Classifying Transient vs. Permanent Errors

Not all errors should be retried the same way.

| Error Type | Example | Common Handling |
|---|---|---|
| Transient network error | Connection reset, DNS timeout, network unavailable | Retry with backoff and total cap |
| Endpoint overloaded | HTTP 429 or 503 | Honor `Retry-After` if present, reduce send rate |
| Server error | HTTP 5xx | Bounded retries, monitor error trends |
| Timeout | No response within request timeout | Retry cautiously since the prior request may have succeeded |
| Authentication error | Expired token, HTTP 401/403 | Report configuration error, alert owner; retry only after credentials are fixed |
| Invalid payload | HTTP 400 or schema mismatch | Do not retry indefinitely; route to fixable errors and retain record |
| Missing endpoint | HTTP 404 or bad route | Inspect contact point and receiver configuration |
| Quota or policy block | Provider rejects due to account limits | Throttle rate, adjust quota, or use tested backup path |

HTTP status codes are only part of the contract. Some providers define custom rules; read their docs and check actual responses. For instance, 429 usually requires throttling down, whereas 401/403 requires fixing credentials rather than endless retries.

### 4.2. Checking Bounded Retries

Retries require:

- An allowlist of retryable errors.
- Maximum attempt counts or total delivery deadline.
- Exponential backoff to space out attempts.
- Jitter so multiple workers do not retry at the exact same instant.
- Honoring `Retry-After` when sent by the provider.
- Logging attempt number, response code, wait time, and retry reason.
- A clear terminal state: success, failover, or dead-letter.

An illustrative retry schedule might progress through 1s, 2s, 4s, 8s, capped at 30s, with added jitter. Do not use this schedule as a fixed setting for every provider; consider quotas, notification expiration, and urgency.

Aggressive retries can turn a provider blip into a request storm. Unbounded retries can prevent queues from ever clearing failures and retain stale notifications.

### 4.3. Testing Circuit Breakers and Fallbacks

A circuit breaker can temporarily halt deliveries to a continuously failing endpoint, avoiding wasted worker capacity and receiver overload. When the breaker opens, the system should:

- Clearly record which receiver is tripped.
- Retain notifications in a durable queue or route to a backup flow per policy.
- Probe the endpoint periodically to detect recovery.
- Close the breaker only after successful probes or stability criteria are met.
- Notify the owner if failures persist.

A fallback may be an alternate receiver, such as failing over from a primary webhook to a backup paging channel. However, if the initial request succeeded on the provider side before its response dropped, resending via a backup channel can produce duplicate user-facing notifications. Fallbacks should preserve the same event identity and leverage receiver-side deduplication wherever possible.

## 5. Testing Duplicate Delivery

### 5.1. Why Do Duplicates Happen?

A notification may be delivered multiple times when:

- The provider accepted the request, but the response was lost in transit.
- The client timed out and retried even though the endpoint processed the first attempt.
- A worker crashed after sending but before marking the message complete.
- A queue redelivered a message after its visibility timeout expired.
- Two workers processed the same message due to an expired lease or lock.
- Alertmanager or an upstream system generated multiple similar notification groups.
- The same alert was routed to multiple contact points by policy.
- A user manually retried or replayed an event.

In distributed systems, true end-to-end exactly-once delivery is usually impractical when components do not share a single transaction. A common pattern is at-least-once delivery combined with idempotency and deduplication to handle repeated deliveries safely.

### 5.2. Using Event IDs and Idempotency Keys

Each notification event should carry an identifier stable across retries. Consumers or receivers can store processed keys and ignore duplicate side effects.

A key can be derived from:

- Alert fingerprint or incident identifier.
- State transition type, e.g., Firing or Resolved.
- Event version or sequence number.
- Receiver or tenant, if delivery scopes must be separated.

Avoid using only `alertname` as the key, since multiple services may emit the same alert name. Also avoid using the current timestamp of each retry attempt, as the key will change and break deduplication.

Distinguish retries of the same event from a new state transition. Firing and Resolved are two distinct events; Resolved must not be discarded simply because a Firing event for the same alert was already processed.

### 5.3. Setting Appropriate Deduplication TTLs

Receivers typically retain processed event IDs for a window of time. The TTL must exceed the retry horizon and any queue redelivery window. If TTL is too short, late duplicates may be reprocessed. If TTL is too long and keys are insufficiently distinct, a legitimate new event might be ignored.

Test:

- Retries spaced seconds or minutes apart.
- Queue redeliveries after worker restarts.
- Duplicates arriving after provider recovery.
- A new Firing of the same alert after a Resolved event.
- Two independent incidents sharing the same `alertname` but differing in service or fingerprint.

Deduplication state must be persisted durably. In-memory caches local to one worker fail when multiple workers handle the same receiver or a process restarts.

### 5.4. Handling Out-of-Order Events

A Firing notification might be delayed while Resolved travels a faster path and arrives first. If the receiver applies events strictly in arrival order, it could display a resolved incident as firing again.

Include timestamps, sequence/version numbers, or ordered states in events. Receivers should ignore events older than the applied state while still logging them for investigation. If the system lacks sequence numbers, compare `startsAt`, `endsAt`, or update timestamps according to the emitter's contract.

Minimum tests:

1. Send Firing.
2. Send Resolved.
3. Replay the old Firing after Resolved.
4. Confirm final state remains Resolved.
5. Create a new Firing with a new incident/event identity and confirm it is not mistakenly deduplicated.

## 6. Testing Queue and Worker Durability

Notification channels may slow down or break while the system continues firing alerts. Queues must survive restarts and recover cleanly after worker or node failures.

Test these scenarios:

- Worker killed before dequeuing a message.
- Worker killed after dequeuing but before sending.
- Worker killed after provider accepts the message but before queue ack.
- Queue broker restarts during an active backlog.
- Storage fills up or fails writes.
- Message visibility timeout expires and triggers redelivery.
- A persistently failing message moves to a dead-letter queue (DLQ).

For message queues, clearly define acknowledgement timing. Acking before provider acceptance risks losing notifications if the worker crashes afterward. Acking after provider acceptance when responses drop can cause duplicates upon redelivery; idempotency handles the second case safely.

A DLQ must retain enough payload or references to investigate, along with failure reason and timestamp. Establish a replay procedure after fixing issues, preserving event identity during replay to prevent extra duplicates.

## 7. Notification Channel Test Matrix

Use a matrix to ensure all critical failure modes are exercised:

| Scenario | Fault Injection | Expected Result |
|---|---|---|
| Slow endpoint | Delay response 2–10 seconds | Timeouts and latency recorded; workers do not hang indefinitely |
| Unresponsive endpoint | Drop requests or hang connections | Retries follow policy and queue remains durable |
| HTTP 429 | Mock receiver returns 429 and `Retry-After` | Send rate throttles, retries at proper interval |
| HTTP 500/503 | Mock receiver returns server errors | Bounded retries and receiver-degraded alert |
| HTTP 401/403 | Revoke test token | Credential error detected, no infinite retries |
| HTTP 400 | Send schema-invalid payload | Recorded as permanent error, routed to DLQ or actionable error state |
| Response lost after accept | Receiver logs event then closes connection before responding | Retry may happen, but receiver creates only one side effect |
| Worker crash after send | Kill worker before queue ack | Message redelivered and deduplicated cleanly |
| Duplicate delivery | Send same event ID multiple times | Only one business side effect or displayed notification |
| Out-of-order | Send Resolved first then old Firing | Final state does not regress wrongly |
| Queue backlog | Generate alerts faster than send rate | Queue age grows observably, critical prioritized per policy |
| Provider recovers | Restore endpoint after outage | Queue drains backlog without excessive bursts |
| Fallback | Break primary receiver | Backup channel works and traces the same event ID |
| Resolve message | Transition alert from Firing to Resolved | Recipient receives resolved status once per policy |

For each scenario, log input, start time, event ID, attempt count, receiver responses, queue state, and final outcome. A test passes only with observable evidence—not simply because a test command exited with code 0.

## 8. Measuring Notification Pipeline Health

Instrument metrics at every layer to catch slow channels before users report missed pages.

| Metric | Meaning |
|---|---|
| `notification_enqueue_total` | Number of events enqueued |
| `notification_delivery_attempt_total` | Total send attempts, labeled by receiver and outcome |
| `notification_delivery_success_total` | Number of times provider accepted or delivered per definition |
| `notification_delivery_failure_total` | Number of failed delivery attempts |
| `notification_delivery_latency_seconds` | Send/response round-trip latency |
| `notification_queue_depth` | Number of waiting messages |
| `notification_queue_oldest_age_seconds` | Age of the oldest message in the queue |
| `notification_retry_total` | Number of retries |
| `notification_deduplicated_total` | Number of duplicate events dropped |
| `notification_dead_letter_total` | Number of messages routed to DLQ |
| `notification_fallback_total` | Number of failovers to backup receivers |
| `notification_human_ack_latency_seconds` | Time until on-call acknowledgement, if available |

The metric names above are illustrative conventions, not default Grafana metrics. Choose bounded-cardinality labels such as `receiver`, `channel`, `severity`, and `environment`. Do not put event IDs, alert fingerprints, or URLs containing user info into metric labels; keep those in logs or traces.

Build per-receiver dashboards displaying:

- Delivery success rate and p50/p95/p99 latency.
- Error counts by HTTP status or exception type.
- Retry rate and average attempts per event.
- Queue depth and oldest message age.
- DLQ count and time spent in DLQ.
- Duplicate rate and fallback rate.
- Comparison between alert firing time and accepted/delivered/acknowledged timestamps.

Configure alerts on the notification system itself. For instance, alert when oldest queue age exceeds the delivery objective, delivery failures climb continuously, or critical receivers fail to receive test notifications. These are observability and delivery alerts and should route to the team owning the notification platform.

## 9. End-to-End Testing from Alert Rule to Responder

An end-to-end test should traverse real components in a test environment:

    Test metric or test event
             |
             v
        Alert rule
             |
             v
       Notification
          queue
             |
             v
       Delivery worker
             |
             v
       Contact point
             |
             v
       Receiver sandbox
             |
             v
      Delivery receipt
             |
             v
     Human acknowledgement

Recommended steps:

1. Create a test alert with dedicated labels, e.g., `test_run_id` and a severity that does not page production on-call.
2. Trigger the rule to transition to Firing.
3. Confirm a notification event is created with a stable event ID.
4. Confirm the event enters the queue and is picked up by a worker.
5. Have the sandbox receiver log requests and respond per scenario.
6. Confirm delivery, retry, and deduplication statuses.
7. Transition the alert to Resolved and verify the resolved notification.
8. Confirm the notification reached the right contact point with a runbook link.
9. Gather logs, metrics, and traces by test ID.
10. Clean up test resources and confirm no unintended silences or test rules remain.

If human receipt needs verification, use a sandbox channel with test accounts and an observable acknowledgement action. Never treat HTTP success as human acknowledgement.

## 10. Designing a Test Harness and Mock Receiver

A mock receiver should support per-test behavioral configuration:

- Succeed immediately.
- Succeed after a configurable delay.
- Return 429 with `Retry-After`.
- Return 500/503 for an initial number of attempts, then succeed.
- Close connection before sending a response.
- Record the event then simulate a dropped response.
- Return 401/403 or 400.
- Receive the same event ID multiple times and count unique side effects.

The receiver should log timestamps, event ID, attempt headers if present, payload hash, and response code. Avoid storing credentials or unnecessary sensitive content.

Test cases can be expressed declaratively:

~~~yaml
scenario: accepted_then_response_lost
receiver:
  accept_event: true
  persist_event_id: true
  drop_response: true
expect:
  sender_retries: true
  receiver_unique_effects: 1
  duplicate_attempts_visible: true
~~~

This is a mock configuration for a test harness, not a standard Grafana schema. The aim is to make failures reproducible and outcomes verifiable.

## 11. Chaos and Resilience Testing

After testing individual failures, test combined failures in a controlled environment:

- Slow provider coinciding with a sudden spike in alert volume.
- Receiver DNS failure while the queue already holds a backlog.
- Worker restart while the provider responds slowly.
- Token expiration right as fallback activates.
- Queue broker restart while messages are in flight.
- Primary receiver recovers while backup receiver is still receiving events.
- Firing and Resolved arrive close together, with Resolved delayed by retries.

Measure whether the system preserves critical notifications, recovers automatically, avoids bursts when providers return, and avoids excessive duplicates.

Never run chaos tests against production contact points or live paging channels without approval, bounded scope, and active supervision. Use sandbox receivers, rate limits, and test labels. If production infrastructure must be verified, send a pre-announced canary notification with a stop mechanism.

## 12. Runbook for Handling Slow or Failing Notification Channels

When notifications fail to arrive on time, responders can follow this sequence:

1. **Confirm source alert:** verify whether the rule fired, start time, and selected receiver.
2. **Check policies:** confirm the alert is not unexpectedly silenced, muted, or inhibited.
3. **Inspect queue:** check queue depth, oldest age, worker concurrency, and DLQ.
4. **Inspect receiver:** check endpoint health, DNS, TLS, credentials, quotas, and response codes.
5. **Inspect retries:** check attempt counts, backoff, `Retry-After`, and delivery deadlines.
6. **Check duplicates:** inspect event IDs, delivery counts, and deduplication state.
7. **Activate fallback:** if allowed by policy, switch to a tested backup channel.
8. **Notify owning teams:** route the incident to the observability/notification platform team and affected service on-call teams.
9. **Verify recovery:** send a canary, verify delivery receipts, and confirm queue backlogs drain.
10. **Reconcile:** locate expired events, DLQ messages, and unacknowledged incidents; replay in a controlled manner if needed.

Triage checklist:

- [ ] Source alert transitioned to the expected state.
- [ ] Receiver and notification policy match expectations.
- [ ] Queue and workers are running; oldest age is within target.
- [ ] Timeouts and retries are bounded without causing request storms.
- [ ] Auth or payload errors are classified accurately.
- [ ] Event IDs stay stable across retries and duplicates cause no repeat side effects.
- [ ] Firing/Resolved transitions are applied in order.
- [ ] Fallback reaches the right team without uncontrolled duplicates.
- [ ] DLQ is monitored and has a replay procedure.
- [ ] Canary notification confirmed pipeline recovery.

## 13. Pre-Deployment Acceptance Criteria

A notification channel should only go live once:

- Normal delivery meets agreed latency and success objectives.
- Slow endpoints do not hang workers or queues indefinitely.
- Transient errors retry with backoff, jitter, and caps.
- Permanent errors are detected, recorded, and escalated to owners.
- Duplicates do not cause multiple business side effects or out-of-policy wakeups.
- Out-of-order events do not regress incident states.
- Queues preserve messages across worker restarts or temporary provider outages.
- DLQ and replay have been tested.
- Fallback has been verified under primary receiver failure.
- Notification platform dashboards, alerts, and runbooks are ready.
- Canary and end-to-end tests prove delivery to a test receiver.

Set objectives per channel and severity. Never apply one blanket latency or retry value to all receivers. Post-deployment, continuously monitor delivery quality as part of operational reliability.

## 14. Common Mistakes

**Checking only that the alert fired.** Firing does not prove a notification was sent. Inspect queues, receiver responses, and receipts per channel capabilities.

**Retrying every error.** 401, 403, or 400 payload errors usually require config fixes. Continuous retries waste capacity and hide root causes.

**Overly long timeouts or no overall deadline.** Workers get tied up and notifications arrive after losing value. Set both per-attempt timeouts and a retry horizon.

**Assuming retries cannot create duplicates.** Providers may process a request before the response drops. Keep event IDs stable and receivers idempotent.

**Using alert name as deduplication key.** Multiple services can share an alert name, and one alert can cycle through Firing/Resolved many times. Use an identity distinguishing incidents and state transitions.

**Acking queues before delivery is confirmed.** Worker crashes can drop notifications. Choose ack timing to match the delivery contract and handle duplicates safely.

**Not testing Firing/Resolved ordering.** A delayed old event can corrupt displayed incident status. Use timestamps or versions to discard stale states.

**Testing only a single happy-path delivery.** Simulate delays, timeouts, 429, 5xx, auth failures, duplicates, worker crashes, backlogs, and recovery.

**Not measuring human acknowledgement.** Provider acceptance does not mean the responder saw the alert. Where procedures require confirmation, measure acknowledgement and escalation latency separately.

## 15. Principles to Remember

Notification channel testing must prove three capabilities: handling slowness without clogging the system, handling failures without silently dropping alerts, and handling duplicate deliveries without creating repeated side effects. Use clear timeouts and deadlines, bounded retries with backoff and jitter, durable queues, DLQs, stable event identities, and idempotent consumers. Measure latency, success rate, queue age, retries, duplicates, fallbacks, and human acknowledgements.

Test from rule to sandbox receiver, including both Firing and Resolved, dropped responses after accept, worker restarts, and provider recovery. When a channel fails, the system must detect the delivery failure itself, route to the notification platform owner, and maintain a verified backup alerting path.
