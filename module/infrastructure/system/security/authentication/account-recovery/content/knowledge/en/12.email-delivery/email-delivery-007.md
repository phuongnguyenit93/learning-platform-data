# Recovery email delivery telemetry

## 1. Telemetry needs to answer the right questions about delivery

Recovery email delivery telemetry is the observability data covering the creation, queuing, sending, and delivery-feedback receipt for recovery emails. It helps operations teams know where users are waiting, which provider is experiencing issues, whether emails are delivered after proof expires, and whether the system is being abused for bulk mailing.

In password, MFA, passkey, or authenticator-device recovery, mail delivery affects both usability and security. A stuck queue can cause tokens to expire before reaching users. A dashboard containing full URLs can become the exact place that leaks those tokens. Therefore, telemetry must observe the necessary effects without copying recovery workflow secrets.

**Email send or delivery status is not proof of identity verification.** A provider reporting delivery, a loaded pixel, or a GET request on a link is never enough to permit changing passwords, bypassing MFA, enrolling passkeys, or issuing login sessions.

### Questions to answer

- How many valid notifications did the system create, and how many have not been sent yet?
- Does latency reside in the internal queue, the provider call, or downstream processing?
- Are metrics counting business actions, network attempts, or provider callbacks?
- How many unknown outcomes exist due to missing signals, rather than confirmed success or failure?
- Is observational data duplicated, delayed, spoofed, or leaking account information?

This lesson presents a provider-independent model. Event and metric names illustrate an internal contract, not mandatory API names for a specific mail service.

## 2. Distinguishing units before counting

One recovery request can lead to one notification, multiple send attempts, and multiple webhooks. Treating every record as one email corrupts success rates as soon as retries appear.

| Unit | Meaning | Typical relationship |
| --- | --- | --- |
| Recovery attempt | A recovery workflow for a specific account and purpose. | May have an initiation notification, resends, and outcome notifications. |
| Logical notification | A business message that needs to be sent. | Network retries of this message keep the same logical identifier. |
| Delivery attempt | One execution of a send call to a provider. | One notification may have multiple attempts. |
| Provider message | A message object recorded by a provider. | There may be multiple messages if retries are not deduplicated or providers change. |
| Provider event | An event such as deferred, delivered, or bounce. | One message has many events; the same event may be redelivered. |

An approved resend action may create a new notification, whereas retrying the same send command does not turn into a resend. Notification counts and attempt counts must be reported separately.

For example, a notification with three network attempts and two duplicate callbacks still contributes only one unit to the denominator of the message delivery rate. Those three network attempts may contribute three units to cost and send-error metrics. Duplicate callbacks contribute only to redelivery-detection metrics, without inflating delivered email counts.

### 2.1. Identifiers used for correlation

A correlation chain can look like:

```text
recovery_attempt_id
  -> notification_id
      -> delivery_attempt_id
          -> provider_account + provider_message_id
              -> provider_event_id
```

IDs must have clear scoping. `provider_message_id` may only be unique within one provider's account. Never assume it is unique across all environments, tenants, and providers.

Correlation IDs must not grant recovery privileges. Knowing a `notification_id` or `provider_message_id` must not allow retrieving tokens, viewing email addresses, or accessing profiles. The link to the account stays in an access-controlled business store; there is no need to put account IDs into every log or metric.

## 3. Building an event catalog with precise semantics

An illustrative catalog:

| Event | What was observed | What cannot be concluded yet |
| --- | --- | --- |
| `notification.created` | A logical notification was durably persisted. | The provider received the email. |
| `notification.suppressed` | Internal policy disallowed sending that notification. | The address does not exist or the account was compromised. |
| `notification.expired_before_dispatch` | Proof expired before dispatch was permitted to start. | The user received an expired email. |
| `dispatch.started` | A provider call began. | The call arrived or was accepted. |
| `dispatch.accepted` | Provider confirmed acceptance per their contract. | The message reached the recipient's inbox. |
| `dispatch.rejected` | A definitive rejection occurred at the send step. | All subsequent retries will fail. |
| `dispatch.unknown` | Outcome could not be determined, e.g., timeout after transmitting request. | Email was not sent; provider may have received it. |
| `delivery.deferred` | Provider reports delivery is currently delayed. | Permanently failed. |
| `delivery.reported_delivered` | Delivery success signal received per provider definition. | User read it or email is in inbox rather than spam. |
| `delivery.reported_bounce` | Nondelivery feedback received per mapped classification. | Account owner intentionally rejected recovery. |
| `complaint.received` | Source-authenticated complaint feedback received. | Recipient proved identity or requested factor changes. |

For many systems, delivered reflects that the receiving server accepted the message. Document the actual semantics of each adapter; do not assume all providers define this term identically.

Classify bounces into operationally meaningful categories like permanent, transient, or unclassified per the source contract. A send-API layer error, a post-acceptance bounce, and an internal suppression are three distinct situations.

### 3.1. Do not collapse everything into a monotonically increasing state

An enum like `NEW < SENT < DELIVERED < FAILED` easily creates bugs. Callbacks can arrive out of order; complaints can arrive after delivered; nondelivery feedback can also surface after an earlier acceptance signal.

Store authenticated events and build separate derived views:

- First time the provider accepted the notification.
- First delivered signal.
- Whether any bounce or complaint occurred and under which classification.
- Latest signal received, attempt count, and confidence of current outcome.

An old callback must not erase a known event. If two events appear contradictory, retain the source and timestamps for investigation rather than picking the later-arriving one and deleting history.

### 3.2. Separate delivery state from recovery state

Events such as `recovery.proof_accepted`, `recovery.completed`, or `session.revoked` belong to a different business state machine. They can be correlated to find where users face friction, but never inferred from delivered or click events.

Delivery webhooks must never directly mark an account verified, extend tokens, or remove MFA. Any effect such as placing a receiving channel under suppression also requires scoped policy, an authenticated source, and proper auditing.

## 4. Designing normalized events without secrets

An illustrative event:

```json
{
  "schemaVersion": 1,
  "eventId": "evt_example_07",
  "eventType": "delivery.reported_delivered",
  "source": "provider_webhook",
  "notificationId": "ntf_example_21",
  "deliveryAttemptId": "att_example_03",
  "provider": "mail_provider_a",
  "providerAccountRef": "mail_account_prod_1",
  "providerMessageId": "msg_example_44",
  "providerEventId": "pevt_example_08",
  "occurredAt": "2026-11-23T07:00:05Z",
  "receivedAt": "2026-11-23T07:00:08Z",
  "recordedAt": "2026-11-23T07:00:08Z",
  "reasonCategory": "none",
  "templateFamily": "recovery_initiation",
  "templateVersion": "v3",
  "region": "region_a"
}
```

Values illustrate structure only. `deliveryAttemptId` may still be unresolved when a callback arrives; the schema must allow an unmatched state instead of fabricating a mapping.

Do not place raw tokens, token hashes, recovery URLs, OTP codes, cookies, authorization headers, email bodies, or full provider payloads into general observability events. Even a token hash can create unnecessary linkage to the verification store and is not a suitable correlation identifier.

### 4.1. Three timestamps answering three questions

- `occurredAt`: when the source states the event happened.
- `receivedAt`: when your system received the callback or response.
- `recordedAt`: when the normalized record was durably persisted.

Differences between them help separate slow mail delivery from slow callbacks or slow telemetry processing. Provider-sent timestamps must be checked for format and sanity; clocks across systems can drift.

Use UTC to store timestamps and render local time zones in the presentation layer. For durations measured inside a single process, monotonic clocks avoid effects from system clock adjustments. For timestamp subtraction across machines, monitor clock synchronization and never turn abnormal negative values into fake successful metrics.

Timestamps in webhooks must not be used to extend tokens. Expiration and authorization conditions remain governed by the recovery service.

### 4.2. Minimizing personal data and linkability

Most metrics do not need email addresses. If abuse investigations require correlation by recipient, use a keyed pseudonymization mechanism with appropriate scoping in a restricted store, such as a domain-separated HMAC with an authenticated tenant. Never use raw SHA-256 of an email as if it were anonymous data; common emails can be brute-forced.

Pseudonymized data can still be linked back to an individual when combined with mappings or external info. Restrict retention, access permissions, and intended use. Key rotation or algorithm changes must consider impacts on data correlation across active investigation windows.

## 5. Collecting data via durable side effects

```mermaid
flowchart LR
    R[Recovery Service] --> O[Mail Send Outbox]
    O --> W[Send Worker]
    W --> P[Email Provider]
    P --> H[Authenticated Webhook]
    R --> E[Internal Event Store]
    W --> E
    H --> E
    E --> V[Projections and Aggregations]
    V --> M[Metrics and Alerts]
    V --> D[Permissioned Lookup]
```

The diagram separates email delivery from monitoring data export. A failing exporter must not cause a worker to resend an email already accepted by the provider.

### 5.1. Tie events to committed transactions

If `notification.created` is emitted before the notification-creation transaction commits, telemetry can count an email that does not exist. Record minimal operational events within the same transaction and export them asynchronously via an outbox.

Similarly, a `dispatch.accepted` event should reflect an outcome persisted alongside the provider message mapping. Do not merely increment a counter and treat that counter as the source of truth for business state.

Distinguish mandatory audit records from regenerable metric data. If the system requires a sensitive state transition to have durable auditing, enforce that condition at the business boundary. Temporary dashboard or tracing unavailability does not permit skipping audits, nor is it a reason to resend emails.

### 5.2. Keep uncertain send outcomes separate

A timeout can occur after the provider received the request. Record `dispatch.unknown`, preserve the notification ID, and keep the send key stable if the provider supports idempotency. Reconcile using supported capabilities instead of immediately recording a definitive failure and sending under a new identifier.

If failing over to another provider, each provider message still needs its own mapping. A notification delivered by both providers must be counted only once in the per-notification success rate, while also surfacing signals about potential duplicates and incurred costs.

Identifiers for idempotency and telemetry complement each other without replacing one another. A "sent once" counter does not create a constraint preventing two workers from executing the same side effect.

## 6. Webhooks: authentication, deduplication, and late arrival

Webhooks are external inputs. Authenticate them before treating them as trusted data or letting them influence send policy.

### 6.1. Illustrative ingestion sequence

```text
receive bounded raw request
verify transport and provider authentication contract
verify signature over the required raw bytes
apply timestamp/replay rules supported by that provider
parse and validate bounded schema
resolve trusted provider account and message mapping
normalize only allowlisted fields

BEGIN TRANSACTION
    insert normalized event using provider-scoped dedupe key
    if event was newly inserted:
        enqueue projection update
COMMIT

acknowledge durable acceptance
```

Signature, timestamp, and key-rotation mechanisms depend on the provider. Do not invent a generic HMAC formula and assume it fits every webhook. If the contract signs the raw body, parsing and re-serializing JSON before verification can alter the signed bytes.

IP allowlists can serve as an additional layer, but do not by themselves prove payload integrity. If a webhook serves multiple accounts or tenants, the authenticated source must map to the right sending account; never trust a `tenantId` inside the body to choose where to update.

The raw body needed for signature verification can be held temporarily in memory with a size limit. Prevent frameworks from logging raw bodies automatically. If original payloads must be kept for investigation, use a separate store with encryption, restricted access, and explicit retention; the normal event store holds only normalized fields.

### 6.2. Deduplicate by event, not merely by message

A deduplication key can be:

```text
(provider, trusted_provider_account, provider_event_id)
```

Deduplicating solely on `provider_message_id` drops distinct valid events for the same message, such as deferred followed by delivered. Provider redelivery of the same event must be detected with a durable constraint and idempotent projection updates.

If a provider lacks a stable event ID, the adapter needs a well-defined fingerprint strategy over stable fields. Never assume hashing every raw request solves the problem: redeliveries can alter metadata fields, while two distinct valid events can look nearly identical. Limitations of deduplication must be documented in metric calculations.

An ACK should only be returned after durable persistence has committed. If you ACK before saving and the process crashes, the provider may not resend. If you saved yet the ACK response is lost, the callback will be redelivered and must be handled safely.

### 6.3. Callbacks can arrive before mappings or out of order

A callback may arrive before the worker finishes saving the provider message ID. Hold authenticated events in a bounded matching buffer, using secret-free correlation metadata if the provider contract supports it, then reconcile once the mapping is ready.

Never assign an unknown message to an account based on a recipient claimed by the callback. Never call an arbitrary URL inside a payload to "fetch more details"; all reconciliation calls need pre-configured endpoints and credentials.

For late callbacks, keep both occurrence time and receipt time. Projections update by event semantics, not solely by arrival order. Unknown event types or invalid mappings are recorded under bounded error categories and processed with bounded resources.

## 7. Metrics to measure and choosing denominators

### 7.1. Core metric set

| Group | Illustrative metric | Unit |
| --- | --- | --- |
| Valid demand | `recovery_email_notifications_created_total` | Logical notifications created. |
| Policy | `recovery_email_notifications_suppressed_total` | Decisions not to send by reason group. |
| Send attempts | `recovery_email_dispatch_attempts_total` | Attempts, categorized accepted/rejected/unknown. |
| Queue | `recovery_email_queue_wait_seconds` | Time from creation to first attempt. |
| Backlog | `recovery_email_pending_notifications` | Notifications lacking a resolved dispatch outcome. |
| Oldest job | `recovery_email_oldest_pending_age_seconds` | Age of the oldest waiting notification. |
| Delivery signal | `recovery_email_first_delivery_reports_total` | Notifications receiving a delivered report for the first time. |
| Callbacks | `recovery_email_webhook_events_total` | New, duplicate, unauthenticated, or unmatched events. |
| Callback lag | `recovery_email_webhook_lag_seconds` | Latency per defined timestamp milestones. |
| Token budget | `recovery_email_proof_remaining_at_dispatch_seconds` | Time remaining before expiration when sending starts. |

Metric names and types must follow your actual monitoring system. Counters count events, gauges represent current state, and histograms describe duration distributions. Never turn queue depth into a monotonically increasing counter.

Attempt-level dispatch metrics can show high error rates while most notifications still go out via retries. Conversely, a spotless per-attempt accepted rate can hide a group of notifications stuck forever without ever being attempted. Monitor both units together.

### 7.2. Do not divide callbacks in a window by new requests in that window

An error-prone calculation is:

```text
delivered callbacks received in 5 minutes
-----------------------------------------
notifications created in those 5 minutes
```

The numerator may belong to earlier emails, while the denominator may not have had time for callbacks yet. The ratio can even exceed 100% when callbacks are redelivered or a backlog clears.

Use cohorts by notification creation time and a clearly defined deadline:

```text
C = eligible notifications created in interval [t0, t1)
D = evaluation deadline measured from creation
T = report computation time

only evaluate fully when T >= t1 + D
or include only items that have reached age D
```

An example handoff SLI:

```text
handoff_within_D =
    notifications in C with first provider accepted within D
    / total notifications in C
```

Another SLI for delivery signals:

```text
delivery_signal_within_D =
    notifications in C with valid delivered signal within D
    / total notifications in C
```

The second metric measures provider-supplied signals, not inbox arrival rates for users. Specify whether verified occurrence time or system receipt time is used; both choices answer different questions. When using occurrence time, publish data lag and the possibility of report adjustments after late callbacks arrive.

The denominator must not silently drop rejected, unknown, or queue-expired messages to make rates look prettier. If an SLI only evaluates policy-eligible notifications, publish the criteria and report excluded counts with reasons separately. Suppression must be recorded right at the decision point, not used later to relabel infrastructure failures.

### 7.3. Numerical example with clear units

Suppose an illustrative cohort has 1,000 eligible notifications, all old enough to evaluate:

- 990 notifications were accepted by the provider within the 30-second handoff deadline.
- 5 notifications were accepted after that deadline.
- 5 notifications still had unknown handoff outcomes at reconciliation time.

The 30-second handoff SLI is `990 / 1000 = 99%`, not `990 / 995`. Unknown cases remain part of the experience that needs explanation.

In the same cohort, another report records 980 notifications with a delivered signal within 120 seconds, 10 with signals after the deadline, 4 with permanent bounces, and 6 without a confirmed delivery result. The within-deadline delivered signal rate is `980 / 1000 = 98%`.

The figures 30 seconds and 120 seconds illustrate calculation only. Real targets must suit proof lifetimes, delivery architecture, and product expectations. Outcome buckets are snapshots at reconciliation time; late events can add information but must not erase deadline-miss history.

### 7.4. Latency and coverage must go together

P95 or P99 computed solely over emails with observed results omits the group that lost signals altogether. A low P99 does not prove every user receives mail quickly.

Report latency distributions alongside unknown rate, matured item count, callback coverage, and age of unresolved notifications. When the denominator is zero, display no data instead of returning 0% or 100%. At low traffic, alerts must check sample size to avoid mistaking noisy percentage swings for widespread outages.

## 8. Choosing labels, logs, and traces without building a sensitive data store

### 8.1. Labels need bounded cardinality

You can group by provider alias, region, environment, template family, normalized outcome group, and reason category. Template version also needs management of actively tracked version counts.

Never use email addresses, tokens, URLs, notification IDs, trace IDs, provider message IDs, or free-form error messages as metric labels. They cause high cardinality, raise costs, and can leak data. Tenant ID is also not automatically a good label if the system has very many tenants; bounded buckets and a permissioned analytics store may be needed for details.

Do not turn arbitrary provider error codes directly into new labels. Adapters map into bounded groups, store needed diagnostics in restricted-access stores, and strip embedded tokens or recipients from errors.

### 8.2. Structured logs and traces across async processing

Logs can retain event ID, notification ID, attempt ID, outcome, and normalized reason code. These IDs still need access controls because they link to recovery activity.

Span names use operation names or route templates like `/account-recovery/email`, not actual URLs containing query tokens. Never place tokens or emails into trace baggage, attributes, or exception messages. Across queues and webhooks, use proper correlation links rather than assuming every step shares one synchronous HTTP request.

Sampling may fit detailed traces, but never use sampled traces as exact denominators for success rates. Mandatory audit data and event sets used for SLIs need corresponding completeness mechanisms; discrepancies between sources must be documented.

### 8.3. Public dashboards and support consoles have different boundaries

Aggregate operational dashboards do not need to show recipient addresses or email bodies. Support staff may need to look up a reference code given authorized context, with tenant-scoped permissions and access auditing.

Never provide an unauthenticated endpoint allowing delivery status lookup by email or notification ID. It can become an account and recovery-activity enumeration tool. Public initiation responses remain consistent even when internals know the email was suppressed, bounced, or unsent.

## 9. Alerts must pinpoint the failing layer

| Signal | Potential issue to check | Initial investigation action |
| --- | --- | --- |
| Queue age rising, few dispatches | Workers, queue, job locks, or send rate limits. | Check backlog, worker health, and internal quotas. |
| Dispatch rejected rising by provider | Credentials, sender config, quotas, or API errors. | Inspect normalized error groups and deployment changes. |
| Dispatch unknown rising | Timeouts or unstable connectivity. | Reconcile state before retries or failover cause duplicates. |
| Accepted steady but callbacks drop | Webhook receiver, adapter, mapping, or slow provider events. | Check telemetry pipeline health and callback auth errors. |
| Bounces rising by destination group | Channel quality, receiver policy, or delivery incident. | Inspect bounce classifications and affected scope. |
| New locks/requests and notifications surge | Recovery flow abuse or genuine demand spike. | Combine request sources, quotas, and risk signals. |
| Many notifications have low remaining token time at dispatch | Queue too slow or mismatched lifecycle config. | Check time budgets and expired-job drop policies. |
| Invalid webhooks rising | Wrong keys, rollout bug, or spoofed input. | Check auth sources, key rotation, and schema with proper privileges. |

Alert thresholds and windows must reflect traffic, baselines, deadlines, and impact. Multiple windows can distinguish a brief slowdown from sustained error-budget burn. Even a signature error at low traffic may merit investigation, yet external callers must not be able to trigger unbounded alerts at will.

Separate monitoring-loss alerts from mail-delivery failure alerts. If the webhook receiver goes down, dashboards must not conclude all emails permanently failed or all succeeded. Display unknown results and data staleness.

Never lower MFA requirements, extend tokens, or change recipient addresses to improve metrics. Permitted provider changes must still uphold anti-abuse policies, notification correlation, and duplicate management.

## 10. Reconciliation and incident response

An investigation workflow can follow these steps:

1. Select the cohort and identify the affected class: undispatched, rejected, unknown, or missing callbacks.
2. Compare the business store, outbox, and event store to see what committed.
3. Check provider message mappings and unmatched events; confirm callbacks were authenticated and deduplicated.
4. If needed, reconcile using a configured provider API with least privilege, never fetching arbitrary reconciliation URLs from payloads.
5. Decide whether to retry, wait, fail over, or drop expired notifications per policy, then audit that decision.
6. After recovery, recompute projections and SLIs under published late-data rules.

Keeping a path to rebuild projections from normalized events allows fixing counting bugs without resending emails. Updating metrics or fixing mappings must not produce new recovery side effects.

Retention must be separated by purpose: aggregate metrics can be kept longer than detailed logs; events linkable to recipients need tighter bounds; sensitive raw payloads require clear investigative justification. Backups and incident exports also fall within this governance scope.

If the telemetry system is disrupted, track event export backlog, potential dropped records, and replay capabilities. Never grow memory buffers unboundedly or log full requests to compensate for lost metrics. Those shortcuts can turn an availability outage into a data leak.

## 11. Illustrative scenario: one email, multiple transmissions

Suppose notification N is created at 09:00:00 with a token having a dedicated expiration:

```text
09:00:01  Delivery attempt A1 starts.
09:00:03  A1 times out; interim dispatch outcome is unknown.
09:00:04  Provider emits callback for message M; mapping not yet saved.
09:00:05  Authenticated event is held pending match and later reconciled with N.
09:00:06  System confirms provider accepted message M.
09:00:08  Delivered event D1 arrives and is durably stored.
09:00:09  Provider redelivers D1; deduplication catches the duplicate.
```

Reporting results must keep clear:

- There is one logical notification and one illustrated send attempt.
- The attempt initially had an unknown outcome; after reconciliation, provider acceptance was confirmed.
- There is one new delivered signal for N and one redelivered callback.
- None of the data above provides proof that the user opened the email, changed their password, or completed recovery.

If a worker retried before reconciliation, the new attempt must be recorded separately. Whether a second message exists depends on idempotency capabilities and actual provider outcomes; telemetry must not collapse them into one call that never happened.

If D1 only arrives at 09:06 despite the provider recording occurrence at 09:00:08, the system needs to distinguish callback lag from reported delivery latency. Backfilling timestamps on dashboards must not erase the window during which operations did not know the outcome.

## 12. Scenarios to verify during implementation

- Redeliver the same webhook multiple times, including concurrently; only one new business event and one first-delivery update are counted.
- Send deferred, delivered, bounce, or complaint in varying orders; history is not wrongly overwritten and projections preserve semantics.
- Have callbacks arrive before mappings or after the reporting window; data is buffered for matching, reconciled, and adjusted per contract.
- Simulate timeouts after the provider received the request; initial outcome is unknown, and retries do not assume unsent.
- Disable metric or tracing exporters; telemetry recovery does not trigger resending already-accepted emails.
- Disable the webhook receiver; dashboards show coverage loss and stale data rather than guessing delivery outcomes.
- Test invalid signatures, mismatched provider accounts, oversized bodies, and unknown event types; never mis-update tenants or create arbitrary labels.
- Inject dummy tokens into URLs, bodies, and simulated errors; verify they do not appear in logs, traces, metrics, or alert messages.
- Compute cohorts containing retries, multiple provider messages, duplicate callbacks, and unmatured items; rates never exceed 100% from miscounted units.
- Test zero sample sizes, clock skew, and unresolved notifications; reports clearly reflect missing data.
- Attempt cross-tenant access and unauthenticated status lookups; telemetry never becomes an account enumeration channel or grants recovery privileges.

These are verification scenarios for an executable system, not test results already run. Email delivery telemetry is valuable when it preserves counting units, honestly surfaces what remains unknown, and aids incident response without expanding privileges or leaking secrets from the account recovery flow.