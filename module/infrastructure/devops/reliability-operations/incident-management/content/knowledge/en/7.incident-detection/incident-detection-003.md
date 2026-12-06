# Detecting Incidents from Customer Support, Partners, and User Reports

> **Chapter:** Incident Detection  
> **Scope:** DEVOPS_INCIDENT_MANAGEMENT — learning how to turn human-submitted and external signals into a workflow for detection, impact severity classification, Incident Command, investigation, mitigation, recovery verification, communication, and runbook improvement.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Recognize when **support tickets**, **partner notices**, or **user reports** are early signals of a service incident, even when technical dashboards remain green.
2. Design a multi-channel intake process to normalize information, categorize, deduplicate, and route reports to the right on-call responder.
3. Distinguish **unverified reports**, **verified impact**, and **credible risks requiring urgent action**; avoid deciding severity based on ticket volume or emotion alone.
4. Correlate external signals with SLIs, metrics, logs, traces, synthetic monitoring, and business data to verify impact scope and recovery evidence.
5. Coordinate support teams, partner managers, and the Incident Commander on status updates, consistent communication, data protection, blameless postmortems, and drills.

## 2. Why Can Users Detect an Incident Before Monitoring Systems Do?

Imagine a payment gateway returning HTTP 200 with latency under 200 ms, yet some customers' invoices are not recorded due to a status-mapping bug. CPU, RAM, and HTTP 5xx rates are all normal. Users submit tickets saying, "I paid, but my order is still pending"; the payment partner sends a reconciliation discrepancy notice. This can serve as an earlier incident signal than technical alerts.

Even a well-instrumented observability stack has **blind spots**:

- An operation returns technical "success" while producing **wrong business results** or missing data.
- A bug affects only a small cohort: an old app version, specific device, single tenant, network region, or rare payment method.
- Instrumentation observes only internal systems; the issue lies in DNS, ISPs, user devices, SDKs, email/SMS delivery, or a partner's platform.
- Telemetry arrives late, is sampled out, drops data, or lacks instrumentation in a critical segment.
- A new failure mode has no matching SLI or alert rule yet.
- An incident has severe impact on **one critical transaction**, but volume is too low to move aggregate percentages noticeably.

Human reports supply the **"what are users actually unable to finish?"** perspective alongside metrics, logs, and traces. However, **a single ticket does not automatically prove a widespread incident**: the cause could also be usage errors, access permissions, local configuration, a personal device, or an invalid request. You need a fast verification workflow that does not discard early signals merely because technical evidence has not arrived yet.

### 2.1. Distinguishing Three Layers of Information

| Layer | Example | Operational Meaning |
| --- | --- | --- |
| **Report / observation** | "The app keeps spinning on login" | A signal to intake, timestamp, and verify |
| **Impact** | "Valid accounts on iOS 18, app v4.2 cannot establish a session" | Symptom verified for a specific journey and user cohort |
| **Incident** | "Login failure significantly affecting many customers; response actively coordinated" | Operational decision to declare an incident, assign roles, mitigate, and communicate |

The decision to declare an incident must rest on **impact, risk, and urgency** according to organizational policy. Sometimes response must start immediately when a credible risk exists even before full scope is verified—for instance, suspected duplicate charges, data loss, or unavailability of a critical safety function.

## 3. External Signal Sources to Monitor

| Channel / Source | Common Signals | Strengths | Blind Spots and Biases to Watch |
| --- | --- | --- | --- |
| **Support ticket system** (email, chat, hotline, help desk) | Users state failed action, error code, timestamp, screenshots | Direct scenario description; follow-up possible to reproduce | Lags behind failure time; duplicate tickets; most affected users never file a ticket |
| **Customer Success / account management** | An enterprise customer or key integration flow is blocked | Spots impact on business workflows, batches, or dedicated tenants | Managed accounts report faster than self-serve cohorts |
| **Technical / business partners** | Failing callbacks, rejected webhooks, reconciliation mismatches, API anomalies | Observes the boundary between two systems; often provides transaction IDs and timestamps | Partners may report internal faults with no user impact yet, or notify late |
| **Vendor status pages / notices** | Provider confirms outage, regional degradation, or API issue | Confirms upstream events, helps forecast risk | Does not confirm your service is affected if fallbacks work or the feature is unused |
| **App reviews, communities, social media** | Multiple users citing identical symptoms and update timestamps | Can surface issues among users who do not contact support | Unverified identity and timestamps; prone to amplification or repetition |
| **Internal frontline reports** | Operations, sales, or store staff report real workflows failing | Shows impact at specific locations or processes | Must distinguish device, connectivity, and operator errors from platform bugs |
| **In-product feedback** | "Report bug", failed survey, issue button | Directly captures screen context, app version, and failing step | Feedback channel itself may break when the app fails to load |

**Signal intake should be multi-channel while converging on one shared aggregation point.** Support, partner teams, and operations may use different tools, but there must be a clear route to turn a credible suspicious report into an **incident candidate** visible to on-call.

### 3.1. High Report Volume Does Not Equal High Impact

Ticket count is a **biased indicator**, not a random sample of users:

- 200 tickets could come from 10 people repeatedly asking for updates, or from a major outage.
- A single ticket from a partner handling millions of transactions may represent massive impact.
- Users may stay silent because they cannot find a contact channel, churn immediately, or wait for recovery.
- Public incident communications can cause ticket volume to spike **after** impact has already subsided.
- A security flaw, wrong balance, or data loss can be severe even with only one initial piece of evidence.

Therefore, track **estimated affected users/units, blocked journeys, severity, duration, and independent evidence**, while recording the confidence level of every estimate.

## 4. Designing Report Intake and Normalization

The intake process exists so frontline responders **do not need to diagnose root cause before raising a suspected incident**. Customers and support agents may not know service names or trace IDs; forms should help them capture **symptoms** and **evidence** first.

### 4.1. Minimum Data to Collect

| Data Group | Suggested Fields | Purpose |
| --- | --- | --- |
| Source and timing | `source`, `report_id`, `reported_at`, `first_observed_at` | Trace the report and build a timeline; separate start time from receipt time |
| Journey and symptom | `journey`, `user_visible_symptom`, `expected_result`, `actual_result` | Identify what users cannot complete |
| Preliminary scope | product, region, platform, version, affected tenant/cohort (if known) | Narrow scope and detect small broken cohorts |
| Diagnostic data | sanitized error code, request/correlation ID, timestamp, repro steps | Link to metrics, logs, and traces |
| Impact | **estimated** affected users or transactions, disruption level, workaround availability | Support severity assessment |
| Verification state | `unverified`, `reproduced`, `corroborated`; verification source | Prevent turning guesses into conclusions |
| Ownership | intake owner, service owner, on-call, incident ID if opened | Prevent dropped reports across shift handoffs |
| Follow-up tracking | acknowledgment timestamp, next update due, link to original ticket | Ensure consistent feedback loops |

**Never require customers to send sensitive data to prove an incident.** When evidence is needed, direct them to a secure channel and collect only the minimum required. In shared summaries, use ticket IDs, regions, error classes, and access-controlled correlation IDs instead of names, emails, phone numbers, payment details, or transaction contents.

### 4.2. Suspected Incident Intake Template

Example JSON **with personal data redacted** to illustrate structure. Values are hypothetical:

```json
{
  "report_id": "SUP-2026-1042",
  "source": "support_chat",
  "reported_at": "2026-12-01T03:08:00Z",
  "first_observed_at": "2026-12-01T02:55:00Z",
  "first_observed_at_confidence": "reported_by_user",
  "journey": "checkout_confirmation",
  "symptom": "Payment confirmed but order remains pending",
  "expected_result": "Order completes within 2 minutes",
  "observed_result": "Waiting over 8 minutes",
  "scope": {
    "region": "region-a",
    "platform": "mobile_web",
    "app_version": null
  },
  "diagnostic_reference": "CORR-REDACTED-01",
  "affected_operations_estimate": null,
  "evidence_state": "unverified",
  "suspected_incident": true,
  "intake_owner": "customer_support_on_duty",
  "related_incident_id": null,
  "next_update_due_at": null
}
```

Real data must comply with organizational authorization, retention, and data-protection policies; the example above does not mandate one universal JSON schema for every tool.

### 4.3. Recording Accurate Timestamps to Avoid Timeline Distortion

A report usually carries several timestamps:

1. **When the user observed the failure** (`first_observed_at`): may be an estimate; record source and confidence.
2. **When the user submitted the report** (`reported_at`): may happen hours after the error.
3. **When support received it or spotted an abnormal pattern** (`intake_detected_at`).
4. **When on-call acknowledged and opened the incident** (`acknowledged_at`, `incident_opened_at`).
5. **When impact actually started** (`impact_start_at`): may be refined later while investigating telemetry and timelines.

Never automatically set `impact_start_at = reported_at`. Separating these milestones helps evaluate detection lag without unfairly blaming support staff or users.

## 5. Turning Multiple Reports into One Actionable Signal

### 5.1. Classifying by Symptom and Journey

A simple taxonomy understood by both support and operations might include:

- **Unavailable:** page load failures, login failures, DNS, connectivity.
- **Cannot complete journey:** checkout, order placement, request submission, report export.
- **Wrong result:** inconsistent data, wrong balance, wrong status, authorization bugs.
- **Unusually slow:** timeouts, sluggish actions, slow sync, queue backlog.
- **Integration disruption:** missed or mishandled webhooks/callbacks, partner API changes.
- **Safety and security:** suspected data loss, data exposure, unauthorized access; route through a **dedicated security process** if applicable.

These labels do not replace severity definitions. They help group reports sharing similar symptoms even when reporters use different wording.

### 5.2. Proper Deduplication

The following tickets may belong to the same incident:

- "Paid, but order is still pending."
- "Order did not update after bank confirmed deduction."
- "Success callback from payment gateway failed to move order to completed."

Consider grouping by **journey + symptom + time + region + version + dependency** with an owner verifying the grouping. Preserve links to individual reports so support can reply individually; never close or delete original tickets simply because they were linked.

Beware of two opposite mistakes:

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Merging all "payment failed" errors into one | Masks two independent causes, e.g., bank timeout and UI bug | Compare timestamps, regions, failing steps, providers, versions, traces, and reconciliation |
| Failing to group reports sharing one cause | Repeated pages, duplicate on-call work, inconsistent messaging | Use a shared incident ID, symptom groups, one coordinator, and cross-linked tickets |

**Automated clustering alerts are investigation leads, not final proof.** For social media reports or AI-classified content, verify authenticity and provenance; do not treat many similar posts as independent users.

### 5.3. Detecting Anomalies Without Losing Rare Signals

Illustrative rules include:

- **Multiple similar reports in a short window** from distinct customers/intake channels.
- **Partner confirming widespread webhook failures** or significant reconciliation discrepancies.
- **A single high-risk report** such as suspected double charging, data loss, broken permissions, or a critical function completely down.
- **Reproducible report** confirmed independently by synthetics or telemetry.
- **A new release** showing a higher ticket-to-activity ratio than the same cohort had prior to release.

Ticket-count thresholds must be tuned to traffic, product specifics, and business hours; there is no universal rule like "5 tickets in 10 minutes is always SEV1." Off-hours systems must have escalation paths so severe signs are not missed just because support shifts are unstaffed.

## 6. Triage: Verifying Quickly Without Waiting for Complete Proof

Upon receiving a suspicious report, on-call responders should answer in order:

1. **What is the symptom?** Record the action, expected result, and actual result; avoid jumping straight to "the database is broken."
2. **Has anyone verified it?** Check multiple independent reports, controlled reproduction, SLIs, RUM, synthetics, logs/traces, business outcomes, or partner data.
3. **Who and what is affected?** Critical journey, estimated operations or customers, region, platform, tenant, timeframe.
4. **Is impact ongoing or over?** Check recent trends and latest timestamps; do not treat old tickets as proof an outage is still active.
5. **If true, what is the cost of waiting?** Irreversible loss, wrong data, duplicate transactions, blocked urgent functions, or reporting obligations.
6. **Should an incident/escalation open immediately?** Record the decision, owner, re-check time, and escalation path.

```mermaid
flowchart TD
    A[Report from Support / Partner / User] --> B[Record Source, Timestamp, Symptom]
    B --> C[Group Reports and Find Related Incidents]
    C --> D{High-Risk Indicators?}
    D -- Yes --> E[Escalate Immediately per Policy]
    D -- Unclear --> F[Verify via Telemetry, Partner, and Safe Repro]
    F --> G{Credible Impact or Risk?}
    G -- Yes --> E
    G -- Insufficient Evidence --> H[Assign Owner to Monitor, Gather Data, Set Re-check Time]
    E --> I[Assess Severity and Activate Incident Command as Needed]
    I --> J[Mitigate and Send Communication Updates]
    J --> K[Cross-Check User Experience and Business Outcomes]
    K --> L[Recover, Postmortem, and Improve Detection Sources]
    H --> F
```

An **unverified** report must never be deleted or left drifting. It needs an owner, a re-check time, and escalation triggers. Conversely, for indicators of data loss or serious safety impact, response coordination can begin while verification continues.

### 6.1. When Dashboards Are Green While Customers Report Errors

Investigate in practical order:

| Hypothesis | How to Check | Evidence That Refutes or Supports |
| --- | --- | --- |
| Bug affects only a small cohort | Filter SLIs/RUM by region, tenant, version, device | Cohort error rate rises while global metrics remain flat |
| HTTP succeeds while business fails | Cross-check final states, events, and confirmed transactions | Many HTTP 200/202 responses while completion rate drops |
| Failure at external network/access edge | Multi-region/multi-network synthetics, client telemetry, CDN/DNS | Timeouts restricted to specific ISPs/regions |
| Partner processing slowly or inaccurately | Check official status, partner notices, timeouts/retries, reconciliation | Queue age rises, webhook backlog, partner error codes |
| Telemetry itself is missing | Check ingestion, scrapes, exporter/probe heartbeats | Zero samples while users still report impact |
| Report stems from local/account issue | Reproduce with test account, inspect verified config/permissions | No broader signal; failure isolated to one local condition |

Never ask customers for passwords, OTPs, tokens, card numbers, or sensitive content; never post screenshots containing PII in public incident channels. If an individual transaction must be checked, use permissioned support workflows and post only **aggregated conclusions** in the shared timeline.

### 6.2. Evidence Matrix and Confidence Levels

Keep **observed facts** separate from **hypotheses**:

```text
Observed:
- 12 pending checkout reports across 3 intake channels in 15 minutes
- 2 regions show lower completion rate (SLI dashboard)
- Partner confirms success callbacks were sent
- Consumer logs show "schema_validation_failed" since deploy

Hypothesis (unconfirmed):
- New consumer version rejects callback payload

Next test / evidence:
- Compare payload schema and logs across previous/current versions
- Run controlled synthetic transaction and verify final status

Decision:
- Open incident due to critical journey degradation
- Assign consumer engineer to investigate and support lead for updates
```

This structure helps the Incident Commander provide status updates without prematurely asserting root cause.

## 7. Assessing Severity from Impact, Not Ticket Count

Severity follows organizational policy; criteria commonly weighed together include:

- **Affected function:** login, payment, access to essential data, report exports, partner integrations.
- **Disruption level:** total unavailability, reduced success rate, slowness with an available workaround.
- **Scope:** count and segment of users, transaction share, regions, tenants, dependent systems.
- **Duration and trend:** expanding, stable, or subsiding.
- **Loss risk:** duplicate financial transactions, lost/wrong data, broken access boundaries, legal or safety impact.
- **Recoverability:** rollback, failover, workaround, and how long it takes to clear backlogs and residual effects.

| Illustrative Scenario | Why It Matters | Recommended Action |
| --- | --- | --- |
| One user reports "charged twice," backed by reconciliation proof | Risk of irreversible transaction error despite low ticket count | Escalate urgently, verify independently, contain repeat risk; apply incident policy |
| Hundreds of comments disliking UI with no confirmed functional failure | High feedback volume, unclear operational incident | Triage with product/support and monitor; open incident only if functional degradation is found |
| Partner reports API errors, but fallback keeps SLIs normal | Risk of degraded redundancy, users may not be failing yet | Inspect redundancy, capacity, and blast potential; set response by risk |
| One enterprise tenant cannot access critical reporting data | Small affected group, high business impact | Triage per service commitments and concrete impact; do not dismiss as non-widespread |
| Report of data leak or broken authorization | Security and privacy risk with potential compliance duties | Trigger appropriate security/incident path, preserve evidence, restrict data sharing |

**Do not arbitrarily assign "SEV1/SEV2" to the examples above**, as severity names and thresholds are organization-specific. What matters is having clear policy, final decision makers, escalation paths, and re-evaluation criteria.

## 8. Coordinating Support, Partners, and Incident Command

A unified workflow ensures frontline teams can raise signals and receive outcomes. Reference role split:

| Role | Key Responsibilities in Detection and Response |
| --- | --- |
| **Support / Customer Success** | Record symptoms and timestamps; spot anomalies; summarize cohorts; protect customer info; intake/update tickets |
| **Partner manager / integration owner** | Verify partner notices, partner-side scope, API/contract conditions; maintain a single point of contact |
| **On-call / service owner** | Cross-check telemetry, reproduce safely, assess impact and incident thresholds; propose technical hypotheses |
| **Incident Commander (IC)** | Coordinate active incident: align severity, owners, priorities, update cadence, mitigation decisions, and recovery criteria |
| **Technical lead / operations** | Investigate logs/traces/configs/deploys, execute coordinated mitigations, and verify technical recovery |
| **Communications lead** (if assigned) | Synchronize internal, support, partner, and status-page notices based on verified facts |

In smaller organizations, one person may hold multiple roles, but **decision authority and communication ownership must remain explicit**. Avoid two common pitfalls: support assuming engineering saw the report when no one owns it, or engineering fixing the issue without telling support so users keep receiving outdated replies.

### 8.1. Handoff Flow from Ticket to Incident

```text
Support/Partner intake
  → record symptom, timestamp, source, and minimal evidence
  → check open incidents, link tickets with matching symptoms
  → send incident candidate to designated on-call channel
  → on-call acknowledges receipt and decides verification/escalation
  → if incident opened: create incident ID and link all related tickets
  → IC assigns investigators and communications lead
  → update support/partner progress from a single source of truth
  → post-recovery: track backlogged cases and reply to individual tickets
```

**Minimum handoff** includes: symptom, affected function, timeline, report count and confidence, cohort, key risks, links to redacted evidence, related incident if any, owner, and next steps. Never force support staff to find technical root cause before escalating.

### 8.2. Managing Partner Reports

For payment gateways, email/SMS providers, IdPs, data warehouses, or external systems, maintain:

1. **Operational directory:** incident channels, emergency lines, and backup contacts; verify periodically.
2. **Integration map:** which APIs/webhooks are critical, which dependencies have fallbacks, failure criteria, and linked dashboards.
3. **Verification path:** distinguish a partner reporting a global outage from your own flow actually being impacted; cross-check notices, callbacks, and business events.
4. **Change tracking:** log when partners rotate APIs, certificates, schemas, rate limits, IP allowlists, or maintenance windows.
5. **Post-recovery reconciliation:** ensure no transactions, messages, or webhooks were dropped or duplicated.

A partner notice saying "partner has recovered" is only one piece of evidence. Your service must still verify **user journeys and backlogged data**.

## 9. Communicating When Root Cause Is Unknown

Support and engineering teams must distinguish:

- **Confirmed:** some users cannot complete checkout; pending operations rose starting around 10:05; on-call is investigating.
- **Unconfirmed:** whether the cause is a partner, a specific deploy, or data loss.
- **Actions taken:** disabled a feature, rolled back, contacted partner, draining backlog.
- **Next steps:** verifying transaction states, measuring SLIs, updating at the stated time.

Good messages answer "what are users experiencing?", "is there a safe workaround?", "what is the operations team doing?", and "when is the next update?". Publish an ETA only when backed by credible evidence and approved by the coordinator.

### 9.1. Report Acknowledgment Template

```text
We have received your report that [feature / journey] is
experiencing [known symptom]. Our engineering team is checking
the scope and cause. Your reference ID is [ticket ID].

While we investigate, if you have already submitted payment but do not
see a final status, please avoid submitting duplicate payment attempts.
We will post an update on [channel] by [timestamp].
```

The template above fits a checkout scenario carrying **duplicate payment risk**; it is not a universal message for every incident. Any suggested workaround must be verified as safe and accurate for the actual system.

### 9.2. Internal Escalation Template

```text
[INCIDENT CANDIDATE] checkout_confirmation

User experience: payment reports complete, but order stays pending.
First reported: around 10:05 (first impact time not yet verified).
Sources: 8 tickets across 2 channels + 1 partner notice.
Impact: at least 8 independent reports; total affected transactions unknown.
Verified: completion SLI dropped in region-a; HTTP 5xx unchanged.
Unverified: cause from callback schema after deploy.
Risk: retries may cause duplicate charges.
Links: [dashboard], [redacted tickets], [runbook].
Intake owner: [support on-duty]; paged on-call: [responder].
Request: verify incident declaration and guidance for handling pending transactions.
```

Never attach customer payment details, secrets, or private chat transcripts to shared coordination channels.

### 9.3. Single Source of Truth

Once an incident is open, all channels must reference **one timeline, one impact summary, and one current status**. The coordination document should record:

- Incident ID, owner, current severity, and any changes.
- Confirmed symptoms, cohorts, impact, and confidence level.
- Applied mitigations, observed results, and remaining risks.
- Update cadence for internal teams, support, partners, and users.
- Instructions for handling cases that do not self-heal.

Set update intervals based on severity and organizational coordination capacity. **Do not go silent just because root cause is unknown**: share verified scope and active verification steps.

## 10. End-to-End Example: Payment Partner Reports Error Before Infrastructure Metrics Turn Red

### 10.1. Hypothetical Context

A retail platform receives payment results via callbacks from a partner. After the application team updates status mapping, most APIs still return 200/202, yet order status never transitions to "paid." Partner notices and tickets arrive before existing alert rules fire. All timestamps and figures below are **for learning only**.

| Time | Detection Source | Data and Decision |
| --- | --- | --- |
| **09:00** | Production system | On-time checkout completion around 99.9%; synthetics green |
| **09:04** | Service change | New callback mapping version deployed |
| **09:09** | Partner | Reports a batch of callbacks sent successfully with no corresponding business status acknowledgement |
| **09:11** | Customer support | First ticket: "charged, order still pending"; support logs timestamp and tags `checkout_confirmation` |
| **09:14** | Another support channel | Four similar reports, same region and payment method; escalates incident candidate to on-call |
| **09:16** | Engineering | HTTP 5xx still low; slicing business SLI by payment method shows completion dropped to 84% in that cohort |
| **09:18** | IC / on-call | Confirms impact, declares incident per process, assigns investigation and comms |
| **09:23** | Logs / traces | Logs show `status_mapping_unknown`; traces show callback received without order state transition |
| **09:28** | Mitigation | Rolls back mapping, blocks non-idempotent retries, begins reconciling stuck transactions |
| **09:40** | Verification | Synthetics and cohort SLI recover; pending transactions categorized, processed, or placed on watch list |
| **09:55** | Support / partner | Aligns status confirmation, handling plan for remaining cases, and final update time |

### 10.2. Lessons Learned

The **first signals** came from the partner and support, revealing **real business outcomes** rather than CPU. Global metrics hid the affected cohort; slicing SLIs by payment method verified it. Logs and traces located the failure mechanism; synthetics and reconciliation proved recovery.

At incident closure, the incident report should document:

- When **actual impact**, **first report**, **on-call detection**, **incident declaration**, and **user recovery** occurred.
- Why initial telemetry missed it (missing business SLI or cohort), where handoff lagged, and what worked well.
- Which ticket intake rules aided detection, which partner channels worked, and support training gaps.
- Concrete action items: add callback completion alerts, anti-duplicate-retry runbook, per-journey report dashboard, and a drill with owners and verification due dates.

A **blameless** postmortem inspects system design, measurement blind spots, and coordination; avoid blaming individuals for "not seeing metrics" when the required metrics were never built.

## 11. Measuring the Quality of Report-Driven Detection

Measure whether reports reach the right owner, get verified promptly, and reduce user impact duration. The following metrics are for **process improvement**, not evaluating individual performance by ticket count.

| Metric | Interpretation | Risk of Misuse |
| --- | --- | --- |
| **Time to intake** | From when a user submits a report until the support system/channel intakes it | Depends on channel measurability and staffing hours |
| **Time to acknowledge / route** | From intake until on-call or owner confirms receipt | Can look very short even if nobody follows through afterward |
| **Time to detect (TTD)** | From estimated impact start until the organization recognizes an incident | Start time is often uncertain; record source and estimate range |
| **Time to mitigate / recover** | From impact start until impact reduction / confirmed recovery | Separate mitigation from full recovery, including backlog |
| **Share of incidents detected via support/partner** | How many incidents had their first signal from external channels | A rising share may reflect strong support coverage **or** missing telemetry |
| **Correctly linked report rate** | Accuracy of grouping, cross-linking, and assignment | Over-grouping can mask a second independent cause |
| **Overdue unowned report rate** | How many suspected reports wait without an owner | Measuring count alone may incentivize closing tickets prematurely |
| **User-side recovery verification rate** | How many incidents include synthetic/SLI/domain outcome proof post-mitigation | Do not force a single metric source on every service |

### 11.1. Three Distinct Timestamps Not to Conflate

```text
09:04  Impact start (inferred after investigation)
09:11  First user ticket submitted
09:14  Support spots multiple reports sharing the same symptom
09:16  On-call confirms impact, initiates response flow
09:40  SLI and synthetics recover
09:55  Backlog/reconciliation complete
```

This example can report **time from impact to detection** of roughly 12 minutes (09:04→09:16), provided the impact start time is credible. **Time to experience recovery** is roughly 36 minutes (09:04→09:40), while full reconciliation takes longer. Any published metric must state its definition; never default to using the first ticket timestamp as the incident start time.

### 11.2. Upgrading from Manual Processes

A practical improvement roadmap:

1. Define a symptom taxonomy and short intake template usable by support, partner managers, and on-call.
2. Establish an incident-candidate routing channel, primary/backup rotation, and shift handoff cadence.
3. Auto-cluster duplicate reports using sanitized signals, while always letting owners split or edit groups.
4. Link tickets to SLI dashboards and permissioned trace/log lookups via correlation IDs.
5. Build triggers for high-risk situations and missing telemetry, not just "ticket count above threshold."
6. Periodically review incidents where **customers reported before technical alerts fired**, close SLI/synthetic blind spots, and update runbooks.
7. Run drills covering multi-channel reports, partner outages, single-cohort bugs, and "false-green dashboard" scenarios.

You do not need AI to run a solid process. If automated classification is used, include accuracy checks, data-protection controls, and the ability for responders to override tool decisions.

## 12. Hands-On Exercise: "Users Report Login Loop While Dashboards Stay Green"

### 12.1. Scenario

A new mobile app version begins rolling out at 08:00. By 08:35, support receives 3 tickets: "after logging in, it returns to the login screen." At 08:38, an SSO partner manager reports multiple OAuth sessions rejected at the redirect callback step. Dashboards track only CPU, HTTP 5xx, and identity API availability, all green.

By 08:45, 10 more reports arrive, mostly on one mobile platform. Whether data loss occurred is unknown. All data in this exercise is hypothetical.

**Tasks:**

1. Draft an incident candidate including source, timestamps, symptom, preliminary cohort, current evidence, unknowns, and recommended next steps.
2. Name three independent verification checks to distinguish a service outage from a single user group's misconfiguration.
3. Evaluate which factors decide whether to declare an urgent incident and which factors **should not** be used as the sole basis.
4. Describe the responsibilities of support, the SSO partner, on-call, and the Incident Commander if an incident is declared.
5. Propose recovery verification criteria and a user-facing update message while root cause remains unknown.
6. Choose three improvements so a similar issue is detected earlier next time.

### 12.2. Suggested Solution

- **Incident candidate:** "Login loop on mobile app after SSO callback step; first reported at 08:35, partner reported OAuth redirect rejections at 08:38; suspected cohort is new app version; total impact rate unknown." Attach sanitized ticket links and the partner notice; do not declare the deploy as root cause before verification.
- **Verification:** slice login completion SLI by `app_version/platform` and OAuth step; run synthetic login with a test account on the affected flow; inspect callback traces/logs, OAuth statuses, and redirect URI config; cross-check partner data.
- **Triage:** if legitimate users cannot log in on a significant cohort with real impact and expansion risk, activate an incident per policy. Neither **13 tickets** nor **green CPU** alone dictates severity.
- **Roles:** support aggregates, links tickets, and updates users; partner verifies IdP feedback and scope; on-call verifies/mitigates; IC maintains timeline, coordinates rollback or config fixes once evidence suffices, and approves communications.
- **Recovery:** login SLI on the affected version returns to threshold, end-to-end SSO tests pass on representative device cohorts, no loop recurrence, new tickets drop, and stuck login sessions are addressed if needed.
- **Improvements:** add end-of-journey login success SLI, multi-flow SSO synthetics, partner/support routing directly to on-call, and triggers for anomalous spikes in matching symptom tickets.

### 12.3. Organizational Adoption Checklist

- [ ] Channels exist to receive signals from support, Customer Success, partners, and users, with clear on-call schedules by hour.
- [ ] Intake forms record symptom, timeline, scope, evidence source, and verification state without collecting excessive PII.
- [ ] A symptom taxonomy and report-to-incident linking/grouping mechanism exist, with ability to split distinct causes.
- [ ] Escalation criteria rest on impact/risk, covering **single high-risk reports** and off-hours coverage.
- [ ] Cross-check paths exist to SLIs, RUM, synthetics, logs/traces, business events, and partner status.
- [ ] Incident Command assigns technical, communications, and support/partner leads; all channels pull from one shared status.
- [ ] Rules govern customer data, secrets, and sensitive evidence in tickets, logs, and incident channels.
- [ ] Recovery verification criteria reflect user experience, including backlogged transactions.
- [ ] Postmortems inspect the lag from first report to response decision and update runbooks/drills.

## 13. Key Takeaways

**Customer support, partners, and user reports are part of the incident detection system.** They expose failures that infrastructure metrics or HTTP statuses may miss. Intake them with structure, deduplicate with verification, evaluate by impact and risk, route to on-call, and correlate with telemetry to investigate and verify recovery. A sound process preserves reporter trust and context, gives the Incident Commander a reliable picture, and turns blind spots into owned improvements.
