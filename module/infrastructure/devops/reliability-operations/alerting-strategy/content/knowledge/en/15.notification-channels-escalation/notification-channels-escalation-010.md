# Defining Behavior When All Primary Channels Are Disrupted

An alert is only useful when it reaches someone who can act. A rule can detect an outage accurately and Alertmanager can build the right notification, yet if the chat service, paging provider, email gateway, or cellular network is down, the on-call team may still miss it. Worse still is when the notification system itself fails with no independent alert to catch the outage.

Therefore, alerting design must treat the notification pipeline as an operational system. You need to know every component a notification traverses, which components fail together, how dispatch failures are detected, which fallback channels are genuinely independent, and who triggers emergency procedures.

In **DEVOPS_ALERTING_STRATEGY**, this lesson focuses on scenarios where primary channels become unavailable, building fallbacks, escalating on missing acknowledgements, and running drills to prove responders still receive alerts.

## 1. View the Entire Notification Path as a Dependency Chain

A notification typically crosses multiple steps:

1. Metric or event system detects an abnormal condition.
2. Alert rule evaluates and creates an alert instance.
3. Alertmanager or alert management platform receives the alert.
4. Routing selects a receiver by service, owner, environment, and severity.
5. Integration dispatches the payload to a provider such as paging, chat, email, or webhook.
6. Provider forwards via app, network, or device.
7. On-call responder receives the alert, opens the incident, and confirms receipt.

Each step can fail differently. Rules may stop evaluating if Prometheus goes down; Alertmanager may become unreachable; webhooks may error; providers may accept payloads without pushing; devices may lose connectivity; responders may receive notifications without acknowledging.

Never treat "API returned HTTP 200" as proof the responder received the alert. It may confirm only that an intermediary accepted the request. Track the state of each segment separately.

### States to Distinguish

| State | Meaning | Appropriate Evidence |
|---|---|---|
| Alert not created | Rule or data source failed to detect/evaluate | Rule evaluation, scrape health, metric data |
| Notification not created | Alert exists yet routing or pipeline generated no notification | Alertmanager state, route matching, notification logs |
| Provider did not accept | Send request to provider failed | HTTP response, timeouts, API errors, delivery logs |
| Provider accepted yet undelivered | Provider accepted request without reaching device or final channel | Provider delivery status, queues, receipts |
| Delivered yet unacknowledged | Responder may have seen it without confirming | Delivery receipts and acknowledgement events |
| Acknowledged | Someone accepted response ownership | On-call/incident system recorded ack |

Track these states separately so runbooks pick the right fix. Retrying a webhook will not fix an engineer's phone having no signal; calling the engineer will not fix Prometheus failing to create the alert.

## 2. Identify Primary and Fallback Channels

Every alert tier needs a primary channel matched to its urgency and a reliable fallback. Choose fallbacks for their ability to keep working when the primary fails.

| Channel | Strengths | Common Risks | Appropriate Role |
|---|---|---|---|
| Paging app / push notification | Built-in schedules, acknowledgement, and escalation | Blocked push, app crash, lost internet, or provider outage | Primary channel for pages when covered by SLA and monitoring |
| Voice call / PSTN | Reaches devices without an open chat app | Carrier, SIM, signal coverage, or PBX issues | Fallback for urgent alerts |
| SMS | Ubiquitous, less dependent on chat apps | Delays, filtering, regional limits, and carrier dependency | Fallback or confirmation channel |
| Email | Easy audit trail, supports long content | Inbox clutter, spam filters, mail gateway or SSO outages | Tickets, digests, or non-urgent notices |
| Chat / collaboration | Fast discussion and coordination | SaaS outage, login issues, network or bot failures | Incident coordination; should not be sole paging path |
| Webhook / incident platform | Automates incident creation and workflows | Expired tokens, API errors, queue or provider outages | Automation and coordination |
| Out-of-band phone tree | Independent of chat systems | Stale directories, missing backups, manual effort | Emergency fallback when automated channels fail |

Not every differently named channel is independent. Chat and email may rely on the same identity provider; paging apps and chat apps share mobile internet on a phone; SMS and voice may share one carrier. When picking fallbacks, map shared single points of failure.

### Primary and Fallback Channels by Response Level

Reference convention:

| Response Level | Primary Channel | Fallback |
|---|---|---|
| Page / urgent | Paging app or voice call via on-call provider | SMS or direct calling via an independent phone tree |
| Ticket / prompt handling | Incident platform or ticket queue | Email to owning group and tracking dashboard |
| Warning / watch | Team chat and dashboard | Email digest or backlog |
| Informational | Dashboard or newsletter | Logged in incident/change record |

Actual mappings must reflect on-call policies, committed response times, and provider capabilities. For urgent alerts, never let a single chat channel decide whether an on-call responder wakes up.

## 3. Verify Fallback Channel Independence

A fallback helps only if it avoids the root cause breaking the primary. Map dependency chains for each dispatch path.

For instance, two paths that appear independent at the app layer can share:

- The same internet gateway or DNS resolver.
- The same identity provider or SSO account.
- The same cloud region or control plane.
- The same underlying notification provider.
- The same phone, SIM, or responder device.
- The same secret store or credential rotation job.

### Example Failure Domain Matrix

| Dispatch Path | Provider | Last-Mile Network | Authentication | Shared Failure Points to Check |
|---|---|---|---|---|
| Chat bot | Collaboration SaaS | Internet | SSO / bot token | SaaS, DNS, SSO |
| Paging push | On-call SaaS | Internet / push service | App token | Provider, push service, device |
| SMS | SMS gateway | Cellular network | API key | SMS provider, carrier |
| Voice call | Voice provider | PSTN / carrier | API credentials | Voice provider, carrier |
| Phone tree | Directory & coordinator | Telephone network | Directory/process | Stale contacts, carrier, missing backup |

If both chat and paging go down due to DNS or an identity provider, SMS/voice through a separate vendor may be a better fallback. Yet if SMS and voice traverse the same gateway, they are not two distinct failure domains. Document assumptions and verify via live drills.

## 4. Detect Primary Channel Disruptions

Fallbacks cannot fire if the system does not know the primary failed. Monitor both API call health and delivery outcomes.

Useful signals:

- Provider API error rate.
- Timeouts, retries, and dispatch latency.
- Age of oldest notification in queue.
- Pending or dead-letter notification counts.
- Delivery receipt success rate.
- On-time acknowledgement rate.
- Heartbeat/canary alerts traversing the same pipeline as real alerts.
- Health of providers, webhooks, and credentials.

A health check pinging only a provider's status endpoint can pass while real notification dispatch fails. Maintain an end-to-end canary: emit a test alert, dispatch across the channel, verify a test device or mailbox receives it, and log receipt. Mark canaries clearly so nobody mistakes them for real incidents.

### Distinguish Provider Outage from Missing Acknowledgement

Two scenarios require different actions:

- **Delivery failure:** Provider fails to accept or deliver the message. Trigger bounded retries and fail over to the backup channel.
- **No acknowledgement:** Notification may have arrived yet nobody took ownership. Trigger escalation to the next on-call tier or incident coordinator.

Do not wait out the entire acknowledgement timeout before switching channels when evidence already shows the provider is failing. Conversely, do not declare a provider outage merely because one responder failed to click acknowledge; inspect delivery receipts and test the send path.

## 5. Design Behavior When the Primary Channel Fails

A fallback policy should explicitly define triggers, actions, retry caps, alternate channels, and responsible owners.

Example flow:

~~~text
Alert firing
    |
    v
Primary channel send
    |
    +-- Delivery accepted and acknowledged --> Continue incident workflow
    |
    +-- Provider/API failure
    |       |
    |       v
    |   Retry within bounded policy
    |       |
    |       +-- Recovered --> Record delivery and continue
    |       |
    |       +-- Still failing --> Send via independent fallback
    |                                  |
    |                                  v
    |                             Notify on-call / duty manager
    |
    +-- Delivered but no acknowledgement
            |
            v
        Escalate to next on-call level
            |
            v
        If no response, invoke phone tree / incident commander
~~~

### Fallback Triggers

Fallback can trigger when:

- Send APIs fail continuously or timeouts cross thresholds.
- Notifications go unaccepted by the provider within defined time limits.
- Notification queues grow and message age exceeds bounds.
- End-to-end canaries fail on the primary channel.
- The provider declares an incident directly impacting delivery.

Combine multiple signals when possible. A single error might be transient network jitter. Still, for critical pages, do not keep retrying too long before switching to backup. Tune exact thresholds to notification latency targets.

### Retry Limits and Duplicate Prevention

Infinite retries clog queues and trigger duplicate floods when providers recover. Policies should specify:

- Maximum retry attempts or total retry duration.
- Exponential backoff and jitter where supported.
- Stable idempotency keys or incident/alert IDs across resends.
- Status tracking per send attempt and provider response.
- Dead-letter or error queues for investigation after retry exhaustion.
- Rules stopping retries once a notification is confirmed.

Fallbacks must carry the same incident ID so responders recognize alerts arriving across multiple channels belong to one incident. Avoid opening a new incident every time a channel changes.

## 6. Understand Alertmanager and Route Configuration Limits

Alertmanager handles grouping, inhibition, silences, and dispatching notifications to configured receivers. A receiver can hold one or more integrations. However, having two receivers or setting `continue=true` does not automatically implement "try channel A; only if delivery fails, try channel B."

`continue=true` controls whether route evaluation keeps matching sibling routes after the current route matches. It creates fan-out across branches rather than checking whether a receiver delivered before choosing the next branch.

Likewise, Alertmanager retries failed integration sends per its version and integration behavior, yet the route tree is not an acknowledgement-driven failover orchestrator. Verify the exact retry behavior of your running version and build delivery/escalation failover inside a notification gateway or on-call platform if delivery-state conditions are required.

### Deliberate Fan-Out Example

~~~yaml
route:
  receiver: operations-default
  routes:
    - matchers:
        - severity="page"
        - environment="production"
      receiver: primary-oncall
      continue: true
    - matchers:
        - severity="page"
        - environment="production"
      receiver: secondary-notification
~~~

This example sends to both matching branches per route and receiver semantics. It fits when policy calls for simultaneous paging and posting a record to an incident channel. It does not mean `secondary-notification` runs only after `primary-oncall` fails.

### Example Using a Gateway to Manage Failover

~~~yaml
receivers:
  - name: oncall-notification-gateway
    webhook_configs:
      - url: https://notify-gateway.example.invalid/alerts
        send_resolved: true
~~~

A gateway can ingest alert groups, apply retries, inspect delivery receipts, send via the primary provider, and switch to a backup provider when conditions are met. The endpoint shown is illustrative. Deploy gateways with HA, durable queues, authentication, idempotency, and independent monitoring. If the gateway becomes a single point of failure, you merely shift risk from the provider to the gateway.

## 7. Escalation When Delivered Without Acknowledgement

Delivery and acknowledgement are separate milestones. Provider acceptance does not mean a responder took ownership. Escalation policies must answer:

- Who receives first per the on-call schedule?
- How long without acknowledgement before escalating?
- Escalate to next primary, secondary, team lead, or duty manager?
- When is an incident commander required?
- If both primary and backup providers fail, who initiates the phone tree?
- Who confirms someone is actively coordinating the incident?

Example escalation ladder:

| Milestone | Condition | Action |
|---|---|---|
| T0 | Page alert firing | Send to primary on-call via paging provider |
| T0 + 2 min | Provider reports delivery failure | Send SMS/voice via independent provider and notify duty manager |
| T0 + 5 min | Delivered yet unacknowledged | Escalate to secondary on-call |
| T0 + 8 min | Still unacknowledged | Call team lead or incident commander |
| T0 + 10 min | Automated channels unavailable | Trigger phone tree / out-of-band procedure |

These timings are examples. Targets must follow severity, SLOs, and on-call policies. P1 incidents demand faster escalation than ticket-level alerts. Never apply one fixed timer to all severities.

### Acknowledgements Must Be Meaningful

Acks should record owner, timestamp, and incident ID. Automated replies from bots or providers must not count as responder acknowledgement. Post-ack, incidents must still be tracked through mitigation and recovery.

If an engineer acks without posting updates within policy windows, escalation can notify coordinators or request progress updates. Never treat an ack as proof the incident is solved.

## 8. Out-of-Band Procedures When All Primary Channels Fail

Out-of-band communication operates independently of the failing infrastructure or service. It is the last resort when chat, email, paging, and notification gateways can no longer be trusted.

An out-of-band procedure should define:

1. **Emergency contact list:** Primary, secondary, duty manager, incident commander, and platform team.
2. **Phone tree:** Calling order, wait times, and who dials next if someone cannot be reached.
3. **Backup conference bridge:** Tested dial-in number or emergency room not solely tied to the failing chat SaaS.
4. **Minimal details:** Incident ID, symptom, severity, scope, start time, and immediate action.
5. **Coordinator:** One person verifying who accepted, who is mitigating, and which teams must join.
6. **Fallback if directory or phone network fails:** Alternate contacts, office numbers, or on-call managers.
7. **Post-recovery logging:** Update incident records, delivery failures, and step timestamps once systems recover.

Store contact directories somewhere accessible even if SSO or main documentation systems are down. Protect offline copies with access controls, update them regularly, and safeguard personal data. Never store phone numbers or sensitive info in public repositories or alert labels.

## 9. Protect Data and Prevent Fallback Abuse

When sending across multiple channels, payloads need enough info to act without exposing secrets or unnecessary user data.

- Include only incident ID, service, environment, severity, symptom, and necessary internal links.
- Never put tokens, passwords, secrets, credentials, or personal data in SMS, email subjects, or lock-screen push previews.
- Dashboard/runbook links must require authentication; sensitive details belong in access-controlled systems.
- Restrict who can create or extend silences and edit receivers.
- Log who triggered fallback, timestamp, reason, and channel used.
- Store API keys, webhook secrets, and provider credentials in a secret manager.
- Alert on expiring credentials or repeated webhook rejections.

Fallbacks can amplify notification counts. Guard against loops, unbounded fan-outs, and duplicate incidents. Keep the same correlation/incident ID across channel switches and maintain state in a single source of truth.

## 10. Monitor the Health of the Alerting System Itself

Alerting must self-monitor using independent signals:

| Component | Signals to Track | Detection Method |
|---|---|---|
| Rule evaluation | Evaluation duration, missed evaluations, rule errors | Prometheus self-metrics and rule health |
| Alertmanager | Cluster health, notification errors, pending notifications | Metrics, logs, and HA status |
| Notification gateway | Queue depth, oldest message age, retry count, dead-letter | Gateway metrics and synthetic probes |
| Provider | API availability, delivery latency, rejection rate | Provider status, API responses, and receipts |
| On-call schedule | Unstaffed shifts, broken tokens or integrations | Schedule checks and test notifications |
| End device | Canary receipt or acknowledgement | Managed test device/account |

Never route the sole alert about a notification provider outage through that very provider. If the provider dies, alerts about its outage disappear too. Use an independent channel or external monitoring check.

### End-to-End Canary

A canary can run on schedule:

1. Generate a test alert with a dedicated label like `alert_type=notification_canary`.
2. Route through the same path and receiver style as production toward a test account/team.
3. Confirm provider acceptance and dispatch.
4. Capture delivery receipt or acknowledgement from the test responder/device.
5. Measure latency from creation to receipt.
6. If overdue, send a failure signal through an independent monitoring path.

Canaries must avoid paging production staff or skewing SLO stats. Use explicit labels, test receivers, and published schedules.

## 11. Running Primary-Channel Outage Drills

Reading configs cannot prove fallbacks work. Run controlled drills:

### Scenario A: Chat SaaS Unreachable

- Trigger a test alert and confirm the chat receiver fails.
- Verify paging/voice still delivers the alert.
- Confirm the incident logs in an alternate store.
- Verify responders know how to join the backup bridge.

### Scenario B: Paging Provider Errors

- Use a test environment or mocked failing provider endpoint.
- Confirm bounded retries without endless duplicates.
- Verify SMS/voice or secondary provider activates.
- Confirm delivery failure status is logged.

### Scenario C: Provider Delivers Yet Responder Does Not Acknowledge

- Dispatch to a test account that withholds ack.
- Confirm escalation fires on schedule and within deadline.
- Verify secondary and duty manager receive notices.
- Confirm the next responder's ack stops escalation cleanly.

### Scenario D: All Automated Channels Disrupted

- Run a tabletop or controlled simulation without inducing a real outage.
- Have the coordinator use the phone tree and out-of-band bridge.
- Verify directories, phone numbers, access rights, and contact order.
- Measure elapsed time to reach a responsible owner.

After every drill, update runbooks, directories, receivers, and escalation policies. A fallback channel left untested for months may already be broken without anyone noticing.

## 12. Design and Operations Checklist

### Design

- [ ] End-to-end diagram maps from alert source to final recipient.
- [ ] Primary and fallback channels are defined per severity.
- [ ] Fallbacks span sufficiently independent failure domains.
- [ ] Explicit triggers govern fallback activation.
- [ ] Retries are bounded with backoff and duplicate prevention.
- [ ] Delivery failures and missing acknowledgements follow distinct handling.
- [ ] Escalation ladders assign clear step owners.
- [ ] Phone trees or out-of-band procedures exist.
- [ ] Contact directories stay accessible when main systems fail.

### Operations

- [ ] Provider errors, queues, delivery latency, and acknowledgements are monitored.
- [ ] End-to-end canaries run with assigned owners.
- [ ] Alerts about the notification pipeline travel an independent channel.
- [ ] Credentials and webhooks are checked for expiration.
- [ ] Payloads avoid secrets or unnecessary personal data.
- [ ] Procedures cover exiting fallback and returning to primary post-recovery.
- [ ] Drills follow a schedule with documented outcomes.

## 13. Self-Check Exercise

A team uses a chat SaaS as primary for warnings and a paging provider as primary for pages. Both integrations share an internal DNS resolver and identity provider. A DNS outage prevents the chat bot from sending and blocks the paging provider from authenticating API calls. The team maintains an SMS gateway run by another vendor and an offline phone tree.

**Question 1:** Why are chat and paging not two independent fallback paths here?

**Answer:** Both depend on the DNS resolver and identity provider. One outage in those shared components knocks out both channels simultaneously.

**Question 2:** When the paging provider reports a dispatch failure, should the system wait out the full acknowledgement window before using SMS?

**Answer:** No. Delivery failure already proves the primary channel is broken. Run bounded retries and trigger SMS/voice per the fallback schedule instead of waiting for a human ack timeout.

**Question 3:** If SMS delivers yet the primary on-call does not acknowledge, what comes next?

**Answer:** Escalate to secondary on-call or duty manager per policy. A delivery receipt never replaces acknowledgement.

**Question 4:** If both the SMS gateway and paging provider fail, what should the team do?

**Answer:** Activate the phone tree / out-of-band procedure using the independently stored directory, appoint a coordinator, and log outreach attempts in the incident record once systems recover.

**Question 5:** Should webhook tokens or customer data be included in SMS so responders fix things faster?

**Answer:** No. Send minimal info plus links to authenticated internal systems; never put secrets or personal data onto channels visible on lock screens.

## Key Takeaways

The notification pipeline is an operational dependency requiring monitoring and drills. Distinguish alert generation, provider acceptance, delivery receipts, and acknowledgement. Fallback channels must stay independent of the primary channel's failure domains; fallbacks need explicit triggers, bounded retries, duplicate prevention, and stable incident IDs. Fail over early on delivery failures; escalate to the next tier when delivered yet unacknowledged. When all automated paths break, execute tested phone trees and out-of-band procedures. Never leak secrets or sensitive data in notifications, and never mistake valid configuration for proven end-to-end delivery.
