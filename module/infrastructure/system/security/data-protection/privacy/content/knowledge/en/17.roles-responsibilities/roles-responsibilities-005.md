# Responsibilities of Operations and Support

> **Chapter:** Roles and responsibilities  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Focus:** Understanding what Operations and user Support must do daily to protect personal data; separating execution authority from decision authority, access control, responding to data subject requests, incident handling, vendor coordination, and maintaining operational evidence.

A customer contacts support: “I want my data deleted, yet the app keeps sending ads.” The support agent passes the request to an engineer. The engineer deletes the profile row in the primary database and closes the ticket. However, the marketing email tool still holds a copy of the list, a queue continues syncing old records, and backups lack safeguards to prevent restoring deleted states. The user receives a confirmation “All data deleted,” yet processing continues.

The issue is not merely a technical bug. It is also a **failure of responsibility assignment, lack of traceability, and lack of verification prior to responding**. Support staff must recognize rights requests; Operations must know which data and flows require handling; authorized parties must determine legal scope and exceptions; vendors may need coordination; and responders must know which outcomes are actually evidenced.

In privacy practice, **Operations and Support are where policies meet reality**. Policies may be drafted well and designs may include controls, yet if staff transmit data through improper channels, retain export files too long, deny requests groundlessly, or fail to escalate incidents, individuals can still suffer harm.

Within module **SECURITY_DATA_PROTECTION_PRIVACY**, these responsibilities tie to the full data lifecycle: **purpose specification, collection and access minimization, transparent notices, data subject choice and rights, Privacy by Design, vendor sharing, retention, deletion, and privacy impact assessments**.

> **Legal and organizational boundaries:** Department names, approval authorities, controller/processor liabilities, response deadlines, incident notification rules, retention conditions, and impact assessment contents depend on specific laws and organizations. This lesson is an operational and training framework; **it does not establish statutory deadlines or shift legal liability from the organization onto support agents**. In real cases, consult effective regulations, contracts, and legal/privacy focal point decisions; do not assume a framework like GDPR automatically applies in Vietnam.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish the roles of **Operations, Support, Engineering, Security, Privacy/Legal, business owners, and vendors** in personal data protection.
2. Identify who **receives**, who **verifies**, who **approves decisions**, who **executes technically**, who **verifies results**, and who **replies to stakeholders**.
3. Apply **need-to-know** and **least privilege** principles when viewing profiles, handling tickets, running operational commands, or providing remote support.
4. Receive and route requests for access, rectification, deletion, restriction, objection, consent withdrawal, or data portability within applicable legal scope.
5. Recognize signs of **wrong-recipient sharing, data leaks in logs/tickets, overly broad permissions, out-of-purpose processing, overdue retention, or unenforced choices**.
6. Describe procedures for handling incidents, external authority requests, vendor events, and system changes affecting privacy.
7. Design **runbooks, RACI, checklists, escalation paths, and verification evidence**, without turning frontline staff into unilateral legal deciders.
8. Evaluate operational quality using metrics tied to **individual rights and safety**, not only ticket closure speed.

## 2. What Do Operations and Support Do?

### 2.1. Support: Frontline Communication and Request Handling

Support may include customer care, helpdesk, technical support, account support, or complaints intake teams. Typical privacy duties include:

- Recognizing personal data requests **even when users do not name a legal right**.
- Guiding users via **official, secure channels**, without asking for passwords, OTPs, or unneeded sensitive data.
- Verifying identity or routing to appropriate verification before providing/altering data.
- Creating request records with reference IDs, classification, receipt timestamps, and sensitivity levels.
- Performing **explicitly authorized actions**, such as updating an account field under an approved workflow.
- Escalating out-of-authority requests, legal exceptions, or incident indicators.
- Communicating verified, understandable responses with scope and next-step channels.
- Logging when users report effects did not take hold: ads still arrive, old data persists, download links fail, or edits overwrite back.

**Support should not invent denial bases, hand over full profiles to unverified requesters, or promise all copies are deleted before receiving verification.**

### 2.2. Operations: Maintaining Daily Operational Controls

Operations may encompass SRE, application operations, system administration, Data Operations, service operations, or teams executing assigned procedures. Typical duties include:

- Maintaining access configurations, environment isolation, and appropriate service accounts.
- Keeping **data flow maps and export/sync processes** auditable.
- Running retention/deletion jobs, checking outcomes, retry errors, and controls preventing out-of-scope restoration.
- Managing logs, monitoring, queues, caches, backups, and temp files per approved schedules.
- Technically executing rights requests once proper scope/conditions are set.
- Ensuring user choice changes actually propagate to APIs, SDKs, batches, and relevant recipients.
- Tracking vendor permissions, grant/revocation timing, and drift between design diagrams and live data.
- Detecting, containing, and escalating incidents per response procedures.
- Embedding privacy controls into releases, rollbacks, feature rollouts, maintenance, and emergency support.

**Operations must not declare valid requests impossible just because “backend lacks support”; nor invent new data processing purposes from existing technical access.**

### 2.3. Complementary Groups, Not Substitutes

| Activity | Support Typically Owns | Operations Typically Owns |
| --- | --- | --- |
| Request to view data | Intake, frontline verification, status updates | Scoped source retrieval, creating secure packages when assigned |
| Edit account fields | Clarify request, allowed edits or create ticket | Update at source, verify sync and copies |
| Delete/stop a processing purpose | Receive, classify, explain outcome scope | Enforce policy across data, batches, SDKs, queues, and vendors |
| Report of mis-sent file | Record minimal facts, report immediately via incident channel | Revoke access/links if feasible, preserve evidence, assist assessment |
| Customer asks “who got my data?” | Log request, do not guess recipients | Query catalog, flow logs, and vendor records per authority |
| Purpose or SDK change | Route user complaints/feedback | Inspect runtime behavior, limit rollout, report drift |
| Impersonated account | Guide via account protection channels, withhold profile | Restrict sessions/access per runbook, investigate access |

These are **typical role divisions**, not rigid rules. In small businesses, one person may wear multiple hats, yet **decision authority, execution capability, checking, and approval** still need separation at high-risk points.

## 3. Legal Accountability and Operational Assignment

### 3.1. Controller, Processor, and Operating Organization

In legal frameworks using corresponding terms:

- **Controller** determines the purposes and essential means of processing.
- **Processor** processes on behalf of or under instructions of the controller under appropriate conditions.
- **Joint controllers** may jointly determine essential elements of an activity.
- **Recipient** denotes who receives or accesses data; does not automatically equal processor or controller.

Support and Operations staff may execute tasks inside an organization acting as controller or processor. **Department names do not determine the organization’s legal role**, and assigning staff to answer tickets does not shift the controller’s overall legal duties onto that employee.

### 3.2. Execution Permission Does Not Mean Decision Authority

An SRE may have permission to run delete commands, yet that does not empower them to decide whether a voucher should be deleted or kept when legal exceptions require review. A Support agent can update a contact email, yet may not browse medical history just to check “whether the customer is real.”

Separate:

1. **Defining policy and scope:** Rights, purposes, processing bases/conditions, retention, and exceptions.
2. **Case approval:** Who holds authority to authorize actions, sharing, or disclosures.
3. **Execution:** Person/system running allowed actions on exact sources.
4. **Verification:** Confirming real outcomes, errors, and copies.
5. **Communication:** Explaining outcomes and limits accurately.

### 3.3. Illustrative RACI Matrix

In RACI: **R = Responsible** (executes), **A = Accountable** (accountable for decision/oversight internally), **C = Consulted** (consulted), **I = Informed** (informed). Each activity should have **one clear A focal point** in the governance matrix; the matrix does not redefine statutory liabilities.

| Activity | Support | Ops/SRE | Product/Data Owner | Security | Privacy/Legal |
| --- | --- | --- | --- | --- | --- |
| Intake and triage rights requests | **R** | I | C | C on risk | **A** for rights process |
| Determine legal exceptions on denial | C | C | C | C | **A/R** |
| Execute deletion in systems and reconcile | I | **R** | **A** for approved business scope | C | C |
| Check unauthorized access and contain | R on detection | **R** | I | **A** for security response | C |
| Analyze incident notification obligations | C | C | C | R supply facts | **A/R** for legal conclusion |
| Approve purpose/data flow changes | C | R technical verify | **A** for product decisions within authority | C | C/approve legal conditions per charter |
| Assess and control vendors | C | **R** for ops config | **A** for contract/business owner | C | C |
| Response content for data subject | **R** send per workflow | C confirm result | C | C on incidents | **A** on rights scope and rationale when needed |

**Note:** This table illustrates internal task organization. In specific activities, approval authorities may differ. Where a statutory DPO/data protection lead exists, respect independence, advisory/oversight functions, and role boundaries rather than making the DPO the sole “owner of all risk.”

### 3.4. Coordination Rule on Disagreement

If Product says “must launch,” Ops sees data transmitting out of scope, and Privacy/Legal has not verified conditions:

- Do not enable the flow automatically because of a product deadline.
- Document the scenario, data, and disputed change.
- Route through proper risk assessment and approval channels.
- Use feature flags or deployment gates to hold the new flow inactive until conditions are satisfied.
- Preserve conclusions and evidence, not private chat messages.

## 4. “Need-to-Know” in Support Work

### 4.1. “Can View” Does Not Mean “Should View”

Support staff sometimes hold broad read permissions to handle varied issues. Yet they should view only data required for **the specific ticket, at that specific time, at minimum granularity**.

For example, a customer reports an undelivered order. Staff may need order ID, status, and contact channel. That creates no default need to read ad behavior history, date of birth, or all past chat transcripts.

### 4.2. Five Questions Before Opening a Profile

1. **Which support purpose?** Is there a valid ticket or business task?
2. **Right individual and account?** Any risk of wrong person, tenant, or representative?
3. **Which fields are needed?** Do reference IDs and statuses suffice?
4. **Is special permission required?** If sensitive data, who approves?
5. **Does the action leave proper audit traces?** Which audit proves access without copying full contents?

### 4.3. Display Minimization in Support Consoles

A support console can:

- Partially mask emails/phone numbers by default, revealing only when needed.
- Split permissions by request type: delivery, technical support, billing.
- Separate sensitive fields from overview screens.
- Log justification when unlocking elevated access on controlled workflows.
- Restrict bulk search, exports, and clipboard copying.
- Disable or narrow access when staff change roles or leave.

Partial masking in the UI **does not protect the backend** if APIs still return complete records. Ops and Security must inspect response payloads, logs, and service permissions.

### 4.4. Data Never to Request in Support Chat

Avoid asking customers to send:

- Passwords, OTP codes, recovery codes, session tokens.
- Photos of identity documents when a less intrusive mechanism suffices.
- Full medical records to troubleshoot a login bug.
- Contacts lists of other people or screenshots showing unrelated individuals.
- Full database dumps, logs with tokens, or multi-user records when an error code suffices.

When sensitive documents are genuinely required under valid workflows, use **protected channels, restricted access, bounded purpose, and retention limits**. Never request delivery via personal accounts or out-of-band messaging.

## 5. Receiving Data Subject Requests

### 5.1. Support Must Recognize Substantive Intent

Users rarely write exact legal right names. For example:

| How Users Phrase It | Handling Category to Assess |
| --- | --- |
| “What do you keep about me?” | Right to information/access under law |
| “Fix my old phone number” | Rectification |
| “Stop using my info for ads” | Choice withdrawal or objection depending on basis |
| “I want to delete my profile” | Data erasure/account closure; distinguish carefully |
| “Let me download my history for another app” | Structured receipt/portability if eligible |
| “Why did the system lock my account automatically?” | Explanation, appeal, or rights regarding automated decisions where applicable |
| “I want to know who received my data” | Transparency and recipient inquiry |
| “Limit using this data while checking” | Restriction of processing if corresponding right applies |

**Do not turn a triage table into an assumption that all rights hold identical scope across all laws.** Support identifies and routes; authorized focal points evaluate conditions/exceptions.

### 5.2. Multi-Step Request Handling Process

1. **Intake:** Log timestamp, original content, channel, and case ID.
2. **Triage:** Identify related rights or support asks; separate independent parts.
3. **Appropriate verification:** Check identity/authority proportional to risk.
4. **Route for assessment:** Identify data, sources, bases/exceptions, and decision-makers.
5. **Action planning:** Assign executors across relevant systems, vendors, and copies.
6. **Controlled execution:** Act strictly within defined scope, with stop/rollback ability.
7. **Verification:** Reconcile technical outcomes against right scope; never infer from one success flag.
8. **Response:** State completed/uncompleted parts, valid reasons, next channels, and statutory timelines.
9. **Store evidence:** Sufficient for accountability, minimizing raw data and restricting access.

### 5.3. Responsibilities by Stage

| Stage | Support | Operations | Privacy/Legal/Owner |
| --- | --- | --- | --- |
| Receive request | Identify, log case, acknowledge receipt | Keep intake tools working | Design templates, policies, criteria |
| Verification | Guide mechanism, leak no data | Run auth, abuse limits | Define proportional requirements |
| Assess rights | Gather needed info without excess | Supply source map and feasibility | Decide conditions, exceptions, scope |
| Execution | Permitted actions only | Run tools and coordinate providers | Approve risky tasks per charter |
| Verification | Check user feedback | Inspect live data, batches, copies | Judge whether sufficient to conclude |
| Reply | Send via secure channel and assist further | Supply accurate statuses | Review denials/rationales as needed |

### 5.4. The Deadline Clock Is a Real Operational Duty

Support must record receipt timestamps, manage deadlines, and nudge tasks; Ops must support timely execution; privacy leads must determine **statutory deadlines, extension conditions, and notification duties under applicable law**.

Never apply a blanket “30 days for everything” or “reassigned department so clock resets.” Never treat asking for verification as automatically pausing legal clocks unless law permits.

### 5.5. One Ticket Can Yield Multiple Outcomes

For instance, a user asks to delete marketing data, delete invoices, and update an address. Each part may differ in **basis, exceptions, and result**. Support must reply per part; Ops must track per-task status; privacy leads evaluate unexecutable portions.

Never mark “completed” while execution still awaits a vendor or when a command was sent without verifying results.

## 6. Verifying Requesters Without Over-Collecting

### 6.1. Why Verification Matters

An export package may contain years of personal details. Changing an email or deleting an account can lock out the true owner. Organizations therefore verify **authorized requesters or valid representatives** before disclosing or altering sensitive data.

### 6.2. Risk-Based Verification

| Scenario | Considerations |
| --- | --- |
| Logged-in user in trusted session changing display name | May run via self-service flow if fitting |
| Stranger emails asking to view financial records | Do not disclose prior to proportional verification |
| Locked-out user needs account recovery | Use approved recovery workflow preventing hijacking |
| Representative requests on someone’s behalf | Verify authority per applicable law and context |
| User requests bulk deletion of sensitive data | Consider stronger verification and task approval |

Support must have **clear explanations of verification steps**, official channels, and alternatives when needed; never ask for extra ID docs merely out of convenience.

### 6.3. Verify at the Right Action Point

If someone verified at ticket creation yet the account was hijacked before package download, relying solely on an old `verified` flag may fail. Depending on risk, Ops may require **re-authentication at download/delete/transfer time**.

### 6.4. Protect Even Account Existence Confirmation

To unverified callers, statements like “your account with medical records is active” or “your current balance is...” can leak information. Response templates must avoid unauthorized disclosure of account data or status.

## 7. Operating Permissions and Sensitive Data

### 7.1. Grant Permissions by Role and Scope

Distinguish:

- **View permission:** Which data groups may be read?
- **Edit permission:** Which fields may change and under what conditions?
- **Export permission:** Can users generate files with hundreds/thousands of records?
- **Delete permission:** Soft delete, source delete, or multi-store impact?
- **Config permission:** Can users enable SDKs, add vendors, or open endpoints?
- **Emergency admin permission:** Can permissions elevate during incidents, and how is post-review done?

Do not bundle everything into a single `support_admin` role for operational convenience.

### 7.2. Access Lifecycle

1. Permission request tied to a duty.
2. Authorized approver confirms scope and duration.
3. Ops configures least privilege, separating personal and service accounts.
4. Log recipient, scope, and rationale.
5. Monitor high-risk access, especially bulk exports or sensitive data.
6. Re-certify periodically and revoke upon role change, departure, or task end.
7. Check actual permissions at APIs/data stores, not only UI role lists.

### 7.3. Emergency Access (Break-Glass)

Occasionally Operations needs elevated access to restore service or investigate incidents. Apply:

- Use only for defined emergencies with documented purpose.
- Scoped and time-bound permissions, never everyday accounts.
- Defined approver or post-incident oversight control.
- Audit log of who used it, when, why, and which scope.
- Revoke and review once concluded.

**Never use “emergency” status to access customer data for personal reasons or copy it to personal devices.**

### 7.4. Remote Support and Screen Sharing

When assisting via screen sharing or remote control, obtain authorization per workflow, access only needed items, avoid recording sensitive out-of-purpose content, and terminate sessions promptly. Never ask customers to grant permanent full access just to inspect a minor bug.

## 8. Protecting Data in Tickets, Chats, and Support Materials

### 8.1. Tickets Are Also a Personal Data Store

Support tickets can hold:

- Names, emails, phone numbers, and customer IDs.
- Screenshots, URLs with access tokens, or login states.
- Transaction histories, addresses, health notes, or financial info.
- User submissions mentioning third parties.
- Internal notes, account conclusions, or risk assessments.

**Never assume ticket data is less sensitive than product data** simply because it is used to troubleshoot bugs.

### 8.2. Ticket Handling Principles

- Record only information needed to understand and resolve the request.
- Use reference IDs instead of pasting whole profiles into descriptions.
- Restrict ticket viewing permissions by category and sensitivity.
- Never forward tickets by emailing full contents to personal inboxes.
- Bound attachments, download rights, links, and retention periods.
- Maintain procedures to redact, delete, or relocate mis-sent sensitive attachments.
- Never paste auth secrets into notes, internal chats, or analytics tools.
- Separate **customer-facing replies** from **internal handler notes**.

### 8.3. User-Supplied Screenshots and Logs

If screenshots are needed:

1. Instruct users to **mask unrelated data**.
2. Warn against capturing passwords, OTPs, login QR codes, or ID documents.
3. Use secure upload channels if sensitive info is strictly required.
4. Tag file access permissions and retention limits.
5. Never place screenshots into general training docs without proper conditions and data reduction.

If a customer sends sensitive data by mistake, Support should not forward it repeatedly “asking peers to check”; **contain and handle per workflow**.

### 8.4. Internal Notes Are Not Unlimited Personal Diaries

Staff may need to note bug causes and fixes. Yet speculative remarks about a customer’s private life, health, family, or personality unrelated to the task add risk. Record **grounded facts, minimally, strictly for support purposes**.

## 9. Operations and the Data Lifecycle

### 9.1. Collection and Intake

Operations runs approved collection configurations. Check:

- Do form required/optional markers match reality?
- Do APIs reject out-of-allowlist inputs?
- Do SDKs send IPs, device IDs, URLs, or events immediately upon load?
- Are third-party data feeds tagged with right purpose and conditions?
- Are unnecessary copies landing in logs or analytics tools?

Support must escalate when users complain “the app asks for too much data” or “I opted out yet am still tracked”; this can signal **design/implementation drift from policy**.

### 9.2. Use and Transformation

When data moves between systems, Operations must identify:

- Consumers and purposes.
- Fields, transforms, joins, and inferred data generated.
- Whether flows respect individual choices.
- Access permissions and retention limits per tier.
- Whether data is repurposed without assessment.

### 9.3. Sharing and Transmission

Sharing is not just sending files. Flows happen via APIs, webhooks, event buses, SaaS, SDKs, dashboards, share links, and remote support access.

Operations must keep an **actual verified recipient and flow list**; Support must know **which answers are confirmed and when to route info requests to privacy focal points**.

### 9.4. Retention and Deletion

Retention schedules vary by:

- Data category and purpose.
- Specialized record or voucher preservation duties.
- Source systems, analytics, logs, queues, and backups.
- Vendors and related copies.
- Approved rights requests.

Ops must inspect live retention/deletion jobs, retries, caches, and recovery mechanisms; Support confirms only verified actions and explains **exception portions** per approved decisions.

### 9.5. Service Termination

When closing accounts or retiring features:

1. Distinguish inactive accounts from data requiring deletion.
2. Identify retention obligations and remaining valid purposes.
3. Stop unneeded collection, sync, or sharing flows.
4. Invalidate related tokens, access, and share links.
5. Handle temp files and copies per approved schedule.
6. Communicate outcomes to the individual within rights and obligations.

**Never assume disabling login means all data was deleted.**

## 10. Retention, Backups, Caches, and Data Resurrection Risk

### 10.1. Why Look Beyond the Primary Database?

A data flow can travel:

~~~mermaid
flowchart LR
    A[Form or App] --> B[Source API]
    B --> C[(Database)]
    B --> D[Event bus]
    D --> E[Analytics or CRM]
    C --> F[(Backup)]
    B --> G[Logs and monitoring]
    E --> H[Vendor/partner]
    C --> I[Cache]
~~~

Deleting only at `C` leaves data at **D, E, F, G, H, or I**. Not every copy carries identical obligations, deletability, or lifetimes, yet Operations must know they exist and handle them within appropriate requirements.

### 10.2. Deletion Workflows Must Distinguish Statuses

| Status | Meaning | Safe Way to Respond |
| --- | --- | --- |
| Delete command sent | System received request | Do not claim completed |
| Primary source processed | Root database action succeeded | State verified part, check other sources |
| Queues and secondary services synced | Identified flows confirmed | Check failures/retries and out-of-scope items |
| Provider confirmed per contract | Evidence of scoped execution exists | Do not extrapolate to independent third parties |
| Backup follows separate lifecycle | Restore controls and retention apply | Explain conditions and exceptions if needed |
| Outcome approved for reply | Execution scope and retained parts verified | Support sends matching message |

### 10.3. Preventing Data “Resurrection”

If data is erased from the primary system yet an old sync job replays from queues or backups, records can reappear. Safeguards include:

- Deletion states or anti-recreation guards at integration sources.
- Handling dead-letter queues, batch retries, and replay jobs.
- Post-backup-restore reapplication rules.
- Syncing restrict/delete signals to managed systems.
- Testing restores with synthetic data.
- Alerting if deleted-state records reappear.

A permanent soft-delete flag is not always the ideal answer. Examine the **purpose and retention of anti-resurrection metadata**.

## 11. Privacy Incident Response Workflow

### 11.1. Support Is Often First to Detect

Customers may report:

- Seeing someone else’s info upon login.
- Receiving emails holding a stranger’s data.
- Export packages containing records not belonging to them.
- Disabling ads yet seeing the platform still emit tracking identifiers.
- Deleting accounts yet seeing old info reappear.
- Support agents asking for passwords or sending public download links.

Support must distinguish **routine support tickets** from **potential data incident signals** and escalate immediately per workflow.

### 11.2. First Steps

1. **Log minimal facts:** Reporter, timestamp, system, symptoms, reference ID, and signs of impact.
2. **Report via right channel:** Route to Security/Privacy/Operations per urgency; do not wait for shift end if risk is ongoing.
3. **Prevent further spread:** Do not broadcast screenshots or sensitive files across channels; restrict viewers.
4. **Do not delete evidence:** Notify authorized teams to preserve relevant logs/configs.
5. **Do not conclude early:** Without investigation, never reply “nobody accessed it” or “all data is safe.”
6. **Provide safe guidance:** When needed, share approved risk-mitigation steps with users.

### 11.3. What Operations Does During Containment

- Identify sources, endpoints, permissions, files, queues, and recipients.
- Apply block/limit controls per runbook, balancing containment and evidence preservation.
- Revoke risky links/tokens/permissions where appropriate.
- Preserve trails needed to determine which data, who could view, and in which window.
- Check potential impact on other tenants/users.
- Coordinate with vendors if data went external.
- Update the incident coordinator with **verified facts and uncertainty levels**.

### 11.4. Legal, Security, and Communications Hold Separate Roles

Conclusions on **whether an event is a statutory breach, who must be notified, deadlines, content, and exceptions** rest with authorized focal points under applicable law. Support must not promise compensation or make legal determinations. Operations must not silently fix configs to bypass notification duties.

### 11.5. Closing Incidents and Handling Aftermath

An incident should be treated as procedurally resolved only after:

- Root cause is fixed and verified no hazardous flow persists within assessed scope.
- Affected data and groups are identified with documented certainty levels.
- Notification duties and disclosures to individuals/authorities are reviewed as needed.
- Transferred data is coordinated with recipients.
- Unneeded copies are minimized or disposed of.
- Runbooks, training, controls, and risk records are updated.

**Never use closing an incident ticket to erase remaining obligations toward affected individuals or leaked data.**

## 12. Coordinating With Vendors and Data Recipients

### 12.1. Why Must Operations Know External Parties?

An organization may rely on payment systems, cloud infra, CRMs, email, shipping, analytics, or customer support platforms. If personal data flows to or is accessible via those services, Operations must know:

- **Actual recipients** and their functions.
- Which data and purposes are shared.
- Each party’s role per activity and applicable law.
- Transfer or access modes: APIs, dashboards, SDKs, files, remote support.
- Processing locations and subprocessors where relevant.
- Retention limits, deletion mechanisms, and rights support.
- Emergency channels for incidents or vendor changes.

**The list of procured vendors does not automatically match the list of recipients processing data.** Ops must reconcile contracts/data catalogs against live configs and network traffic.

### 12.2. Rights Coordination Workflow

Suppose a customer asks to stop data processing for marketing emails:

1. Support intakes and identifies account, purpose, and request scope.
2. Privacy focal point determines conditions and required execution scope.
3. Operations flips choice state at source, blocks outbound jobs, and sends matching instructions to the vendor per process.
4. Vendor confirms receipt and execution within appropriate scope.
5. Ops checks queues/retries and scheduled campaigns.
6. Support replies **based on verified status**, stating unfinished portions or exceptions as needed.

If a vendor fails to respond, **never treat silence as proof they deleted or stopped processing**. Escalate per contract and compliance deadlines.

### 12.3. Never Unilaterally Transfer Data to a New Vendor

A request “send a production database dump to the vendor so they can debug” must be assessed on:

- Genuine need and feasibility of synthetic/reduced data.
- Roles, processing conditions, contracts, and transfer channels.
- Data categories, volume, identifiability, and processing location.
- Authorized approver.
- Access limits, retention duration, and post-support deletion.

Staff may not use technical export privileges to turn an unassessed vendor into a new data recipient.

### 12.4. Reviewing Vendors on Change

When a vendor adds subprocessors, changes processing regions, expands support access, uses data to improve models, or updates SDKs:

- Ops logs the change and verifies technical impact.
- Contract owner/Privacy/Legal reviews conditions and obligations.
- Product checks purpose and user expectations.
- Security inspects safeguards.
- Support receives updated guidance if answers or rights channels change.

Never assume a vendor saying “no UX change” means **no data flow change**.

## 13. System Changes and Privacy by Design in Operations

### 13.1. Changes Ops Must Route to Privacy Review

| Change | Signals to Check |
| --- | --- |
| Add SDK/tracker | Auto-collected data, metadata, recipients, choice/activation order |
| Add field to API | Does payload expand outbound sharing or logs? |
| Switch cloud provider | Storage regions, remote support access, backups, and subprocessors |
| Extend log retention | Purpose, identifiable fields, duties, and legacy data |
| Add leaderboard | Does private data become public? |
| Add AI to support | Are tickets sent to external models? |
| Build data warehouse | Joining purposes, permissions, inferred data |
| Update deletion mechanism | Are old copies blocked from regenerating? |
| Change consent defaults | Are choices and pre-processing conditions respected? |
| Open export feature | Do bulk packages include others’ data or tokens? |

### 13.2. Controlled Change Gates

Before releasing a data-processing change, the owner must establish:

1. **Scope:** What changes compared to current state?
2. **Purpose:** Are new purposes added or legacy data reused?
3. **Data:** Is more data or finer granularity collected/kept/shared?
4. **Recipients:** Does anyone new gain access?
5. **Law and rights:** Are notice, choice, contract, transfer, or impact assessment conditions triggered?
6. **Controls:** Who implements, who verifies, how to roll back?
7. **Evidence:** Are reduced/synthetic data, schemas, and requests tested?

Ops need not decide lawfulness. Yet if a new data flow is **absent from approved records**, Ops holds authority and duty to **flag drift, hold per runbook, or escalate to authorized reviewers**.

### 13.3. Notice Changes Must Travel With System Changes

Editing a website privacy policy does not make an SDK respect choices; changing a feature does not auto-update notices. Operations and Support must synchronize:

- Date users are informed.
- Date new processing begins.
- Technical prerequisites before activation.
- Timing and method for users to adjust choices.
- Support answers when users ask “what just changed?”.
- Records of data, recipients, and retention limits.

### 13.4. Rollback Does Not Erase All Consequences

If a release sends out-of-scope data and gets rolled back, data may have already reached vendors or remained in queues/logs. Ops must determine **what data was emitted, where it went, and remediation duties**, rather than merely confirming the prior version is back online.

## 14. Transparent Communication With Users

### 14.1. State What Is Known, Separate Unverified Items

A Support agent should never issue blanket assurances just to placate users:

- “We share with nobody” when multiple SaaS vendors exist.
- “Data is deleted everywhere immediately” when backups/obligated stores exist.
- “No incident happened” right upon receiving a report.
- “Everything is encrypted so nobody can see it” when authorized staff hold read access.

Phrase accurately by **scope and certainty**:

> “We have received your report regarding [symptom]. The responsible team is inspecting [appropriate scope]. We will follow up via [channel] per applicable workflow. We do not yet have sufficient findings to conclude which data was accessed.”

This is an illustrative template; in real incidents, communications may need specialist approval and statutory notice compliance.

### 14.2. Do Not Confuse Explanation With Consent

Support can explain data purposes and guide users on choice settings, yet **must not re-enable a refused purpose** just because a user asked a question. Asking “do you understand the policy?” differs from an individual voluntarily expressing a choice under applicable conditions.

### 14.3. Rights Request Receipt Template

> **Subject: Request Received [ID]**  
> We received your request regarding [data/right category] on [timestamp]. Your request will be reviewed under applicable workflows and regulations. If verification or scope clarification is needed, we will contact you via [appropriate channel]. You can track or add details at [contact point]. This message confirms receipt only and is not a final determination.

### 14.4. Template When Additional Verification Is Needed

> **Subject: Verification to Protect Request [ID]**  
> Because this request may [provide/modify] personal data, we need to verify [required eligibility] before proceeding. You may complete this via [channel and minimal steps]. If unable to use this method, please contact [contact point] for appropriate alternatives. We never ask for passwords, OTPs, or recovery codes in chat.

### 14.5. Partial Outcome Notice Template

> **Subject: Request Outcome [ID]**  
> We completed [requested part, data, and verified actions]. For [unfulfilled part], [authorized role] reviewed and determined [specific reason, applicable condition, and scope]. You may [next action/channel, appeal, or review if required by law] at [contact point]. We continue tracking [pending tasks, if any] and do not treat them as complete until confirmed.

**Use these templates only after inserting verified facts and checking bases.** Never auto-fill denial reasons from technical error code lists.

### 14.6. Accessibility and Language

Support channels must:

- Use clear language, explaining difficult terms.
- Provide suitable alternative channels for people unable to use the app.
- Avoid forcing login to a closed account to view erasure outcomes.
- Support screen readers and keyboard navigation on request portals.
- Never send files containing sensitive data over insecure channels merely for convenience.

## 15. AI, Chatbots, and External Tools in Support

### 15.1. A Ticket Can Contain Extensive Private Information

Chatbots or AI assistants can help classify bugs, summarize tickets, or draft replies. The critical question is **whether ticket contents are sent to an AI vendor, used for model training, or stored for secondary purposes**.

Staff should never paste:

- Full customer profiles.
- Medical records or sensitive user data.
- Account lists and national IDs.
- Tokens or session IDs usable for login.
- Transcripts containing third-party personal data.

into unapproved external AI tools—even merely to “polish a polite reply.”

### 15.2. Conditions for Using Support Tools

Before deploying AI for Support:

1. Define purpose and minimal input data.
2. Verify vendor role, processing terms, retention, and onward sharing.
3. Evaluate using synthetic data or de-identified summaries.
4. Restrict permissions and logs to needed levels.
5. Require human review of advice on rights, denial grounds, or incident notices.
6. Assess bias, disclosure risks, and impact on affected groups.
7. Establish error reporting and integration kill switches.

### 15.3. AI Must Not Unilaterally Deny Rights

A model may classify “this looks like a deletion request,” yet judging eligibility, exceptions, and final denials requires proper review mechanisms. Automation should execute only **approved, verifiable, and correctable** portions.

### 15.4. When Automated Answers Are Wrong

If a chatbot claims “we store no data” while live profiles exist, Support must be able to correct the information, route to owners, update knowledge bases, and log recurring risks. **Never treat an automated reply as evidence of actual data state.**

## 16. Evidence, Audits, and Security of the Support System Itself

### 16.1. What Must Be Provable?

A request or operational record should answer:

- Who received and processed it?
- Was the requester verified within appropriate scope?
- Which right/purpose was assessed and who approved decision items?
- Which systems or providers were acted upon?
- Which actions completed and with what verification results?
- Were there errors, retries, copies, or unresolved items?
- Which message went to the individual, via which channel, and when?
- Were there appeals, incidents, or complaints after closure?

### 16.2. Do Not Store Full Contents Just to “Have Evidence”

Audits can use request IDs, bounded/pseudonymous account refs, job IDs, operation types, timestamps, and verification references. Avoid:

- Full personal profile copies inside logs.
- Passwords/OTPs/tokens or secret-bearing URLs.
- Large data exports inside audit payloads.
- ID document photos when recording verification results suffices per rules.
- Unneeded third-party info irrelevant to resolving the request.

Audit records themselves need purpose, access permissions, retention limits, and safeguards. Uncontrolled log stores can amplify the very risk they aim to mitigate.

### 16.3. Evidence Quality

Distinguish:

| Evidence | Proves | Does Not Automatically Prove |
| --- | --- | --- |
| Ticket in CLOSED state | Staff closed the workflow | All data was deleted/executed properly |
| Delete command returned success | A task was accepted/completed within command scope | All copies and providers were handled |
| Email sent successfully | Mailer processed the message | Individual read and understood it |
| API logs show zero errors | Logged requests succeeded | No improper sharing on unlogged paths |
| Vendor confirmed handling | Vendor asserted executing noted scope | Other parties or subprocessors processed it |
| Cross-tenant access test passed | Tested scenarios lacked bugs | Zero vulnerabilities exist across all APIs |

Assert strictly within **what evidence actually supports**.

### 16.4. Managing Support Record Lifecycles

Once tickets close, screenshots, attachments, export packages, download links, and third-party copies must follow appropriate schedules; never retain indefinitely by default merely for potential future lookup.

## 17. Training, Quality Assurance, and Knowledge Management

### 17.1. Skills Frontline Staff Need

- Recognizing rights requests in everyday phrasing.
- Asking minimal clarifying questions without demanding unneeded data.
- Using proper verification and escalation channels.
- Never disclosing existence of another person’s account/data.
- Avoiding sharing sensitive content when seeking internal help.
- Understanding “command sent” versus “executed.”
- Knowing when to escalate urgent incidents instead of leaving a ticket note.
- Explaining results and grounded reasons without overreaching or overpromising.
- Flagging documentation updates when old answers drift from product reality.

### 17.2. Essential Internal Knowledge Base Items

| Content | Purpose |
| --- | --- |
| Recognizing rights and request channels | Avoid missed tickets |
| Routing table and owners | Route to exact accountable owner |
| Risk-tiered verification process | Prevent impersonation or over-collection |
| Map of approved data sources/recipients | Prevent guessing current state |
| Reviewed reply templates | Clear explanations without inventing denial bases |
| Incident runbooks and reporting channels | Zero delay on leak signals |
| Authorized edit/delete/download methods | Prevent running unauthorized commands |
| Retention/backup FAQs | Avoid false total-deletion promises |
| List of uncertainties/in-flight changes | Avoid relying on stale docs |
| KB update workflow | Clear owner, version, and verifier |

### 17.3. Ticket Quality Reviews

Periodic QA reviews can sample **de-identified tickets** and check:

- Was the right classified properly instead of treated merely as a product bug?
- Was unnecessary data requested?
- Was verification proportional?
- Did emails or support screens leak others’ info?
- Was routing and deadline handling accurate?
- Did replies state completed/uncompleted parts truthfully?
- Were incident signals caught or missed?
- Did agents pacify users with false deletion or security promises?

QA must improve processes, **not incentivize staff to reject requests to cut workload**.

### 17.4. Scenario-Based Training

Use test environments and synthetic data to practice:

- Detecting impersonated accounts.
- Handling multi-right requests.
- Preventing mis-sent files.
- Distinguishing source deletion from vendor deletion.
- Escalating auto-collecting SDK behavior.
- Communicating while investigations are ongoing.

Never copy real user profiles into mass training materials just because “it’s a real example.”

## 18. Operational Runbooks: From Event to Outcome

### 18.1. Runbook A — Customer Reports Seeing Another Person’s Data

**Input:** User reports seeing someone else’s address, name, or order details.

**Support must:**

1. Log account/ticket ID per workflow, timestamp, and reported symptoms.
2. Do not ask the user to send all of the other person’s data; guide minimal proof.
3. Escalate immediately via the incident channel per severity, avoiding normal queue delays.
4. Share only verified info; never self-conclude zero leak occurred.

**Ops/Security must:**

1. Identify potentially affected APIs, tenants, caches, service accounts, and time windows.
2. Contain or restrict flows per runbook while preserving needed logs.
3. Determine unauthorized access, affected account count, and data types.
4. Partner with Privacy/Legal to assess obligations and next actions.
5. Patch, run cross-access tests, and verify post-release.

**Closure criteria:** Remediation evidence exists, impact scope is recorded at verifiable certainty, notification decisions are assessed, and remaining follow-up has an owner.

### 18.2. Runbook B — Deletion and Stop-Marketing Request

**Support:** Separate the two independent asks, verify user, avoid promising “delete everything” prior to review.

**Privacy/Owner:** Define deletion/stop scope per purpose, exceptions, and applicable conditions.

**Ops:** Halt relevant marketing flows, check batches/queues/vendors, delete or restrict data per approved request, handle copies per schedule, and verify.

**Support:** Reply per item, stating outcomes and retention rationale where validly decided.

**Verification:** No out-of-scope campaigns send, no queue resurrection occurs, vendor status matches reply.

### 18.3. Runbook C — Staff Mis-Sends CSV

**First:** Report incident, stop further sharing, preserve emails/logs, identify file, recipient, timestamp.

**Ops/Security:** Revoke access if feasible, assess whether opened/downloaded, affected headcount, and data types.

**Privacy/Legal:** Assess notification conditions, rights, and obligations under law and contract.

**Support:** Use approved communication templates; never promise all copies are recalled without proof.

**Improvements:** Tighten export limits, recipient checks, expiring links, field reduction, pre-send checks, and rerun drills.

### 18.4. Runbook D — SDK Events Conflict With User Choice

**Signal:** User declines a purpose yet the device still sends identifying requests to the corresponding recipient.

**Ops:** Inspect before/after choice, SDK init, tag managers, remote configs, and app versions; assess affected accounts; halt or limit flows if needed.

**Privacy/Product:** Check purpose, basis/conditions, notices, and impact of transmitted data.

**Support:** Log feedback and provide approved updates; never re-enable the purpose on the user’s account “to debug.”

**Verification:** SDK emits nothing out of condition on fresh launch, choice change, logout, and app update across relevant cases.

## 19. Coordination Model and Escalation Paths

### 19.1. Overview Diagram

~~~mermaid
flowchart TD
    A[User or monitoring detects issue] --> B[Support or Operations intakes]
    B --> C[Triage: data rights, ops bug, incident signal, change]
    C --> D{Ongoing leak or improper processing risk?}
    D -- Yes --> E[Notify Security/Incident response and Privacy immediately]
    D -- Unclear or No --> F[Route to owner of relevant right/activity]
    E --> G[Ops contains, preserves evidence, and verifies]
    F --> H[Analyze right scope, purpose, and data sources]
    G --> I[Legal assessment, impact, and decision per authority]
    H --> I
    I --> J[Ops/Engineering executes approved actions]
    J --> K[Verify sources, copies, vendors, and effectiveness]
    K --> L[Support sends grounded reply via secure channel]
    L --> M[Store evidence, update runbooks, and monitor]
~~~

This diagram is a template model. For urgent containment preventing ongoing harm, technical actions can run in parallel with legal assessment **within delegated runbooks and authority**, rather than waiting on rigid sequential steps while damage worsens.

### 19.2. Escalation Paths Must Be Easy to Use

Every shift must know:

- How to reach service owners and on-call responders.
- Security reporting path for data exposure signs.
- Privacy/Legal focal point for rights exceptions or legal obligation rulings.
- Data/vendor owners when external coordination is needed.
- After-hours channels and backups when owners are away.
- Urgency triage procedures.

Never bury contacts in a long document Support cannot find in an emergency. Every path must be **tested periodically** with an assigned maintainer.

### 19.3. “Reassign and Forget” Is Not a Handoff

When handing off a ticket or incident, include:

- Case ID and issue context.
- Verified facts and open uncertainties.
- Actions already taken to avoid duplication or evidence loss.
- Timelines and relevant deadlines.
- Receiving owner and status update mechanism.

Support still tracks **the output to reply to the user**, even without deciding law. Ops still tracks jobs/vendors, even after dispatching tasks to other systems.

## 20. Operational Case Record Example in YAML

This example is a **simulated record for learning assignment and verification**, holding no real personal data and replacing neither rights management systems nor legal guidance.

~~~yaml
case_id: "PRIV-OPS-EXAMPLE-005"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
received_via: "support_portal"
category: "rights_request"
request_summary: "Request to stop marketing and handle related data"
requester_reference: "pseudonymous-account-reference"
identity_verification:
  status: "verified_by_approved_process"
  raw_identity_documents_stored_in_ticket: false
applicable_law: "Determined for actual situation"
legal_deadline:
  status: "requires_applicable_law_review"
  due_at: null
owner_roles:
  support: "Intake, communication, and tracking"
  privacy: "Assess right scope and conditions"
  operations: "Execute and verify data flows"
  security: "Assist when incident indicators appear"
  vendor_owner: "Coordinate recipients per contract"
requested_parts:
  - part_id: "marketing-optout"
    decision: "pending_approved_scope"
    technical_actions:
      - "Update processing state at source"
      - "Check related queues, batches, and vendors"
    execution_status: "not_started"
    verified: false
  - part_id: "erase-related-data"
    decision: "pending_legal_review"
    technical_actions:
      - "Identify copies and retention"
    execution_status: "not_started"
    verified: false
communication:
  acknowledgement_sent: true
  completion_message_approved: false
  final_response_sent: false
incident_escalation:
  required: "assess_if_processing_continues_outside_allowed_scope"
audit:
  evidence_references: []
  raw_personal_data_in_log: false
  retention_policy: "Per approved schedule"
review_triggers:
  - "Processing outcome received from vendor"
  - "SDK or queue flow detected not stopping"
  - "New request or reply from data subject"
status: "in_progress"
~~~

### 20.1. “Pending” Status Protects Honesty

While Privacy has not decided scope, Ops must not invent a blanket delete across all data types. While Ops has not verified vendor outcomes, Support must not promise “all data deleted.” **Unfinished status is information to govern, not a failure to hide.**

### 20.2. Do Not Turn Ticket Logs Into a New Data Warehouse

The example uses a pseudonymous reference instead of email/phone. Real systems must scope fields by purpose, access controls, retention limits, and controlled linkage to source records. Avoid adding sensitive copies at every step just for lookup convenience.

## 21. TypeScript Example: Checking Case Readiness Before Sending Outcome

The snippet below illustrates only an **operational record completeness gate**. It does not adjudicate rights, exceptions, identity verification levels, or legal deadlines. Those conditions must be determined via processes and authorized roles.

~~~ts
type ExecutionState =
  | "not_started"
  | "in_progress"
  | "verified_complete"
  | "exception_approved";

type RequestPart = {
  partReference: string;
  descriptionForUser: string;
  state: ExecutionState;
  verifiedResultReference?: string;
  approvedExceptionReference?: string;
  reasonForUser?: string;
};

type PrivacyCase = {
  caseReference: string;
  identityCheckComplete: boolean;
  responseChannelVerified: boolean;
  legalScopeReviewed: boolean;
  legalDeadlineReviewed: boolean;
  parts: RequestPart[];
};

type Readiness =
  | { ready: false; missing: string[] }
  | { ready: true; outcome: "fulfilled" | "partial" | "not_actioned" };

function assessFinalResponseReadiness(
  request: PrivacyCase
): Readiness {
  const missing: string[] = [];

  if (!request.identityCheckComplete) {
    missing.push("Requester verification is incomplete");
  }
  if (!request.responseChannelVerified) {
    missing.push("Delivery channel is unverified");
  }
  if (!request.legalScopeReviewed) {
    missing.push("Rights scope or exceptions not yet approved");
  }
  if (!request.legalDeadlineReviewed) {
    missing.push("Statutory response deadline not reviewed");
  }
  if (request.parts.length === 0) {
    missing.push("No request parts to process");
  }

  for (const part of request.parts) {
    if (part.state === "not_started" ||
        part.state === "in_progress") {
      missing.push("Part unfinished: " + part.partReference);
    }
    if (part.state === "verified_complete" &&
        !part.verifiedResultReference) {
      missing.push("Missing evidence: " + part.partReference);
    }
    if (part.state === "exception_approved" &&
        (!part.approvedExceptionReference ||
         !part.reasonForUser)) {
      missing.push("Missing approved rationale: " + part.partReference);
    }
  }

  if (missing.length > 0) {
    return { ready: false, missing };
  }

  const fulfilled = request.parts.filter(
    part => part.state === "verified_complete"
  ).length;

  if (fulfilled === request.parts.length) {
    return { ready: true, outcome: "fulfilled" };
  }
  if (fulfilled === 0) {
    return { ready: true, outcome: "not_actioned" };
  }
  return { ready: true, outcome: "partial" };
}

// Note:
// - Boolean "legalScopeReviewed" must be issued by a trusted workflow,
//   not an arbitrary flag toggled by users or staff.
// - "verified_complete" may be set only against real evidence.
// - Never expose internal audit references containing sensitive info.
// - This logic does not self-determine rights, exceptions, or legal deadlines.
// - Some cases require sending progress/extension notices before
//   final conclusions: never use this function to block those duties.
~~~

### 21.1. Distinguish “Ready for Final Outcome” from “Must Send Progress Update”

An unfinished request may still carry duties to update, send valid extension notices, or explain needed verification within set deadlines. Never use the function above to **block all communications to users** while parts are still running.

### 21.2. Identifiers and Data in Logs

When checking statuses:

- Use request IDs and task IDs instead of personal record contents.
- Never log request objects containing profile data or access tokens.
- Protect legal rationale details in appropriately permissioned stores.
- Separate user-facing messages from internal-only notes.
- Apply retention limits and access controls to audits.

### 21.3. Gate at the Right Place

Checking readiness before sending email does not replace authorization at **package-generation endpoints**, deletion systems, account-change APIs, or vendor permissions. Sensitive actions need runtime enforcement **at the point of execution**, not just inside Support UIs.

## 22. Service Levels and Accountability Metrics

### 22.1. Operational SLAs Differ from Statutory Deadlines

An organization may set internal SLAs, such as incident priority tiers or routing times. However:

- Internal SLAs **cannot extend** statutory deadlines.
- Statutory rules may vary by right type or situation.
- Requests arriving across multiple channels still require proper intake and handling, not only standard forms.
- Reassigning tickets or waiting on vendors does not automatically reset statutory clocks.

**Never hardcode a rigid day count in a runbook template and treat it as law for every person and country.**

### 22.2. Support Metrics

| Metric | Governance Value | Risk of Wrong Optimization |
| --- | --- | --- |
| Accurate rights request recognition rate | Reduces misses in regular chat/email | Turning every ticket into an unneeded DSR |
| Accurate owner routing rate | Cuts delays and ticket ping-pong | Routing without tracking outcomes |
| Clear scope/rationale explanation rate | Helps individuals understand and exercise rights | Using long boilerplate lacking basis |
| Verification and mis-send errors | Spots exposure or account-takeover risk | Demanding excess ID docs “to be safe” |
| Reopened request rate | Reveals poor outcome quality | Making reopening difficult for users |
| “Deleted yet still marketed to” reports | Spots promise-vs-engineering drift | Closing tickets without investigating flows |

### 22.3. Operations Metrics

| Metric | Meaning | Limit |
| --- | --- | --- |
| Data flows with verified owners and recipients | Live map coverage | Does not prove all processing is lawful |
| Reconciled retention/deletion job rate | Execution data control | Success code does not prove all copies erased |
| Over-broad access alerts | Spots misuse potential | Zero alerts does not mean zero risk |
| Pre-release privacy-reviewed changes | Adoption of Privacy by Design | A review checkbox does not guarantee quality |
| Uncatalogued SDKs/endpoints | Drift detected | Partial scans can miss many flows |
| Time to detect and contain wrong flows | Cuts ongoing harm | Does not undo prior exposure |
| Post-deletion data resurrection errors | Lifecycle quality | Do not count only user-reported errors |
| Vendor verification level | Sub-flow reliability | Vendor confirmation may not cover all recipients |

### 22.4. Metrics Must Be Interpreted Through Individual Rights

Closing many tickets daily is no achievement if requests are blindly denied. Turning off all logs to “cut data retention risk” can destroy investigation evidence and harm user rights. Balance **data minimization, provability, and governance duties**.

### 22.5. Status Tracking Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Triaged
    Triaged --> IdentityReview
    IdentityReview --> ScopeReview: Verified appropriately
    IdentityReview --> WaitingForRequester: Needs info
    WaitingForRequester --> IdentityReview: Replied
    ScopeReview --> Assigned: Scope defined
    ScopeReview --> ExpertReview: Needs exception decision
    ExpertReview --> Assigned: Approved scope exists
    Assigned --> Executing
    Executing --> Verification
    Verification --> Executing: Bug or copy found
    Verification --> ResponseReady: Grounded outcome
    ResponseReady --> ResponseSent
    ResponseSent --> Closed
    Closed --> Reopened: Wrong result found
    Reopened --> ExpertReview
~~~

This state model fits **rights requests**, unlike **incident** lifecycles requiring containment and separate notification workflows. Waiting-for-user or expert-review states do not automatically pause statutory deadlines.

## 23. Eight Practice Scenarios

### Scenario A — Support Demands OTP to “Verify”

A user reports login failure. The agent asks for a screenshot of an SMS OTP to verify the account. The user complies; shortly after, another party logs into the account.

**Analysis:** OTPs are authentication secrets meant strictly for the owner’s login flow; asking staff to collect them creates hijacking risk and breaks process. Identity verification does not permit collecting all auth secrets.

**Support must:** Stop requesting OTPs, guide via approved recovery workflows, notify Security if hijacking is suspected; avoid pasting OTPs into tickets.

**Operations must:** Check sessions and access, restrict/revoke per runbook, investigate trails as needed, and harden non-secret verification flows.

**Lesson:** **Verifying the right person** requires safe methods, never collecting login secrets.

### Scenario B — Marketing Off, Yet Emails Still Arrive

A customer declines newsletters in the app. Support sees the flag flipped and replies “all marketing stopped.” An older batch keeps feeding the list to the email provider.

**Analysis:** UI state and runtime flows diverged; affects individual choice and purpose-bound processing duties.

**Support:** Intake as an unexecuted choice/right report; never ask the user to toggle the switch back on.

**Operations:** Inspect batches, queues, retries, vendors, and separate sending purposes; update conditions and verify.

**Privacy/Product:** Assess processing basis and obligations arising from sent emails.

**Lesson:** **A single flag in an account profile does not prove the entire ecosystem stopped.**

### Scenario C — Engineer Exports Production Data to Vendor

A software vendor asks Ops for a full production database copy to diagnose a bug. An engineer has dump privileges and plans to share via a public link expiring in one week.

**Analysis:** Technical export rights do not authorize sharing with vendors. Examine necessity, contracts, roles, recipients, purpose, processing locations, and user impact.

**Operations:** Find synthetic/reduced data sufficient to reproduce; never send dumps outside approved workflows; bound access and retention when truly needed.

**Privacy/Legal/Security:** Assess processing conditions, contracts, channels, and risks.

**Support:** Never ask customers to send extra private info “to build a test set” unnecessarily.

**Lesson:** **Technical capability** is not **authority to act**.

### Scenario D — Account Closed, Yet CRM Keeps Profile

A user requests account closure and erasure of eligible data. Login is blocked in the UI, yet the CRM still retains address, support history, and marketing flags.

**Analysis:** Closing an account does not equal erasing data. Determine remaining purposes, exceptions, rights scope, and copies.

**Support:** Never reply “everything deleted” because login closed; separate account closure from data disposition.

**Operations:** Trace CRM, vendors, caches, logs, and retention, prevent resurrection; deliver verification evidence.

**Privacy:** Approve delete/keep scope and response wording.

**Lesson:** Privacy protection must be **accurate across the lifecycle**, not just account status toggles.

### Scenario E — Data Exposure Classified as a UI Glitch

A customer sends a screenshot showing another person’s orders. The ticket is tagged “UI glitch” and queued for next week’s shift. Meanwhile, many other accounts can still view others’ data.

**Analysis:** Cross-user data access signals must be triaged and escalated by risk without waiting to determine whether the cause is CSS or API.

**Support:** Report to Security/incident channel per runbook without broadcasting screenshots broadly.

**Operations:** Inspect authorization, caches, sessions, blast radius, and halt wrong flows; preserve evidence.

**Privacy/Legal:** Review obligations and stakeholder notifications if needed.

**Lesson:** **Accurate triage** cuts harm for many people, even though Support does not run technical forensics.

### Scenario F — Support Agent Looks Up an Acquaintance

An employee holds CRM read rights for work and uses them to inspect an acquaintance’s purchase history without a ticket or support purpose.

**Analysis:** System access does not authorize personal use; this constitutes unauthorized access and a privacy/security issue.

**Operations/Security:** Monitor need-based access, narrow permissions, evaluate the event, protect audits.

**Support management:** Train on valid purposes, handle violations under policies and applicable obligations, avoid browsing extra data while investigating for Security.

**Privacy/Legal:** Assess individual impact and related obligations.

**Lesson:** **Need-to-know** requires policy, authorization, and behavioral controls together.

### Scenario G — Chatbot Gives Wrong Retention Answer

A user asks how long support data is kept. A chatbot pulls an outdated article and replies “all tickets are deleted after 30 days”; in reality some ticket categories have different schedules and a vendor keeps copies.

**Analysis:** Doc-vs-operations drift prevents individuals from understanding data lifecycles. Chatbot text cannot stand as proof of real retention.

**Support:** Escalate the inquiry and correct the response using verified info.

**Operations/Vendor owner:** Inspect schedules across sources, configs, and contracts.

**Privacy/Content owner:** Update notices and KB, evaluate change-disclosure duties.

**Lesson:** **Support knowledge must stay synced with live ops configs**, never making unevidenced promises.

### Scenario H — Subprocessor Adds a New Access Region

The CRM announces adding a support team in another region with access to certain customer fields. Product says no action is needed because “there is no new feature.”

**Analysis:** Even with unchanged UI, access locations and processing chains change; evaluate roles, contracts, data transfer conditions, field scope, and permissions.

**Operations:** Inspect remote support permissions, live data, and regional configs.

**Vendor owner/Privacy/Legal:** Review subprocessor terms, transparency disclosures, and data transfers as applicable.

**Support:** Update recipient explanations once accurate conclusions exist.

**Lesson:** Vendor changes can create **new privacy risks** without touching product screens.

## 24. Decision Check: Who Does What in Hard Situations?

| Issue | Must Not Be Left Solely To | Requires Coordination Among |
| --- | --- | --- |
| Denying deletion due to retention duty | Frontline Support | Privacy/Legal, data owners, Ops supplying evidence |
| Granting emergency production access | Any engineer self-granting | Authorized owner, Security/Ops, proper audit |
| Disclosing a data incident publicly | Ticket-handling agent | Incident command, Security, Privacy/Legal, Comms per charter |
| Sending production data to a vendor | Anyone with an export button | Contract owner, Privacy/Legal, Security, Ops |
| Changing profile visibility to public by default | Frontend team alone | Product, Privacy, Ops, Engineering/Security |
| Deleting data in backups | Support promising immediately | Data owner, Ops/backup team, Privacy/Legal |
| Answering requests from state authorities | Helpdesk guessing from email | Legal/compliance focal point and Security when needed |
| Enabling AI to read support tickets | Chatbot manager alone | Business owner, Privacy/Legal, Security, Ops/Vendor |
| Publishing rights response deadlines | Optional email template writer | Legal/privacy leads under applicable law |

### 24.1. What When One Person Holds Multiple Roles?

In small teams, one person might be both support engineer and service admin. Key practices:

- Define when actions fall under **routine permissions**.
- Define when **separate approval** or specialist advice is required.
- Define when a second reviewer or tamper-resistant log is needed.
- Assign backups when the authorized person is absent.

You cannot always separate humans, yet you can separate **decision, execution, evidence, and checking steps** proportional to risk.

## 25. Requests From Third Parties, Authorities, and Representatives

### 25.1. Not Every Request Comes From the Account Owner

Support or Operations may receive data disclosure requests from:

- Family members or guardians.
- Authorized legal representatives.
- Enterprises using the service for employees.
- Vendors handling an incident.
- State agencies, law enforcement, or investigative bodies.
- Litigants or organizations demanding evidence.

Each case requires assessing **standing, authority, basis, scope, disclosure conditions, and notice/restriction duties** under applicable law and contracts. Never assume someone knowing a phone number or claiming family ties holds rights to read all data.

### 25.2. Rules for Frontline Support

1. Identify external requests as distinct from routine support tickets.
2. Never confirm or disclose sensitive data prior to proper authority verification.
3. Never open suspicious attachments or forward data to external emails outside approved channels.
4. Record timestamp, channel, requesting entity, and requested scope minimally.
5. Route to Privacy/Legal/Security or designated focal points.
6. Never promise disclosure, denial, or notifying the targeted individual before proper legal conclusions exist.

### 25.3. Rules for Operations

Ops may assist in locating sources, preserving records, scoping data, or preparing packages within decided bounds. **Never export full data based on an email bearing an agency name or an unverified stamped document.** Validating authenticity and legal scope must follow authorized workflows.

### 25.4. Handling Urgent Requests

Life-safety threats may follow dedicated emergency channels under law and policy, yet “emergency” **is not a blanket excuse for any staff member to publish data**. Require authority checks, designated approvers, timestamps, and audit trails; restrict disclosed data strictly to needed scope.

## 26. Per-Shift and Per-Change Operational Checklists

### 26.1. Support Checklist

| Question | Sign of Readiness |
| --- | --- |
| Do I recognize rights requests in customers’ natural phrasing? | Classified, assigned ID, and routed properly |
| Do I know when to verify identity/authority? | Risk-appropriate methods, never asking OTPs/passwords |
| Am I viewing only fields needed for the ticket? | Duty-bound permissions and viewing |
| Do I avoid copying excess data into notes and chats? | Use reference IDs or minimal summaries |
| Can I spot mis-sharing or cross-access incidents? | Urgent reporting channel exists and is used when needed |
| Do I distinguish receipt confirmation from final decisions? | Replies reflect real current status |
| Does every request part have an outcome and owner? | No partial closures |
| Do I know what remains unverified? | Never promise global deletion/stoppage without proof |
| When denying a part, is there an approved basis? | Never just say “per company policy” |
| Did I check the right recipient before sending results? | Matching channel and authority |
| Are timelines, next steps, and appeal channels included as needed? | Replies align with applicable law |
| If a customer reports “still not working,” do I reopen properly? | Handled, not blocked |
| Is the guide version I use current? | Clear owner, verification date, KB bug path |

### 26.2. Operations Checklist

| Question | Evidence or Action |
| --- | --- |
| Are system maps and personal data flows current? | Data catalog, sources, sinks, purposes, and owners |
| Do APIs/SDKs/jobs send strictly needed fields? | Contracts, payload tests, runtime inspections |
| Do user choices propagate to downstream services? | Pre/post choice/withdrawal tests, queues/vendors |
| Is least privilege enforced by role and tenant? | IAM, cross-access tests, audits |
| Are vendor and staff grant/revoke lifecycles active? | Access records, expiry, and reviews |
| Are unauthorized bulk exports blocked? | Export rights, monitoring, approvals where needed |
| Do logs, backups, caches, and temp files have fitting retention? | Configs and lifecycle tests |
| Are deletion commands reconciled across relevant stores? | Per-step statuses, retry and backup checks |
| Is post-deletion resurrection prevented? | Restore/sync tests and anti-recreation rules |
| Are vendor/SDK/subprocessor changes reviewed? | Change control records and test results |
| Can we trace which recipients received which data? | Flow catalogs and appropriate evidence |
| Do alerting channels and data incident runbooks exist? | Runbooks and drills |
| Are unapproved flows flagged/blocked pre-rollout? | Feature flags, policy gates, owner reviews |
| Is sufficient evidence kept for Support to reply accurately? | Technical outcomes and verified statuses |
| Is data minimized inside monitoring and support tools? | Field filters, log protection, and audits |

### 26.3. Checks Before Sending “Completed” Confirmation

**Baseline conditions to check:**

1. Request scope was decided per workflow.
2. Execution outcomes exist for each relevant source and recipient.
3. Open errors/exceptions/items are clearly documented.
4. Other systems are not regenerating halted processing.
5. Reply text asserts only what is evidenced.
6. Response channel is verified.
7. Statutory timelines and information duties are reviewed.

**If evidence is incomplete, never mark fully completed.** Send progress updates or notices as required while finishing remaining parts.

### 26.4. End-of-Shift Handover Checks

A short checklist prevents dropped accountability across shifts:

- Which rights requests approach statutory deadlines?
- Which incidents or data reports remain unverified?
- Which deletion/retention jobs failed with improper processing ongoing?
- Which vendors have not confirmed?
- Which emergency permissions need revocation?
- Which changes have unfinished privacy conditions?
- Which replied tickets have users reporting persistent bugs?
- Who takes handover and which info must be protected during handoff?

Never use shift handover sheets to dump customer lists and sensitive details. Reference IDs, statuses, priorities, deadlines, and links to permissioned sources suffice.

## 27. Common Misconceptions

**“Privacy is Legal’s job; Support doesn’t need to know.”** False. Support spots requests, communicates with individuals, and is often first to receive incident signals.

**“Operations just keeps uptime; privacy isn’t involved.”** Wrong. Access control, deletion jobs, logs, SDKs, backups, and vendors all depend on Operations.

**“Staff with read access can use data for any purpose.”** Technical permission never creates valid purpose or work need.

**“Customer wants help so we can demand full ID documents.”** Verify and collect proportionally under appropriate law and workflow.

**“Asking for OTP guarantees strong verification.”** Collecting customer OTPs creates hijacking risk; use properly designed authentication.

**“Closing tickets within SLA equals fulfilling rights.”** No. Outcomes must match scope, evidence, and statutory replies.

**“One successful DELETE means all data is gone.”** Queues, caches, backups, vendor copies, and derived data may remain.

**“Vendor bugs aren’t our responsibility.”** Check roles/contracts and coordination duties; never disclaim duty merely because data sits externally.

**“Encrypted records need no read access control.”** Actors holding decryption keys or running services can still view, use, or share data.

**“AI tools can always read tickets since they only draft text.”** Inspect where data actually goes, purpose, retention, and processing conditions.

**“A UI display bug isn’t a data incident.”** Showing someone else’s profile may reflect broken authorization; triage and escalate properly.

**“Policy updated, so SDK can emit new data immediately.”** Notices alone do not satisfy processing or pre-activation choice conditions.

**“No logs means nobody accessed it.”** Monitoring may be missing; conclusions must reflect uncertainty.

**“Saving more screenshots and data in tickets helps investigation.”** Excess copying multiplies exposure, access, and retention burdens.

**“Same corporate group or longtime vendor needs no role check.”** Still verify purpose, recipients, permissions, and conditions per activity.

**“One agent can propose, self-approve, run, and close sensitive requests.”** High-risk steps need separation and safeguards even when small teams share roles.

**“Not found in one table means data doesn’t exist.”** Check sources, analytics, logs, backups, and vendors within fitting scope.

**“Denying everything is safest.”** Wrongful denial infringes individual rights; aim to fulfill valid parts grounded in basis while protecting others.

**“Incident notifications are Support’s call.”** Obligations, recipients, and deadlines require evaluation under law and specialist procedures.

**“Good privacy just means zero security breaches.”** Over-broad, opaque, or choice-ignoring processing within design still causes harm.

## 28. Self-Check Questions and Exercises

### 28.1. Role Comprehension Questions

1. Why does an Ops engineer holding delete privileges lack authority to decide legal erasure scope?
2. How does Support differ from Operations in rights workflows? Name two distinct duties and two coordination points.
3. A user writes “don’t use my data for ads” without mentioning “right to object.” What must Support do?
4. Why verify identity proportionally to risk rather than automatically demanding ID photos and OTPs?
5. A profile is hidden in the UI yet remains at a vendor. Should Support reply “all data deleted”? Why?
6. When a customer sees someone else’s data, who must be notified internally and what must Support avoid concluding?
7. What evaluations are needed before sending a production dump to a vendor for debugging?
8. What differs between **vendor received command** and **vendor executed**?
9. Why is an admin browsing friends’ data still a privacy issue?
10. Retention ran on the primary source yet backups still hold data. What must Operations check before confirming results?
11. Why distinguish partial outcomes from full completion?
12. Which indicators show a minor technical tweak may need privacy review?
13. Why is fast ticket closure unusable as the sole rights-quality KPI?
14. When Support uses an AI chatbot, what information must never be pasted into unassessed tools?
15. Why must Privacy/Legal join evaluations of denial bases or incident notification duties where relevant?

### 28.2. Exercise A — Redesigning Deletion Workflows

**Hypothetical context:** A learning platform has an account DB, event store, support CRM, email provider, backups, and analytics warehouse. A customer requests data deletion and stopping marketing.

**Tasks:**

1. List immediate steps Support takes on intake.
2. Diagram request routing across Privacy/Legal, Ops, system owners, and vendors.
3. Identify data categories needing delete/retain scope assessment by purpose.
4. List signs proving sync jobs could resurrect data.
5. Build a partial-outcome table: executed, awaiting confirmation, exception needing review.
6. Draft two replies: receipt confirmation and partial outcome without promising global deletion without evidence.

**Passing criteria:** Distinguishes legal from technical decisions, checks multiple stores, sets timelines and owners, puts no real personal data into exercise tables.

### 28.3. Exercise B — Responding to Accidental Sharing

**Hypothetical context:** A support agent emails a customer file to an external address. The recipient reports opening it yet promises to delete it.

**Tasks:**

1. List minimal facts Support must log before reporting the incident.
2. What containment or evidence-preservation actions can Ops/Security take?
3. Why does the recipient’s promise “will delete” fail to prove recall?
4. Who decides notification duties to individuals and authorities?
5. List two measures reducing mis-send likelihood and two reducing harm if it still occurs.
6. Draft the initial customer message without asserting uninvestigated facts.

**Passing criteria:** Prevents extra spread, protects evidence, escalates rightly, separates events from consequences.

### 28.4. Exercise C — RACI for a Small Team

**Hypothetical context:** A business has one combined engineer/ops person, two support agents, one product owner, one combined security/privacy lead, and a CRM vendor.

**Tasks:**

1. Build a RACI for rights intake, denial assessment, deletion execution, verification, reply delivery, and leak investigation.
2. Identify two points needing independent checking despite dual-hatting.
3. Propose handover when the owner is away.
4. Design minimal evidence avoiding storing raw sensitive data in tickets.
5. State when tasks must halt and route to specialist leads.

**Passing criteria:** Clear internal A, verification evidence, never conflating RACI with the organization’s statutory obligations.

### 28.5. Exercise D — AI in Support Systems

**Hypothetical context:** Support wants an external chatbot to summarize all chats and auto-reply to data deletion requests.

**Tasks:**

1. Inventory data entering the chatbot, recipients, and purposes.
2. Propose passing de-identified bug descriptions where appropriate.
3. Identify replies requiring authorized human approval.
4. Check where the vendor trains on or retains data.
5. Build a rollout gate and test suite preventing cross-account exposure.

**Passing criteria:** AI assists within clear bounds, makes no legal conclusions, opens no uncontrolled recipients.

### 28.6. Guiding Answers

No single org chart or RACI fits every enterprise. Strong answers demonstrate:

- **Right accountability:** Support intakes, verifies per workflow, communicates, and tracks; Ops executes and verifies; authorized roles decide scope, exceptions, and obligations.
- **Right data:** Access, export, and record only data needed for the activity.
- **Right sources:** Never overlook relevant APIs, SDKs, event buses, logs, caches, backups, CRMs, or vendors.
- **Right evidence:** Assert only verified facts; note unknowns explicitly.
- **Right timing:** Never invent statutory deadlines; never delay incident escalation or obligated notices.
- **Right lifecycle:** Enforce controls across changes, termination, restores, and deletion.
- **Privacy by Design mindset:** Minimize collection and access upfront; design rights/verification before requests or incidents arrive.

## Conclusion

**Operations and Support responsibilities** turn privacy commitments into **verifiable daily actions**. Support ensures individuals are heard, verified and guided safely, requests are logged accurately, routed to right owners, outcomes explained honestly, and anomalies escalated early. Operations keeps data flows, permissions, logs, copies, vendors, and execution jobs controlled, verifying requests take real effect across live systems.

Neither team works in isolation: both collaborate with business owners, engineering, security, and privacy/legal leads, separating **who decides, who does, who checks, and who replies**. When requests carry exceptions or incidents trigger notification duties, authorized parties evaluate under applicable law; never treat an error code, ticket state, or command exit code as the final word.

Practicing **Privacy by Design** in operations means accessing only needed data, curbing collection and sharing, honoring choices, protecting tickets and exports, watching retention/deletion and data resurrection risks, managing vendors, keeping proportional evidence, and upgrading workflows from real feedback. Thus, data subject rights are protected **throughout the personal data lifecycle**, not merely on policy pages or initial designs.
