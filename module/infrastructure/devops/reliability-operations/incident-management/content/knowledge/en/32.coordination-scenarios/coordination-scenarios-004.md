# Customers Report Errors While the Aggregate Dashboard Looks Normal

A customer reports being unable to complete payment. The service's aggregate dashboard is still green: 99.99% availability, low error rate, p95 latency within threshold. On-call checks the dashboard and sees no anomalies. Support continues receiving similar reports from a group of customers, though not enough in volume to move system-wide metrics.

If operations concludes "the dashboard is normal so the service has no error," they may miss an incident severely affecting a specific tenant, region, client version, payment method, or step in the user journey. Conversely, if they immediately declare a broad incident based on a single unverified report, the team may over-mobilize and create noise. The needed capability is coordinating to verify quickly, protect customers, pinpoint the true scope, and calibrate the response based on evidence.

The lesson **"Customers Report Errors While the Aggregate Dashboard Looks Normal"** belongs to the **Coordination Scenarios** chapter, **DEVOPS_INCIDENT_MANAGEMENT** module. It simulates how Support, On-call, SRE, Product, Data, Security, and Incident Command work together when customer signals conflict with aggregate dashboards. Learners practice receiving reports, inspecting signals by cohort, preserving evidence, classifying impact, organizing workstreams, communicating responsibly, and verifying recovery.

**Core principle:** A normal aggregate dashboard is one evidence point, not proof that every customer is operating normally. Customer experience is a signal to verify with segmented data—neither to dismiss nor to accept uncritically as to cause.

Service names, thresholds, numbers, and timestamps in this scenario are fictional for training. Apply your organization's actual severity policy, privacy/security controls, and customer communication policy.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Intake customer reports without drawing premature conclusions from aggregate dashboards.
2. Distinguish aggregate health from cohort-level and user-journey experience.
3. Formulate testable hypotheses from specific symptoms.
4. Coordinate Support, On-call, Product, SRE, Data, and Security with clear roles.
5. Collect evidence with timestamps, scope, and provenance without exposing sensitive data.
6. Decide when to declare an incident or open a time-boxed investigation.
7. Classify severity by impact, breadth, criticality, and risk.
8. Use parallel workstreams to verify customer impact and technical cause.
9. Update customers and stakeholders while root cause remains unknown.
10. Verify mitigation and recovery using customer outcomes alongside telemetry.
11. Avoid anti-patterns such as dismissing reports, overreacting, or cherry-picking metrics.
12. Turn findings into actions improving monitoring, support intake, and runbooks.

## 2. Scenario Context

### 2.1. Service and Symptoms

The company operates an e-commerce platform. Enterprise customer A reports that some buyers cannot complete checkout. The displayed message is "Unable to process request, please try again." The customer states the issue started around 09:10 and is concentrated among mobile users.

Initial information:
- One enterprise customer reported the error.
- 7 tickets from 5 users within 12 minutes.
- All reports reference mobile app version 8.4.2.
- Web checkout still appears normal.
- Aggregate dashboard shows 99.99% availability.
- System-wide error rate remains below alert thresholds.
- Overall p95 latency shows no significant change.
- Unclear whether a payment provider, app release, or tenant configuration is involved.

### 2.2. Knowns and Unknowns

| Type | Content |
|---|---|
| Fact | Checkout failure reported by customer A |
| Fact | Tickets logged within a short time window |
| Fact | Existing reports mention mobile app 8.4.2 |
| Fact | Aggregate dashboard has not breached thresholds |
| Unknown | Proportion of affected users in the cohort |
| Unknown | Whether other tenants experience the same symptom |
| Unknown | Whether requests reach backend/payment provider |
| Unknown | Whether any transaction was charged while the app reported failure |
| Hypothesis | A change in app version or API compatibility is causing the error |
| Hypothesis | A specific payment method or region is affected |

Do not promote a hypothesis to a fact merely because multiple people mention the same cause. Do not treat ticket count as unique user count before deduplicating.

### 2.3. Why Can an Aggregate Dashboard Stay Green?

- A small cohort fails while overall traffic is very large.
- One region or tenant is impacted while other regions remain healthy.
- One payment method or client version is broken.
- Only one step in the journey fails while health checks and endpoint availability stay green.
- Requests fail before reaching the backend, so server-side error rates do not rise.
- Retries mask initial failures while increasing latency or creating duplicate risk.
- Metrics are aggregated by service rather than by tenant, app version, or journey step.
- Alert thresholds are set on absolute volume rather than cohort rate.

The dashboard may be accurate within what it measures. The gap lies in measurement scope and segmentation.

## 3. Receiving Customer Signals

### 3.1. Do Not Argue with the Validity of the Experience

Initial responses should acknowledge the experience and begin gathering details:
- Thank the customer for reporting.
- Confirm the symptom and timeframe.
- Ask about the scope of impact respectfully.
- State that the team is checking.
- Provide the next update time.
- Do not promise an ETA or state a cause before having evidence.

Avoid responses such as:
- "The dashboard is green so the system has no error."
- "It's probably the customer's network."
- "There aren't enough tickets yet for an incident."
- "Try again several times" before checking side effects.

### 3.2. Minimum Intake Data

Support or intake responders should collect, per policy:
- Time of occurrence and timezone.
- Failing user journey/step.
- Relevant service, tenant, or account reference.
- Region/country if relevant.
- Client platform, app version, browser version.
- Request/correlation ID if available.
- Error code/message and screenshots with sensitive data redacted.
- Actions taken before the error appeared.
- Outcome when trying an alternate method or channel, if safe.
- Number of attempts and outcome of each.
- Did the transaction charge, create an order, or change state?

Do not ask customers to send passwords, OTPs, tokens, full card numbers, secrets, or raw personal data over tickets/chat. Use secure channels and data minimization.

### 3.3. Distinguish Symptom from Cause

For example:
- Symptom: app reports checkout failed.
- Observation: request does not appear in backend access logs.
- Hypothesis: client validation or network path blocked the request.
- Cause: concluded only after evidence confirms.

Support does not need to diagnose root cause. The value of intake is recording symptoms accurately and supplying references for engineering to trace.

### 3.4. Deduplicate Without Losing Breadth

Group tickets sharing the same incident reference to reduce noise, while retaining:
- Number of unique customers/tenants.
- Number of unique users/sessions if measurable safely.
- Cohorts and regions.
- First seen/last seen.
- Distinct symptoms.
- Customer tier or business criticality per policy.

One ticket may represent thousands of users; many tickets may be one user retrying repeatedly. Counting tickets does not replace impact assessment.

## 4. Reading Dashboards by Cohort and User Journey

### 4.1. Start from the Journey

Map the path the customer takes:

~~~mermaid
flowchart LR
    A[Open mobile app] --> B[Load cart]
    B --> C[Validate address]
    C --> D[Calculate shipping]
    D --> E[Create payment intent]
    E --> F[Authorize payment]
    F --> G[Create order]
    G --> H[Show confirmation]
~~~

Pinpoint exactly which step fails. A dashboard measuring only API availability can miss errors in the app, SDK, validation, provider callback, or confirmation UI.

### 4.2. Segment Metrics

Check meaningful dimensions:
- Tenant/account.
- Region/country/availability zone.
- Client platform and app version.
- Browser/device class.
- User journey step.
- Payment method/provider.
- API route/endpoint.
- Feature flag/config version.
- Release/build.
- New versus returning session.
- Customer tier if policy permits.

Do not create arbitrary excessive dimensions. Select dimensions based on symptoms and testable hypotheses.

### 4.3. Compare Affected Cohort vs. Control Cohort

For example:
- App 8.4.2 vs. 8.4.1.
- Region A vs. region B.
- Tenant A vs. tenant B.
- Payment method X vs. Y.
- Mobile vs. web.
- Before vs. after release time.

Comparisons need matching time windows and event definitions. Check sample size to avoid drawing conclusions from an overly small cohort.

### 4.4. Check Numerator and Denominator

Error rates must have the right denominator:

Cohort failure rate = failed eligible attempts / all eligible attempts × 100%

Example: 12 failures out of 40 eligible checkouts in a cohort is 30%. If the whole system has 20,000 attempts and 12 errors, the aggregate failure rate is only 0.06%. Both numbers are true, yet they answer different questions.

Explicitly note:
- What counts as an eligible attempt?
- Are retries counted separately?
- Are users/sessions deduplicated?
- How are timeouts, cancels, and unknown outcomes classified?
- Do client-side failures appear in backend telemetry?

### 4.5. Check Signals Beyond Error Rate

- Conversion/drop-off by journey step.
- Payment authorization success.
- Order creation success.
- Client crashes/exceptions.
- API request volume and status.
- Queue age, callback delay, and provider latency.
- UNKNOWN or pending transactions.
- Support contact rate.
- Synthetic journeys by region/client version.

A service can return HTTP 200 and still fail to complete the business outcome. Use business invariants to verify final results.

## 5. Formulating Hypotheses and Assigning Verification

### 5.1. Hypothesis Register

Each hypothesis needs:
- ID.
- Falsifiable or verifiable statement.
- Existing evidence.
- Missing evidence.
- Owner.
- Test/next step.
- Result and confidence.
- Review time.

Do not let multiple teams test the same hypothesis unaware of one another. Do not treat an unverified hypothesis as a deployment decision.

### 5.2. Sample Hypothesis Register

| ID | Hypothesis | How to Test | Owner |
|---|---|---|---|
| H1 | App 8.4.2 sends an incompatible payload | Compare request schemas between 8.4.1 and 8.4.2 | Mobile Engineering |
| H2 | A payment provider is degraded | Cross-check provider responses and payment methods | Payments |
| H3 | Feature flag is enabled only for tenant A | Check effective config per tenant | Platform |
| H4 | Error occurs client-side before backend | Compare client telemetry with backend correlation IDs | SRE + Mobile |
| H5 | Order created but confirmation fails | Reconcile payment/order state | Data + Payments |

### 5.3. Choose Low-Risk Tests

Prioritize:
1. Reading existing logs/metrics.
2. Querying approved datasets.
3. Comparing cohorts and releases.
4. Running synthetic tests in safe environments.
5. Controlled reproduction.
6. Production changes only with approval, scope, and a rollback plan.

Do not ask customers to repeat actions that could create duplicate charges/orders.

## 6. Deciding Between Incident and Investigation

### 6.1. Do Not Use a Green Dashboard to Refuse Declaration

Declare an incident or trigger triage when:
- Evidence shows a critical business journey is failing.
- There is risk of charge/order/data inconsistency.
- Multiple independent customers report the same symptom.
- A cohort's failure rate breaches threshold.
- Security, privacy, or safety risk emerges.
- Impact is unclear but potential consequences are severe.

Depending on severity policy, open an incident with provisional severity and continue verifying.

### 6.2. When to Use a Time-Boxed Investigation

If signals are still weak, impact is unclear, and no critical risk exists:
- Assign a triage owner.
- Set a short timebox per policy.
- Specify evidence to collect.
- Explicitly define triggers to declare/escalate.
- Maintain contact with Support.
- Do not let an investigation drag on indefinitely while reports keep climbing.

### 6.3. Decision Tree

~~~mermaid
flowchart TD
    A[Customer reports failure] --> B[Capture symptom and safe references]
    B --> C{Potential critical data, payment or security risk?}
    C -- Yes --> D[Declare or escalate immediately]
    C -- No --> E[Segment telemetry by journey and cohort]
    E --> F{Evidence of material customer impact?}
    F -- Yes --> D
    F -- No --> G[Time-boxed investigation]
    G --> H{New reports, risk or threshold breach?}
    H -- Yes --> D
    H -- No --> I[Track, communicate and close triage with rationale]
    D --> J[Assign IC and parallel workstreams]
~~~

### 6.4. Provisional Severity

Mark severity as provisional if impact is incomplete. Assess based on:
- Business/customer impact.
- Journey criticality.
- Breadth: number of tenants, users, regions, and cohorts.
- Duration and trend.
- Data/payment/security risk.
- Workaround availability.
- Potential for impact expansion.

Upgrade or downgrade severity per evidence and log the rationale. Never downgrade severity merely because the aggregate dashboard stays green.

## 7. Organizing Incident Command

### 7.1. When Is an IC Needed?

When multiple teams investigate together or customer-impacting decisions are required, assign an Incident Commander (IC) to:
- Maintain shared objectives and situational awareness.
- Define severity and known scope.
- Assign workstream owners.
- Resolve priority and dependency conflicts.
- Make or coordinate decisions per authority.
- Set internal and external update cadences.
- Track risks, next checkpoints, and stand-down criteria.

The IC does not need to investigate every hypothesis personally. The IC ensures every key question has an owner, evidence, and a deadline.

### 7.2. Suggested Roles

| Role | Responsibilities in This Scenario |
|---|---|
| Incident Commander | Coordination, severity, decisions, and escalation |
| Technical Lead | Synthesizes technical findings, coordinates engineering |
| Customer/Support Lead | Collects reports, deduplicates, and maintains customer contact |
| Mobile Engineering | Checks app versions, client telemetry, and releases |
| SRE/Platform | Telemetry, backend, config, routing, and mitigation |
| Payments | Provider status, authorization, idempotency, and transaction state |
| Data/Analytics | Cohort analysis, denominators, and business outcomes |
| Product Owner | Journey priorities, customer impact, and trade-offs |
| Communications Lead | Internal/customer updates tailored to audience |
| Scribe | Timeline, decisions, actions, evidence, and next checkpoints |
| Security/Privacy | Joins when data exposure, abuse, or privacy concerns arise |

In small incidents, one person may cover multiple roles. Responsibilities must still be stated explicitly.

### 7.3. Sample Workstream Assignment

| Workstream | Core Question | Owner | Deliverable |
|---|---|---|---|
| Customer impact | Who is affected, since when, how severely? | Support Lead | Deduplicated cohort/ticket summary |
| Client/release | Related to app version/build? | Mobile Lead | Version comparison and reproduction |
| Backend/API | Do requests reach backend? Which route fails? | SRE/Platform | Correlated traces and segmented metrics |
| Payment/data | Any charge/order/UNKNOWN states? | Payments + Data | Transaction reconciliation evidence |
| Configuration | Any tenant/feature flag differences? | Platform | Effective config comparison |
| Communications | Who needs to know, when is next update? | Comms Lead | Approved update and distribution record |

### 7.4. Single Source of Truth

Create one shared incident record containing:
- Incident ID, severity, and status.
- Summary of symptoms and customer impact.
- Timeline and sources.
- Workstream owners.
- Hypothesis register.
- Decisions and rationale.
- Actions, owners, and checkpoints.
- Customer/stakeholder updates.
- Risks, unknowns, and next update time.

Do not let each team maintain separate conclusions invisible to the IC. If the primary incident tool is unavailable, use the approved backup recording method.

## 8. Coordinating Parallel Investigation

### 8.1. Do Not Have Every Team Dig Into the Same Dashboard

The IC splits questions into independent workstreams with clear handoffs:
- Support determines breadth and customer evidence.
- Data measures cohort failure rate and funnel drop-off.
- Mobile inspects release/client-side events.
- SRE inspects backend correlation and service health.
- Payments reconciles provider responses and transaction outcomes.
- Platform checks effective config and feature flags.

Each workstream needs an owner, hypothesis, test, expected evidence, and checkpoint.

### 8.2. Synchronize via Timeline

Maintain one unified timeline:
- First customer report.
- First observed failure.
- App/config/release changes.
- Alert evaluations.
- Incident declared.
- Workstreams activated.
- Mitigation proposed/approved/applied.
- Customer update published.
- Recovery verification.
- Incident stood down.

Record timezone and source for each entry. Distinguish event time from when a ticket or log was entered.

### 8.3. Correlate by Request and Journey

When request IDs or correlation IDs exist:
- Link client events to API gateway.
- Link API calls to backend traces.
- Link payment intents to provider references per access policy.
- Link order state to confirmation response.
- Check for steps with missing telemetry.

If requests do not reach the backend, that does not prove customers experienced no error. Check client-side events, network paths, and SDK telemetry.

### 8.4. Distinguish Cohort Incidents from Isolated Errors

Look for:
- Same app version across multiple tenants?
- Same tenant across all app versions?
- Only one region or payment method?
- Only new users or older sessions?
- Only after a release/config change?
- Are other user journeys also affected?

Cohorts can overlap. Avoid picking a single dimension and ignoring other patterns.

### 8.5. Resolve Hypotheses with Evidence

Each workstream reports in structure:
- Hypothesis.
- Supporting evidence.
- Contradicting evidence.
- Scope tested.
- Limitations.
- Confidence.
- Recommendation/next step.

The IC synthesizes; do not pick a conclusion merely because one team reported first.

## 9. Managing Decisions and Mitigation

### 9.1. Decisions Requiring Authority

Examples:
- Pause app or config rollout.
- Turn off a feature flag for a cohort.
- Shift traffic to another provider/route.
- Restrict a payment method.
- Revert client/API contract.
- Enable a tenant workaround.
- Pause retries/replays while transaction states are unclear.

Record decision owner, approver, scope, expected effect, risk, rollback condition, and verification.

### 9.2. Mitigate at the Narrowest Safe Scope

If only app 8.4.2 is affected:
- Consider pausing rollout or preventing further adoption.
- Verify rollback compatibility.
- Issue approved workaround guidance if available.
- Do not shut down all checkout if only one cohort fails and safe isolation exists.

If payment outcomes are UNKNOWN:
- Do not ask customers to retry repeatedly.
- Do not replay transactions before reconciling.
- Verify idempotency and provider final state.
- Follow customer support procedures per policy.

### 9.3. Canary and Stop Conditions

Before deploying a mitigation:
- Select a test cohort/tenant/region.
- Define baseline and target.
- Monitor customer outcomes and technical signals.
- Set stop conditions.
- Have a rollback plan.
- Record the approver and observer.

### 9.4. Do Not Optimize a Single Metric

A workaround might reduce app errors while increasing abandoned checkouts or UNKNOWN payments. Evaluate:
- Checkout success.
- Payment authorization.
- Order creation.
- Duplicate/unknown transactions.
- Latency and support contacts.
- Customer experience.

A mitigation is considered effective only when both its goal and side effects are verified.

## 10. Coordinating Customer and Stakeholder Communications

### 10.1. Customer Updates When Cause Is Unclear

Messages should:
- Acknowledge reported symptoms.
- Describe verified scope so far.
- Explicitly state what is unknown.
- State what the team is doing.
- Provide a safe workaround if available.
- Commit to a next update time.
- Avoid blame or speculation.

Do not say "the entire system is normal" when only the aggregate dashboard looks normal.

### 10.2. Initial Customer Update Template

~~~text
We have received reports that some users are encountering errors when completing checkout on the mobile app. Our engineering team is checking the scope of impact by app version and payment journey.

At this time, we have not yet confirmed the cause or full extent of impact. If a transaction is in an undetermined state, please do not retry multiple times until its status is verified.

We will provide our next update by [time, timezone] or earlier if there is a significant change.
~~~

### 10.3. Internal Update for Support

~~~text
INCIDENT SUPPORT BRIEF

Incident ID / severity:
Known customer symptom:
Confirmed affected cohort:
Not yet confirmed:
Safe questions to ask:
Actions customers should avoid:
Approved workaround:
Escalation path:
Next update due:
Customer-facing wording:
~~~

### 10.4. Executive Updates

Focus on:
- Customer/business impact.
- Severity and confidence.
- Verified scope.
- Mitigation and risks.
- Decisions needing support.
- Next checkpoint.

Do not include raw traces, customer identifiers, or unverified technical hypotheses in executive summaries.

### 10.5. Update Cadence

Set cadence by severity and audience. Beyond scheduled updates, send updates when:
- Impact scope expands or shrinks significantly.
- Payment/data inconsistency risk arises.
- Mitigation is applied or rolled back.
- Workarounds change.
- Recovery is verified.
- ETA/next checkpoint changes.

### 10.6. When Correcting Previous Information

- State clearly what is being corrected/superseded.
- Explain new evidence at an appropriate level.
- Send to the audience that received the prior message.
- Preserve communication history.
- Do not silently edit status pages or delete old messages if policy requires an audit trail.

## 11. Verifying Recovery by Customer Outcome

### 11.1. Technical Health Is Insufficient

Do not check only:
- Green API availability.
- Lower error rate.
- Normalized p95 latency.

Must verify:
- Is the affected cohort completing checkout again?
- Do payment authorizations and order creations match?
- Have UNKNOWN transactions been reconciled?
- Does the confirmation UI display properly?
- Have new support tickets declined?
- Have no duplicate charges/orders occurred?

### 11.2. Recovery Verification Matrix

| Layer | Required Evidence |
|---|---|
| Client | Error/crash rate by app version returns to baseline |
| API | Request success by route/cohort |
| Payment | Authorization/capture states verified |
| Order | Order creation and idempotency create no duplicates |
| Journey | Synthetic and real-user checkout succeed |
| Customer | Support confirms symptoms stopped rising and cases are handled |
| Data | UNKNOWN/pending states reconciled |
| Operations | Alerts/monitoring and owners return to normal state |

### 11.3. Declare Recovered Only When Criteria Are Met

Distinguish:
- **Mitigated:** impact has been reduced or bounded.
- **Service restored:** service path is functioning again.
- **Business outcome verified:** transactions/orders/customer journeys meet requirements.
- **Incident resolved:** policy resolution conditions are met.
- **Follow-up open:** post-incident actions or residual risks remain.

Do not declare "fully recovered" merely because the aggregate dashboard turned green again.

### 11.4. Post-Mitigation Monitoring

Continue observing over an appropriate window:
- Cohort failure rate.
- New customer reports.
- Payment/order reconciliation.
- Rollback/feature flag state.
- Delayed callbacks/queues.
- Side effects of workarounds.

The IC documents stand-down criteria and the owner taking over follow-up.

## 12. Simulated Timeline Progression

### 12.1. 09:12 — Support Receives First Report

Support receives a ticket from customer A. Mobile users cannot complete checkout.

Actions:
- Record symptom, timestamp, and app version.
- Request request/correlation ID via secure channel.
- Check whether the transaction might have created an order/charge.
- Create an incident candidate and notify On-call.
- Commit to a next customer update time.

Do not conclude this is a customer-side issue.

### 12.2. 09:18 — More Reports Arrive, Dashboard Still Green

Support deduplicates 7 tickets into 5 user reports. On-call confirms aggregate metrics look normal.

Decisions:
- Do not dismiss customer signals.
- Open a time-boxed triage.
- Data/SRE segment by app version and journey.
- Mobile Engineering inspects release 8.4.2.
- Payments inspects transaction outcomes.
- Support continues collecting new reports.

### 12.3. 09:24 — Cohort Analysis Finds Signal

Data discovers 12/40 checkout attempts on app 8.4.2 in tenant A failed at the create-payment-intent step. The app 8.4.1 cohort had 1/120 failures in the same time window. Backend aggregate error rate stayed below alert threshold because tenant A accounts for a small share of traffic.

This is evidence of cohort impact, not yet enough to conclude root cause.

Decisions:
- Declare incident per policy, provisional severity.
- Assign IC and workstream owners.
- Document currently verified scope.
- Update customers that the team identified an affected cohort and is investigating.

### 12.4. 09:31 — Teams Present Different Evidence

Mobile Engineering sees app 8.4.2 changed a request field. SRE sees no backend 5xx. Payments sees no rise in provider declines. Data shows requests from the failing cohort often lack a payment intent ID.

IC directs:
- Mobile checks client validation and payload.
- SRE verifies whether requests reach the gateway.
- Payments checks transaction state and duplicate risk.
- Support identifies any additional affected tenants/app versions.
- Scribe logs unconfirmed hypotheses.

No team unilaterally declares the cause confirmed.

### 12.5. 09:40 — Scope and Mitigation Found

Safe-environment reproduction shows a client branch sends an incompatible field when a feature flag is enabled. Only app 8.4.2 for tenant A receives this flag.

Platform verifies effective config. Product and IC evaluate a workaround: disable the flag for the affected cohort while Mobile prepares a fix.

Decision recorded explicitly:
- Scope: tenant A, app 8.4.2, specific checkout path.
- Approval: authorized role per change policy.
- Expected effect: client uses compatible flow.
- Risk: other cohorts could suffer side effects if flag scope is wrong.
- Stop condition: checkout success drops or payment state becomes anomalous.
- Verification: synthetic and real-user outcomes.

### 12.6. 09:52 — Mitigation Applied

The feature flag is disabled for the targeted cohort. Synthetic tests pass; Data monitors checkout success; Payments reconciles earlier attempts. Support receives updated talking points.

The IC does not declare resolved immediately. Status is mitigated, monitoring.

### 12.7. 10:20 — Customer Outcome Verified

- Cohort checkout success returns to baseline.
- No duplicate charges detected in the reconciliation window.
- UNKNOWN transactions processed per procedure.
- New tickets decline, while Support monitors open cases.
- Long-term mobile fix remains a follow-up.

IC communicates recovery per policy, logs residual actions, and transitions the incident to resolved/monitoring per organizational criteria.

## 13. Timeline and Decision Log

### 13.1. Sample Timeline

| Time (UTC) | Event | Source | Owner | Confidence |
|---|---|---|---|---|
| 09:12 | First customer report | Support ticket | Support | High |
| 09:18 | 5 unique user reports identified | Ticket review | Support | Medium |
| 09:24 | Cohort failure 12/40 | Analytics query | Data | High |
| 09:26 | Incident declared, provisional SEV2 | Incident record | IC | High |
| 09:31 | Client payload hypothesis opened | Release diff | Mobile | Medium |
| 09:40 | Feature flag scope confirmed | Config audit | Platform | High |
| 09:52 | Flag disabled for affected cohort | Change record | Platform | High |
| 10:20 | Customer outcome verified | Journey metrics/reconciliation | Data + Payments | High |

Timestamps in this table are fictional examples. Record real sources and timezones in practice.

### 13.2. Sample Decision Record

~~~yaml
incident_decision:
  decision_id: DEC-EXAMPLE-07
  incident_id: INC-EXAMPLE-004
  decided_at: 2026-12-01T09:45:00Z
  decision_owner: incident_commander
  approver_role: change_authority
  summary: disable-feature-flag-for-affected-cohort
  scope:
    tenant: tenant-a
    client_version: 8.4.2
    journey: checkout-create-payment-intent
  evidence:
    - cohort-failure-analysis
    - effective-flag-audit
    - safe-reproduction
  expected_effect: restore-compatible-client-flow
  risks:
    - unintended-impact-if-cohort-selector-is-wrong
  stop_conditions:
    - checkout-success-regresses
    - payment-unknown-count-increases
  verification:
    owner: data-and-payments
    criteria:
      - cohort-checkout-success-returns-to-baseline
      - payment-state-reconciliation-passes
  status: approved
~~~

### 13.3. Sample Hypothesis Register

~~~yaml
hypotheses:
  - id: H1
    statement: "App 8.4.2 payload is incompatible with current API contract"
    owner: mobile-engineering
    evidence_for:
      - client-release-diff
    evidence_against:
      - none-yet
    test: "reproduce against approved test environment"
    status: investigating
    confidence: medium
    next_checkpoint: 2026-12-01T09:35:00Z
  - id: H2
    statement: "Payment provider is rejecting requests"
    owner: payments
    evidence_for:
      - none-yet
    evidence_against:
      - provider-decline-rate-normal
    test: "correlate provider references for affected attempts"
    status: weakened
    confidence: low
~~~

Hypothesis status may be investigating, supported, weakened, rejected, or confirmed. Only use confirmed when evidence meets the team's review standard.

## 14. Coordination Scenarios When Teams Disagree

### 14.1. Mobile Says Not the App; SRE Says Backend Is Normal

The IC does not force the two teams to pick one conclusion. Split the questions:
- Was the request created on the client?
- Did the request traverse network/gateway?
- Is the payload valid per contract?
- Did the backend receive and process the request?
- Did the business outcome complete?

Each team provides evidence at the boundary it owns.

### 14.2. Support Says Many Customers Affected; Data Sees Few Events

Check:
- Do tickets duplicate users/sessions?
- Is event telemetry dropped on the client?
- Do customers use multiple accounts/tenants?
- Does the denominator include attempts that never reached the backend?
- Do timezones/time windows align?
- Do support reports share one symptom or combine multiple errors?

Do not pick a data source merely because it is easy to query. Record limitations and confidence.

### 14.3. Product Wants to Keep Feature; Operations Wants to Disable

The IC coordinates the decision based on:
- Severity and customer impact.
- Evidence of failure mode.
- Risk of continuing.
- Blast radius of disabling/rolling back.
- Workarounds and recovery options.
- Authority/approval.
- Stop conditions and verification.

Log trade-offs and approver. Do not let debate drag on while impact grows.

### 14.4. Executive Wants an ETA Before Evidence Exists

The Communications Lead provides:
- Current status.
- What is being checked.
- Next decision checkpoint.
- Next update time.

Do not invent an ETA. Provide an estimate range if grounded, tagged with confidence and assumptions.

### 14.5. Vendor Asserts No Error

Record the vendor's statement as one input, then verify:
- Provider references/traces.
- Contractual status signals.
- Regional behavior.
- Timeout/retry patterns.
- Customer journey outcomes.

Do not shift accountability to the vendor merely because their provider dashboard is green.

## 15. Boundaries and Decision Authority

### 15.1. Who Decides What?

| Decision | Accountable Person/Role | Consulted |
|---|---|---|
| Declare incident and severity | IC or policy authority | On-call, Support, SRE |
| Confirm customer impact | IC synthesizes | Support, Data, Product |
| Conclude technical finding | Technical owner | Relevant workstreams |
| Production mitigation | Change authority/service owner per policy | IC, Technical Lead, Security as needed |
| Customer-facing update | Communications/authorized owner | IC, Support, Legal as needed |
| Payment/data reconciliation | Payments/Data owner | IC, Finance/Support as needed |
| Stand down/resolution | IC per exit criteria | Service owner and workstream owners |

### 15.2. Do Not Confuse IC with Technical Approver

The IC coordinates and maintains situational awareness. Roles holding authority under change/security/data policy still approve corresponding actions. When urgent decisions are needed, the escalation path must be clear and audited.

### 15.3. Escalation When Authority Is Absent

- Use the designated fallback approver.
- Log request time and decision deadline.
- Escalate per severity.
- Use approved safe containment if available.
- Do not self-grant authority or bypass controls.

## 16. Runbook: Customer Reports with Green Aggregate Dashboard

~~~text
RUNBOOK — Customer-reported failure with green aggregate dashboard

TRIGGER
  A credible customer report indicates a business journey failure,
  while aggregate service metrics remain within normal thresholds.

1. ACKNOWLEDGE THE REPORT
   - Confirm symptom, time window, journey step and safe references.
   - Do not dismiss the report based on aggregate health.
   - Do not request secrets or repeated risky transactions.

2. CREATE A TRIAGE RECORD
   - Deduplicate tickets without losing customer/cohort breadth.
   - Record facts, unknowns and hypotheses separately.
   - Assign a triage owner and next checkpoint.

3. SEGMENT THE SIGNAL
   - Compare tenant, region, client version, route and journey step.
   - Inspect business outcomes and client-side telemetry.
   - Validate numerator, denominator and sample size.

4. ASSESS RISK
   - Check payment/data/security implications.
   - Declare/escalate if material impact or critical risk is evident.
   - Otherwise run a bounded investigation with clear declare triggers.

5. ESTABLISH INCIDENT COMMAND
   - Assign IC, Technical Lead, Scribe and Communications Lead.
   - Create parallel workstreams with owners and deliverables.
   - Maintain one timeline, decision log and hypothesis register.

6. INVESTIGATE IN PARALLEL
   - Support: customer breadth and symptom.
   - Data: cohort and journey analysis.
   - Mobile/Product: client release and feature behavior.
   - SRE/Platform: backend, config and routing.
   - Payments: provider and transaction state.
   - Security: join if abuse, exposure or privacy risk is suspected.

7. MITIGATE SAFELY
   - Choose the narrowest safe scope.
   - Obtain required approval.
   - Record expected effect, risks, stop conditions and rollback.
   - Verify both technical and customer outcomes.

8. COMMUNICATE
   - State known facts, unknowns, action and next update time.
   - Tailor detail to customer, support and executive audiences.
   - Correct or supersede inaccurate statements transparently.

9. VERIFY RECOVERY
   - Check affected cohort and complete user journey.
   - Reconcile payment/order/data state.
   - Monitor support reports and side effects.
   - Distinguish mitigated, restored and resolved.

10. CLOSE AND LEARN
    - Record resolution evidence and residual actions.
    - Update monitoring, intake, runbooks and release checks.
    - Review why aggregate metrics missed the cohort signal.
~~~

This runbook is a coordination framework; apply your organization's severity, change, privacy, security, and customer communication policies.

## 17. Information Map and Coordination Cadence

### 17.1. What the IC Needs to Know at All Times

- Current impact and trend by cohort.
- Open facts, hypotheses, and unknowns.
- Workstream owners and next checkpoints.
- Mitigation state: proposed, approved, applied, or verified.
- Payment, data, security, and customer experience risks.
- Decisions awaiting authority.
- Latest customer/support/executive update.
- Next update time.
- Exit criteria and residual follow-ups.

### 17.2. Suggested Coordination Cadence

| Activity | When | Content |
|---|---|---|
| Brief IC sync | Per severity cadence | Impact, new evidence, blockers, decisions |
| Workstream update | Per checkpoint | Hypotheses, tests, findings, next steps |
| Support sync | By report volume or cadence | Ticket breadth, customer concerns, safe wording |
| Communications review | Before major updates | Accuracy, audience, next update |
| Decision checkpoint | When mitigation/approval arises | Options, risks, owner, stop conditions |
| Recovery check | After mitigation | Cohort outcomes, data reconciliation, side effects |

Do not turn every sync into a long meeting. Use async updates when suitable; call live syncs when cross-team decisions are needed.

### 17.3. IC Handoff

Handoff requires:
- Current severity and customer impact.
- Why the incident was declared despite a green aggregate dashboard.
- Verified cohorts and analysis limitations.
- Supported/weakened/rejected hypotheses.
- Mitigation, approvals, and verification.
- Payment/data/security risks.
- Pending decisions and owners.
- Sent customer updates and upcoming commitments.
- Escalation/stand-down triggers.

The incoming IC must read back critical risks and actions, then explicitly accept ownership.

## 18. Metrics to Improve Handling of This Scenario

### 18.1. Customer Signal to Triage

Time to triage = triage_owner_assigned_at − first_customer_report_at

Measures time from first report to assigning a triage owner. Record report channel and timezone.

### 18.2. Time to Cohort Identification

Time to cohort identification = cohort_scope_confirmed_at − first_customer_report_at

Define "confirmed" as having sufficient evidence to describe the cohort, not knowing the root cause.

### 18.3. Cohort Detection Coverage

Measures the share of critical user journeys with sufficient telemetry to segment along relevant dimensions.

Coverage = critical journeys with required cohort signals / critical journeys in scope × 100%

Do not merely check whether a dashboard exists; verify metrics have valid numerators, denominators, and event completeness.

### 18.4. Customer Impact Estimation Latency

Measures time from first report to an estimate with scope and confidence. Note that estimates update as new evidence arrives.

### 18.5. Communication Timeliness

Measures the rate of updates published on cadence and the rate requiring material correction. Separate timeliness from accuracy.

### 18.6. Recovery Verification Coverage

Measures the share of affected cohorts having recovery evidence across both business journeys and data/payment state before declaring resolved.

### 18.7. Avoiding Metric Gaming

Do not use "time to declare" to incentivize declaring as fast as possible without evaluating evidence; do not use "ticket count" to measure breadth; do not use "dashboard green time" in place of customer recovery. Combine timelines, cohort outcomes, quality reviews, and decision rationales.

## 19. Common Coordination Mistakes

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Dismissing reports because dashboard is green | Missed cohort failure | Verify by journey and cohort |
| Only counting tickets | Misjudged user/impact count | Deduplicate while keeping unique customers/sessions |
| Support diagnosing root cause | Narrative without evidence | Support logs symptoms; engineering verifies cause |
| Teams using different time windows | Conflicting findings | Align incident window/timezone |
| Multiple teams querying same data uncoordinated | Wasted effort and diverging conclusions | Workstream owner, query scope, and shared timeline |
| Looking only at backend 5xx | Missed client/business failures | Measure client events and business outcomes |
| Overly broad mitigation | Creates new impact | Choose narrowest safe cohort and canary |
| Replaying UNKNOWN transactions | Duplicate charges/orders | Reconcile before retrying/replaying |
| Customer updates claiming certain root cause | Loss of trust when corrected | State facts, unknowns, actions, and next update |
| Declaring resolved when API is green | Journey/data still failing | Verify end-to-end customer outcomes |
| No decision owner | Prolonged debate | IC coordinates with clear authority |
| Handoff without explicit acceptance | Ownership gap | Read-back and acceptance |

## 20. Checklist for IC and Workstreams

### 20.1. Intake and Triage

- [ ] Customer report acknowledged and assigned a response owner.
- [ ] Symptom, timestamp, journey step, and safe references saved.
- [ ] Sensitive data not requested over insecure channels.
- [ ] Tickets deduplicated without losing breadth.
- [ ] Facts, unknowns, and hypotheses separated.
- [ ] Dashboard segmented by relevant cohorts.
- [ ] Business/payment/data/security risks evaluated.
- [ ] Timebox and clear declare trigger set if not yet declared.

### 20.2. Incident Coordination

- [ ] IC and provisional/confirmed severity clear.
- [ ] Technical Lead, Scribe, and Communications Lead assigned.
- [ ] Workstreams have owners, questions, deliverables, and checkpoints.
- [ ] Shared timeline and decision log in use.
- [ ] Authority for production changes identified.
- [ ] Conflicts resolved via evidence and risk.
- [ ] Customer/support updates have owners and cadence.

### 20.3. Mitigation and Recovery

- [ ] Mitigation uses narrowest safe scope.
- [ ] Approval, risks, stop conditions, and rollback clear.
- [ ] Customer outcomes checked by cohort.
- [ ] Payment/order/data state reconciled.
- [ ] Side effects and support reports monitored.
- [ ] Recovery claims made only when evidence meets gates.
- [ ] Residual actions have owners and checkpoints.

### 20.4. Post-Incident

- [ ] Timeline, hypotheses, and decisions finalized.
- [ ] Analyzed why aggregate dashboards missed the cohort signal.
- [ ] Monitoring/alert gaps have action items.
- [ ] Support intake and customer wording updated.
- [ ] Release/config guardrails reviewed.
- [ ] Actions have owners, priority, due dates, and effectiveness tests.

## 21. Applied Exercises with Solutions

### Exercise A — One Report, Green Dashboard

One customer reports a checkout error; aggregate availability is 99.99%.

**Question:** First reaction?

**Hint:** Acknowledge the report, capture symptom/time window/journey step and safe references; assign a triage owner. Do not dismiss based on the aggregate dashboard.

### Exercise B — Seven Tickets, One User

Support sees 7 tickets, all from the same user/session retrying.

**Question:** How to report breadth?

**Hint:** Deduplicate to one user/session while preserving 7 attempts and each attempt's outcome. Do not count tickets as 7 independent customers.

### Exercise C — One Tenant Affected

Tenant A cohort has 30% failures; overall system is 0.05%.

**Question:** Can an incident be opened?

**Hint:** Assess business criticality, scope, and risk per policy. A low aggregate rate does not preclude an incident on a critical tenant.

### Exercise D — Requests Absent from Backend Logs

Customer reports errors, yet backend logs show no requests.

**Question:** What can be concluded?

**Hint:** Only conclude that requests were not observed in backend logs within the inspected scope/time window. Check client telemetry, gateway, DNS/network, and logging completeness.

### Exercise E — Payments Says Provider Is Normal

Provider status page is green, yet customers still cannot check out.

**Question:** What needs checking?

**Hint:** Correlate provider references, authorization outcomes, payment methods, tenants, regions, and transaction states. Aggregate status pages do not represent every request.

### Exercise F — App Release and Feature Flag

Only app 8.4.2 with a flag enabled fails.

**Question:** Which workstreams coordinate?

**Hint:** Mobile verifies payload/release; Platform verifies effective flags; Data measures cohort; Product/IC evaluates mitigation scope; Payments checks side effects.

### Exercise G — An UNKNOWN Transaction

The app reports failure, yet the customer may have been charged.

**Question:** Instruct them to retry?

**Hint:** No. Reconcile provider/payment/order state first; use idempotency and appropriate support procedures.

### Exercise H — Two Teams Disagree

Mobile claims backend is failing; SRE claims client is not sending requests.

**Question:** What should the IC do?

**Hint:** Split trace boundaries: client creation, network, gateway, API contract, backend processing, and business outcome. Assign owners for each piece of evidence.

### Exercise I — Unknown Severity

Reports exist, but affected user count is unknown.

**Question:** Wait until enough is known to declare?

**Hint:** Use provisional severity based on risk/criticality; set a timebox and escalation triggers. Do not let uncertainty delay responding to payment/data/security risks.

### Exercise J — Product Opposes Disabling Flag

Product fears losing conversion; Operations wants to disable the flag.

**Question:** How to decide?

**Hint:** Weigh continuing impact, blast radius, workarounds, disable scope, stop conditions, and approval. Record rationale and verification.

### Exercise K — Customer Demands an ETA

Root cause is unknown, yet the customer demands a fix time.

**Question:** How to respond?

**Hint:** State verified status, ongoing work, next checkpoint, and next update time. Do not invent an ETA; give an estimate only with confidence and assumptions.

### Exercise L — Dashboard Green After Mitigation

Aggregate metrics are green, yet app 8.4.2 cohort still fails.

**Question:** Recovered?

**Hint:** No. Track cohort outcomes and end-to-end journeys; do not substitute aggregate recovery for affected cohort recovery.

### Exercise M — New Tickets Drop

Support receives no new tickets for 10 minutes.

**Question:** Enough evidence to stand down?

**Hint:** Not without telemetry, synthetic/customer outcomes, and reconciliation. Consider an appropriate window and delayed reports.

### Exercise N — Ownerless Workstream

Data and Support each assumed the other team was analyzing the cohort.

**Question:** How to handle?

**Hint:** IC assigns one accountable owner, deliverable, and checkpoint; records it in the incident record.

### Exercise O — Update Claims Fixed

The feature flag was disabled, but payment reconciliation has not run yet.

**Question:** Does wording need correction?

**Hint:** State mitigation is applied and business/data outcomes are under verification; do not declare fully recovered.

### Exercise P — Customer Sends Screenshot Containing Sensitive Data

A ticket contains card data or PII.

**Question:** What to do?

**Hint:** Restrict access, handle per privacy/security policy, do not copy into incident chat; request redacted references and use secure evidence handling.

### Exercise Q — Two Tenants with Different Symptoms

One tenant experiences timeouts; another experiences missing order confirmations.

**Question:** Merge into one incident?

**Hint:** Use a shared incident when a common dependency/failure mode is suspected, keeping symptoms/cohorts/workstreams separate. Split incidents per policy if causes/scopes are independent.

### Exercise R — Post-Incident Only Raises Aggregate Alert Coverage

The team adds aggregate alerts without adding cohort signals.

**Question:** What gap remains?

**Hint:** Need business journey metrics, relevant dimensions, denominators, client-side telemetry, and synthetic journeys. Test with a small cohort to prove alerts detect it.

## 22. Debrief: What Made Coordination Effective?

After a tabletop or real incident, ask:
- Was the first customer report acknowledged accurately and promptly?
- Did the team confuse aggregate health with universal health?
- Which cohorts were identified and which remained unobservable?
- Were there telemetry blind spots in the client or business journey?
- Who owned customer impact assessment?
- Were workstreams duplicated or omitted?
- Did the IC have full authority and situational awareness?
- Was mitigation too broad or did it create side effects?
- Were customer updates honest about uncertainty?
- Was recovery verified by customer outcome?
- Which actions reduce recurrence likelihood?

## 23. Improvement Tracking Metrics

| Metric | Meaning |
|---|---|
| Time to triage owner | From customer report to triage owner |
| Time to cohort identification | From report to evidenced cohort scope |
| Customer report acknowledgement | Share of reports acknowledged within target |
| Cohort telemetry coverage | Journeys/cohorts with signals adequate for analysis |
| Time to incident declaration | From meeting declare trigger to declaration |
| Workstream ownership coverage | Share of workstreams with accepted owners |
| Hypothesis checkpoint adherence | Share of hypotheses reviewed on checkpoint |
| Customer update timeliness | Share of updates sent on cadence |
| Recovery verification coverage | Share of cohorts with verified business outcomes |
| Post-incident action completion | Improvement actions with owners and effectiveness evidence |

Do not use a single metric to rank Support or On-call. Combine metrics, sample reviews, customer feedback, and incident context.

## 24. What Not to Do

- Do not dismiss reports merely because the aggregate dashboard is green.
- Do not assert all reports belong to one incident without checking symptoms.
- Do not use ticket count as user/attempt count.
- Do not ask customers to repeat transactions that could create duplicate charges/orders.
- Do not send raw customer data over insecure channels.
- Do not let individual teams unilaterally declare root cause.
- Do not make production changes without scope, authority, and rollback.
- Do not declare resolved based solely on API health.
- Do not hide uncertainty or silently edit customer updates.
- Do not close incidents while transaction/data states remain unclear.

## 25. Practical Conclusion

Customer reports are valuable operational signals even when aggregate dashboards have not moved. The task is converting experience into testable evidence: symptom, time window, journey step, cohort, denominator, and business outcome. Then organize workstreams to verify each boundary—client, network, backend, provider, configuration, and data.

Incident Command keeps teams working off one timeline, hypothesis register, and decision log. Support ensures the customer's voice is not lost; Data clarifies cohorts; Engineering and SRE verify technical paths; Product weighs customer trade-offs; Payments/Data protect transaction integrity; Communications maintains accurate messaging. Every mitigation requires scope, authority, risk assessment, stop conditions, and verification.

**A green dashboard cannot replace verifying the customer experience. A well-coordinated incident is one where small signals are heard, evidence is checked, accountability is assigned, and recovery is verified on the exact journey that was affected.**
