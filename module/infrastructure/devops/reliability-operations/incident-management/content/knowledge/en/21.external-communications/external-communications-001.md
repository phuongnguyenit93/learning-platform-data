# Identifying User Groups and Partners That Need to Be Notified

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish between **actually affected users**, **potentially affected users**, **parties that need to take action**, and **parties obligated to be notified** during a service incident.
2. Segment recipients by **user journey, product, feature, region, tenant, version, integration channel, and contractual relationship**; avoid using a technical error rate to directly infer customer counts.
3. Combine signals from metrics, tracing, synthetic checks, business data, customer support, and partners to build an **impact map with evidence, timestamps, and certainty levels**.
4. Select groups to receive notifications **directly, via a status page, through enterprise/partner points of contact, or through specialized processes**, while identifying the lead, approver, channel, schedule, and deliverability.
5. Handle cases where the **affected group is not yet precisely known**, contact data is incomplete, the incident is spreading, multiple products/partners depend on each other, sensitive data is involved, or contractual/regulatory notification requirements apply.
6. Record an **audience decision log** explaining who was selected, who was not yet selected, based on what evidence, who holds decision authority, and when to re-evaluate.
7. Practice building an **audience – impact – obligation – action – channel – owner – update milestone matrix**, measuring coverage, and using results to improve external communications runbooks.

This lesson belongs to the **External Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** competency. This competency covers incident detection and severity classification, Incident Command organization, investigation, mitigation, and recovery verification; while also developing emergency communications, blameless postmortems, runbook improvements, and response drills. This lesson focuses on **identifying the right users and partners who need information**; drafting content, approval, and publication connect to audience selection decisions rather than replacing organizational disclosure procedures.

> **Principle:** Effective notification means **the right audience, the right certainty level, the right channel, and the right authority**. Do not stay silent toward an affected group just because root cause is unknown; nor default to "all customers" when impact is currently limited to one region or flow. Contractual, security, and legal obligations must always be checked against actual procedures.

System names, timestamps, metrics, IDs, and clauses in the scenarios below are **training simulations**, not real customer data or mandatory notification thresholds applicable to every organization.

---

## 1. Why Is Selecting Recipients an Incident Command Decision?

During an incident, engineering teams often have enough tooling to know an API is failing, but **not necessarily who needs to be notified**. For example, Checkout APAC experiences increased timeouts; the API is used by web applications, mobile apps, integration partners, and several large enterprise customers. A single endpoint failure can have multiple consequences:

- Direct buyers see payment failing to complete and do not know whether to retry.
- Merchants or enterprise tenants see orders stuck and need to update their operations teams.
- API partners have retry mechanisms and could create duplicate transactions if given wrong instructions.
- A payment partner is a **party involved in remediation**, not necessarily an affected customer.
- Account managers or support teams may be obligated to provide updates to a defined customer group.
- Legal/Privacy teams may need to assess a **specialized notification path** if personal data or contractual obligations arise.

A generic message like "The system is experiencing an incident" can be too vague for customers who need to make decisions, yet overly broad for unaffected groups. Identifying recipients is therefore a **coordination workstream with an owner and evidence**, not merely a final step of filling in To/CC after an announcement is written.

### 1.1. Three Opposing Mistakes

| Mistake | Consequence | Better Response |
| --- | --- | --- |
| **Notifying only after complete root cause is known** | Affected users are left in the dark, continue risky actions, or flood support | Verify sufficiently reliable impact, issue authorized updates on impact and next milestones; root cause can follow later. |
| **Mass-sending to all customers due to high SEV** | Causes noise, erodes trust, exposes unverified scope, increases support load | Segment by impact/relationship/obligation; use broad channels only when policy and impact warrant it. |
| **Sending only to users flagged as impacted by monitoring tools** | Misses indirect groups, API partners, customers lacking telemetry, or contractual obligations | Cross-check multiple sources, flag potential impact, and check the obligation matrix separately. |

Severity levels can trigger **communication workflows**, but do not automatically answer **who should be on the recipient list**. A limited-impact situation may still require partner notification under contract; a widespread severe situation may require a status page plus direct notifications for groups that must act.

### 1.2. Distinguishing "Affected" from "Needs to Be Notified"

These two sets overlap, but are not identical:

- **Directly affected:** their user journey is failing or transaction outcomes are uncertain.
- **Potentially affected:** transactions/tenants/regions fall within the suspect scope without sufficient data to conclude.
- **Action required:** recipients must pause retries, check status, use an approved workaround, or notify their own end users.
- **Right or obligation to be informed:** parties with communication clauses, SLAs, notification procedures, or coordination roles even if direct impact is unverified.
- **Internal need-to-know:** IC, CS, Security, Legal, Sales/Account; these are not automatically **external** recipients.
- **Out of scope:** no evidence of impact, though this must be distinguished from **lack of observability**.

An infrastructure provider may sit in the "needs coordination to remediate" group, whereas an API-integrated merchant sits in "needs to know to adjust business operations"; the two require different messages and channels.

## 2. Mapping External Recipient Groups

There is no single universal customer group list for every product. Start from **business flows and service relationship diagrams**, then attach valid recipients.

### 2.1. Reference Taxonomy

| Group | What might they experience? | Typical points of contact/channels considered |
| --- | --- | --- |
| **Direct end users** | Unable to log in or place orders, seeing timeouts or uncertain states | In-app banner, status page, authorized email/push, CS per procedure. |
| **Tenant/enterprise administrators** | Multiple users in the organization disrupted, needing operational coordination | Admin portal, registered incident contacts, Customer Success/Account owner. |
| **Merchants/sellers** | Orders/transfers not completing, needing to handle pending transactions | Approved B2B channel, merchant portal, contractual contact. |
| **API/SDK/webhook integration partners** | Receiving API errors, delayed callbacks; retries may cause side effects | Developer status, incident notification webhook, partner operations contact. |
| **Payment/shipping/identity partners** | Bidirectional dependencies needing coordinated verification and safe changes | Partner bridge/ticket, authorized operational channel. |
| **Resellers/distributors** | Need to relay information to end customers per responsibility boundaries | Partner manager contact, portal, approved forwarding templates. |
| **Customers with specific contractual obligations** | Need notifications or updates per agreed requirements | Contractual contact directory, CSM, channels specified in agreements. |
| **Regulatory/statutory notification parties** | May need to be informed under specific legal triggers | Legal/Privacy/Security and formal procedures; never mass-sent. |
| **Public or press** | May see service status or widespread impact | Approved status page/PR; do not assume every incident warrants a press release. |

This table lists **candidates** for evaluation. Do not arbitrarily email every group. Actual decisions must rely on impact, contracts, sensitivity, contactability, and publishing authority.

### 2.2. The Service User Is Not Always the Buyer or Notification Recipient

In B2B2C, a company may sell a payment platform to a merchant; the final shoppers are the merchant's **end users**. You must verify:

1. Who holds the **direct contractual relationship** with the operator?
2. Who holds the **right and responsibility to notify end users** under the agreement?
3. Is direct outreach from the company to end users **permitted, and does valid contact data exist**?
4. What **information does the merchant need to support their own customers**?
5. Is there a **safe general message** for the status page without exposing tenant identities?

A technical failure may affect end customers, yet having the platform provider **directly message** all end customers could violate data relationships, branding, or obligations. Coordinate properly with the merchant/partner and authorized personnel.

### 2.3. Vendors and Customers Are Different Roles

If an infrastructure provider causes a failure, Vendor Operations may need to open a ticket requesting remediation. That is **dependency coordination communication**; do not take customer messaging verbatim and send it to a vendor, or vice versa. Vendors need sharable technical evidence; users need impact, mitigations, and update milestones.

## 3. Start from Actual Impact, Not from an Email List

Recommended sequence:

1. Describe the **affected user journey** in user terms: login, search, order creation, checkout, receiving callbacks.
2. Bound the **technical scope**: service, endpoint, region, route, version, client type, dependency, and time window.
3. Map that journey/scope to **tenants, customer groups, partners, or products** using authorized sources.
4. Check **exceptions and indirect impacts**: retries, queues, failover regions, data sync, downstream processing.
5. Assign **certainty levels and omission risk** to each group.
6. Cross-check **notification obligations** and contact responsibilities, independent of error volume.
7. Finalize the **recipient matrix** with owner, approver, and re-evaluation time.

### 3.1. What Signals Help Infer the Affected Set?

| Source | What it can identify | Limitations/warnings |
| --- | --- | --- |
| **Endpoint SLI/APM** | Failed requests, latency, route, version, region | Requests are not unique users; sampling can skew severity. |
| **User journey synthetics** | Test journeys failing to complete at measurement points | Does not prove every user in the region is failing or healthy. |
| **Distributed traces/logs** | Dependency flows and failure points for a sample | Traces are sampled; may contain identifiers or sensitive data requiring access control. |
| **Business events / audit** | Orders, transactions, webhooks received/committed/failed | Events can lag or duplicate; requires reconciliation and state definitions. |
| **Support tickets/CS** | Symptoms users see, groups lacking telemetry | Biased toward ticket submitters; do not treat ticket count as total denominator. |
| **Tenant/account registry** | Service, region, plan, and contract owner mappings | Registry can be stale; contact data carries specific usage permissions. |
| **Partner integration inventory** | Which endpoints, webhooks, and callback modes partners use | "Registered integration" does not prove transactions were sent during the failure window. |
| **Change/deployment history** | Recently changed versions, feature flags, or routes | Temporal correlation does not automatically prove shared causation. |
| **Vendor status/tickets** | Scope reported by external dependencies | Vendors may lack detail or update slowly; not your own recovery ETA. |

Do not rely on a single source to conclude "no one is affected" when data is missing. Log `TELEMETRY GAP` and evaluate alternative sources.

### 3.2. The Denominator Must Be Right

For example, "18% errors" could mean:

- 18% of **Checkout API requests** in a window.
- 18% of **payment attempts**, including multiple retries by one user.
- 18% of **merchant tenants** with at least one error.
- 18% of **unique end users** with a failed journey.

These four denominators are not equivalent. If you know 18% of requests failed but have not calculated unique users, internal updates must state "18% of requests" and leave **affected users = UNKNOWN**. Do not translate it into 18% of customers.

### 3.3. An Evidence-Backed Segment Record

```text
[AUDIENCE IMPACT SEGMENT] INC-20260416-0042 | as_of 02:24Z
Service/journey: Checkout API / payment completion.
Scope: APAC, mobile v5.x via route A, 02:10–02:22Z.
Evidence: Elevated Gateway 5xx on route <metrics>; synthetic checkout failing;
          audit shows a portion of timed-out requests may still commit.
CONFIRMED: Checkout flow via route A experienced errors in the measured window.
ESTIMATED: Number of affected merchants/tenants requires registry cross-check.
UNKNOWN: Unique end users, extent of uncertain transactions, and backlog.
Candidate audience: Merchant operations, API integrations via route A,
                    in-app end users within policy scope.
Data owner: @impact-analyst (ACK); next review: 02:30Z.
Caution: Do not replay transactions based on the assumption that timeout = failure.
```

This is a **technical/business impact record** for recipient selection, not yet a decision to publish externally.

## 4. Building an Actionable Segmentation Matrix

A good matrix does not merely list "large customers" and "small customers"; it connects **specific audiences with impact, obligations, and contact paths**.

### 4.1. Six Dimensions to Check

1. **Journey/feature:** login, checkout, payout, export, notification, webhook.
2. **Distribution scope:** infrastructure region, country of use, tenant, route, channel, version, tier.
3. **Exposure level:** directly seeing errors, indirectly holding backlog, potentially related, no impact observed.
4. **Relationship:** direct user, B2B customer, merchant, integration partner, vendor, reseller.
5. **Obligation/actionability:** notification clauses, needing to stop retries, transaction reconciliation, activating fallback, forwarding notices.
6. **Contact path:** technical address, business decision-maker, CS, portal, status page, webhook, specialized channel.

### 4.2. Simulated Matrix for Checkout APAC

| Group | Scope and evidence | Certainty level | Reason to consider sending | Suggested format |
| --- | --- | --- | --- | --- |
| **Merchants A/B using API route A** | Failed attempts in window, tenant mapping verified | Confirmed within measured scope | Need to handle orders and avoid uncontrolled retries | Merchant operations contact + approved direct notification. |
| **Merchant C using route B** | No similar errors in current sample, full telemetry unconfirmed | No observed impact, coverage to review | Monitor; may suffer indirect impact via shared callbacks | Status page possible or hold direct send, per policy and ongoing review. |
| **APAC v5.x mobile end users** | Synthetic failing; no valid user contact list | Potentially affected | May need safe in-app guidance | Authorized in-app banner or status page; do not extract PII directly. |
| **Callback API Partner P1** | Delayed webhooks, backlog linked to same incident | Confirmed delay | Partner system has its own retries and reconciliation | Partner technical contact + developer status; advise against risky actions once approved. |
| **Payment provider V** | Dependency under investigation, fault unconfirmed | Relationship/needs investigation | Needs collaborative verification, without blaming | Vendor ticket/bridge with sharable data. |
| **Enterprise contract customer E** | Impact may be small, but has dedicated notification clause | Obligation check needed | Customer obligation may not depend on high error rate | CSM + contract owner/Legal verify trigger, contact, and deadline. |
| **Non-APAC customers** | No errors seen in limited synthetics, monitoring has gaps | Unknown in gaps | Avoid claiming "unaffected" beyond scope | Continue assessment; use broad status if policy and scope fit. |

**Do not read the table as a send command.** Each row needs a **SEND / HOLD / MONITOR / ESCALATE** decision with evidence, approval, and a review milestone.

### 4.3. Separating Audience State from Send Decision

A group can be **CONFIRMED IMPACTED** yet **PENDING CHANNEL APPROVAL**, or **POTENTIALLY IMPACTED** and **SEND GENERAL ADVISORY** per policy. Separate the two axes:

- **Impact state:** CONFIRMED / LIKELY / POSSIBLE / NO OBSERVED IMPACT / UNKNOWN.
- **Communication state:** CANDIDATE / PENDING_REVIEW / APPROVED / SENT / DELIVERY_FAILED / MONITOR / SUPERSEDED.
- **Obligation state:** REQUIRED / POSSIBLY_REQUIRED / NOT_TRIGGERED / UNKNOWN — assessed only by authorized personnel per contract/law.

Do not use `NO OBSERVED IMPACT` as an absolute assertion of safety when telemetry is missing.

## 5. Decision Workflow for Selecting Notification Recipients

Selecting recipients is an **authority-bound decision**, not default work for the engineer operating production.

### 5.1. Eight-Step Workflow

**Step 1 — Verify impact:** IC/Impact Analyst states user journey, scope, sources, timing, and unknowns.

**Step 2 — Identify candidate set:** use service maps, registries, partner inventory, CS, account relationships, and contracts.

**Step 3 — Classify exposure level:** impacted / potentially impacted / not observed / unknown, along with confidence and missing data.

**Step 4 — Check obligations and risks:** who must be notified under policy, contracts, applicable laws/regulations, data rights, or security; who needs immediate action to prevent side effects?

**Step 5 — Choose communication objective:** impact alert, safe guidance, status update, partner coordination request, or recovery notice.

**Step 6 — Select channel and actual recipients:** authorized contacts, managed lists, backup channels, and visibility scope.

**Step 7 — Approve and publish:** Communication Lead/Legal/Privacy/Partner owner per the decision workflow and audit trail; do not let engineers publish ad hoc.

**Step 8 — Verify and re-evaluate:** delivery, bounces/acks, new impact scope, next update milestone; add/remove audiences through a logged decision.

### 5.2. Decision Flow Diagram

```mermaid
flowchart TD
    A["Detect incident, verify sourced impact"] --> B["List related groups: tenants, users, partners, vendors"]
    B --> C["Classify confirmed / possible / unknown + data coverage"]
    C --> D{"Notification obligation or security/data risk?"}
    D -- "Yes/unclear" --> E["Legal/Privacy/contract owner assesses trigger and channel"]
    D -- "None identified" --> F["Assess impact and need for action"]
    E --> F
    F --> G{"Recipients need action or need-to-know impact?"}
    G -- "Yes" --> H["Propose recipient set and scoped message"]
    G -- "Uncertain" --> I["MONITOR + owner, evidence gap, and review point"]
    H --> J{"Contacts, data rights, channel, and approver ready?"}
    J -- "No" --> K["ESCALATE / resolve channel, hold content unsent"]
    J -- "Yes" --> L["Approve content + audience + schedule and publish"]
    K --> J
    L --> M["Verify delivery, feedback, and logs"]
    M --> N["Update impact/obligation and audience on new evidence"]
    I --> N
    N --> C
```

This diagram does not define legal triggers or universal deadlines. When signs of personal data/security exposure or notification clauses appear, **do not decide on your own to "wait until certain before asking Legal"**; engage the appropriate contacts and guidance promptly.

### 5.3. Four Common Decisions

| Decision | When appropriate | Required conditions to record |
| --- | --- | --- |
| **SEND TARGETED** | Group has clear impact or obligation and valid contacts | List scope, purpose, approved content, sender owner. |
| **SEND BROAD STATUS** | Impact is broad/not yet fully bounded, but status visibility aligns with policy | Approved channel and disclosure level, avoiding uncertain details. |
| **HOLD / MONITOR** | Insufficient basis for direct send, no identified obligation, continued checking permitted | Reason, available sources, omission risk, owner, and review milestone. |
| **ESCALATE OBLIGATION / CHANNEL** | Unclear obligation, sensitive data, or missing contact/approval | Authorized person, question to resolve, milestone, and safety hold plan. |

**HOLD does not mean ignore forever.** If a group moves from possible to confirmed, or an authoritative notification requirement emerges, re-evaluate the matrix immediately.

## 6. Who Is Responsible for Deciding and Sending?

In an incident, many people contribute facts, yet **no one automatically has publishing authority** simply by being the lead engineer. Reference responsibilities:

| Role | Contribution | Boundary |
| --- | --- | --- |
| **Incident Commander** | Finalizes coordination goals, severity/state per policy, requests audience workstream, priorities, and update milestones | Does not automatically hold authority to publish statements or skip legal obligation checks. |
| **Impact Analyst / Service Owner** | Verifies technical/business scope, segments tenants/endpoints/regions, records certainty | Does not pull raw contacts or disclose unauthorized information on their own. |
| **Communications Lead** | Proposes recipient matrix, drafts content, coordinates approvals, sends and updates across channels | Does not infer root cause or approve on behalf of Legal/Privacy when required. |
| **Customer Success / Account Owner** | Confirms enterprise customers, official contacts, service obligations, and account context | Does not promise unapproved ETAs, compensation, or fixes. |
| **Partner Manager / Partner Operations** | Identifies integration partners, operational channels, coordinated actions, and downstream relay | Does not share logs/secrets or tell partners to retry unsafely. |
| **Legal / Privacy / Security** | Evaluates triggers, obligations, data rights, restricted channels, and sensitive content | Must apply actual authority; do not extrapolate from one lesson as universal law. |
| **Data/Payments Owner** | Confirms transaction states, retry safety, and reconciliation scope | Does not assume client timeout equals failed transaction. |
| **Scribe / Timeline Keeper** | Maintains audience decision log, approvers, version list, dispatch times, feedback | Does not turn drafts into approved decisions. |
| **Status Page / Delivery Operator** | Updates approved channels, checks sending systems and delivery feedback | Technical send success does not mean recipients read it. |

One person may hold multiple roles if the organization permits, but it must remain clear **who approves the audience, who approves the content, and who actually sends**.

### 6.1. Authority to Approve the Audience Differs from Authority to Approve the Content

You may have correctly identified that **tenants A/B need to know**, while the statement "caused by partner V" remains unproven. In that case:

- The Impact Analyst confirms group A/B based on evidence.
- The Partner/Account owner confirms valid points of contact.
- Comms prepares an impact message without stating root-cause hypotheses.
- The authorized Approver signs off on **both the recipient list and the content** per procedure.
- The Operator dispatches the exact approved version.
- The Scribe logs the trail and next update milestone.

"Audience approved" never means any arbitrary content can be sent.

## 7. Identifying Notification Obligations Without Inventing Rules

**Notification obligations** may arise from contracts, support policies, data processing agreements, operational commitments, sector/regional regulations, or security events. Each type has different **thresholds, recipients, timing, and approvers**.

### 7.1. A Lookup List, Not Default Thresholds

| Obligation source type | What to check | Typical review lead |
| --- | --- | --- |
| **SLA/Support agreement** | What events count as notifiable disruptions; contacts; channels; update cadence | Account/Customer Success + contract owner. |
| **Enterprise incident clause** | Do specific customer services/scopes have separate triggers; is an account-specific update needed? | Contract owner/Legal/Comms. |
| **Data processing agreement** | Which data events trigger notification and under what process | Privacy/Legal/Data Protection. |
| **Security incident playbook** | Which security indicators require a separate channel; what information may be shared | Security + Legal/Privacy. |
| **Partner integration agreement** | When APIs/webhooks degrade, who notifies whom and who sends downstream | Partner Operations/Contract owner. |
| **Regulatory/sector requirement** | Obligations by region, service type, data type, and confirmed event | Legal/Compliance and authorized personnel. |
| **Public status policy** | When broad publication is required/expected, level of detail, and owner | Comms/Incident Management. |

Do not invent rules like "every SEV-1 must email within X minutes" or "no need to inform Security until a data breach is confirmed." **Consult actual documents and authorized roles**; when unclear, record `OBLIGATION_REVIEW_PENDING` with an assignee and review milestone.

### 7.2. Legal/Security Paths Do Not Replace Routine Service Notices

An availability incident may require sending status to users while a sensitive data event is evaluated separately. **Sharing the same incident ID does not force all information onto the same channel.**

For instance, availability recipients might be told "payment status is being verified" while unauthorized-access evidence is handled in a restricted channel. Do not announce "data exposed" from an unverified alert; nor conceal mandatory notifications once authorized roles confirm notification is required.

### 7.3. Rule When Uncertain Whether a Clause Applies

```text
[OBLIGATION REVIEW] INC-20260416-0042 | as_of 02:29Z
Customer segment: Enterprise tenants in APAC using Checkout API.
Possible source: Enterprise incident clause / partner service agreement.
Known: Some tenants have failed attempts; scope and contacts under verification.
Unknown: Which specific clauses trigger mandatory notice per tenant.
ASK: Contract owner + Legal/Privacy confirm group, trigger, recipients,
     channel, timing, and permitted disclosure level.
Owner: @enterprise-csm (ACK); next review 02:35Z per drill cadence.
Safety: Do not send account/transaction data to a general list.
Alternative: Status update on approved public channel if appropriate.
Record: <incident> <audience-log>.
```

The 02:35Z milestone here is a **drill coordination checkpoint**, not a legal deadline. If policy requires immediate or earlier reporting, follow policy.

## 8. Choosing Channels Fit for the Group and Objective

**Channel** does not merely mean "fastest way to send." Channel determines who sees it, whether authentication exists, whether it is archived, whether ACK is required, and whether data permissions are respected.

### 8.1. Reference Channel Matrix

| Channel | Fit when | Warnings |
| --- | --- | --- |
| **Public status page** | Impact requires broad transparency; users can self-check; policy permits | Do not expose tenants, sensitive details, or imply every region is affected. |
| **Segmented status page / subscription** | Selectable by service/region/component for subscribers | Verify segment mapping; avoid misfiltering or missing non-subscribers. |
| **In-app banner / portal notice** | Users are inside the affected flow; guidance needed at point of action | App path itself may be failing; need a backup channel. |
| **Email to admin/enterprise contact** | Detailed message for account owners with audit trail and schedule | Contacts must be current, usage rights clear; avoid exposing identities via To/CC. |
| **Partner operations email/ticket/bridge** | Partner needs technical coordination or system adjustments | Use valid points of contact; do not forward other customers' info. |
| **Developer status/webhook** | Integrators need affected API/webhook status and automated updates | Notification channel idempotency/retention/retry; verify subscribers and security. |
| **Customer Support/Account Manager** | Context-rich interaction or contractual outreach needed | Standard messaging must stay synced with SITREP; do not invent cause/ETA. |
| **SMS/push/phone escalation** | Policy deems direct attention necessary, authorized recipients, valid contacts | Cost, timezone, consent/rights, authentication, PII, and frequency limits. |
| **Social media/PR** | Broad public impact or explanation needed per approved comms strategy | Does not replace contractual or private notices; avoid unverified claims. |
| **Specialized legal/security channel** | Legal/Privacy/Security triggers requiring evidence and restricted recipients | Access rights, recipient verification, audit trail, and content must be controlled. |

An incident may require **multiple complementary channels**: status page for availability, email to affected merchants, partner tickets for technical coordination. Do not use a broad channel as an excuse to skip direct outreach if a contract requires it.

### 8.2. Channels Can Fail Along with the Service

If the incident affects login, a post-login in-app banner **cannot reach the people who need notice most**. If email delivery depends on a failing service, an approved backup path is required.

In the audience plan, document **channel dependency**: sender, publishing destination, sending system health, failover plan, and delivery verification method. Do not send from personal accounts when primary channels fail unless authorized.

## 9. Managing Contact Directories and Data Protection

Identifying the right tenant is not enough; you must find the right **contacts and permission to use them for incident purposes**.

### 9.1. What Does a Contact Registry Need?

- Authorized account/tenant/partner identifiers.
- Recipient roles: technical on-call, admin, account owner, security contact, billing, legal.
- Preferred channels for **incident operations**, separate from newsletters/marketing.
- Backup channels and escalation order per agreement.
- Region/contact hours and preferred language if applicable.
- Validity/currency status and who owns refreshing it.
- Rules for sharing with resellers/partners and permitted disclosure content.
- Appropriate delivery/receipt evidence, without exposing private details in a shared COP.

**Never assume marketing consent and permission to send incident notices are identical.** Validity of contact purpose depends on contractual/legal relationships, policies, and jurisdictions; Legal/Privacy must confirm when unclear.

### 9.2. Data Minimization Principles

- Query **only fields needed for segmentation**; avoid exporting raw user lists unnecessarily.
- If you only need to state "group A tenants are affected," use aggregated counts and authorized contact owners.
- Do not share transaction IDs, personal emails, tokens, keys, or sensitive payloads in broad channels.
- When emailing multiple recipients, do not expose other tenants' contacts via To/CC.
- Report links must enforce access control; never copy one customer's audit log to another.
- Do not repurpose unapproved support data to build marketing lists or send non-incident notices.
- Retain dispatch/approval histories per organizational retention rules; avoid over-logging sensitive data in decision logs.

### 9.3. Illustrative Segmentation Query Only

The SQL below is **hypothetical SQL on a fictional data model** illustrating **tenant-level impact counting**. Do not copy and run in production without knowing the schema, permissions, query cost, retry deduplication, and data protection rules.

```sql
-- Assume request_events is normalized and the runner
-- has read-only access for Incident Impact Analysis.
SELECT
    tenant_id,
    region,
    COUNT(*) AS checkout_attempts,
    SUM(CASE WHEN outcome = 'api_error' THEN 1 ELSE 0 END) AS api_errors
FROM request_events
WHERE event_time >= :window_start_utc
  AND event_time <  :window_end_utc
  AND product_journey = 'checkout'
  AND gateway_route = 'route_a'
GROUP BY tenant_id, region;
```

**Limitations:** `COUNT(*)` counts events in the example model, **not unique users**; it may include retries and sampling. Results must be cross-checked against event semantics, other observability sources, tenant/partner relationships, and production query guardrails. Never pull emails or payment details into SQL "for easy sending."

## 10. When the Exact Affected Set Cannot Be Determined

Lack of evidence does not mean every group is safe, nor does it **justify indiscriminate broadcasting**.

### 10.1. Four Types of Uncertainty

| Uncertainty | Example | How to handle |
| --- | --- | --- |
| **Coverage gap** | Offline mobile telemetry missing, synthetics only in one region | Record unmeasured scope, check with CS/partners, use supplementary sources; keep segment POTENTIAL. |
| **Identity gap** | Route failing is known, but cannot map tenants due to anonymized logs | Engage authorized data/service owners; do not collect PII outside permissions. |
| **Causal uncertainty** | Rollout occurred near error onset, causation unproven | Communicate verified impact; do not blame rollout/vendor. |
| **Contact/obligation gap** | Registry lacks partner on-call or clauses are unclear | Escalate to Partner/Legal, use approved backup channel, note groups at risk of omission. |

### 10.2. Early Impact-Based Notification Without Waiting for RCA

When **users are seeing errors** or need to act, Comms can propose a **scoped advisory** even before root cause is determined:

```text
[PROPOSED IMPACT ADVISORY — PENDING APPROVAL]
Audience: Checkout APAC users via authorized channels.
Confirmed: Some payment requests may not complete as expected.
Unknown: User-level breadth of impact; state of some transactions.
Do not say: "All transactions failed" or "caused by provider X".
Requested action: If approved by Payments/Legal/Comms, instruct users
                  to check status before retrying.
Next update: <agreed timestamp with timezone>.
```

The snippet above is **not yet an authorized notice**: `PENDING APPROVAL` must remain explicit until authorized roles finalize both recipient scope and content. Retry/payment guidance must be checked for safety per business logic and policy.

### 10.3. When to Send Broadly?

Consider a status page or broad notice if:

- Multiple groups/regions are affected and cannot be cleanly separated within the timeframe users need to know.
- The service status page is the established trusted disclosure source under policy.
- There is no indication broad disclosure would expose sensitive data or create security risk.
- Authorized personnel have reviewed audience, scope, and uncertainty phrasing.
- An owner is assigned to monitor feedback and **update later** once scope clarifies.

However, "posting on the status page" does not automatically replace **direct outreach** to customers/partners who must act or have separate notification obligations.

## 11. Syncing Recipient Lists as Impact Changes

Audience is not a static list once an incident is declared. Blast radius, transaction status, and dependency relationships can shift.

### 11.1. Events That Require Re-Reviewing the Audience

- Incident spreads to new regions, endpoints, versions, tenants, or client types.
- A group thought affected is verified no longer/never impacted within measured scope.
- Data integrity risks emerge that alter the **action recipients must take**.
- A downstream partner receives delayed or missing callbacks while initially only Checkout API looked affected.
- A mitigation action causes side effects on another service/partner.
- New information emerges on contractual obligations or Legal/Privacy workflows.
- Contacts bounce, delivery channels fail, tenant ownership changes, or a recipient is unavailable.
- Recovery occurs **non-uniformly** across regions/segments.
- A new incident is split or linked, creating duplicate-notice risk.

### 11.2. Versioning the Recipient List

Every audience plan revision must record:

```text
[AUDIENCE DECISION DELTA] INC-20260416-0042 | audience-v3 | 02:39Z
Previous v2: Merchants A/B, APAC mobile users via in-app advisory.
New evidence: Partner P1 callback queue delayed during 02:20–02:35Z.
Added: Partner P1 operations contact, status = PENDING_APPROVAL.
Removed: None. Merchant C stays MONITOR due to insufficient coverage.
Reason: Partner P1 needs callback/retry safety check, not just API 5xx.
Approval needed: Partner owner + Comms, data shared per contract.
Next review: 02:45Z | Source: <queue-metrics> <partner-inventory>.
```

Do not delete v2 from history. If someone later asks "why wasn't Partner P1 notified from the start?", the timeline shows **evidence only appeared at 02:39Z** and who decided the change.

### 11.3. Avoiding Duplicate Notifications

- A tenant may subscribe to the status page and also be in targeted email; clarify whether these are **two complementary channels** or accidental duplicate sends of identical content.
- Reseller and end-customer relationships can overlap; do not send directly when the reseller owns end-user communication.
- A partner may have multiple role contacts; separate **technical action requests** from **executive account updates**.
- When merging two incidents, preserve aliases/IDs and historical context; do not re-send notices without explaining the change.
- A delayed dispatch must not overwrite newer content: use message versions, audience versions, and `as_of`.

## 12. Messages Must Fit the Selected Audience

This lesson focuses on identifying recipient groups; however, **segmentation only matters if you know what information recipients need**.

### 12.1. Minimum Shared Information

- **Verified** feature/impact at the scope relevant to the recipient.
- Current state: investigating, mitigating, verifying recovery.
- Actions recipients **are advised to take or avoid**, only once service owners/authorities confirm safety.
- Unknowns stated appropriately; never attribute unverified root cause.
- Channel to learn more or report divergent experiences, plus **next update time**.
- Content/channel/audience passed through the proper approval workflow.

### 12.2. Template for Affected Merchants

```text
[DRAFT — TARGETED MERCHANT UPDATE]
Audience: Verified merchants with failed Checkout attempts
          in the designated APAC scope. Send only after approval.
Subject: Checkout Processing Status Update in APAC
During <verified window>, some payment requests may not have
completed as expected. Our team is mitigating impact and reconciling
transactions with uncertain outcomes.
To avoid duplicate actions, please follow the guidance at <approved safe
link> or contact official support if you need to check an order.
We will provide the next update at <timestamp and timezone>.
```

Do not advise "retry payment immediately" before checking whether transactions committed and idempotency holds. Merchants may need reconciliation guidance distinct from end buyers.

### 12.3. Template for API Integration Partners

```text
[DRAFT — PARTNER TECHNICAL NOTICE]
To: <approved partner operational contact>
Incident: <external incident reference if policy permits>
Affected interface: Checkout API/webhook callbacks in APAC within measured scope.
Observed: Elevated timeouts on some attempts; callbacks may arrive delayed.
Confirmed/unknown: Backlog is under reconciliation; cannot confirm
                   all timeouts are failed transactions.
Required coordination: Maintain agreed retry/idempotency rules;
                      do not run manual replays until confirmed.
Partner action: Submit examples/correlation IDs via approved secure channel.
Next update: <UTC timestamp + display timezone>.
Contact: <partner incident channel>.
```

Only request "do not manually replay" once business/partner owners approve the technical guidance. Do not send raw transaction IDs over unauthenticated channels.

### 12.4. General Status Page Template

```text
[DRAFT — STATUS PAGE]
We are investigating a disruption affecting some Checkout requests
in the APAC region. Engineering teams are implementing mitigations
and verifying results. We will continue to post status updates
on this page.
```

Content must reflect **known scope**, avoiding root cause or recovery time claims without basis. If the status page has multiple components/regions, select the right component so unaffected audiences are not misled.

### 12.5. Vendor Coordination Request Template

```text
[VENDOR ESCALATION — RESTRICTED]
Reference: INC-20260416-0042 / <vendor ticket id>
Our impact: Checkout APAC timeouts at <sharable interface>.
Evidence: <redacted metrics/traces>, window 02:10–02:25Z.
Ask: Verify relevant dependency/region status and safe options;
     provide next update via registered operational channel.
Security/data: Do not send PII, tokens, or other tenants' data.
Owner: @vendor-liaison (ACK), next review <UTC timestamp>.
```

Vendor messages are meant to **unblock resolution**, not serve as official customer explanations.

## 13. Audience-Dependent Timing and Schedule

The question **"who needs to receive?"** pairs with **"when do they need to receive it to be useful or meet obligations?"** Never invent legal/contractual deadlines from general intuition.

### 13.1. Three Types of Timing

| Timing | Meaning | Coordination |
| --- | --- | --- |
| **First notice decision** | Sufficient evidence/triggers to decide early notification groups | IC/Comms/Legal/Partner owner per policy; no need to wait for RCA. |
| **Recurring update** | Recipients promised a next milestone or policy requires updates | Has owner, message version, timezoned milestone, and SITREP source. |
| **Recovery/closure notice** | Evidence shows that group recovered or moved to monitoring | Verified per journey and backlog/data, not inferred from one chart. |

Different groups may have **different update milestones**. A direct customer notice does not replace the status page schedule, and an API partner needing urgent action may have to be contacted outside routine cadence.

### 13.2. Use UTC and IANA Timezones

Scenario example for **April 16, 2026**:

- 02:30 UTC is 09:30 ICT in Vietnam.
- It is also 03:30 BST in London (daylight saving time in effect).
- It is 19:30 PDT on **April 15** in Los Angeles.

In the audience plan, store `2026-04-16T02:30:00Z` as the canonical source; for local display, record IANA timezones such as `Asia/Ho_Chi_Minh`, `Europe/London`, and `America/Los_Angeles`. Do not send "update at 9:30" when partners elsewhere could misread the date or timezone.

### 13.3. Do Not Confuse Update Schedule with Recovery ETA

If no reliable ETA exists, state **"next update at …"**, not "service will return at …". If impact spreads or data risks emerge, Comms must evaluate **event-driven immediate sends** instead of waiting for the scheduled slot.

## 14. Auditable Audience Decision Record

Each recipient group may need its own decision. Records support handoffs, prevent duplicate sends, catch omissions, and explain decisions post-incident.

### 14.1. Minimum Fields

| Field | Content |
| --- | --- |
| `incident_id / audience_version` | Links to the incident and audience decision version. |
| `segment_id / relationship_type` | Tenant, user, merchant, partner, vendor, or legal group. |
| `scope / evidence / confidence` | Why the group was selected, time/scope, and confidence level. |
| `obligation_review` | REQUIRED/POSSIBLE/NONE/UNKNOWN; source and authorized reviewer. |
| `decision` | SEND_TARGETED, BROAD_STATUS, HOLD_MONITOR, or ESCALATE. |
| `recipient_source` | Authorized registry or contact point; do not copy raw contacts into broad logs. |
| `channel / backup_channel` | Channel and failover contact method. |
| `content_version / approval` | Approved draft and list/content approver. |
| `planned_at / sent_at` | Planned and actual timestamps in UTC. |
| `delivery_state / follow_up` | Delivered or not, response/ack if required, bounce handler. |
| `review_trigger / owner` | When the decision must be reopened and who owns it. |

### 14.2. Operational YAML Example

The following YAML is an **illustrative model**, not lesson metadata or a universal platform schema.

```yaml
incident_id: INC-20260416-0042
audience_plan_version: 3
as_of: "2026-04-16T02:39:00Z"
service: Checkout
incident_impact_source: "<official-sitrep>"
coordination:
  incident_commander: ic-oncall
  impact_owner: impact-analyst
  communications_owner: comms-lead
  approval_policy: "<internal-comms-policy-reference>"
segments:
  - segment_id: merchants-route-a-apac
    relationship: direct_b2b_customer
    impact_state: confirmed_in_observed_scope
    evidence_window: "2026-04-16T02:10:00Z/2026-04-16T02:22:00Z"
    evidence_url: "<tenant-aggregated-impact-report>"
    obligation_state: review_complete_by_contract_owner
    decision: SEND_TARGETED
    recipient_source: "<approved-customer-contact-registry>"
    channel: enterprise_incident_email
    backup_channel: account_owner_call
    content_version: merchant-update-v2
    recipient_list_approved: true
    content_approved: true
    approver_record_url: "<approval>"
    sent_at: "2026-04-16T02:36:00Z"
    delivery_state: dispatched_with_reconciliation_pending
    follow_up_owner: account-team
    next_update_at: "2026-04-16T03:00:00Z"
  - segment_id: integration-partner-p1
    relationship: api_partner
    impact_state: confirmed_callback_delay
    evidence_url: "<queue-metrics>"
    obligation_state: possible_check_in_progress
    decision: PENDING_REVIEW
    recipient_source: "<partner-operations-registry>"
    channel: partner_incident_ticket
    content_version: partner-update-draft-v1
    recipient_list_approved: false
    content_approved: false
    planned_review_at: "2026-04-16T02:45:00Z"
    follow_up_owner: partner-manager
  - segment_id: other-regions
    relationship: general_users
    impact_state: no_observed_impact_with_coverage_gaps
    evidence_url: "<region-synthetic>"
    obligation_state: unknown
    decision: HOLD_MONITOR
    review_reason: "Observability coverage outside APAC insufficient"
    review_at: "2026-04-16T02:50:00Z"
    follow_up_owner: impact-analyst
audience_decision_log: "<audience-decision-record>"
customer_status_url: "<approved-status-page>"
```

The record separates **`sent_at`** from **`delivery_state`**. Clicking send does not prove everyone received or read it, and `PENDING_REVIEW` must never be treated as approval.

### 14.3. Do Not Let Automation Decide Obligations

Systems can:

- Aggregate segments from approved data.
- Remind about unclear groups, Comms milestones, and hard-bounced contacts.
- Alert on mismatches between audience version and content version.
- Generate drafts or check whether a group has already received a send.

But systems must not **infer legal obligations**, auto-approve sensitive content, or message an expanded recipient set based on an unverified hypothesis. Permission controls and audits per policy are required.

## 15. Verifying Delivery to the Right Group and Purpose

Building the matrix is incomplete without knowing whether the message reached the right people.

### 15.1. Three Verification Layers

1. **Selection correctness:** did the recipient group match evidence/obligations without missing key groups?
2. **Delivery correctness:** which content version went out, did the channel work, was the list accurate, were there bounces/failures/duplicates?
3. **Outcome usefulness:** did recipients needing action understand it and have a support contact; did they report new impacts or questions for the IC to assess?

### 15.2. Reference Metrics

| Metric | Useful for checking | Limitation |
| --- | --- | --- |
| Count/rate of segments with decision and owner | Completeness of audience selection work | Many segments do not guarantee full coverage. |
| Tenant/region scope mapped with evidence | Dark spots and telemetry gaps | Do not infer affected end-user rate from tenant rate. |
| Rate of obligated groups reviewed by contract/Legal owners | Reducing missed triggers | Review quality matters more than a checkbox. |
| Currency rate of contact registry | Reachability | Valid address does not ensure right role or on-duty contact. |
| Technical send success, bounce, or webhook failure rate | Detecting broken channels | Delivered does not equal read/understood. |
| Time from confirmed impact to audience decision | Workflow speed | Never rush "fast send" past safety/privacy approval. |
| Duplicate/misdirected notices detected | Segmentation/dedupe quality | Must examine data permissions and versioning. |
| Rate of notices containing `as_of`, scope, next update | Information usability | Proper formatting does not guarantee verified impact. |

Do not rely solely on individual email open rates; on some channels, read status cannot be determined. When a message asks a **partner to take technical action**, use an appropriate acknowledgement mechanism per agreement rather than inferring from `DELIVERED`.

### 15.3. When a Contact Does Not Receive the Notice

```text
[DELIVERY EXCEPTION] INC-20260416-0042 | 02:43Z
Audience: Merchant B operations contact (approved group).
Content version: merchant-update-v2.
Channel: enterprise incident email.
State: Hard bounce, responsible party receipt unconfirmed.
Action: Account owner checks backup contact via approved registry;
        do not pull personal emails from other sources.
Owner: @merchant-csm (ACK), review 02:47Z.
Comms: Log in delivery log; do not mark this audience as notified.
```

If a notification obligation carries a specific deadline, escalate per policy when the primary channel fails; never stretch the clock by claiming "already sent."

## 16. Case Study: Checkout APAC, Merchants, End Users, and Callback Partners

This **simulated** scenario involves a multi-tenant transaction platform consisting of Checkout API, Merchant Portal, Callback Queue, and Payments Service. Shoppers purchase directly on merchant apps; some merchants integrate via the API gateway.

### 16.1. Chronological Events

| Time ICT | Event | Recipient selection implication |
| --- | --- | --- |
| **09:10** | Checkout APAC Gateway shows elevated timeouts/5xx on route A | Technical impact known; affected users/merchants not yet known. |
| **09:14** | APAC mobile Checkout synthetic fails; EU shows no similar errors in small sample | Consider regional status; do not conclude EU is completely unaffected. |
| **09:18** | Tenant-level report identifies Merchants A/B with failed attempts in window | Evidenced B2B direct candidates identified; contacts need checking. |
| **09:20** | DB shows some client timeouts actually committed | Messaging must not tell users to retry unconditionally. |
| **09:23** | Partner inventory shows P1 uses callbacks over the shared queue | P1 is a candidate; callback delay not yet proven. |
| **09:25** | Customer Success confirms Merchant A/B ops contacts; enterprise contract E needs review | Prepare targeted contacts; Legal/contract owner takes obligation review task. |
| **09:30** | Comms/approver approves scoped impact notice; status page updated per policy | Send to approved group; log version and update milestone. |
| **09:36** | Merchant B email hard bounces; Account owner checks backup contact | "Sent" does not mean Merchant B was notified. |
| **09:39** | P1 callback queue age rises in metrics; partner reports missing events | Promote P1 to impacted candidate; evaluate separate partner notice. |
| **09:45** | Ops lowers Gateway 5xx, but some Checkout synthetics still fail | Maintain "improving" notice; do not declare recovery. |
| **10:05** | Merchant A/B transactions reconciled; P1 queue still has backlog | Do not merge Merchant and Partner P1 recovery states. |
| **10:30** | Verification passes simulated runbook criteria per segment | Comms evaluates recovery notice by scope/audience. |

Timestamps/clauses in this case are not fixed deadlines. Different audiences may have different cadences, approvers, and triggers per policy.

### 16.2. Audience Map at 09:25 ICT

| Segment | Current evidence | Proposed decision | Who decides/owns? |
| --- | --- | --- | --- |
| **Merchants A/B** | Failed attempts in measured scope, registry confirms relationship | Propose SEND_TARGETED after approval | Impact Analyst + CSM + Comms. |
| **Shoppers of Merchants A/B** | Potentially affected, no valid direct contact list from provider | App/merchant channel per agreement, do not send directly | Merchant owner + Comms/Privacy if needed. |
| **Merchant C** | No direct errors in sample, but shared dependency exists | HOLD_MONITOR, continue checking | Impact Analyst, review milestone. |
| **Partner P1** | Uses shared callback queue, no delay evidence yet | Candidate MONITOR, update when queue evidence arrives | Partner Operations. |
| **Enterprise E** | Dedicated clauses require review | ESCALATE obligation review | Contract owner/Legal. |
| **Non-APAC users** | Synthetics show no errors in limited sample | Not targeted; status per policy, assess coverage | Service Owner + Comms. |

### 16.3. Coordination Excerpts

```text
09:18 [IMPACT FINDING] INC-20260416-0042
Tenant report shows failed Checkout attempts for Merchants A/B via route A,
window 09:10–09:18 ICT. Do not convert to unique user counts.
Impact owner @impact-analyst, evidence <link>.

09:20 [DATA SAFETY FINDING]
Some timeouts committed; do not advise mass retry.
Partner/user guidance requires Payments owner and Comms approval.

09:25 [AUDIENCE REVIEW]
Candidates: Merchants A/B direct, end users via merchants, Partner P1 monitor,
Enterprise E contract review, non-APAC coverage review.
Comms owner @comms-a; next decision 09:30 ICT.
Not yet approved; do not send draft.

09:30 [AUDIENCE DECISION v2]
SEND_TARGETED Merchants A/B via verified contacts, content merchant-v2.
PUBLIC STATUS per approved APAC scope.
Partner P1 = MONITOR, obligation E = REVIEW_PENDING.
Decision approver <link>, delivery owner @comms-a.

09:36 [DELIVERY FAILURE]
Merchant B contact hard bounced. @merchant-csm calling backup per registry,
report back 09:43. Do not mark Merchant B delivered.

09:39 [AUDIENCE DELTA v3]
Partner P1 callback delay confirmed in new scope.
Propose separate technical notice with approved reconciliation guidance.
Owner @partner-ops, next review 09:45 ICT.

09:45 [UPDATE]
Gateway 5xx improving, but APAC synthetics and P1 backlog not yet met.
Do not send general recovery notice. Maintain updates per audience plan.
```

### 16.4. Why Is This Choice Better Than "Send to Everyone"?

- Merchants A/B were identified from **evidenced attempts**, not just the full merchant directory.
- End shoppers were served through the **right relationship and channel**, rather than extracting contacts from payment data.
- Partner P1 was added when **callback delay evidence** appeared, not merely because they use the API.
- Enterprise E underwent **obligation review**, rather than inferring from low impact volume.
- Merchant B's hard bounce was **treated as a notification gap**, not hidden behind batch send status.
- Recovery was verified **per user journey**, not just Gateway green lights.

### 16.5. When the Situation Evolves

If EU impact is detected at 09:47, the Impact Analyst must create **delta v4** with the new scope, sources, confidence, candidate EU users/tenants, separate channels/contracts, and approval milestone. Never retroactively edit v2 to imply "sent to EU at 09:30." The timeline must reflect **when the team knew and decided**.

If signs of unauthorized personal data access emerge, engage Security/Privacy/Legal; do not default to reusing the entire availability notice recipient list for a security message. The two recipient sets can differ because **triggers and permissions** differ.

## 17. Counter-Case: Partner Callback Failure While Web Checkout Still Works

Suppose web checkout displays success, but the system fails to deliver callbacks to a group of shipping partners over a 30-minute window. Surface API errors are low and end customers do not immediately see an error.

A team might wrongly conclude: "No user 5xx seen, so no notification needed." In reality:

- Shipping partners are not receiving orders and may need to **halt automated processing or reconcile**.
- Merchants have orders stuck awaiting status transitions and need operational handling.
- End buyers may face delivery delays, though **direct outreach to them** requires checking relationships and verified impact timing.
- The event bus vendor may be a **technical support party**, not an affected party in the same sense.

### 17.1. Decision Matrix

| Group | Impact | Potential action needed | Channel |
| --- | --- | --- | --- |
| **Shipping Partners P2/P3** | Missing confirmation callbacks within queue scope | Check receipt status, reconcile events per contract, avoid ad-hoc replays | Partner technical operations contact. |
| **Merchants with queued orders** | Some orders not transitioning to shipping state | Prepare exception handling workflow | Merchant admin/CSM. |
| **End shoppers** | Actual delivery delay not yet confirmed | Monitor; notify via merchant if terms and impact meet threshold | Merchant/CS coordinated channel. |
| **Event bus vendor** | Fault unconfirmed, but dependency involved | Assist verifying queue and processing | Vendor ticket/bridge. |
| **All web users** | No evidence of direct impact; monitoring still has limits | Do not default to all-users email; review status policy if impact widens | HOLD_MONITOR or appropriate status. |

**Takeaway:** The group requiring notification may be **B2B partners needing to act**, even when end users do not immediately see an HTTP error. Audience selection must be grounded in **downstream business consequences**, not just public API charts.

## 18. Special Situations Requiring Careful Decisions

### 18.1. Unable to Verify Tenants Due to Telemetry Outage

Record impact scope using available sources, mark the coverage gap, and engage authorized Data/Service Owners. If a public update is needed due to visible user-facing impact, use carefully scoped messaging per policy; **do not fabricate customer lists**.

### 18.2. Internal-Only Incident with No Verified User Impact

External messaging is not necessarily required. Check obligations and indirect impacts, and keep a HOLD/MONITOR decision with evidence/owner. Do not claim "no customers affected" when sources only measure one endpoint.

### 18.3. Customers with Multiple Tenants and Regions

Do not assume one tenant equals one company or one email. An enterprise may have multiple tenants, shared contacts, and region-specific obligations; **deduplicate via managed contact relationships** and keep scope clear in the text.

### 18.4. Partners Must Forward Notices to End Customers

Verify responsibility boundaries, approved forwardable content, points of contact, update timing, and feedback channels. Do not bypass partners using their customer data without authorization.

### 18.5. Partner API Continues Retrying, Risking Duplicates

Escalate the risk to Partner Operations/Payments before issuing advice. Issued technical guidance must align with **retry/idempotency contracts** and version scope, never a blanket "retry all requests."

### 18.6. Notification Sent Through a Failing Channel

Activate backup contacts/portals/status per approved procedures and track delivery exceptions. Do not use personal accounts or ad-hoc CC lists "to move faster" when primary channels fail.

### 18.7. Two Incidents Sharing Tenants/Partners

Keep incident IDs and impacts separate; evaluate whether to send one combined notice with clear scopes or two separate notices per obligations. Do not let a recovered issue look unrecovered just because another remains open.

### 18.8. Incident with a Privacy/Security Branch

Do not publish based on hypotheses that "data leaked"; nor skip notification obligations when triggers apply. Use specialized workflows and authorized personnel; legal recipients may differ from API-error recipients.

### 18.9. Contact List Found Stale Right Before Sending

Do not validate an address that "looks right" from unauthorized chat. Contact the contact registry owner or partner manager, check source and timestamp, and log list change history.

### 18.10. Service Improving While Backlog Remains

You may communicate availability improvement to one group while keeping reconciliation/missing-event status for another. Do not send a single "fully recovered" message based solely on 5xx metrics.

### 18.11. Incident Spanning Timezones and DST Transitions

Keep UTC as canonical reference; if contracts specify regional contact times, use IANA timezones and actual calendars instead of fixed offset math. A US contact may still be on the previous calendar day when a Vietnam team sends an update.

### 18.12. Recipients Demand Root Cause or Compensation Before Findings Exist

Route inquiries per Account/Legal/Comms policy; never let an engineer promise root cause, ETA, refunds, or compensation terms without authority. Recipients still need verified impact updates and a reliable next milestone.

## 19. Recipient Selection Checklist

**Impact verification:**

- [ ] Incident ID, authoritative severity/state, and IC/Comms owners exist.
- [ ] Affected user journey is described; requests, transactions, users, and tenants are separated.
- [ ] Product, version, region, route, tenant scope, and observation window are defined.
- [ ] Metrics, synthetics, business data, CS, and partner signals are cross-checked with source limits noted.
- [ ] Labels (confirmed/likely/possible/no observed impact/unknown) and coverage gaps are recorded.
- [ ] Indirect impacts evaluated: queues, callbacks, retries, reconciliation, downstream.

**Building and approving the recipient matrix:**

- [ ] Direct users, tenant admins, merchants, B2B customers, API partners, resellers, and vendors are distinguished.
- [ ] Contractual relationships and end-user notification responsibilities are checked.
- [ ] Legal/Privacy/Security or contract owners reviewed relevant triggers where needed.
- [ ] Each segment has rationale, evidence, SEND/HOLD/ESCALATE decision, and review milestone.
- [ ] Distinct owners assigned for audience decision, content approval, and dispatch execution.
- [ ] Channels selected for recipient needs, not just convenience.
- [ ] Contacts pulled from authorized sources with backups and PII protection.
- [ ] Technical action content checked to avoid dangerous retry guidance.
- [ ] Audience list and content version approved with clear effective time.
- [ ] Status page and targeted notices complement each other without replacing dedicated obligations.

**Sending and monitoring:**

- [ ] Schedule lists UTC, local timezone where needed, and owner per audience.
- [ ] Message ID, `sent_at`, delivery status, and audit storage are recorded.
- [ ] Dispatched, delivered, read, and acknowledged are not conflated.
- [ ] Bounces, delivery failures, and duplicates have owners and valid backup paths.
- [ ] As the incident changes, the audience plan is versioned with recorded deltas.
- [ ] Triggers exist for urgent event-driven notices outside routine cadence.
- [ ] Recovery is verified per journey/group, not inferred from one metric.
- [ ] Sensitive data and legal obligations are handled in appropriate channels/approvals.
- [ ] Post-incident review cross-checks missed/wrong recipients to improve registry/runbooks.

## 20. Practice Exercises with Suggested Answers

### Exercise A — Failed Requests Are Not Customer Counts

Gateway reports 18% Checkout API request errors in APAC. A colleague proposes emailing "18% of our customers have been affected" to the entire directory.

**Task:** Point out two flawed inferences and propose initial data/recipient groups.

*Suggested answer:* 18% of requests does not equal 18% of unique users; APAC Checkout does not equal all customers. Identify user journey, route/tenants, data semantics and coverage, CS/merchant mappings; consider regional status and verified targeted groups, with Legal/Comms review if obligations/impact warrant.

### Exercise B — Different Relationships for Merchants and End Buyers

Merchant A has multiple Checkout timeouts; the platform provider has transaction logs but lacks permission under the current relationship to use buyer emails directly.

**Task:** Who should be considered for notification, what channels fit, and what must not be done?

*Suggested answer:* Merchant operations/admins and customer relationship owners are direct groups; end buyers receive information via the merchant or authorized/approved in-app means. Do not extract emails from logs for mass sending, do not claim "all transactions failed," and do not advise retries when timeouts may have committed.

### Exercise C — API Partner with Delayed Callbacks

Partner P1 has not received webhooks for 20 minutes, yet web Checkout is returning HTTP 200 normally.

**Task:** Explain why a partner notice must be evaluated despite no 5xx errors, identify evidence, and state one do/don't for the partner.

*Suggested answer:* Downstream impact is event delay and partner workflow disruption, not Checkout HTTP errors. Check queue age, event deliveries, authorized correlation data, partner inventory, and contracts. Coordination notice should state callback delay scope, request standard reconciliation, and advise against unsafe manual replays once confirmed by the business owner.

### Exercise D — Contact Hard Bounce

A targeted notice batch goes out to 12 merchants; Merchant B's email hard bounces. The sending tool reports batch status "success."

**Task:** Record Merchant B's status and remediation steps.

*Suggested answer:* Record `DELIVERY_FAILED` for Merchant B's recipient/segment; do not mark notified. Assign the Account Owner to retrieve a backup contact from the approved registry, verify permissions, and resend the exact version/scope; log timestamps and results. If time-bound obligations apply, escalate per workflow.

### Exercise E — Unclear Contractual Obligation

Enterprise E had only a few API failures, yet its contract reportedly has a notification clause. No one on the bridge knows the trigger or official contact.

**Task:** Can this be skipped due to low errors? Write a specific ASK for the authorized owner.

*Suggested answer:* Do not skip based on small error counts. Assign Contract Owner/Legal to verify scope, trigger, recipients, channel, timing, content requirements, and approval. Log `OBLIGATION_REVIEW_PENDING` with milestone/owner and general status options per policy if applicable; never invent legal deadlines.

### Exercise F — Regional Spread After Sending

At 09:30 only APAC had verified errors; at 09:47 EU synthetics fail and EU support tickets rise. The APAC notice was already sent.

**Task:** Update the audience plan and explain how to avoid rewriting history.

*Suggested answer:* Create a new audience-v version with sources/windows, triage EU, map tenants/partners, separate obligations/channels; request approval and send updates if criteria are met. Preserve old versions and initial `sent_at`; log the delta explaining why EU was added at 09:47 rather than claiming EU was known at 09:30.

### Exercise G — Security Detects a New Signal

While sending Checkout status updates, Security receives an alert for anomalous access to transaction data; intrusion or data exposure is unverified.

**Task:** How must recipient groups and content levels change?

*Suggested answer:* Activate Security/Privacy/Legal per playbook, keeping evidence details in restricted channels; separately assess triggers and obligated recipients. Do not reuse the status recipient list to send a "data breach notice," nor suppress security notifications if authorized roles conclude notice is required. In availability updates, include only verified impact and necessary constraints.

### Exercise H — Full-Cycle Audience Decision Drill

Assign roles: Incident Commander, Impact Analyst, Comms Lead, Customer Success/Contract Owner, Partner Manager, Legal/Privacy, Payments SME, and Scribe. The facilitator injects four data waves:

1. Checkout APAC shows 18% request errors, unique users unknown; mobile synthetics also fail.
2. Tenant-level report identifies Merchants A/B, Merchant C lacks coverage; Enterprise E has an unreviewed clause.
3. Some timeouts committed, Partner P1 callbacks delayed; Merchant B contact hard bounces.
4. Gateway 5xx drops, but P1 queue remains; later, EU synthetics show new errors.

**In each wave**, the team must:

- Update scope with timestamps, sources, and certainty without confusing requests for users.
- Build an audience matrix across users, merchants, partners, contracts, and regions.
- Choose SEND_TARGETED / BROAD_STATUS / HOLD_MONITOR / ESCALATE per segment.
- Assign ACKed owners, approvers, contact sources, channels, and review milestones.
- Draft appropriate messaging without leaking data or promising ungrounded ETAs.
- Log `audience-vN`, reasons for adding/removing recipients, and delivery exceptions.
- Handle notification authority when data/security suspicions arise.
- Send recovery notices strictly per individual journey/partner evidence.
- Conclude with one action item to improve the registry or runbook.

**Evaluation criteria:** From the log, a newcomer can answer **which groups were notified, which are pending, why, who approved, whether channels worked, what remains unknown, when to re-review, and who is accountable**. If the log only says "emailed customers," traceability is insufficient.

## 21. Review Questions

1. Why is the affected set not identical to the set that needs to be notified?
2. How does a "partner assisting with remediation" differ from a "partner experiencing business impact"?
3. How do you distinguish a customer who buys the service from a merchant's end user?
4. Why does 18% failed Checkout requests not prove 18% of customers failed?
5. Which data sources help map endpoints/routes to tenants and partners?
6. When telemetry is missing, can you conclude groups without alerts are unaffected?
7. Why must impact state and communication state be tracked in separate matrices?
8. What fields does a segment in HOLD_MONITOR need so it is not forgotten?
9. Who should evaluate contractual/data notification obligations, and why not use a generic deadline?
10. In B2B2C, why might emailing buyers directly from transaction logs be prohibited?
11. When should you use a status page vs. a direct notice, and why do they not replace each other?
12. What risks arise from instructing partners to retry callbacks when timeouts may have committed?
13. Can a dispatched notice whose email bounced be marked "notified"?
14. Why must recipient lists be versioned and decisions updated when scope expands?
15. When Security suspects unauthorized access, must the notification audience match the API-error audience?
16. Why should recovery notices rely on each recipient group's specific user journey and backlog?
17. How does a next update milestone differ from a recovery ETA?
18. How can you tell whether a segmentation strategy enables timely notification without leaking data or misdirecting messages?

**Expected outcome:** Learners can **identify the right users and partners to notify** by combining impact maps, service relationships, obligations, and recipient actionability; build a recipient matrix with owners, authority, channels, evidence, and review points; verify delivery; and update lists as the incident evolves. This enables transparent, accountable emergency communications that protect data and maintain trust without guessing root causes or broadcasting uncontrolled notices.
