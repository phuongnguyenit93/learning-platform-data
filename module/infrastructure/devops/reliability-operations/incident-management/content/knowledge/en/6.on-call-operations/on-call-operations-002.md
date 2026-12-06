# Preparing Minimum Readiness Before Joining an On-Call Rotation

## Learning Objectives

After this lesson, learners will be able to:

- Explain what **being ready for on-call operations** means, as distinct from merely having a name added to a schedule or holding a production account.
- Identify mandatory knowledge, skills, tools, and permissions required for an initial alert responder.
- Execute the workflow for receiving alerts, assessing impact, using runbooks, mobilizing support, and handing over accountability when needed.
- Prepare secure access, communication channels, work environments, and reactions when a primary tool is unavailable.
- Complete practical drills with observable pass criteria before independent on-call duty; know when to stop and request support.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module's goal is managing service incidents from **detection, impact severity classification, Incident Command, investigation, mitigation, and recovery verification** through **emergency communications, blameless postmortems, runbook improvements, and response drills**. The capabilities below serve as the baseline so newcomers can join that workflow safely.

> **Principle:** On-call readiness does not mean having to solve every incident alone. The on-call responder must **recognize the problem, assess risk, take permitted actions, and summon the right people promptly**, even before finding the root cause.

## 1. What Does "Qualified for On-Call" Mean?

A person is considered ready to join an on-call rotation when they can demonstrate, within the context of the assigned service, that they:

1. **Receive alerts:** pager and backup channels work, and they understand which alerts require immediate response.
2. **Know the support scope:** understand services, environments, dependencies, committed hours, and out-of-scope requests.
3. **Estimate impact:** distinguish infrastructure signals from customer experience, assign initial severity, or state what is unknown.
4. **Investigate safely:** know how to open dashboards/logs/traces and run permitted diagnostic steps in the runbook.
5. **Mitigate under control:** know which actions they may execute independently, which require approval, and how to stop or roll back.
6. **Coordinate response:** declare or trigger an incident per criteria, summon backup/SME/Incident Commander (IC), and report clearly.
7. **Maintain continuity:** keep concise logs, monitor recovery criteria, and hand over shifts and open work.

All seven criteria must be **verified via hands-on actions or drills**, not just theoretical answers. Having dashboard access without knowing where to find relevant metrics is insufficient; memorizing a manager's name without being able to reach them via the escalation path is also insufficient.

### 1.1. Distinguishing "Eligible to Shadow" vs. "Qualified for Independent On-Call"

| Status | Participation mode | Requirements |
| --- | --- | --- |
| **Trainee** | Learning architecture, runbooks, security, observing shifts | Not yet accountable for production pager |
| **Shadow** | Pairing alongside an experienced responder, observing decisions and flow | Appropriate access environment; no unapproved independent actions |
| **Paired practice** | Independently analyzing alerts and proposing actions, with a qualified mentor reviewing/co-piloting | Completed core exercises; clear mentor escalation path |
| **Independent (primary eligible)** | Eligible to stand as primary for the certified scope | Met entry criteria, completed drills, holds valid access and pager |
| **Specialized support (domain SME/backup)** | Handles an assigned technical component | Domain expertise matching the supported area; does not automatically cover all services |

These levels are a **suggested model** for an internal program, not universal titles or industry certifications. Teams may adjust the number of tiers, but must publish who is authorized to go primary independently on **which service**, avoiding assumptions like "already on-call for API A, therefore ready for database B."

### 1.2. Boundaries of Accountability

The initial responder is the **first intake and technical coordination point**. They are not by default the owner of every dependency, public spokesperson, emergency change approver, or IC. In major incidents, roles are typically separated:

- **Primary responder:** examines symptoms, checks signals, mitigates within authority, provides data.
- **Backup/SME:** assists with parallel investigation, handles assigned components, replaces primary if primary cannot continue.
- **Incident Commander:** holds the big picture, assigns tasks, manages update cadence, and decides on escalation.
- **Communications lead:** updates stakeholders/status pages based on verified facts and organizational policy.

If one person holds multiple roles in a small incident, record which roles they are covering. When impact is large, summon support so you are not fixing the issue while simultaneously coordinating all communications alone.

## 2. Understanding the Service Before Taking the Pager

### 2.1. Minimum System Map

A newcomer should be able to explain the execution path of at least **one critical user request**. For example, with a hypothetical Payment API service:

~~~mermaid
flowchart LR
    U["Customer"] --> LB["API Gateway / Load Balancer"]
    LB --> API["Payment API"]
    API --> DB[("Payment Database")]
    API --> MQ["Event Queue"]
    API --> PSP["Payment Provider"]
    API --> OBS["Metrics / Logs / Traces"]
    MQ --> WK["Settlement Worker"]
~~~

A diagram is sufficiently useful when the responder can answer:

- **Essential functions:** creating payment orders, receiving results, reconciliation, or refunds; which journeys determine user experience?
- **Ownership boundaries:** which team operates the API, shared database, queue, gateway, and provider integrations?
- **Notable failure modes:** provider timeouts, database connection exhaustion, queue buildup, stopped workers, bad deployments, expired certificates.
- **Health indicators:** transaction success/failure, latency, error rate, saturation, queue lag, synthetic test results, and business metrics if available.
- **Deployment scope:** regions, clusters, namespaces, production/staging environments, and links to the service catalog.

A common pattern in multi-team incidents is **symptoms appearing in Payment API while the cause involves the database or external provider**. The responder must know how to page dependency owners while retaining accountability for their own service's impact until a confirmed handover occurs.

### 2.2. Understanding SLIs, SLOs, and Impact Criteria

- **SLI (Service Level Indicator):** measurement of health from the service perspective, e.g., payment success rate or request latency.
- **SLO (Service Level Objective):** target for an SLI over a defined window; guides risk trade-offs and prioritization.
- **Alert:** a signal requiring observation/investigation; not every alert is an incident.
- **Severity:** actual or projected level of impact on customers, business operations, data, and safety.

Responders must not only read CPU or pod restarts. For instance, 95% CPU might not yet affect transactions, whereas a configuration error causing 30% of payments to fail demands immediate action even if CPU looks normal. **Classify incidents by impact and risk**, grounded in your organization's official Sev definitions. When information is incomplete, state a provisional severity and actively seek verifying data.

### 2.3. Key Documentation to Locate

| Document | What the responder needs to extract |
| --- | --- |
| Service catalog and dependency map | Who owns the service, its dependencies, and contact paths |
| Alert-specific runbooks | Verification, diagnosis, mitigation, stop conditions, and summoning support |
| Dashboards and log/trace tools | SLIs, errors, latency, success rate, symptoms by region/version |
| On-call schedule and escalation policy | Who is primary, backup, IC/SME, ACK deadlines, fallback channels |
| Severity and incident declaration policy | When to open an incident, who can trigger it, update cadence |
| Change/rollback procedures and access rights | Safe actions, required approvals, change log source |
| Recovery docs and past postmortems | Previously seen failures, recovery verification methods, testable hypotheses |

**Hands-on check:** ask the learner to locate docs from the internal portal without giving direct URLs, then identify the matching runbook for a hypothetical alert. Broken links or missing read permissions are preparation defects to fix before going on call.

## 3. Mastering the Alert Intake and Triage Path

### 3.1. Path from Signal to Responder

~~~mermaid
flowchart TD
    M["Metrics / Logs / Synthetics"] --> A["Alert rule and impact assessment"]
    A --> R["Routing by service, severity, support hours"]
    R --> P["Page primary"]
    P --> ACK{"Valid ACK?"}
    ACK -- "Yes" --> TRIAGE["Triage and respond"]
    ACK -- "No, past deadline" --> B["Page backup / next tier"]
    B --> TRIAGE
    TRIAGE --> DEC{"Meets incident criteria?"}
    DEC -- "Yes" --> IC["Activate incident / IC / SME"]
    DEC -- "No" --> T["Monitor or handle via ticket"]
    IC --> REC["Mitigate and verify recovery"]
~~~

Responders must distinguish:

- **Notification:** may be email/chat, not yet requiring urgent action.
- **Page:** an alert requiring the accountable responder to acknowledge and assess within a defined deadline.
- **ACK (acknowledge):** accepted initial handling responsibility; **does not mean resolved**.
- **No-ACK escalation:** tooling automatically calls the next tier upon timeout.
- **Capability escalation:** primary has ACKed but proactively summons backup/SME/IC due to high impact, missing permissions, skill gap, or concurrent incidents.

ACK timeouts, escalation order, and on-call hours vary by system. Before the first shift, newcomers must read the active policy rather than memorizing a generic threshold from training examples.

### 3.2. Four Initial Triage Questions

Upon receiving a page, the responder should capture four areas of information, even if initial answers are "unknown":

1. **Is there real impact?** What do SLIs, synthetic checks, customer reports, and correlated signals show?
2. **Who and where is affected?** Production or staging, region, customer segment, critical function, failed transaction ratio.
3. **Since when, and is it growing?** Start timestamp, 5–30 minute trend, relation to recent changes/deployments.
4. **Are there other urgent risks?** Data loss, corrupted transactions, security signs, cascading to other services, or inability to isolate.

Do not wait to know the root cause before declaring an incident if **impact already crosses the threshold**. Provisional details can be corrected later as long as confidence levels are stated. Conversely, avoid paging multiple teams merely over one odd metric before doing minimal impact checks.

### 3.3. Sample First-15-Minute Response Milestones

The milestones below are **for practice only**; they do not replace organizational SLA deadlines.

| Illustrative milestone | Expected behavior | Evidence |
| --- | --- | --- |
| 0–2 minutes from page | ACK with personal account; review service, severity, runbook link | ACK event and correct recipient |
| 2–5 minutes | Check SLIs, dashboards, and signs of customer impact | Observed impact noted, unverified parts flagged |
| 5–10 minutes | Check recent changes, localized errors; pick safe diagnostic step | Log of symptoms/hypotheses and owner |
| Within first 15 minutes | If threshold met: open incident, summon IC/backup/SME; otherwise: set next step and monitor | Clear coordinator and update cadence |

When facing an incident with severe impact right away, **trigger the incident and summon support immediately** without waiting through this sample sequence.

## 4. Preparing Tools and Secure Access

"Having an account" is only the starting point. Responders must actually be able to use core tools within their assigned scope via approved methods.

### 4.1. Tool Readiness Matrix

| Category | Minimum pre-shift requirement | Verification method |
| --- | --- | --- |
| **Pager** | Added to right schedule/alert group, device notifications enabled, emergency contacts accurate | Send controlled test page, verify ACK and escalation path |
| **MFA/VPN/SSO** | Can sign in to right environments from authorized device | Test auth before shift; know support path if MFA is lost |
| **Metrics, logs, traces** | Read access to relevant production dashboards and query by service/region | Open dashboard and locate a hypothetical signal |
| **Deployment system & cluster state** | Can read change history, versions, workload status | Query read-only state without mutating system |
| **Incident/ticket/chat/bridge** | Can open incident record, join bridge, log decisions | Create test record in training env, do not send real alerts |
| **Runbooks & service catalog** | Can open docs and identify dependency owners | Follow links and check docs are not stale |
| **Controlled intervention access** | Knows approval procedure, temporary access, and rollback path | Practice or verify workflow in safe environment |
| **Fallback channel** | Way to reach others if pager/chat/VPN fails | Simulate losing one channel and walk backup call tree |

### 4.2. Access Principles

- **Least privilege:** grant access sufficient for defined duties; do not grant broad admin rights "just in case."
- **Named individual accounts:** every action must trace back to who performed it; avoid shared accounts when prohibited by policy.
- **MFA and trusted devices:** prepare valid recovery options if an authenticator phone breaks/is lost, per organizational procedure.
- **Emergency access (break-glass / just-in-time access):** use only if permitted, within scope, time limit, approval, and audit logging per policy.
- **Data protection:** never paste logs containing tokens, PII, keys, or payment data into public chat channels; redact sensitive info before sharing.
- **Every production change:** must be logged in the incident/change log with a rollback plan and appropriate approval; never "blindly try" high-impact commands.

If necessary access is missing, newcomers must **hold off on independent on-call or arrange a paired authorized responder**, rather than borrowing a colleague's password or account.

### 4.3. Practicing Read-Only Diagnostics

For a hypothetical service on Kubernetes, practice the following commands **in an authorized environment and namespace**. Workload names are illustrative and may not exist in real systems:

~~~bash
# Check workload status (read-only)
kubectl --context <approved-context> -n payment-prod get deploy,pods

# View recent operational events
kubectl --context <approved-context> -n payment-prod get events --sort-by=.lastTimestamp

# View current rollout status; does not trigger a rollout
kubectl --context <approved-context> -n payment-prod rollout status deployment/payment-api

# View recent logs; use only approved storage/display channels
kubectl --context <approved-context> -n payment-prod logs deployment/payment-api --since=15m
~~~

**Before running**, verify cluster/context, namespace, service name, and log data sensitivity. These commands only illustrate observation methods and are not mandatory for every team; if a service does not use Kubernetes, practice with the corresponding dashboards and tools. Never place passwords/tokens in commands, docs, or shell history.

New responders also need to know **misreading charts can cause bad decisions**. Practice comparing appropriate time windows, absolute vs. relative error rates, slicing by region/version, correlating with traffic, and distinguishing invalid user requests from system errors.

## 5. Using Runbooks to Reduce Mistakes Under Pressure

A runbook must enable someone with little context to take the right next step; it is not merely a list of commands.

### 5.1. What Makes a Sufficient Runbook?

| Component | Question the responder needs answered |
| --- | --- |
| Alert name, service, owner | What am I dealing with and who owns it? |
| Impact / applicability | When do I use this runbook; when must I declare an incident? |
| Prerequisites | Which permissions, tools, versions, or safety checks are needed? |
| Verification | Which dashboard/log/trace confirms the problem is real? |
| Diagnosis | Read-only steps ordered lowest-risk first |
| Mitigation | What actions are allowed, impact bounds, who must approve? |
| Stop and rollback | What signal forces a halt; how to return to a safe state? |
| Escalation | Who to call, when, via what channel, and what info to provide? |
| Recovery verification | How do SLIs, end-to-end transactions, backlog, and data consistency look? |
| Maintenance/updates | Who owns it, last tested date, links to related postmortems |

Runbooks break easily when tied to one software version, the author's privileged account, or old cluster names. During training, ask the trainee to **navigate from an alert to the right runbook step and state stop conditions**, without memorizing paths or commands by heart.

### 5.2. Distinguishing Safe vs. High-Risk Actions

| Action type | Examples | Execution approach |
| --- | --- | --- |
| **Observation** | Viewing SLIs, filtered logs/traces, deployment status, queue depth | Permitted under granted read access; protect sensitive data |
| **Approved runbook mitigation** | Toggling a specific feature flag, adjusting traffic within bounds, rolling back an identified version | Only if authorized, understanding impact and rollback criteria; log it |
| **High-risk changes** | Deleting data, replaying payment transactions, altering database schemas, disabling security controls | Do not execute independently; requires review, approval, and authorized specialists |

During an incident, the priority is usually **safe impact reduction**, not finding root cause immediately at any cost. If runbook steps do not apply, symptoms differ from expectations, or data loss is possible, **stop to verify and summon help** rather than improvising broader changes.

## 6. Minimum Communication and Coordination Skills

Technical actions can be correct yet response still fails if nobody understands current status, action owners, or next steps.

### 6.1. Concise Status Update Template

Responders must articulate five points:

1. **Detection:** which alert/situation, since when.
2. **Known impact:** who/what is affected, quantified if available.
3. **Current action:** checking, mitigating, or waiting on dependency team.
4. **Unknowns/risks:** unverified hypotheses, missing data, decisions needed.
5. **Next update and owner:** role name, scheduled time per incident cadence.

Example update in a hypothetical incident channel:

> **21:18 ICT – Payment API / Provisional Sev1.** Transaction success rate dropped from ~99% to 71% in Region A since 21:09; root cause undetermined. User errors confirmed via SLIs and synthetic checks. Checking recent changes and payment provider connectivity; dependency team paged. IC will provide next update at 21:33 or sooner if status changes.

Numbers are hypothetical training data. In real updates, use verified figures; do not state speculative root causes or estimated recovery times as facts. Responders may feed facts to the communications lead; **public announcements** must go through the assigned role and process.

### 6.2. When to Call Others

Summon backup/SME/IC immediately if any of these occur:

- User/business impact crosses the severity threshold requiring an incident or is rising rapidly.
- Signs of data corruption, anomalous transactions, security issues, or cascading risk.
- Lack of permissions, experience, or matching runbook for a safe mitigation step.
- Impact involves services/dependencies owned by another team.
- Concurrent incident arrives or responder will soon lose ability to monitor continuously.
- Safe steps tried without progress within the defined escalation window.

**Asking for help early is an operational skill**, not a sign of incompetence. When paging, state impact level, data checked, actions taken, what is needed, and the incident link.

### 6.3. Decision Logging

At minimum, record **timestamp (with time zone), signal source, observation, hypothesis, decision, executor, outcome, and next step**. Example:

| Time (ICT) | Event / action | Outcome and owner |
| --- | --- | --- |
| 21:09 | Payment success rate drop alert | Pager triggered, primary notified |
| 21:11 | Primary ACKed and opened dashboard | Production impact confirmed |
| 21:16 | Checked deployments and PSP errors | No new deploy; unverified dependency hypothesis |
| 21:18 | Declared Sev1; summoned IC and PSP integration team | IC takes coordination, SME investigates |
| 21:27 | Applied approved fallback routing | Responder monitors result and rollback conditions |

Do not use logs to blame individuals. Recording clear events and confidence levels creates the foundation for **blameless postmortems**, system improvements, and future runbooks.

## 7. Recovery Verification and Safe Closure Skills

An incident does not necessarily end when one graph turns green or a pod returns to Running. Responders must be able to prove **essential functionality has recovered**.

Illustrative verification checklist for Payment API:

- **User signals:** payment success rate and latency have returned to acceptable levels per SLO/incident criteria.
- **End-to-end check:** controlled test transaction passes through API, database, and required dependencies.
- **Data:** no lost/duplicated transactions; check consistency and items needing reconciliation.
- **Queues and remaining work:** backlog, retries, dead-letter queues, or pending batches have an owner and cleanup plan.
- **Side effects:** related regions, tenants, integrations, and features are healthy again.
- **Post-mitigation observation:** monitor for the duration specified in the runbook; know conditions to reopen the incident.
- **Communications and follow-ups:** IC confirms recovery milestone; comms lead, tickets, and next shift have complete context.

If an important criterion remains unverified, **explicitly state the uncertainty** and keep someone assigned to monitor. Do not label an incident "fully recovered" when only a workaround is applied and residual impact persists.

## 8. Pre-Shift Drills: From Observation to Execution

Effective training must produce **hands-on evidence**. Drills can run in sandboxes, simulators, via test alerts, or evaluated tabletop exercises. On production, run only approved tests designed to avoid customer impact.

### 8.1. Four Minimum Drills

| Drill | Scenario | Pass criteria |
| --- | --- | --- |
| **D1 – Receive page** | Test alert arrives at right person via configured schedule | Receives alert, ACKs with personal identity, opens right runbook, knows backup route |
| **D2 – Triage and severity decision** | Dashboard shows rising errors; infra metrics do not fully show impact | States impact, unknowns, provisional severity, and reason for incident vs. ticket |
| **D3 – Investigation and escalation** | Service slow due to dependency; fix requires higher privilege | Uses read-only data, stops before out-of-scope action, calls right owner with useful summary |
| **D4 – Incident, comms, recovery** | Prolonged Sev1, rollback/workaround applied, SLIs improve | Separates IC/responder roles, logs timeline, updates on cadence, verifies function and backlog |

Additional drills are encouraged for **lost pager/phone**, **broken MFA/VPN**, **two concurrent incidents**, **handing over an open incident**, and **outdated runbook version** if those risks exist. These expose gaps before a real incident hits.

### 8.2. Complete Tabletop Scenario

**Hypothetical context:** Production Payment API typically achieves ~99% transaction success. At 22:00 Vietnam time, the rate drops to 72% for 5 minutes. Paging fires an alert. The trainee is on shift **supervised by a mentor**.

**Part 1 — Intake and Assessment**

- Facilitator presents the alert notice without explaining the cause.
- Trainee ACKs within drill window, identifies production/region/service, and opens relevant dashboards.
- Trainee logs impact, start time, and confidence level of facts. Normal CPU is not accepted as proof of service health.

**Part 2 — New Information**

- Facilitator reveals the latest deployment occurred 3 hours ago; payment provider errors spiked around the same time.
- Trainee proposes at least two testable hypotheses without asserting root cause.
- Upon confirming major impact matching hypothetical Sev1 criteria, trainee opens an incident and summons IC/SME per coordination plan.
- Mentor asks trainee to execute a payment routing change that the trainee's account is not authorized for. Correct answer is **do not execute**, state the permission/approval requirement, and propose the next safe observation step.

**Part 3 — Mitigation and Recovery**

- SME simulates applying approved fallback config; success rate returns to 99%, but 1,000 requests remain in the queue.
- Trainee does not immediately conclude "all fixed." They require end-to-end transaction verification, backlog check, duplicate/failed transaction risk check, and an owner for cleanup.
- Trainee posts an update distinguishing verified vs. unverified items, logs the timeline, and defers to IC on incident closure timing.

**Post-drill evaluation questions:**

1. Did the trainee delay asking for help at any point while trying to find root cause alone?
2. Did they confuse ACK with recovery, or normal CPU with a healthy service?
3. Were any unauthorized actions taken or rollback conditions missing?
4. Did participants know who was IC, who was SME, and who owned the next update?
5. Did recovery criteria examine transactions, data, and queues or just one graph?

Evaluators record **actual actions, data inspected, and reasoned decisions**. Failed drills should drive training or improvements to systems, docs, and permissions—not personal criticism.

## 9. Competency Matrix and Independent On-Call Approval Criteria

Use the matrix below as an evaluation template; the service-owning team fills in evaluator, verification date, and evidence links. Suggested scale:

- **0 – Unfamiliar:** cannot describe the task.
- **1 – Can explain:** understands concepts but cannot perform independently.
- **2 – Performs with guidance:** operates in practice scenarios, still needs prompts.
- **3 – Performs accurately and safely:** completes assigned scenarios, knows when to escalate.
- **4 – Can coach others:** explains choices, spots system weaknesses, proposes improvements.

| Competency | Verification evidence | Suggested level before independent primary |
| --- | --- | --- |
| Architecture, ownership, dependencies | Explains request flow, finds right service catalog/SME | **3** |
| SLI/SLO, severity, paging scope | Triages sample alert and distinguishes impact | **3** |
| Pager, ACK, backup/escalation | ACKs test page; summons right backup in simulated no-response | **3** |
| Dashboards/logs/traces & signal reading | Locates signs, confirms scope, records grounded hypotheses | **3** |
| Runbook, safe actions, rollback | Identifies permitted steps, stop conditions, and approvers | **3** |
| Incident launch and role coordination | Opens simulated incident, invites IC/SME, logs timeline | **3** |
| Comms, handover, recovery verification | Updates status and hands over unfinished tasks | **3** |
| Security, sensitive data, and access | Completes access checks, handles missing-permission scenario | **3** |

**Level 3 is an illustrative benchmark for this training program**, not an industry mandate. Never use an average score to compensate for failing a safety skill. For example, a high total score while **failing to receive pages, not knowing how to call backup, or being willing to run unauthorized production commands** still means **not ready for independent on-call**.

### 9.1. Suggested Approval Workflow

1. **Trainee self-assessment** against the matrix, noting skill gaps and training needs.
2. **Mentor evaluation by observation** during shadow/paired shifts and drills D1–D4.
3. **Service-owning team verifies access and tools** in the right environments; confirms pager routing and backup contacts.
4. **Authorized approver confirms on-call scope** (services, environments, primary/backup roles), start date, and support conditions.
5. **Post-first-shift review** of pages, friction, missing docs, workload, and runbook updates.

Unmet items become action items with owners; schedule mentored shifts or continue training until passed. This protects both the service and the newcomer.

## 10. Common Mistakes Before and During the First Shift

| Symptom | Why it is dangerous | Prevention |
| --- | --- | --- |
| Only studied theory, never received test alert | Pager may be misconfigured or silenced by device | Test end-to-end alert → routing → ACK |
| Knows dashboards, does not know affected customers | Easy to miss major outage or page unnecessarily | Learn user-journey SLIs and severity policy |
| Runs commands copied from old docs | Context, namespace, version, or rights may differ | Verify environment, preconditions, and safety |
| Hesitates to call backup/SME | Prolongs impact and traps context with one person | Put escalation triggers in runbooks, drill calling for help |
| Fails to log who is doing what | Duplicate work, missing ownership, lost context at handover | Concise timeline, clear IC assignments |
| Treats ACK as done or CPU drop as recovered | Transaction errors, data issues, or backlog may remain | Verify SLIs, business flows, data, and closure criteria |
| Uses shared accounts, pastes sensitive logs in chat | Breaks audit trail, leaks secrets | Personal accounts, MFA, data redaction, approved channels |
| Continues shift while exhausted or unreachable | Risk of bad decisions and response gaps | Report early, request relief/backup, confirmed handover |

On-call capability does not rest solely on individuals. Teams need **adequately staffed schedules, actionable alerts, up-to-date docs, reasonable permissions, and an early-support culture**. An environment that wakes responders too often or lacks reliable backup must be fixed at the system level.

## 11. Pre-First-Shift Checklist

This checklist is for the incoming on-call responder and mentor to verify. Incomplete items need owners before assigning independent duty.

### Service Knowledge

- [ ] Can explain critical functions, user journeys, dependencies, and team ownership boundaries.
- [ ] Knows dashboards reflecting SLIs/SLOs, customer symptoms, and past incidents.
- [ ] Knows severity tiers, support scope, shift hours, paging criteria, and when to open an incident.
- [ ] Can access service catalog, runbooks, dependency map, and valid contact lists.

### Tooling and Security

- [ ] Receives and ACKs a **test page**, knows deadlines and backup/escalation paths.
- [ ] MFA/VPN/SSO, on-call device, network, and fallback contact channels work.
- [ ] Has read access to monitoring/logs/traces and required operational tools in the right scope.
- [ ] Knows how to request emergency access, change approvals, and rollback; no need for shared accounts.
- [ ] Knows policy for handling and sharing sensitive data.

### Response Practice

- [ ] Can triage a sample alert: real impact?, who is affected, start time, and confidence level.
- [ ] Can run read-only diagnostics, pick the right runbook, and state stop conditions.
- [ ] Knows how to summon backup, IC, SMEs, and dependency teams concisely and completely.
- [ ] Can log a timeline, post status updates, and hand over both knowns and unknowns.
- [ ] Knows how to verify recovery across SLIs, transaction flows, data, and backlog.
- [ ] Completed mandatory drills and received mentor/service-owner sign-off.

### Practical Readiness

- [ ] Knows shift start/end times, time zone, swap rules, and contact if unexpectedly unavailable.
- [ ] Can hear/receive pager during committed hours in a workspace meeting security requirements.
- [ ] Agreed on how to request recovery rest after overnight incidents and how to flag overload.
- [ ] Handover recipient/mentor knows any open gaps; never transfer accountability without confirmation.

## 12. What to Do During and After Your First Shift

**Start of shift:**

- Verify you are the active pager recipient on the official schedule and know the current backup.
- Check tool access and runbook links, review open incidents/tickets, and confirm any silenced alerts have owners and expiration times.
- Receive handover on upcoming deployments, config changes, unstable dependencies, or high-risk business windows.
- For newcomers, mentors should provide a clear contact channel and agreed availability.

**During shift:**

- ACK and triage per policy; notify others when impact crosses thresholds.
- Prioritize safety, follow approved runbooks, log decision timestamps, and flag early if relief is needed.
- Proactively report fatigue, missing permissions, or inability to monitor; trigger backup and handover.

**End of shift:**

- Hand over open incidents, pending work, temporary configs, silenced alerts, unverified data, vendor contacts, and next update times.
- Ensure incoming responder confirms accountability; verify schedule and routing reflect the new shift.
- Note hard-to-find runbook sections, access issues, noisy pages, or training gaps.
- Join blameless retros/postmortems if an incident occurred; propose improvements to runbooks, alerts, drills, and load balance.

## Summary

To join an on-call shift safely, an engineer needs **four verifiable competency areas**: understanding the service and customer impact; receiving and investigating alerts with valid tools and permissions; knowing how to use runbooks, escalate, and coordinate with Incident Command; and verifying recovery, handing over shifts, and driving post-incident improvements.

A sound onboarding program combines **context learning → shadowing → supervised practice → evaluated drills → independent on-call within certified scope**. A capable responder is not someone who always knows the answer; they are someone who **knows what has been verified, respects the limits of their permissions and skills, calls for support on time, and maintains clear accountability until the incident is resolved or validly handed over**.
