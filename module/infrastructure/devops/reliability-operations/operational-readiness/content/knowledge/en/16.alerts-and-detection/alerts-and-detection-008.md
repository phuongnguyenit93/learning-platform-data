# Testing the Alert Delivery Path to Actual Recipients

An alert rule can enter the `firing` state while on-call still receives nothing. Alerts can be misrouted to the wrong team, silenced, dropped by a broken notification provider integration, sent to an expired schedule, or resolved before the responder ever sees them. A single test email sent successfully from an admin account still fails to prove that production alerts traverse the real routing tree, use the right channel, and reach the person currently on shift.

Alert delivery path testing verifies the complete chain from the moment an alert condition arises until an actual recipient receives it, acknowledges it, and sees escalation behave per policy. Testing spans rule evaluation, alert routing, grouping/deduplication, contact points, notification providers, on-call schedules, acknowledgements, timeouts, escalation, and state tracking. The goal is to prove critical alerts reach accountable responders within required latency—and produce diagnostic evidence when any link fails.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, incident detection and notification are core pillars of pre-production operational readiness. The module focuses on ownership, SLIs/SLOs, capacity, alerting, runbooks, and incident response; ORR must confirm alerts are not merely defined in config, but reliably received and acted upon by accountable people. This lesson covers controlled end-to-end testing, measuring delivery timing, verifying escalation, and preserving handoff evidence.

## 1. Scope of the alert delivery path

A typical delivery pipeline includes:

```mermaid
flowchart TD
    A[Service telemetry] --> B[Alert rule evaluation]
    B --> C[Alert manager / event router]
    C --> D[Grouping, dedup, inhibition, silence]
    D --> E[Routing policy]
    E --> F[Contact point / notification integration]
    F --> G[Email, chat, SMS, push or paging provider]
    G --> H[Actual on-call recipient]
    H --> I[Acknowledge]
    I --> J[Incident / alert state update]
    I -->|No acknowledgement before timeout| K[Escalation policy]
    K --> L[Backup on-call / incident commander]
```

Any link can fail independently. A rule might evaluate accurately yet carry a wrong `team` label, sending the alert to an unmonitored queue; a contact point may be right yet hold an expired token; a provider may return success while the responder's phone or device is inactive; or an on-call schedule may omit a recent shift swap.

### 1.1. Distinguishing delivery states

| State | Meaning | Required evidence |
|---|---|---|
| Rule evaluated | Condition was evaluated | Evaluation result, query, and timestamp |
| Alert firing | Alert created or transitioned to firing | Alert ID/fingerprint and labels |
| Routed | Alert assigned to a route/receiver | Routing decision and receiver ID |
| Notification attempted | System initiated outbound notification | Attempt timestamp and provider request/reference |
| Provider accepted | Provider confirmed accepting the dispatch request | Provider response or delivery reference |
| Delivered | Channel/device confirmed delivery, if supported | Delivery receipt/status |
| Received | Actual recipient saw the notification | Confirmation from tester or test recipient |
| Acknowledged | Recipient accepted responsibility to handle | Acknowledgement event and actor |
| Escalated | Unacknowledged on time or higher authority needed | Escalation event and next recipient |
| Resolved/closed | Condition cleared and incident handled per process | Recovery evidence and closure record |

Never equate `provider accepted` with `delivered`, or `delivered` with `acknowledged`. A provider can accept a payload while a handset sits offline; a handset can ring while nobody claims ownership. Track exact states supported by your platform and pair them with explicit recipient confirmation during tests.

### 1.2. Define test boundaries

Tests must state clearly where they start and stop. Checking only rule firing skips notification delivery. Sending a direct test email skips routing. For Critical/High alerts, test through acknowledgement and policy-driven escalation.

Document any blind spots that cannot be observed automatically—such as providers lacking delivery receipts or read-tracking APIs. Capture manual recipient confirmation and actual observed timestamps.

## 2. Defining test objectives and pass/fail criteria

Before running tests, specify the questions to answer:

- Does the test condition generate the expected alert?
- Does the alert traverse the intended routing policy for its service, environment, and severity?
- Does the notification reach the intended contact point and active on-call responder?
- Does payload content provide enough context to identify the issue and open dashboards/runbooks?
- Can the recipient acknowledge via supported channels?
- If unacknowledged, does escalation reach the next responder on schedule?
- Does the resolved state propagate to connected tools?
- Are all timestamps and results traceable by ID?

### 2.1. Minimum pass/fail criteria

| Criterion | Pass when | Fail when |
|---|---|---|
| Rule | Test condition creates the right alert | Fails to fire, fires wrong rule, or emits wrong labels |
| Routing | Alert reaches intended receiver/team | Wrong team, unowned default route, or unexpected drop |
| Delivery | Tester receives notification on expected channel within SLA | Not received, delivered late, or provider errors |
| Content | Service, severity, scope, summary, and links are accurate | Missing context, wrong environment, or inaccessible links |
| Acknowledgement | Ack records with accurate actor and timestamp | Recipient cannot ack or state fails to sync |
| Escalation | When unacked, next recipient gets the alert | Fails to escalate, escalates to wrong group, or misses deadline |
| Resolution | Resolved state syncs and incident closes per criteria | Alert stays active, duplicates fire, or closes prematurely |
| Audit | Logs/events reconstruct the entire delivery chain | Missing timestamps, IDs, routing decisions, or provider outcomes |

### 2.2. Setting latency targets

Define separate elapsed-time milestones:

- `T_detect`: test condition start to alert creation.
- `T_route`: alert creation to routing decision.
- `T_notify`: successful route to provider API call.
- `T_deliver`: dispatch to provider delivery receipt or recipient confirmation.
- `T_ack`: receipt to recorded acknowledgement.
- `T_escalate`: acknowledgement timeout to next-tier notification.

End-to-end delivery time can be measured from test event creation to recipient confirmation. Never sum overlapping intervals; preserve raw timestamps for accurate calculation. Targets must match severity and internal policies rather than forcing one SLA onto every alert.

## 3. Preparing safe tests

Testing notifications risks waking real staff or triggering false incidents. Design tests to exercise real delivery paths without disrupting production operations.

### 3.1. Choosing test types

| Test type | Execution | What it proves |
|---|---|---|
| Unit/rule test | Validate expressions and labels using fixtures or test rules | Rule logic and alert content |
| Routing test | Inject test alert into router with representative labels | Routes, grouping, inhibition, and receivers |
| Integration test | Exercise contact points or providers in a test environment | Credentials, endpoints, and provider integration |
| End-to-end test | Fire test alert through pipeline to a test recipient and ack | Full chain from rule to recipient |
| On-call drill | Executed in an agreed window with real responders | Real schedules, devices, acks, escalation, and handoffs |

Unit and routing tests run quickly with minimal blast radius, yet cannot replace end-to-end tests. On-call drills provide strong proof of real-world readiness, provided they are scheduled and announced under organizational procedures.

### 3.2. Clear test identities and test alerts

Use unmistakable alert names or labels, for instance:

- `AlertDeliveryPathTest`.
- Unique `test_run_id`.
- `environment=test` or an approved test scope.
- `severity=test` if routing policies include a dedicated test branch.
- `service` and `team` pointing to the target service/route under test.

When testing live production routes, tag test alerts explicitly and route only to consenting test recipients/on-call participants. Never fake a live Critical outage or inject corrupted metrics that skew dashboards and SLOs.

### 3.3. Coordinating with recipients

Before an on-call drill, confirm:

- Date, time, and test window.
- Participating primary and backup recipients.
- Notification channels under test.
- Test alert content and distinguishing markers.
- Coordinator and timekeeper roles.
- Abort conditions if a real notification or real incident begins.
- Wrap-up steps confirming all test alerts are resolved.

Never blast unannounced test pages to an entire rotation. Prefer test schedules or dedicated test contact points; when validating live production schedules, restrict recipients and timing under explicit approval.

### 3.4. Protecting environments and data

- Never include personal data, payment details, or secrets in test payloads.
- Avoid creating real business transactions solely to test notifications.
- Use test tenants, synthetic events, or safe alert generators.
- Tag tests so dashboards and incident reports exclude them from real outages.
- Ensure test labels do not accidentally bypass routing logic under test.
- Clean up and resolve test alerts promptly afterward.

## 4. Verifying on-call schedules and actual recipients

Routing to a team name does not prove an active responder is on duty. Inspect the active schedule at test time and verify shift-swap behavior.

### 4.1. Auditing on-call schedules

Verify:

- Current primary on-call and effective shift boundaries.
- Backup/escalation recipients.
- Time zones, weekends, holidays, and rotation handoffs.
- Active overrides or temporary substitutions.
- Zero coverage gaps between shifts.
- Current, verified contact details and registered devices.
- Accurate team/service mapping matching alert labels.

Never copy personal phone numbers or private addresses into documentation. Manage schedules inside access-controlled, audited tools; alerts simply reference the team or schedule ID.

### 4.2. Confirming the right recipient

During an on-call drill, participants confirm:

- Notification arrived on the intended device, account, or channel.
- Alert ID and `test_run_id` match the active test.
- Message displays completely without truncating severity or critical links.
- Responder clearly recognizes it as a test rather than a live incident.
- Acknowledgement records under the responder's actual identity.

If shifts rotate mid-test, record who held the shift when routing occurred. Never infer the recipient retroactively from the schedule after testing ends.

### 4.3. Checking notification channels

For every channel defined in policy, verify:

- Email: accurate group/contact address, bypasses spam/quarantine, links open cleanly.
- Chat: bot/integration holds permission to post in the target channel without policy blocks.
- Paging/mobile push: device registration active, notification permissions enabled, Do-Not-Disturb overrides aligned to urgency.
- SMS/voice: carrier/provider, destination format, regional compliance, delivery receipts checked if supported.
- Incident management tool: alert opens or updates an incident with right service, severity, and owner.

Do not assume every organization uses all channels. Test only the channels mandated by policy for each severity tier.

## 5. Testing routing policies

Routing relies on labels like `service`, `team`, `environment`, `severity`, or alert class. A missing or misspelled label can dump alerts into default queues.

### 5.1. Building a routing test matrix

| Test case | Input labels | Expected recipient |
|---|---|---|
| Production critical | `environment=production`, `severity=critical`, `team=orders` | Orders primary on-call and incident path per policy |
| Production high | `environment=production`, `severity=high`, `team=orders` | Orders on-call |
| Dependency-owned | `dependency=database`, `team=orders` | Orders on-call and database owner per policy |
| Non-production | `environment=staging` | Staging/test channel; never pages production |
| Unknown team | Invalid team label | Owned default route or explicit rejection per policy |
| Missing severity | Severity omitted | Safe default handling; never silently dropped |
| Test alert | `test_run_id` and test marker | Agreed test recipient or route |

The matrix must mirror live policies. Test both valid cases and malformed inputs rather than checking only one cleanly labeled sample alert.

### 5.2. Checking route precedence and fallbacks

Verify:

- Whether specific routes evaluate before or after defaults per platform semantics.
- Matcher syntax, data types, and exact label names.
- Whether alerts match multiple routes (`continue`) or stop at the first match.
- Whether fallbacks reach an owner able to triage.
- Whether missing receivers or provider failures trigger retries or backups.
- Whether silences or inhibitions drop alerts unexpectedly.

Fallbacks should not dump unowned alerts into crowded chat rooms lacking accountability. When routing fails, emit a dedicated routing/delivery pipeline alert for operations teams.

### 5.3. Grouping and deduplication

Send multiple alerts sharing a fingerprint to confirm grouping/deduplication works. Verify new alerts append to existing notification groups rather than spawning duplicates, while alerts needing separate owners or actions remain distinct.

For Critical or correctness alerts, confirm grouping never strips actionable details. Test alert resolution followed by re-firing to verify notification updates properly.

### 5.4. Silences and inhibition

Confirm test alerts are not suppressed unexpectedly. When testing silence/inhibition behavior explicitly, scope tests narrowly and confirm:

- Which rule suppresses the alert.
- Silence reason, owner, and expiration.
- Which alerts still pass through.
- Notification resumes once the silence expires.
- Critical symptom, security, or correctness alerts stay visible.

Never alter or delete live production silences just to pass a test without change approval.

## 6. Testing notification providers and integrations

Once routing selects a contact point, notifications must pass through external or internal providers reliably.

### 6.1. Verifying credentials and integration permissions

- API tokens, webhook secrets, or OAuth credentials remain valid.
- Credentials follow least-privilege scopes.
- Bots/apps hold permission to post in target workspaces/channels.
- Secret rotation updates integrations without leaving stale credentials cached.
- TLS certificates, egress allowlists, and DNS resolve cleanly.
- Provider quotas/rate limits accommodate incident alert bursts.
- Expiring credentials have alert owners and rotation procedures.

Never print credentials or secrets into test logs. Log only check status, secret version/reference, and masked errors.

### 6.2. Handling provider failures

Test or tabletop scenarios:

- Provider timeouts or HTTP 5xx errors.
- Provider rate limiting / HTTP 429.
- Unreachable webhook endpoints.
- Expired or revoked tokens.
- DNS/TLS failures.
- Provider accepts request yet delivery receipt never arrives.
- Notification delivers yet acknowledgement callback fails.

Verify retries use backoff with jitter, enforce bounded attempt limits, and avoid triggering notification storms. When a primary provider fails, backup channels must engage per policy with audit logs recording fallback delivery.

### 6.3. Idempotency and duplicate delivery

Providers or webhooks can redeliver callbacks. Receiving tools must handle duplicates safely via notification IDs, event IDs, or idempotency keys to avoid creating duplicate incidents or ack records.

When critical alerts dispatch across multiple redundant channels, distinguish intentional multi-channel redundancy from accidental duplicates. Include identical alert IDs across channels so responders recognize they belong to one incident.

## 7. Testing acknowledgement

Receiving a message is only half the test. Verify responders can claim ownership and synchronize state across tools.

### 7.1. Acknowledgement channels

Test configured ack paths:

- Acknowledge button in paging/incident apps.
- Chat integration commands or interactive buttons.
- Authenticated ack links inside notifications.
- Alertmanager UI if designated as an official workflow.

Confirm ack actions enforce authentication, block unauthorized users from acknowledging for other teams, and preserve alert history.

### 7.2. Fields to record

- Alert/incident ID.
- Acknowledging user and team.
- Timestamp.
- Ack channel used.
- State before and after ack.
- Correlation / `test_run_id`.

Verify ack events appear in the incident tool or alert manager—do not assume clicking a UI button succeeded. If ack succeeds in one tool yet fails to sync back, log an integration defect.

### 7.3. Testing acknowledgement timeouts

Verify when timeout clocks start, whether opening a notification pauses timers or only full ack does, and how resolving an alert mid-countdown behaves. Resolved notifications must stop escalating as active incidents unless policy dictates sending closure notices.

## 8. Testing escalation

Escalation ensures alerts are never abandoned when primary responders miss pages or additional authority is needed.

### 8.1. Escalation paths

A policy typically steps through:

1. Notify primary on-call.
2. If unacked within the window, notify backup on-call.
3. If still unacked or impact widens, engage service owner / incident commander.
4. If dependencies or business lines are hit, notify respective owners.

Timers and tiers must reflect severity and organizational policy rather than applying one generic timeout everywhere.

### 8.2. Testing unacknowledged alerts

Within an agreed test window:

1. Trigger a test alert along the routing path.
2. Confirm primary receives the notification.
3. Intentionally withhold acknowledgement for the defined test window.
4. Observe the escalation event and notification reaching backup.
5. Verify backup receives accurate alert ID, context, and links.
6. Acknowledge as backup and verify state updates.
7. Confirm escalation stops or advances per policy.
8. Resolve the test alert and confirm no stray notifications persist.

Never ignore a real production alert to test escalation. Use tagged test alerts with consenting participants.

### 8.3. Testing unavailable recipients

Test scenarios where primary schedules are empty, contact points fail, or assigned responders left the team. Systems must fall back deterministically and raise an alert about the broken config—never silently drop notifications on empty recipient lookups.

## 9. Checking notification content and links

Notifications must tell responders what is happening without forcing them to open multiple tools first.

Verify:

- Accurate alert name/ID and severity.
- Accurate service, environment, region, and operation.
- Symptom-oriented summary without unverified root-cause guesses.
- Observed values, thresholds, evaluation windows, and units clearly stated.
- Dashboard links open pre-filtered with appropriate time ranges.
- Runbook links open the right guide with accessible permissions.
- Release/config revisions or dependency context included where helpful.
- Prominent test marker preventing confusion with live outages.
- Zero tokens, secrets, user IDs, or sensitive payloads exposed.

Inspect notifications on small mobile screens to check for truncation. Place critical fields—severity, service, and test marker—at the very top.

## 10. Measuring delivery timing and reliability

A test can succeed yet arrive too slowly for operational SLAs. Capture timestamps at every hop.

| Stage | Start timestamp | End timestamp | Metric |
|---|---|---|---|
| Detection | Test condition start | Alert created | Detection latency |
| Routing | Alert created | Receiver selected | Routing latency |
| Provider | Notification queued | Provider accepted | Provider submission latency |
| Delivery | Provider accepted | Delivery receipt / recipient received | Delivery latency |
| Acknowledgement | Recipient received | Ack recorded | Acknowledgement latency |
| Escalation | Ack timeout reached | Backup notified | Escalation latency |

Aggregate metrics:

\[
Delivery\ success\ rate=\frac{Successful\ end\text{-}to\text{-}end\ tests}{Total\ valid\ end\text{-}to\text{-}end\ tests}\times100\%
\]

\[
P95\ delivery\ latency=P95(T_{recipient\ received}-T_{alert\ created})
\]

Include only valid tests per defined criteria. Deliberately aborted tests, unavailable test participants, or broken test environments must be classified separately rather than silently dropped from reports.

### 10.1. Tracking reliability per channel

Break down results across email, chat, push, SMS/voice, and incident platforms. One channel may pass while another fails. When policy demands both an urgent channel and a fallback channel, prove both work independently as designed.

### 10.2. Avoid measuring across unsynchronized clocks

Clocks on alert managers, providers, and user handsets can drift. Prefer NTP-synchronized server-side timestamps; when relying on manual recipient confirmations, record the measurement method and uncertainty bounds. Never declare a few-second SLA breach without checking clock skew first.

## 11. Testing pipeline failure modes

Beyond the happy path, verify common failure scenarios:

| Scenario | Expected outcome |
|---|---|
| Wrong/missing team label | Owned fallback or routing error detected; alert is never lost |
| Empty on-call schedule | Escalation/default owner activates with audit trail |
| Primary fails to ack | Backup notified promptly on timeout |
| Provider timeout/5xx | Bounded retries, pending state, and fallback if configured |
| Provider rate limit | Backoff, queuing, and delivery backlog alerted |
| Expired credentials | Integration failure flagged; zero secrets logged |
| Duplicate webhook callbacks | Deduplication prevents duplicate incidents/acks |
| Grouped alerts | Group message keeps service, severity, and counts/sources clear |
| Silenced/inhibited alerts | Reason and scope traceable; critical alerts stay protected per policy |
| Resolved before send | No unnecessary paging; states stay synced |
| Shift handoff mid-flight | Notification routes to active responder per defined semantics |
| Channel unavailable | Fallback channel or escalation engages |

You do not have to break production to test every case. Combine unit/integration tests, provider sandboxes, scoped fault injection, and tabletop exercises for branches impossible to automate safely.

## 12. Observing the alert delivery pipeline itself

The alerting pipeline is a production service requiring its own monitoring. When it fails, teams lose visibility into outages elsewhere.

Metrics to watch:

- Alert rule evaluation errors and evaluation lag.
- Firing, pending, resolved, and dropped alert counts.
- Routing failures and unmatched receiver counts.
- Notification queue depth and oldest pending message age.
- Provider request successes, errors, timeouts, and rate limits.
- Retry counts and fallback channel activations.
- Delivery receipt rates where supported.
- Acknowledgement latency and unacknowledged alert ages.
- Escalation successes/failures.
- Integration credential expirations and webhook health.

The alert delivery pipeline requires its own owner, dashboard, and runbook. Include an independent way to detect when the alerting system cannot send alerts about itself—using external synthetic probes, out-of-band health checks, or periodic checks to a test endpoint/recipient.

### 12.1. Synthetic delivery probes

A synthetic probe periodically emits a test alert through the pipeline and verifies receipt at a test endpoint or inbox. Probes must remain distinct from real incidents, run on bounded schedules with timeouts, and never wake the full on-call rotation outside scheduled drills.

When a probe fails, route the pipeline-failure alert over a channel independent of the pipeline under test. If both share one provider, that provider's outage blinds both; isolate failure domains and configure independent fallbacks.

## 13. Runbook when alerts fail to reach recipients

When notifications fail to arrive, step through each link in order:

1. Gather alert ID, fingerprint, `test_run_id`, and timestamps.
2. Confirm the rule evaluated and transitioned to `firing`.
3. Inspect labels, annotations, and routing decisions.
4. Check grouping, deduplication, inhibition, and silences.
5. Verify the selected receiver/contact point.
6. Inspect notification queues, retries, and provider responses.
7. Check credentials, webhook URLs, DNS/TLS, and provider quotas.
8. Verify the on-call schedule and active responder at firing time.
9. Check delivery receipts or contact test recipients per procedure.
10. Inspect acknowledgement callbacks and escalation states.
11. If the primary path is broken, use approved fallback channels for live incidents.
12. Document the failing link, affected alerts, mitigations, and owners.

### 13.1. Never depend on the broken channel

If chat is your only channel and chat goes down, do not rely on chat to announce delivery failures. Runbooks must name independent backup paths—such as paging providers, phone trees, or approved out-of-band procedures.

### 13.2. Preserving evidence

Retain masked alert payloads, routing traces, provider request IDs, response codes, retry histories, schedule snapshots, and acknowledgement events. Never save API tokens or secrets. Keep enough evidence to separate rule, route, provider, recipient, and callback faults.

## 14. Sample end-to-end test plan

Test plans require clear goals, scope, participants, timing, expected results, and cleanup steps.

```yaml
alert_delivery_test:
  test_run_id: "ADT-2026-001"
  purpose: "Verify production alert route reaches the scheduled test on-call recipient"
  environment: "approved-test-scope"
  alert:
    name: AlertDeliveryPathTest
    severity: test
    service: order-api
    team: order-platform
    marker: true
  recipients:
    primary: "[test recipient or approved on-call participant]"
    backup: "[approved backup participant]"
  channels:
    - "[configured primary channel]"
    - "[configured fallback channel]"
  expected:
    route: "order-platform test route"
    delivery_deadline: "[approved duration]"
    acknowledgement_deadline: "[approved duration]"
    escalation_target: "[approved backup target]"
  checks:
    - rule_fires
    - correct_receiver_selected
    - recipient_confirms_receipt
    - dashboard_and_runbook_accessible
    - acknowledgement_recorded
    - escalation_works_when_unacknowledged
    - resolved_state_propagates
  safety:
    coordinated_test_window: true
    stop_if_real_incident_starts: true
    no_sensitive_payload: true
  evidence:
    alert_id: null
    provider_reference: null
    received_at: null
    acknowledged_at: null
    escalation_at: null
    result: NOT_STARTED
```

Values above are placeholders. Never store personal contact info or secrets in test plan files; reference managed schedules and access systems instead.

## 15. Sample test report

Record outcomes step by step after execution:

| Field | What to record |
|---|---|
| Test run ID | Unique identifier |
| Date/time | Timestamp and time zone |
| Scope | Environment, service, route, and channel |
| Recipient | Team/schedule reference and confirming participant per policy |
| Alert ID | Actual ID/fingerprint |
| Routing result | Selected receiver and matched rule |
| Provider result | Attempts, responses, and masked delivery references |
| Received time | Timestamp confirmed by recipient |
| Ack result | Actor, channel, and timestamp |
| Escalation result | Next recipient and timestamp, or N/A per test case |
| Resolution | Test alert/incident resolved and cleanup finished |
| Outcome | `PASS` / `FAIL` / `PARTIAL` and rationale |
| Action items | Owners, deadlines, and ticket links |

Never mark `PASS` merely because a provider returned HTTP 200. When testing end-to-end delivery to real responders, require receipts or human confirmation. If one hop cannot be verified, mark `PARTIAL` and note the limitation.

## 16. Example drill for a Critical alert

Suppose the order service has a Critical alert for confirmed transaction integrity errors, and the team wants to test primary on-call, backup, and incident commander paths.

1. The coordinator schedules a test window and confirms primary/backup participation.
2. Emit a test alert tagged with `test_run_id`, routed through the Critical policy to consenting test recipients.
3. Confirm rule firing and routing decision.
4. Primary confirms receipt on their physical device and acknowledges.
5. Verify the incident tool logged actor, alert ID, and timestamp.
6. Resolve the test alert and confirm no pending escalation fires.
7. Run a second test where primary withholds acknowledgement for the drill timeout.
8. Confirm backup receives the alert and acknowledges.
9. If policy requires, verify escalation to the incident commander using a test recipient.
10. End the drill, confirm all test alerts resolved, remove temporary overrides/silences, and return schedules to normal.

Using consenting test recipients validates live delivery without waking uninvolved staff. When verifying active production schedules, coordinate directly with scheduled responders beforehand under approved procedures.

## 17. Change management and re-testing

Delivery paths break when team ownership, schedules, providers, tokens, routing labels, or channels change. Re-test whenever:

- Adding a new service or alert severity tier.
- Changing owning teams or escalation policies.
- Updating on-call schedule integrations.
- Rotating API tokens, webhook secrets, or OAuth credentials.
- Changing contact points, providers, or notification channels.
- Editing grouping, inhibition, silences, or default routes.
- Migrating alert managers or incident management tools.
- Modifying acknowledgement or resolution sync logic.

Minor text updates that leave routing untouched may only need unit/routing checks. Changes to providers, recipients, or escalations demand integration or end-to-end re-tests. Define clear rules specifying which changes trigger full drills.

## 18. ORR checklist

Reviewers must confirm:

1. Alert rules and routing policies generate test alerts with accurate labels.
2. Alerts route to the right team/contact point by service and severity.
3. On-call schedules, primary, backup, and escalation targets are active and valid.
4. Notification provider credentials, permissions, quotas, and endpoints are verified.
5. Real recipients confirm delivery within target latency.
6. Content carries accurate alert ID, severity, service, scope, dashboard, and runbook links.
7. Recipients can acknowledge and acknowledgements record under the right actor.
8. No-ack tests prove escalation reaches subsequent recipients.
9. Grouping, deduplication, inhibition, and silences preserve critical alerts per policy.
10. Provider failures, unavailable recipients, and fallbacks are tested or rehearsed.
11. The alert delivery pipeline has its own metrics, dashboards, owner, and runbook.
12. Test alerts carry clear markers, omit sensitive data, and are cleaned up afterward.
13. Test reports capture timestamps, routing decisions, receipts, acks, escalations, and action items.
14. Re-test triggers exist for owner, schedule, credential, provider, and routing changes.

Release-blocking gaps include: Critical/High alerts lacking real recipients; unverified schedules or escalations; provider integrations lacking fallbacks; unrecorded acknowledgements; or missing end-to-end evidence. Exceptions require authorized risk acceptance, mitigations, and deadlines.

## 19. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only rule firing | Misses routing/provider/recipient failures | Test full pipeline through actual recipients |
| Sending direct emails instead of end-to-end tests | Bypasses routing and schedules | Fire test alerts through live pipeline to test recipients |
| Trusting provider HTTP 200 blindly | Unclear if devices/responders received anything | Verify delivery receipts or manual confirmation |
| Ignoring on-call schedule state | Alerts page departed staff or empty shifts | Verify primary/backup at test time |
| Skipping acknowledgement tests | Alerts arrive yet nobody claims ownership | Verify ack events and actors |
| Skipping no-ack escalation tests | Incidents sit abandoned | Rehearse unacknowledged timeouts with consenting participants |
| Test alerts caught by silences | False confidence in delivery | Inspect silences/inhibition and routing traces |
| Unannounced tests waking everyone | Disrupts shifts and erodes trust | Use scheduled windows, markers, and scoped recipients |
| No independent fallback channel | Provider outage kills all notifications | Provision channels outside primary failure domain |
| Forgetting to resolve/clean up tests | Fake alerts linger or escalate | Enforce cleanup and final state checks |
| Omitting per-hop timestamps | Cannot measure delivery latency | Record event times, provider IDs, and ack timestamps |

## 20. Completion criteria

The alert delivery path is ORR-ready when:

1. Test scope covers rules, routing, providers, recipients, acknowledgements, and severity-based escalation.
2. Test alerts carry dedicated markers/IDs, run safely, and expose zero sensitive data.
3. Routing matrices test happy paths, missing labels, unknown teams, and non-production routes.
4. On-call schedules and real recipients are verified at test execution time.
5. Provider delivery carries evidence with explicit notes on receipt limitations.
6. Real recipients acknowledge and states sync across tools.
7. No-ack tests prove escalation/fallbacks fire on time.
8. Notifications contain accurate content and working dashboard/runbook links.
9. Monitoring observes the alert delivery pipeline itself and alerts across independent failure domains.
10. Test reports document timestamps, routing choices, provider responses, receipts, acks, escalations, and follow-up actions.
11. Test alerts are resolved/cleaned up with no leftover overrides or silences.
12. Re-test triggers govern future delivery-path changes.

Testing straight through to actual recipients proves alerts traverse every technical and human link to reach accountable responders. Delivery, acknowledgement, and escalation evidence gives ORR concrete proof of production detection readiness rather than relying on saved config files alone.
