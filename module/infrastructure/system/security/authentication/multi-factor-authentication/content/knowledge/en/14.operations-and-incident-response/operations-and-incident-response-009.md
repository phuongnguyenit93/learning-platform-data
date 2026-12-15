# Monitoring Clocks, Notification Queues, and Telecom Dependencies

A user requests an MFA verification code via SMS. The application says "sent," yet the phone has not received the code. The user taps resend; two messages arrive together—the first has already expired, and the second is blocked by rate limiting. Meanwhile, the operations dashboard stays green because the SMS provider's API returned HTTP 202. Minutes later, the queue backlog grows, a carrier route in one country slows down, and sign-in success rates drop sharply.

This example illustrates why operating MFA does not stop at calling an SMS send API. The system must track the entire journey from challenge creation, enqueueing the notification, dispatching to the aggregator/provider, transiting the carrier, receiving delivery receipts, to the user entering the code and the server verifying it. Each milestone carries a distinct meaning. Collapsing everything into a single "sent" state makes it hard for the organization to pinpoint whether delay lies in the application, queue, provider, carrier, or user device.

This lesson focuses on three tightly coupled operational areas:

- **Clocks:** measuring elapsed time at each stage and knowing which clocks consume the challenge's validity budget.
- **Notification queues:** monitoring backlog, queue age, retries, dead-letter queues, and prioritization of authentication notifications.
- **Telecom dependencies:** observing SMS gateways, aggregators, carrier routes, roaming, sender identities, and delivery receipts.

The MFA/security principles in this lesson are general security principles, independent of programming language, framework, or runtime. Illustrative commands and metrics are conceptual models that must be mapped to actual platforms and policies.

This lesson belongs to the **Operations and Incident Response** chapter of the **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** module, which teaches the fundamentals of multi-factor authentication and related factors.

**After this lesson, you will be able to:**

- Model an MFA notification lifecycle from challenge to verification.
- Distinguish accepted, queued, submitted, delivered, and verified.
- Measure queue age, delivery latency, end-to-end authentication time, and OTP expiry.
- Design controlled retries, idempotency, dead-letter handling, and provider failover.
- Monitor carriers, aggregators, routes, countries, and device classes.
- Protect OTPs against replay, brute force, SMS pumping, and data leakage.
- Build dashboards, alerts, and delivery incident response runbooks.

## 1. Operational Scope of MFA Notifications

MFA spans many methods: TOTP, push notifications, hardware security keys, passkeys, email OTP, and SMS OTP. This lesson focuses on **queues and telecom dependencies**, most commonly encountered with SMS OTP and certain push/SMS notification flows.

### 1.1. MFA Authentication and Notification Delivery Are Two Distinct Flows

Notification delivery transports a message/challenge to a device. Authentication verification confirms the user has proven the required factor. The two flows are related but not identical:

- An SMS provider accepting a request does not prove the SMS reached the device.
- A delivery receipt does not prove the rightful user read the message.
- A user submitting the correct OTP does not by itself prove the SIM/device has not been hijacked.
- A successful SMS send API call does not prove MFA authentication succeeded.

### 1.2. Components to Operate

| Component | Role | Common Failure Modes |
|---|---|---|
| Authentication service | Creates challenges, checks factors and policies. | Challenge state corruption, verification timeouts. |
| Notification service | Builds and dispatches messages. | Dropped requests, duplicates, wrong mappings. |
| Message broker / queue | Holds and distributes send jobs. | Backlogs, partition hot spots, consumer lag. |
| SMS gateway / aggregator | Receives API requests and routes them. | API timeouts, quotas, throttling. |
| Carrier / SMSC | Delivers SMS across mobile networks. | Delays, rejections, route outages. |
| Handset / SIM | Receives messages. | Roaming, coverage gaps, SIM changes, device filtering. |
| Delivery receipt processor | Receives DLR/status callbacks. | Late, lost, duplicate, or mis-mapped callbacks. |
| OTP verifier | Checks challenge, expiry, and attempt limits. | Replay, clock errors, race conditions. |

### 1.3. End-to-End Outcome

The outcome to observe is not merely "SMS sent," but:

- Challenge created validly.
- Notification processed within permitted time.
- User can receive and enter the challenge within the validity window.
- Server verifies the right challenge, right session, and right policy.
- Challenge is consumed strictly under single-use semantics.
- Error/timeout states are handled safely.

## 2. Message Lifecycle and States

A message may pass through many states. Exact names vary by provider, yet the system should maintain a stable internal state model.

~~~mermaid
flowchart LR
    A["Challenge created"] --> B["Queued"]
    B --> C["Dispatched"]
    C --> D["Provider accepted"]
    D --> E["Carrier processing"]
    E --> F["Delivery receipt"]
    F --> G["User submits code"]
    G --> H["Verified / rejected / expired"]
    C --> X["Retry / route failover"]
    X --> C
    B --> Q["Expired before dispatch"]
    D --> U["Delivery unknown"]
    E --> U
~~~

### 2.1. States to Distinguish

| State | Meaning | What Can Be Concluded? |
|---|---|---|
| `created` | Challenge/message created. | Not necessarily enqueued yet. |
| `queued` | Message accepted by broker. | Waiting for a consumer. |
| `dispatched` | Consumer began processing. | Provider has not necessarily received the request. |
| `provider_accepted` | Provider accepted the API request. | Does not prove the carrier delivered it. |
| `carrier_submitted` | Provider reports handoff to carrier/SMSC. | Does not prove the handset received it. |
| `delivered` | Delivery receipt present per route/provider semantics. | Does not prove the user read or authenticated. |
| `delivery_failed` | Terminal error state reported. | Must classify as retryable or permanent. |
| `delivery_unknown` | Insufficient evidence of outcome. | Must not default to failed or delivered. |
| `verified` | Challenge verified successfully. | MFA flow satisfied factor check per policy. |
| `expired` | Challenge validity elapsed. | Must not be accepted after expiry. |

### 2.2. Provider Status Is Not Internal Truth

Providers may report statuses like `accepted`, `queued`, `sent`, `delivered`, `undelivered`, or `unknown`. The internal system must map them per contract and preserve raw provider statuses for investigation. Never merge `accepted` and `delivered`.

### 2.3. Terminal and Non-Terminal States

- Non-terminal: `created`, `queued`, `dispatched`, `provider_accepted`, `carrier_processing`, `unknown` awaiting reconciliation.
- Terminal delivery: `delivered`, `permanently_failed`, `expired_before_delivery` per policy.
- Terminal authentication: `verified`, `rejected`, `expired`, `revoked`.

A notification may be `delivered` while the authentication challenge remains unverified. Link the two state machines via challenge/message IDs instead of sharing one status field.

### 2.4. Duplicate Callbacks

Providers can send duplicate or out-of-order callbacks. The event processor needs idempotency keyed by provider event ID / message ID and must prevent an older callback from overwriting a newer state.

## 3. Clocks That Must Be Measured Separately

No single "SMS delivery time" suffices for operations. Record timestamps per event and compute durations purposefully.

| Clock | Start | Stop | Meaning |
|---|---|---|---|
| Challenge creation time | Challenge request | Challenge persisted | State creation latency. |
| Queue wait time | Enqueued | Consumer starts | Worker queuing delay. |
| Dispatch time | Consumer starts | Provider request sent | Internal processing time. |
| Provider acceptance time | Provider request sent | Provider accepted/rejected | API/provider latency. |
| Carrier delivery latency | Carrier submitted | Delivery receipt | Network transit time (per receipt). |
| Notification end-to-end | Challenge created | Delivery receipt or user submit | Must specify the stop event. |
| User completion time | Challenge presented/requested | Verified | User MFA completion experience. |
| Queue age | Message enqueued | Now or dequeue | Age of waiting messages. |

### 3.1. Do Not Confuse Provider Latency with Elapsed User Journey

A message might take 2 seconds at the provider yet sit in the queue for 25 seconds. Good provider latency does not mean users receive codes quickly.

### 3.2. Delivery Receipt Is a Milestone, Not End-to-End Success

A carrier may return a `delivered` DLR while the user still has not entered the code. The device may be off, SMS may be filtered, the user may miss it, or the challenge may no longer match the session.

### 3.3. Record Both Event Time and Ingestion Time

Callbacks can arrive late. Store:

- `event_at`: when the provider/carrier reports the event occurred.
- `received_at`: when the callback arrived at your system.
- `processed_at`: when the event processor updated state.

Differences among these timestamps separate carrier delays from callback ingestion delays.

### 3.4. Clocks Need Source and Confidence

Record whether a timestamp originated from the authentication service, broker, provider, or callback. If a provider does not supply reliable event times, never assume `received_at` equals when the handset received the message.

## 4. OTP Validity and Clock Semantics

OTPs have finite validity lifetimes. Queue delays directly consume the time remaining for the user to enter the code.

### 4.1. When Does Expiry Start?

A common policy assigns server-determined `issued_at` and `expires_at` when the challenge is created. Resending a notification does not automatically extend the old challenge's validity.

Semantics to document explicitly:

- When is the challenge created?
- Is expiry measured from issuance or another event?
- If queued late, how much validity remains?
- Does a resend create a new challenge?
- Is the old challenge revoked?
- Is any grace period permitted, and why?

### 4.2. Do Not Extend OTPs Indefinitely Because SMS Is Slow

If a message sits in a queue too long, sending a nearly expired OTP leaves the user with an unusable code. Yet automatically extending expiry to "compensate" for carrier lag widens the attack window. Define clear policy: drop stale messages, issue a new challenge when the user validly requests one, enforce rate limits, and revoke old challenges per defined semantics.

### 4.3. Check Freshness Before Dispatch

Before sending, the consumer should verify:

- Is the challenge still active?
- Is the session still valid?
- Does the message match the right recipient/channel?
- Does remaining lifetime exceed the minimum delivery budget?
- Has the challenge been superseded/revoked?

If checks fail, do not dispatch an expired code or one tied to an invalidated session.

### 4.4. Clock Authority

Expiry and verification must rely on trusted server-side time, synchronized clocks, and consistent rules. Never trust client timestamps to extend validity. In distributed services, control clock skew and compare timestamps in UTC.

### 4.5. One-Time Use and Concurrent Verification

Challenges must be consumed atomically per policy. Two concurrent verification requests must never both succeed with the same OTP when single-use semantics apply. Record `consumed`/`revoked` states and handle server-side race conditions.

## 5. Notification Queue: Architecture and Responsibilities

Queues absorb traffic bursts and decouple authentication requests from delivery providers, but also introduce latency and new failure modes.

### 5.1. Components

- Producer creates notification jobs from challenge events.
- Broker persists jobs per durability policy.
- Consumer pulls jobs and checks freshness/authorization.
- Provider adapter dispatches requests along routes.
- Callback processor ingests delivery events.
- Reconciliation worker resolves unknown statuses.
- Dead-letter queue holds jobs failing beyond retry policy.

### 5.2. Minimum Queue Message

A message may carry:

- Opaque message ID.
- Challenge reference (omit plaintext OTP if unnecessary).
- Protected recipient reference/token.
- Channel and route policy.
- Created/enqueued/expiry timestamps.
- Priority class.
- Idempotency key.
- Attempt count and retry metadata.
- Correlation/trace ID.

Keep plaintext OTPs, secrets, and full phone numbers out of broker metadata/logs wherever architecture permits.

### 5.3. Queue Durability and Delivery Semantics

Choose at-least-once, at-most-once, or effectively-once semantics per broker and application design. In practice, a provider call may succeed while the consumer times out before committing state. Therefore idempotency and reconciliation are essential; never assume end-to-end exactly-once delivery.

### 5.4. Queue Isolation

Isolate queues by channel, tenant, region, or priority when needed so one traffic burst cannot exhaust worker capacity for other flows. Prevent one tenant or country route from creating a hot partition affecting the entire system.

## 6. Monitoring Queue Age, Backlog, and Consumer Lag

Queue depth is one signal, but insufficient on its own. 100,000 fresh messages can be less urgent than 500 messages waiting too long in a short-TTL OTP flow.

### 6.1. Core Metrics

| Metric | Question |
|---|---|
| Queue depth | How many messages are waiting? |
| Oldest message age | How long has the oldest message waited? |
| Enqueue rate | How fast are new messages entering the queue? |
| Dequeue / processing rate | How many messages are consumers processing? |
| Consumer lag | How far behind the producer are workers? |
| In-flight count | How many messages are currently being processed? |
| Expired-before-dispatch | How many challenges expired before being sent? |
| Retry rate | How many messages require retries? |
| DLQ depth / age | How many messages are quarantined and for how long? |

### 6.2. Queue Age Often Mirrors User Pain Closer Than Depth

Track percentiles of queue wait (`p50`/`p95`/`p99`) and oldest age. Alert when age approaches the remaining validity budget rather than waiting for queue depth to cross an arbitrary number.

### 6.3. Backlog Growth

If enqueue rate exceeds sustainable processing rate over time, backlogs grow. Scaling consumers helps only while provider quotas, carrier capacity, and downstream rate limits still have headroom.

### 6.4. Consumer Health

Monitor:

- Active/healthy consumer count.
- Processing duration.
- Poll/lease/heartbeat failures.
- Partition assignments/rebalances.
- Worker saturation.
- Provider throttling.
- Callback processing lag.

### 6.5. Queue Age by Cohort

Segment by region, country, carrier route, channel, and priority. A global average can hide a severely degraded carrier route.

## 7. Priority, Fairness, and Isolation

MFA notifications may serve logins, transaction step-up, account recovery, or administrative actions. Not every message has equal urgency and risk.

### 7.1. Priority Classes

A model may distinguish:

- Interactive authentication challenges waiting on a user.
- Security-critical policy step-ups.
- Non-urgent notifications.
- Reconciliation/status lookups.
- Bulk/marketing messages (if sharing a platform, isolate separately).

Never let bulk traffic starve worker or route capacity for authentication messages.

### 7.2. Fairness

Apply quotas or weighted fair scheduling so one tenant, sender, or country cannot monopolize capacity. Watch for lower-priority starvation while protecting critical-flow SLAs.

### 7.3. Per-Recipient Throttling

Rate-limit sends per recipient/account/device/session to counter SMS bombing and toll fraud. Combine limits with fraud/risk signals rather than IP alone.

### 7.4. Priority Never Overrides Security Policy

Even a high-priority challenge must still pass authorization, rate limits, destination validation, and expiry checks.

## 8. Retry, Backoff, and Idempotency

Retries handle transient faults, yet poorly designed retries amplify load or send duplicate SMS messages.

### 8.1. Error Classification

| Error Class | Examples | Handling |
|---|---|---|
| Transient | Timeouts, connection resets, 5xx, temporary throttling | Retry with backoff/jitter if validity and budget remain. |
| Permanent | Invalid destination, unsupported route, policy rejection | Do not retry indefinitely; surface error and handle per policy. |
| Ambiguous | Provider timeout after request may have been accepted | Reconcile via idempotency/provider reference before retrying. |
| Expired / stale | Challenge expired or session revoked | Drop/cancel; never send stale codes. |

### 8.2. Exponential Backoff and Jitter

Increase retry delays exponentially with jitter so workers do not retry in lockstep. Set:

- Maximum attempts.
- Maximum elapsed retry time.
- Per-provider/per-route concurrency.
- Per-recipient send limits.
- Challenge expiry cutoff.

### 8.3. Idempotency

Use a stable idempotency key for each delivery intent. If a consumer crashes and reprocesses a message, the system recognizes the request was already sent/accepted and avoids issuing redundant sends.

### 8.4. Timeouts Do Not Prove the Provider Did Not Send

If an API call times out after the provider received the request, retrying can send two SMS messages. Query provider status or use idempotency keys/references where supported. If indeterminable, record `delivery_unknown` and apply user-protective policies.

### 8.5. Retry Budgets

Retry budgets cap total retry pressure on dependencies. When a provider is degraded, cutting retries, queuing carefully, or tripping a circuit breaker protects the system better than raising concurrency.

## 9. Dead-Letter Queues and Message Reconciliation

A DLQ isolates messages that cannot be processed within retry policy. A DLQ is not a place where messages are forgotten.

### 9.1. When to Route to the DLQ

- Permanent failure.
- Retry budget exhausted.
- Invalid payload/schema.
- Unsupported route.
- Message expired.
- Manual quarantine per security/incident policy.

### 9.2. DLQ Metadata

Record message ID, challenge reference, reason code, attempts, first/last failure times, provider route, correlation ID, and expiry. Avoid storing plaintext OTPs and raw PII.

### 9.3. Safe Re-Drive

Before replaying:

- Confirm the challenge is still active and matches the session.
- Determine whether replay risks duplicate side effects.
- Confirm the provider/route is healthy.
- Enforce rate/concurrency limits.
- Obtain approval if replay might resend notifications or confuse users.
- Log execution ID and outcome.

### 9.4. Never Replay Expired OTPs

DLQ re-drive must never extend OTP lifetimes. If a challenge has expired, cancel the message and let the user initiate a fresh challenge per policy.

### 9.5. Reconciliation for `delivery_unknown`

Use provider message references, callback events, or status lookups to resolve outcomes. If unresolvable, keep `unknown` and avoid blind retries; decide next steps based on challenge validity, duplicate risk, and UX policy.

## 10. SMS Gateway, Aggregator, and Carrier Dependencies

SMS commonly traverses multiple organizations and intermediary networks: application, SMS gateway, one or more aggregators, SMSC/carriers, and receiving handsets. A healthy API endpoint does not mean every route is healthy.

### 10.1. Dependency Chain

~~~mermaid
flowchart LR
    A["MFA service"] --> B["Notification queue"]
    B --> C["SMS gateway"]
    C --> D["Aggregator / route partner"]
    D --> E["Originating carrier / SMSC"]
    E --> F["Interconnect / roaming"]
    F --> G["Destination carrier / SMSC"]
    G --> H["Handset / SIM"]
    H -. "Delivery receipt path" .-> G
    G -.-> E
    E -.-> D
    D -.-> C
    C -.-> A
~~~

### 10.2. Dependencies to Inventory

- Provider accounts/API endpoints.
- Aggregators and route partners.
- Originating/destination carriers.
- Countries/regions.
- Sender IDs / short codes / long codes.
- Template/content registrations where applicable.
- Throughput/quotas.
- Delivery receipt callback endpoints.
- Status lookup APIs.
- Support/escalation contacts and contracts.

### 10.3. Do Not Monitor Only the Overall Provider

A provider serves many countries and carriers. One route may degrade while others remain healthy. Dashboards need dimensions granular enough to pinpoint routes without exploding cardinality.

### 10.4. Country and Carrier Mapping

Number portability, roaming, and routing changes invalidate prefix-only assumptions. Use routing data from providers/telecom partners per contract; never infer carriers solely from prefixes if that data is no longer authoritative.

### 10.5. Dependency Ownership

Every provider/route needs an internal owner, escalation contacts, quotas, contracts/SLAs, maintenance notice paths, fallback routes, and a review cadence.

## 11. Carrier Latency and Delivery Receipt Semantics

Delivery receipts (DLRs) are useful data with limitations. Semantics differ across carriers, aggregators, countries, and routes.

### 11.1. Distinguishing Milestones

- Provider API accepted.
- Message submitted to carrier/SMSC.
- Carrier reports delivered.
- Device/network delivery status received by provider.
- Callback delivered to application.
- User enters OTP.
- OTP verified.

Never treat these states as interchangeable.

### 11.2. DLRs Can Be Delayed or Missing

Some routes lack complete DLRs or deliver callbacks late. Therefore:

- Measure callback lag separately.
- Keep delivery state `unknown` when evidence is lacking.
- Track DLR coverage by route.
- Never infer "no callback" means "undelivered."
- Never infer `delivered` means the user saw or read the message.

### 11.3. Callback Authentication

Provider webhooks/callbacks must be authenticated via supported mechanisms (signatures, mTLS, rotating secrets, or equivalent). Validate timestamps/replay windows, provider message references, and event schemas. Forged callbacks can falsify delivery status and mask incidents.

### 11.4. Out-of-Order Callbacks

A `sent` callback arriving after a `delivered` callback must not roll state backward. Persist immutable event histories and enforce transition rules aligned with provider semantics.

### 11.5. Status Lookup and Reconciliation

When delivery state is `unknown`:

- Query provider status by message reference if available.
- Check callback ingestion lag.
- Reconcile send requests/audit events.
- Leave outcome `unknown` when evidence is insufficient.
- Never resend an expired OTP merely to force a `delivered` status.

## 12. Provider Routing and Failover

Failover improves delivery when a route/provider fails, yet can also cause duplicate SMS, sender identity mismatches, higher costs, or routing-policy violations.

### 12.1. Conditions for Considering Failover

- Provider/route health crosses thresholds.
- Cohort impact is large enough or a critical route is disrupted.
- Fallback is pre-tested and approved.
- Destination/country/sender ID is supported.
- Fallback quota/capacity is sufficient.
- Duplicate/ambiguous submissions are handled.
- Security/rate limits remain enforced.

### 12.2. Do Not Fail Over on a Single Timeout

A single timeout may be transient or occur after the provider accepted the request while the response was lost. Check idempotency/status before routing elsewhere.

### 12.3. Route Selection

Route policies may evaluate:

- Country/destination network.
- Provider health and delivery latency.
- Sender ID support/registration.
- Cost and quotas.
- Regulatory/compliance restrictions.
- Data residency/security constraints.
- Failover capacity.

### 12.4. Controlled Failover

Execute by cohort or percentage:

1. Verify provider/route failure.
2. Select eligible destination cohorts for fallback.
3. Verify sender identity and templates.
4. Enable fallback at a small canary percentage.
5. Observe acceptance, DLR coverage, delivery latency, duplicates, and authentication completion.
6. Expand at checkpoints.
7. Roll back routing when primary stabilizes per policy.

### 12.5. Avoiding Split-Brain Routing

Two providers sending the same challenge can flood the user with codes. Track a single logical delivery intent, idempotency key, and route ownership state. During failover, track which provider accepted the request; if ambiguous, reconcile before issuing a duplicate send.

### 12.6. Failback

Do not automatically switch back to primary on a single green health check. Require sustained health, quota/route validation, controlled traffic shifting, and owner approval if policy mandates.

## 13. Telecom-Specific Failure Modes

### 13.1. Carrier Outage or Congestion

Signals:

- Provider acceptance looks normal, while carrier DLRs lag.
- Delivery latency rises by country/carrier.
- Route-specific failure codes increase.
- Authentication completion drops for that cohort.

### 13.2. Roaming

Roaming users receive SMS via interconnects rather than their home network. A route that works well domestically can lag badly while roaming.

### 13.3. Number Portability

Phone numbers can port between carriers while keeping the same digits, breaking prefix-based routing assumptions. Monitor portability-related rejections/latency if the provider supplies data.

### 13.4. Sender ID Filtering / Registration

Sender IDs can be blocked, rewritten, or require registration per country/carrier. A template valid on one route may fail on another.

### 13.5. Content / Template Filtering

URLs, keywords, brand identities, or mismatched templates affect carrier filtering and delivery. Use pre-approved templates, control edits, and omit unnecessary sensitive details from SMS bodies.

### 13.6. Quotas and Throttling

Providers enforce throughput limits per account, sender, destination, or route. Watch rate-limit headers/status codes and avoid aggressive retries once throttled.

### 13.7. Callback Endpoint Failure

SMS messages may actually arrive while the callback endpoint fails, a certificate expires, or webhook queues back up. Distinguish delivery outages from status-observability outages.

## 14. Separating SMS Dependencies from Other MFA Factors

Not all MFA depends on carriers. Proper classification keeps responders from mistaking an SMS outage for a total MFA outage.

| Factor / Channel | Primary Dependencies | Clocks / Health to Monitor |
|---|---|---|
| SMS OTP | Gateway, aggregator, carrier, handset | Queue age, delivery latency, DLR, user completion. |
| Voice OTP | Voice provider, PSTN/mobile network | Call setup, answer rate, audio completion. |
| Push notification | Push service, device token, app delivery | Provider acceptance, push receipt/app ack, user approval. |
| TOTP | Authenticator app and server verifier | Time step/skew, verification success, replay/attempt controls. |
| Hardware security key | Client/browser/OS, authenticator, relying party | Ceremony completion, attestation/policy errors, verification. |
| Passkey | Client platform, authenticator, relying party | WebAuthn ceremony, challenge validation, origin/RP ID checks. |

### 14.1. Factor Independence

A fallback should not share the same failure domain as the broken factor. If an SMS provider fails, failing over to another SMS aggregator might still traverse the same carrier route. Push may also share the same device/network. Assess independence via threat models and dependency graphs.

### 14.2. Fallbacks Must Not Weaken MFA

Never auto-downgrade from MFA to password-only because SMS is slow. Alternative factors must be enrolled/authorized and comply with risk policy. Recovery flows need separate identity verification, auditing, and anti-abuse controls.

### 14.3. Availability and Assurance

Higher availability must not come at the cost of accepting weaker factors without a risk decision. Track factor-specific success and assurance/policy compliance separately.

## 15. Protecting OTPs in Queues and Notification Pipelines

Queues and provider adapters expand the authentication-data handling surface. Every intermediary component sits inside the security boundary.

### 15.1. Never Log Plaintext OTPs

- Never write OTPs into application logs, traces, metric labels, or incident chats.
- Never place OTPs into DLQ payloads readable by broad operator groups.
- Never store OTPs in analytics/event streams.
- Mask or tokenize recipient identifiers.
- Restrict access to message payloads and limit retention.

### 15.2. Protecting OTPs If Temporarily Stored

Minimize where OTPs are stored. If the verifier must retain material for comparison, use protections appropriate for low entropy and the threat model; short OTPs can be offline brute-forced if merely hashed without adequate anti-guessing design. Limit access, lifetime, and exposure. Never assume a plain hash of an OTP is sufficient protection.

### 15.3. Never Dispatch Revoked Challenges

Consumers must re-check challenge state at dispatch time. An earlier job may now be stale because the user resent, signed out, changed factors, or had their session revoked.

### 15.4. Challenge Binding

Challenges must be bound to:

- User/account reference.
- Authentication session/transaction.
- Factor/channel.
- Issuance/expiry.
- Attempt budget.
- Intended purpose (login, step-up, recovery).

Never let an OTP issued for one session or purpose verify another session or purpose.

### 15.5. Atomic Consumption and Replay Prevention

When a valid OTP is submitted:

- Compare along the server-side verification path.
- Verify the challenge is not expired/revoked/consumed.
- Verify the attempt budget.
- Consume atomically.
- Emit an audit event containing no OTP.
- Block replay and concurrent duplicate verifications per policy.

## 16. Rate Limiting and Abuse Protection

SMS OTP incurs per-message costs and can be abused for bulk messaging, harassment, cost inflation, or account enumeration.

### 16.1. Rate-Limit Dimensions

- Per account/user.
- Per phone number/recipient.
- Per IP/network/device risk signal.
- Per session/challenge.
- Per country/prefix group (carefully, watching false positives).
- Per provider/sender/route.
- Global budget over time.

Never rely on one dimension alone, as attackers distribute traffic across IPs or target many numbers.

### 16.2. SMS Pumping and Toll Fraud

Watch for anomalies such as:

- Sudden spikes in requests by country or prefix.
- Many destination numbers weakly tied to your user base.
- Rising delivery costs without rising authentication completions.
- Repeated resends on a single account/session.
- Traffic concentrated on high-cost routes.
- Provider billing/traffic anomalies.

### 16.3. Enumeration Resistance

User-facing messages should avoid revealing whether a phone number is registered if your threat model requires anti-enumeration. Response timing and error phrasing should also avoid obvious side channels.

### 16.4. SIM Swap and Number Reassignment

SMS OTP relies on who receives messages at a phone number at that moment. SIM swaps, port-out fraud, or recycled numbers transfer message receipt to someone else. For high-risk actions, consider stepping up with stronger factors, device binding, risk signals, or appropriate out-of-band recovery policies.

### 16.5. Never Use Delivery Success as the Sole Fraud Signal

A delivered SMS does not prove the recipient is the legitimate account owner. Combine account/device/session risk, behavioral signals, and policy.

## 17. Privacy, Retention, and Access Control

Phone numbers and authentication metadata may be personal or sensitive data under policy and applicable law.

### 17.1. Data Minimization

- Keep only recipient identifiers needed for delivery/incidents.
- Display masked phone numbers in dashboards.
- Use stable pseudonymous references for analytics.
- Never place phone numbers or OTPs in metric labels.
- Never paste payloads into support tickets or broad chat channels.

### 17.2. Retention

Define separate retention schedules for:

- Challenge state.
- Notification payloads.
- Provider request/response metadata.
- Delivery receipts.
- Audit/security events.
- Aggregated operational metrics.

Retention must balance investigations, fraud detection, legal obligations, and data minimization.

### 17.3. Role-Based Access

Queue operators do not by default need to view OTPs or full phone numbers. Provider support does not need full user profiles. Apply least privilege and audit all privileged access.

### 17.4. Incident Evidence

During incidents, use message IDs, routes, countries, timestamps, provider statuses, and masked recipient references. If raw personal data is needed for investigation, access it only via authorized procedures with auditing.

## 18. Observability: Metrics, Logs, Traces, and Events

Observability should answer three questions: **where is the message, why is it slow/failing, and did user authentication complete?**

### 18.1. Metrics

Track at minimum:

- Challenge creation rate.
- Notification enqueue/dequeue rate.
- Queue depth and oldest age.
- Consumer processing duration/lag.
- Provider API latency/errors/timeouts/throttles.
- Carrier delivery latency and DLR coverage.
- Expired-before-dispatch count.
- Delivery unknown count/age.
- OTP verification successes/failures/expiries.
- Resend rates and challenge attempts.
- MFA completion rate by factor/channel.
- Cost per successful authentication or cost anomalies.

### 18.2. Logs

Log events with correlation IDs and state transitions. Avoid logging OTPs, secrets, full phone numbers, full SMS bodies, and raw authentication tokens.

### 18.3. Distributed Traces

Trace requests from authentication service through notification service, broker, provider adapter, and callback processor. Never place OTPs/PII in span attributes. Use opaque IDs and sanitized dimensions.

### 18.4. Event History

Retain immutable transition events or audit history:

- Challenge created/revoked/expired/consumed.
- Notification enqueued/dispatched.
- Provider accepted/rejected.
- DLR received/processed.
- Retry/failover/aborted.
- Verification succeeded/failed.

### 18.5. Correlation

Link via opaque challenge/message/trace IDs. One challenge can spawn multiple delivery attempts; distinguish logical challenges, logical notifications, and provider attempts.

## 19. Metrics and SLI/SLO Definitions

Name metrics after events and outcomes. Avoid a single "SMS success" metric covering the whole flow.

| Metric | Definition | Used For |
|---|---|---|
| Queue wait latency | Enqueue -> consumer start | Measuring internal delay. |
| Provider API latency | Request sent -> response received | Measuring gateway/provider APIs. |
| Carrier delivery latency | Carrier submit -> DLR event time | Measuring routes per DLR semantics. |
| Callback ingestion lag | DLR event time -> callback processed | Measuring receipt pipeline health. |
| Delivery acceptance rate | Provider accepted / valid send attempts | Measuring acceptance, not delivery. |
| DLR delivery rate | Delivered receipts / eligible receipts | Measuring comparable DLR routes. |
| Delivery unknown rate | Unknown outcomes / send attempts | Measuring observability/ambiguity. |
| OTP expiry-before-dispatch | Expired before provider submit / challenges | Detecting queue lag eating TTL. |
| MFA completion rate | Verified sessions / eligible MFA attempts | Measuring end-to-end outcome. |
| Resend rate | Resend requests / eligible sessions | Spotting delivery/UX issues or abuse. |
| Verification failure rate | Failed code checks / verification attempts | Monitoring errors and abuse. |
| Queue saturation | Queue age/depth relative to capacity budget | Alerting on backlogs. |

### 19.1. Clear Denominators

Compute DLR delivery rate only across populations with comparable DLR semantics. If a carrier does not provide complete receipts, never count missing receipts as failed deliveries or compare routes blindly.

### 19.2. Segmentation

Segment by country, route/provider, authoritative carrier if available, channel, priority, app version, and factor. Bound label cardinality; never use user IDs or phone numbers as labels.

### 19.3. User-Outcome SLOs

Define SLOs for:

- Share of MFA challenges completed within a time budget.
- Share of notifications accepted by providers within budget.
- Queue wait p95/p99.
- Expired-before-dispatch below threshold.

Provider acceptance SLOs do not replace MFA completion SLOs. SLOs should reflect user experience and risk policy.

### 19.4. Error Budgets

Monitor burn rates for MFA completion and delivery latency by cohort. When burn is high, slow rollouts/risky traffic, enable approved fallbacks, or adjust support routing per policy.

## 20. Alerting: From Symptoms to Actionable Signals

Alerts should point directly to what to investigate and do next. Avoid alerts based solely on queue depth without context.

### 20.1. Queue Alerts

- Oldest message age approaches remaining OTP validity budget.
- Queue wait p95/p99 climbs steadily.
- Enqueue rate exceeds processing rate.
- Consumer count drops or heartbeats fail.
- Expired-before-dispatch rises.
- DLQ depth/age crosses threshold.

### 20.2. Provider / Carrier Alerts

- Provider API timeouts/5xx/throttling rise.
- Carrier delivery latency spikes by route/country.
- DLR coverage drops unexpectedly.
- `delivery_unknown` rises.
- Sender/route rejections rise.
- Provider quota/cost anomalies appear.

### 20.3. Authentication Outcome Alerts

- MFA completion drops by factor/channel.
- OTP expiry rate rises.
- Resend rate rises without rising completions.
- Verification failures / brute-force signals spike.
- Login/step-up failures rise in a cohort.

### 20.4. Alert Correlation

For example: rising queue age + rising provider throttling + falling MFA completion may be one linked incident. Correlate to cut alert noise without hiding route-specific failures.

### 20.5. No Data Is Not Healthy

If DLR or callback metrics vanish, surface a telemetry gap and alert on pipeline health. Never treat missing series as delivery success.

## 21. Operational Dashboards

An effective dashboard drills down from end-to-end outcomes to each dependency.

### 21.1. Executive / Service View

- MFA completion rate.
- Delivery latency p50/p95/p99.
- Queue oldest age.
- Expired-before-dispatch.
- Affected countries/routes.
- Provider status and fallback state.
- Authentication failures and customer impact.

### 21.2. Queue View

- Depth/oldest age by queue and priority.
- Enqueue/dequeue rates.
- Consumer health/lag.
- In-flight/retries/DLQ.
- Expired/stale jobs.

### 21.3. Telecom View

- Provider acceptance/latency.
- Route/carrier DLR rate and latency.
- DLR coverage.
- Callback ingestion lag.
- Country/sender ID rejections.
- Quotas/throttling and cost.

### 21.4. Security View

- Resend bursts.
- Per-recipient/account throttling.
- OTP verification attempts/failures.
- SMS pumping signals.
- Unusual destination countries.
- Privileged access and config changes.

### 21.5. Annotate Changes

Mark provider/route updates, sender ID changes, template updates, quota changes, retry-policy changes, deployments, and incidents. Otherwise correlations will be misread.

## 22. Illustrative PromQL for Queue and Delivery Clocks

Metric names below are examples. Instrument histograms, counters, and gauges with consistent semantics and bounded label cardinality.

### 22.1. Queue Wait p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, channel, priority) (
    rate(mfa_notification_queue_wait_seconds_bucket[5m])
  )
)
~~~

Measures time from enqueue to consumer start. If queue wait rises, check producer rates, consumer capacity, partitioning, and downstream throttling.

### 22.2. Oldest Message Age

~~~promql
max by (queue, region, priority) (
  mfa_notification_oldest_message_age_seconds
)
~~~

Compare oldest age against the remaining challenge validity budget rather than one fixed threshold for every channel.

### 22.3. Provider API Error Ratio

~~~promql
sum by (provider, route) (
  rate(mfa_provider_requests_total{result="error"}[5m])
)
/
clamp_min(
  sum by (provider, route) (
    rate(mfa_provider_requests_total[5m])
  ),
  1
)
~~~

Distinguish timeouts, 4xx/permanent rejections, 5xx, and throttling using normalized reason labels. Never put recipient identifiers in labels.

### 22.4. Expired Before Dispatch

~~~promql
sum by (channel, region) (
  increase(mfa_challenges_expired_before_dispatch_total[15m])
)
~~~

This directly signals queue/dispatch delays are rendering challenges unusable.

### 22.5. MFA Completion Rate

~~~promql
sum by (factor, region) (
  increase(mfa_authentication_attempts_total{result="verified"}[15m])
)
/
clamp_min(
  sum by (factor, region) (
    increase(mfa_authentication_attempts_total[15m])
  ),
  1
)
~~~

The denominator must reflect eligible authentication attempts. If retries/resends emit multiple events for one session, deduplicate per logical attempt at instrumentation.

### 22.6. Callback Ingestion Lag p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, provider, route) (
    rate(mfa_delivery_callback_ingestion_lag_seconds_bucket[10m])
  )
)
~~~

Measures event timestamp to callback processing. Meaningful only when provider event times are trustworthy and clock skew is controlled.

### 22.7. Alerting on Retry Amplification

~~~promql
sum by (provider, route) (
  rate(mfa_notification_attempts_total{attempt_type="retry"}[5m])
)
/
clamp_min(
  sum by (provider, route) (
    rate(mfa_notification_attempts_total{attempt_type="initial"}[5m])
  ),
  1
)
~~~

Inspect rising retry ratios alongside provider health, queue age, and user completion. Never auto-scale consumers when dependencies are already throttling.

## 23. Sample SQL for Notification Lifecycle Analysis

Illustrative schema with `notification_jobs` and `notification_events`. Production schemas need status/quality flags, access controls, and proper retention.

### 23.1. Queue Wait and Dispatch Age

~~~sql
SELECT
    job_id,
    channel,
    region,
    EXTRACT(EPOCH FROM (consumer_started_at - enqueued_at))
        AS queue_wait_seconds,
    EXTRACT(EPOCH FROM (provider_submitted_at - consumer_started_at))
        AS dispatch_seconds
FROM notification_jobs
WHERE enqueued_at >= :window_start
  AND enqueued_at < :window_end
  AND consumer_started_at IS NOT NULL;
~~~

### 23.2. Expired Before Provider Submission

~~~sql
SELECT
    channel,
    region,
    COUNT(*) AS expired_count
FROM notification_jobs
WHERE expires_at <= COALESCE(provider_submitted_at, CURRENT_TIMESTAMP)
  AND provider_submitted_at IS NULL
  AND enqueued_at >= :window_start
  AND enqueued_at < :window_end
GROUP BY channel, region;
~~~

Production queries should distinguish expired challenges from cancelled/revoked jobs and use event history to avoid misreading late timestamps.

### 23.3. Delivery Status by Route

~~~sql
SELECT
    provider,
    route,
    status,
    COUNT(*) AS message_count
FROM notification_jobs
WHERE provider_submitted_at >= :window_start
  AND provider_submitted_at < :window_end
GROUP BY provider, route, status
ORDER BY provider, route, status;
~~~

Compute delivery rates only on routes with sufficient DLR semantics and coverage; report `unknown` separately.

### 23.4. Callback Ingestion Lag

~~~sql
SELECT
    provider,
    route,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (processed_at - event_at))
    ) AS p95_callback_lag_seconds
FROM notification_events
WHERE event_type = 'delivery_receipt'
  AND event_at >= :window_start
  AND event_at < :window_end
  AND processed_at >= event_at
GROUP BY provider, route;
~~~

### 23.5. MFA Completion by Factor

~~~sql
SELECT
    factor,
    region,
    COUNT(*) FILTER (WHERE result = 'verified') AS verified_count,
    COUNT(*) AS eligible_attempts,
    COUNT(*) FILTER (WHERE result = 'verified')::numeric
        / NULLIF(COUNT(*), 0) AS completion_rate
FROM mfa_authentication_attempts
WHERE started_at >= :window_start
  AND started_at < :window_end
  AND eligible = TRUE
GROUP BY factor, region;
~~~

Never include raw phone numbers, OTPs, or user identifiers in aggregated outputs.

## 24. Incident Response When Delivery Degrades

When MFA notifications slow down or fail, incident response must protect both sign-in availability and authentication assurance.

### 24.1. Initial Triage

- Identify affected factors/channels.
- Check MFA completion and login/step-up impact.
- Identify affected countries/regions/routes/providers.
- Compare queue age, provider latency, and DLR/callback lag.
- Check OTP expiry-before-dispatch.
- Check resend/verification failures and abuse signals.
- Verify provider/telecom status pages if available.

### 24.2. Severity Based on User and Security Impact

Do not assign severity solely by failed SMS counts. Assess:

- How many users/sessions cannot authenticate?
- Are critical services or admin accesses locked out?
- Are safe, already-enrolled alternative factors available?
- Are there indicators of abuse, SIM swap, SMS pumping, or credential attacks?
- Are transaction step-ups/security controls affected?
- Is an entire route or country impacted?

### 24.3. Roles

| Role | Responsibility |
|---|---|
| Incident Commander | Severity, priorities, coordination, status. |
| Authentication lead | Challenge/verification state, expiry, factor behavior. |
| Messaging lead | Queues, workers, retries, DLQ, and dispatch. |
| Telecom / provider liaison | Route/carrier/provider status, escalation. |
| Security / fraud lead | Abuse signals, account risk, rate limits, fallback assurance. |
| Support / comms lead | User guidance, status updates, and escalation. |
| Scribe | Timeline, decisions, owners, and evidence. |

One person may cover multiple roles in minor incidents; major incidents need explicit assignments.

### 24.4. Parallel Workstreams

- **Queue:** backlog, age, consumer lag, expired jobs.
- **Provider:** API health, quotas, routing, DLRs.
- **Telecom:** country/carrier/roaming/route status.
- **Authentication:** challenge creation, TTL, verification, session binding.
- **Security:** abuse/fraud, enumeration, unusual destinations.
- **User impact:** login/step-up completion and support reports.

## 25. Mitigation When Queues or Telecom Dependencies Fail

Mitigation must preserve MFA security properties.

### 25.1. Queue Backlog

- Identify affected queues, priorities, and regions.
- Compare enqueue vs. processing rates.
- Scale consumers only when providers/quotas have headroom.
- Lower concurrency/retries if dependencies are throttling.
- Drop stale/expired messages per policy.
- Prioritize interactive authentication traffic.
- Monitor the DLQ and `unknown` outcomes.

### 25.2. Provider API Degradation

- Use circuit breakers and bounded retries.
- Check request status/idempotency before retrying.
- Fail over routes per allowlist and policy.
- Canary fallback on a small cohort.
- Monitor duplicate deliveries and sender identity.

### 25.3. Carrier-Specific Outage

- Segment by country/route/carrier.
- Consult provider status and escalate.
- Switch to another route if pre-tested and permitted.
- Notify affected cohorts.
- Offer enrolled alternative factors where appropriate.

### 25.4. Callback Pipeline Failure

- Distinguish SMS delivery from DLR ingestion.
- Restore callback endpoints/consumers.
- Reconcile statuses via provider APIs when needed.
- Never bulk-resend merely due to missing callbacks.

### 25.5. OTP Expiry Caused by Queue Delay

- Block dispatching stale challenges.
- Temporarily throttle enqueue/issuance rates per policy if necessary.
- Prioritize messages with adequate remaining validity budget.
- Allow users to initiate fresh challenges within rate limits.
- Revoke old challenges per defined semantics.
- Never extend global expiry to mask a backlog.

### 25.6. Active Abuse

- Trigger fraud/security response.
- Restrict recipients/countries/routes per risk decision.
- Protect account recovery and admin flows.
- Coordinate with the provider on traffic anomalies.
- Never disable rate limits to improve delivery.

## 26. Degraded Mode and Alternative Factors

When SMS delivery is disrupted, users may need an alternative path. Alternatives must be pre-designed and must not weaken authentication policy.

### 26.1. Options

- User selects registered TOTP.
- Enrolled push approval on a trusted device.
- Hardware security key/passkey per policy.
- Securely issued recovery codes.
- Assisted account recovery with appropriate identity proofing.

### 26.2. Never Enable Silent Fallbacks

Never silently drop MFA, allow password-only login, or lower assurance across all users just because an SMS provider failed. Any emergency exception requires explicit risk authority, scope, expiry, audit, and monitoring.

### 26.3. Fallback Independence

Check whether the alternative shares dependencies. Push notifications still depend on push services, app connectivity, and devices. TOTP reduces telecom dependency but still requires prior enrollment and a healthy server verifier.

### 26.4. User Guidance

Instruct users:

- Choose an alternative enrolled factor if available.
- Never share OTPs with support or staff.
- Avoid tapping resend repeatedly while the app indicates processing.
- Use official recovery processes if access is completely lost.

## 27. Runbook for Rising Queue Age

~~~text
1. CONFIRM USER IMPACT
   Check MFA completion, login/step-up errors and affected cohorts.

2. LOCATE THE DELAY
   Compare enqueue, dequeue, provider submit, DLR and callback clocks.

3. CHECK QUEUE HEALTH
   Inspect depth, oldest age, consumer lag, in-flight, retries and DLQ.

4. CHECK CHALLENGE FRESHNESS
   Identify expired/revoked/stale jobs before dispatch.

5. CHECK DOWNSTREAM CAPACITY
   Inspect provider quota, throttling and route/carrier health.

6. PROTECT SECURITY CONTROLS
   Preserve rate limits, attempt budgets, session binding and OTP expiry.

7. APPLY BOUNDED MITIGATION
   Adjust consumers/priority/route only within approved limits.

8. RECONCILE AMBIGUOUS SENDS
   Query provider status; avoid blind duplicate sends.

9. VERIFY END-TO-END
   Check delivery, verification and MFA completion by cohort.

10. COMMUNICATE AND HAND OFF
    State affected channels/routes, fallback and next update.
~~~

### 27.1. Pre-Action Checks

- Right queue, region, and priority?
- Current backlog/age recorded?
- Does provider quota have headroom?
- Are challenges still active/valid?
- Is there duplicate-send risk?
- Are rate limits and OTP attempt limits still enabled?
- Are stop/rollback conditions defined?
- Who holds authority and approval?

### 27.2. Stop Conditions

- Provider throttling spikes sharply.
- Duplicate SMS exceeds threshold.
- Queue age keeps rising despite scaling.
- OTP expiry-before-dispatch increases.
- MFA completion continues falling.
- Abuse/fraud signals climb.
- Fallback route violates sender/compliance policy.

### 27.3. Verification

Do not check only that queue depth dropped. Verify:

- Queue wait p95/p99.
- Delivery status/latency by route.
- OTP expiry.
- Verification success.
- MFA completion.
- Duplicate/resend rates.
- Security/fraud indicators.

## 28. Communication During an MFA Delivery Incident

### 28.1. Internal Update

~~~text
MFA DELIVERY INCIDENT — [UTC timestamp]

Status:
[Investigating / Mitigating / Monitoring]

Affected:
[SMS OTP / country / route / user cohort]

User impact:
[Login/step-up completion, delivery delay, expiry]

Confirmed:
- [Queue/provider/carrier facts + source]

Unknown:
- [Carrier delivery status / affected subscribers / ETA]

Actions:
- [Owner + bounded action]

Security posture:
[MFA controls preserved / approved alternative factor]

Next update:
[Time + timezone]
~~~

### 28.2. User-Facing Guidance

Notices should clearly state:

- Which MFA channel is affected.
- Which enrolled alternative factors users can try.
- Whether to wait or request a new code per guidance.
- That support will never ask users for OTPs.
- When the next update will arrive.

Never promise SMS arrival within a fixed time without evidence.

### 28.3. Provider Escalation

Send the provider:

- Shareable message references.
- UTC time window.
- Destination country/route.
- Provider response codes.
- Delivery/receipt latency.
- Quota/throttle signals.
- Masked sample correlation IDs.

Never send OTPs, passwords, or full customer data through unapproved support channels.

## 29. Post-Incident Review and Improvements

Once delivery recovers, pinpoint where the failure occurred and whether security controls were affected.

### 29.1. Timeline to Preserve

- Challenge created.
- Enqueued/dequeued.
- Provider request/response.
- Carrier submission/receipt.
- Callback received/processed.
- OTP expiry/verification.
- User impact start/end.
- Retry/failover/config changes.
- Incident declaration/mitigation/recovery.

### 29.2. Review Questions

- Did queue age alert before OTPs expired?
- Was `provider_accepted` mistaken for `delivered`?
- Was DLR coverage segmented by route?
- Did retries create duplicates or amplify provider load?
- Were stale challenges sent after resends/revocations?
- Did the callback pipeline have adequate health signals?
- Did fallbacks preserve assurance levels?
- Were there signs of SMS pumping/toll fraud?
- Was support guidance safe for pending/unknown states?

### 29.3. Corrective Actions

Actions may include:

- Adding queue-age / TTL-budget alerts.
- Isolating queues/priorities.
- Improving idempotency and status reconciliation.
- Adding route/country dashboards.
- Testing failover and failback.
- Strengthening callback authentication/monitoring.
- Improving fraud/rate-limit controls.
- Increasing alternative factor enrollment.
- Updating support/incident runbooks.

### 29.4. Do Not Blame Carriers Solely Because DLRs Are Slow

Inspect event times, callback ingestion, provider routes, and handset semantics. If evidence is insufficient, record the dependency as suspected and document the observability gap.

## 30. Case Study: Delayed OTPs from Queue Backlog and Carrier Congestion

### 30.1. Scenario

During a traffic spike, MFA SMS requests jump several times above normal. Consumer capacity does not scale fast enough while one provider route begins throttling. Queue oldest age climbs from a few seconds to nearly the OTP lifetime. A group of users in country X fail to receive codes in time; users tap resend repeatedly, compounding backlog and cost.

**Hypothetical signals:**

| Signal | Baseline | During Incident |
|---|---:|---:|
| Queue oldest age | 2 seconds | 68 seconds |
| Queue wait p95 | 1 second | 42 seconds |
| Provider API p95 | 450 ms | 2.8 seconds |
| Provider throttling | 0.2% | 14% |
| DLR p95 | 8 seconds | 55 seconds |
| OTP expiry before dispatch | 0.1% | 9% |
| MFA completion | 98.5% | 83% |
| Resend rate | 3% | 19% |

Figures are purely illustrative for analysis practice; real thresholds depend on SLOs, challenge lifetimes, and provider contracts.

### 30.2. Triage

The team confirms:

- Impact centers on SMS OTP; TOTP/passkeys are unaffected.
- Queue age is climbing in the SMS priority queue.
- Provider API latency and throttling are elevated.
- Country X exhibits much higher DLR latency than other countries.
- Callback ingestion lag remains steady, ruling out the callback processor as the primary delay.

### 30.3. Decisions

- IC assigned and severity rated by login/step-up impact.
- Messaging lead cuts retry concurrency and isolates traffic by priority.
- Provider liaison verifies route congestion and quotas.
- Fallback route checked for sender ID/country support prior to canarying.
- Authentication lead ensures stale challenges are not dispatched.
- Security lead watches resend bursts and destination anomalies.

### 30.4. Mitigation

1. Stop the retry storm using bounded backoff/jitter.
2. Scale consumers under control where provider capacity allows.
3. Drop/cancel expired or revoked jobs per policy.
4. Canary a small cohort onto the approved fallback route.
5. Guide users to use enrolled alternative factors.
6. Reconcile `delivery_unknown` messages instead of blindly resending.

### 30.5. Recovery Verification

The team looks beyond queue depth and verifies:

- Queue wait p95/p99 returns within budget.
- OTP expiry-before-dispatch drops.
- Provider throttling and DLR latency improve per route.
- MFA completion recovers by cohort.
- Resend rate falls.
- No abnormal surge in duplicate SMS or fraud signals.

### 30.6. Lessons

- Queue capacity must be sized for bursts and downstream quotas.
- Provider acceptance is not delivery confirmation.
- Queue age must be compared against the OTP validity budget.
- Resends can amplify incidents.
- Failover must be validated by country and sender identity.
- Security controls must hold steady in degraded mode.

## 31. Capacity Planning and Load Testing

Queue and provider limits must be understood before an incident, not after backlogs form.

### 31.1. Capacity Model

Estimate:

- Peak challenge creation rate.
- Burst duration and concurrency.
- Average/percentile message processing time.
- Provider/route throughput quotas.
- Carrier-specific throughput.
- Retry amplification.
- Callback volume.
- DLQ/reconciliation load.
- Failover headroom.

### 31.2. Queue Drain Estimate

With a backlog of B messages, sustainable processing rate μ messages/second, and enqueue rate λ:

\[
\text{Net drain rate} = \mu - \lambda
\]

The backlog shrinks only when μ exceeds λ. Approximate drain time:

\[
\text{Drain time} \approx \frac{B}{\mu - \lambda}
\]

This is a simplified model; account for retries, priorities, partition skew, provider quotas, and variable processing times.

### 31.3. Load Tests Must Measure End-to-End

- Queue wait.
- Provider acceptance/latency.
- DLR coverage/latency.
- OTP expiry.
- MFA completion.
- Retries/duplicates.
- Rate-limit behavior.
- Cost/quotas.

Do not benchmark only broker throughput if the real bottleneck sits at the carrier/provider.

### 31.4. Controlled Failure Injection

Simulate:

- Provider 429/5xx/timeouts.
- Delayed/missing callbacks.
- Carrier route latency.
- Consumer crashes/rebalances.
- Queue bursts.
- Duplicate/out-of-order callbacks.
- Clock skew.
- DLQ growth.

Test in sandbox/staging or approved game days; never send synthetic traffic to real unauthorized phone numbers.

## 32. Change Management for Routes, Templates, and Retry Policies

A minor change can disrupt delivery in a specific country or carrier.

### 32.1. Change Record

Document:

- Provider/route/country scope.
- Sender ID/template.
- Retry/backoff/quota settings.
- Expected delivery behavior.
- Fallback/rollback.
- Monitoring signals.
- Owner/approver.
- Start/end window.

### 32.2. Pre-Deployment Checks

- Provider/carrier support verified?
- Template/content registration accurate?
- Rates/quotas appropriate?
- Callback signatures/endpoints working?
- Challenge TTL and queue freshness logic tested?
- Idempotency/failover behavior tested?
- Security/fraud controls intact?

### 32.3. Canary and Rollout

Roll out to a small country/route/cohort, checking:

- Acceptance and delivery latency.
- DLR coverage.
- OTP expiry.
- MFA completion.
- Resends/duplicates.
- Cost/throttling.

### 32.4. Rollback

Rollback must know which route owns each delivery intent to avoid resending the same challenge across primary and fallback. Check active attempts before switching routes.

## 33. Anti-Patterns in MFA Notification Operations

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Provider accepted = delivered | Misjudges user outcome. | Separate provider acceptance, DLR, and verification. |
| Tracking only queue depth | Misses old messages nearing expiry. | Queue age p95/p99 and oldest age. |
| Infinite retries | Retry storms, duplicates, inflated cost. | Backoff, jitter, max attempts, and retry budgets. |
| Resending same OTP when stale | User receives an expired code. | Freshness checks, revoke/supersede policy. |
| Immediate failover on timeout | Duplicate sends across providers. | Status reconciliation and idempotency. |
| Replaying DLQ without checking expiry | Dispatches expired challenges. | Validate state/TTL before re-drive. |
| Scaling consumers while provider throttles | Overloads downstream further. | Check quotas and route capacity. |
| One queue for all traffic | Bulk/tenant bursts starve MFA. | Priority/isolation/fairness. |
| Not measuring DLR coverage | Invalid route comparisons. | Report coverage and `unknown` separately. |
| Full phone number in metric labels | High cardinality and PII leak. | Mask/pseudonymize; aggregate labels. |
| Logging plaintext OTPs | Credential leakage. | Never log OTPs; least-privilege access/retention. |
| Falling back to password-only | Uncontrolled assurance drop. | Enrolled alternative factor or authorized exception. |
| Not monitoring SMS pumping | Cost/fraud spikes. | Multi-dimensional rate limits and anomaly detection. |
| Ignoring callback delay | Misdiagnoses carrier outage. | Event time, received time, processed time. |
| Closing incident when queue depth drops | MFA completion may remain broken. | Verify end-to-end outcome by cohort. |

## 34. Daily Operations Checklist

### Queues and Clocks

- [ ] Are queue oldest age and p95/p99 wait within budget?
- [ ] Are enqueue/dequeue rates steady?
- [ ] Are consumers healthy and partitions balanced?
- [ ] Is expired-before-dispatch flat/low?
- [ ] Do retries, DLQ, and `unknown` outcomes have owners?

### Providers and Telecom

- [ ] Are provider API latency, errors, and throttling normal?
- [ ] Are DLR coverage and callback lag stable?
- [ ] Are route/country/carrier anomalies monitored?
- [ ] Is quota/cost headroom sufficient?
- [ ] Have sender ID/template registrations remained unchanged unless planned?

### Authentication and Security

- [ ] Are MFA completion rates by factor/cohort meeting SLOs?
- [ ] Are OTP expiry, replay, and attempt limits working?
- [ ] Are resend and SMS pumping signals monitored?
- [ ] Are OTPs/PII absent from logs and metrics?
- [ ] Are alternative factors and recovery flows operating per policy?

### Incident Readiness

- [ ] Are provider/route owners and escalation contacts current?
- [ ] Have fallbacks been tested?
- [ ] Are runbooks, stop conditions, and rollbacks up to date?
- [ ] Are callback credentials and certificates valid?
- [ ] Do dashboards and alerts include heartbeat/no-data checks?

## 35. Self-Check Exercises and Answers

### Exercise 1 — Provider Accepted

The SMS API returns HTTP 202. Can we tell the user they have received the OTP?

**Answer:** No. We only know the provider accepted the request per API contract; separate DLR and user completion evidence are needed.

### Exercise 2 — Queue Age

Queue depth is low, yet oldest message age exceeds most of the OTP validity window. What might this indicate?

**Answer:** Some messages are starving, or a partition/priority is stuck. Queue age and expiry budget matter more than depth alone.

### Exercise 3 — Retry Timeout

A provider call times out and it is unclear whether the provider received it. Should we immediately resend via a second provider?

**Answer:** No. Reconcile status/idempotency first; if still unknown, apply policies that avoid duplicates and respect challenge expiry.

### Exercise 4 — Delayed DLR

A DLR callback arrives 40 seconds late, yet provider event time shows the carrier reported delivered after 5 seconds. Where is the delay?

**Answer:** Likely callback ingestion/processing lag; compare `event_at`, `received_at`, and `processed_at`.

### Exercise 5 — OTP Near Expiry

A message waited in the queue nearly until validity ends. Should expiry be extended automatically?

**Answer:** Not by default. Check freshness, cancel stale messages, and require a new challenge per policy/rate limits; never widen attack windows to mask backlogs.

### Exercise 6 — Carrier Outage

The provider API looks healthy, yet DLR latency rises in one country. What should you inspect?

**Answer:** Route/carrier/SMSC, roaming/interconnects, sender IDs, quotas, and country-level DLR semantics; never assume healthy provider APIs equal healthy delivery.

### Exercise 7 — Callback Outage

MFA completion remains normal while DLR callbacks vanish. Is this an SMS delivery outage?

**Answer:** Not yet conclusive. Check callback endpoints, certificates, webhook queues, and provider status lookups; it may be an observability outage.

### Exercise 8 — Retry Amplification

The provider returns 429, yet consumers scale concurrency up and retry rapidly. What happens?

**Answer:** Throttling and backlogs worsen. Enforce backoff/jitter, retry budgets, circuit breakers, and route capacity checks.

### Exercise 9 — DLQ Replay

The DLQ contains expired OTP challenges. May they be re-driven?

**Answer:** No. Cancel stale jobs; users need fresh challenges per policy.

### Exercise 10 — Duplicate Callbacks

A `delivered` callback arrives before `sent`. What should the state processor do?

**Answer:** Persist event history and apply transition ordering/idempotency; never let older callbacks overwrite newer states.

### Exercise 11 — MFA Completion

Provider delivery rate is 99% while MFA completion is only 70%. Can you conclude the carrier is at fault?

**Answer:** No. Inspect user behavior, expiry, UX, challenge binding, verification failures, fraud controls, and factor mix.

### Exercise 12 — SMS Pumping

Requests spike to certain countries, costs jump, yet verified sessions stay flat. What must you do?

**Answer:** Trigger fraud/security investigation, multi-dimensional rate limits, inspect destination/route anomalies, and coordinate with the provider.

### Exercise 13 — SIM Swap

An SMS delivers successfully after a user reports their number just underwent a SIM swap. Can MFA be considered safe?

**Answer:** No. Delivery does not prove the rightful recipient. Apply risk policies, step-up with stronger factors, or account recovery controls.

### Exercise 14 — Factor Fallback

An SMS route fails. Should you automatically allow password-only login?

**Answer:** No. Use enrolled alternative factors or exceptions backed by risk authority, scope, expiry, and auditing.

### Exercise 15 — Queue Scaling

Queue backlog grows while provider quotas are already maxed out. Will scaling consumers fix it?

**Answer:** Not necessarily; it can increase throttling. Reduce retries/concurrency, prioritize traffic, work with the provider, and use approved fallbacks.

### Exercise 16 — DLR Coverage

Route A provides full DLRs while route B returns only acceptance. Can you compare their delivery rates using the same denominator?

**Answer:** No. Semantics and coverage differ; report acceptance and delivery metrics separately and document unknown coverage.

### Exercise 17 — Clock Skew

An OTP verifier uses client timestamps to accept expired codes. What is the risk?

**Answer:** Client time is untrustworthy and manipulable. Use trusted server-side time, expiry policies, and clock-skew controls.

### Exercise 18 — Data Privacy

An operator wants to put full phone numbers into Prometheus labels to debug per-user errors. Should you allow this?

**Answer:** No. High cardinality and privacy risk. Use masked/pseudonymous references in access-controlled logs and aggregate metrics by route/cohort.

### Exercise 19 — Recovery Verification

Queue depth drops to 0, yet MFA completion remains low. Is the incident resolved?

**Answer:** No. Check provider/carrier delivery, callback lag, expiry, verification, and user outcomes by cohort.

### Exercise 20 — Comprehensive Case

Queue oldest age rises, provider throttling hits 14%, DLRs slow in one country, resend rates climb, and OTP expiry-before-dispatch reaches 9%. What are the top three priorities?

**Answer:** (1) Declare an incident and scope user/factor/country impact; (2) stop retry amplification, protect challenge freshness/rate limits, and check provider/route capacity; (3) apply approved cohort fallbacks, reconcile ambiguous sends, and verify MFA completion. Never extend OTP TTLs en masse or downgrade MFA to password-only.

## 36. Conclusion

Operating MFA notifications requires end-to-end visibility from challenge creation to verification. Separate queue wait, provider API latency, carrier delivery latency, callback ingestion lag, and user completion time; distinguish `provider_accepted` from delivery receipts and delivery receipts from authentication success.

Manage queues via oldest age, backlog growth, consumer health, retry budgets, DLQs, and challenge freshness. Segment telecom dependencies by provider, route, country, carrier, roaming, and sender identity. Failover requires idempotency, route ownership, controlled rollouts, and verification to avoid duplicate SMS or assurance drops.

Security controls must hold across the entire pipeline: never log plaintext OTPs, bind challenges to sessions/purposes, enforce expiry via server time, consume one-time atomically, cap attempts/resends, detect SMS pumping, and protect PII. During incidents, prioritize scoping user impact, locating which clock is slipping, preserving MFA assurance, and verifying end-to-end completion before declaring recovery.

These principles are independent of programming language. They depend on threat models, protocols, identity policies, queue/provider semantics, operational ownership, and evidence. A green dashboard at one layer never substitutes for proof that users can authenticate safely and on time.
