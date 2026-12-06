# The Communications Lead Role and Stakeholder Updates

When a service experiences an incident, the engineering team must investigate and restore the system, while customers, operations support, management, dependent teams, and sometimes external partners also need to know what is happening. If everyone asks engineers directly for progress, the responders fixing the problem lose focus; if nobody provides updates, users easily misinterpret the impact and the organization may make decisions based on outdated information. The **Communications Lead (Comms Lead)** solves this problem by turning verified response facts into updates delivered to **the right audience, at the right time, with the right level of certainty**.

This lesson belongs to the **Incident Command** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Across the DevOps/SRE incident management capability chain—from detection, impact classification, Incident Command, investigation, mitigation, and recovery verification to blameless postmortems, runbook improvements, and drills—the Comms Lead bridges **command cadence** and the **information needs** of affected parties. This role does not automatically hold authority to confirm root cause, decide technical mitigations, or disclose sensitive information outside approval workflows.

## Learning Objectives

After completing this lesson, you will be able to:

1. Define the duties, authority boundaries, and collaboration model of the Comms Lead with the Incident Commander (IC), Technical Lead (TL), timeline scribe, and relevant teams.
2. Build a stakeholder map selecting channels, cadence, information owners, and approval workflows by impact severity.
3. Write initial notices, mid-incident updates, post-mitigation monitoring updates, and recovery notices using accurate, clear, non-speculative language.
4. Distinguish verified facts, provisional assessments, unknowns, and commitments; handle ETA requests, shifting facts, or delayed updates.
5. Maintain communication logs, perform shift handoffs, and feed communication gaps into postmortems, runbooks, and drills.

## 1. Why Is Communication Part of Incident Response?

A technical incident has two parallel workstreams:

- **Service recovery:** assessing impact, assigning responders, investigating, deploying mitigations, and verifying outcomes.
- **Reducing stakeholder uncertainty:** stating clearly whether they are affected, the known status, what the team is doing, what users should do if anything, and when the next update will arrive.

A good update does not need to explain every technical detail. For example, payment users need to know whether transactions completed and whether to retry; support needs consistent answers for tickets; dependent engineering teams need to know which APIs are disrupted; incident management needs impact levels, risks, and pending approval decisions.

The Comms Lead reduces **information noise**, **contradictory messages**, and **update gaps**. Additionally, clearly timestamped communications provide vital inputs for the incident timeline and post-incident review.

> **Core principle:** Update on schedule even when there is little progress; state clearly what is known and what is unknown; never turn estimates into commitments or hypotheses into confirmed causes.

## 2. Role and Authority Boundaries

### 2.1. What Is the Communications Lead Responsible For?

Within their assigned scope and organizational processes, the Comms Lead typically:

1. **Builds the communications plan:** defines audiences, channels, languages, update cadence, approvers, and escalation thresholds.
2. **Gathers source facts:** checks with the IC on coordination status, the TL on impact and technical evidence, and customer support on lived experience; separates verified facts from speculation.
3. **Drafts audience-appropriate updates:** leads with impact, follows with progress, notes information bounds, and specifies the next update time.
4. **Coordinates approvals and publication:** routes content to authorized approvers when policy requires, selects the right channel, and logs send timestamps.
5. **Maintains consistency:** one incident shares one core set of statuses, timestamps, and key facts, tailored in detail per audience group.
6. **Monitors questions and feedback:** routes new reports back to IC/TL, updates FAQs, and clarifies confusing messaging.
7. **Hands off and maintains an audit log:** stores published notices, approvers, channels, update timestamps, and corrections or retractions.

The Comms Lead should have proactive authority to **remind the team of upcoming update deadlines, request needed data, and alert the IC when verified sources are missing**. This authority does not include inventing ETAs, defining incident scope unilaterally, or stating root cause without evidence and proper approval.

### 2.2. Collaboration with Other Roles

| Role | What they provide or decide | Relationship with Comms Lead |
| --- | --- | --- |
| **Incident Commander (IC)** | Current impact level, incident status, priorities, coordination decisions, escalations, response cadence. | Aligns on communication goals, key recipients, mandatory status changes, and update timing. |
| **Technical Lead (TL)** | Evidence of failures, technical scope, actions taken, effectiveness, risks, recovery criteria. | Verifies technical claims; helps translate technical terms into user impact. |
| **Change Executor / Operator** | Executed changes, results, rollout status, timestamps, and evidence links. | Input for describing progress, not the sole source confirming service recovery. |
| **Scribe / Timeline Owner** | Incident log: observations, decisions, owners, timestamps, and source links. | Syncs detection times, announcement timestamps, and correction history. |
| **Support / Customer Success** | Customer reports, recurring questions, failing transactions, affected user segments. | Receives FAQs/macros; feeds back real-world signals to refine impact scope. |
| **Security, Privacy, Legal** | Constraints on suspected intrusion, data leakage, notification obligations, and restricted information. | Approves messaging per authority; activates specialized channels if needed. |
| **Business / Product owner / designated leadership** | Business priorities, key accounts, risk decisions, contractual notification terms. | Helps pick appropriate audiences and detail levels without distorting evidence. |

In small teams, the IC or a support responder may temporarily dual-hat as Comms Lead. The team must **publicly declare who owns communications** and separate the role early if update volume or customer count grows. During major incidents, engineers actively fixing production should not simultaneously be tasked with continuously answering every stakeholder.

### 2.3. Separating Drafting, Approving, and Publishing Rights

**Drafting** means synthesizing information and proposing wording; **approving** means authorizing per process; **publishing** means posting the exact content to the designated channel. One person may handle multiple steps if delegated, yet an emergency does not waive mandatory approvals—especially notices involving security, personal data, legal matters, compensation, or contractual duties.

| Notice type | Typical preparer | Typical verification/approval required |
| --- | --- | --- |
| Updates in response channel | Comms Lead or Scribe | IC confirms status; TL confirms key technical facts. |
| Notices to support teams | Comms Lead | IC and Support Lead align on responses and business risk. |
| Status page outage notice | Comms Lead or status page operator | Follows incident disclosure policy and authorized spokesperson rules. |
| Email to key customers/partners | Customer Success / Comms Lead | Account owner, business lead, and designated approver. |
| Suspected data exposure, attack, or regulatory notice | Security/Privacy/Legal leads with Comms | Dedicated security incident response, legal, and authorized sign-off. |
| Press releases, compensation commitments | Corporate Communications / Legal / Leadership | Formal spokesperson and executive approval process. |

This table is a reference model. Actual approvers must come from organizational policy and documented delegation.

## 3. Building a Stakeholder Map

Not everyone needs the same content, timing, or access level. The Comms Lead must answer **who needs to know what in order to act properly**.

| Audience group | Questions they care about | Appropriate content | Example channels |
| --- | --- | --- | --- |
| **Direct response team** | Latest symptoms? Who is doing what? What decision is needed now? | Sourced metrics, labeled hypotheses, owners, blockers, deadlines/checkpoints. | Incident channel, bridge, incident record. |
| **On-call and dependent teams** | Which dependencies are impacted? Need to change operations or freeze deploys? | Components, regions, degradation level, coordination requests, change alerts. | Ops channels or paging/escalation. |
| **Customer support / sales** | What are customers experiencing? How should we respond? | Impact in business terms, FAQ, verified workarounds, update times. | CS channel, ticket templates, helpdesk notice. |
| **End users** | Which service is unavailable? Any user action required? When is the next update? | Service status, affected functions, safe guidance, next update time. | Status page, in-app notice, email when appropriate. |
| **Enterprise customers / partners** | Are integrations affected? Are separate notification terms triggered? | Relevant APIs/flows, confirmed impact, interim guidance, support contact. | Contractual email/ticket, partner portal. |
| **Leadership / product owners** | How severe is business impact and risk? Are decisions needed? | Annotated scope estimates, progression, risks, active measures, escalation asks. | Executive channel, periodic short briefs. |
| **Security, Privacy, Legal** | Any data incident signs or legal obligations? | Restricted evidence, investigation status, verified facts, decisions needing approval. | Access-restricted channels per policy. |

Audience segmentation must consider **information access boundaries**. Internal templates may include ticket IDs, component names, and private dashboard links. Public notices should include only shareable facts—never exposing personal identifiers, access keys, attack vectors, or details that heighten security risk.

### Rules for Tailoring Messages by Audience

1. **Describe impact in reader-relevant terms.** "Unable to complete checkout" helps customers more than "HTTP 502 at ingress."
2. **Provide only the detail needed for their decisions.** Support needs to know whether to advise users to retry; leadership needs to know which risk decision is blocked.
3. **Never create competing truths.** Core status facts and timestamps must stay synchronized; differences lie primarily in framing, access scope, and action guidance.
4. **Account for contracts and regions.** Different customers may have agreed channels, languages, thresholds, or notification deadlines; use organizational procedures to verify.

## 4. Communication Plan Upon Incident Declaration

When the IC activates Incident Command, the Comms Lead should draft a brief plan before sending multiple updates. The plan covers:

- **Identification:** incident ID, provisional impact level, status, and known start time (with timezone).
- **Sources of truth:** incident channel/timeline, relevant dashboards, who confirms technical scope, and who confirms user impact.
- **Recipients:** internal teams, Support, customers, partners, escalation contacts, and restricted-access channels if applicable.
- **Owners:** who drafts, approves, publishes, backs up, and can take over on shift change.
- **Cadence:** initial notice, scheduled intervals, immediate triggers for out-of-band updates, expected time of next update.
- **Messaging change triggers:** expanding scope, SEV change, verified workaround, mitigation start/completion, transition to monitoring/resolved, security elements.
- **Handling missing facts:** write "verifying", attach a follow-up deadline, never fill gaps with guesses.

### Information Flow Diagram

~~~mermaid
flowchart TD
    A["Monitoring, engineering, support: incident signals"] --> B["IC confirms status and priority"]
    A --> C["TL verifies technical facts"]
    B --> D["Comms Lead synthesizes known facts"]
    C --> D
    E["Support/Product/Security: impact and constraints"] --> D
    D --> F{"Sensitive info or approval needed?"}
    F -- "Yes" --> G["Escalate to authorized approver"]
    G --> H["Tailor versions by audience group"]
    F -- "No" --> H
    H --> I["Publish to right channel, log copy and timestamp"]
    I --> J["Collect questions, feedback, new facts"]
    J --> B
    J --> C
~~~

Note: this diagram illustrates information flow and controls; it does not imply every update requires the exact same approval tier. Real workflows must meet communication SLAs, customer commitments, and spokesperson policies.

## 5. Update Cadence and Mandatory Communication Milestones

**The engineering investigation cadence** and **stakeholder update cadence** may differ. For instance, investigators might hold checkpoints every 5–10 minutes while stakeholder updates go out every 15–30 minutes. These are examples only; actual frequencies depend on SEV, policy, customer agreements, and the team's ability to provide accurate updates.

| Incident phase | When to update? | Core content |
| --- | --- | --- |
| **Detected / assessing** | Promptly after verifying impact and determining notification is needed. | What disruption exists, who may be affected, investigating, next update time. |
| **Investigating** | On schedule, even with no new progress. | Verified scope, what is being checked, significant changes, unknowns. |
| **Mitigating** | When starting a major action and upon meaningful results. | Measure deployed (at reader-appropriate detail), impact changes, remaining risk. |
| **Monitoring post-mitigation** | When service improves but closure evidence is incomplete. | Metrics and business flows under verification, remaining impact, next update time. |
| **Confirmed recovered** | After IC receives proper confirmation from TL and relevant leads. | Recovery status, known impact window, user notes, support channel. |
| **Post-incident** | Per organizationally approved report publication deadlines/commitments. | Verified summary, post-incident review, and shareable improvement items. |

Do not wait for the next scheduled slot if any significant trigger occurs: **impact scope expands**, safety/security factors emerge, a **workaround** is verified, major service state changes, SEV is adjusted, users must take action, or prior facts proved inaccurate. These are **early update triggers**.

**If an update deadline is missed:** publish as soon as possible, state current verified status, provide a new update time, and log the delay cause internally for improvement. Never backdate timestamps or post an empty message pretending to be on time.

### Easy-to-Manage Schedule

~~~text
Incident: INC-042
SEV: 2 (provisional; per internal threshold)
Source channel: #inc-042 / incident record
IC: ...
TL verifying technicals: ...
Comms Lead: ...
External notice approver: ...
Recipients: Support, status page, affected enterprise customers
First publish: 09:10 ICT
Next schedule: 09:25, 09:40 ICT; update sooner on major change
Backup: ...
~~~

**Always specify the timezone** such as ICT (UTC+7) or ISO 8601 with offset when operating across regions. Avoid "today," "soon," or "in 15 minutes" unless recipients have an unambiguous reference timestamp.

## 6. Anatomy of a Trustworthy Update

A good template is brief enough to scan quickly while giving recipients actionable facts:

1. **Identifier and timestamp:** incident ID or service name, status, timestamp with timezone.
2. **Current impact:** verified affected functions and user groups; state scope limits if any.
3. **Changes since previous update:** observed outcomes, shareable mitigation actions, or "no significant change yet."
4. **Unknowns:** scope under investigation, ungrounded ETA, unconfirmed cause.
5. **Recipient actions:** whether a verified workaround exists; if not, never suggest retrying an operation that could create duplicate transactions.
6. **Next update:** time and channel, or an earlier trigger if major changes occur.

### Three Certainty Tiers When Writing

| Information level | Good example | Avoid writing |
| --- | --- | --- |
| **Verified observation** | "Since 09:02 ICT, some payment requests are failing to complete; we have logged errors in checkout." | "All payments are down" if only a subset is affected. |
| **Assessment / unverified hypothesis** | "The engineering team is checking a recent change and related dependencies." | "The incident was caused by this morning's deployment" before confirmation. |
| **Unknown** | "We do not yet have a reliable recovery time; next update at 09:30 ICT." | "Definitely fixed in 10 minutes" without basis. |

Wording should be **honest, specific, calm, and blameless**. Avoid unhelpful boasting about internal effort ("our team is working tirelessly") in place of what users need to know; instead write "we are applying measures to restore function X and verifying the outcome."

## 7. Incident Lifecycle Message Templates

The following examples assume the checkout service is failing for a subset of transactions. SEV levels, timestamps, and details are illustrative; substitute verified facts from the real incident.

### 7.1. Initial Internal Update

~~~text
[INC-042] SEV-2 (provisional) | 09:10 ICT | INVESTIGATING
Known impact: since approx. 09:02 ICT, some checkout requests are failing to complete.
Scope: initially observed in checkout service; other flows are being checked.
Unknowns: exact percentage of affected transactions, cause, and ETA.
IC: [role/assignee] | TL: [...] | Comms: [...]
Timeline/dashboard source: [internal link with proper access].
Ask: Support to aggregate timestamped reports; dependent teams to report new signals
in incident channel and hold related changes per IC directive.
Next internal update: 09:20 ICT.
~~~

Internal templates may be more detailed on owners, ticket IDs, and technical signals than external notices, yet must still protect sensitive data.

### 7.2. Initial Public Notice

~~~text
09:12 ICT — Investigating
We are observing an issue preventing some customers from completing
checkout payments. Our engineering team is determining the impact scope
and taking steps to restore service. We do not yet have a reliable
estimated recovery time. We will post an update on this status page
by or at 09:30 ICT.
~~~

Never publish hypotheses or internal data when recipients do not need them and approvals are absent. For money-handling services, never advise "click pay repeatedly"; instructions must be verified by TL and business leads to prevent duplicate transactions.

### 7.3. On-Time Update with No Progress Yet

~~~text
09:30 ICT — Investigating
The issue causing some payment transactions not to complete is ongoing.
There is no significant change in the verified impact scope.
The engineering team continues to investigate and evaluate mitigation options.
We cannot yet confirm the cause or recovery time.
Next update: 09:45 ICT.
~~~

A "no new developments" update is valid when it reflects reality, specifies the next update time, and does not conceal newly verified impact.

### 7.4. Update During Mitigation Deployment

~~~text
09:46 ICT — Recovering
We have applied a recovery measure to the checkout service.
Failed transaction rates are declining based on initial monitoring metrics.
We continue verifying payment completion and checking for residual impacts.
The service is not yet confirmed fully recovered.
Next update: 10:00 ICT, or earlier if status changes.
~~~

Avoid writing "issue resolved" merely because a rollback succeeded; wait for user-experience results and check side effects such as stuck orders, duplicates, or queue backlogs.

### 7.5. Monitoring Update

~~~text
10:03 ICT — Monitoring
Payment completion has improved following the recovery measure.
New transaction checks are returning normal results; we continue monitoring
stability and reviewing earlier affected transactions.
If your transaction status is unclear, please check your transaction history
or contact support; do not retry until confirmed guidance is provided by support.
Next update: 10:20 ICT.
~~~

Note: customer instructions in this example apply only if the business team has confirmed reconciliation channels exist and such guidance is safe. For other services, substitute the corresponding verified action.

### 7.6. Confirmed Recovery Notice

~~~text
10:25 ICT — Resolved
We have confirmed the checkout function is operating normally after monitoring
service metrics and checking new transactions. Disruption was recorded from
approx. 09:02 to 10:15 ICT for a subset of customers.
We continue handling remaining affected transactions via our support channel.
We apologize for the disruption.
~~~

The time window in this template must be confirmed by IC/TL and business facts. Never claim every case is settled if reconciliation work or secondary impacts remain.

### 7.7. Short Support Briefing Template

~~~text
Status: [investigating / mitigating / monitoring / resolved]
Affected customers: [verified scope; state explicitly if unclear]
Symptoms: [...]
Safe customer guidance: [approved workaround/action]
Do NOT advise: [e.g., retrying payment repeatedly while status is unclear]
Ticket logging: [incident ID, timestamp, transaction ID stored in proper system]
When to escalate: [sensitive signals, lost funds, data loss, VIP, new scope]
Status page and next update: [...]
FAQ owner: [...]
~~~

Never put personal data or payment card details into open or un-restricted incident channels. Support must use authorized tools and procedures.

## 8. Answering Tough Questions Without Making False Commitments

| Common question | Responsible answer | Why |
| --- | --- | --- |
| **"When will it be fixed?"** | "We do not yet have a reliable ETA. The team is verifying a recovery measure and will update at 10:00 ICT." | Separates **update time** from **recovery time**. |
| **"Was this caused by the new release?"** | "We are inspecting recent changes alongside related dependencies; no cause has been concluded yet." | Temporal correlation does not prove root cause. |
| **"Are all customers affected?"** | "So far we have verified impact on [scope]. Other segments are being checked." | Do not extrapolate from a sample. |
| **"Was any data lost?"** | "We are verifying data integrity with the owning team; there is not enough evidence to conclude yet." | High-risk claim requiring verification and escalation. |
| **"Should I retry right now?"** | "Please follow the verified guidance on our support channel / status page." | Prevents retries causing side effects. |
| **"Why was the update late?"** | "The update was delayed past the scheduled time. Current verified status is [...]; next update at [...]." | Acknowledges the gap instead of fabricating data. |
| **"Who is responsible?"** | "We are focused on restoring service and will subsequently review the conditions leading to the incident and preventive measures." | Do not conclude or assign personal blame before investigation. |

If an initial figure was wrong, **proactively issue a correction**: state the prior information, the re-verified fact, correction timestamp, and what changed. Do not silently delete inaccurate posts when channels require an audit trail. If sensitive data was accidentally posted, follow data-exposure handling procedures and preserve appropriate audit records; do not re-broadcast sensitive details in the correction.

## 9. Communicating During Security, Data, or Sensitive Situations

Not every security issue warrants immediate broad public disclosure, nor may reporting obligations be arbitrarily concealed. When there is **suspected data leakage, unauthorized access, tampered data, or fraud**, the Comms Lead must immediately:

1. Notify the IC and engage **Security Incident Response**, Privacy/Legal per active procedures.
2. Classify what is confirmed, what remains under investigation, and what may only be shared inside restricted groups.
3. Determine notification obligations under **contracts, legal jurisdictions, and organizational policy**, approved by authorized parties.
4. Keep messaging consistent across Support, Status Page, partners, and executives without leaking sensitive data.
5. Keep an audit trail of content, timestamps, approvers, recipient groups, and corrections for post-incident review.

Avoid publishing affected account names, exploit details, credentials, internal host addresses, customer data, or claiming "no data was leaked" before security confirms. Decisions on notifying regulators, customers, or the public must pass through designated authorities; the Comms Lead coordinates messaging and does not replace legal or security expertise.

## 10. End-to-End Scenario: One Incident, Multiple Audiences Needing Updates

*Hypothetical scenario. Timestamps and figures are for skill practice, not standard SEV thresholds.*

**09:02 ICT:** Checkout alerts show 5xx rate jumping from 0.2% to 22%. Support receives numerous reports of unclear transaction states. **09:06:** IC confirms incident creation, sets provisional SEV-2 per team policy, and assigns TL, Operator, Comms Lead, and Scribe. An enterprise customer relying on the checkout API is preparing a sales campaign.

### Coordination Script

| Time | Verified facts and decisions | What the Comms Lead does |
| --- | --- | --- |
| **09:07** | TL confirms checkout errors in region A; region B lacks matching signals; cause unknown. | Asks IC for notification scope, identifies metric source, lists Support, status page, and relevant partner contacts. |
| **09:10** | Incident declared, no reliable ETA yet. | Sends initial notice: impact, investigating status, next update time; issues initial FAQ to Support. |
| **09:18** | Suspected config change, unverified; TL evaluates rollback. | Does not name config change as cause; puts "evaluating recovery options" in internal note, requests TL confirmation before publishing. |
| **09:25** | Error rate has not dropped significantly; IC has no ETA. | Sends scheduled update despite lack of progress; routes Support's transaction-status questions to TL/Product. |
| **09:31** | Authorized approver approves rollback; Operator begins per runbook. | Syncs message with IC: applying recovery measure, avoids publishing unapproved technical details. |
| **09:40** | 5xx drops to 0.5%, but reconciliation queue is still rising; new transactions being verified. | States clearly **improved, not yet confirmed fully recovered**; instructs Support not to tell customers to retry when state is unclear. |
| **10:05** | TL verifies new checkouts work; business team continues clearing backlogged transactions. | Updates monitoring status, distinguishing new transaction capability from legacy transaction processing. |
| **10:25** | IC confirms recovery criteria; reconciliation tickets remain with a dedicated owner. | Publishes approved resolved notice, states impact window, support guidance, and next steps; logs all updates into timeline. |

### Three Different Messages at the Same Time (09:40)

**To internal engineering:**

> Region A checkout 5xx dropped from 22% to 0.5% after the 09:31 ICT change. Not yet confirmed resolved: TL is checking transaction success, reconciliation backlog, and duplicate errors. IC is holding monitoring/mitigating status per internal criteria; next checkpoint 10:00 ICT.

**To Support:**

> New payments show signs of recovery, though some earlier transactions may still have unclear outcomes. Instruct customers only per the approved transaction-lookup procedure; do not advise retrying payment until status is confirmed. Escalate suspected lost funds or duplicate charges via the escalation path.

**To status page:**

> The checkout service has improved following a recovery measure. We continue verifying transaction completion and addressing remaining impacts. We will provide our next update at 10:00 ICT.

All three share **the same underlying facts** while differing in detail level and required actions. None promises "fully recovered" just because one metric improved.

### When New Facts Contradict an Earlier Notice

Suppose at 09:50 **region B is also found to be failing**, even though the 09:10 notice stated "no impact observed in region B." Do not treat this as a contradiction to hide: the two observations belong to **different points in time**. The Comms Lead asks the TL to verify, alerts the IC due to expanded scope, issues an early update once approved, and explains clearly: "Latest data shows impact has expanded to region B; scope is being reassessed." Record detection, approval, and publication timestamps in the timeline.

## 11. Handling Communication Problems During Response

| Issue | Signal | How the Comms Lead handles it |
| --- | --- | --- |
| **Conflicting signals across sources** | Dashboard shows errors dropping while Support still gets many tickets. | Keep both observations with timestamps; ask TL/Support to analyze lag, customer segments, and backlog before concluding. |
| **No new data at update deadline** | TL is deep in investigation and cannot step away. | Send update with known current status, state no significant change, set next time; ask TL only for minimal required facts. |
| **No approver available in time** | External draft waiting as update SLA approaches. | Escalate via emergency approval path and use pre-authorized templates if policy allows; never bypass authority. |
| **Stakeholders ping individual engineers** | Engineers constantly interrupted, giving conflicting answers. | Centralize inquiries to Comms Lead/Support; publish official status source and FAQ. |
| **Internal data leaks into a draft** | Draft contains tokens, customer names, or restricted links. | Halt send, alert Security/Privacy per policy, restrict access, fix, and log audit trail. |
| **SEV level changes** | Impact expands or contracts significantly. | Confirm with IC, update stakeholder matrix/cadence and status history. |
| **Earlier update contradicts new update** | Scope, timestamps, or figures were revised. | Issue timestamped correction pointing out what changed, and update FAQ/status page per policy. |
| **Timezone / language differences** | International customers misread "10:00 AM." | Use ISO 8601/UTC offset, translate accurately, and get high-risk phrasing reviewed. |

## 12. Source-of-Truth System and Communication Log

Use **a single primary incident record** to hold impact, SEV, status, timeline, and source links. Other channels (chat, status page, helpdesk, email) are distribution outlets; they must not invent separate versions of the status.

Each communication log entry should include:

| Field | Meaning |
| --- | --- |
| **Timestamp + timezone** | Approval time and actual publish time to avoid confusion. |
| **Channel and audience** | Incident channel, Support, status page, customer email, or restricted channel. |
| **Message / link** | Preserves sent text or version for traceability. |
| **Verification source** | IC/TL, dashboard, ticket, business impact verifier. |
| **Drafter / approver / publisher** | Separates accountability per process. |
| **Next update milestone** | Communication commitment, owner, and early-update triggers. |
| **Corrections / feedback** | What changed and which questions require further investigation. |

Short log example:

~~~text
09:10 ICT | Internal #inc-042 | Initial update
Source: IC SEV-2, TL verified checkout error region A
Draft: Comms Lead | Confirmed: IC/TL | Sent: Comms Lead
Next: 09:20 ICT

09:12 ICT | Public status page | Investigating
Source: confirmed checkout impact, no ETA yet
Approved: authorized spokesperson | Sent: Comms Lead
Next: 09:30 ICT

09:40 ICT | Support FAQ v2 | New transactions improved, backlog remains
Source: TL metrics + Product reconciliation
Approved: IC / Support Lead per process
Next review: 10:00 ICT
~~~

The Comms Lead may automate schedule reminders and status posts where tooling supports it, yet **should never auto-publish unverified content** or let bots infer causes from a single metric. Tooling only enforces an established process.

## 13. Shift Handoff and Closing the Communication Loop

When the Comms Lead rotates off shift, they must hand off both current status and **outstanding communication commitments**. If the incoming shift does not know a 10:00 update was promised, the organization may miss a commitment even while engineering resolves the issue properly.

### Handoff Template

~~~text
INCIDENT: [ID] | SEV: [...] | STATUS: [...]
Current IC / TL: [...]
VERIFIED IMPACT: [...]
UNKNOWNS / MUST NOT CLAIM: [...]
APPROVED CORE MESSAGING: [...]
AUDIENCES / CHANNELS: [...]
LAST SENT MESSAGE: [link + timestamp]
NEXT UPDATE COMMITMENT: [timestamp + timezone, owner]
PENDING APPROVALS / ESCALATIONS: [...]
FAQ / OPEN QUESTIONS: [...]
SECURITY/PRIVACY/LEGAL CONSTRAINTS: [only shareable level]
INCOMING ASSIGNEE: [...] | CONFIRMATION: [...]
~~~

Once the IC confirms resolved, the Comms Lead does not merely post "all fixed" and leave the channel. They must:

1. Confirm **recovery status** from IC/TL and business leads.
2. State **remaining backlog** clearly (if any) and channels handling individual cases, avoiding claiming all transactions are settled.
3. Update all previously used channels so readers do not see the status page saying "resolved" while the FAQ still says "investigating."
4. Archive all updates, timelines, responses, approvals, and corrections.
5. If the organization has post-incident reporting commitments, confirm **owner and due date**; never invent causal conclusions before the postmortem.

## 14. Blameless Postmortem and Improving the Communications Runbook

Post-incident review looks not only at how long engineering took to restore systems, but also whether affected people received trustworthy information to act upon. Helpful questions:

- How long from impact verification to the **first notice**? Were there bottlenecks identifying approvers?
- Did stakeholders know **where to get official status**, or did they ping individual engineers?
- Did any update omit user impact, give an ungrounded ETA, or publish a hypothesis as a conclusion?
- When facts changed, were **corrections** fast enough and audited?
- Did Support have safe guidance for stuck transactions, retries, or data impact?
- Were internal and public channels consistent in **timestamps, wording, and status**?
- What can be pre-staged: message templates, contact matrices, backup approvers, FAQs, status page component mappings, schedule reminders?

Example of turning findings into improvement actions:

| Finding in drill or incident | Runbook action | Verification method |
| --- | --- | --- |
| Initial notice delayed because approver was unknown | Add primary/backup approvers and pre-authorized message templates. | Drill simulating unresponsive primary approver. |
| Support advised customers to retry causing duplicates | Add FAQ on transaction state verification and safe escalation path. | Support handoff test using stuck-transaction scenario. |
| Status page and internal times differed | Standardize timestamp format with offset and link to incident record. | Audit both channels during a game day. |
| TL repeatedly interrupted by ETA questions | Designate Comms Lead, set checkpoint schedule, and use "no ETA yet" template. | Count direct interruptions to TL during drill. |
| Nobody knew which line was corrected | Store notice versions, approver, publish time, and edit reason. | Reconstruct timeline from logs after drill. |

Every improvement action needs an owner, due date, and verification method. Writing "communicate better" is not actionable enough for next time.

## 15. Quick Checklist for the Communications Lead

**Upon assuming the role**

- [ ] I confirmed with the IC that I own communications, with a backup for shift change.
- [ ] I have incident ID, status, provisional SEV, timestamp/timezone, and primary information source.
- [ ] I know who confirms technicals (TL) and who confirms customer impact (Support/Product).
- [ ] I have the stakeholder list, channels, approval workflow, and access-restricted groups.
- [ ] I scheduled the update cadence and assigned who publishes on time.

**Before every update**

- [ ] I asked "what is **verified**?" and "what is **unknown**?"
- [ ] Impact is described in audience-appropriate terms without exaggerating scope.
- [ ] No root cause or ETA is stated without evidence and approval.
- [ ] Every workaround/user instruction has been verified safe.
- [ ] Messaging contains no secrets, personal data, or restricted information.
- [ ] The update includes status, timestamp, changes since last update, and next update time.
- [ ] Proper approver/publisher per process; final version saved to timeline.

**At closure or handoff**

- [ ] Resolved status was confirmed by IC based on TL and business evidence.
- [ ] All recipient channels are consistently updated; residual impacts have owners and support guidance.
- [ ] Incoming assignee knows update schedule, pending drafts, and sharing boundaries.
- [ ] Saved updates, send timestamps, corrections, feedback, and inputs for postmortem.
- [ ] Gaps in templates, approvals, FAQs, and update cadence logged as follow-ups.

## 16. Practice Exercises

**Exercise A — Writing the first update.** At 13:05 ICT, the team observes 12% of mobile login requests failing. Cause, workaround, and ETA are unknown. Write a public notice under 80 words. Required: known impact, investigating status, and next update time; no hypotheses.

*Hint:* "13:10 ICT — We are investigating an issue preventing some users from logging into the mobile app. Our engineering team is verifying the impact scope. We do not yet have a reliable recovery time. Next update will be provided at 13:30 ICT."

**Exercise B — Handling ETA pressure.** The sales director asks "Can you commit to fixing it before 14:00?" while the TL is still testing a rollback with unknown outcome. What should the Comms Lead do?

*Hint:* Check with IC/TL whether a reliable ETA exists. If not, do not commit to 14:00; state status as verifying mitigation, risks, and next update time. If an urgent business decision is needed, escalate for prioritized assessment rather than fabricating a number.

**Exercise C — Splitting messages.** During the same incident, Support needs to know how to handle customer inquiries while the database team needs to know whether to freeze changes. Draft two distinct updates based on the same verified status; mark which facts stay internal-only.

**Exercise D — Correction.** The 10:00 public notice stated only region A was affected. At 10:07, the TL confirms region B is also failing. Identify the required actions: notify IC, review SEV threshold, obtain approval, publish early update, log correction, and update FAQ.

**Exercise E — Handoff drill.** The communications lead leaves shift right before the 16:00 status page deadline. Which fields must the incoming responder read back and how should they confirm accountability to avoid missing the update?

## Key Takeaways

**The Comms Lead is responsible for making the response clear and trustworthy to everyone needing information.** The IC coordinates decisions and priorities; the TL verifies technical facts; Support/Product verify user impact and business needs; the Comms Lead gathers, drafts, seeks approval, publishes, and logs updates on a unified cadence. A good update answers **"what is impacted, what do we know, what are we doing, what is still unknown, what should recipients do, and when is the next update?"**—even before the incident has a confirmed cause or reliable recovery time.
