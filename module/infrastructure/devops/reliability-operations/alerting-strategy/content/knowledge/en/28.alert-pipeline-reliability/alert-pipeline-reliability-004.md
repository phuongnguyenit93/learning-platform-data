# Monitoring Delivery Queues, Failure Rates, and Provider Limits

An alert that has been generated and routed correctly can still fail to reach its recipient. Notifications may sit in queues for too long, retry endlessly, or get rejected by providers due to rate limits, exhausted quotas, authentication errors, or network outages. If operations teams watch only alert states in Prometheus or Alertmanager, they can mistakenly assume alerts were delivered while the delivery pipeline has silently lost the ability to reach email, chat, SMS, paging, or webhooks.

In DEVOPS_ALERTING_STRATEGY, the delivery pipeline is part of the alerting system and must be monitored like a production service. Teams must measure pending work, oldest message age, throughput, latency, error rates by cause, and headroom against each provider's limits. This lesson covers metric design, handling transient versus permanent errors, respecting quotas, preventing retry storms, operating dead-letter queues, and building alerts/runbooks to catch undeliverable notifications early.

## 1. Distinguishing Alert, Notification, and Delivery

A firing alert does not imply a notification exists; creating a notification does not prove the provider accepted it or that a recipient saw it.

| Stage | Meaning | Required Evidence |
|---|---|---|
| Signal | Metric/log/event makes the alert condition true | Rule evaluation or event source |
| Alert state | Alert transitions to pending, firing, or resolved | Alert state and fingerprint/generation |
| Notification intent | System decides to send a notification | Notification record with receiver, group, and event identity |
| Queue accepted | Notification is durably persisted to the queue | Queue message ID and enqueue timestamp |
| Delivery attempt | Worker starts calling the provider | Attempt ID, start time, and destination |
| Provider accepted | Provider acknowledges receiving the request per API contract | Response code, provider message ID, or receipt |
| Destination delivered | Provider confirms delivery to target if delivery receipts exist | Delivery status/receipt from provider |
| Human acknowledged | On-call responder confirms receipt or ownership | Acknowledgement from paging/on-call system |

Different systems merge or split some stages. Define internal states explicitly and never label an HTTP 200 "delivered" if the API only confirms request acceptance. For email, HTTP 202 may mean only that the provider queued it for processing; for webhooks, an HTTP 2xx from the receiving endpoint may be stronger evidence yet still depends on that endpoint's contract.

Delivery pipelines generally comprise a notification router, queue/broker, workers, provider adapters, network paths, provider APIs, and destinations. Any component can fail independently. Dashboards and alerts must reveal which stage stalled.

## 2. Notification Queue State Model

A notification queue should enforce explicit states so it can be measured and recovered:

- **Ready:** notification is enqueued and eligible for worker processing.
- **Leased/in-flight:** a worker holds a lease and is actively sending.
- **Retry scheduled:** previous attempt failed transiently; message awaits its next retry time.
- **Delivered/accepted:** reached the defined success criterion for the destination.
- **Dead-lettered:** exceeded retry/expiry policy or hit a non-recoverable error.
- **Expired/cancelled:** notification is no longer relevant, expired, or cancelled by policy.

Prevent messages from disappearing when a worker crashes. Queues require acknowledgements/leases or equivalent mechanisms; if a worker fails to finish before lease timeout, the message is redelivered. Because this produces at-least-once delivery semantics in many architectures, consumers/provider calls need idempotency or duplicate detection.

Define final states separately per channel. An email notification accepted by the provider may count as accepted; a page requires a provider receipt or acknowledgement per the paging contract. Do not lump all channels into one generic "delivered" state when underlying evidence differs.

## 3. Core Queue Metrics

Do not look solely at queue depth. A deep queue where workers drain faster than enqueue rate may be healthy; a tiny queue whose oldest message has waited 30 minutes may be stuck.

| Metric | Interpretation | Operational Question |
|---|---|---|
| Queue depth | Messages currently waiting | How many notifications have workers not picked up yet? |
| Oldest message age | Elapsed time since oldest message was enqueued | How long has the oldest important alert been waiting? |
| Enqueue rate | Messages added per second/minute | How fast is the system generating notifications? |
| Dequeue/attempt rate | Messages workers start processing per second/minute | How much are workers attempting? |
| Delivery throughput | Notifications reaching success state per unit time | What is the actual successful delivery rate? |
| Queue wait time | Time from enqueue to first attempt | Are workers starting fast enough? |
| End-to-end delivery latency | Time from notification intent to accepted/delivered | How long must recipients wait? |
| In-flight count | Messages actively being processed by workers | Are too many concurrent requests hitting the provider? |
| Retry backlog | Messages waiting to retry | Are transient errors piling up? |
| Dead-letter count | Messages moved to DLQ | Are undeliverable notifications piling up for human action? |

Analyze queue depth alongside enqueue rate, throughput, and queue age. If enqueue rate stays above delivery throughput, backlog grows. If throughput drops to zero while queue depth stays positive, workers, provider adapters, or queue consumers may have stalled.

## 4. Estimating Backlog Drain Time

A simple estimate for queue drain time:

~~~text
backlog_drain_time ≈ queue_depth / net_drain_rate
net_drain_rate = delivery_throughput - enqueue_rate
~~~

Backlogs only drain when delivery throughput exceeds enqueue rate. If net drain rate is zero or negative, the queue cannot shrink; adding workers helps only when the provider still has spare capacity and the bottleneck is not quotas or downstream destinations.

Example: queue holds 12,000 notifications, enqueue rate is 20 messages/sec, and delivery throughput is 100 messages/sec:

- Net drain rate = 100 - 20 = 80 messages/sec.
- Estimated drain time = 12,000 / 80 = 150 seconds.

This assumes steady rates and no growing retry backlog. In practice, compute drain rates per priority, provider, channel, and retry schedule. If 80% of messages belong to one throttled provider, a queue-wide average throughput can conceal a completely stalled partition.

Do not scale workers blindly based on queue depth. Check concurrency limits, provider rate limits, connection pools, queue partitions, worker CPU/memory, and error responses first. If a provider caps requests at 50/sec, scaling to 500 workers will only amplify HTTP 429 errors.

## 5. Classifying Delivery Failures

Every delivery attempt should produce a standardized outcome separating retryable errors from errors requiring intervention:

| Error Class | Examples | Handling |
|---|---|---|
| Network/transient | DNS timeout, connection reset, transient TLS handshake failure | Bounded retry with backoff |
| Provider overload | HTTP 429, 503, throttling, or temporary quota | Honor `Retry-After`, reduce concurrency, and back off |
| Provider server error | HTTP 5xx or gateway error | Bounded retry; monitor provider health |
| Authentication/config | HTTP 401/403, expired token, disabled sender | Do not retry aggressively; alert owner to fix credentials/config |
| Invalid destination | Malformed email, invalid webhook URL, deleted channel | Permanent failure or quarantine per policy |
| Payload/schema | Provider rejects fields, oversized payload, broken template | Do not retry identical payload; fix producer/template |
| Policy/quota hard limit | Monthly quota exhausted or channel suspended | Escalate; fail over to approved backup channel |
| Internal worker error | Exception, serialization bug, process crash | Retry safely if message intact; alert on worker health |

Do not classify solely by HTTP status code. Providers often embed specific error codes in response bodies or headers; identical status codes can mean different things across APIs. Provider adapters should map responses into documented, tested internal error classes.

Never log full payloads or responses if they contain email addresses, phone numbers, tokens, or sensitive alert content. Log error codes, provider request IDs, and redacted metadata.

## 6. Designing Bounded Retries

Retries bridge transient glitches yet can amplify outages. When a provider slows down, synchronized retries spike request rates, queues, and provider load. A retry policy should specify retryable error classes, max attempts, total retry duration, backoff, jitter, `Retry-After` handling, message expiry/deadline, DLQ/fallback triggers, and duplicate prevention.

Illustrative exponential backoff with jitter:

~~~text
base_delay = 2 seconds
max_delay = 5 minutes
delay_n = min(max_delay, base_delay × 2^(attempt - 1))
scheduled_delay = random(0, delay_n)
~~~

These numbers are illustrative. When a provider returns `Retry-After`, clients should honor that timestamp if within policy and message deadline. Jitter prevents workers from retrying in lockstep after an outage.

Never retry infinitely. A retry budget caps attempts or total retry time per message/receiver. Once exhausted, send the message to the DLQ or mark a permanent failure for owner investigation. Expired messages may no longer be worth sending—for example, a page for an already-resolved incident; enforce expiry policies by notification class.

## 7. Provider Limits: Rate, Concurrency, and Quota

Providers enforce limits along multiple axes: requests per second/minute, concurrent requests, daily or monthly messages/emails/SMS, recipients per request, payload size, per-account/sender/API-key/tenant quotas, and burst limits.

Do not assume limits match across endpoints or service tiers. Document official quotas, scope, reset windows, throttling signals, and contacts for requesting limit increases.

Internal limits should stay at or below verified provider capacity, preserving safety margins for traffic bursts and retries. For example, if a provider allows 100 req/s, the system might cap a token bucket at 70–80 req/s depending on demand and headroom. This is only an example; factor in retries, health checks, other apps sharing the same credentials, and account-wide limits.

Rate limits control average/burst request rates; concurrency limits control in-flight requests. High provider latency can cause concurrency to spike even when request rate is modest. Limit both whenever providers or client connection pools require it.

## 8. Honoring HTTP 429 and Retry-After

HTTP 429 usually means the client exceeded rate or quota policy. Providers may return `Retry-After` as seconds or an HTTP date. Adapters must parse both formats correctly, account for clock skew, and never retry before the requested time.

Upon receiving 429:

1. Record provider, endpoint, account/credential scope, and safe response metadata.
2. Parse `Retry-After` or quota-reset headers if provided.
3. Throttle send rate via token bucket or adaptive limiter.
4. Spread retries with jitter while respecting message deadlines.
5. Track 429 rate, queue age, and net drain rate.
6. Check traffic from other producers sharing the same quota.
7. If throttling persists, notify owner/provider support and evaluate approved fallbacks.

Never immediately retry all 429-rejected messages—that creates a throttling loop. Likewise, do not treat every 429 as permanent quota exhaustion; per-minute windows may reset shortly. Distinguish transient throttling from exhausted account quotas using response codes, headers, and provider docs.

## 9. Circuit Breakers and Concurrency Limits

Circuit breakers keep the pipeline from hammering a failing provider. Typical states:

- **Closed:** requests flow normally while errors are tracked.
- **Open:** temporarily stops sending requests to a specific provider or route.
- **Half-open:** permits a limited number of probes/requests to test recovery.

Scope circuit breakers to the appropriate provider endpoint or credential scope. If one endpoint breaks, you do not necessarily open circuits for unrelated provider services. While a circuit is open, messages must stay durably queued, scheduled for retry, or routed to an approved fallback channel.

Concurrency limiters bound in-flight requests using semaphores or per-provider worker pools. When latency climbs, capping concurrency prevents workers from exhausting sockets or piling up pending requests. Monitor in-flight counts, queue waits, provider latency, and timeouts to tune limits.

Never let a circuit breaker silently drop notifications. Every message must maintain an explicit state: queued, retry scheduled, fallback, expired, or DLQ. Alerts should report how long the circuit has been open and how many notifications are delayed.

## 10. Dead-Letter Queues and Handling Undeliverable Messages

A dead-letter queue (DLQ) stores notifications that exhausted their retry budget, expired, or hit permanent errors. DLQs preserve evidence and allow controlled remediation instead of silent loss.

A DLQ record should include notification ID and event fingerprint/generation, receiver/channel/provider, enqueue and latest attempt timestamps, DLQ timestamp, error class, provider status/code, safe request ID, attempt count, redacted retry history, expiry/deadline, and failure reason.

DLQs require retention policies, access control, and replay procedures. Replay only when the notification still has operational value, the root error is resolved, and operators understand duplicate or stale-alert risks. Never dump an entire DLQ back into production immediately after recovery; rate-limit replays and prioritize by severity/age.

Continuous DLQ growth warrants alerting. An empty DLQ does not prove a healthy pipeline if messages are dropped pre-enqueue or workers fail to record errors. Monitor enqueue failures, dropped messages, and queue storage errors too.

## 11. Idempotency and Preventing Duplicates

Queues commonly guarantee at-least-once delivery rather than strict exactly-once. A worker may succeed against a provider and crash before persisting delivery status; upon redelivery, the provider could receive the same notification twice.

To reduce duplicates:

- Generate stable notification IDs derived from event, receiver, and generation.
- Pass idempotency keys whenever provider APIs support them.
- Persist attempt state and provider message IDs durably.
- Make worker reprocessing safe and re-entrant.
- Distinguish retries of the same event from a new event sharing the same alert fingerprint.
- Use appropriate deduplication windows without suppressing genuinely recurring incidents.

Never use rendered message text as the sole idempotency key; templates or annotations can change. Base keys on notification identity and generation/state transition. If a provider lacks idempotency support, document delivery semantics clearly so responders recognize potential duplicates.

## 12. Prioritizing Notifications by Criticality

When providers or workers are constrained, not all notifications have equal value. A critical page must move ahead of a daily digest or low-urgency warning.

Queues can be partitioned into lanes:

| Lane | Contents | Policy |
|---|---|---|
| Critical paging | Alerts requiring immediate responder action | Dedicated workers/concurrency, tight deadlines, tested fallback |
| High priority | Significant incidents not needing immediate paging | Prioritized behind critical, controlled retries |
| Normal | Standard warnings and operational notifications | Processed using remaining throughput |
| Bulk/digest | Summaries, reports, or non-urgent notices | May be deferred or coalesced when providers throttle |

A shared queue without priority controls can be starved by bulk traffic. Conversely, if the critical lane monopolizes every worker, normal lanes can starve. Reserve minimum capacity per lane, cap bursts, and monitor queue age per lane.

Never inflate alert severity merely to gain queue priority. Severity must reflect service impact; delivery priority is a pipeline decision driven by severity, channel, and deadline.

## 13. Delivery SLIs and Service Objectives

Delivery SLIs must measure promised pipeline outcomes. Useful definitions include:

- Acceptance success ratio: notifications accepted by the provider divided by eligible due notifications in the same cohort.
- First-attempt success ratio: proportion of notifications accepted on the initial try.
- Delivery latency: elapsed time from enqueue or notification intent to provider acceptance/receipt.
- Queue freshness: proportion of notifications attempted within target time.
- Permanent failure ratio: proportion ending in non-retryable failure.
- DLQ ratio: proportion sent to the dead-letter queue.
- Provider throttling ratio: proportion of attempts throttled by providers.

Define denominators explicitly. Do not count policy-expired or cancelled notifications in the denominator as delivery failures if they no longer needed sending; however, track expired counts separately to spot overly aggressive expiry settings or prolonged backlogs.

Illustrative acceptance SLI:

~~~text
acceptance_success_ratio = accepted_notifications / eligible_notifications_due
delivery_latency = provider_accepted_timestamp - notification_enqueued_timestamp
~~~

An illustrative target might require 99% of critical notifications to be accepted by the provider within 30 seconds and 99.9% within 2 minutes. Actual targets must align with on-call processes and provider capabilities. Email digests can carry minute- or hour-scale targets; critical SMS/pages require much tighter bounds.

Provider acceptance does not mean a human read or ACKed the alert. If the objective covers human acknowledgement, collect receipts/acks from the paging system separately and measure a distinct SLI.

## 14. Metric Schema for Queues and Delivery

A delivery worker can expose standardized metrics:

| Metric | Suggested Type | Meaning |
|---|---|---|
| `notification_queue_depth` | Gauge | Notifications waiting by queue/lane/provider |
| `notification_queue_oldest_age_seconds` | Gauge | Age of the oldest waiting message |
| `notification_enqueue_total` | Counter | Total notifications enqueued |
| `notification_delivery_eligible_total` | Counter | Total eligible notifications due per policy |
| `notification_delivery_attempts_total` | Counter | Total attempts by result/error_class |
| `notification_delivery_accepted_total` | Counter | Total notifications accepted by provider |
| `notification_delivery_latency_seconds` | Histogram | Time from enqueue to accepted |
| `notification_delivery_attempt_duration_seconds` | Histogram | Duration of a single provider call |
| `notification_inflight` | Gauge | Currently executing attempts |
| `notification_retry_scheduled` | Gauge | Messages awaiting retry |
| `notification_dead_letter_total` | Counter | Total messages moved to DLQ |
| `notification_provider_throttled_total` | Counter | Attempts hit by 429/throttling |
| `notification_provider_quota_remaining` | Gauge | Remaining quota if reported by provider |
| `notification_worker_up` | Gauge | Whether worker/consumer is alive |
| `notification_queue_publish_errors_total` | Counter | Errors writing messages to queue |

Bounded labels should include `provider`, `channel`, `environment`, `region`, `queue`, `priority`, `result`, and `error_class`. Never put notification IDs, emails, phone numbers, alert fingerprints, message bodies, provider request IDs, or full destination URLs into metric labels. Per-attempt identifiers belong in protected logs/traces.

Keep `error_class` to a small fixed taxonomy—such as `network_timeout`, `throttled`, `auth`, `invalid_destination`, `provider_5xx`, and `internal_error`. Never use raw exception messages as labels.

## 15. Measuring Failure Rates by Provider and Cause

An aggregate failure rate can hide a completely broken provider behind healthy ones. Break metrics down by provider, channel, region, and error class.

PromQL example calculating 5-minute attempt failure ratio:

~~~promql
sum by (provider, channel, error_class) (
  rate(notification_delivery_attempts_total{result="failure"}[5m])
)
/
on (provider, channel) group_left(error_class)
clamp_min(
  sum by (provider, channel) (
    rate(notification_delivery_attempts_total[5m])
  ),
  1e-9
)
~~~

This uses `on(provider, channel) group_left(error_class)` vector matching because the numerator carries the extra `error_class` label while the denominator aggregates by `provider` and `channel`. `clamp_min` only prevents division by zero; never interpret zero traffic as healthy. Pair with dedicated alerts for zero attempts, worker down, or queue backlog.

For provider throttling:

~~~promql
sum by (provider, channel) (
  rate(notification_provider_throttled_total[5m])
)
~~~

Monitor both ratios and absolute counts. A low-volume provider can show a 100% error rate from a single attempt; a high-volume provider with a 1% rate can affect thousands of notifications. Alert severity should weigh rate, volume, priority, and queue age.

## 16. Alerting on Queue Backlogs and Stale Messages

High queue depth is useful when paired with message age and drain rate. Example:

~~~yaml
groups:
  - name: notification-delivery
    rules:
      - alert: NotificationQueueBacklogHigh
        expr: notification_queue_depth{priority="critical"} > 500
        for: 2m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Critical notification queue is backing up"
          description: "Check enqueue rate, delivery throughput, workers, and provider limits."

      - alert: NotificationOldestMessageTooOld
        expr: notification_queue_oldest_age_seconds{priority="critical"} > 30
        for: 1m
        labels:
          severity: critical
          team: on-call-platform
        annotations:
          summary: "Critical notifications have waited too long for delivery"
          description: "Check queue consumers, provider throttling, and fallback channels."

      - alert: NotificationWorkerUnavailable
        expr: notification_worker_up == 0
        for: 1m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Notification worker is down"
~~~

Thresholds are illustrative. Calibrate queue depth against throughput, partition count, and priority lane. Base oldest age on each channel's delivery objective; 30 seconds may be too long for critical paging yet too tight for digests.

Oldest-age metrics can be derived from the minimum enqueue timestamp among unfinished messages. If the queue backend lacks this metric, workers or queue exporters should measure it directly. Never substitute average age, as a single stuck message gets diluted by newer ones.

## 17. Alerting on Failure Rates and Provider Throttling

Example alert when attempt failure rate spikes:

~~~yaml
groups:
  - name: notification-provider-health
    rules:
      - alert: NotificationProviderFailureRateHigh
        expr: |
          (
            sum by (provider, channel) (
              rate(notification_delivery_attempts_total{result="failure"}[5m])
            )
            /
            clamp_min(
              sum by (provider, channel) (
                rate(notification_delivery_attempts_total[5m])
              ),
              1e-9
            )
          ) > 0.10
        for: 5m
        labels:
          severity: high
          team: observability
        annotations:
          summary: "Notification delivery failure rate is high"
          description: "Inspect provider, error classes, queue age, and retry backlog."

      - alert: NotificationProviderThrottling
        expr: |
          sum by (provider, channel) (
            rate(notification_provider_throttled_total[5m])
          ) > 1
        for: 3m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Provider is throttling notifications"
          description: "Check Retry-After, quotas, rate limiters, and other producers sharing the account."
~~~

Do not apply one failure-rate threshold across every channel. For critical pages, consecutive failures may warrant immediate paging; for email digests, retries over a longer window may be fine. Enforce minimum attempt volume to avoid noise from tiny samples without masking a single critical notification stuck in the critical lane.

Route provider-failure alerts to the delivery platform owner. When an external provider suffers an outage, notifications may need failover to a backup channel—only if that fallback is tested and avoids duplicate-send loops.

## 18. Detecting Approaching Quota Exhaustion

If a provider exposes remaining quota or usage/reset metadata, ingest it as a capacity signal—for example, messages sent today/month, remaining quota, reset timestamp, rate-limit window, burst tokens, throttled request count, and sender/account status.

Not every provider offers real-time quota APIs or usage metrics. When official sources are absent, maintain internal counters from responses/receipts while noting they are estimates that may drift from provider accounting.

Quota alerts should evaluate consumption rate and time to reset:

~~~text
estimated_time_to_quota_exhaustion = quota_remaining / average_consumption_rate
~~~

If estimated time to exhaustion is shorter than the lead time required to raise quotas or switch channels, alert early. Factor in bursts, retries, and other producers sharing the account. Never fire alerts on every single unit decrement; use thresholds, forecasts, and hysteresis to prevent notification storms.

## 19. Avoiding Self-Dependency in Delivery Monitoring

If the notification pipeline fails, alerts about that failure might not traverse the same provider either. This is a failure of the monitor notification path.

Mitigations:

- Run an independent watchdog checking queues/workers/providers and sending heartbeats via an alternate channel.
- Maintain at least one tested backup destination for critical delivery failures.
- Monitor queues and workers using local metrics or an independent backend when remote write fails.
- Keep dashboards and runbooks accessible even when the primary notification provider is down.
- Periodically verify fallback paths and responder access permissions.

Never rely on a single SMS provider to alert that that very SMS provider is down. Backup channels can be another paging provider, voice, an incident bridge, or an agreed operational mechanism. Enable fallback only under clear policies to prevent uncontrolled multi-channel broadcasts.

## 20. Grouping and Batching Without Delaying Critical Notifications

Grouping cuts provider calls when many alerts fire together. Batching reduces API overhead or per-message costs. However, overly broad grouping can stall an oversized notification waiting for its group window, bury critical alerts, or exceed payload limits.

Designs should:

- Group by service, environment, region, and appropriate incident/root cause.
- Dedicate a separate lane for critical pages so they never wait on batch/digest windows.
- Bound group waits and batch sizes to match delivery objectives.
- Separate receivers/providers with distinct quotas.
- Monitor alert counts per notification and payload sizes.
- Ensure notifications link to full alert/incident views.

Grouping optimizes notification volume, not an excuse to ignore queue age or delivery failures. If a batch fails, you must know which alerts were inside it and whether it can be retried/replayed safely.

## 21. Controlled Fallback Channels and Rerouting

Fallbacks keep critical notifications flowing during primary provider outages, yet fallbacks carry their own quotas, latencies, costs, and failure modes.

Before enabling fallback, define:

1. Which errors trigger fallback: provider outage, auth failure, prolonged throttling, or queue age exceeding deadline.
2. Which notifications qualify for failover: critical pages, high priority, or all notifications.
3. Whether the backup provider has verified capacity, credentials, and destinations.
4. How idempotency/deduplication works across both providers.
5. Conditions to stop failing over once the primary provider recovers.
6. How delivered channels and per-attempt statuses are recorded.

Never automatically blast every retry across all providers. That multiplies messages, exhausts backup quotas, and floods responders with duplicates. Use a clear state machine selecting one active path at a time unless policy intentionally mandates multi-channel paging.

## 22. Runbook When Queues or Providers Misbehave

When alerted on delivery health, responders can follow this sequence:

1. Identify affected queue, priority, provider, channel, environment, and start time.
2. Inspect queue depth, oldest age, enqueue rate, delivery throughput, and retry backlog.
3. Break down failure ratios by provider/error class; distinguish network, 429, 5xx, auth, payload, and quota failures.
4. Check worker health, in-flight count, consumer lag, partition assignments, and queue storage.
5. Read `Retry-After`/quota reset headers and compare against active limiters/concurrency.
6. Identify delayed critical notifications; evaluate fallback per policy.
7. Reduce unnecessary enqueues via grouping/digesting or approved throttling of bulk lanes.
8. Adjust worker/concurrency counts strictly within confirmed provider and queue capacity.
9. Triage DLQ with its owner; replay only after confirming messages remain valid and deduplicated.
10. Verify queue age drops, delivery SLIs recover, and provider error rates stabilize before closing the incident.

Never purge queues just to zero out dashboards. Never ignore DLQ or expired counts. Never set infinite retries or divert all traffic to a fallback without confirming backup quotas first.

## 23. Testing Delivery Pipelines and Provider Limits

Before relying on production paging, test these scenarios in a sandbox or with controlled fault injection:

| Scenario | Expected Outcome | Signals to Verify |
|---|---|---|
| Provider accepts request | Message transitions to accepted and queue drains | Delivery counter, latency, and provider message ID |
| Provider returns HTTP 429 with `Retry-After` | Workers slow down and retry only after allowed time | Throttled counter, retry backlog, no retry storm |
| Provider returns transient HTTP 503 | Retries apply backoff and jitter | Attempt count, queue age, and eventual success |
| Expired credentials; provider returns 401/403 | No tight retry loop; configuration owner alerted | Auth error class and notification route |
| Invalid destination | Permanent failure or DLQ per policy | DLQ count, reason, and owner |
| Worker crashes after provider accepted | Redelivered without duplicate page if idempotency supported | Attempt history and provider receipt |
| Provider latency spikes | In-flight concurrency remains bounded | Attempt duration, queue wait, and circuit state |
| Queue consumer stops | Queue age climbs and worker alert fires | Consumer health, oldest age, backlog |
| Daily quota nears exhaustion | Warning fires before hard limit hits | Quota remaining, consumption rate, and forecast |
| DLQ grows | Alert fires; messages retained for inspection | DLQ depth, error class, and retention |
| Primary provider outage | Fallback sends only qualifying priority traffic | Fallback attempts, dedupe, and backup quota |
| Provider recovers | Retry backlog drains cleanly | Net drain rate and delivery SLI |
| Queue storage fails | Enqueue failures detected via independent signal | Publish errors, queue backend health |

Test both the delivery path and delivery-monitoring alerts. A test that merely sees HTTP 2xx from a worker is insufficient; verify message state, receipts where available, metric updates, rule evaluation, and arrival at the right recipient.

## 24. Integrated Example: Provider Throttling During Peak Load

A platform receives an alert surge after a regional incident. Notification queue depth climbs from 500 to 18,000 messages. The paging provider returns HTTP 429 with `Retry-After: 60` seconds. Workers previously retried after 2 seconds, inflating request volume and swelling the queue further.

The on-call team executes:

1. Confirms queue depth, oldest age, enqueue rate, and delivery throughput by priority.
2. Breaks down 429s by provider/account and discovers multiple producers sharing the same quota.
3. Updates the limiter to honor `Retry-After`, cuts concurrency, and applies jitter.
4. Preserves capacity for the critical lane; temporarily defers bulk/digest lanes per policy.
5. Verifies the backup provider has spare quota without sharing the same account limit.
6. Monitors retry backlog, DLQ, and notification expiries; avoids replaying stale messages.
7. Once the provider resets quota, ramps throughput gradually while watching net drain rate.
8. Confirms oldest critical message age returns within target, delivery SLIs recover, and no duplicate pages occurred.

Root cause was not merely queue size, but a retry policy ignoring provider limits. Scaling out workers before fixing the limiter would have worsened throttling.

## 25. Key Principles to Remember

- Distinguish alert firing, notification intent, queue accepted, provider accepted, destination delivered, and human acknowledged.
- Monitor queue depth alongside oldest age, enqueue rate, delivery throughput, retry backlog, and DLQs.
- Classify transient, permanent, authentication, payload, quota, and internal errors separately.
- Retries require budgets, exponential backoff, jitter, deadlines, and expiry policies.
- Respect HTTP 429, `Retry-After`, quota resets, rate limits, and provider concurrency caps.
- Use circuit breakers, limiters, and DLQs to shield providers while preserving undeliverable messages.
- Build idempotency to curb duplicates when workers crash or messages redeliver.
- Define delivery SLIs per channel and priority; provider acceptance does not equal human ACK.
- Enforce priority lanes and tested fallbacks; never let bulk traffic starve critical paging.
- Monitor the delivery pipeline over an independent path so silent delivery failures still trigger alerts.
- Test 429, 5xx, auth failures, worker crashes, DLQs, quota exhaustion, and provider recovery before depending on the pipeline in real incidents.
