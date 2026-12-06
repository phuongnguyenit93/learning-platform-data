# Establishing Responsibility for Drafting, Verifying, and Approving Notifications

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why **drafting – verifying – approving – publishing** are four distinct activities in external incident communications; distinguish **ACKing task receipt** from an **APPROVE decision** and **SENT/DELIVERED evidence**.
2. Design a **clear accountability model** for the Incident Commander (IC), Communications Lead, drafter, technical/business verifiers, Security/Privacy/Legal, customer/partner relationship owners, authorized approvers, publishers, and Scribe.
3. Build a **RACI/DRI matrix and delegation/backup mechanism** by notice type, audience, channel, sensitivity, and urgency; avoid "multiple reviewers" where no one holds final decision authority.
4. Draft updates containing **incident ID, audience, scope, verified status, unknowns, safe actions, and next update milestone**, without guessing root cause, ETA, customer percentages, or transaction states.
5. Verify each **claim** against sources with timestamps, scope, and owners; separate facts, estimates, hypotheses, finalized decisions, commitments, and content requiring specialist review.
6. Manage **approvals by version, scope, channel, language, and timestamp**, preventing stale drafts or unauthorized post-approval edits to recipients/content; handle rejections, revision requests, and absent approvers.
7. Establish a drafting – verification – approval – dispatch cadence that **meets urgency** while keeping data, legal, and authority guardrails; define valid emergency approval paths rather than bypassing controls.
8. Verify publication outcomes, correct inaccurate notices, maintain upcoming update schedules, hand off responsibilities across shifts, and use logs to improve runbooks, drills, and blameless postmortems.

This lesson is in the **External Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The broader competency spans detection, severity classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **who owns drafting, verifying, authorizing, and actually sending notifications** to users/partners while technical details are still changing.

> **Foundational Principle:** **A draft is not an authorized notice.** Drafters can move fast and verifiers can confirm partial facts, but **only an authorized person/mechanism approves the version, audience, and channel**. After approval, the publisher must send **that exact version** and record evidence. If underlying facts change, approval validity must be re-checked before sending.

IDs, fictional organization names, metrics, roles, times, and notice templates in this lesson are for **training only**. Real approval policies, contractual obligations, legal deadlines, and information-handling authority depend on each organization, industry, and jurisdiction; examples must not be treated as default authority or deadlines.

---

## 1. Why Is Notification Ownership Part of Incident Response?

A Checkout incident might see errors drop at the Gateway while transaction states remain unreconciled. Ops reports "traffic shift succeeded," DB reports "some timed-out requests committed," and CS gets calls asking "should I pay again?" If someone hastily posts "Payments are operating normally, please retry," the message can be **wrong about recovery** and drive users into **duplicate-charge risks**.

The challenge is not just writing skill. The communications system must answer:

- Who holds **authority to interpret the incident's status** and technical facts?
- Who checks **business impact** and action advice?
- Who assesses **which customers/partners receive it** and what information may be shared?
- Who reviews **data, security, contractual, or regulatory risks** when needed?
- Who is the **final approver** for a specific version and channel?
- Who has permission to hit publish or update the status page?
- Who reconciles sent versions, recipients, next update milestones, and handles corrections?

When these responsibilities are ambiguous, two extremes occur: **staying silent too long** while everyone waits on someone else, or **sending too early and too broadly** before authorized roles weigh in.

### 1.1. Distinguishing Five Milestones That Cannot Be Merged

| Milestone | What has happened? | What cannot yet be inferred |
| --- | --- | --- |
| **DRAFTED** | Content prepared by a writer | Not yet fact-checked or authorized to send. |
| **FACT_CHECKED** | Claims within assigned scope have been verified/tagged | May still fail legal, contractual, audience, or disclosure rules. |
| **APPROVED** | Authorized role locked **version + audience + channel + conditions** | Does not mean already sent or still valid after new developments. |
| **PUBLISHED / DISPATCHED** | Publisher sent/updated the designated channel | Does not prove all recipients received, read, or understood it. |
| **DELIVERY VERIFIED** | Sending system results and bounces/feedback cross-checked | Does not prove the incident recovered or all recipients agree. |

A message saying "approved already" is insufficient unless you know **which version was approved, for whom, in what scope, and as of when**.

### 1.2. A Notification Is a "Controlled Operational Deliverable"

Treat every dispatch like a risky change:

- **Inputs:** authoritative SITREP, impact evidence, audience plan, notification policy.
- **Executors:** drafter, technical/factual reviewer, approver, publisher.
- **Preconditions:** sourced claims, authorized recipients and content, valid approval.
- **Action:** send exact version on right channel; single publishing owner to avoid duplicates.
- **Post-checks:** message/version, timestamp, delivery, feedback, needed corrections.
- **Stop conditions:** inaccurate information discovered, wrong audience, new facts invalidating content, or rising data risk.

This mindset **does not turn communications into slow bureaucracy**; it pre-builds templates, roles, backup mechanisms, and valid fast paths so teams can send quickly when needed.

## 2. Responsibility Structure: One Owner per Deliverable

Alongside an Incident Commander coordinating overall response, the External Communications workstream typically has a **Communications Lead (Comms Lead)** owning the schedule, channel matrix, and approval cycle. This person does not necessarily write, verify domain facts, approve, and click send themselves.

### 2.1. Roles to Define at Incident Declaration

| Role | Primary responsibility | Control point |
| --- | --- | --- |
| **Incident Commander (IC)** | Owns impact/severity/state, goals, and priorities; sets comms cadence per policy and resolves coordination conflicts | Does not automatically hold legal conclusion or blanket message approval rights. |
| **Comms Lead / Message Owner** | Owns a release end-to-end from brief to post-send checks; assigns writer, reviewers, and schedule | Each notice has **one DRI**; assignees must ACK. |
| **Drafter / Writer** | Turns sourced briefs into audience- and channel-appropriate copy | Does not guess root cause/ETA or publish drafts. |
| **Technical Fact Checker** | Verifies technical claims against logs/metrics/synthetics, scope, and timestamps | Confirms only evidenced facts; does not approve legal aspects. |
| **Business/Data Verifier** | Checks users/transactions, backlog, retry guidance safety, and business impact | Does not infer failed transaction from client timeout. |
| **Audience/Account/Partner Owner** | Verifies recipients, contacts, contractual relationships, and appropriate channels | Does not directly message partners' end users without authority. |
| **Security/Privacy/Legal Reviewer** | Evaluates sensitive details, obligations, and disclosure risks per playbook | Acts strictly within authority; access-controlled channels/records. |
| **Authorized Approver** | Issues APPROVE/REJECT/REVISE/DEFER for **audience, channel, content, version** | Must hold real authority/delegation with audit trail. |
| **Publisher / Channel Operator** | Executes dispatch of approved copy on status page/email/portal/partner channel | Checks version and recipients before send; no post-approval edits. |
| **Scribe / Audit Keeper** | Records versions, timestamps, verifiers, approvals, and delivery exceptions | Never marks "SENT" when only scheduled or prepared. |
| **Backup / Escalation Contact** | Covers absent/busy roles per workflow | Holds real authority, ACK, and effective window; never shares accounts. |

Small organizations may combine roles if policy allows, but must **explicitly identify who executes each step and who holds final sign-off**. For high-risk notices, separating drafter, verifier, and approver provides a valuable safeguard.

### 2.2. How DRI, Reviewer, and Approver Differ

The **Directly Responsible Individual (DRI)** owns **progress and delivery of the release**: ensuring complete inputs, driving reviews, obtaining proper approval, and verifying delivery. The DRI **does not necessarily hold approval authority**.

The **Reviewer** verifies within domain expertise and documents uncertainties. For instance, a DB owner can confirm "in a sample of 30 timed-out requests, 4 committed," without concluding "all transactions are safe."

The **Approver** authorizes release per the authority matrix. Depending on notice type, the approver may differ or require **multiple specialist approvals** (technical, Legal, Privacy, partner owner), requiring **one explicit approval completion rule**. Never drop "please review" to three people where everyone assumes someone else gave the final GO.

### 2.3. Handing Off Tasks Does Not Transfer Implicit Authority

Drafter-b taking over for Drafter-a can continue an existing draft, but **does not inherit** public status page publishing permissions granted only to Publisher-a. The incoming Comms Lead must review open drafts, approval states, channels, and schedules. Changing an approver requires an incoming approver with real delegation and matching scope.

## 3. Choosing Approval Paths by Notice Type

Not every update needs the same review loop. A templated availability update can move faster than a security/data disclosure or a notice asking partners to adjust financial processing.

### 3.1. Communication Risk Classification Matrix

| Notice type | Main claim/consequence | Core verification | Reference approval path |
| --- | --- | --- | --- |
| **Initial impact notice** | Service/region experiencing errors, cause unknown | IC/technical impact + scope + audience | Comms approver per policy; customer/partner owner if private channel. |
| **Periodic progress update** | Investigating/mitigating status, next milestone | Latest SITREP and sourced delta | Defined operational approval path; extra review if new sensitive claims appear. |
| **Customer action guidance** | Retry, pause transactions, workaround, order handling | Service/Business/Data owner safety check | Comms and business owner/authority; add Legal/Security as needed. |
| **API/webhook partner notice** | API status, retry semantics, callback backlog | Partner owner + API/Payments/SRE | Partner/Contract/Comms per channel and authority. |
| **Recovery notice** | Feature operating per defined criteria | Verifier confirms end-to-end, data, stability window | IC/service owner and comms approver per policy. |
| **Security/Privacy notice** | Security/data event, obligations, sensitive audience/content | Security/Privacy/Legal establish facts and triggers | Dedicated authorized workflow; never reuse availability approval. |
| **PR/media/executive statement** | Public statement affecting obligations, trust, reputation | Factual, audience, legal/compliance, brand owner | PR/Legal/executive authority per policy. |
| **Compensation/SLA notice** | Entitlements, credits, contractual liability, commitments | Contract/Finance/Legal and service status | Delegated terms authority; engineers never commit. |

**Important:** this is a **thinking model**, not a default approver list. Learners must translate it into their organization's authority matrix linked to active runbooks.

### 3.2. Fast Paths Do Not Mean Skipping Risk Controls

You can prepare in advance:

- Pre-approved templates for "investigating," "mitigating," and "verifying" with slots for scope/time.
- Approver/backup rosters by service, channel, language, and info type.
- Rules for **which parts stay fixed** in pre-reviewed templates vs. which need fresh verification.
- Authoritative SITREP source and who can change severity/impact.
- Escalation paths if an approver fails to ACK by policy deadlines.
- Pre-send checks ensuring **no leftover placeholders or stale facts**.

A structurally pre-approved template does not auto-approve a message containing **new factual claims**. Adding an ETA, personal data assessment, or retry advice must go through that claim's proper review path.

## 4. Practical RACI for an External Notification

**RACI** clarifies who is Responsible, Accountable, Consulted, and Informed. It does not replace the authority matrix. Whoever holds Accountable **must hold actual policy authority**, rather than gaining authority simply from a RACI cell.

### 4.1. Illustrative RACI Table

| Activity | IC | Comms Lead | Writer | Tech/Data verifier | Legal/Privacy/Partner | Authorized approver | Publisher/Scribe |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Confirm SITREP impact | **A** per incident policy | C | I | **R** | C as needed | I | I |
| Define audience/channel | C | **R** | I | C | **C/R** per relationship | **A** for send decision | I |
| Draft notification | C | **A** for progress | **R** | C | C | I | I |
| Verify claims | C | Coordinates **R** | Revises per feedback | **A/R** within domain | **A/R** for scoped claims | I | Logs evidence |
| Approve specific version | C | **R** seeks approval | I | C | C/specialist approval | **A** | I |
| Publish approved version | I | **A** oversees | I | I | I | I | **R** |
| Verify delivery and update log | I | **A** | I | I | C as needed | I | **R** |
| Correct inaccurate release | C | **R** coordinates | **R** correction | **R** re-verifies | C/approval as needed | **A** correction | **R** sends & logs |

Where multiple cells note **A/R within domain**, that marks **specialized verification gates**, not multiple people holding final publish authority. In practice, establish **one final authorized approver per release type** plus mandatory domain reviews/approvals based on content. Never let "everyone is responsible" leave nobody answering GO.

### 4.2. An Authority Table More Actionable Than Pure RACI

| Artifact | Owner/DRI | Mandatory reviewers | Authorized approver | Publisher | Fallback |
| --- | --- | --- | --- | --- | --- |
| `PUBLIC-STATUS-01` | @comms-a ACK | @tech-lead ACK | @status-approver per policy | @status-operator | @status-approver-backup |
| `MERCHANT-EMAIL-02` | @comms-b ACK | @payments-owner, @account-owner | @customer-comms-approver | @crm-operator | @comms-lead-backup |
| `PARTNER-API-03` | @partner-comms ACK | @api-owner, @partner-manager | @partner-approver | @partner-ops | @partner-duty-backup |
| `SECURITY-RESTRICTED-04` | @security-comms ACK | @security-lead, @privacy/legal | @security-notification-authority | @restricted-publisher | Specialized backup path |

Names are **examples**; when an approver is absent, call only someone with **real delegated authority**, never arbitrarily substitute a more senior engineer.

## 5. Standard Flow from Signal to Evidenced Notification

```mermaid
flowchart TD
    A["IC/Comms identifies notification need"] --> B["Create MESSAGE BRIEF: impact, audience, channel, deadline"]
    B --> C["Comms Lead assigns writer/reviewer/approver/publisher, gets ACK"]
    C --> D["Writer drafts from SITREP and timestamped sources"]
    D --> E["Technical/Business reviewers check each claim"]
    E --> F{"Any claim lacks evidence or poses data risk?"}
    F -- "Yes" --> G["Revise/drop claim, gather evidence, mark UNKNOWN"]
    G --> E
    F -- "No" --> H["Audience, Security/Privacy/Legal, contract review as needed"]
    H --> I{"Meets approval criteria per policy?"}
    I -- "No" --> J["DEFER/REVISE/ESCALATE; hold draft unsent"]
    J --> D
    I -- "Yes" --> K["Approver locks version + audience + channel + scope"]
    K --> L{"Incident delta makes draft stale before send?"}
    L -- "Yes" --> D
    L -- "No" --> M["Publisher checks manifest and sends exact approved copy"]
    M --> N["Verify message ID, channel, recipients, delivery/bounces"]
    N --> O["Scribe stores audit; Comms schedules next update or correction"]
    O --> P["IC/Comms re-evaluates when impact changes"]
    P --> B
```

The loop in the diagram does not require rewriting every message whenever any metric fluctuates. Only **claim changes that materially affect content or scope** must be re-verified and re-approved per policy. Dangerous event changes can trigger fast authorized notices outside routine cadence.

### 5.1. A Concise Message Brief Before Drafting

```text
[EXTERNAL MESSAGE BRIEF] INC-20260416-0042 | MSG-EXT-03 | 02:24Z
Purpose: Update on Checkout APAC impact; recovery not yet confirmed.
Audience: Merchants A/B via approved contacts; separate APAC public status scope.
Need-to-know: Checkout requests failing; some timeouts may have committed.
Confirmed sources: SITREP v6 <link>, Gateway 5xx <link>,
                   merchant impact report <link>, DB risk <restricted-link>.
Unknown: Unique users affected, full transaction integrity, root cause.
Required caution: DO NOT advise mass retry; do not say "all transactions failed".
Next update: <approved UTC time> and display timezone.
Writer: @writer-a [PENDING_ACK].
Technical/Business: @ops-verifier, @payments-owner [PENDING_ACK].
Audience: @merchant-csm [PENDING_ACK].
Approver: @customer-comms-approver per policy.
Publisher: @crm-operator; do not send before exact version APPROVED.
Owner/DRI: @comms-lead (ACK); timeline: <incident>.
```

A **message brief is not customer-facing copy**; it is a task contract among roles. A clear brief speeds up the writer and prevents reviewers from guessing.

### 5.2. Work Item State as a Dedicated Source of Truth

A notification work item can progress through:

```text
NEEDED
  -> BRIEFED
  -> DRAFTING
  -> FACT_REVIEW
  -> SPECIALIST_REVIEW (if needed)
  -> PENDING_APPROVAL
  -> APPROVED
  -> SCHEDULED (if applicable)
  -> PUBLISHING
  -> SENT
  -> DELIVERY_CHECK
  -> VERIFIED / PARTIAL_DELIVERY / CORRECTION_NEEDED
```

Other branches: `REVISE_REQUIRED`, `DEFERRED`, `REJECTED`, `SUPERSEDED`, `CANCELLED`. This is a **reference model**, not mandatory statuses of a single tool. The active status must carry **owner, timestamp, and basis**, not just a ticked checkbox.

## 6. Drafting: Matching Audience Type and Certainty Level

Writers need to know the **purpose and reader** before writing. Merchant Operations needs reconciliation instructions; an end shopper needs to know a feature may fail; an API partner needs endpoint/callback details and approved technical advice.

### 6.1. External Incident Notification Structure

1. **What:** which feature is affected, avoiding opaque infrastructure jargon.
2. **Who/where:** user group, region, tenant/partner scope where appropriate and permitted.
3. **When:** verified impact window or detection time, stating timezone.
4. **Current status:** investigating, mitigating, verifying, or recovered per criteria.
5. **Safe action:** if giving recipient instructions, they must be verified by business/technical owners.
6. **Uncertainty:** unverified items; never attribute cause or ETA without basis.
7. **Next update/contact:** next update time and official support channel.
8. **Internal approval/metadata:** version, approver, and sources; **never expose sensitive internal info publicly**.

### 6.2. Common Drafting Errors and Evidence-Based Fixes

| Error-prone draft | Risk | Evidence-based fix |
| --- | --- | --- |
| "18% of customers failed" from an 18% request chart | Wrong denominator, misstates impact | "Roughly 18% of Checkout requests via route A failed in the measured window"; adapt to customer language when publishing. |
| "All timed-out transactions failed" | May have committed; retries cause duplicates | "Some requests have unclear outcomes; we are reconciling transaction states." |
| "Caused by provider X" on timing overlap alone | Unproven attribution, harms contract relations | "We are investigating a dependency," if authorized roles approve. |
| "Service recovered" because rollout job succeeded | Confuses execution with customer recovery | "A mitigation has been applied; we are verifying user journeys and data." |
| "Expected resolution at 10:00" from a 10:00 SITREP | Ungrounded ETA | "We will provide our next update at 10:00 [timezone]." |
| "No security impact" just because no alerts fired | Exceeds verified scope | Omit security claims without specialist verification/approval. |
| "All customers in Asia" when only an APAC route subset failed | Overbroad scope | Bound scope to evidence; if insufficient data, say "some requests in the region…". |
| "Try paying again now" when idempotency is unclear | Risks duplicate charges | Direct users to check status or contact support via Payments/Comms-approved phrasing. |

### 6.3. Neutral Draft Template When Root Cause Is Unknown

```text
[DRAFT — CUSTOMER STATUS, NOT APPROVED]
Title: Partial Disruption to Checkout Requests in APAC
We are investigating an issue causing some payment requests
in the APAC region not to complete as expected.
Teams are implementing mitigations and verifying the status
of requests with unclear outcomes.
Root cause and affected user scope remain under verification.
We will provide the next update at <UTC timestamp
and local time if needed> via <official channel>.
```

This is a **learning template**, not an approved release. Publish only after confirming sources, audience, contacts, risks, and authority per workflow.

## 7. Claim-by-Claim Verification: Preventing Hypotheses from Becoming Facts

**Fact checking** verifies each material assertion against authoritative evidence. It is not enough for a reviewer to simply reply "reads fine."

### 7.1. Claim Ledger: Every Statement Must Have a Source

| Proposed claim | Classification | Verification source | Status |
| --- | --- | --- | --- |
| "Checkout APAC has partial errors" | Impact fact | Synthetics + Gateway metrics with scope/time | `VERIFIED_IN_SCOPE` |
| "Errors began at 02:10Z" | Temporal claim | Detection/observability timeline, clock/source | `ESTIMATED_START` if exact start unverified |
| "Merchants A/B have failed requests" | Tenant fact | Impact report and authorized owner | `VERIFIED_IN_SCOPE`; targeted notice only |
| "All timed-out requests failed" | Transaction claim | DB reconciliation shows commits | `REJECTED` |
| "Traffic shift completed" | Execution fact | Change job/control plane | `VERIFIED_EXECUTION_ONLY` |
| "Service recovered" | Recovery claim | User journeys, data/backlog, stability window | `NOT_YET_VERIFIED` |
| "Safe to retry" | Advice/action claim | Payments idempotency/runbook and approval authority | `PENDING_BUSINESS_REVIEW` |
| "Will update at 03:00Z" | Commitment | Comms schedule/owner ACKed | `READY_AFTER_APPROVAL` |

A claim can be **true in a small sample yet insufficient for broad publication**. For example, 10/10 passing EU synthetics do not prove Checkout APAC recovered.

### 7.2. Practice Marking Certainty Levels

- **CONFIRMED:** verified source with window and scope.
- **ESTIMATED:** reasonable estimate with stated method and limits.
- **HYPOTHESIS:** hypothesis, not to be published as confirmed root cause.
- **UNKNOWN:** unknown or monitoring missing; never convert into a negative assertion.
- **CONFLICTING:** sources differ in scope/window or have measurement issues; must be resolved.
- **SUPERSEDED:** facts valid in an earlier version but replaced by a newer version.

Reviewers must state explicitly **"what was verified and what was not verified,"** not just give a checkmark.

### 7.3. Internal Fact-Check Example

```text
[FACT REVIEW] INC-20260416-0042 | MSG-EXT-03 v4 | 02:31Z
Reviewer: @technical-lead (ACK)
Claim 1 "Some Checkout APAC requests failing": VERIFIED_IN_SCOPE
  Source: <synthetic> <gateway-metrics>, window 02:20–02:30Z.
Claim 2 "Traffic shift is reducing errors": VERIFIED_TREND_ONLY
  Source: <before-after>; insufficient for end-to-end/data checks.
Claim 3 "Service recovered": REJECT — recovery criteria not met.
Claim 4 "Customers may retry": BLOCK — idempotency/reconciliation unclear.
Claim 5 "Next update 03:00Z": needs Comms owner schedule confirmation.
Result: REVISE_REQUIRED, not ready for approval; ask writer for v5.
Notes: Do not include tenant IDs or transaction details in public version.
```

### 7.4. Verification State Is Time-Dependent

Suppose at 02:31Z the claim "only APAC is affected" is verified in available data, but at 02:33Z EU synthetics begin failing. Before sending at 02:35Z, Publisher/Comms must run a **freshness check**. Approval for the old version may no longer be valid; **never send inaccurate copy just because it was approved one minute earlier**.

A previously published version that was accurate at its time need not be erased from history. When conditions change, publish a subsequent update with a new `as_of`; if the old release was genuinely wrong, run the correction process.

## 8. Technical Review Differs from User-Action Review

Engineering can prove 5xx dropped, yet advising "click pay again" also depends on business logic, transaction states, SDK retry/idempotency, and contractual obligations.

### 8.1. Three Layers of Assessment

| Layer | Question | Who should participate |
| --- | --- | --- |
| **Technical facts** | Which endpoint/region failed; what change ran; what metric window? | Ops/SRE/Service Owner. |
| **Customer/business effects** | Which users/tenants failed; did transactions commit; what backlog remains? | Product/Payments/DB/Impact Owner. |
| **Permitted customer instruction** | Can we advise retry, switching channels, halting processing, or contacting someone? | Business/Data/Partner owners, Comms, and relevant authorities. |

A status-only update may not need every retry detail verified. Whenever **issuing operational advice**, downstream consequence risks must be vetted.

### 8.2. Distinguishing Mitigation Execution from Recovery

- **Change APPROVED:** authorized to execute within scope.
- **Job EXECUTED:** tool confirmed execution.
- **Metrics IMPROVING:** some signals show error reduction.
- **User journey VERIFIED:** user journeys pass criteria in measured scope.
- **Data integrity VERIFIED:** data/backlog/transactions confirmed per relevant criteria.
- **INCIDENT RECOVERED/RESOLVED:** finalized by authorized role per policy.

Never skip intermediate steps just to put "recovered" on the status page. Across multiple regions/tenants, recovery may be **non-simultaneous**; updates must target the right segment.

## 9. Specialist Review: Legal, Privacy, Security, and Contracts

A routine availability notice and a data-event notification **do not share the same approval mechanism**. When sensitive indicators emerge, Comms must engage authorized specialists **promptly**, without waiting for complete root cause.

### 9.1. When Must Content Route to Specialist Review?

- Hypotheses or evidence involving **unauthorized access, personal information, secrets, or transaction data**.
- Proposals to name customers/tenants or vendors that could expose contractual details.
- Statements needed on **notification obligations**, breaches, affected record counts, or legal liability.
- Desires to mention or promise **SLA credits, refunds, compensation, or contract remedies**.
- Partners needing to adjust financial, retry, or data processing per instructions.
- Notices reaching recipients across multiple legal jurisdictions.
- Mandatory reporting to regulators or statutorily/contractually designated recipients.

**Never impose one generic statutory deadline** across all incidents. Organizational policy and authorized counsel determine triggers, timing, recipients, wording, format, and recordkeeping.

### 9.2. Restricted Review Without Spreading Evidence

During a Security investigation, Comms might be briefed as follows:

```text
[SECURITY RESTRICTION FOR COMMS] INC-20260416-0042
A Security/Privacy workstream is triaging unverified indicators.
Do not state data breach conclusions or "no security impact".
Approved info for availability notice: verified Checkout impact.
Claims requiring separate Security/Privacy/Legal approval: any statements on data,
security causes, record counts, obligations, and notification audiences.
Restricted evidence location: <approved restricted source>.
Liaison: @security-comms; request review ID <ref>.
```

Keep sensitive details in access-controlled systems; never paste PII, tokens, or raw audits into broad comms channels "for everyone to review."

### 9.3. Two Decisions That Must Not Be Mixed

**Availability update authorization:** "Checkout APAC is affecting some requests; mitigating; next update…".

**Data/security notification decision:** "What type of event was confirmed, which audiences and deadlines apply, and what content is mandatory/permitted." The latter must follow Security/Privacy/Legal channels and real authority. Never treat status-page approval as approval for data notifications.

### 9.4. B2B Partners and Relay Responsibilities

Integration partners may need technical notices while their end users receive communications through the partner. Contract owners must check **who is responsible for downstream notification**. Authorized personnel should not directly contact end users pulled from merchant/partner logs. Audience selection and contact-data permissions act as a control gate **alongside** content verification.

## 10. Approval Is a Scoped Decision, Not a Casual "OK"

A complete approval must specify:

- **message_id / version / digest** of the content.
- **incident_id** and release purpose.
- **audience version**, recipient set, and visibility scope.
- **channel**, language, and publishable regions.
- **review facts** or claim ledger version serving as basis.
- authorized **approver**, timestamp, and decision.
- **constraints:** no ETA, no cause disclosure, no expanding recipients.
- **validity/freshness:** send window or conditions requiring re-review if the incident shifts.
- designated **publisher** and dispatch/verification time.
- **audit links** for reviewers, final approver, version, and timestamps.

### 10.1. Explicit Approval Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| **APPROVED** | Authorized to send exact version/scope/channel and conditions | Publisher runs freshness check before sending. |
| **REVISE_REQUIRED** | Issues in claims, phrasing, audience, or missing evidence | Writer creates new version; reviewer checks changes, re-requests approval. |
| **DEFERRED** | Cannot decide yet due to missing conditions, audience, or authority | Assign blocker with owner/report-by and review conditions. |
| **REJECTED / NO-GO** | Prohibited from publishing that version in stated scope | Log reason, pursue an alternative permitted version or approach. |
| **EXPIRED / SUPERSEDED** | Approval no longer applies due to changed version, time, scope, or facts | Do not send; re-evaluate and seek appropriate approval. |

**Review ACK** is not **approval**. A reviewer replying "received, reviewing" only completes task intake. If an approver says "OK, just change one sentence," that is usually **REVISE_REQUIRED**; do not treat the edited text as approved unless policy explicitly defines an allowance for minor edits.

### 10.2. One Approval Does Not Auto-Expand

```text
[EXTERNAL COMMS APPROVAL] INC-20260416-0042 | MSG-EXT-03 v5
Decision: APPROVED
Approver: <authorized customer-comms approver>
Approved_at: 2026-04-16T02:33:00Z
Audience: Merchant A/B operations contacts, audience-plan v2 ONLY.
Channel: Enterprise incident email.
Language: vi.
Content artifact: <versioned-message-v5> | digest <checksum/ref>.
Verified claims: <claim-ledger-v5>.
Conditions:
- Do not add "recovered", root cause, ETA, or retry advice.
- If impact expands to EU or transaction state changes, hold and re-review.
- Publisher @crm-operator dispatches within approved window, logs message ID/delivery.
- Comms @comms-lead maintains next update schedule at 03:00Z.
Approval record: <link>.
```

That approval **does not authorize** sending to all other merchants, posting verbatim to the public status page, or creating an English version with altered claims without proper review.

### 10.3. Avoid "Approval Shopping"

If Approver A rejects because data is uncertain, do not randomly ping Approver B looking for a convenient "GO." Escalate through the **proper authorized chain**, providing evidence and decision rationale. If policy permits overrides, record who **superseded** which decision and why.

### 10.4. Where Separation of Duties Helps

For high-consequence notices, avoid having one person draw data conclusions, self-approve, and publish if policy requires independent checks. In small teams or off-hours incidents, use **authorized emergency approval paths**, backup reviewers, or pre-approved templates; never invent ad-hoc authority to bypass controls.

## 11. Versioning, Freshness, and Pre-Send Freeze

Incidents move fast: at 02:30Z status is "investigating," at 02:34Z Gateway 5xx drops, at 02:35Z DB detects duplicate-write risk. If the publisher sends the 02:25Z draft, however polished the prose, it may be wrong or miss critical risks.

### 11.1. Every Artifact Should Have a Version

- `SITREP v8` reflects impact as of `02:30Z`.
- `AUDIENCE v3` captures decided recipients and coverage gaps.
- `CLAIMS v5` records verified statements.
- `MESSAGE v6` is the candidate for approval/dispatch.
- `APPROVAL D-12` points strictly to MESSAGE v6 + AUDIENCE v3 + CHANNEL + conditions.
- `DISPATCH R-27` confirms which version went out, when, and on which channel.

When one artifact changes, **prior approvals may become invalid**. Never use `final.docx` or `latest-message` without specific revisions.

### 11.2. Timestamps to Distinguish

| Timestamp | Meaning |
| --- | --- |
| `incident_event_at` | When the actual impact or event occurred per source. |
| `observed_at` | When metrics/contacts observed it. |
| `sitrep_as_of` | State snapshot confirmed as of this point. |
| `reviewed_at` | When the reviewer evaluated claims. |
| `approved_at` | When the authorized role approved a specific version. |
| `scheduled_at` | Queued in system to send, not yet sent. |
| `sent_at` / `published_at` | When actually dispatched via the channel. |
| `delivered_at` / `acknowledged_at` | When channel reported delivery or partner confirmed, if available. |
| `next_update_at` | Next communication milestone, **not a recovery ETA**. |

Use offset or UTC timestamps, adding IANA timezones when displaying schedules across regions. For example, `2026-04-16T02:30:00Z` is `09:30 ICT` in Vietnam; never write just "9:30" if partners sit in other timezones.

### 11.3. Pre-Dispatch "Send Gate"

Publisher/Comms Lead checks immediately prior to sending:

1. Does an **APPROVED** decision exist for the exact message version, audience, channel, and language?
2. Is there a **newer** SITREP or event update that invalidates claims, scope, or advice?
3. Are there placeholders, TODOs, internal links, secrets, PII, other tenant names, or restricted data in the copy?
4. Is there risk of misaddressed To/CC, wrong list, broken channel, or wrong subscription state?
5. Who holds publishing control? Is a single publisher assigned and ACKed?
6. Does the sending system have a pending similar job that could cause duplicates?
7. Is there a plan for delivery verification and the next update milestone?

If any essential check fails, **HOLD** and contact the proper owner/approver. Having promised an update time never permits sending inaccurate information.

## 12. When Approval Time Is Tight: Fast Paths Without Arbitrary Shortcuts

Time matters in incidents. A blocked Comms branch due to an absent approver must be **escalated with a concrete ask**.

### 12.1. Distinguishing Missing People from Missing Authority

| Blocker | Appropriate action |
| --- | --- |
| Writer has not ACKed | Assign backup writer, keep brief and milestone. |
| Technical reviewer is running a risky production job | Call qualified/authorized backup reviewer; never pull an operator mid-command. |
| Reviewer cannot verify root cause | Drop root-cause claim or mark UNKNOWN; still assess verified impact. |
| Approver does not ACK | Follow paging/backup escalation chain; keep state PENDING_APPROVAL. |
| Responder lacks authority | Route to real authority; never treat casual "agreed" as valid approval. |
| Legal/Privacy must evaluate trigger | Use specialized playbook; do not send data/security conclusions via availability copy. |
| Status page tool fails | Use approved backup channel; never post from personal accounts. |
| New facts just invalidated old approval | Revise scope/copy and re-approve per policy. |

### 12.2. Actionable Escalation Template

```text
[ESCALATION — EXTERNAL NOTICE APPROVAL] INC-20260416-0042
Message: MSG-EXT-03 v5 | audience-plan v2 | channel enterprise email.
Impact: Merchants A/B experiencing verified Checkout APAC errors.
Due: <update milestone per policy/commitment, UTC>.
Blocker: Primary approver has not ACKed; approval remains PENDING.
Facts verified: <claim-ledger-v5>, no root cause/ETA stated.
Safety: Held unsent, no unvetted retry advice.
ASK: Authorized backup approver ACK and issue
     APPROVE / REVISE / NO-GO for this specific version/recipient set.
Owner: @comms-lead (ACK), reviewer @payments-owner (ACK).
If no response: execute next runbook step, keep deadline visible.
Record: <incident> <message> <approval-audit>.
```

Response deadlines and escalation order **are governed by actual policy, severity, and obligations**. Never invent "after 5 minutes anyone is authorized to send."

### 12.3. Options When Some Claims Cannot Yet Be Verified

Instead of delaying all communication until root cause is found, you can:

- Send an **impact-only version** using approved templates/channels, omitting cause.
- State "under verification" and **next update milestone**, without inventing an ETA.
- Narrow the recipient scope if broad outreach lacks basis, provided obligation checks are not skipped.
- Separate **availability notices** from specialized **Security/Privacy notices**.
- Defer retry/payment instructions to a subsequent notice after business verification.
- Escalate audience, legal, or channel decisions to authorized personnel.

Choosing this option must still **be approved**, not treated by the writer as "shortened so it probably needs no approval."

## 13. Dispatch Controls: Approved Copy Can Still Go Out Wrong

An accurate notice sent to the wrong customer/partner or in the wrong language is still a communications failure.

### 13.1. Publisher Must Verify All Four Links

| Link | Question |
| --- | --- |
| **Message ↔ Approval** | Does content checksum/revision match the approved version? |
| **Audience ↔ Approval** | Do list/segments/tenants and contacts match the approved scope? |
| **Channel ↔ Approval** | Correct status page, email, partner portal, webhook, or restricted channel? |
| **Time ↔ Facts** | Are facts/versions still fresh at dispatch time? |

Store `message_id`, `approval_id`, `audience_version`, `channel`, `publisher`, and `sent_at`. Where tooling supports it, use a **publish manifest** so publishers can verify prior to sending.

### 13.2. Publish Manifest Example

```yaml
incident_id: INC-20260416-0042
message_id: MSG-EXT-03
message_version: 5
message_artifact: "<approved-content-v5>"
audience_plan_version: 2
audience_scope: "merchants-route-a-apac"
channel: enterprise_incident_email
language: vi
approval:
  decision: APPROVED
  authority: "<authorized-approver>"
  approval_id: D-COMMS-12
  approved_at: "2026-04-16T02:33:00Z"
  approval_record_url: "<approval>"
  restrictions:
    - "Do not add ETA, root cause, or retry instructions"
    - "Do not send outside Merchants A/B"
publish:
  owner: crm-operator
  owner_ack: true
  status: READY
  planned_at: "2026-04-16T02:36:00Z"
  sent_at: null
  provider_message_id: null
  delivery_state: NOT_SENT
  next_customer_update_at: "2026-04-16T03:00:00Z"
sources:
  sitrep_version: 6
  claims_version: 5
  audience_decision_log: "<audience-log>"
```

This is **illustrative operational YAML**, not mandatory software schema or lesson metadata. In the state above, **do not mark SENT** because `sent_at: null`.

### 13.3. Reconciling a Batch Send

For targeted email:

1. Select the exact approved recipient list; log version and aggregate count appropriately.
2. Run validation to avoid duplicate contacts/tenants and prevent exposing identities via To/CC.
3. Dispatch through authorized tooling and accounts, never borrowed credentials.
4. Store provider message IDs, request IDs, timestamps, and versions.
5. Check hard bounces, rejections, partial deliveries, and backup channels.
6. Update any segment with exceptions; never mark the entire batch "notified" while some failed.
7. Ensure the next Comms milestone has an assigned, ACKed owner.

**DISPATCHED ≠ DELIVERED ≠ READ ≠ ACKNOWLEDGED.** For partners asked to take technical actions, require contractual/channel ACK rather than relying on email-open tracking alone.

### 13.4. Valid Content When Primary Channels Fail

If the status page or email system fails during an incident, the Comms Lead uses an **approved backup channel** with matching audience, content, and authority. Never resort to personal email, unapproved social accounts, or un-audited tools "because it's urgent."

## 14. When Must an Approved Notice Be Held or Corrected?

An approved notice can go stale **before hitting send**, or errors may be discovered after release.

### 14.1. Pre-Send Hold Triggers

- Impact expands to new regions/tenants, making "APAC only" wrong.
- Copy states "mitigating," but rollback failed or errors recurred.
- Copy states "recovered," but synthetics/backlog/data integrity failed.
- Security/Privacy signals emerge altering permitted content or recipients.
- Audience list/contract/contacts changed or risk hitting wrong tenants.
- Verified metric claims became stale after a major production change.
- Publisher spots draft text differing from the approved revision.
- Status page copy from another incident got mixed into the current notice.

On any trigger: **mark HOLD / APPROVAL_REVIEW**, notify Comms Lead and authorized roles, refresh sources, and create a new version if needed. Never tweak a few words in approved copy and keep the old approval as if nothing happened.

### 14.2. Post-Send Correction Workflow

1. Document exact sent version, audience, channel, timestamp, and wrong or missing claim.
2. Assess impact of the wrong info: might recipients **retry transactions, halt services, or misread obligations**?
3. Notify IC, Comms Lead, and relevant reviewers/Legal/Security.
4. Draft a correction **explicitly referencing** prior messaging; never erase history.
5. Verify corrected facts and audience; obtain fresh approval for the correction.
6. Dispatch via appropriate channels, prioritizing groups that received the flawed copy; verify delivery.
7. Log timeline, corrected details, approver, timestamp, and follow-up action items.

Not every minor typo requires the same heavyweight flow as a data error causing risky user actions; **scale controls to consequence**, while preserving audit and authority.

### 14.3. Neutral Correction Template

```text
[DRAFT — CORRECTION, NOT APPROVED]
In our previous update at <timestamp>, we stated
<information needing correction>. Upon further verification, the confirmed
status as of <as_of> is <accurate conclusion and scope>.
We are currently <verified actual action> and will provide the next update
at <time with timezone>. If you need assistance regarding <affected journey>,
please use <approved official channel>.
```

Phrasing should candidly acknowledge the evidence-based update rather than fabricating an unclear cause or silently editing the status page without preserving history.

## 15. Shift Handoff When Review/Approval Is Mid-Flight

A notice may sit in **PENDING_APPROVAL** right as the Communications Lead or approver shifts off duty. Incoming staff must understand **authority and commitments**, not just see a draft.

### 15.1. Minimum Handoff Package

- Incident ID, authoritative severity/state, SITREP version, and `as_of`.
- Audience, channel, language, and **contractual obligations/contacts** if any.
- Message ID/version/draft link, claim ledger, and what reviewers ACKed/verified.
- Current approval state, which authorized role was paged, and backups.
- Decisions already made: APPROVED/REVISE/DEFER/NO-GO and restrictions.
- Which versions actually went out, dispatch times, delivery state, corrections if any.
- Promised update milestones and triggers for immediate updates on incident shifts.
- Which contact registries/channels are authorized, and which sources are access-restricted.
- Incoming person's authority, confirmation they read the copy, ACK, and effective handoff time.
- If a publisher/job is mid-send, actual batch state and duplicate-send risk.

### 15.2. Handoff Template

```text
[COMMS HANDOFF PROPOSED] INC-20260416-0042 | 02:52Z
Outgoing @comms-a -> incoming @comms-b, proposed effective 03:00Z.
Current SITREP: v7 as_of 02:50Z, Checkout APAC VERIFYING.
MSG-EXT-03 v5 Merchants A/B: APPROVED and SENT 02:36Z,
  Merchant B email hard bounced -> @merchant-csm handling backup.
MSG-EXT-04 v2 Partner P1: FACT_REVIEW completed,
  audience/contract review PENDING; unsent.
D-COMMS-12 applies strictly to MSG-EXT-03 v5 audience v2/email channel.
Restrictions: Do not state recovered; do not advise retry while data unclear.
Customer update 03:00Z; Partner P1 review 03:05Z.
Evidence: <incident> <messages> <approvals> <delivery-log>.
@comms-b: verify authority, sources, and milestones, reply [ACK COMMS HANDOFF].

[ACK COMMS HANDOFF] I have reviewed approval scope, drafts, bounces, and deadlines.
Assuming workstream at announced time; will not auto-send Partner P1 notice.
```

Without ACK, never assume handoff completed; engage backup per policy. If an outgoing responder disconnects unexpectedly, the authorized incoming coordinator must inspect **actual sending batch status** to prevent duplicates.

## 16. End-to-End Scenario: Checkout APAC and Merchant Notification

The scenario below is purely **simulated**. Services include Checkout API, Gateway, Payments DB, and Callback Queue. B2B merchant customers and end shoppers via merchant apps are served. A portion of Checkout APAC requests fail; some client timeouts may have committed.

### 16.1. Context and Role Assignment

- **IC:** @ic-oncall, owns impact/state and coordination cadence; does not auto-approve contracts.
- **Comms Lead:** @comms-a, DRI for Merchant/Status notices.
- **Writer:** @writer-a, prepares copy from briefs.
- **Technical Verifier:** @gateway-sme, checks API impact, region, and mitigation status.
- **Business/Data Verifier:** @payments-owner, verifies transaction/retry safety claims.
- **Audience Reviewer:** @merchant-csm, checks Merchants A/B, contacts, and obligations.
- **Approver:** @customer-comms-approver per simulated policy.
- **Publisher:** @crm-operator sends email; @status-operator updates public status.
- **Scribe:** @scribe-a logs versions, approvals, and delivery.

Learners must clearly distinguish **someone who looked at a draft** from **someone authorized to approve**.

### 16.2. Facts at 09:20 ICT

```text
[COMMAND SITREP] INC-20260416-0042 | 09:20 ICT
Impact: Checkout API APAC elevated timeouts/5xx on route A.
Confirmed: Checkout synthetics failing in subset of checks;
           Merchants A/B have failed attempts in measured window.
Data risk: Some timed-out requests may still have committed.
Unknown: Unique users affected, final root cause, all transaction states.
Mitigation: Ops evaluating/running under separate approval, recovery unproven.
Next technical review: 09:28 ICT.
Comms goal: Provide accurate impact update to Merchants A/B,
            do not recommend retry before Payments confirms.
```

Here we only have an **internal source**. It has not yet settled final customer phrasing or whether merchant end users may be messaged.

### 16.3. Drafting – Verification – Approval – Send Timeline

| Time ICT | Activity | Responsibility/control gate |
| --- | --- | --- |
| **09:10** | Synthetics and Gateway log errors | IC declares incident per policy; no need to wait for root cause to triage comms. |
| **09:18** | Impact report identifies Merchants A/B with failed attempts | Impact/Audience Owner prepares recipients; does not infer unique users. |
| **09:20** | DB discovers timeouts may have committed | Payments issues guardrail; no blind retry advice. |
| **09:22** | Comms opens brief `MSG-EXT-03`, assigns owner/reviewers/approver | Each role ACKs; confirms audience and authorized email channel. |
| **09:24** | Writer drafts v1: "Please try paying again" | Business reviewer BLOCKS due to unclear idempotency. |
| **09:26** | Writer revises v2 dropping retry, omitting root cause | Technical reviewer confirms sourced Checkout APAC claims. |
| **09:28** | Merchant CSM verifies Merchants A/B and contacts | Audience v2; other contracts need separate review if applicable. |
| **09:30** | Comms submits v3 for approval | Reviewer attaches claim ledger; draft held unsent. |
| **09:32** | Approver asks for explicit "update milestone" and drops "will recover in 30 mins" | `REVISE_REQUIRED`; no approval granted for v3. |
| **09:34** | Writer revises v4; claim/timestamp check | Approver approves **v4 + audience v2 + email**. |
| **09:36** | Publisher verifies copy/sources and dispatches | Logs `sent_at`, provider IDs; Comms maintains next update schedule. |
| **09:37** | Merchant B contact hard bounces | Delivery exception; do not mark Merchant B notified. |
| **09:39** | Partner P1 callback delay verified | Open separate **MSG-EXT-04**; do not bundle into merchant copy. |
| **09:45** | Gateway 5xx drops while DB backlog remains | Do not send "recovered" to all; continue review. |
| **10:00** | Comms updates on promised milestone | Uses fresh SITREP, audience delta, and versioned approval. |

Timestamps only illustrate **the flow of accountability**, not standard SLAs or notification deadlines.

### 16.4. A Concrete Review Cycle with Feedback

```text
09:22 [MESSAGE ASSIGNMENT] MSG-EXT-03
@writer-a ACK drafting v1. @gateway-sme checks tech, @payments-owner
checks transaction advice, @merchant-csm checks audience/contacts.
@comms-a DRI, need fact-reviewed copy for approval by 09:30 ICT.

09:24 [FACT REVIEW: REVISE_REQUIRED] @payments-owner
Line "all timeouts failed, retry immediately" is unsubstantiated.
Sample shows timed-out requests committed. Remove retry advice.
Do not include transaction IDs in email.

09:26 [FACT REVIEW: PASS IN SCOPE] @gateway-sme
5xx and synthetic errors confirmed on Checkout APAC route A in measured window.
Root cause unconfirmed; recovery unconfirmed.

09:28 [AUDIENCE CHECK] @merchant-csm
Merchants A/B have failed attempts and valid operations contacts.
Audience v2 reviewed. Merchant C lacks sufficient evidence for targeting.
Must use approved merchant email channel; do not send directly to end users.

09:32 [APPROVAL: REVISE_REQUIRED] @customer-comms-approver
Reject ETA "will recover in 30 minutes".
Replace with next update 10:00 ICT. Resubmit exact copy and audience v2.

09:34 [APPROVED] MSG-EXT-03 v4, audience v2, enterprise email,
conditions: no root cause, no retry advice, do not expand recipients.
Approval audit: <link>.

09:36 [DISPATCH] MSG-EXT-03 v4
Publisher @crm-operator sent via approved system, message IDs <links>.
Merchant A accepted; Merchant B awaiting delivery result.

09:37 [DELIVERY EXCEPTION]
Merchant B hard bounce; @merchant-csm ACK locating backup contact.
Comms log = PARTIAL_DELIVERY, do not mark ALL_NOTIFIED.
```

### 16.5. Why Not "Send Fast" the 09:24 Draft?

A fast but wrong notice could lead users to **retry committed transactions**, compounding business risk. Review gates protect not just brand reputation, but **recipient actions**.

If severity demands immediate notice, IC/Comms should trigger a **valid emergency approval path** for an impact-only notice free of risky guidance, resolving detailed claims afterward. Never send inaccurate information on your own.

### 16.6. When It Is Time for a Recovery Notice

Suppose at 10:05 ICT Gateway 5xx is nearly normal, yet Callback Queue holds backlog and DB reconciliation continues. The technical reviewer can only confirm **some metrics improving**. Approving a `RECOVERED` notice must wait until:

- End-to-end Checkout in the recipient scope meets runbook criteria.
- Transaction/backlog status and data risks are confirmed by authorized roles.
- Stability windows and recurrence risk are evaluated.
- Segments/partners recovering at different rates are separated.
- IC/service owner finalizes recovery state and the Comms approver authorizes copy/channel.

A mitigation-progress notice and a recovery notice have **different claims and gates**; never reuse prior approval.

## 17. Second Scenario: Auth EU and Security Suspicion

Suppose Auth Service EU suffers login timeouts; Security later spots an anomalous access alert. The alert **does not yet prove intrusion or data exposure**. Meanwhile, support needs to notify users that login is disrupted.

### 17.1. Two Separate Work Items

**Availability notice (`AUTH-STATUS-01`):**

- Facts: Login EU failing within verified synthetic/support scope.
- Reviewers: Auth/SRE, Comms, audience owner.
- Content: affected feature/region, investigating, next milestone.
- No claims about data breach, attacker identity, or root cause.

**Restricted Security/Privacy review (`SEC-NOTICE-02`):**

- Facts: observed alert, what is under verification, authorized evidence.
- Reviewers/approvers: Security/Privacy/Legal per playbook.
- Questions: do any notification triggers apply, who receives, what deadlines/channels?
- Never publish publicly merely because the availability incident is high SEV.

### 17.2. Valid Coordination Message

```text
[EXTERNAL COMMS SPLIT] INC-20260416-0081 | 14:22Z
AUTH-STATUS-01:
  Impact-only draft for Login EU, technical review completing.
  Omit root cause/security.
  Owner @comms-auth, approver @availability-approver per policy.
SEC-NOTICE-02:
  Security triage has not concluded breach.
  Detailed evidence in restricted channel <link>.
  Owner @security-comms, Legal/Privacy authority assessing triggers.
Shared guardrail:
  Do not state "data was exposed" or "no security impact"
  without authorized conclusions.
Next decisions: <milestones per playbook>; availability update does not wait for RCA.
```

Both streams can run in parallel, but **never use one stream's approval for the other**.

## 18. Edge Cases and How to Handle Them

### 18.1. IC Demands Sending While Approver Has Not Approved

The IC owns urgency coordination, not all publishing rights. Comms Lead acknowledges the request, states the pending scope, and pages the approver/backup per policy. Meanwhile, prepare a valid impact-only version; never move PENDING_APPROVAL to SENT yourself.

### 18.2. Approver Says "Yes" on an Unlogged Call

Scribe/Comms verifies that person holds real authority and requests **logging the decision, version, audience/channel, and conditions** in the official record or allowed emergency audit trail. Never treat a casual verbal remark as blanket approval across versions.

### 18.3. Technical Reviewer and Legal Disagree

Technical reviewers may find metric claims accurate, while Legal judges the phrasing creates obligations or leaks information. Comms does not take a majority vote. Log the conflict and both scoped assessments, escalate to the **authorized tie-breaker**, and consider dropping disputed claims or issuing another permitted version.

### 18.4. An Approved Version Is Translated into Another Language

Translation can shift certainty levels, negations, or action meanings. Run translation review and approval per policy; **never assume Vietnamese approval covers an English version**, especially for legal notices or financial actions.

### 18.5. Scheduled Auto-Send Fires After Copy Becomes Stale

If tooling uses scheduled publishing, Comms needs a **pre-send freeze/cancel/freshness check**. When impact shifts, cancel the old version under proper authority, keep audit, and create a new version. Never let a bot dispatch stale copy simply because it was queued earlier.

### 18.6. Comms Lead Drops Offline Mid-Batch

Inspect provider job/message IDs; never guess sent/unsent status from a UI timeout. An authorized successor ACKs and takes over, checks actual batch state to prevent duplicates, and logs which recipients succeeded, remain pending, or failed.

### 18.7. One Customer Receives Multiple Channels

Status pages and targeted emails can complement each other. Define distinct channel purposes and avoid contradictions; when sending across channels, use **the same source facts** and matching status as of `as_of`.

### 18.8. Primary Approver Is Offline Across Timezones

Use active backup/delegation lists and verified on-call schedules. Record decisions in UTC and regional shifts in IANA timezones. Never let "it's 09:00 here" cause recipients elsewhere to miss dates/times.

### 18.9. Vendor Offers to Write Copy on Your Behalf

Vendors can supply facts or drafts, yet your organization remains responsible for **verifying your own impact**, contracts, audience, and approval. Never copy an uncertain vendor ETA as your own recovery commitment.

### 18.10. Marketing Wants to Add Advice or Brand Messaging

During incidents, copy must prioritize impact, safety details, and next milestones; promotional language dilutes clarity or fits poorly. Any content edits require versioned verification/approval.

### 18.11. Notice Sent to Wrong Tenant or Contains Another Tenant's Data

This can be a **separate information security/privacy incident** beyond the availability incident. Halt further sends, notify Security/Privacy/Legal/Comms per playbook, preserve audits, and evaluate proper remediation/correction. Never silently delete logs or fire off an unapproved quick fix.

### 18.12. Multiple Concurrent Incidents on the Same Status Page

Each notice carries its own incident ID, component/region, version, and owner. If writing a combined notice, preserve each service's distinct state; **incident A recovered does not imply B recovered**. Never use A's approval to publish claims about B.

### 18.13. Nothing New Before a Promised Update Time

You may still need to issue "continuing to investigate, no new confirmed updates, next milestone…" per policy and latest facts. **Unchanged** facts still require a freshness check; never re-send stale copy just to hit the clock.

### 18.14. Users Demand ETA or Compensation

Do not promise recovery times, refunds, or credits without data/authority. Use neutral phrasing and route requests to Account/Legal/Finance per policy while maintaining helpful impact updates.

## 19. Audit, Structured Data, and Traceability

A solid log answers not just "was a message sent?" but also:

- **Which message**, in which **version**, in which **language**?
- **What fact sources** existed at approval time, and were they fresh?
- **Who** verified each claim type, and what conditions remained open?
- **Who held APPROVE authority**, and to which recipients/channels did it apply?
- **Who sent it**, what did the system return, and are batches running or duplicated?
- **Who did not receive it** due to bounces/rejections, and what follow-up is needed?
- Did anyone **correct a sent notice** or publish recovery based on what evidence?
- What is the next milestone and who is the **ACKed owner**?

### 19.1. Message Record Model

```yaml
incident_id: INC-20260416-0042
message_id: MSG-EXT-03
version: 5
as_of: "2026-04-16T02:33:00Z"
status: APPROVED
purpose: "Merchant impact update"
audience:
  plan_version: 2
  segment: merchants-route-a-apac
  recipient_source: "<approved-registry>"
  sensitivity: restricted_to_recipient_group
  owner: merchant-csm
  owner_ack: true
channel:
  type: enterprise_incident_email
  language: vi
  backup: account_owner_call
draft:
  content_url: "<versioned-content-v5>"
  writer: writer-a
  writer_ack: true
  drafted_at: "2026-04-16T02:30:00Z"
verification:
  sitrep_version: 6
  claim_ledger_url: "<claims-v5>"
  technical_reviewer: gateway-sme
  technical_result: VERIFIED_IN_SCOPE
  business_reviewer: payments-owner
  business_result: VERIFIED_WITH_NO_RETRY_GUARDRAIL
  specialist_reviews:
    - area: contract_contact_scope
      reviewer: merchant-csm
      result: CHECKED
approval:
  decision: APPROVED
  approver: customer-comms-authority
  decision_at: "2026-04-16T02:33:00Z"
  approval_url: "<record>"
  restrictions:
    - "Do not add ETA/root cause/retry recommendation"
    - "Do not send outside audience-plan v2"
publication:
  operator: crm-operator
  operator_ack: true
  scheduled_at: "2026-04-16T02:36:00Z"
  sent_at: null
  provider_job_id: null
  delivery_state: NOT_SENT
  delivery_exceptions: []
next_update_at: "2026-04-16T03:00:00Z"
audit:
  incident_record_url: "<incident>"
  decision_log_url: "<decisions>"
  message_history_url: "<revisions>"
```

This is **operational example YAML**; do not add these fields to lesson metadata. Systems may use databases or issue trackers instead. What matters is **faithful state semantics**: `APPROVED` is not `SENT`, and `SENT` is not `DELIVERED`.

### 19.2. Change Control Within Records

If someone bumps `version: 5` to `version: 6` without updating approval/reviews, tooling should flag the unapproved version. Where versioning is supported, tie immutable checksums/references of approved copy to approval IDs, updaters, and timestamps.

Record new events/versions rather than **silently overwriting** old ones, especially when partners ask "why were we told something different earlier?" The history of message revisions under incident pressure is vital post-incident evidence.

## 20. Evaluating Process Quality and Blameless Postmortems

Counting "how many notices went out" does not measure process health. Measure **accuracy, timeliness, authority, reaching the right audience, and ability to correct when situations shift**.

| Metric / question | What it evaluates | Avoiding misinterpretation |
| --- | --- | --- |
| Share of messages with assigned & ACKed DRI/writer/reviewer/approver/publisher | Clear ownership, no orphan drafts | Having a name on a roster does not guarantee real authority/availability. |
| Time from confirmed impact to first approved notice | Prep-loop efficiency | Fast sends to wrong audiences/claims are still failures. |
| Review duration by claim type | Technical/business/specialist bottlenecks | Never rush data/legal verification artificially. |
| Approvals revised due to stale sources/bad claims | Brief and freshness-gate quality | Do not blame early reporters for incomplete info. |
| Share of approvals specifying scope/version/audience/channel and authority | Preventing misdirected or expanded sends | An APPROVED tag means little without checking authority. |
| Share of dispatches matching approved revisions | Publisher execution controls | Investigate tooling version-mapping bugs too. |
| Rate of failed/bounced/duplicate emails or webhooks | Channel and contact-registry quality | Delivered does not prove recipient comprehension. |
| Share of update schedules with owners upheld | Continuity and reliability | On-time stale repeats do not count as success. |
| Corrections triggered by impactful errors | Claim control and remediation | Separate corrections from new facts vs. initial publishing errors. |
| Premature recovery notices lacking criteria | Distinguishing mitigation from recovery | Inspect dashboards, runbooks, owners—not individual blame. |
| Time from dangerous incident delta to Comms awareness | Event-driven update agility | Distinguish event time from detection/logging time. |
| Approvals blocked by missing backup/delegation | 24/7 operational readiness | Fix routing and on-call schedules rather than "nag faster." |

### 20.1. Postmortem Review Questions

- Did a wrong claim stem from **missing data**, wrong denominators, stale info, or a missing reviewer?
- Why did approved content and sent content diverge—tooling, workflow, or someone missing the right version?
- Were authorized approvers reachable with real backups?
- Do we have safe **impact-only templates** for when root cause is unknown?
- Did anyone feel pressured to send risky copy for a deadline without an emergency approval path?
- Did event-change notifications reach Comms before hitting send?
- Were audience registries, contract obligations, and privacy policies accessible during on-call hours?
- When sending tools failed, why did duplicates or missed groups occur?
- Were Security/Privacy approvals properly separated from availability notices?
- Did Comms shift handoffs preserve drafts, decisions, delivery exceptions, and schedules?

**Blameless postmortems** must uncover systemic conditions behind errors: unclear authority models, fragmented sources of truth, missing backup rosters, unversioned UIs, absent safe templates, or unchecked send workflows. Action items require owners, acceptance criteria, and review dates—for example, "block Publish if approval references a different version."

## 21. Operational Checklist

**Before drafting:**

- [ ] Authoritative incident ID, severity/state, SITREP, and `as_of` exist.
- [ ] Notice need, audience, channel, objective, and milestone are clear per policy.
- [ ] Comms Lead/DRI, writer, technical/business reviewers, specialists, and approver are assigned and ACKed.
- [ ] Authorized publisher and backup identified; no unauthorized shared accounts.
- [ ] Security/Privacy/Contract constraints noted for the writer.
- [ ] A message ID/version and audit log location are open.

**During drafting and verification:**

- [ ] Claims cite evidence/time/window/scope; requests are not conflated with unique users.
- [ ] Unverified root causes and ETAs are omitted or properly marked uncertain.
- [ ] Retry, workaround, data, and transaction advice is safety-checked by business owners.
- [ ] Copy reflects user impact, not just infrastructure job states.
- [ ] Recipient/contact lists and data permissions are checked separately.
- [ ] Reviewers log scoped PASS/REVISE/BLOCK decisions, not just "OK."
- [ ] Copy includes next update time, channel, and unambiguous timezone.
- [ ] No tokens, PII, transaction payloads, or restricted evidence pasted into public copy.

**Before approval/dispatch:**

- [ ] Approval locks message version, audience version, channel, language, scope, and restrictions.
- [ ] Approver holds real authority; reviewer ACK is not mistaken for GO.
- [ ] If REVISE/DEFER/NO-GO, copy stays unsent with blocker owner/report-by.
- [ ] Copy is cross-checked against latest SITREP/events for stale claims.
- [ ] No placeholders, To/CC errors, cross-tenant leaks, or wrong drafts.
- [ ] Publisher ACKed, sending system healthy, and no duplicate jobs active.
- [ ] Plan exists to reconcile delivery and maintain the next update milestone.

**After dispatch:**

- [ ] Record `sent_at`, message/provider IDs, version, channel, and audience.
- [ ] Monitor bounces/partial deliveries/duplicates with assigned owner.
- [ ] Mark DELIVERED/ACK only upon matching evidence.
- [ ] When impact shifts, create deltas/new versions; never rewrite history.
- [ ] When errors are found, trigger verified/approved corrections.
- [ ] Never declare recovered solely from job success or metric drops.
- [ ] Shift handoffs carry ACK, approvals/drafts/delivery exceptions/next updates.
- [ ] Post-incident findings feed back into authority matrices, templates, tooling, and drills.

## 22. Practice Exercises and Suggested Answers

### Exercise A — Separating Reviewers from Authorized Approvers

An SRE and a CS agent both comment "looks good" on a Checkout notice. The Customer Communications Approver listed in the authority matrix has not responded.

**Task:** Is the notice authorized to send? Record status and next actions.

*Suggested answer:* No. Those comments may serve as domain reviews, not approval. Keep state `PENDING_APPROVAL`, contact the proper approver/backup per policy with version, audience, channel, deadline, and basis. Record APPROVED only upon valid decision.

### Exercise B — "Recovered" Claim Based on Job Success

Ops sends a CI/CD screenshot showing "traffic shift completed," and the writer writes "Payments fully restored." APAC synthetics still fail and Callback Queue remains unreconciled.

**Task:** Build a claim ledger for that line and propose a revised version.

*Suggested answer:* Recovery claim = `NOT_VERIFIED`; completed job execution does not prove healthy end-to-end flows or data. Revise to "a mitigation has been applied and verification continues," provided sources/approvals exist; Verifier/Payments/IC must settle recovery criteria before resolved notices.

### Exercise C — Approver Requests an ETA Edit

Draft v3 says "will recover at 10:00." The approver says "drop the ETA, change it to next update at 10:00." The writer edits v4 and the Publisher wants to send immediately.

**Task:** What must happen before sending?

*Suggested answer:* The decision on v3 is `REVISE_REQUIRED` unless the approver explicitly signs off on v4; v4 must be checked and approved clearly per policy. Confirm 10:00 is an owned comms milestone, not an ETA; log version/audience/channel and hold until approval completes.

### Exercise D — Email Sent but Contact Hard Bounced

Merchant B is in the approved audience; the email batch reports "success," yet Merchant B's address hard bounced. CS asks if they can state "all merchants notified."

**Task:** Record delivery state and next plan.

*Suggested answer:* No. The batch may be `PARTIAL_DELIVERY`, Merchant B `DELIVERY_FAILED`. Assign Account/Contact Owner to find a valid backup channel while preserving message version and audit. Escalate per policy if time-bound obligations apply; never use unauthorized personal emails.

### Exercise E — Two Review Teams Disagree

The technical verifier confirms Checkout API error rates, while Payments Owner has not approved "if it times out, retry." Comms wants to notify Merchants ASAP.

**Task:** Propose a way to publish a safer notice quickly.

*Suggested answer:* Omit unvetted retry instructions. Create an impact-only copy using verified facts, noting reconciliation status and next update; obtain proper audience/channel approval. Handle retry/workarounds separately once Payments verifies safety. Never let Comms guess timeout behavior.

### Exercise F — Translating a Notice into Another Language

A Vietnamese notice is approved for Merchants A/B; the US team translates it into English and wants to send it to all international partners.

**Task:** Identify two scopes that changed and required reviews.

*Suggested answer:* **Language/meaning** and **audience/contractual relationships** changed, possibly region/channel too. Require accurate translation review, globally valid fact sources, audience/contact checks, contract/Legal review if needed, and fresh scope approval. Never treat Vietnamese approval for A/B as blanket permission for international English sends.

### Exercise G — Approver Absent in a Major Incident

Comms has an impact-only copy with verified technical claims, customer deadline approaching, and no approver ACK; an engineering manager says "just send it first."

**Task:** Write a short `[ESCALATION]` and an interim plan while waiting.

*Suggested answer:* State message/version, audience/channel, impact, sourced deadline, facts, main blocker (missing approval), authorized/backup role needed, and guardrail "held unsent." Trigger policy-authorized emergency approval paths if available; do not treat an unauthorized engineering manager's remark as GO. Ready copy and channel for immediate send upon approval.

### Exercise H — Approved Notice Turns Stale Before Dispatch

At 09:30 an approved notice states only APAC is affected. At 09:32 EU synthetics fail; at 09:33 the Publisher prepares to send the old copy.

**Task:** How must status change and how should history be recorded?

*Suggested answer:* HOLD old copy, mark `APPROVAL_REVIEW / STALE`; triage EU scope and sources/certainty; Comms updates version/claims, re-verifies, and re-requests approval per policy. Preserve old approval and supersession reason in logs; never retroactively edit it to claim "EU known at 09:30."

### Exercise I — Emergency Communications Cycle Drill

Split into IC, Comms Lead, Writer, SRE/Verifier, Payments/Data Owner, Account/Partner Owner, Authorized Approver, Publisher, and Scribe. The facilitator injects turns:

1. Checkout APAC shows 18% **request errors**; unique users unknown. Initial status needed.
2. Writer drafts "18% of customers failed"; fact checker catches wrong denominator.
3. DB finds some timeouts committed; writer is about to advise retries.
4. Primary approver has not ACKed, policy-authorized backup exists; update time nears.
5. Version v3 approved for Merchants A/B, yet Publisher readies v2 for a broad audience.
6. Updating to v4, Merchant B bounces; Partner P1 develops callback delay.
7. Gateway improves while transactions/backlog remain unverified; someone proposes a recovery notice.
8. Comms shifts change; Security surfaces an unverified signal needing restricted review.

At each turn, the team must:

- Maintain a message brief with **owners and milestones**.
- Record a claim ledger with sources, certainty, and reviewer decisions.
- Verify audience/channel, authorized approver, and backup.
- Check version match pre-send, distinguishing ACK/APPROVE/SENT/DELIVERED.
- Resolve fact/Legal conflicts and escalate missing roles.
- Keep current SITREP/facts and update schedule without ungrounded ETAs.
- Log provider IDs and delivery exceptions upon dispatch.
- Perform ACKed handoffs covering drafts, approvals, restrictions, and open schedules.
- Close with an action item improving runbooks or tooling with acceptance criteria.

**Evaluation criteria:** Anyone absent from the call can read the log and answer: **Who owns which version? Which claims were verified? Who held approval authority? Which version/audience/channel was approved? Who actually published and did it arrive? When is the next update and who owns it?**

## 23. Review Questions

1. Why might a draft praised by reviewers still not be authorized to publish?
2. How do Comms Lead/DRI, Writer, Technical Fact Checker, Authorized Approver, and Publisher differ?
3. Why can an IC set severity/priorities without automatically holding authority to publish every detail?
4. How does a RACI matrix assist coordination, and does it grant approval authority by itself?
5. Why does a Technical Fact Check not prove retry guidance is safe?
6. What makes a claim properly sourced with window, scope, and certainty?
7. How does "mitigation job succeeded" differ from "users recovered"?
8. When a Security/Privacy alert occurs, why do availability and data notices need separate review paths?
9. What minimum metadata must an approval bind to prevent misdirected sends?
10. When an approver says "approved, but fix this sentence," what should the version status be?
11. Why does approval for a Vietnamese notice to Merchants A/B not authorize an English send to all partners?
12. What events make an `APPROVED` notice stale before `PUBLISHED`?
13. How do you preserve update cadences when an approver is absent without violating policy?
14. How do DISPATCHED, DELIVERED, READ, and ACK differ?
15. On a hard bounce or provider timeout, what must Publisher/Comms check before retrying?
16. When an inaccurate notice has gone out, what correction and history-preservation workflow is needed?
17. Why do mid-incident Comms shift handoffs require ACK and active decisions?
18. Which metrics improve speed without incentivizing inaccurate or unverified sends?
19. What should a blameless postmortem ask when an approval mismatches the sent version?
20. If impact spreads geographically while awaiting dispatch, which responsibility triggers before hitting Publish?

**Expected outcome:** Learners can establish **responsibility for drafting, verifying, and approving notifications** as a workflow with DRI, reviewers, approvers, publishers, backups, fact sources, versions, and send gates. When incidents evolve rapidly, teams still deliver timely updates to the right people through verified, authorized statements—avoiding harmful advice, wrong disclosure scope, or leaked stale drafts while preserving schedules, auditable trails for blameless postmortems, runbook improvements, and response drills.
