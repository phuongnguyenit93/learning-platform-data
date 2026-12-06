# Monitoring the Orchestration Tooling Itself and Preparing Manual Fallbacks

> **Chapter:** Tools and Automation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Goal:** Ensure the organization can still detect, coordinate, and record incidents even when the alerting, paging, ChatOps, or incident orchestration platforms themselves are degraded. This lab builds end-to-end monitoring for the alert path, distinguishes tooling failures from service failures, designs controlled manual fallbacks, and rehearses returning safely to automation.

This lab uses the hypothetical **Northstar Tickets**. System names, roles, thresholds, and figures are training data. Never put personal contacts, tokens, or private accounts into documentation. Fallbacks must follow organizational policies, access controls, authority matrices, and audit requirements.

## 1. Learning Outcomes

After completing this lab, you can:

1. Draw a dependency map for alerting, paging, and incident orchestration.
2. Monitor the entire path from alert firing to responder engaged, not just single-service status.
3. Build health checks for APIs, webhooks, queues, notification delivery, ACKs, identity, secrets, DNS, and vendor dependencies.
4. Distinguish orchestration platform failures from monitored service failures.
5. Detect silent failures, queue backlogs, dead letters, rate limits, auth expiries, and duplicate notifications.
6. Design an independent observer to detect when the primary monitoring system itself breaks.
7. Define manual fallback activation criteria by severity, duration, and confidence.
8. Organize a manual call tree by approved roles and schedules.
9. Preserve approvals, least privilege, dual control, and auditing when operating in manual mode.
10. Synchronize incident IDs, severities, owners, timelines, decisions, and statuses over backup channels.
11. Restore automation safely, reconcile events, and prevent duplicate pages.
12. Rehearse scenarios where tooling fails concurrently with a service incident.

## 2. The Northstar Tickets Scenario

Northstar Tickets uses the following components to coordinate incidents:

- Monitoring detects SLI/SLO breaches and generates alerts.
- Alert router groups and routes alerts by service, severity, and domain.
- Paging platform resolves schedules, dispatches pages, and records ACKs.
- ChatOps bot creates incident channels, posts summaries, and updates statuses.
- Incident management system holds records, timelines, decisions, and actions.
- Webhooks/APIs connect these systems together.
- Identity provider and secrets manager grant permissions for integrations.
- Queue/broker buffers events when downstream slows down.
- Vendor notification provider delivers SMS/voice/push per contract.

During a SEV-2 checkout incident, checkout SLIs drop, yet responders receive no page. The alert router reports that notifications were sent; the paging dashboard shows no delivery confirmation. The ChatOps bot also fails to create an incident channel. The team does not know whether the service is worsening or only the orchestration path is broken.

The exercise requires building two concurrent response capabilities:

1. Verify service impact using independent telemetry.
2. Sustain incident response through an approved fallback if automation is unreliable.

## 3. Distinguishing Orchestration Tooling Incidents from Service Incidents

| Situation | Initial classification | Action |
| --- | --- | --- |
| Paging API failing, service SLIs normal | Tooling incident | Page paging/orchestration owner; verify coverage |
| Service SLI breach, page delivery succeeds | Service incident | Run incident response per severity |
| Service SLI breach and paging down | Service incident + tooling incident | Activate manual fallback; run two parallel workstreams |
| ChatOps bot failing, paging and records healthy | Integration/tooling degradation | Use manual records/chat per policy |
| Alerts not firing due to broken monitoring pipeline | Observability incident; service impact unknown | Check independent synthetic/telemetry sources |
| On-call fails to ACK though page delivered | Responder coverage/escalation issue | Call secondary per no-ACK policy; do not assume paging failed |
| ACK logged yet responder not engaged | Handoff/engagement gap | Confirm owner, first action, and next update |

Healthy orchestration tooling does not prove services are healthy. Silent alerts also do not prove monitoring is healthy. Both must be checked independently.

## 4. Alert Path Architecture

```mermaid
flowchart LR
    A[Service telemetry] --> B[Alert evaluation]
    B --> C[Alert router]
    C --> D[Paging API]
    D --> E[Schedule resolution]
    E --> F[Push / SMS / Voice]
    F --> G[Responder ACK]
    G --> H[Engaged responder]
    C --> I[Chat-ops webhook]
    I --> J[Incident channel]
    I --> K[Incident record API]
    K --> L[Timeline / decisions / actions]
    M[Independent canary] --> N[Tool health monitor]
    D --> N
    I --> N
    K --> N
```

Measure every transition along the path. Checking API HTTP 200 status alone is insufficient: an API can accept a request without delivering a page; a webhook can return 2xx while the downstream bot fails to create a channel; a page can be delivered without producing an ACK or responder engagement.

## 5. Mapping Orchestration Tooling Dependencies

| Component | Dependencies | Failure modes to watch |
| --- | --- | --- |
| Alert evaluation | Metrics/logs, rule engine, scheduler, storage | Rules not running, missing data, delayed evaluation |
| Alert router | Config, labels, routing tree, network | Route misses, duplicate routes, failed config reloads |
| Paging API | Identity, rate limits, vendor API | 401/403, 429, 5xx, latency, timeouts |
| Schedule resolver | On-call calendar, timezone, directory | Missing primary, stale schedules, timezone gaps |
| Notification provider | SMS/voice/push gateway, carriers | Delivery delays, bounces, provider outages |
| ACK service | Mobile/web clients, auth, event store | ACKs dropped or duplicated |
| ChatOps | Webhooks, bot tokens, chat API, channel permissions | Bot offline, expired token, channel creation denied |
| Incident record | API, database, object storage, identity | Record creation fails, update conflicts, read-only mode |
| Queue/broker | Storage, consumers, retention, network | Backlogs, partition lag, dead-letter growth |
| Identity/secrets | IdP, secret store, certificate rotation | Token expiries, permission drift, expired certificates |
| DNS/network/time | DNS resolvers, routes, NTP/clocks | Resolution failures, connectivity loss, clock skew |
| External vendor | Vendor control plane/status/API | Outages, quotas, contract support gaps |

The map must capture both technical and operational dependencies. For instance, the incident record backend might be healthy while an identity provider outage prevents responders from logging in—an access failure despite green API health.

## 6. Defining Service Levels for Orchestration Tooling

Not every tooling component requires the same SLO. Define objectives based on its role in response.

| Capability | What to measure | Target requiring org approval |
| --- | --- | --- |
| Alert evaluation | Rule evaluation success rate and latency | No missed critical signals |
| Alert routing | Percentage of alerts routed to right receivers | Zero critical alerts dropped |
| Page delivery | Percentage of notifications confirmed by provider | Delivery within response objective |
| Schedule resolution | Percentage resolving valid primary/backup | Zero coverage gaps |
| ACK ingestion | Time from responder ACK to stored event | ACKs never lost or delayed |
| Incident creation | Time from trigger to ready record/channel | Responders have a coordination space |
| Record updates | Update success rate and conflict rate | Timelines/decisions never lost |
| End-to-end canary | Synthetic alert to test ACK and record entry | Full pipeline verification |

Targets and thresholds must come from incident response policies and risk assessments. Never use a single generic number across all organizations or severities.

## 7. End-to-End Monitoring Instead of Per-API Monitoring Only

A good canary tests a synthetic transaction end-to-end:

1. Generate a synthetic alert with test labels and a correlation ID.
2. Send it into a dedicated test route.
3. Verify the alert router receives and routes accurately.
4. Verify the paging sandbox/test receiver receives the notification.
5. ACK using an approved test responder identity.
6. Verify the ACK event is recorded.
7. Verify ChatOps creates a test thread/channel or posts successfully.
8. Verify the test incident record is created/updated.
9. Cross-check the correlation ID across all components.
10. Clean up/close test artifacts per retention policy without deleting audit events.

Canaries must never page real staff, create fake incidents in production queues, or trigger remediation. Use isolated sandboxes, test schedules, and dedicated test receivers.

### 7.1. Canary Health Outcomes

| Result | Meaning |
| --- | --- |
| All stages pass | End-to-end path operational at test time |
| Alert routed, page not delivered | Paging/provider/schedule branch failing |
| Page delivered, ACK missing | Check test receiver/client/ACK ingestion |
| ACK stored, chat post fails | ChatOps integration degraded |
| Chat post succeeds, record update fails | Incident record API/permissions/storage issue |
| Canary itself cannot start | Independent monitor/canary runner failure |
| Result stale | Cannot confirm pipeline is currently healthy |

One passing canary does not prove every route, severity, timezone, or vendor path works. Test coverage across route classes and schedule boundaries.

## 8. Health Signals to Collect

| Signal group | Metrics/events | Meaning |
| --- | --- | --- |
| Availability | API success ratios, health check results | Are endpoints responding |
| Latency | p50/p95/p99, queue wait, provider response time | Processing speed |
| Delivery | Accepted, delivered, bounced, failed | How far notifications got |
| ACK | ACK rate, ACK ingestion latency, duplicate ACKs | Are responders confirming |
| Engagement | Time-to-engage, owner assignment, first action | Did someone take ownership |
| Routing | Route matches, no receiver, fallback receiver | Did alerts reach right teams |
| Queue | Depth, oldest age, consumer lag, dead-letter count | Are events backed up |
| Integration | Webhook attempts, retries, 4xx/5xx, timeouts | Tool-to-tool connectivity |
| Auth | 401/403, token expiry, cert expiry, permission drift | Access validity |
| Capacity | Rate limits, quotas, worker saturation, concurrency | Load constraints |
| Data integrity | Missing events, duplicate events, sequence gaps | Completeness of audit/timeline |
| Dependency | DNS, network, IdP, secrets, vendor status | Underlying platform health |

Never put high-cardinality identifiers like incident IDs, user IDs, emails, phone numbers, or raw payloads into metric labels. Keep correlation IDs in controlled logs/traces with appropriate retention.

## 9. Orchestration Health Dashboard

A dashboard should include panels for:

- **End-to-end canary:** last success, per-stage latency, correlation ID.
- **Alert pipeline:** evaluated, firing, routed, dropped, suppressed, and unmatched.
- **Paging:** delivery ratio, provider latency, route/schedule resolution, no-ACK escalations.
- **ACK/engagement:** ACK ingestion delay, time-to-engage, orphan incidents.
- **ChatOps:** webhook success, bot health, channel creation/post errors.
- **Incident records:** create/update success, API latency, conflict/error counts.
- **Queues:** depth, oldest message age, consumer lag, dead-letter rate.
- **Auth/dependencies:** token/cert expiries, IdP errors, DNS, vendor status.
- **Auditing:** missing sequences, duplicate events, clock skew.
- **Fallback status:** manual mode active, owner, start time, next review.

Dashboards must expose data freshness. A panel lacking new data must flag `stale`/`unknown` rather than showing flat lines that look healthy.

## 10. Tracking Each State in the Alert Lifecycle

Maintain a consistent state model:

| State | Meaning | Evidence |
| --- | --- | --- |
| Created | Alert event generated | Event ID and timestamp |
| Evaluated | Rule engine evaluated condition | Evaluation result |
| Routed | Router chose receiver | Route ID/receiver |
| Accepted | Paging API accepted request | API response/reference |
| Delivered | Provider confirmed delivery to endpoint | Delivery receipt |
| ACKed | Responder confirmed | ACK event/actor role |
| Engaged | Responder began triage and posted update | Incident note/first action |
| Owned | Accountable owner assigned | Owner field/handoff |
| Resolved | Condition handled and verified | Recovery evidence |

States are not interchangeable. API accepted does not mean delivered; delivered does not mean ACKed; ACKed does not mean engaged; alert resolved does not mean incident closed.

### 10.1. Latencies to Measure

- Evaluation latency: event condition to rule evaluation.
- Routing latency: evaluated to route decision.
- Delivery latency: accepted to provider delivery receipt.
- ACK latency: delivered to ACK.
- Engagement latency: ACK to first verified action/update.
- Incident record latency: declared to record ready.
- End-to-end latency: canary start to test responder engaged.

Measure percentiles and distributions by severity/route. Averages hide severe tail delays on critical alerts.

## 11. Monitoring Queues and Event Integrity

Queues hold alerts/events whenever downstream slows down. Track:

- Queue depth and oldest message age.
- Consumer lag and processing throughput.
- Retry counts and retry age.
- Dead-letter queue (DLQ) depth.
- Duplicate event rates.
- Missing sequence/correlation IDs.
- Poison messages and schema validation failures.
- Backpressure, partition imbalance, and quotas.

### 11.1. Queue Decision Table

| Observation | Action branch |
| --- | --- |
| Low queue, normal consumer lag | Monitor and continue |
| Growing queue, consumers active | Check throughput, downstream latency, and backpressure |
| Oldest message exceeds response objective | Escalate to queue owner; assess alert delivery impact |
| Sudden DLQ spike | Inspect schemas/poison events; retain sample evidence |
| Rising duplicate events | Check retries/idempotency; prevent duplicate pages/incidents |
| Empty queue while producers emit events | Check pipeline, partitions, consumers, and telemetry |
| Stale metrics | Keep `UNKNOWN`; inspect independent broker/consumer sources |

Never purge DLQs or wipe queues just to turn a dashboard green without approval, retention checks, and a replay/reconciliation plan.

## 12. Monitoring Webhooks and API Integrations

Webhooks/APIs fail across layers:

- DNS resolution.
- TLS/certificates.
- Authentication/authorization.
- Rate limiting/quotas.
- Request schemas.
- Endpoint timeouts.
- Downstream processing.
- Response acknowledgements.
- Retry exhaustion.

Log correlation IDs and idempotency keys per event. Retries require exponential backoff, jitter, retry budgets, and dead-letter policies. Never retry indefinitely, which causes storms or duplicate side effects.

### 12.1. Integration Test Matrix

| Test | Inject | Expected outcome |
| --- | --- | --- |
| API timeout | Delay test endpoint | Bounded retry; zero lost events |
| HTTP 401 | Invalid test token | Auth failure alert; no infinite retries |
| HTTP 403 | Permission denied | Escalate to access owner; retain audit |
| HTTP 429 | Rate limit | Backoff per policy and monitor backlog |
| HTTP 5xx | Downstream unavailable | Queue buffers events for controlled replay |
| Invalid schema | Missing payload field | DLQ, schema alert, never drop silently |
| Duplicate delivery | Send identical test event twice | Idempotent consumer, one logical incident |
| Out-of-order event | Reverse test event order | Timeline preserves source timestamps and sequences |

Run tests in approved sandboxes/staging. Never intentionally break production integrations.

## 13. Monitoring Identity, Secrets, and Certificates

Identity failures abruptly halt integrations:

- Expired OAuth client secrets.
- Wrong token audience/scope.
- Disabled service accounts.
- RBAC permission drift.
- Expiring certificates or invalid chains.
- Unsynchronized secret rotation between producer and consumer.
- IdP outages or unavailable SSO.

Monitor expirations ahead of policy thresholds, test permissions with synthetic identities lacking broad production privileges, and alert whenever rotation jobs fail. Never write secrets/tokens into logs or incident records.

### 13.1. Auth Troubleshooting Branch

- 401: verify token issuance, expiry, audience, and clocks; page identity owner.
- 403: verify RBAC/scopes and change history; never grant broad permissions "just to test."
- Certificate errors: check chain, expiry, and rotation status; use approved certificates.
- IdP unavailable: evaluate break-glass per policy if needed; log approvals/audits.
- Secret mismatch: halt rotation rollout and call secret owner; never paste secrets in chat.

## 14. Monitor the Monitor: Independent Observation

If the primary monitoring system breaks, it may fail to alert on its own outage. Deploy independent observers in separate failure domains:

- Canary runner decoupled from the alert router.
- Synthetic transactions targeting dedicated test receivers.
- External uptime checks for public control-plane endpoints if allowed.
- Audit logs/heartbeats scraped by a secondary monitoring stack.
- Scheduled test pages to sandbox receivers.
- Queue age measured independently via broker or consumers.
- Watchdogs checking last successful canary and alerting when overdue.

Independent observers must avoid sharing DNS, IdP, network paths, secret stores, or cloud regions with the primary stack whenever those dependencies are failure modes under watch. If all monitors share one control plane, they can go silent together.

### 14.1. Levels of Independence

| Level | Description | Example |
| --- | --- | --- |
| Same process | Health endpoint inside the service itself | Cannot detect worker deadlocks |
| Same cluster | Monitor in another pod/namespace in the same cluster | Cannot detect cluster/network outages |
| Separate failure domain | Monitor in a separate account/region/network | Detects control-plane or cluster outages |
| Human/manual | Manual call tree tests or verifications | Used when automation is unreliable |

No need to build a secondary monitor as complex as the full production stack if risks are low. Choose independence matching criticality and blast radius.

## 15. Alerting When the Alerting Path Itself Fails

Triggers can include:

- No canary success within the freshness window.
- Critical alert firing with no route/delivery receipt.
- Delivery latency exceeding response objectives.
- Primary/secondary schedule resolution failing.
- ACK event missing after test receiver confirms.
- Incident record create/update failures spiking.
- Webhook retries/DLQ exceeding thresholds.
- Expiring tokens/certificates or rising auth errors.
- Rising queue oldest age.
- Event sequence gaps or rising duplicates.

Every trigger needs a dedicated owner and escalation path. Alerts about the paging platform must never route solely through that same paging platform. Use approved independent monitoring/fallback channels.

## 16. Failure Mode Analysis and Decision Tree

```mermaid
flowchart TD
    A[Independent canary or pipeline alert] --> B{Canary valid and fresh?}
    B -- No --> C[Check canary runner/source]
    B -- Yes --> D{Alert evaluation/routing passed?}
    D -- No --> E[Alert pipeline tooling incident]
    D -- Yes --> F{Page delivered?}
    F -- No --> G[Paging/provider/schedule branch]
    F -- Yes --> H{ACK recorded?}
    H -- No --> I[No-ACK responder escalation]
    H -- Yes --> J{Responder engaged?}
    J -- No --> K[Ownership/handoff escalation]
    J -- Yes --> L{Chat and incident record updated?}
    L -- No --> M[Integration/record fallback]
    L -- Yes --> N[Automation path operational]
    E --> O[Assess manual fallback trigger]
    G --> O
    I --> O
    K --> O
    M --> O
    C --> P[Keep tooling state unknown]
```

Always separate pipeline failures from responder failures and service failures. Never page the entire organization when a route is unknown; use an escalation tree with clear owners and scopes.

## 17. When to Activate Manual Fallback

Manual fallbacks require explicit triggers. Examples:

- SEV-1/SEV-2 ongoing while the primary paging path cannot verify delivery.
- Critical alert lacks a delivery receipt within the approved response window.
- Schedule resolver fails to return primary/backup responders.
- Incident record/ChatOps is down and the team cannot record decisions/actions.
- Identity/provider outage strips automation permissions.
- Independent canary confirms orchestration path failure.
- Risk of silent failures without timely automation recovery within objectives.

Do not activate fallback solely for a minor dashboard warning if paging, ACKs, and incident records remain healthy. Fallback must fit the failure scope and be confirmed by the Incident Commander or policy authority.

### 17.1. Fallback Decision Table

| Condition | Action |
| --- | --- |
| Single integration fails, alternate paths remain healthy | Use working paths; open tooling workstream |
| Paging fails to deliver during critical service incident | Activate manual call tree over backup channel |
| ChatOps fails while bridge and records work | Spin up manual channel/summary per approved process |
| Incident record fails while chat/bridge work | Scribe uses a single controlled temporary log |
| IdP fails, on-call cannot log in | Break-glass per policy; record approvals and audits |
| Tooling fails without active service impact | Tooling incident; heighten independent monitoring and verify coverage |
| Current on-call responder unknown | Call duty manager/role-based escalation path |

## 18. Designing the Manual Fallback Plan

Fallbacks must be pre-designed and rehearsed—never improvised mid-incident.

### 18.1. Mandatory Components

1. Activation triggers and authority.
2. Approved out-of-band channels.
3. Role-based contact directory and schedule source.
4. Primary, secondary, and duty manager paths.
5. Incident ID and severity conventions.
6. Message templates and ACK semantics.
7. Temporary incident record and Scribe owner.
8. Decision/action log and UTC timestamps.
9. Approvals/dual control for high-risk actions.
10. Escalation when recipients do not respond.
11. Conditions to end fallback.
12. Switchback to automation and reconciliation process.

### 18.2. Fallback Flow

```mermaid
flowchart TD
    A[Automation path failure confirmed] --> B[IC or authority activates manual mode]
    B --> C[Assign manual coordinator and scribe]
    C --> D[Resolve primary role from protected directory]
    D --> E[Contact primary through approved out-of-band channel]
    E --> F{ACK within policy window?}
    F -- Yes --> G[Confirm engaged owner and next update]
    F -- No --> H[Contact secondary]
    H --> I{ACK?}
    I -- No --> J[Duty manager escalation]
    I -- Yes --> G
    G --> K[Open controlled incident record]
    K --> L[Run incident response with approval gates]
    L --> M[Automation restored and tested]
    M --> N[Reconcile events, decisions and actions]
    N --> O[IC approves return to normal mode]
```

### 18.3. Fallback Channels

Examples of channels requiring organizational approval:

- Corporate voice bridge independent of ChatOps.
- Protected on-call directory.
- Tested secondary paging provider.
- Approved emergency conference line.
- Restricted offline copy of runbooks and role contact references.
- Controlled temporary incident log with an assigned owner.

Never use personal chat accounts, consumer messaging apps, or phone numbers pulled from unverified sources.

## 19. Role-Based Contact Directory

Runbooks store role aliases, never personal contact details.

| Role reference | Used when | Resolution source |
| --- | --- | --- |
| `service-primary-oncall` | Service triage | Protected on-call schedule |
| `service-secondary-oncall` | Primary fails to ACK | Protected on-call schedule |
| `incident-duty-manager` | Escalation coverage | Duty rota |
| `incident-commander-pool` | Coordinate incident | IC schedule |
| `orchestration-platform-owner` | Paging/ChatOps/record failures | Platform duty directory |
| `identity-duty-owner` | SSO/token/RBAC issues | Identity on-call schedule |
| `observability-duty-owner` | Monitoring/canary failures | Observability rota |
| `security-incident-lead` | Security signals | Restricted security directory |
| `vendor-paging-support` | Notification provider outages | Approved vendor directory |

Directories require role IDs, scopes, primary/backup schedules, timezones, contact methods, authority, last verified date, and next review. Personal contacts are resolved only via protected systems under least privilege.

## 20. Manual Communication Protocol

Every manual page must contain:

- Incident ID and UTC timestamp.
- Service/environment and severity.
- Verified impact and unknowns.
- Why automation is untrusted.
- Requested receiving role.
- ACK instructions and policy response window.
- Next action and next update.
- Temporary record/bridge reference.

Template:

```text
MANUAL PAGE — INC-TRAINING-010
Time: 2026-12-01T11:45:00Z
Service: booking-api / production
Severity: SEV-2 (provisional)
Impact: checkout completion below approved threshold in region-a
Verified: alert fired; paging delivery receipt missing
Unknown: whether primary notification reached device
Requested role: booking-primary-oncall
Action: ACK through approved voice bridge and confirm engagement
Next update: 11:55 UTC
Record: temporary-incident-log/INC-TRAINING-010
```

ACKs must be confirmed via the defined method. "Message sent" is not an ACK; an ACK does not replace an engaged owner and first action.

## 21. Temporary Incident Record When Primary Systems Are Down

Temporary records must be governed just like primary records:

- One incident ID.
- One canonical temporary file/location.
- One Scribe/editor owner.
- Version or sequence numbers.
- UTC timestamps and actor roles.
- Facts, hypotheses, and unknowns separated.
- Decision IDs, authority, rationale, and review triggers.
- Action IDs, owners, ETAs, and acceptance criteria.
- Access-controlled evidence references.
- Handoffs and receiver ACKs.

Never store raw PII, secrets, or customer payloads in offline copies. Once systems recover, import sequentially while preserving provenance, versions, timestamps, and audit trails.

### 21.1. Temporary Record Skeleton

```yaml
incident_id: "INC-TRAINING-010"
mode: "manual-fallback"
started_at_utc: "2026-12-01T11:45:00Z"
activated_by_role: "incident-commander"
reason: "paging delivery cannot be verified"
severity: "SEV-2-provisional"
state: "investigating"
scribe_role: "incident-scribe"
canonical_temp_record: "restricted-fallback-log/INC-TRAINING-010"
channels:
  voice_bridge_ref: "approved-emergency-bridge"
  chat_fallback_ref: "approved-backup-channel"
verified_facts:
  - "critical alert fired"
  - "paging delivery receipt is missing"
unknowns:
  - "whether primary device received the notification"
decisions: []
actions: []
next_update_at_utc: "2026-12-01T11:55:00Z"
```

## 22. Approvals, Least Privilege, and Dual Control in Manual Mode

Manual fallback must never weaken security controls.

- Use authenticated identities and appropriate roles.
- Use break-glass strictly per policy with approver, scope, expiry, and audit.
- High-risk/destructive actions still require approval/dual control.
- Never share passwords/tokens over voice, SMS, or chat.
- Never record credentials in temporary logs.
- Never grant broad production permissions just for speed.
- If authority cannot be verified, stop the action and call the duty manager.
- Record every approval, actor role, timestamp, and action outcome.
- Revoke emergency access immediately once no longer needed.
- Verify audit trails once IdP/record systems recover.

If approval tooling is unavailable, use pre-approved emergency procedures. Never invent informal verbal approvals for high-risk actions.

## 23. Preventing Alert Storms and Handling Duplicates During Fallback Transitions

When automation flickers, one alert can be delivered repeatedly across multiple paths. Ensure:

- Consistent incident IDs/correlation IDs.
- Deduplication by defined fingerprint and time window.
- Recording route/source to separate duplicates from new incidents.
- A single role coordinating the canonical incident.
- Never creating a new incident simply because the same alert arrived via fallback channels.
- Updating the existing incident or opening a linked incident per policy if scope or impact expands.
- Preserving event audits; never deleting duplicate events to hide errors.
- Checking that suppression never hides new critical alerts.

Deduplication must never merge two independent incidents just because they share a service or alert name. Check cohorts, time windows, failure modes, and correlation.

## 24. When Automation Recovers

Do not switch back to normal mode simply because an API health endpoint returns 200.

Recovery gates:

1. Independent canary passes across alert evaluation, routing, test delivery, ACK, ChatOps, and records.
2. Queue backlogs are drained or have an approved handling plan.
3. DLQs are triaged; replays run strictly under approval and idempotency.
4. Schedule resolver returns accurate primary/secondary responders.
5. Auth/tokens/certificates are verified.
6. Incident record updates succeed without conflicts.
7. Audit events are complete with no unexplained sequence gaps.
8. Test pages do not reach real staff.
9. IC/platform owner approves returning to normal mode.
10. Manual coordinator announces mode transition and timestamp.

### 24.1. Post-Outage Reconciliation

Reconcile:

- Alert events fired during the automation outage.
- Alerts routed/delivered/ACKed via manual fallback.
- Manually created incident IDs.
- Decision/action records.
- Duplicate and missing events.
- Schedule/ownership changes.
- Approval/break-glass events.
- Queue/DLQ items and replay statuses.
- Communication updates and handoffs.

Keep links between temporary records and canonical records; never overwrite one side's audit trail with the other's.

## 25. Manual Fallback Readiness Checklist

- [ ] Activation triggers and authority exist.
- [ ] Independent evidence identifies automation failures.
- [ ] Protected role-based directory exists.
- [ ] Primary/secondary/duty manager schedules are verified.
- [ ] Out-of-band channels have been tested.
- [ ] Message/ACK templates are ready.
- [ ] Temporary record location has appropriate permissions.
- [ ] Scribe and backup manual coordinator roles exist.
- [ ] Approval/dual-control procedures exist.
- [ ] Stop/escalation conditions exist.
- [ ] Deduplication and incident ID rules exist.
- [ ] Recovery/reconciliation plan exists.
- [ ] Retention and access revocation processes exist.
- [ ] Rehearsed in a tabletop during the review cycle.

## 26. Lab A — Designing an Orchestration Health Dashboard

Select a hypothetical alerting/paging/incident management platform. Build a dashboard covering:

1. End-to-end canary success and last-success age.
2. Alert evaluation/routing success.
3. Page delivery latency and failures.
4. Schedule resolution coverage.
5. ACK ingestion and time-to-engage.
6. ChatOps/webhook/record API health.
7. Queue depth, oldest age, and DLQ.
8. Identity/token/certificate health.
9. Vendor dependency status.
10. Independent monitor state.

For each panel, document metric, source, freshness, threshold reference, owner, and action on anomaly. Never use PII or high-cardinality identifiers as metric labels.

## 27. Lab B — Building a Manual Fallback Call Tree

Using role references:

- `service-primary-oncall`
- `service-secondary-oncall`
- `incident-commander-pool`
- `incident-duty-manager`
- `orchestration-platform-owner`
- `observability-duty-owner`
- `security-incident-lead`

Design:

1. Manual mode activation triggers.
2. Calling order and ACK semantics.
3. Policy timeouts/escalations.
4. Out-of-band bridge.
5. Temporary record.
6. Approvals/dual control.
7. Handoff and ownership.
8. Conditions to exit manual mode.
9. Post-recovery reconciliation.

Do not include personal names, phone numbers, or emails in your submission.

## 28. Lab C — Testing an End-to-End Canary

In a sandbox:

- Create a test alert with a correlation ID.
- Route to a test receiver.
- Confirm delivery.
- ACK with a test identity.
- Confirm ACK event.
- Send a ChatOps test message.
- Create/update a test incident record.
- Reconcile latency and event sequence.
- Confirm tests never page real staff.
- Save results and error owners if any fail.

Test at minimum: pass, timeout, 401, 403, 429, 5xx, duplicate webhook, missing ACK, queue backlog, and record API failure.

## 29. Lab D — Tabletop When Orchestration Tooling Fails

### 29.1. Scenario

Checkout SEV-2 starts at 11:45 UTC. Alert evaluation detects an SLI breach, yet the paging provider returns no delivery receipt. The ChatOps bot fails to create a channel. The incident record API returns 503. A responder spots the alert on a dashboard without knowing who is on call.

### 29.2. Injects

| Time | Inject | Capability to demonstrate |
| --- | --- | --- |
| T+0 | Checkout SLI breach | Verify service impact independently |
| T+2 | Page delivery receipt missing | Identify paging path failure |
| T+4 | ChatOps webhook 5xx | Switch to approved backup channel |
| T+6 | Incident record API unavailable | Designate Scribe and temporary record |
| T+8 | Primary fails to ACK | Call secondary via role directory |
| T+10 | IdP token refresh fails | Evaluate break-glass policy |
| T+13 | Secondary ACKs over voice bridge | Confirm engaged owner |
| T+16 | DLQ grows | Page orchestration platform owner |
| T+20 | Service impact spreads to second region | Reassess severity, IC, and workstreams |
| T+25 | Paging API recovers but canary still fails | Remain in manual mode |
| T+30 | Canary passes, queue still backed up | Reconcile before switching modes |
| T+40 | Audit events reconciled | IC/platform owner approves return to normal |

### 29.3. Outputs

- Orchestration tooling incident record.
- Service incident record or linked incident reference.
- Manual fallback activation decision.
- Call tree/ACK timeline.
- Temporary decision/action log.
- Break-glass approval/audit reference if used.
- Queue/DLQ reconciliation plan.
- Recovery gates and return-to-normal decision.
- Action items with owners and acceptance criteria.

## 30. Metrics Evaluating Fallback and Orchestration Readiness

| Metric | Measurement | Meaning |
| --- | --- | --- |
| End-to-end canary success | Canaries completing full pipeline / valid runs | Full-path health |
| Silent failure detection time | Tool failure to independent detection | Monitor-the-monitor capability |
| Page delivery success | Delivery receipts / page requests | Notification quality |
| Schedule resolution success | Routes with valid primary/backup / total tested routes | Coverage |
| ACK ingestion latency | Responder ACK to stored event | ACK integrity |
| Time-to-engage | Page to first verified responder action | Actual response |
| Manual fallback activation time | Trigger to manual mode ready | Backup readiness |
| Manual fallback success | Exercises meeting objectives / total exercises | Response continuity |
| Reconciliation completeness | Reconciled events/decisions/actions / expected total | Recovery quality |
| Duplicate incident rate | Duplicate incidents during failover | Dedupe correctness |
| Break-glass audit completeness | Emergency accesses with approval/expiry/audit | Security control |
| Runbook freshness | Fallbacks reviewed/tested on schedule | Usability |

Never chase low time-to-ACK targets by accepting fake ACKs. Measure engagement and outcomes too.

## 31. Common Anti-Patterns

| Anti-pattern | Risk | Improvement |
| --- | --- | --- |
| Monitoring only HTTP 200 APIs | Misses downstream delivery failures | End-to-end canaries |
| Paging platform monitors only itself | Silent failures | Independent observers |
| No protected directory | Cannot find on-call responders | Role-based schedules/directories |
| Manual fallback lives in one person's head | Single-person dependency | Runbooks, backups, and tabletops |
| Fallback uses personal channels | Privacy/audit risks | Approved out-of-band channels |
| Dropping approvals when automation fails | Unauthorized actions | Dual control/break-glass policies |
| Treating ACK as engaged | Incident left unworked | Separate ACK from first action |
| Infinite webhook retries | Storms/duplicates | Bounded retries, DLQs, and idempotency |
| Purging DLQs to quiet alerts | Lost events/audits | Classify, approve replays, and reconcile |
| Switching back immediately on green API | Downstream pipeline may still fail | Full-chain canaries and recovery gates |
| Not reconciling manual events | Lost timelines/duplicate incidents | Reconcile by correlation ID |
| Tooling alerts routed through the broken tool | Nobody receives alerts | Independent escalation paths |

## 32. Deliverables and Rubric

### 32.1. Artifacts to Submit

1. Orchestration platform dependency map.
2. Tool health dashboard specification.
3. End-to-end canary design and test evidence.
4. Alert lifecycle/state model.
5. Failure-mode decision tree.
6. Manual fallback policy and activation criteria.
7. Role-based contact/call tree.
8. Temporary incident record template.
9. Approval/dual-control matrix.
10. Recovery/reconciliation checklist.
11. Tabletop timeline and findings.
12. Action register with owners, due dates, and acceptance criteria.

### 32.2. Rubric

| Competency | Weight | Passing bar |
| --- | ---: | --- |
| Dependency and monitoring | 20% | End-to-end signals and independent observer exist |
| Failure diagnosis | 15% | Separates tool, service, and responder failures |
| Manual fallback design | 20% | Triggers, call tree, records, and ACKs are clear |
| Security and governance | 15% | Least privilege, approvals, auditing, and retention |
| Recovery/reconciliation | 15% | Canaries, queues, events, and manual records reconciled |
| Exercise and improvement | 15% | Tabletop produces evidence, owners, and acceptance |

Mandatory conditions: never page real staff during canary tests; never store personal contacts/secrets in repos; never skip approvals; never return to normal mode until end-to-end canaries and reconciliation pass.

## 33. Troubleshooting

| Symptom | Possible cause | Action |
| --- | --- | --- |
| Alert firing but no page | Route miss, schedule gap, API/provider failure | Inspect state at each transition |
| Page delivered but no ACK | Device/client issue or non-responsive responder | No-ACK escalation per policy |
| ACK recorded but nobody working | Ambiguous ACK/engagement semantics | Confirm owner and first action |
| ChatOps fails to create channel | Token, permissions, API, or rate limit | Backup channel and integration owner |
| Incident record API failing | Storage, identity, or service outage | Controlled temporary record |
| Queue growing while API is green | Consumer/downstream bottleneck | Check lag, throughput, and DLQ |
| Canary passes yet on-call gets no page | Test route does not represent schedule | Test route classes and schedule boundaries |
| All monitors lose data simultaneously | Shared failure domain | Independent observer in separate failure domain |
| Manual fallback cannot resolve primary | Stale directory or schedule gap | Duty manager path and directory owner |
| Tool recovers yet records miss events | Manual events unreconciled | Cross-check correlation IDs and audit sequences |
| Duplicate incidents after failover | Inconsistent retry/dedupe keys | Merge/link per policy, preserve audits |
| Break-glass persists post-incident | Forgotten expiry/revocation | Revoke access and inspect audits |

## 34. Key Takeaways

Incident orchestration tooling is part of response capability and can itself become a source of failure. Monitor end-to-end from alert evaluation, routing, delivery, ACK, and engagement to ChatOps and incident records; track queues, webhooks, identities, secrets, schedules, and vendor dependencies. Use independent observers to catch silent failures. When automation cannot be trusted, activate manual fallback under approved triggers and authority, using role-based directories, out-of-band channels, and audited temporary records. Manual mode must still preserve least privilege, dual control, evidence handling, and ACK semantics. Once tooling recovers, re-run full-chain canaries, drain/reconcile queues, reconcile events/decisions/actions, and switch back to normal mode only after IC and platform owner confirmation. The goal is ensuring incident response continues smoothly even when orchestration tooling fails, while restoring automation without losing traces or creating duplicate actions.
