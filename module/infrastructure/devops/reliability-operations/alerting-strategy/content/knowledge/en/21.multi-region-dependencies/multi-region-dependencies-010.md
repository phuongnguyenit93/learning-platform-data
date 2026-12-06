# Testing Simultaneous Service and Notification Channel Failures

In the **DEVOPS_ALERTING_STRATEGY** module, testing simultaneous service and notification channel failures verifies that the organization can still detect critical incidents, deliver information to accountable people, and maintain coordination when multiple dependencies break together. A system might detect that an API is down yet fail to send pages because the notification provider, DNS, outbound networking, or identity platform is also experiencing an outage. When both fail at once, internal dashboards may show alerts firing while nobody receives a notification.

This lesson explains how to design test scenarios, choose independent observation points, build redundant notification paths, verify receipt and acknowledgement, and recover cleanly after fault injection. The objective is to verify the entire chain from detection to on-call action, not merely test alert rules.

## 1. Understanding the simultaneous-failure problem

Separate three states that are often conflated:

- **Service broken:** users cannot perform actions or receive results on time.
- **Notification channel broken:** alerts are generated but cannot reach responders over one or more channels.
- **Coordination broken:** teams cannot open incidents, look up on-call schedules, authenticate recipients, or update handling status.

For instance, the checkout API in Region A loses database connectivity while the on-call team's notification webhook is also unreachable due to a DNS or egress failure in that same region. Alertmanager may still mark the alert as firing, yet the webhook never arrives. If monitoring tools, alert routers, and notification providers all sit inside the failing region, the organization can lose both detection signals and notification capability.

Therefore, independently test each stage: detection, alert generation, routing, submission, provider acceptance, device or recipient delivery, and on-call acknowledgement. Success at one stage does not prove subsequent stages succeeded.

## 2. Mapping dependencies of the alerting pipeline

Before testing, diagram the path from signal source to on-call responder. Document regions, networks, DNS, identity providers, secret stores, queues, notification gateways, telecom carriers, and receiving devices.

```mermaid
flowchart LR
  A[Service and telemetry] --> B[External monitor]
  B --> C[Alert evaluation]
  C --> D[Alert router / durable queue]
  D --> E[Primary notification provider]
  E --> F[On-call device]
  D --> G[Independent fallback provider]
  G --> H[Voice / SMS / alternate device]
  H --> I[On-call acknowledgement]
  F --> I
  I --> J[Incident coordination]
```

The diagram must reveal which components share a dependency. Two channels that differ in name while sharing a webhook, DNS resolver, cloud region, identity provider, or carrier are not truly independent. A backup path is useful only if it keeps operating within the failure domain where the primary path is failing.

Inspect commonly overlooked dependencies:

- **Monitoring location:** do probes run outside the service's region and outside the notification provider's network?
- **Control plane:** do alert evaluators, routers, queues, and routing configs exist in another region or have resilient replicas?
- **DNS and network egress:** does the backup path share resolvers, NAT gateways, firewalls, or proxies with the primary path?
- **Identity and secrets:** can responders receive alerts and open runbooks if SSO, IAM, or the secret store fails?
- **Directories and on-call schedules:** does the system hold caches or out-of-band copies of current on-call responders and backups?
- **Receiving devices:** does the fallback depend on the same phone, app, account, or data connection?
- **Incident coordination:** can teams open a conference bridge or group call when the primary incident management tool is unreachable?

Never count two endpoints as independent paths if they sit in the same failure domain. Document dependency owners and verification steps for each dependency in the runbook.

## 3. Building independent detection layers

For service outages, maintain at least one signal outside the affected region. External synthetic checks should execute a representative user journey through public DNS, TLS, gateways, and business endpoints. Checking only whether a process is alive or a TCP port is open misses cases where the app returns errors or fails business operations.

For the notification path, monitor each stage separately:

1. Alerts generated from test signals or real incidents.
2. Alert router receives the event and applies the right policy.
3. Notification queue durably persists the event.
4. Provider accepts the delivery request.
5. Provider reports a delivery receipt or equivalent status.
6. Receiving device displays the notification.
7. On-call responder acknowledges and can access incident details.

Distinguish clearly between **accepted**, **delivered**, and **acknowledged**. HTTP 200 or a successful API response usually proves only that the provider accepted the request. It does not prove the device received it, the notification was seen, or the responder acknowledged it.

Heartbeats for the notification path must traverse the same queues, routing policies, and providers as real alerts. A health endpoint merely reporting that the notification service is running cannot verify delivery capability. Use canary messages carrying a distinct identifier, test recipients, and content clearly labeled as a test notification.

To avoid circular dependencies, monitors watching the notification path should not report solely through the exact notification path under test. Canary results need an independent observation channel, such as an out-of-region dashboard, a separate telemetry collector, or periodic verification from test devices.

## 4. Designing fallback notification paths

Fallback paths must match failure domains and severity levels. Options can combine:

- Primary: push or paging app via the primary provider.
- Secondary: SMS or voice via a different telecom provider.
- Tertiary: conference bridge, NOC, or pre-agreed out-of-band contact point.
- Recovery channel: read-only status page or dashboard hosted outside the service region to track progress.

You do not need to blast every alert across every channel. Configure escalation by severity and unacknowledged duration. For critical incidents, the system can try primary, wait briefly, then fall back to secondary; if neither is acknowledged, escalate to backup on-call or the coordinator.

Fallback paths should have these properties:

- **Independence:** uses different providers, regions, networks, or authentication mechanisms where needed.
- **Periodic testing:** end-to-end canaries verify delivery, with an owner accountable when canaries fail.
- **Backup directory:** responder lists, phone numbers, and contact steps accessible when primary scheduling tools fail.
- **Delivery limits:** retries use backoff and jitter; avoid triggering SMS/voice storms when providers recover.
- **Acknowledgement:** recipients can acknowledge via simple actions with durable state persistence.
- **Continuity:** undelivered events stay in a queue or outbox for replay once links recover.

If every electronic channel becomes unavailable, no technical mechanism can guarantee instant delivery over those channels. In that scenario, a pre-agreed out-of-band coordination method is needed, such as a NOC contact point, independent call bridge, or manual contact tree. Tests must verify that this method can be triggered and accountable personnel know when to invoke it.

## 5. Ensuring alert events are never lost or duplicated

When providers or networks fail, retries can produce duplicate notifications. Design event delivery with a stable incident/event ID, durably persisted delivery state, and idempotent acknowledgement operations.

Reference state model:

| State | Meaning | Next action |
|---|---|---|
| `created` | Alert generated | Write event to durable queue |
| `queued` | Event durably persisted | Router selects primary route |
| `submitted` | Provider accepted request | Wait for delivery receipt or timeout |
| `delivered` | Evidence provider/device received it | Wait for on-call acknowledgement |
| `acknowledged` | Responder confirmed | Stop escalation per policy |
| `retrying` | Transient delivery failure | Retry with backoff and jitter |
| `dead_letter` | Exceeded retry limit or unrecoverable error | Alert fallback path and investigate |
| `resolved` | Incident condition recovered | Send resolve notification if policy requires |

Never overwrite an `acknowledged` state with a late retry. Never open a new incident for each resend of the same alert. Deduplicate on incident ID and appropriate fingerprints while preserving updates that change severity or blast radius so responders never miss critical developments.

Queues must have dedicated alerts on depth, oldest event age, retry rate, and dead-letter count. If the queue or broker can also fail with the region, maintain replicas or an outbox in an independent failure domain. Define event retention, replay procedures, and access mechanisms when the primary identity system fails.

## 6. Test scenario matrix

Do not merely disable a webhook once. Build a matrix combining service faults with notification faults and shared dependencies:

| Scenario | Injected fault | Expected outcome |
|---|---|---|
| A. Service fault only | API unresponsive or returning business errors | External monitor detects; alert reaches primary; responder acknowledges |
| B. Primary channel fault only | Primary provider times out or rejects sends | Canary detects; alert router switches to fallback; receipt or confirmation arrives |
| C. Simultaneous service and primary channel fault | Region A API down and primary webhook unreachable | Out-of-region probe detects; independent fallback delivers alert to responder |
| D. Loss of control-plane region | Alert evaluator or router in Region A stops working | Monitor/coordinator in another region detects; backup routing continues or activates manually |
| E. DNS or egress fault | Shared resolver or outbound route blocked | Primary path fails cleanly; fallback shares no dependency with it |
| F. Identity provider fault | SSO/IAM stops issuing tokens | Alerts still reach registered contacts; runbooks and backup directories remain accessible |
| G. Provider accepts, device misses | API returns accepted while delivery receipt times out | Not marked delivered; switches route after timeout and records unverified state |
| H. Responder fails to acknowledge | Device receives notice but no ack within SLA | Escalates to next responder or incident commander |
| I. Queue or broker fault | Cannot write events or queue consumer stops | Outbox/durable buffer holds events; backlog detected; replay neither drops nor duplicates incidents |
| J. Simultaneous recovery | Service and provider recover sequentially | Queue drains under rate control; incident state stays consistent; no notification storm |

For each scenario, document the failure domain, triggering signal, expected notification path, confirming person, evidence artifacts, and test abort criteria.

## 7. Preparing and running fault injection safely

Tests can impact users and on-call staff. Run them in staging or rehearsal environments first; if production validation is needed, bound scope using canaries, test accounts, and agreed windows.

Before starting:

1. Define goal and hypothesis—for instance, when Region A checkout and the primary webhook fail together, external monitors page via an independent SMS provider within the committed time.
2. Target only the test service, region, tenant, or synthetic endpoint; avoid commands that block all egress or shut down shared providers.
3. Record baseline state: health checks, alert routes, queue depth, provider status, test responder, and fallback channel.
4. Confirm coordinator, fault-injection operator, observers, and who holds stop authority.
5. Verify kill switches, automatic expiration TTLs, and rollback steps.
6. Pause unrelated automations that might trigger unexpected changes; do not disable the very signal or alerting path under test.
7. Announce clearly that this is a drill, tag test incidents, and exclude real users from canary payloads.

During the test:

- Inject one fault at a time before combining service and notification-path faults per the matrix.
- Record synchronized timestamps for injection, probe detection, alert firing, provider submission, delivery receipt, acknowledgement, and rollback.
- Observe queues, retries, dedup, escalation, and dashboards from an independent location.
- Verify recipients can read runbooks or receive out-of-band instructions even if SSO or the main portal is down.
- Abort immediately if faults leak beyond scope, real user impact exceeds bounds, or fallbacks trigger a notification storm.

After the test, revert every fault, confirm both service and notification paths are healthy, drain backlogged events, and verify no blocking configs, test recipients, or temporary suppressions remain active.

## 8. Measuring end-to-end outcomes

Evaluate using milestone timings and success rates rather than simply confirming dashboards show alerts firing.

| Metric | Meaning |
|---|---|
| Detection latency | From fault start to monitor detection |
| Alert evaluation latency | From eligible signal to alert firing |
| Notification submission latency | From alert firing to provider accepting request |
| Delivery latency | From alert firing to evidence of device receipt |
| Acknowledgement latency | From alert firing to responder confirmation |
| Failover time | From primary route determined broken to fallback usage |
| Notification success rate | Share of canary/test alerts delivered per chosen definition |
| Duplicate rate | Share of events generating duplicate notifications outside policy |
| Queue oldest age | Age of oldest unprocessed event |
| Recovery time | From rollback start until service and notification paths stabilize |

Set distinct objectives per stage. For example, critical alerts must be detected within 60 seconds, fallback selected within 30 seconds after primary timeout, and responder acknowledgement within 5 minutes. These numbers are illustrative; derive thresholds from SLOs, impact severity, and real on-call capacity.

Distinguish provider accepted rate from device delivered rate and responder acknowledged rate. If a provider gives no reliable delivery receipt, mark the state unverified rather than assuming success. Measure canaries regularly while capping frequency to avoid responder fatigue.

## 9. Grouping, inhibition, and escalation in combined incidents

When multiple regions and channels fail together, grouping must consolidate alerts for the same incident while preserving failure domains. Group by `incident_id`, `service`, `environment`, and `region`; add `notification_path` when delivery-path faults require independent handling.

Do not group all alerts by service name alone. A checkout outage in Region A and a notification provider outage in Region B may need two different teams. The aggregate incident can link child alerts, while keeping each branch's status and owner intact.

Inhibition should suppress child alerts only when the parent alert accurately explains root cause and scope. For instance, a `region-unreachable` alert can suppress endpoint alerts in the same region if independent probes confirm total regional connectivity loss. Never let a `service-down` alert inhibit a `notification-path-down` alert; both can happen simultaneously, and the delivery fault is precisely what must trigger fallback.

Escalation needs explicit timeouts, next recipients, and exit criteria. When primary goes unacknowledged, switch to fallback; when fallback goes unacknowledged, use the out-of-band contact. Once valid acknowledgement arrives, halt repeat pages per policy while keeping updates on severity or blast-radius changes.

## 10. Runbook when service and notifications fail together

Keep emergency action steps concise while providing enough detail for post-incident investigation:

1. **Verify incident:** inspect external synthetic results from multiple vantage points; distinguish single-region faults from broad outages.
2. **Check alerting path:** verify whether events were created, received by router/queue, what provider status returned, and when the last send occurred.
3. **Trigger fallback:** if primary times out, use independent routes per policy; do not wait for the primary provider to recover before notifying responders.
4. **Contact out-of-band:** if electronic channels yield no acknowledgement, call the NOC contact or independent conference bridge listed in the backup directory.
5. **Assign coordination roles:** designate incident commander, service owner, and notification-path owner; one person maintains a shared timeline.
6. **Mitigate service impact:** execute rollbacks, traffic shifts, failovers, or degraded modes per the service runbook.
7. **Preserve events:** ensure alert events, delivery receipts, and queues are not purged; log event IDs for post-recovery reconciliation.
8. **Restore notifications:** verify DNS, egress, providers, tokens, queues, and directories; run an end-to-end canary before re-enabling the primary route.
9. **Sync state:** deduplicate events delivered over fallback, emit required resolve notifications, and confirm responders have current status.
10. **Close and learn:** record impact, slowest stage, shared dependencies, and remediation items with owners and due dates.

Runbooks need links to read-only dashboards, phone numbers or out-of-band contact methods, instructions for backup devices, queue inspection steps, and fault-injection rollback commands. Protect directories and access credentials under internal policy; never embed secrets or tokens in alert payloads.

## 11. Completion criteria for a drill

A drill passes only with evidence across the entire chain:

- [ ] External monitors detect service failure even when the service's region is unreachable.
- [ ] Alerts are created and durably persisted while the primary notification provider is broken.
- [ ] Fallback does not depend on the broken failure domain.
- [ ] Backup recipients actually receive the notification and can acknowledge it.
- [ ] Provider accepted is not confused with delivered or acknowledged.
- [ ] Event IDs, retries, and dedup keep state consistent; no dropped alerts and no page storms.
- [ ] Escalation triggers when the first responder fails to acknowledge.
- [ ] Runbooks, directories, and out-of-band methods remain reachable when the primary portal/SSO fails.
- [ ] Service, notification provider, queues, and primary routes recover; post-recovery canaries pass.
- [ ] Timeline, metrics, gaps, and remediation actions are documented.

## 12. Common mistakes

- **Placing monitors in the same region as the service:** a regional outage destroys both the app and detection. Place monitors outside the failure domain.
- **Using the same provider for primary and fallback:** a single provider outage breaks both paths.
- **Treating API accepted as human receipt:** misses delivery failures or offline devices.
- **Testing only isolated single faults:** misses interactions among services, DNS, identity, queues, and notification paths.
- **Reporting test results over the channel under test:** blinds visibility when that channel fails.
- **Infinite retries or missing dedup:** causes notification storms when providers recover.
- **Overly broad inhibition:** `service-down` hides `notification-path-down` and blocks fallback activation.
- **Lacking an out-of-band directory:** when portals and SSO break, responders do not know whom to call.
- **No kill switch or TTL:** fault injections linger past the test window.
- **Checking only green dashboards:** fails to prove responders actually received, understood, and could act on alerts.

## Conclusion

Testing simultaneous service and notification channel failures must prove the organization can still detect, hand off, and coordinate incidents when primary dependencies fail together. Place monitors outside the failure domain, build genuinely independent fallbacks, persist events durably, distinguish accepted/delivered/acknowledged, and verify responders receive alerts. A fault-injection matrix, end-to-end metrics, out-of-band runbooks, and recovery procedures turn backup capability into verified operational readiness.
