# Communicating Recovery Status Along with Remaining Limitations

> **Chapter:** Service Recovery  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening Scenario.** A payment provider announces its incident is resolved. The organization's API dashboard turns green, timeouts drop, and new transactions begin succeeding. Operations sends an update stating "Service is fully restored." Yet several merchants remain quota-throttled; outage-window transactions remain in UNKNOWN state; callback queues hold backlogs; one region runs at reduced concurrency; and one telemetry source has not updated. Customers read "recovered," yet still hit errors or missing transaction statuses.

Responsible recovery communication must answer: **what recovered, which scope was verified, what remains restricted, which work/data remains pending, what users should do, and when the next update arrives**. Vendor status banners, dashboard colors, or single health checks never justify declaring every journey back to normal.

In DEVOPS_INCIDENT_MANAGEMENT, recovery spans verification from technical layers through user outcomes and data integrity. Updates must track reality across mitigation, partial recovery, monitoring, and closeout—remaining clear, honest, timestamped, scoped, and owned, without hiding limits or promising unverified ETAs.

**Learning Outcomes:** After this lesson, learners can:

1. Distinguish mitigated, partially recovered, recovered, monitoring, and closed.
2. Describe recovery by service, region, tenant, operation, and cohort.
3. Separate technical recovery, user journey recovery, business/data recovery, and backlog recovery.
4. Clearly state residual limitations, workarounds, degraded modes, and remaining risks.
5. Support status declarations using recovery gates and concrete evidence.
6. Communicate pending/UNKNOWNs, duplicate risks, callbacks, and backlogs.
7. Tailor updates appropriately for engineering, management, customers, and vendors.
8. Give user guidance that avoids creating extra side effects.
9. Manage ETAs, uncertainty, cadence, and event-driven updates.
10. Distinguish service restored from incident closed.
11. Issue timely updates when scope shifts or symptoms recur.
12. Maintain ownership, decision logs, handoffs, and post-incident follow-ups.

## 1. "Recovered" Needs a Concrete Meaning

The word "recovered" gets overloaded for very different states:

- A vendor reported its component operational;
- Connectivity from one service succeeded;
- New requests began completing;
- One cohort or region recovered;
- All user journeys returned to SLO;
- Backlogs and legacy transactions finished processing;
- Workarounds were removed;
- The incident closed per policy.

These are not synonymous. Every update must state which layer it describes.

### 1.1. Statuses That Must Be Distinguished

| Status | Meaning | What Can Be Communicated |
| --- | --- | --- |
| **Investigating** | Determining scope and root cause | Known impact and active checks |
| **Mitigated** | Controls reduced impact or stopped spread | Which impact fell and constraints introduced by mitigation |
| **Partially recovered** | Part of service/cohort/operations works again | Recovered scope versus still-degraded portions |
| **Recovered, monitoring** | Recovery gates pass within declared scope; watching stability | Verified scope, monitoring window, and residual limitations |
| **Closed** | Policy incident-closure criteria met | Final outcomes, remaining follow-up work, and support channels |

### 1.2. Mitigated Does Not Equal Recovered

For instance, throttling retries lowers 5xx errors while also cutting throughput. That mitigation helps, yet the service still cannot absorb normal demand.

### 1.3. Recovered Does Not Equal Closed

User journeys may recover while reconciliations, callbacks, backlogs, customer support, or postmortems continue. Incidents may move to monitoring or close per policy, provided residual work retains owners and deadlines.

### 1.4. "Fully Recovered" Is a Conditional Claim

Use it only once scope is defined, relevant recovery gates pass, telemetry is trustworthy, and major limitations are resolved or disclosed. If any cohort, operation, or data path remains unverified, state that explicitly.

~~~mermaid
flowchart TD
    A["Investigating"] --> B["Mitigated"]
    B --> C["Partially recovered"]
    C --> D{"Recovery gates pass for stated scope?"}
    D -->|"No"| E["Hold safe mode / investigate"]
    E --> C
    D -->|"Yes"| F["Recovered, monitoring"]
    F --> G{"Stable through required window?"}
    G -->|"No"| E
    G -->|"Yes"| H["Close when incident criteria pass"]
    H --> I["Residual work tracked separately"]
~~~

This diagram illustrates a common progression. Incidents can move straight from mitigation to monitoring if gates pass; status labels and transition authority follow incident policy.

## 2. Recovery Has Multiple Dimensions

A service can look healthy at the infrastructure layer while failing user journeys. Evaluate across these dimensions:

| Recovery Dimension | Question to Verify | Example Evidence |
| --- | --- | --- |
| **Dependency / provider** | Did vendor restore the specific account/region/endpoint? | Vendor status, case updates, quotas, provider references |
| **Connectivity** | Are DNS, routing, TLS, and connection pools stable? | Resolve/connect/handshake metrics |
| **Application** | Is the service handling new requests properly? | Error rates, latency, saturation, synthetics |
| **User journey** | Are users finishing tasks on time? | RUM, on-time completion, customer reports |
| **Business / data** | Are transaction/data states consistent? | Ledgers, status queries, reconciliations |
| **Backlog / work queue** | Is queued work draining per policy? | Queue age, throughput, DLQs, expiry |
| **Operations** | Are on-call, alerting, capacity, and support normalized? | Alert states, staffing, vendor support |
| **Observability** | Is telemetry fresh and representative? | Freshness, coverage, sample counts |

### 2.1. Never Substitute One Health Check for Full Recovery

HTTP 200, `SELECT 1`, closed circuit breakers, or green vendor banners check only slices. Match evidence to actual journeys and failure modes.

### 2.2. Track Logical Operations

One logical payment or booking operation can emit many attempts. Report business outcomes per logical operation—never declare completion rates from successful attempt counts.

### 2.3. Assess by Cohort

Slice by region, tenant/merchant, operation type, app/client version, or dependency endpoint as needed. One recovered cohort never proves all cohorts recovered.

## 3. State the Recovered Scope Explicitly

Every recovery notice needs concrete scope:

- Service / component;
- Environment;
- Region / zone / POP;
- Tenant / merchant / account cohort;
- Operation / endpoint;
- Observed time window;
- Unverified segments.

### 3.1. Example of Strong Scope Framing

"New payment authorizations recovered for merchant cohort M1 in region A across a 30-minute observation window. Refunds and captures were outside this verification check. Merchant cohort M2 remains quota-throttled and continues operating in degraded mode."

### 3.2. Avoid Global Claims from Small Samples

Never write "all payments are back to normal" after testing one merchant, one region, or a handful of synthetic probes.

### 3.3. Disclose Unobserved Areas

If region B telemetry is stale, state that region B lacks sufficient data to confirm. Never treat missing data as evidence of zero errors.

## 4. What Are Residual Limitations?

Residual limitations are remaining constraints after mitigation or partial recovery. They can impact availability, user experience, data, or operations.

### 4.1. Common Limitation Categories

- **Reduced capacity:** concurrency, QPS, or throughput remains capped;
- **Partial functionality:** specific operations or features remain disabled;
- **Restricted cohort:** a region, tenant, or merchant stays in degraded mode;
- **Workaround active:** fallbacks, routing overrides, or manual steps remain live;
- **Backlog pending:** queues, jobs, or callbacks await processing;
- **Data reconciliation:** UNKNOWN operations or records need verification;
- **Vendor dependency:** upstream quotas, support, or capacity remain unstable;
- **Observability gap:** a telemetry source lacks freshness or coverage;
- **Operational constraint:** manual monitoring, extra on-call, or change freezes remain active;
- **Customer action:** users must check transaction statuses or contact support.

### 4.2. Every Limitation Needs an Owner

Specify:

- Description of limitation;
- Scope and user impact;
- Active workaround;
- Owner;
- Exit verification criteria;
- Next checkpoint / deadline;
- Escalation conditions.

Never write "a few minor issues remain" without naming who owns them and what stays impacted.

### 4.3. Separate Limitations from Known Risks

A limitation describes a current condition; a risk describes what could happen if it persists. Example: "Concurrency remains capped at X" is a limitation; "if demand rises, queue age may breach deadlines" is a risk.

## 5. Recovery Gates and Evidence

Recovery gates are conditions required before shifting traffic, re-enabling features, exiting degraded mode, or declaring scoped recovery.

### 5.1. Gate Categories

1. Provider / dependency readiness;
2. Network / DNS / TLS / auth;
3. Application health and capacity;
4. User / business SLIs;
5. Data integrity and operation states;
6. Backlog / queues / callbacks;
7. Observability freshness / coverage;
8. Operational readiness and rollback.

### 5.2. Evidence to Record

- Metric and source;
- Time window / timezone;
- Sample count / denominator;
- Scope / cohort;
- Baseline / SLO;
- Expected vs. actual;
- Freshness and coverage;
- Owner / approver;
- Decision and next checkpoint.

### 5.3. Failing or Insufficient Gates

Record FAIL, UNKNOWN, or INSUFFICIENT DATA per organizational convention. Never mark PASS merely because no alert fired.

### 5.4. No Single Monitoring Window Fits All Services

Observation duration depends on traffic cycles, business patterns, queue latencies, token/session lifetimes, and SLOs. State your rationale rather than applying one fixed clock to every incident.

## 6. Recovery Status and Decision Ownership

| Decision | Typically Responsible Role |
| --- | --- |
| Verify technical health | Technical Lead / workstream owner |
| Verify user/business outcomes | Service Owner / Business Owner |
| Verify data integrity / reconciliation | Data / Business Owner |
| Propose ending mitigation | Technical Lead and Service Owner |
| Approve reopening traffic/features | Approver per policy; IC coordinates |
| Transition to monitoring | IC per recovery gates |
| Close incident | IC / role designated by incident policy |
| Publish customer status | Communications / authorized owner |

The IC coordinates and logs decisions; final technical, data, security, or business sign-off follows the organization's authority matrix.

## 7. State Clearly Which Parts of the Service Recovered

Avoid two extremes: declaring total normalcy when only part recovered, or keeping "service down" notices up when most user journeys already work.

### 7.1. Sample Scope Matrix

| Service / Operation | Cohort | Status | Residual Limitation | Owner |
| --- | --- | --- | --- | --- |
| Authorization | Region A / M1 | Recovered, monitoring | Concurrency cap still active | Payments |
| Authorization | Region A / M2 | Degraded | Provider quota currently capped | Vendor Liaison |
| Refund | All | Not verified | Excluded from recovery check | Refund Owner |
| Callback processing | Region A | Recovering | Backlog still draining | Messaging |
| Ledger reconciliation | Affected operations | In progress | UNKNOWNs awaiting reconciliation | Data Owner |

### 7.2. Note Unaffected Parts When Verified

This helps users and leadership grasp exact blast radius—for example, "Login and browsing were unaffected per current telemetry." State this only when backed by evidence.

### 7.3. Never Extrapolate Unchecked Parts

If refunds were not tested, mark "not verified" rather than guessing "refunds normal" or "refunds down."

## 8. Communicating Degraded Modes and Workarounds

Degraded mode can be an intentional recovery posture protecting the system.

### 8.1. What to Disclose

- Which features are usable;
- Which features are limited or paused;
- Which users/regions are impacted;
- Speed/capacity limits;
- Workarounds and preconditions;
- Potential side effects;
- When restrictions will be reviewed;
- Owner and next update time.

### 8.2. Distinguish Workarounds from Permanent Fixes

Workarounds reduce impact while leaving risks or manual overhead. Never present a workaround as a permanent fix. State whether it is temporary or long-term, its expiry/review time, and how to roll back.

### 8.3. Avoid Advising Users to Retry Side-Effecting Actions

For payments, bookings, orders, or inventory, never say "please try again" while prior operations remain UNKNOWN. Instruct users to verify status through official channels before re-submitting.

## 9. Backlogs, UNKNOWNs, and Data Reconciliation

Successfully accepting new requests does not mean outage-window operations have final states.

### 9.1. States to Communicate

- Pending;
- UNKNOWN;
- Accepted but not completed;
- Callback delayed;
- Duplicate / conflicting result;
- Expired;
- Dead-letter / quarantined;
- Reconciliation in progress;
- Final state confirmed.

### 9.2. Details to Include

- Operation types and affected timeframe;
- Measured counts or scope if available;
- What is known versus unknown;
- Whether customer action is required;
- Who owns reconciliation;
- How users check status;
- Next update timestamp.

### 9.3. Never Promise Backlogs Will Clear Themselves

Queue depth can fall because messages expired, dropped, or routed to DLQ. Verify delivery outcomes, ordering, deduplication, expiry, and business results.

### 9.4. Preserve Idempotency and Evidence

Never delete pending records, callbacks, or provider references to tidy dashboards. Never replay UNKNOWNs with new idempotency keys before verifying semantics.

## 10. Capacity and Dependency Constraints

A provider may be back online without capacity for full load.

### 10.1. State Measurable Constraints

- QPS / admission caps;
- Connection / concurrency caps;
- Retry budgets;
- Queue dispatch rates;
- Tenant / account quotas;
- Restricted regions / endpoints;
- Controlled cache/warm-up pacing.

### 10.2. Translate Technical Limits into User Impact

Instead of "concurrency limited," write: "Some requests may experience longer wait times during peak periods; accepted transactions remain tracked under their individual statuses."

### 10.3. When Can Limits Be Lifted?

Only once provider headroom, internal capacity, user SLIs, data integrity, and telemetry gates clear recovery plan criteria. Name the approver and review schedule.

## 11. Communicating Observability Gaps

Never declare comprehensive recovery while a major data source is offline or undersampled.

### 11.1. Phrasing Example

"Payment authorization metrics in region A stabilized across the observation window. Callback processor telemetry in region B is not yet fresh enough to confirm backlog completion; the Messaging workstream is investigating and will update at 05:00 UTC."

### 11.2. State Confidence Levels

Distinguish:

- Confirmed by internal telemetry;
- Confirmed by business ledger;
- Vendor-reported;
- Synthetic-only;
- Partially observed;
- Unknown due to stale/missing data.

### 11.3. Never Rely Solely on Status Pages

Vendor status pages are just one input. Combine internal metrics, user reports, business outcomes, and provider references. Green status pages do not verify account-specific quotas or niche endpoints.

## 12. ETAs, Forecasts, and Commitments

### 12.1. Separate Milestones

- **Next update time:** when the next status message will go out;
- **Mitigation ETA:** estimated time mitigation takes effect;
- **Service recovery estimate:** estimated time service resumes;
- **Backlog completion estimate:** estimated time queued work finishes;
- **Business reconciliation estimate:** estimated time reconciliation completes;
- **Commitment:** a formal commitment approved by an authorized owner.

Never mash all of these into one "recovery ETA."

### 12.2. When No ETA Exists

Write: "There is no reliable ETA yet for clearing the remaining backlog. The team is validating sustainable throughput and will share a progress update at 06:00 UTC."

### 12.3. When Providing an Estimate

State the basis, assumptions, confidence, dependencies, and review checkpoint. Whenever conditions shift, update the estimate and explain why.

### 12.4. Never Promise Timelines Solely on Vendor Forecasts

Cite forecast sources and separate vendor estimates from internal commitments. Confirm internal readiness and business state before committing to customers.

## 13. Audience and Recovery Update Content

| Audience | Needs to Know | Does Not Need by Default |
| --- | --- | --- |
| On-call / technical team | Recovery gates, metrics, limits, actions, stop conditions | High-level executive summary lacking evidence |
| Service Owner / management | Scope, customer impact, residual risk, resources/decisions | Raw logs, full trace payloads |
| Customer Support | Usable features, restrictions, customer guidance | Unverified technical guesses |
| End customer | Capabilities, impact, required user actions, support channels | Internal vendor debates |
| Vendor | Component/scope, references, required actions, checkpoints | Out-of-scope customer data |
| Security / Privacy / Legal | Data/security implications, evidence, notification triggers | Summaries stripped of review-critical facts |

### 13.1. One Set of Facts, Multiple Tailored Messages

Keep status, scope, timestamps, and residual limitations identical across audiences. Adjust explanations and technical depth—never alter certainty levels.

## 14. Technical Recovery Update Template

~~~text
SERVICE RECOVERY — TECHNICAL UPDATE
Incident ID: <INC-ID>
As of: <timestamp + timezone>
Current phase: <MITIGATING / PARTIAL RECOVERY / MONITORING>
IC: <role>

VERIFIED SCOPE:
- Service/component:
- Region/tenant/operation:
- Observation window:
- SLI / sample / source freshness:

RECOVERY GATES:
- Provider/dependency:
- Network/DNS/TLS:
- Application/capacity:
- User journey:
- Data integrity:
- Backlog/callback:
- Observability:

RESTORED:
- <scope, evidence, time window>

RESIDUAL LIMITATIONS:
- <limit, impact, owner, next checkpoint>

PENDING / UNKNOWN:
- <count/scope/state, reconciliation owner>

DECISIONS / CHANGES:
- <decision ID, approver, stage, rollback>

STOP CONDITIONS:
- <guardrail>

NEXT CHECKPOINT:
- <time + timezone, owner, expected evidence>
~~~

## 15. Management Update Template

~~~text
SERVICE RECOVERY — MANAGEMENT UPDATE
Incident: <INC-ID>
As of: <timestamp + timezone>
Status: <PARTIALLY RECOVERED / RECOVERED, MONITORING / CLOSED>

SUMMARY:
<What has recovered, where and what remains limited>

CUSTOMER / BUSINESS IMPACT:
- Restored journeys/cohorts:
- Remaining affected journeys/cohorts:
- Pending / UNKNOWN / backlog:

CURRENT LIMITATIONS:
- <degraded feature/capacity/workaround>
- <risk and owner>

RESPONSE:
- <mitigation/recovery step and verified result>

DECISIONS / SUPPORT:
- <decision needed or none>

ETA / NEXT CHECKPOINT:
- <estimate with confidence, or no reliable ETA>
- Next update: <timestamp + timezone>
~~~

## 16. Customer Notification Template

~~~text
SERVICE UPDATE — <DATE/TIME, TIMEZONE>

<Feature name> functionality has resumed for
<verified scope>. Certain features or transaction groups
may remain slower or limited within <affected scope>.

If you performed <action type> during
<time window>, please check status via <official channel>
before resubmitting actions that could create duplicate transactions.

We continue processing and reconciling <remaining backlog if any>.
You can contact <support channel> if you need assistance.

We will provide our next update at <expected time>.
~~~

Notices must be approved by Communications or an authorized owner. Include only verified user instructions, especially for side-effecting actions.

## 17. Customer Support FAQ Template

~~~text
Q: Is the service back up?
A: <Restored parts + scope + remaining restrictions>.

Q: Did my transaction during the outage succeed?
A: <How to check official status; do not guess from timeouts>.

Q: Should I retry?
A: <Guidance by operation state; verify first if action creates side effects>.

Q: When will backlogs / pending transactions finish?
A: <Grounded estimate if available; otherwise state clearly and give next update>.

Q: Who can I contact?
A: <Support channel and safe details to provide>.
~~~

## 18. Cadence and Event-Driven Updates

### 18.1. Updates by Phase

| Phase | Core Content |
| --- | --- |
| Mitigating | Active controls, remaining impact, risks |
| Partial recovery | Restored scope, failing scope, unmet gates |
| Monitoring | Observation window, trends, guardrails, regressions |
| Backlog recovery | Throughput, oldest age, expiry, UNKNOWNs, owners |
| Closeout | Final outcomes, residual work, follow-ups |

### 18.2. Update Immediately on Significant Events

- Scope widens or narrows;
- Degraded mode lifted or re-applied;
- Traffic or concurrency increased/reduced;
- Recovery gate passes or fails;
- Backlog or UNKNOWN counts shift significantly;
- Provider quotas/capacity change;
- Telemetry becomes stale;
- Regressions or errors recur;
- ETAs or next checkpoints shift;
- Incident transitions to monitoring or closed.

### 18.3. When Nothing Changed

Send a brief cadence-policy update: status unchanged, why phase has not shifted, active owner, and next checkpoint. Never send "no update" without stating what we are waiting on.

### 18.4. Include As-Of Timestamps

Every update needs a timestamp and timezone so readers forwarding messages know exact currency.

## 19. When Can "Recovered" Be Announced?

A recovery announcement typically requires:

1. Scope defined;
2. Critical recovery gates passing;
3. User journeys or service SLIs meeting policy thresholds across representative windows;
4. Capacity/quotas sufficient for opened load;
5. Data integrity and stateful operations verified or handed off with explicit residual owners;
6. Backlogs/callbacks holding a controlled processing plan without unmanaged risk;
7. Telemetry fresh with adequate coverage;
8. Workarounds and degraded limits disclosed;
9. Approver/IC confirming status per authority rules.

If any critical gate remains unmet, use "partially recovered," "recovered for [scope]," or "monitoring with limitations"—never "fully recovered."

## 20. When Can an Incident Close?

Incident closeout can differ from service recovery.

### 20.1. Close Criteria

Per organizational policy, typically requires:

- User/business impact resolved, or residual impact accepted with clear owners;
- Recovery gates and monitoring criteria met;
- Pending/UNKNOWN/backlog items have final states or managed follow-ups;
- Customer/stakeholder communications completed;
- Workarounds/temporary changes have expiries/owners;
- Incident record, timeline, and decisions completed;
- Follow-up actions/postmortem assigned;
- IC/authorized role approves closure.

### 20.2. Do Not Keep Incidents Open Merely for Follow-Up Tasks

Operational incidents can close once criteria pass, tracking remaining items in problem/follow-up records—without losing owners, deadlines, or residual risk visibility.

### 20.3. Never Close Just Because a Vendor Closed Its Ticket

A vendor closing its ticket is an upstream event. Internal user outcomes, data state, and backlogs still require verification.

## 21. Regressions and Reopening Incidents

If failures recur after announcing recovery:

1. Log regression timestamp and triggering signal;
2. Identify scope/cohort and compare against prior incident;
3. Check recent changes, recovery step, and residual limitations;
4. Reopen/escalate per incident policy;
5. Publish a prompt correction/update;
6. Retract the recovery notice if no longer valid;
7. State clear decisions and next checkpoints.

Never delete or silently overwrite published updates. Explicitly state prior status versus new status.

## 22. Handoff and Follow-Up for Remaining Limitations

Each residual item requires:

| Field | Content |
| --- | --- |
| Item ID | Linked incident ID |
| Limitation | Remaining condition |
| Impact / scope | Who/what remains affected |
| Owner | Responsible role/team |
| Workaround | Active measure |
| Exit criteria | Condition to lift limitation |
| Next checkpoint | Time and required evidence |
| Escalation | Trigger to escalate |
| Expiry / review | When to reassess workaround |

Handoffs must name who monitors next, update channels, and where evidence lives. Never hand off "keep watching" without an owner.

## 23. Example A — Provider Recovers While Quotas Stay Capped

### 23.1. Scenario

Provider status flips to Operational. Synthetic checks pass, yet merchant M1 still hits 429s and quota headroom remains unconfirmed.

### 23.2. Appropriate Update

"Payment authorizations have resumed at limited capacity for merchants passing recovery checks. Merchant M1 remains affected by provider quota limits; traffic is actively throttled while Payments and Vendor Liaison verify capacity. Full recovery across all merchants is not yet confirmed."

### 23.3. Lesson

Separate global vendor status from account-specific readiness. Disclose cohorts and capacity limitations.

## 24. Example B — API Healthy While UNKNOWN Transactions Remain

### 24.1. Scenario

The API returns steady 2xx for 30 minutes. 120 logical payment operations from the incident window still lack final states.

### 24.2. Appropriate Update

"New payment requests are operating stably within monitored scope. A set of transactions initiated between 01:00 and 01:20 UTC remains under reconciliation; customers should check transaction statuses on the order page before retrying. Data and Payments teams own verifying these outcomes."

### 24.3. Lesson

Service recovery and business reconciliation are separate states. Never promise transactions succeeded or failed before verification finishes.

## 25. Example C — Queue Draining While Backlog Remains

### 25.1. Scenario

Consumers are back online and queue depth falls, yet oldest message age remains high. Some messages expired or routed to DLQ.

### 25.2. Appropriate Update

"New notification processing has resumed. Some older notifications remain queued for processing/reconciliation; expired or unprocessable messages will follow active policy. Messaging continues tracking oldest age, delivery receipts, and DLQ status before concluding recovery."

### 25.3. Lesson

Falling queue depth does not prove delivery completed. Report outcomes, expiries, and DLQs.

## 26. Example D — One Region Recovered, Another Monitoring

### 26.1. Scenario

Region A meets SLIs; region B shows steady connection pools, yet telemetry lacks sufficient freshness.

### 26.2. Appropriate Update

"Checkout has recovered in region A per verified metrics and user journeys. Region B remains in monitoring because telemetry is not yet fresh enough to confirm stability; traffic in region B remains throttled."

### 26.3. Lesson

Never let region A represent region B. Explicitly state monitoring limitations.

## 27. Example E — Workaround Restored Service with Reduced Features

### 27.1. Scenario

Fallback keeps checkout running while disabling one payment method and capping concurrency.

### 27.2. Appropriate Update

"Checkout is back online for the payment methods listed on the status page. Payment method X remains paused and processing throughput is capped to protect stability. The team will review lifting restrictions once provider and capacity gates pass."

### 27.3. Lesson

Name disabled features and exit criteria. Never claim "restored" while omitting degraded modes.

## 28. Example F — Missing Telemetry Blocks Confirmation

### 28.1. Scenario

Application metrics look normal, yet business ledger exports lag and callback dashboards stop updating.

### 28.2. Appropriate Update

"Application metrics have stabilized, yet ledger/callback data is not yet fresh enough to verify full transaction and notification completion. The incident remains in monitoring while Data and Messaging restore visibility and reconcile."

### 28.3. Lesson

Missing telemetry is a real limitation. Never mark UNKNOWN as healthy.

## 29. Recovery Status Communication Tabletop

### 29.1. Objectives

The tabletop tests whether learners can:

1. Distinguish mitigated / partial recovery / recovered / monitoring / closed;
2. State exact recovered scope/cohorts;
3. Disclose residual limitations and workarounds;
4. Separate service recovery from backlog/data reconciliation;
5. Cite evidence and recovery gates;
6. Communicate ETAs and uncertainty honestly;
7. Guide customers away from duplicate side effects;
8. Update promptly on regressions or stale telemetry;
9. Assign owners/next checkpoints for residual work.

### 29.2. 45-Minute Tabletop Scenario

| Mark | Inject | Expected Response |
| --- | --- | --- |
| 00:00 | Vendor status flips Operational | Do not declare service recovered yet |
| 00:05 | Synthetic test passes in region A | Cite exact probe scope |
| 00:10 | Merchant M1 still gets 429s | Disclose quota limitation |
| 00:15 | Live API stable, 120 payment UNKNOWNs | Separate business reconciliation |
| 00:20 | Queue depth falls while oldest age stays high | Check deliveries, expiry, DLQs |
| 00:25 | Region B telemetry goes stale | Mark UNKNOWN, keep monitoring |
| 00:30 | Management asks for full-recovery ETA | Give grounded estimate or state no ETA yet |
| 00:35 | One cohort sees timeouts climb again | Issue regression update |
| 00:40 | On-call shift handoff | Hand off residual owners and next checkpoints |

Metrics are for training only; real thresholds and timelines follow live SLOs and policy.

### 29.3. PASS Criteria

- Status labels match actual evidence;
- Scope and cohorts explicitly stated;
- Residual limitations list impact and owners;
- Pending/UNKNOWN/backlog never omitted;
- Zero ungrounded ETAs;
- Customer instructions prevent duplicate side effects;
- Includes as-of timestamp and next update time;
- Regressions updated promptly;
- Handoffs include owners, evidence, and checkpoints.

## 30. Recovery Communication Acceptance Checklist

- [ ] Distinguished mitigated, partially recovered, recovered/monitoring, and closed.
- [ ] Explicitly named recovered services/components/regions/tenants/operations/cohorts.
- [ ] Stated unverified or still-impacted scopes.
- [ ] Separated technical recovery from user journey/business recovery.
- [ ] Cited evidence, sources, windows, samples, and freshness supporting recovery claims.
- [ ] Critical recovery gates passed or explicitly noted UNKNOWN/FAIL.
- [ ] Disclosed residual limitations, degraded modes, and workarounds.
- [ ] Each residual item lists impact, owner, exit criteria, and checkpoint.
- [ ] Backlogs, UNKNOWNs, duplicates, callbacks, DLQs, and expiries handled or owned.
- [ ] Never declared recovered solely from vendor banners, HTTP 200, or single health checks.
- [ ] Never promised backlogs will auto-clear or transactions succeeded unverified.
- [ ] Guided customers away from side-effecting retries while operations remain UNKNOWN.
- [ ] ETAs distinguish mitigation, service recovery, backlog, and reconciliation.
- [ ] Estimates state basis, assumptions, and confidence; explicitly noted when unavailable.
- [ ] Defined update cadence and event-driven triggers.
- [ ] Customer, management, technical, and vendor updates stay consistent on facts/scope/timing.
- [ ] Assigned drafter, approver, and publisher owners.
- [ ] Regressions/corrections tracked cleanly and updated promptly.
- [ ] Residual handoffs specify owners, deadlines, and evidence.
- [ ] Incident closure obeys policy without dropping follow-ups.
- [ ] Tabletop tested partial recovery, UNKNOWNs, backlogs, telemetry gaps, and regressions.

**Key Takeaway:** Recovery communication must state **what resumed, within what scope, backed by what evidence, and what limitations remain**. Separate technical health from user journeys, business/data states, and backlogs. Disclose degraded modes, quota/capacity caps, UNKNOWNs, callbacks, telemetry gaps, owners, and next checkpoints. Declare recovery only for scopes passing recovery gates; declare closed only when incident closeout criteria pass. Honest disclosure and safe user guidance prevent duplicate transactions, false expectations, and secondary incidents.
