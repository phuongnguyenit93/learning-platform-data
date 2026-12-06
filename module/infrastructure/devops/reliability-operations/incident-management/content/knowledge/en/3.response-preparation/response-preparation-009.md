# Preparing Runbooks, Communication Templates, and Checklists

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

At 09:05, successful payment rates plummet. The on-call responder finds a doc page saying only "check errors and roll back if needed", without telling them which dashboard is trustworthy, who has rights to change payment routing, whether rollback is compatible with current data, or whether to check transactions that captured money without creating an order. Meanwhile, customer support asks when service will return; each team sends out a different message. The Incident Commander (IC) must coordinate engineering while manually recalling every recovery verification step.

Three pre-built asset types close those gaps:

1. **Runbooks** turn observable symptoms into diagnostic, mitigation, and verification steps **with safety preconditions**.
2. **Communication templates** help teams share accurate certainty levels and consistent updates internally, with customers, and with partners.
3. **Checklists** prevent dropping critical responsibilities, decision points, and evidence across each incident phase.

These three serve distinct purposes, yet must share **service_id, incident_id, severity policy, data sources, and live links**. Good preparation lets teams move rapidly from **detection → triage → Incident Command → investigation → mitigation → evidenced recovery → communication → blameless postmortem**.

**Learning outcomes:** After this lesson, learners will be able to:

- Distinguish runbooks, playbooks, procedures, communication templates, and checklists; identify when to use each.
- Write **symptom/journey-oriented** runbooks with preconditions, scope, permissions, stop criteria, mitigation, rollback, verification, and escalation.
- Build internal/external communication templates aligned to incident state, avoiding root-cause speculation or baseless ETAs.
- Design role- and phase-based checklists for ICs, Technical Leads, Scribes, and Communications under high pressure.
- Connect assets to alerts, dependency maps, dashboards, on-call schedules, and incident records.
- Drill documentation via tabletops/game days, track freshness, and revise based on real evidence.

## 1. Distinguishing Response Guidance Assets

| Asset | Core question | Format | Example |
| --- | --- | --- | --- |
| **Runbook** | For this symptom, in what order do we check and act safely? | Operational guide with conditions and verification points | Diagnose checkout timeout, roll back approved config |
| **Playbook** | For this scenario class, which roles/processes coordinate? | Multi-branch, cross-team response strategy | Regional major incident coordinating IC/DB/network/vendor |
| **SOP / procedure** | How is a repeatable operation executed and controlled? | Standard procedure, referenceable by runbooks | JIT access request, failover approval procedure |
| **Communication template** | What to say to whom, when, and with what certainty? | Text with placeholders, verified before sending | Initial acknowledgement, update, recovery notice |
| **Checklist** | What critical items must be confirmed? | Short checkable list of actions or decisions | Incident declaration checklist, recovery verification |
| **Postmortem template** | Post-incident, how do we capture facts and learn? | Structure for systemic cause analysis and improvements | Timeline, contributing factors, action items |

**Never use one long runbook as a substitute for every asset.** Runbooks guide Technical Leads on execution, checklists help ICs confirm decision points, and communication templates keep Comms consistent. A playbook can link multiple runbooks without duplicating volatile commands or details.

### 1.1. Four Criteria for Usable Incident Documentation

1. **Findable:** Responders have a clear path from alerts, the service catalog, or incident records.
2. **Understandable:** Requires no author memory; symbols, conditions, and owners are explicit.
3. **Actionable:** Permissions, tools, backup paths, and steps are tested with real on-call roles.
4. **Verifiable:** Captures before/after impact evidence, data state, and remaining work.

A runbook "updated this year" that only its author understands is **not ready**. A checklist so long nobody touches it during a SEV-1 is useless. Docs must be **deep enough for executors** yet **concise at decision points**.

## 2. Picking Runbooks by Symptom, Not Guessing Root Cause

In the first minutes, responders usually know only **symptoms and impact**. Index runbooks by **journey/service/symptom**, not only by assumed root cause.

| Symptom observed by on-call | Runbook to open | Unconfirmed hypotheses |
| --- | --- | --- |
| Valid checkout completion drops | Checkout — low completion rate | Gateway, inventory, payment, database, feature flag |
| Login fails to create new sessions | Identity — end-to-end login failure | SSO, token issue, DNS, policy, network |
| Payment approved yet order unrecorded | Payment/order consistency — unknown txn state | Timeout, lost response, commit error, delayed webhook |
| Queue age exceeds dispatch SLA | Messaging — tasks missing deadlines | Stalled consumer, broker fault, missing upstream events |
| Multiple services time out in one region | Shared dependency — regional connectivity/platform | DNS, certificate, network, IAM, control plane |
| Operational tools will not open | Response-tool fallback — SSO/PAM/chat/observability loss | Common-mode dependency with product, permission failure |

**Rule:** One alert may point to several runbooks. The landing page must show **how to choose based on facts**, applicable scope, and conditions to pivot to another branch.

### 2.1. Journey Runbooks vs. Component Runbooks

- **Journey runbook:** Starts from user outcomes like placing an order, logging in, receiving a ticket; links dependencies to check. Useful when the culprit service is unknown.
- **Service runbook:** Inspects metrics, status, and deploy variants of one service. Useful for the paged service owner.
- **Platform runbook:** Dedicated to DNS, IAM, database, network, Kubernetes, or queues; executed only by teams with matching rights.
- **Data-safe recovery runbook:** Reconciliation, handling pending records, separating unclear states; carries tighter risk controls than routine app steps.

Connect runbooks using **links and stable service IDs**. Avoid copying an entire failover SOP into multiple places where versions diverge.

## 3. Architecture of a Response-Ready Runbook

A runbook should state both **what to do** and **what never to do without evidence or authority**.

### 3.1. Document Header Metadata

| Field | What to record |
| --- | --- |
| **ID / title** | Name by symptom, service_id, and version if applicable |
| **Goal** | Journey or state to restore; distinct from finding root cause |
| **Scope** | Production/staging, region, version, customer tier, or feature flag |
| **Trigger** | Alerts, SLIs, reports, or conditions leading to this doc |
| **Owner / reviewer** | Accountable team and dependency teams required to review |
| **Required permissions** | Telemetry read, JIT, production change authority, data controls |
| **Prerequisites** | Dashboards, related runbooks, config details, backup/replication status |
| **Risks / stop conditions** | Data, payments, privacy, blast-radius expansion, lost observability |
| **Escalation** | On-call routes, IC, security/data owner/vendor where appropriate |
| **Recovery evidence** | User-outcome SLIs, data checks, backlogs, and segments |
| **Review information** | Last verified, tested version, drill evidence, open exceptions |

A runbook does not need personal phone numbers or tokens. Use **links to live on-call sources and access-management tools**. For high-risk actions, link to an authoritative SOP; never create shortcuts bypassing controls.

### 3.2. Six Essential Content Blocks

1. **Triage:** Verify signal reliability, user impact, start time, environment/region.
2. **Diagnose:** Test hypotheses using signals that confirm/refute, not a dump of dozens of commands.
3. **Decide:** Conditions to pick an option; who holds authority; risks and stop criteria.
4. **Mitigate:** Concrete steps, order, scope, logging, and rules to prevent duplicate edits.
5. **Verify and rollback:** Post-change signals, end-to-end results, and how to revert **when safe**.
6. **Escalate and hand off:** When to page other teams/IC, context to hand over, remaining items, and timeline logging.

Missing **Verify** causes false recovery claims when one dashboard turns green. Missing **Decide/Stop** invites dangerous moves by making runbooks look like unconditional commands.

## 4. Writing Action Steps with Control Structures

Each major operation should follow a brief structure like this:

| Attribute | Sample prompt |
| --- | --- |
| **Why** | Which impact does this action reduce? |
| **When** | Which signals permit running it; what blocks running it yet? |
| **Who** | Which role executes, who approves, who observes? |
| **Where** | Which service, namespace, account, cluster, environment, region, and traffic cohort? |
| **What** | What change is made, using which referenced tool/runbook? |
| **Before** | Snapshot/baseline, idempotency, backups, data state, and prior step effects? |
| **Expected** | Within an appropriate window, which metric/journey must improve? |
| **Abort / Rollback** | Which signs force halting, how to revert, and when reversal is impossible? |
| **Record** | Where to log change ID, executor, approver, timestamp, and outcome? |

**Weak example:** "If Payment API times out, try switching providers."  
**Better example:** "Consider shifting a subset of prepaid traffic to provider B only if B's integration is approved/tested, pending transaction states are reconciled, change authority is granted, and per-provider metrics exist to verify. Otherwise, stop and page Payments + data owner; never retry unclear payments."

### 4.1. Destructive and Irreversible Operations

For primary DB switches, queue replays, data deletions, permission edits, or credential actions, "roll back if it fails" may be **impossible**. Runbooks must clarify:

- Which effects are reversible vs. irreversible?
- Have backups, snapshots, or replication states been **verified**?
- Can it run on a small cohort/canary first?
- Which data owner / security / technical approver rights are mandatory?
- If aborted mid-way, where might system and data states land?

Never promise every action has a rollback. When safe reversal is unproven, prefer **bounded impact reduction** or escalate for authorized decisions.

### 4.2. Warnings About Automation and Commands

Sample commands can help, yet training docs should favor **action structure and preconditions** over raw production commands stripped of context. When deploying real commands:

1. Specify environment, input variables, target resources, and tool versions.
2. Separate **read-only/dry-run** commands from mutating commands.
3. Avoid broad wildcards or defaults that could accidentally hit production.
4. Embed approvals, pre/post state checks, and retry caps.
5. Never embed passwords, tokens, payment info, or personal data in commands.
6. Test scripts in safe environments and verify against current versions.

A runbook should reference **versioned, access-controlled scripts** rather than pasting hazardous commands into a wiki.

## 5. Markdown Runbook Template for Authoring

The template below is an **authoring skeleton**, not an automatically approved production plan.

~~~markdown
# Runbook: <service_id> — <symptom/journey>

Runbook ID: RB-<service>-<symptom>
Owner team: <owner>
Reviewer: <related teams>
Scope: <production/staging, region, version, cohort>
Last verified: <timestamp + timezone>
Test evidence: <tabletop/game day link>
Status: <verified / partial / stale>

## 1. When to open this doc?
- Trigger: <SLI/alert/symptom>
- Does NOT apply when: <exclusions>
- Risk signs requiring immediate declaration: <data/security/impact>

## 2. First-minutes triage
- [ ] Verify service/environment and first-impact timestamp
- [ ] Verify end-to-end impact by user cohort
- [ ] Check telemetry freshness and coverage
- [ ] Decide declaration/escalation per incident policy
- [ ] Open incident record if needed; attach IC and owners

## 3. Hypotheses and verification checks
| Hypothesis | Evidence to check | Refutation condition | Owner |
| --- | --- | --- | --- |
| <H1> | <metric/query> | <condition> | <team> |

## 4. Mitigation options
- Goal: <user outcome to restore>
- Preconditions: <system state, data, capacity>
- Rights and approval: <roles, SOP link>
- Stop conditions: <mandatory abort signals>
- Action: <controlled operation / script version>
- Success signal: <SLIs and observation window>
- Reversal or escalation: <safety conditions>

## 5. Verification and backlog handling
- [ ] End-to-end journey works on affected segments
- [ ] No duplicate data/transactions or untracked unclear states
- [ ] Queues, retries, DLQs, and webhooks have owners if unfinished
- [ ] Customers and stakeholders updated per policy

## 6. Timeline, handoff, and improvements
- Incident ID / change ID: <link>
- Executor, approver, timestamp, and outcome: <log in incident record>
- Unknowns: <open hypotheses>
- Handoff: <receiver, confirmation, open items>
- Action items / runbook gaps: <owner, due date, re-test>
~~~

Never leave **unfilled placeholders** when publishing a runbook marked verified. Owners must populate and test fields against live systems.

## 6. Example Runbook: Prepaid Payment Completion Drop

### 6.1. Scope and Applicability

**Hypothetical system:** Checkout API calls Payment Adapter, Order Database, and a payment provider. Two journeys exist: **prepaid** and **pay-on-delivery**. Confirmation email runs in the background. An incident triggers when prepaid order completion drops, or customers report paying without getting an order ID.

| Field | Illustrative value |
| --- | --- |
| **ID** | RB-CHECKOUT-PAID-LOW-SUCCESS |
| **Trigger** | Paid-checkout journey success drops or payment transactions show unknown status |
| **Owner** | Commerce Reliability and Payments; Data Platform for order data |
| **Impact** | Buyers fail to finish orders; risk of double charges or missing orders |
| **Needed data** | Journey SLIs by region/provider, trace correlation, payment status, DB commits, pending reconciliation |
| **Stop conditions** | Unable to verify transaction states, spreading data mismatch, lost trustworthy observability |
| **Coordination path** | Checkout on-call → Payments/Data Platform → IC per impact |

Thresholds, URLs, and routes must be organizationally confirmed; **there is no universal SLA number** for all payment services.

### 6.2. Step 1 — Triage and Declaration

1. Verify **production, region, payment type, time window**, and data freshness.
2. Measure **valid completed transactions / total valid transactions**; inspect traffic volume so small samples or valid declines are not misread as outages.
3. Check whether "PSP-approved without order" is confirmed with evidence or just an unverified report.
4. Assess **data/financial risk**. If credible with high potential impact, declare an incident per policy without waiting for root cause.
5. Create a record with incident ID, provisional severity, known/unknown impact, IC/owner, and next update time.

### 6.3. Step 2 — Hypothesis Branching

| Hypothesis | Evidence to inspect | When to engage another team? |
| --- | --- | --- |
| Payment Adapter / PSP timeout | Client timeouts, provider status, traces by request and region | If signals point to provider, page Payments / vendor liaison |
| Order Database commit failure | DB commit errors, transaction states, replication lag, lock contention | If data is wrong/delayed or commits appear lost, page Data Platform |
| Recent Checkout rollout/config | Change timeline, canary cohort, feature flags, version deltas | If errors credibly correlate with a change, page deploy owner |
| Shared Network / DNS | DNS failures, TLS errors, failing region, other affected services | If multiple services share the pattern, page Platform/Network |
| Queue / webhook delay | Event age, DLQ, consumer lag, final status reconciliation | If final outcome depends on background work, page Messaging/Payments |

Branches are **hypotheses**. Simultaneous timeouts and rollouts do not prove the rollout caused the failure; confirm with telemetry and pre/post-change impact.

### 6.4. Step 3 — Choosing Mitigation with Safety Guardrails

~~~mermaid
flowchart TD
    A["Verified paid-checkout impact"] --> B{"Risk of unknown txn states / double charges?"}
    B -->|"Yes"| C["Mobilize Payments + Data owner; reconcile and block blind retries"]
    B -->|"Not observed"| D["Continue evidence-based investigation"]
    C --> E{"Tested and approved mitigation available?"}
    D --> E
    E -->|"Yes"| F["Limit scope/canary; execute per authority and runbook"]
    E -->|"No"| G["Degrade safely, coordinate impact, and escalate"]
    F --> H{"SLIs and correctness verified?"}
    H -->|"Not yet"| I["Stop/expand investigation or safely revert per criteria"]
    H -->|"Yes"| J["Monitor stability, backlogs, and pending transactions"]
~~~

**Options to weigh** (not blind execution orders):

- **Roll back app config/version:** Only when verified compatible with DB schemas, data state, and recovery paths.
- **Shift subset of traffic to backup provider:** Only when Provider B is ready, financial/contractual terms fit, idempotency is controlled, pending txns are tracked, and authorized approvers sign off.
- **Pause prepaid while keeping pay-on-delivery:** Only if business/legal rules permit, the alternate journey is tested, and customers are clearly guided.
- **Bounded retry/timeout tuning:** Avoid creating retry storms or duplicate charges; require explicit idempotency keys and txn state checks.

If no safe option exists, **never improvise recovery commands under pressure**. The IC coordinates escalation, communication, and user protection; Technical Lead keeps evaluating valid options.

### 6.5. Step 4 — Verification and Closure

A recovery checklist item must distinguish:

- **New prepaid orders** succeed again across affected regions/providers.
- **Pay-on-delivery** continues working unbroken by mitigation actions.
- **Authorized/captured/settled/refunded** states and orders reconcile against authoritative stores, with zero blind retries on unknown transactions.
- Webhooks, retry queues, DLQs, and backlogs have resolution plans; no lost transactions.
- Low-traffic customer cohorts or payment methods are also appropriately checked.
- Communications sent updates matching real recovery stage and remaining backlog, avoiding "fully fixed" claims just because 5xx dropped.

Being **mitigated** does not prove **recovered**; and recovered may precede **closed** while owned backlog reconciliation finishes. Runbooks must tie closure decisions to incident policy and live records.

## 7. Example Runbook for a Failing Operational Dependency

Suppose internal SSO stops issuing new sessions while production Identity degrades. The response runbook must not instruct responders to share passwords or bypass MFA. It should cover:

1. **Activation signs:** Responders cannot open dashboards/runbooks/consoles via normal login; distinguish SSO outage from local network/account errors.
2. **Impact:** What user telemetry can still be measured? Can IC and owners be paged via independent channels?
3. **Backup sources:** Verified backup runbooks, coordination channels, emergency directories, and accessible telemetry.
4. **Valid access:** Contact IAM/Security duty and authorized approvers to evaluate JIT or break-glass per approved policy—never invoke casually.
5. **Safety:** Keep secrets out of logs/chat; critical production edits still require authority and data checks.
6. **Recovery:** Confirm users create new sessions cleanly, stale cohorts are handled properly, and ops tools log in again.
7. **Wrap-up:** Revoke special rights, audit logs, and backfill timelines once primary tools return.

**Boundary:** This is a **coordination runbook for lost access paths**, not a replacement for IAM operational SOPs or credential custody procedures. Operators must go through approved, audited mechanisms.

## 8. Communication Templates: Goals and Authoring Principles

During a crisis, engineering hypotheses shift constantly. Templates help share **verified facts** without turning guesses into official statements.

### 8.1. Seven Items Usually Required

1. **Event / incident ID** in internal channels where appropriate.
2. **Affected functionality** described in terms recipients understand.
3. **Scope and timeframe**, verified or explicitly marked estimated.
4. **Current status:** investigating, mitigating, monitoring, partially/fully recovered per evidence.
5. **Unknowns:** Statements remaining hypotheses; avoid asserting cause.
6. **Safe actions or guidance** for recipients, if any.
7. **Next update time** and official status channel/location.

Templates must work when **no ETA exists**. If you lack reliable data to forecast recovery, state clearly that an ETA cannot yet be provided and commit to the **next update time**. Never write "almost fixed", "confirmed vendor fault", or "zero data impact" without verification.

### 8.2. Distinguishing Audiences

| Recipient | What they need | What to avoid |
| --- | --- | --- |
| **Response team** | Impact, severity, sourced hypotheses, owners, pending decisions, next steps, check-in times | Premature root cause, vague "looking into it" |
| **Leadership / duty manager** | User consequences, scope, risks, resource/decision needs | Long raw log dumps unhelpful for decisions |
| **Customer support** | Response scripts, safe customer actions, working features, next update | Advising retries that risk duplicate charges |
| **Customers** | What may fail, since when if known, what to do, when next news arrives | Internal leaks, personal data, technical speculation |
| **Partners / vendors** | Diagnostic error params, timezone-aware timestamps, integration scope, incident ref | Unnecessary sensitive payloads or fact-free demands |
| **Security / privacy / legal** | Risk signs, evidence sources, data scope under access control | Publishing investigation details in public channels |

### 8.3. Certainty Levels in Language

| Level | Acceptable phrasing | Avoid writing |
| --- | --- | --- |
| **Verified** | "Prepaid completion degraded in Region A starting ~09:05" | "All customers are failing" if unchecked |
| **Investigating** | "Checking potential involvement of Payment Adapter" | "Payment Adapter caused the outage" |
| **Estimated** | "Available evidence suggests impact began around 09:05" | "Incident started at exactly 09:05" without data |
| **No reliable ETA** | "Cannot confirm recovery time yet; next update at 09:30" | "Will be fixed in 10 minutes" |
| **Partial recovery** | "New transactions improved; still processing pending items" | "Entire system is back to normal" |

**Lead with impact before cause.** Even when root cause is unknown, updates help by clarifying affected areas, status, and what customers should or should not do.

## 9. Lifecycle Template Suite

Each template below is **text with placeholders** requiring verification and authorized approval before dispatch. Timings are examples only, not fixed cadences for all orgs.

### 9.1. Initial Internal Declaration Template

~~~text
[INCIDENT INITIAL — INTERNAL]
Incident: <incident_id>
Declared at: <timestamp + timezone>
Severity: <provisional SEV + basis; confidence level>
Service/journey: <service_id, affected journeys>
Verified impact: <who, which capability, which region, since when>
Verifying: <uncertainties and evidence sources being checked>
Incident Commander: <assigned role/person>
Technical Lead: <assigned role/person>
Comms/Scribe: <assigned role/person>
Main channel + bridge: <permissioned links>
Immediate goal: <which impact to reduce, which risk to block>
Next update: <timestamp + timezone>
~~~

Never auto-copy **severity from alert priority**; base it on policy and impact. If no IC is confirmed in minute one, write **IC being mobilized** plus interim coordinator rather than naming someone who hasn't accepted.

### 9.2. Periodic Internal Update Template

~~~text
[INCIDENT UPDATE — INTERNAL]
Incident: <incident_id> — <current severity/status>
As of: <timestamp + timezone>
Current impact: <metrics and sources; affected segments>
Change since last update: <up/down/unchanged with evidence>
Confirmed facts: <facts>
Active hypotheses: <hypotheses and owners>
Actions taken: <change ID, approver, outcome>
Risks and unknowns: <data, backlogs, blind spots>
Next steps: <actions, owners, check-in times>
Decisions needing support: <if any>
Next update: <timestamp + timezone>
~~~

**With no news, still tell the truth:** "Verified scope unchanged; team awaits transaction reconciliation results, next update..." beats silence after promising a cadence.

### 9.3. Customer Investigating Notice Template

~~~text
[SERVICE NOTICE — INVESTIGATING]
We are observing that <feature/journey> may not perform as expected
for <verified affected cohort/region>.
Available signals indicate the issue began around <time if known>.
Our team is verifying scope and applying impact-mitigation steps.
<Approved customer safety guidance if any>.
We will provide our next status update at <time + timezone>
on <official channel>. We have not confirmed root cause or ETA
without reliable evidence.
~~~

Never expose **internal incident IDs, responder names, dashboard links, config versions, or sensitive data** without cause and approval. If only a subset of users is hit, do not generalize to "all customers" merely for simplicity.

### 9.4. Post-Mitigation with Backlog Template

~~~text
[SERVICE UPDATE — MITIGATED / MONITORING]
We applied an impact-mitigation measure at <time>.
<Capability> has now <improved/restored within scope>,
based on <evidence appropriate for publication>.
We continue monitoring stability and handling <residual impact:
pending transactions, delayed notices, data reconciliation...>.
<Customer guidance if any>.
Next update: <timestamp + timezone>.
~~~

**Mitigated does not equal recovered.** Templates must explicitly state temporary measures and limits—e.g., one payment method works again while older records await reconciliation.

### 9.5. Recovery / Resolution Confirmation Template

~~~text
[SERVICE RECOVERY / RESOLUTION]
As of <evidenced time>, <journey/capability> has met recovery
criteria for <scope/region/customer segment>.
We verified via <appropriate checks or outcomes for publication>.
<Remaining customer-facing issues, support channel, and handling commitment>.
We continue monitoring and will update if status changes.
<Thank-you/apology wording per organizational policy>.
~~~

Use **resolved** only when authorized per policy and after addressing how residual consequences are communicated. Never declare "zero data loss" until the data team has evidence.

### 9.6. Emergency Vendor Support Template

~~~text
[VENDOR SUPPORT ESCALATION]
Internal reference: <incident_id>
Integration/product/region: <target>
First observed: <timestamp + timezone>
Customer impact: <journey, rate, or verified scope>
Symptoms: <error class, scrubbed correlation/request IDs>
Checks completed: <what was verified; observability limits>
Assistance requested: <clear technical questions, needed info from vendor>
Current workaround: <if any, no sensitive config>
Internal contact route: <authorized channel/owner>
Next sync: <timestamp + timezone>
~~~

Vendor status **is never proof of your users' recovery**. Internal teams still measure SLIs, transaction states, and data.

## 10. Communication Approval and Release Workflow

### 10.1. Separating Three Tasks

1. **Gather facts:** Technical Lead/owner supplies metrics, scope, action results, and certainty levels.
2. **Draft message:** Communications translates facts into audience-appropriate language without leaking secrets or over-promising.
3. **Approve / publish:** Policy-authorized role confirms content, channel, and timing. Coordinate with specialists when security, privacy, or contractual obligations apply.

The IC **coordinates and ensures timely messaging**, without automatically owning status-page publishing rights or legal decisions. In small orgs, one person may wear multiple hats yet must **separate drafting, approving, and sending**.

### 10.2. Cadence Never Replaces Accuracy

| Situation | Example design cadence | What to do |
| --- | --- | --- |
| SEV-1 / major incident | Frequent short internal updates; external on published schedule, e.g., 15–30 min | State impact, unknowns, actions, next update |
| SEV-2 | E.g., 30–60 min or at key milestones | Adjust whenever scope grows, shrinks, or new risk arises |
| SEV-3 | Per ticket / appropriate channel | Avoid spamming users while keeping stakeholders informed |

These are **reference examples**, not universal rules. Real cadences depend on internal policy, contracts, regulations, and ops capacity. On major impact shifts, update **off-cadence** rather than waiting for a timer. When progress stalls, keep the promised cadence and restate verified facts.

### 10.3. One Fact Source for Multiple Channels

~~~mermaid
flowchart LR
    A["Metrics, user reports, workstreams"] --> B["Incident record: facts, impact, timeline"]
    B --> C["IC / Technical Lead confirms facts"]
    C --> D["Communications drafts per audience"]
    D --> E{"Authorized approval?"}
    E -->|"Not yet"| F["Revise / add verification"]
    F --> D
    E -->|"Yes"| G["Status page / CS / partner update"]
    G --> H["Archive message version, timestamp, approver"]
    H --> B
~~~

Never auto-publish raw chat, logs, or technical guesses externally. Archive sent messages inside the incident record with timestamp and version to align with the timeline and explain later shifts.

## 11. Checklists: Tasks Never to Drop Under Pressure

Checklists differ from runbooks in **granularity**. Runbooks explain *how to execute and verify*. Checklists remind *what must be confirmed* in a phase or role.

A useful checklist is:

- **Actionable:** "Assign owner for pending transactions" instead of "look at transactions".
- **Triggered:** Run the recovery checklist when confirming recovery, not every minute.
- **Owned:** IC owns coordination, technical owners supply evidence, Comms handles publication.
- **Skippable with reason:** Non-applicable items mark **N/A with rationale**, never silently marked done.
- **Evidenced / linked:** Key items note verification location, timestamp, or confirmer.
- **Bounded in length:** Decision-point checklists stay short; deep details belong in runbooks/SOPs.

### 11.1. Checklist Types by Phase

| Type | When opened | Primary owner |
| --- | --- | --- |
| **Initial triage & declaration** | After credible alert/symptom or user report | Primary on-call, declarer |
| **Incident Command activation** | When policy requires cross-team/major coordination | IC / duty coordinator |
| **Technical mitigation** | Before executing production-impacting changes | Technical Lead / action owner |
| **Communications** | Before every internal/external update | Communications Lead |
| **Recovery verification** | When impact appears reduced and recovery needs proof | IC + affected owners |
| **Handoff** | Shift change, IC/owner swap, or moving from triage to cleanup | Outgoing and incoming |
| **Closure & learning** | When considering incident closure and postmortem prep | IC / Scribe / owners |

Phase checklists complement one another; **they do not imply one person checks every box alone**.

## 12. First-Minutes On-Call Checklist

**Trigger:** Alert potentially impacting users, data discrepancy spotted, or credible report received.

- [ ] Confirm **service_id, environment, region, and journey**; avoid debugging staging/canary by mistake.
- [ ] Verify data freshness, representative traffic, and signs of **user/business impact**.
- [ ] Record **estimated first impact, detected_at**, and what is known/unknown.
- [ ] Check for signs of **data loss/corruption, leak, duplicate txns, safety risk, or rapid spread** requiring immediate activation.
- [ ] Consult declaration policy; triage severity **by current impact**, not a lone alert label.
- [ ] Declare incident/provisional incident if warranted; record **incident_id, declared_at, tier, and rationale**.
- [ ] Page primary/dependency owners; if no ACK, follow escalation path—never leave unowned.
- [ ] Open incident record/coordination channel; name interim coordinator and next update time.
- [ ] Attach symptom runbook, dashboards, and dependency map; withhold edits missing key preconditions.
- [ ] If runbook fails or observability is broken, **log limitations and page domain experts**.

**Do not wait to complete every check before declaring** when high risk is credibly evidenced. This checklist helps responders recognize when to mobilize instead of stalling for root cause.

## 13. Incident Command Activation Checklist

**Trigger:** Major incident, multi-team impact, or policy requiring an IC.

- [ ] **Primary/backup IC** confirmed acceptance, not just tagged in chat.
- [ ] **Technical Lead**, Communications, Scribe, and main workstream owners assigned; dual roles explicit.
- [ ] Main coordination channel/bridge active; record link pinned, access permissions verified.
- [ ] State **immediate impact-reduction goal** and user criteria for recovery.
- [ ] Record severity/impact by segment, evidence source, and **certainty level**.
- [ ] Assign key hypotheses, owners, and report-back times; prevent uncoordinated parallel edits.
- [ ] Set check-in cadence and internal/customer update schedule per policy.
- [ ] Clarify approval authority for **rollback, failover, data edits, and external notices**.
- [ ] Flag **data, security, retry storm, and shared-dependency** risks to watch.
- [ ] If chat/SSO/tracker breaks, activate approved backup path and keep **one canonical timeline**.

The IC assigns concrete actions with named owners. Never step into technical authority roles merely because you are moderating the call.

## 14. Pre-, During-, and Post-Mitigation Checklists

### 14.1. Pre-Action

- [ ] Problem and **impact goal** clearly stated: which journey's failure are we reducing?
- [ ] Sufficient evidence supports hypothesis/measure; lower-risk options weighed?
- [ ] Confirmed **exact service, environment, account, region, version, and traffic cohort**.
- [ ] Action falls inside managed runbook/script at the right **tested version**?
- [ ] Named executor, approver, and **JIT/break-glass** conditions met if needed?
- [ ] Checked **data consistency, idempotency, replication, backups/snapshots** where relevant?
- [ ] Fresh metrics/SLIs available to observe post-change impact?
- [ ] Documented **stop conditions, safe rollback steps, and irreversible risks**?
- [ ] IC and potentially impacted teams notified of timing and scope?
- [ ] Place ready to log **change ID, timestamp, actor, approver**, and outcome?

### 14.2. During Action

- [ ] Execute within **exact scope**, step by step, favoring canary where appropriate.
- [ ] No conflicting changes running simultaneously on the same component/data.
- [ ] Watch user impact and safety metrics; abort if stop conditions trigger.
- [ ] Post key changes and **execution status** to main coordination channel.

### 14.3. Post-Action

- [ ] Measure before/after deltas over a meaningful window; never rely on one request.
- [ ] Verify journeys across previously affected regions, cohorts, payment methods, or tenants.
- [ ] Check **unknown-state data, queues, retries, DLQs, webhooks** where relevant.
- [ ] On failure, execute stop/revert **only if safe and authorized**; otherwise escalate.
- [ ] Log outcome and continue/monitor decision; update IC and Communications.
- [ ] Revoke temporary rights and close privileged sessions once unneeded, logging evidence.

## 15. Communication and Recovery Verification Checklists

### 15.1. Pre-Dispatch Communication Check

- [ ] Right recipients and **channels**: internal, CS, customers, vendors, security/privacy.
- [ ] Leads with **user impact**, verified scope, and timestamps.
- [ ] Separates facts, hypotheses, and unknowns; never blames vendors/teams/people.
- [ ] Zero personal data, sensitive logs, tokens, accounts, or unapproved internal details.
- [ ] Includes **approved** customer safety guidance; avoids prompting unguarded payment retries.
- [ ] No baseless ETA promises; states **next update time**.
- [ ] Approved by Communications/authorized role; security/privacy/legal engaged where needed.
- [ ] Dispatched version, timestamp, approver, and link archived in incident record.

### 15.2. Pre-Recovery Declaration Check

- [ ] **End-to-end SLIs** of affected journeys meet policy acceptance levels.
- [ ] Beyond HTTP 200 / Running pods: synthetic or valid transactions prove user outcomes.
- [ ] Verified **every affected region/tenant/cohort/method**, not just one small sample.
- [ ] Data/money/transaction states reconciled or remaining items controlled per policy.
- [ ] Queue lag, DLQs, webhooks, retry storms, and background jobs cause zero uncontrolled impact.
- [ ] No new risks from mitigation itself; stability held long enough to avoid premature claims.
- [ ] Technical owners supply evidence, IC confirms per policy, Comms updates residual status.
- [ ] If partial recovery only, announce **partial recovery** and keep open items/impacts explicit.

### 15.3. Pre-Closure Check

- [ ] **First impact, detected, declared, mitigated, recovered, closed** times recorded/estimated with sources.
- [ ] Remaining active mitigations and special rights handed off or revoked appropriately.
- [ ] Open follow-ups have **owners, due dates, residual impact level, and tracking paths**.
- [ ] Relevant stakeholders received appropriately scoped closure/recovery updates.
- [ ] Timeline holds enough decisions and evidence for a blameless postmortem.
- [ ] Postmortem lead, runbook gaps, and action items identified; closure need not wait for all long-term fixes if policy permits.

**Closing an incident differs from closing improvement work.** Postmortems and runbook tests typically follow closure with clear ownership, while unresolved customer consequences must keep active management.

## 16. Structured Data Checklist Template

Some orgs auto-generate checklists by severity and role. The YAML example below illustrates **design schema** only, not live config for any specific incident system:

~~~yaml
checklist_id: checkout-recovery-review
version: "example-1.0"
applies_to:
  journey_id: paid-checkout
  environment: production
owner_team: commerce-reliability
trigger: before_declaring_recovered

items:
  - id: journey-success
    task: Verify legitimate paid-checkout completion for affected segments
    responsible_role: checkout-technical-lead
    evidence_required: true
    evidence_type: dashboard_and_safe_end_to_end_test
    required: true
  - id: pending-payment-reconciliation
    task: Confirm pending payment states are reconciled or controlled
    responsible_role: payments-owner
    evidence_required: true
    required: true
  - id: order-consistency
    task: Confirm order records and payment references are consistent
    responsible_role: data-platform-owner
    evidence_required: true
    required: true
  - id: async-backlog
    task: Review queue age, webhook retries, and DLQ
    responsible_role: messaging-owner
    evidence_required: true
    required: true
  - id: customer-update
    task: Publish verified recovery status with remaining impact
    responsible_role: communications-lead
    evidence_required: true
    required: true

response_options: [DONE, BLOCKED, NOT_APPLICABLE, NOT_DONE]
not_applicable_requires_reason: true
completion:
  reviewed_by: incident-commander
  record_timestamp_with_timezone: true
  store_evidence_in_canonical_incident_record: true
~~~

Never incentivize responders to **tick DONE just to clear checkboxes**. **BLOCKED/NOT_DONE** items must stay visible and drive explicit choices: keep incident open, obtain authorized risk acceptance, or track residual tasks per policy.

## 17. Connecting All Three Asset Types into the Response Flow

### 17.1. From Alert to a Clear Starting Point

~~~mermaid
flowchart LR
    A["Alert / customer report"] --> B["Service catalog + incident policy"]
    B --> C["Symptom/journey runbook"]
    C --> D["Triage / declare checklist"]
    D --> E["Incident Command and timeline"]
    E --> F["Mitigation runbook + guardrails"]
    E --> G["Comms templates + approval"]
    F --> H["Recovery checklist"]
    G --> I["Published updates"]
    H --> J["Recovered / closed per evidence"]
    J --> K["Postmortem + fix runbooks/templates/checklists"]
~~~

This diagram shows **information flow**, not strict sequential execution. In major incidents, investigation, mitigation, coordination, and communication typically run **in parallel**.

### 17.2. Shared Sources of Truth to Avoid Contradictions

| Field | Authoritative source to use | Referencing assets |
| --- | --- | --- |
| **service_id and owner** | Service catalog | Runbooks, checklists, alerts |
| **Current on-call** | Paging / on-call tool | Runbooks, playbooks, checklists |
| **Incident ID, severity, impact, status** | Incident tracker | Comms templates, checklists, coordination channel |
| **Dashboards / traces** | Observability system | Runbooks, recovery checklists |
| **Operational rights** | IAM / PAM and access policy | Runbooks, mitigation checklists |
| **Publication policy** | Communications policy | Comms templates, approval checklists |
| **Operational script versions** | Approved repository/scripts | Runbooks, post-incident review |

If a value must be copied, state **source, timestamp, and staleness risk**. Never hardcode current on-call names inside runbooks; shifts rotate constantly.

### 17.3. Access When Documentation Tools Fail

A great runbook trapped on a wiki behind a broken SSO helps nobody. Maintain:

- An approved, permission-controlled backup reading path;
- minimal snapshots for critical runbooks/phone routes with **versions and update workflows**;
- usable comms/log templates when chat/trackers go down;
- separate emergency access workflows, **never embedding secrets in snapshots**;
- drills with new on-call responders lacking old login sessions.

Verify backup paths for **true independence from SSO/DNS/region**, not merely a second URL hitting the same backend.

## 18. Version Governance, Review, and Quality

### 18.1. Lifecycle of Runbooks and Templates

| Status | Meaning | Transition condition |
| --- | --- | --- |
| **Draft** | Authoring in progress, unverified | Has reviewer and test scope |
| **Reviewed** | Owner and domain experts checked logic | Still must prove executability |
| **Tested / Verified** | Tested for stated scenario, roles, permissions, and version | Has evidence and test limits |
| **Partially verified** | Some branches or environments tested | Unchecked steps clearly marked NOT TESTED |
| **Stale** | Impacting change occurred or past review window; needs re-check | Never treat as safe recovery guarantee |
| **Retired** | No longer part of live architecture | Retain history for postmortems if needed |

**A recent edit date does not prove testing.** Record **who tested**, in which role/permissions, at which system version, what completed, and what limits remain.

### 18.2. Changes Requiring Mandatory Review

- API, retry logic, idempotency, feature flag, or transaction-flow changes.
- Service splits/merges, region/cloud/cluster moves, data-source or replication changes.
- Observability tool, alert label, on-call route, IAM/PAM permission, or SSO config updates.
- Vendor, payment method, security, contract, or communication-rule changes.
- Real incidents revealing missing runbook steps, bad data, skipped checklists, or misleading templates.
- Failed game days where newcomers could not locate docs or executed unsafe steps.

Tie **review triggers** to architecture and deploy changes rather than relying solely on quarterly reminders. Stale runbooks need prominent warnings and owner fixes before guiding risky work.

### 18.3. Maintenance Accountability

| Asset | Content owner | Required reviewers |
| --- | --- | --- |
| Service runbook | Service owner / on-call rotation | Platform, data/security if relevant |
| Sensitive-change SOP | Domain resource owner | IAM/security, data owner, or right approver |
| Major incident playbook | Incident management / SRE | IC, engineering, Comms, CS/Business |
| Comms templates | Communications / Customer Operations | IC, legal/privacy/security as needed |
| Phase checklists | Incident management + teams | Active on-call, backup IC, Scribe |
| Doc test suite | Asset owner + drill lead | New on-call or non-author reviewers |

Maintainers need a **fast post-incident feedback loop**. Fix a missing checkbox or broken URL via quick tasks rather than waiting for a lengthy postmortem.

## 19. Testing Documentation via Tabletops and Game Days

### 19.1. Why Reading Reviews Are Not Enough

Reviewers understand docs because they built the system, whereas a new on-call engineer may not recognize legacy cluster names, lack dashboard access, or misunderstand "safe rollback". Bring in **non-author participants** accessing docs like a live shift.

| Test tier | Goal | Evidence |
| --- | --- | --- |
| **Static review** | Mandatory sections, links, metadata, permissions present | Review checklist, owner sign-off |
| **Walkthrough** | On-call finds right runbook and picks branch by symptom | Lookup time, questions raised, broken links |
| **Tabletop** | IC/Technical Lead/Comms grasp decision points and messaging | Decisions, drafted notices, evidenced checklists |
| **Safe technical test** | Queries, dry-runs, permissions, scripts work in approved scope | Test logs, harmless or sandbox runs |
| **Controlled game day** | Tools and roles coordinate under simulated faults | Timeline, stop conditions, end-to-end results |
| **Incident feedback** | Runbooks/templates/checklists hold up under real pressure | Action items from blameless reviews |

You do not need production outages to prove everything. **Never intentionally delete data, disable audits, or break prod SSO/PSPs** just for a test. For high-risk branches, tabletop + sandbox + approval reviews may be right; mark **not tested in production** rather than claiming absolute verification.

### 19.2. Runbook Evaluation Rubric

1. Can a new responder locate the doc from an alert within target time?
2. Do title/triggers match symptoms rather than steering readers into an assumed root cause?
3. Are dashboards/traces scoped to the right region, version, and fresh enough?
4. Do any steps lack permissions, use vague terms, or require author memory?
5. Are **stop points clear** when data corrupts, audit drops, observability fails, or authority lacks?
6. Is rollback verified; are **irreversible cases** explicitly flagged?
7. Can responders prove user impact dropped, data is accurate, and backlogs drained?
8. Did participants log full decisions, change IDs, and open follow-ups?

If a line cannot be executed, **mark FAIL or PARTIALLY VERIFIED** and assign a fix owner. Never validate docs by having the author stand beside the tester coaching verbally.

### 19.3. Template and Checklist Evaluation Rubric

- Do templates let Comms send an update **before root cause is known**?
- Can drafters fill **scope, timestamps, next update** without inventing an ETA?
- Do templates accidentally leak internal IDs, personal numbers, txn data, or tokens?
- Are **approvers and release channels** explicit?
- Do checklists assign clear owners and triggers, with N/A handling for non-applicable items?
- Do users distinguish **mitigated from recovered/closed**?
- Can teams log DONE/BLOCKED evidence and hand off owned remaining work?

## 20. Integrated Scenario: 09:05 Through Postmortem

### 20.1. Initial Facts

A hypothetical online store has Checkout API, Payment Adapter, Order Database, and Notification Worker. At **09:05**, prepaid completion in Region A drops from 98% to 79% over the measurement window; customer reports show charges approved without receiving order IDs. At 09:04 a routing config changed, though **causality is unproven**. Pay-on-delivery remains roughly normal.

**Response goal:** Reduce prepaid failures without causing double charges, preserve order consistency, and inform customers honestly.

### 20.2. Which Asset Applies at Each Step?

| Hypothetical time | Action | Response asset | Evidence and output |
| --- | --- | --- | --- |
| **09:06** | On-call checks impact and decides to declare incident | Triage checklist + checkout symptom runbook | SLIs by method/region, incident ID |
| **09:08** | IC mobilizes Payments/Data Platform, opens channel | IC checklist + coordination playbook | Assigned roles and owned workstreams |
| **09:10** | Comms dispatches initial notices | Internal & customer templates | Known scope, unknowns, update schedule |
| **09:12** | Payments separates PSP timeouts from commit errors | Runbook diagnose branch | Traces, DB evidence, statused hypotheses |
| **09:15** | Proposes routing rollback | Mitigation checklist + approval SOP | Rights, versions, data integrity, stop criteria |
| **09:18** | Authorized action executes in bounded scope | Action runbook, change record | Change ID, actor, post-change p95/error/journey |
| **09:25** | New txns improve; pending txns remain | Mitigated template + recovery checklist | Honest update: impact reduced, reconciliation ongoing |
| **09:40** | Reconciles txns and queues, checks journeys | Recovery checklist and data owner | Recovery evidence across affected segments |
| **Post-incident** | Synthesizes timeline and improvements | Closure checklist, postmortem template | Action items with owners, due dates, re-tests |

Times and figures are **training examples**, not SLAs, severities, or ETAs. Approvals follow organizational policy and action safety.

### 20.3. Three Consistent Messages

**Update to IC (09:12):**

> "Paid-checkout success in Region A dropped from ~98% to 79% per journey dashboard. Checking PSP-approved transactions lacking matching Order Database rows. The 09:04 routing change is under review, not yet confirmed as cause. Payments owns checking PSP; Data Platform owns checking commits. Next report at 09:20."

**Update to Customers (09:12):**

> "Some customers using prepaid payments may experience issues completing orders. Our engineering team is investigating and checking transactions with uncertain outcomes. If you were charged without seeing an order ID, please check status via support before retrying. We will update at the published time."

**Post-Mitigation Update (09:25):**

> "New transaction completion rates have improved in the affected area. We continue monitoring and reconciling earlier transactions with unclear states. No final conclusion on full impact yet; next update after the scheduled checkpoint."

These three differ in detail yet **never contradict**: all separate measured facts, unknowns, and consequences under treatment. Avoid promising "no lost orders / no double charges" before verification finishes.

## 21. Common Mistakes

| Mistake | Why dangerous | Fix |
| --- | --- | --- |
| **Runbook says only "check logs"** | Unclear which logs, scope, or confirmation signal | Specify sources, filters, expected results, next branches |
| **Runbook assumes a guessed root cause** | Misleads on-call before root cause is known | Index by symptom/journey with verification branches |
| **No preconditions / stop points** | Act without permissions, data, or observability | Document guardrails, stops, escalation, alternatives |
| **Copy-pasting commands from blogs into prod** | Wrong version, environment, or destructive effect | Repo-reviewed scripts, dry-run/sandbox, rights, change ID |
| **Treating "rollback" as always safe** | Migrations/replication can break compatibility | Verify data state and real reversal conditions |
| **Comms template blames vendors** | Turns hypotheses into false public claims | Anchor in evidence and certainty tiers |
| **Every template forces an ETA field** | Pressures responders into baseless guesses | Allow "no reliable ETA yet"; commit to next update |
| **Sending unapproved updates** | Leaks data or violates policy | Separate gathering, drafting, approving, publishing |
| **Overlong checklists with no triggers** | Ignored under crisis pressure | Short phase/role checklists; deep details in runbooks |
| **Ticking DONE without evidence** | Creates false recovery confidence | Require evidence links; justify N/A and BLOCKED |
| **Closing solely on healthy API metrics** | Misses pending txns, DLQs, corrupted data | Base recovery on journeys and correctness |
| **Embedding personal phones/secrets in runbooks** | Goes stale and leaks credentials | Link to live on-call tools and controlled IAM |
| **Never testing with newcomers** | Author's tribal knowledge fails live shifts | Tabletop with non-authors |
| **Docs trapped on wiki behind failing SSO** | Unreadable when needed most | Versioned, permissioned, drilled backups |
| **Skipping post-incident updates** | Same gaps repeat next outage | Owned/dated action items with re-tests |

## 22. Applied Exercise

**Context:** A medical booking platform has Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, and Notification Worker. A prepaid booking is complete when **the slot is validly reserved, booking record saved accurately, and valid payment confirmation exists**. SMS sends asynchronously after confirmation. Over the weekend, users report "paid but no booking code"; simultaneously, Notification Worker has a backlog and Identity fails for a subset of users.

**Practice tasks:**

1. Build a **three-runbook symptom index**: login failures, unclear payment state, delayed notifications. Record owner, trigger, evidence sources, and branch-pivot conditions for each.
2. Write **one runbook** for payment confirmed without booking created: metadata, triage, at least three hypotheses, preconditions, stop conditions, approvals, mitigations, rollback/irreversibility assessment, and verification criteria.
3. Explain why **Notification Worker backlog** may not be the direct cause of booking API failures yet still must be tracked as customer impact.
4. Draft an **internal declaration template** with provisional severity, IC, owners, impact, unknowns, goal, and update time.
5. Draft a **customer notice template** before root cause is known; show how to prevent duplicate charges without blaming the PSP.
6. Draft a **post-mitigation notice template** when new bookings work while older transactions remain pending.
7. Build a **pre-action checklist** for switching payment providers or rolling back Appointment API, with data-safety conditions and authority.
8. Build a **recovery checklist** covering prepaid/pay-at-clinic bookings, slot/payment correctness, webhooks, queue backlogs, and regional cohorts.
9. Simulate main wiki/runbooks unreachable via SSO outage: where do responders get backups, how do they verify version, and who can use emergency access?
10. Plan a tabletop with a new on-call responder, IC, Technical Lead, Comms, and Scribe; give four injects, PASS/FAIL outcomes, and three action items with owners/due dates/verification evidence.

**Self-check hints:**

- Runbooks must guide from **symptoms** to **testable hypotheses**, never locking onto "PSP down".
- When transaction states are unclear, **never blindly retry payments** or run uncontrolled production edits.
- Delayed SMS may be separate if bookings do not depend on SMS, though customers still feel impact.
- Never mark "recovered" just for API HTTP 200; verify slots, money, booking codes, data, and backlogs.
- Strong comms templates work **before root cause and ETA exist**, using clear update schedules.
- Key checklist steps need **owners, evidence, and DONE/BLOCKED/N/A states**, not gut feelings.

## 23. Acceptance Checklist for the Response Asset Suite

- [ ] **Runbook index organized by symptom/journey**, not solely by root cause.
- [ ] Each runbook carries **service_id, scope, owner, version, last verified, and linked sources**.
- [ ] Sequence **triage → diagnose → decide → mitigate → verify/rollback → escalate/handoff** has crisp conditions.
- [ ] Production change steps state **goal, preconditions, authority, stop conditions, checks, and data risks**.
- [ ] Zero passwords/tokens/secret keys or uncontrolled personal contacts inside documentation.
- [ ] Runbooks link to dashboards, traces, service catalog, dependency maps, IAM/SOPs, and live on-call routes.
- [ ] Templates cover **initial, periodic update, mitigated/monitoring, recovered/resolved, and vendor escalation**.
- [ ] Communication templates separate **facts/hypotheses/unknowns**, affected scope, safety guidance, and next update.
- [ ] **Draft/approve/publish** roles are clear; special workflows exist for security, data, or legal cases.
- [ ] Checklists cover **triage/declaration, IC activation, mitigation, comms, recovery, handoff, closure** by role.
- [ ] Checklists have clear triggers, concise actions, **DONE/BLOCKED/N/A** tracking, and evidence.
- [ ] Recovery checklist checks **end-to-end SLIs, data, affected segments, and backlogs**, not just component health.
- [ ] When SSO/wiki/loggers fail, teams still have **approved, versioned, data-protected** asset access.
- [ ] Reviewed and tested by **non-author responders** in approved environments/scopes.
- [ ] Untested branches marked **PARTIAL/NOT TESTED**, never self-certified verified.
- [ ] Assigned owners update assets after architecture, permission, vendor, alert changes, and incidents.
- [ ] Assets support **timelines, decisions, follow-up delegation, blameless postmortems**, and re-test actions.

**Key takeaway:** Runbooks tell responders **how to check and act safely**; communication templates tell them **what to say, to whom, with what certainty**; checklists ensure **critical decisions and evidence are never skipped**. A truly ready asset suite must be **findable, followable, usable when primary tools degrade, verifiable by outcome, and updated after changes/incidents**. It empowers Incident Command to coordinate smoothly without forcing anyone to rely on memory under pressure.
