# Data subject rights: evidence-based assurance of fulfilling data subject rights

## Learning objectives

After this lesson, learners can:

1. Explain **data subject rights** and their role in **privacy assurance**, rather than treating request intake as a mere administrative form.
2. Distinguish common right categories — **to be informed, access, rectification, erasure, restriction of processing, objection, consent withdrawal, data portability, and safeguards around automated decisions** — while determining applicability from actual obligations.
3. Design a **data subject request (DSR/DSAR)** workflow with intake, identity/authority verification, scoping, data discovery, exception evaluation, execution, and outcome verification.
4. Use **data inventory, data lineage, purpose, retention, and recipient lists** to identify all copies/processing paths to review, including apps, logs, backups, analytics, SaaS, and data processors.
5. Prevent **disclosing data to impersonators**, deleting wrong records, missing copies, incomplete responses, or retaining data past requirements.
6. Establish **control owners, decision rules, substantiated deadlines, evidence packages, testing, and audit trails** to prove rights are fulfilled properly within defined scope.
7. Measure request-handling quality, govern exceptions/residual risks, and continuously improve when systems, vendors, or regulations change.

Module **SECURITY_SECURITY_ASSURANCE** focuses on evidence-based assessment that systems meet security objectives, from risk analysis and requirements to security controls, testing, auditing, and finding remediation. In **Privacy assurance**, data subject rights represent a classic problem: **stipulating rights** is not enough, and **having a submission UI** is not enough. An organization must prove it received requests properly, identified the right data/subject, made substantiated decisions, and executed outcomes across relevant systems.

## 1. What are data subject rights?

A **data subject** is generally understood as the **individual to whom personal data relates**, per definitions and scope of applicable regulations. Data subject rights are legal entitlements or organizationally recognized commitments enabling individuals to **know, request, control, or object to certain forms of processing relating to them**, subject to conditions.

For example, a customer may request information about data being processed, fix an incorrect phone number, or seek review of erasing data no longer needed. However, transaction-related data may simultaneously carry **retention obligations, anti-fraud requirements, or rights of other individuals**; you cannot blindly delete everything just because someone clicks "Delete my data".

### 1.1. Common terminology

| Term | Meaning | Distinction to note |
|---|---|---|
| **Data subject** | Individual to whom personal data relates | Identity must be established per context and applicable rules |
| **Personal data** | Info that can relate to or help identify an individual per applicable definition | Not just names/ID numbers; IDs, behaviors, and metadata can qualify |
| **Controller / party deciding purpose and means** | Party responsible for determining purpose and means under the applicable legal model | Specific titles, duties, and relationships depend on law/contract |
| **Processor / party processing on behalf** | Party processing per role and valid instructions under the applicable model | Does not by default decide all erasure or disclosure requests unilaterally |
| **Data subject request (DSR)** | Request to exercise a data-related right | May include access, rectification, erasure, objection, or other rights |
| **DSAR (Data Subject Access Request)** | Typically specifically a **data access request** by the subject | Avoid calling every privacy request a DSAR when accurate classification is needed |
| **Privacy notice** | Information provided by an organization on processing and corresponding rights | Publishing a notice does not prove rights workflows operate |
| **Data inventory / lineage** | Map of datasets, storage locations, copies, sources, and targets | An input to find the right data; does not prove a request was handled |
| **Evidence of fulfillment** | Proof of decisions and actions fulfilling requests | Must show right person, right scope, outcomes, and limitations |

**Privacy is not entirely identical to information security.** Protecting confidentiality, integrity, and availability is a vital prerequisite, yet privacy assurance must also evaluate **purpose, transparency, appropriateness of use, lifecycle management, and rights executability**.

### 1.2. Why is this a security assurance issue?

Handling a data request can introduce new security risks:

- **Spoofed access requests** can become a vector to exfiltrate a victim's entire transaction history.
- **Spoofed erasure requests** can destroy data and investigative capability.
- **Rectification requests** can alter payment details or business outcomes.
- **Export files delivered to subjects** may sit in public buckets or unbounded download links.
- **Responses assembled from multiple systems** may accidentally include others' data, secrets, access tokens, or protected investigative info.
- **Deleting from the primary system without handling copies** can lead the organization to make false assurances.

Thus, workflows must be protected by **authentication/identity verification, authorization, least privilege, cross-checks where needed, audit logs, and targeted testing**.

## 2. Scope of rights: do not turn examples into universal obligations

Legal systems and agreements may specify **different rights, conditions, exceptions, deadlines, and responsibilities**. The descriptions below serve as a **conceptual map for control design**, not legal advice or a conclusion that all rights apply uniformly in every country.

For a specific system, authorized privacy/legal/compliance functions must determine:

1. Which regulations apply by **location, subject type, processing purpose, accountable party, and specific activity**.
2. Which rights the organization is obligated to fulfill or has committed to provide.
3. Conditions for exercise, valid exceptions, identification/representation rules, **deadline** calculation rules, and notification mechanisms.
4. Responsibilities of controllers, processors, vendors, and data recipients.
5. Methods for preserving evidence, handling disputes, and case closure criteria.

### 2.1. Map of common right categories

| Right category | Typical purpose | What to check before executing |
|---|---|---|
| **Right to be informed / transparency** | Understand how and why the organization processes data | Notice matches active operations, exact version, accessible; statutory notification cases |
| **Access / know processed data** | Receive info or copies of data relating to oneself within right scope | Identity, data scope, others' data, ability to redact necessary info |
| **Rectification / supplementation** | Correct inaccurate or incomplete data | Authoritative data source, edit proof, fraud risk, derived copies |
| **Erasure** | Remove data under appropriate conditions | Retention duties, legal holds, disputes, multi-subject data, backups/restore |
| **Restriction of processing** | Temporarily pause or limit certain uses of data | Which processing remains allowed, state and enforcement mechanisms downstream |
| **Objection to certain processing** | Request stopping specific uses under applicable bases | Purpose and processing basis, approved decision, appropriate exceptions |
| **Withdrawal of consent** | Stop consent-based processing under applicable conditions | Which activities rely on consent, future effect, processing under other bases |
| **Data portability** | Receive/transfer data in a prescribed format/channel when eligible | Eligible scope and sources, format, transfer security, subject/recipient |
| **Rights regarding automated decisions** | Request info, review, or human intervention for certain decisions | Decision-making system, right conditions, explainability, and review workflow |
| **Complaint / recourse** | Ask the organization or competent authority to review an issue | Intake channels, accountable handler, and properly empowered workflow |

**Do not equate:**

- **Withdrawing consent** does not necessarily equal **erasing all data**; processing under other valid bases or retention duties may remain.
- **Right of access** does not automatically entitle receiving all internal logs, others' data, or unrelated secrets; determine scope and limits per applicable basis.
- **Portability** does not necessarily cover all inferred/derived data and is not always executed in the same format.
- **Erasure** does not always mean instant physical deletion across every copy, particularly backups and mandatory records; clarify actual outcomes and limitations.

### 2.2. Rights matrix by processing activity

An organization should build its own matrix, e.g.:

| Activity | Data types | Identified purpose and basis | Rights to evaluate | Decision-maker |
|---|---|---|---|---|
| Account creation | Email, contact, account ID | Provide account | Access, rectification, erasure per conditions | Account privacy owner |
| Payment transactions | Orders, recipient, evidence | Execute and reconcile transactions | Access, rectification, and other rights per obligations | Payments data owner + privacy/legal |
| Marketing alerts | Channels and contact preferences | Permitted communications | Consent withdrawal/preference change/objection where applicable | Marketing/privacy owner |
| Fraud detection | Events, fingerprints, audit metadata | Account protection and anti-abuse | Conditional rights with evaluated exceptions | Fraud/security + privacy/legal |
| Analytics reports | Derived datasets | Purpose-driven analytics | Access, objection, erasure/restriction case-by-case | Analytics data owner |
| Support tickets | Conversations and attachments | Resolve service requests | Access, rectification/erasure if appropriate | Support data owner |

**This is a governance exercise**, not a finished legal decision table. The privacy team must also confirm **non-applicability**, exceptions, links between shared data, and disclosure limits.

## 3. Risk model for the data subject rights workflow

Look at the workflow from both sides: **if a right is wrongly denied or mishandled**, what harm does the subject suffer; and **if fulfilled for an unauthorized party**, what data leak or loss can occur.

### 3.1. Scenarios requiring threat modeling

| Risk scenario | Potential weakness | Control to consider |
|---|---|---|
| Impersonator submits an access request | Checking only email typed in a form | Risk-based subject/representative verification, deliver via verified channel |
| Users sharing a name get cross-matched | Searching by name or old email without matching | Identity resolution, unique subject IDs, false-match checks |
| Export contains another tenant's records | Queries lacking tenant/object authorization | Server-side filtering, cross-tenant tests, independent review for high risk |
| Erasure executed on the wrong person | Weak verification; job receives wrong ID | Authorization and target controls, dry-runs, confirmation/review |
| Request forgotten past deadline | Manual inbox, no owner/deadline | Case workflow, reminders/escalation, monitoring |
| Primary DB deleted while copies remain | Missing data inventory/lineage | Cross-system orchestration, reconciliation, vendor follow-up |
| Organization deletes records required to be kept | Retention/legal hold rules unchecked | Decision engine with authorized review and approval |
| Consent withdrawn yet marketing keeps sending | Downstream never received preference | Propagation, suppression, end-to-end tests |
| Staff loads full sensitive data into tickets | Evidence workflow lacks data minimization | Least privilege, encrypted workspace, secure delivery |
| Vendor never confirms handling the request | No contract/process owner | Processor coordination, SLA per obligations, evidence |
| Workflow reports "completed" despite job failure | Trusting HTTP 200 or ticket closure | Expected/actual, source-state verification, and retry/escalation |
| Admin self-approves and deletes evidence | Missing separation of duties | Access restrictions, audit integrity, independent checks |

### 3.2. Security and privacy invariants

A sound DSR workflow typically maintains invariants such as:

```text
For a request concerning subject S:
  request.targetSubject == verifiedSubjectOrAuthorizedRepresentation
  searchScope does not exceed permitted data objects and purpose
  discloseData occurs only when permissions and receiving channel are verified
  action relies on rules/exceptions defined for specific data
  every required downstream location has verifiable disposition
  closedCase has clear decision, status, timestamp, and limitations
```

Not every request must be **fully granted**. Outcomes may be full fulfillment, partial fulfillment, substantiated refusal, or awaiting additional info where permitted. **Accuracy of decisions and communications** matters more than auto-approval rates.

## 4. Data inventory is the foundation of fulfilling rights

Without knowing where data relating to an individual resides, an organization struggles to prove it found enough, fixed enough, or erased enough.

### 4.1. Example data flow map

```mermaid
flowchart LR
    S["Subject / representative"] --> P["Privacy request portal"]
    P --> C["Case management<br/>and identity verification"]
    C --> I["Identity / account mapping"]
    C --> D["Data inventory and lineage"]
    D --> A["Customer API + DB"]
    D --> O["Order/Payment DB"]
    D --> L["Audit logs + support tickets"]
    D --> W["Analytics + export files"]
    D --> B["Backup/DR catalog"]
    D --> V["Vendor processors"]
    A --> E["Reconciliation + evidence"]
    O --> E
    L --> E
    W --> E
    B --> E
    V --> E
    E --> R["Privacy/legal decision +<br/>secure response"]
    R --> S
```

Data inventory must store at least **logical dataset ID, physical locations, owners, purposes, retention, recipients, classification, and discovery source**; lineage must show **copies/derived data**. Never assume all data lives inside one Customer DB.

### 4.2. Commonly overlooked sources

| Source | Potentially relevant data | Questions when fulfilling rights |
|---|---|---|
| **Account/customer DB** | Core profile, linked identities | Are all aliases/IDs and historical changes tracked? |
| **Order/payment services** | Transactions and counterparty details | Does one person's right affect another's rights or retention duties? |
| **Support/helpdesk SaaS** | Tickets, emails, screenshots, chat transcripts | Does the vendor support scoped search/edit/delete and export? |
| **Logs/APM/traces** | IPs, device IDs, user IDs, error bodies, correlations | What personal data exists; are disclosure/retention limits valid? |
| **Warehouse/BI/search index** | Derived data and lookup copies | How do lineage, pseudonymization, and post-edit/delete propagation work? |
| **CSVs/exports/shared drives** | Manual downloads, shared reports | Who has access, link expiry, onward recipients? |
| **Queues/DLQs/replay storage** | Unprocessed events and payloads | How do old messages avoid re-inserting deleted data into DB? |
| **Caches/read replicas** | Performance copies | Are TTLs, invalidation, and access permissions consistent? |
| **Backups/snapshots** | Historical recovery data | Retention, restore guards, practical selective erasure capability? |
| **Vendors/partners** | Data transferred outside the system | Who sends requests, who confirms, contractual scope/evidence? |
| **Test/staging/incident artifacts** | Production data copied for testing/investigation | Documented with separate permissions or missing from inventory? |

### 4.3. Matching subjects to data

An individual may have:

- Multiple account IDs, changed emails/phones, or re-registrations.
- Data created prior to linking a new account.
- Records as **buyer, recipient, support agent, or company representative**.
- Transactions containing **another person's data** as well.
- Data pseudonymized, aggregated, or stored in systems using different IDs.

**Identity resolution** must determine which records **truly fall within subject S's scope**, recording both exact matches and uncertain cases. **Finding nothing under one email does not prove the person has no data in the system.**

Searching broadly by name easily yields **false positives**; searching only by current login ID easily yields **false negatives**. Combine authoritative sources, linking history, business rules, and controlled manual checks.

## 5. End-to-end DSR/DSAR handling workflow

An assurable workflow specifies **inputs, states, decision points, owners, obligation-based deadlines, and per-step evidence**.

### 5.1. Workflow overview

```mermaid
flowchart TD
    A["Receive request +<br/>create case ID"] --> B["Classify right,<br/>determine basis/deadline"]
    B --> C{"Subject or representative<br/>sufficiently verified?"}
    C -- "No" --> D["Request minimal info<br/>via secure channel / escalation"]
    D --> C
    C -- "Yes" --> E["Determine scope, identity mapping,<br/>datasets, and downstream"]
    E --> F["Gather/verify outcomes<br/>per source"]
    F --> G{"Retention duties,<br/>exceptions, or conflicting rights?"}
    G -- "Yes / unclear" --> H["Privacy/legal review,<br/>substantiated decision"]
    G -- "No" --> I["Execute appropriate action"]
    H --> I
    I --> J["Reconcile actual vs expected,<br/>vendors, and copies"]
    J --> K{"Sufficient evidence<br/>to close case?"}
    K -- "No" --> L["Finding/retry/escalation<br/>and hold case appropriately"]
    L --> J
    K -- "Yes" --> M["Respond via verified channel,<br/>store minimal evidence"]
```

### 5.2. Step 1 — Intake and registration

Inputs may arrive via portal, email, paper, support channels, or authorized representatives. Organizations must define **how to recognize and route** requests so valid requests are not dropped merely for not using the most convenient form.

Initial case records should capture:

- **Case ID**, intake channel, timestamp, intake handler.
- Request content and **requested right types** (a single case may span multiple rights).
- Subject and minimal necessary contact details.
- Party asked to execute, systems, and context if known.
- **Applicable deadline rules**, clock triggers, and permitted exceptions per process.
- Initial status, accountable owner, and communication history.

**Never apply one fixed deadline to all requests.** Deadlines, day-counting methods, extension conditions, pauses, or extensions depend on regulations and actual circumstances; they must be determined by privacy/legal owners and configured verifiably.

### 5.3. Step 2 — Verifying subject and authority

The goal is ensuring **data is provided to or altered for the right authorized person**, while **not over-collecting ID documents** relative to risk and regulations.

Evaluate:

- Is the subject logged in via a **trusted authentication channel**? Does the account genuinely represent the right profile?
- For **high-impact** requests (exporting sensitive data, hard-to-reverse erasure, changing beneficiaries), what step-up verification is needed?
- Does a representative hold **valid authorization/relationship**, within right scope and still active?
- For minors or guardianship situations, which rules actually apply?
- Must communication channels and **response delivery channels** be verified separately when needed?
- How long is verification info retained and who may access it?

**Never send full data to "let the requester confirm if it's right" before verifying identity.** That turns verification into a data leak.

### 5.4. Step 3 — Scoping and right conditions

Distinguish:

1. **What is requested?** Access, rectification, erasure, consent withdrawal, objection, portability, info, or other rights.
2. **Whose data?** Individual, accounts, representative role, related others' data.
3. **Which data?** Logical datasets, time ranges, purposes, data flows, and copies.
4. **Who is accountable?** Controller/processor, business owner, vendors, relevant systems.
5. **Which rules apply?** Conditions, exceptions, deadlines, response methods.
6. **What outcome must be produced?** Info/copies, updates, halting processing, restriction, erasure actions, reasoned decisions.

Do not assume an individual asking to "delete everything" allows deleting **mandatory accounting records** or **audit evidence of an active investigation**. Equally, never use a generic "needed for business" excuse to reject an applicable right without evaluating the basis.

### 5.5. Step 4 — Locating data and gathering results

From data inventory and identity mapping:

- Generate a **search plan** by dataset/location/owner.
- Query or send requests to system teams **under least privilege**.
- Check **completeness and accuracy** of each source; record scanner permission errors or failed APIs.
- Join results using trusted IDs; separate data belonging to **requester, others, or shared data**.
- For access requests, evaluate **redaction and permitted disclosure scope**.
- For rectification/erasure/restriction, identify **all systems that must receive the decision and how to verify**.
- Record **source state, snapshot timestamp, versions, and evidence sources**.

Also define **empty-result paths**: which sources were checked, were right keys/schemas used, were there disconnects or permission errors. "No results" from a failing source cannot be treated as "no data".

### 5.6. Step 5 — Deciding fulfillment scope and exceptions

Authorized teams evaluate:

- Have conditions for the applicable right **been met**?
- Are there retention duties, legal holds, disputes, others' data, or cases needing limitation?
- Is there data under **other purposes/bases** still validly processed?
- Must **fields be masked or partial responses provided** rather than full disclosure?
- Are there obligations to **notify recipients or coordinate with processors**?
- Can it be solved via **authoritative source updates**, halting per-purpose processing, or other technical actions?

**Never let automated workflows "invent" legal exceptions** from keywords or data class labels. Store **decision records**, basis references, and authorized reviewers; when in doubt, escalate rather than silently denying or deleting.

### 5.7. Step 6 — Execution and reconciliation

A `DELETE` returning HTTP 200, a closed ticket, or an email sent to a vendor **does not prove completion**:

- For **access**, verify content matches the right subject, right scope, unauthorized data redacted, and delivered to right channel.
- For **rectification**, re-read from authoritative source, verify copies/analytics/recipients needing updates.
- For **erasure**, reconcile eligible sources/copies, handle retention and backup/replay per policy.
- For **consent withdrawal/objection**, verify purpose-related flows changed behavior, not just a UI flag.
- For **portability**, verify format, eligible data scope, transmission method, and recipient.
- For **information requests**, confirm notice/response content matches running operations and versions.

Record **expected vs. actual, which systems succeeded, which sources remain unverified, timestamps, owners, and action plans**.

### 5.8. Step 7 — Response and case closure

Close when:

1. Each part of the right/request has a **substantiated decision**.
2. Evidence shows **required in-scope actions** completed or incomplete statuses are validly handled.
3. Reviewer/approver sign-off matches risk level, especially for sensitive disclosures or large deletions.
4. Response uses a **verified channel with suitable protection**, stating outcomes and limits per requirements.
5. Minimal evidence stored, avoiding copying unnecessary raw personal data into tickets.
6. Ongoing tracking duties (vendors, backups, delayed deletions) retain **owners and triggers**, not vanishing after sending an email.

## 6. Identification, representative verification, and response channel security

### 6.1. Risk-based verification, avoiding two extremes

**Too weak:** Anyone knowing a victim's email can obtain their payment history file.

**Too excessive:** Forcing all users to email sensitive ID document photos for a minor typo fix inside an already authenticated account without clear justification.

Good design balances:

| Situation | Verification options to consider | Risks to handle |
|---|---|---|
| Logged-in user fixing low-risk info | Trusted session, reauth if policy requires | Hijacked session, editing others' data |
| User requesting sensitive profile copy | Account identity proof, dedicated delivery channel, step-up per risk | Disclosure to attacker |
| Unauthenticated email requester | Approved identity verification workflow | Spoofed email / compromised inbox |
| Representative requesting on behalf | Confirm representation authority, scope, validity, and recipient identity | Approval exceeding authority |
| Deleting corporate account with multiple employees | Verify subject and decision authority over relevant data | Deleting others' data or corporate assets |
| Requesting transfer to third party | Verify requester, recipient, and secure channel | Wrong destination, disclosing ineligible data |

**Account MFA** raises request confidence, yet does not prove a logged-in person holds rights to **receive another individual's data** or represent within scope; **authorization and business logic** are still needed.

### 6.2. Secure delivery — handing over results without leaking data

For data export files:

- Generate **only the eligible dataset**, applying redaction and sensitivity checks.
- Never leave files indefinitely in public buckets, ticket attachments, or widely shared folders.
- Use **verified delivery channels**, TLS, and suitable storage protection.
- For download links, apply **time limits, scope, downloader authentication, revocation, and audit** per risk.
- Handle surviving files after case closure, export store backups, and who may view files.
- Never include **access tokens, passwords, recovery codes, or secrets** in response packages without valid basis and safe mechanisms.
- Log evidence of **file ID, recipient/channel, timestamp, and status**, never storing raw data copies in monitoring logs.

### 6.3. Separating approval from execution in sensitive cases

**Separation of duties** can apply to sensitive access requests or large-scale erasures:

- Request handler gathers and prepares.
- Privacy reviewer defines scope/decisions.
- Operator or workflow executes under bounded permissions.
- Independent verifier confirms expected vs. actual when needed.

One person may wear multiple hats in small systems, yet must assess the risk of **self-retrieving data + self-approving + self-deleting evidence**, applying compensating controls where appropriate.

## 7. Executing each right category: technical differences

### 7.1. Access and copy provision

Workflows should:

1. Determine **what info/data is eligible** under applicable obligations.
2. Collect data from appropriate sources per **verified identity mapping**.
3. Separate data belonging to the subject, to **other people**, and shared data.
4. Review sensitive fields requiring **redaction or limitation** per basis.
5. Generate package in appropriate **format, readability, and receiving-channel protection**.
6. Record sources, periods, limitations, and decision evidence.

**An API returning 200 does not prove the package is complete, accurate, or free of third-party data.** Positive/negative tests, sampling/reviews, and source-list reconciliation are required.

### 7.2. Rectification

Suppose an individual reports an incorrect email or address. The system must:

- Verify request and **authoritative data source**.
- Determine which fields users can self-edit versus which require proof/review.
- Check business integrity: never allow changing **approved payout recipients** without triggering re-approval.
- Update the authoritative source, syncing to **search indices, caches, analytics, and vendors** if within scope and obligations.
- Preserve edit trails per policy without falsifying historical transaction outcomes.
- Re-check actual state; never stop at "ticket fixed".

**Rectifying** inaccurate data and **rewriting transaction history** are distinct goals. Some records must clearly preserve **original values, edits, and rationale**, rather than erasing critical audit trails.

### 7.3. Erasure

Erasure requests raise the most questions:

| Data layer | How to examine | Appropriate evidence |
|---|---|---|
| Primary DB | Which records are eligible; any retention/hold? | Deletion decision, job result, post-state check |
| Cache/search index | Invalidated/reindexed; are old copies readable? | Cache expiry/invalidation and query tests |
| Queue/DLQ/outbox | Could old events re-write deleted data? | Replay scenario tests, tombstone/processing guards |
| CSV/export | What sits in storage; are download links alive? | Storage scans, access/lifecycle tests |
| Analytics/warehouse | Can derived data/copies trace back to individuals? | Lineage review, cleanup/rebuild evidence |
| Support tickets | Do attachments hold data with different retention? | Ticket system response, rule/exception records |
| Vendor | Which recipients, what coordination duties? | Vendor requests/acknowledgments and contractual checks |
| Backup/DR | Selective deletion possible? Does restore bring data back? | Backup retention, restore procedures, re-apply deletion logic |
| Mandatory audit/records | Retention duty, integrity, or incident holds? | Decision/legal hold refs, access restrictions |

Never declare **"all copies completely deleted"** when deleting from backups is infeasible or vendor actions remain unverified. Where permitted, govern via **restricted access, retention until expiry, exclusion from normal operations, and post-restore handling**; however, validity of this approach must be evaluated by privacy/legal.

**Crypto-erasure** (destroying keys so encrypted data is unreadable) only works if **key scope, plaintext copies, backups, and recoverability** are properly controlled. Destroying a shared key can wipe data required to be kept; deleting keys in one region does not erase plaintext copies in another.

### 7.4. Restriction of processing

"Restriction" is not necessarily deletion. Depending on obligations, systems may need to **flag a restricted state**, bound permitted processing, and stop downstream from using data for restricted purposes.

Check:

- Restriction state applies to the **logical subject and each purpose**, not just one UI screen.
- Do APIs, batch jobs, warehouse queries, and vendors recognize the state?
- Are still-permitted operations accidentally blocked or bypassed?
- Is there a basis and workflow to **lift restriction** when conditions change?
- Are actions/violations of restriction logged and detected?

### 7.5. Objection and consent withdrawal

Two distinct scenarios:

- **Withdrawing consent:** Must stop consent-based activities within applicable scope after verifying the decision and conditions.
- **Objection:** Must assess the processing activity, basis, rights, and permitted exceptions under applicable regulations.

A suppression flag in Customer DB does not prove **marketing SaaS, scheduled emails, recommendation engines, or exports** updated. Run end-to-end tests like **no emails sent for halted activities** in test cases, alongside queued-message handling.

### 7.6. Portability / data receipt and transfer

When applicable:

1. Identify **eligible** dataset and prescribed format or transfer mechanism.
2. Verify subject and recipient if transferring directly.
3. Generate file with **consistent, machine-readable schema** where required, plus needed field docs.
4. Avoid accidentally putting third-party data or secrets into the export package.
5. Protect transit, link limits, audits, and file retention.
6. Record **actual delivery results** or reasons direct transfer is infeasible within regulatory bounds.

Never assume portability means access to system-wide admin APIs or demanding all internal inferred data without assessing right conditions.

### 7.7. Requirements regarding automated decisions

Depending on applicable rules, subjects may hold protections regarding certain automated decisions with defined impacts. Assurance must inspect:

- Which system makes decisions, purpose, impact type, and **model/rule owner**.
- Whether mechanisms exist to provide info, required explanations, or review per obligations.
- If **human review** is required, whether reviewers have authority, data, and real ability to alter decisions.
- Whether wrong input data can be corrected and how downstream reflects it.
- That review outcomes, final decisions, and security/others' rights limits are documented with basis.

A "Request human review" button does not prove **meaningful human evaluation** if the workflow automatically returns the same decision without accountable review.

## 8. Execution architecture: case orchestration, policy, and data actions

At microservice scale, establish clear orchestration instead of letting a portal call `DELETE` directly on every table.

### 8.1. Component responsibilities

| Component | Role | Required controls |
|---|---|---|
| **Request intake** | Receive requests, create IDs, channel context | Anti-spam/abuse, no data leaks |
| **Identity/authority verification** | Verify subject/representative | Risk-based checks, audits, anti-bypass |
| **Rights decision service/workflow** | Define applicable scope and conditions | Policy versions, privacy/legal review, exception handling |
| **Data inventory/identity graph** | Locate datasets/locations/aliases | Completeness, freshness, source trust |
| **System connectors** | Query/edit/delete/restrict at sources | Least privilege, scope filters, idempotency, and error handling |
| **Vendor coordination** | Controlled request/confirmation exchange | Contracts/scope, timeouts, audits, and escalation |
| **Reconciliation/verification** | Compare expected vs. actual and catch missed copies | Evidence, source statuses, failure path tests |
| **Secure response** | Prepare/deliver info or decisions | Redaction, recipient authz, link lifecycle, audits |
| **Case/audit store** | Store decisions, actions, and outcomes | SoD, least privilege, integrity, retention |

### 8.2. Request state machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VERIFYING
    VERIFYING --> SCOPING: verified authority/identity
    VERIFYING --> WAITING_FOR_INFORMATION: missing required info
    WAITING_FOR_INFORMATION --> VERIFYING: info supplemented
    SCOPING --> REVIEWING: sources located and rights scoped
    REVIEWING --> FULFILLING: execution decision made
    REVIEWING --> RESPONDING: substantiated refusal/limitation
    FULFILLING --> VERIFYING_OUTCOME: actions return results
    VERIFYING_OUTCOME --> FULFILLING: remaining sources/retries
    VERIFYING_OUTCOME --> RESPONDING: criteria met or valid disposition
    RESPONDING --> CLOSED: response and evidence sufficient
    CLOSED --> [*]
```

This is a conceptual diagram; real implementations need **escalated, deadline-at-risk, blocked, partially-fulfilled, withdrawn**, or other workflow states. Never let `CLOSED` merely reflect "workflow ended" while **vendors remain unverified or a system connector failed**.

### 8.3. Processing pseudocode with failure checks

```text
case = registerRequest(channel, requestMetadata)
assignOwnerAndDetermineApplicableDeadline(case)

subject = verifySubjectOrRepresentative(case)
if subject.notVerified:
    requestMinimumNecessaryProofOrEscalate(case)
    stopWithoutDisclosingOrChangingPersonalData()

decisionScope = privacyPolicyReview(
    case.requestedRights,
    subject,
    applicableRules,
    knownExceptions
)
plan = buildSearchPlan(dataInventory, subject.identifiers, decisionScope)

if plan.hasUnknownSources or plan.hasIncompleteInventory:
    recordCoverageGap(case, plan.unknownSources)
    escalateByRiskAndDeadline(case)

for source in plan.confirmedSources:
    result = executeAuthorizedSourceAction(
        case.id,
        subject,
        source,
        decisionScope,
        idempotencyKeyFor(case.id, source.id)
    )
    recordEvidenceMetadata(case, source, result)

    if result.isFailed or result.isUnverifiable:
        openFindingOrRetryUnderControlledPolicy(case, source)
    else:
        independentlyCheckExpectedVersusActual(case, source, result)

reviewAllSystemAndVendorDispositions(case)
if not hasSufficientBasisToConclude(case):
    doNotMarkFullyFulfilled()
    escalateIncompleteOrPartiallyFulfilledCase()
else:
    sendDecisionOrDataViaVerifiedSecureChannel(case)
    closeWithEvidenceAndExplicitLimitations(case)
```

**Note:** Pseudocode shows logical flow, not code cleared to connect to production. Irreversible operations like deleting/altering data require **strong basis, approval, and verification**; never "test real deletion" on customer accounts without authorization.

## 9. Example rights-handling policy configuration

The YAML sample below illustrates a **structured operational profile**, not automated legal config or a product standard schema. Fields guide decisions; all rules require organizational approval.

```yaml
privacyRightsProcedure:
  id: PROC-DSR-CUSTOMER-01
  version: "1.0"
  status: illustrative
  systemId: CUSTOMER-PAYMENTS-PLATFORM
  policyOwnerRole: Privacy Governance Lead
  systemOwnerRole: Customer Platform Owner
  dataOwnerRole: Customer Data Owner
  riskOwnerRole: Privacy Risk Owner

  scope:
    environments:
      - production
      - staging-containing-personal-data
    identityTypes:
      - customer
      - verified-representative
    rights:
      - access
      - rectification
      - erasure-where-applicable
      - processing-restriction-where-applicable
      - withdraw-consent-where-applicable
      - portability-where-applicable

  intake:
    createUniqueCaseId: true
    acceptedChannelsReference: DSR-CHANNELS-POLICY
    deadlineRuleReference: DSR-APPLICABLE-TIME-LIMITS
    notificationPolicyReference: DSR-COMMUNICATION-POLICY

  verification:
    requireSubjectOrRepresentativeVerification: true
    verificationMethodReference: DSR-IDENTITY-ASSURANCE
    privilegedDisclosureNeedsAdditionalReview: true
    minimizeVerificationData: true

  discovery:
    inventoryReference: CUSTOMER-DATA-INVENTORY
    subjectIdentityGraphReference: CUSTOMER-IDENTITY-MAPPING
    mustReview:
      - primary-account-database
      - payment-transactions
      - support-saas
      - analytics-and-exports
      - logs-and-backups
      - downstream-vendors
    onMissingSource: record-gap-and-escalate

  decision:
    applicableRightsAndExceptionsReference: APPROVED-PRIVACY-DECISION-MATRIX
    legalHoldCheckRequired: true
    thirdPartyDataReviewRequired: true
    logDecisionAndReasonReference: DSR-CASE-DECISION

  fulfillment:
    authorizedServiceIdentitiesOnly: true
    idempotentActions: true
    sourceResultVerification: true
    vendorAcknowledgementTracking: true
    deletionAfterRestoreReference: DSR-RESTORE-RECONCILIATION

  delivery:
    verifiedRecipientChannelOnly: true
    redactUnrelatedSensitiveData: true
    exportLinkLifecycleReference: DSR-SECURE-EXPORT-LIFECYCLE

  assurance:
    requiredTests:
      - DSR-IMPERSONATION-REJECTED
      - DSR-CROSS-TENANT-EXPORT-REJECTED
      - DSR-INCOMPLETE-SOURCE-NOT-PASS
      - DSR-LEGAL-HOLD-DECISION
      - DSR-DOWNSTREAM-CONSENT-PROPAGATION
      - DSR-RESTORE-REPLAY-PROTECTION
      - DSR-VENDOR-EVIDENCE-TRACKING
    evidencePackageReference: DSR-CASE-EVIDENCE
    reviewTriggers:
      - New data source or vendor
      - Change to retention or legal requirements
      - New identity or authorization workflow
      - Failed request, breach, or audit finding
```

Putting this template into operation requires **rules confirmed by privacy/legal expertise** and tested execution systems. A line `sourceResultVerification: true` does not prove verification occurred; it states **the mechanism and evidence must exist**.

### 9.1. Record of a case

| Field | Proves |
|---|---|
| `caseId` and `requestType` | Identification and request classification |
| `receivedAt`, `deadlineRuleId`, `dueAt` | Deadline management per confirmed conditions |
| `subjectReference` / `representativeAuthorityRef` | Subject and authority, without necessarily storing raw ID docs |
| `verificationLevelAndTime` | Verified via suitable method, and when |
| `dataSearchPlanId` / `inventoryVersion` | Which sources and copies were searched, per which inventory |
| `decisionId` / `reasonCode` | How right/exception conditions were evaluated |
| `sourceDispositions` | Per-system outcome: executed, validly retained, failed, unknown |
| `vendorAcknowledgments` | Which recipients provided appropriate confirmations |
| `responseDeliveryRef` | Delivery channel, scope, timestamp, and outcome |
| `findings` / `exceptions` / `retestRefs` | Gaps and how they are governed |
| `closedAt` / `closureReviewer` | Closure basis and accountability |

Case records need **read-access protection and retention limits**. Do not turn DSR case management into a **central repository of sensitive PII copies** when the system only needs references to verified outcomes.

## 10. Exceptions, retention, legal holds, and others' rights

### 10.1. Resolving conflicts without arbitrary refusals

An erasure request may conflict with:

- Records required to be kept under **actually applicable obligations or conditions**.
- Data under substantiated **legal hold, dispute, or investigation**.
- **Rights of others** in contracts, transactions, or conversations.
- **Transaction ledger integrity**, reconciliation capability, and security evidence needing bounded retention.
- Technical realities of backups or multi-subject data stores requiring valid handling measures.

Authorized privacy/legal teams must evaluate **what is deleted, what stays, on what basis, and for how long**, avoiding unbounded exception lists. In some cases, **restricting access or halting non-essential uses** applies instead of deleting mandatory records.

### 10.2. Separating legal decisions from technical operations

| Component | Who determines? | Evidence |
|---|---|---|
| Is the right exercisable in this situation? | Privacy/legal owner per authority | Decision rule/version and case review |
| Which data is in scope? | Data/system owner with privacy | Search plan, inventory/identity mapping |
| Which data must be kept and for how long? | Data owner with retention/hold authority | Retention/hold decision and scope |
| Which action can be implemented? | Control/engineering owner | Technical design, runbooks, limitations |
| Was it executed properly? | Operator + independent verifier per risk | Expected/actual state, reconciliation, and tests |
| Sufficient basis to respond/close? | Delegated case owner/reviewer | Approval, response record, unresolved limitations |

Technical teams blindly implementing `eraseAll=true` based on right names will violate legal/retention rules; conversely, paper "must erase" decisions without **execution and reconciliation** fail assurance goals too.

### 10.3. Backups and data resurrection

A record deleted from the primary DB can **reappear** when restoring an old backup or replaying queue events.

Designs to consider:

1. **Deletion ledger/tombstone** recording completed eligible erasure requests on active data, under its own mechanism and retention.
2. Restore workflows include a step to **re-apply deletion/restriction decisions** before opening restored data for normal use, where appropriate.
3. Backups have controlled permissions, retention, key access, and protections against arbitrary use.
4. Recovery tests in safe environments verify **deleted records do not reappear**.
5. When backups expire or delete per policy, lifecycle execution evidence exists.

Do not assume every regulation permits delaying backup erasure; assess against applicable obligations. Simultaneously, immediately erasing/overwriting backups may destroy recovery capability or breach retention duties—requiring authorized decisions and honest descriptions in responses.

## 11. Security controls protecting the rights-fulfillment workflow

### 11.1. Control matrix

| Illustrative Control ID | Objective | Implementation | Required evidence |
|---|---|---|---|
| **DSR-IDENT-01** | Do not fulfill for impersonators | Risk-based identity/authority verification | Negative tests, verification records, reviews |
| **DSR-SCOPE-02** | Do not miss data or mix subjects | Inventory + identity mapping + reconciliation | Dataset plans, source coverage, cross-tenant tests |
| **DSR-DECISION-03** | Decide rights/exceptions on sound basis | Approved decision matrix and reviewers | Decision versions, rationale, legal hold checks |
| **DSR-ACCESS-04** | Do not leak others' data in responses | Per-subject authz, redaction, and secure delivery | Export previews/reviews, disclosure tests, link audits |
| **DSR-CHANGE-05** | Edit/delete exact records without breaking business logic | Version checks, authorized actions, controlled changes | Transaction results, post-state, negative tests |
| **DSR-PROPAGATE-06** | Downstream applies needed decisions | Connector/vendor coordination, retries, and confirmations | Source dispositions, vendor acknowledgments, retests |
| **DSR-RETENTION-07** | Retain/delete per conditions, prevent resurrection | Hold/retention logic, restore/replay safeguards | Decisions, lifecycle evidence, restore tests |
| **DSR-DEADLINE-08** | Requests not forgotten/unjustifiably overdue | Due-date workflow, reminders, escalation | Case timestamps, escalation events |
| **DSR-AUDIT-09** | Evidenced and protected against unauthorized alteration | Restricted case records, audit logs, SoD | Access reviews, log integrity tests, case audits |
| **DSR-HEALTH-10** | Detect failing connectors/vendors/logging | Health monitoring, retries, and failure alerts | Synthetic failure tests, alerts/tickets |

**Control IDs** are merely labels. Assurance must prove **design effectiveness**, controls **deployed in the right environment**, and **operating effectiveness** when real or authorized simulated cases run end-to-end.

### 11.2. Distinguishing assessment layers

| Assurance layer | Question | Typical evidence |
|---|---|---|
| **Design effectiveness** | Does the workflow protect the right rights, risks, and conditions? | Policies, risk mappings, DFDs, decision trees, process reviews |
| **Implementation** | Do portal, IAM, connectors, workflows, and vendor handoffs actually exist? | Deployments/configs, owners, integration inventory |
| **Operating effectiveness** | Were in-period cases handled within scope, basis, deadline, and outcome? | Case records, actual source states, deliveries, exceptions, retests |
| **Coverage/completeness** | Were all in-scope requests and data sources counted? | Intake channel reconciliation, data inventory/version, vendor population |
| **Evidence integrity** | Are decisions and actions traceable, safe from uncontrolled edits/deletes? | Audit access/configs, change history, reviewer independence |

A fully deployed web form **does not prove** staff receiving emailed requests convert them into cases; a `COMPLETED` workflow does not prove **third parties executed** or data was properly deleted.

## 12. Technical and business testing

### 12.1. Coordinated tests needed

1. **Intake coverage:** All in-scope channels recognized, assigned case IDs and conditional deadlines.
2. **Identity assurance:** Impersonation, email changes, invalid representatives, expired sessions, weak factors handled properly?
3. **Authorization:** Person A's request cannot read/edit/delete Person B's or another tenant's data.
4. **Search completeness:** One person with multiple IDs/aliases is found properly; connection failures are not logged as "no data".
5. **Access redaction:** Delivered files exclude secrets, others' personal data, or unpermitted fields.
6. **Rectification propagation:** Update authoritative source and check related caches/search/warehouses/recipients.
7. **Erasure/retention:** Eligible records deleted; mandatory data stays intact with access restricted per decision.
8. **Consent/restriction:** Downstream stops prohibited actions; queues and batches do not keep processing out of purpose.
9. **Vendor coordination:** Never close prematurely when processors fail to respond; record exceptions properly.
10. **Restore/replay:** Do not resurrect restricted data or purposes when restoring systems.
11. **Deadlines:** Pre-deadline alerts and escalation on blockers, per defined rules.
12. **Audit/health:** Case and connector events logged; missing logs or failing workflows detected.

### 12.2. Illustrative Gherkin

```gherkin
Feature: Data subject rights request assurance

  Scenario: An unverified person cannot receive another customer's data
    Given subject S1 has sensitive records in the customer system
    And requester R1 has not verified authority for S1
    When R1 requests a copy of S1's personal data
    Then the system must not disclose S1's records
    And the request remains in an appropriate verification state

  Scenario: The access export excludes unrelated persons
    Given a payment record refers to subject S2 and another individual S3
    And S2 has a verified, applicable access request
    When an export package is prepared for S2
    Then unrelated data must be reviewed and protected under policy
    And the export must contain only the information permitted for S2
    And the delivery channel must be verified

  Scenario: Missing vendor results cannot silently become success
    Given a verified request covers the customer DB and support SaaS
    And the support SaaS connector fails to return a reliable result
    When the case manager reviews completion
    Then the case must record an unresolved source disposition
    And the result must not be reported as fully verified
    And the responsible owner must be alerted

  Scenario: Erasure respects a valid retention decision
    Given subject S4 has a record subject to an applicable retention obligation
    And privacy review confirms the obligation and required restrictions
    When an erasure request for that record is processed
    Then the system must not destroy the record contrary to that decision
    And the response must reflect the authorized disposition

  Scenario: A restored system does not reintroduce eligible erased data
    Given subject S5 has an applicable completed erasure decision
    And a backup from before that erasure is restored in a safe test
    When the approved restore reconciliation runs
    Then the eligible deleted record must not reappear in normal use
    And the reconciliation result must be recorded

  Scenario: Withdrawal of consent reaches downstream marketing
    Given subject S6 has a verified withdrawal for a consent-based campaign
    When the withdrawal workflow completes
    Then the applicable marketing destinations must stop targeted processing
    And an end-to-end verification result must be retained

  Scenario: Deadline and decision remain auditable
    Given a request's deadline is calculated by an approved rule
    And a source fails before completion
    When the case reaches its escalation threshold
    Then the assigned owner must receive an alert
    And the case history must preserve the failure and follow-up
```

**Test scope:** Staging results with synthetic data help verify logic, yet concluding production effectiveness requires verifying corresponding **configs, data sources, versions, permissions, and live flows**. Never use real customer records unauthorized as test subjects.

### 12.3. Testing easily overlooked edge cases

| Situation | Expected behavior |
|---|---|
| Person changed email and holds two account IDs | Search resolves valid aliases without exposing namesake data |
| Representative's authority expires before delivery | Re-check authority appropriately before disclosure |
| Access-requested data includes others' info | Review/redact and record basis |
| Connector returns empty due to lost permissions | Mark unknown/degraded; never conclude "no data" |
| User withdraws consent after campaign scheduled | Downstream suppression handles unexecuted jobs |
| Deletion job retries or receives duplicate events | Idempotent; avoids deleting wrong targets or unwanted state flips |
| Data modified between preview and export | Version/snapshot control preventing TOCTOU |
| Legal hold applies to part of records | Process only eligible portion with clear decision |
| Export link sent to wrong email | Block/revoke fast, investigate disclosure, and save evidence |
| Vendor reports complete yet copies remain readable | Verify/open finding; never mark full PASS on generic statements |
| Old backup restored | Reconcile deletions/restrictions before serving data |
| Manual override workflow | Approvals, durations, logs, and post-audit |

## 13. Audit evidence and assurance conclusions

### 13.1. Traceability chain

```mermaid
flowchart TD
    O["Privacy obligation /<br/>data subject right"] --> R["Risk scenario and<br/>control objective"]
    R --> S["Requirement/decision matrix<br/>+ control owner"]
    S --> P["Case procedure, inventory,<br/>identity verification"]
    P --> X["Execution across systems,<br/>vendors, and retention"]
    X --> E["Case evidence, source states,<br/>responses, and timestamps"]
    E --> A{"Sufficient basis<br/>and coverage?"}
    A -- "No" --> F["Finding, risk decision,<br/>remediation + retest"]
    F --> P
    A -- "Yes" --> C["Assurance claim with scope<br/>and limitations"]
    C --> M["Continuous monitoring,<br/>changes, and reviews"]
    M --> O
```

### 13.2. Evidence record per case

An **evidence package** should hold:

1. Case ID, right type, date received, intake source, deadline rule, and status.
2. **Subject/representative verification record**, method and outcome, not sprawling ID photos.
3. **Policy/decision matrix version**, applicable rights, exceptions/retention/holds, and reviewer.
4. **Data inventory/version, search plan, and identity mapping** with confirmed scope.
5. **Searched data sources**: results, errors, scope, timestamps, and re-verifiable sources.
6. **Execution IDs**, executing human/machine identity, target record refs, expected/actual, and timestamps.
7. **Vendor dispositions, deadlines, acknowledgments**, and external limits.
8. **Reconciliation/retests**, open items, findings, and risk/exception decisions.
9. **Response/delivery evidence**: channel, verified recipient, timestamp, outcome; avoid storing unneeded sensitive contents.
10. Verifier and **closure rationale**, plus follow-ups for validly delayed copies.

Records must have their own access permissions and retention. If full personal data exports are attached to tickets readable by everyone, the rights-fulfillment workflow creates **a new leak point**.

### 13.3. Claim–Argument–Evidence–Limitations

Example of a responsible conclusion:

> **Claim:** During the assessment period, verified customer access requests against production Account Service and Payment Service were searched and responded to per applicable workflow, within verified scope.
>
> **Argument:** Workflow requires subject verification, inventory identifies two in-scope sources, connectors filter by verified subject ID, outputs are reviewed/redacted and delivered via secure channels.
>
> **Evidence:** Case sampling, identity verification records, inventory version, search logs, negative cross-subject tests, secure delivery records, and deadline checks.
>
> **Limitations:** Cannot conclude full data lifecycle because support SaaS and analytics vendor lack full data-search and fulfillment evidence; these gaps have findings, owners, and separate assessment plans.

Saying "**we have a download/delete data button**" does not substantiate multi-system effectiveness. Assurance asserts **only what evidence shows**, states unchecked areas, and manages risk on sound footing.

## 14. Role governance, authority, and third parties

### 14.1. Typical roles

| Role | Responsibilities |
|---|---|
| **Privacy governance/legal owner** | Define applicable rights, conditions, deadlines, decision rules, and exception handling |
| **Data/business owner** | Define purpose, data, value, retention, and exact scope |
| **System owner** | Ensure applications, data flows, sources, and downstream within scope |
| **Case manager/DSR coordinator** | Intake, deadline management, task routing, response, and substantiated closure |
| **Identity verification owner** | Design/verify requester and representative verification channels |
| **Application/data control owner** | Execute search, edit/delete/restrict, logs, and actual state reconciliation |
| **Vendor/processor manager** | Manage contractual obligations, request exchange, confirmations, and escalation |
| **Risk owner** | Assess risk from missing controls or backlogs, escalate decisions |
| **Security assurance/QA** | Evaluate design, testing, sampling, and verify evidence |
| **SOC/incident response** | Investigate impersonation, unauthorized disclosures, anomalous actions, or incidents |
| **Internal audit** | Independent evaluation of processes and records within assigned scope |

Never let an engineer with DB edit rights **unilaterally decide all privacy exceptions**. Privacy specialists decide **what can/cannot be done**; engineering proves **accurate execution** and practical risks; risk decisions belong to proper authority.

### 14.2. Illustrative RACI

RACI: **R** – Responsible, **A** – Accountable, **C** – Consulted, **I** – Informed.

| Activity | Privacy/legal owner | DSR case manager | Data/system owner | Engineering/control owner | Assurance |
|---|---|---|---|---|---|
| Determine applicable rights and deadlines | **A/R** | C | C | I | C |
| Intake, verify, open case | C | **A/R** | I | R when system involved | I |
| Identify sources and data lineage | C | **A** coordinates | **R** | **R** | C |
| Decide limits/exceptions/holds | **A/R** | R coordinates | C | C | C |
| Technical execution and reconciliation | C | A coordinates | C | **R** | C |
| Respond and close case | C | **A/R** | I | C | I |
| Independent control effectiveness assessment | C | C | C | C | **A/R** |

Matrix is illustrative. For obligations or risks exceeding authority, require **empowered leadership** approval rather than inferring authority from table titles.

### 14.3. Controller–processor/vendor coordination

When data sits at providers, build a **responsibility map**:

- Who **receives requests** and determines each party's role?
- Who holds authority to **instruct search, edit, deletion, or restriction** under contracts and regulations?
- Does the vendor have **search/export/deletion** mechanisms and provide execution evidence?
- Do vendor turnaround times meet the defined **overall deadline**?
- Has data moved onward to **subprocessors** or auxiliary systems?
- When vendors change, decommission, or contracts terminate, how do data duties persist?

**Never assume** a vendor erased data just because an API returned "accepted" or an email said "completed". Understand **the agreed response semantics, limits, authority, and verification methods**.

## 15. Measuring operational effectiveness and continuous assurance

### 15.1. Useful metrics

| Metric | Question | What to watch out for |
|---|---|---|
| **Intake coverage** | Do all in-scope channels convert requests into cases? | Counting only portal misses email/helpdesk |
| **Verified requests** | How many cases have appropriate verification? | "Logged in" does not prove representation authority |
| **Timeliness** | How many cases resolved within properly calculated deadlines? | Deadlines vary by regulation and conditions |
| **System/source coverage** | Do required search/handling sources have dispositions? | Denominators omitting vendors/logs/backups look falsely good |
| **Fulfillment quality** | Results match right person, data, permissions, and limits? | Fast speed does not prove right results |
| **Secure delivery failures** | Wrong-recipient links / wrong expiry / data leaks? | Low incidents may mean missing monitoring |
| **Erasure/restriction propagation** | Does downstream enforce decisions accurately? | One primary DB flag is insufficient |
| **Open/overdue findings** | How many cases/controls still have gaps? | Ticket closed does not mean retest passed |
| **Exceptions/retention decisions** | Are retain/limit decisions substantiated with expiry? | Never lump exceptions into PASS |
| **Evidence freshness** | Do tests and configs still match current release/scope? | Changing vendors and apps ages evidence |

### 15.2. Example metrics not to over-interpret

Suppose a period receives **80 requests across all inventoried channels**, of which:

- 60 cases closed with complete evidence within request scope.
- 10 cases awaiting **additional verification or substantiated decisions**.
- 6 cases still have **incomplete connector/vendor gaps**.
- 4 cases were partially fulfilled or denied under approved decisions yet lack proper response evidence to evaluate procedural closure.

```text
Evidence-backed completed rate (per stated assumptions) = 60 / 80 = 75%
Pending identity/decision review = 10
Unresolved source/vendor gaps = 6
Other cases requiring closure evidence = 4
```

**75% does not prove the remaining 25% breached deadlines.** You need individual deadlines, valid reasons, intake timestamps, and per-case statuses. Similarly, a **lawful refusal with complete notification** can count as properly handled, not always a failure; the example above merely notes 4 cases **lacked sufficient closure evidence**, never equating refusals with FAIL.

**Denominators can be wrong** if the 80 total came only from the portal while ignoring requests sent to support agents. An assurance program must check **completeness of both the request population** and **the data source population needing handling**.

### 15.3. Which changes trigger reassessment?

- Adding apps, DBs, object storage, queues, data lakes, loggers, or **new personal data**.
- Changing identity graphs, user ID structures, tenant links, or representatives.
- Adding vendors, changing contracts, support services, or subprocessors.
- Changing retention, legal holds, deletion rules, backup restore methods.
- Changing authentication, recovery, secure exports, or session policies.
- Changing marketing/consent systems or automated processing logic.
- Discovering data breaches, subject mix-ups, wrong deletions, or overdue requests.
- Changes to actually applicable legal rules or authoritative interpretations identified by the organization.
- Audit/assurance discovering missing populations, missing evidence, or workflow failures.

### 15.4. Continuous assurance cycle

```mermaid
flowchart TD
    A["Applicable rights, purposes,<br/>data inventory, and risks"] --> B["Requirements + decision matrix<br/>+ owners"]
    B --> C["Secure DSR workflow,<br/>data connectors, and evidence"]
    C --> D["Case execution +<br/>verification"]
    D --> E["Metrics, audit tests,<br/>coverage, and findings"]
    E --> F{"Any gaps, incidents,<br/>changes, or overdue items?"}
    F -- "Yes" --> G["Risk assessment,<br/>remediation, and retest"]
    G --> B
    F -- "No" --> H["Scoped assurance claim<br/>and continuous monitoring"]
    H --> A
```

## 16. Synthesis scenario: "Data deleted" yet copies and vendors remain

An e-commerce platform has a Customer API, Order DB, BI reports, and a support SaaS tool. A user requests "delete my data". The portal lets staff pick an account ID, click `Delete`, and report "Request processed successfully".

During privacy assurance, inspection finds:

1. Only **Customer DB** was flagged deleted; Order DB still retains payment records with retention duties needing determination and recorded basis.
2. Support SaaS holds **ID document photos, emails, chats, and attachments**, yet was absent from the DSR data inventory.
3. Marketing export CSVs were sent to a vendor; no corresponding **consent withdrawal/suppression** flow exists.
4. Data warehouse has **pseudonymized copies** linkable back to customers via a mapping table, yet developers assumed "nameless means anonymous".
5. Old backups upon restore **resurrected account records** without applying deletion decisions.
6. Staff sent confirmation "all data deleted" despite **not checking source statuses**, lacking retention decision records, and having no vendor acknowledgments.

### 16.1. Identifying gaps

| Discovery | Gap type | Assurance consequence |
|---|---|---|
| Deleting by account ID without full scope | Identity mapping/data lineage | Can miss related data and hit wrong subject |
| Order DB still holds data | Retention/decision | Valid retention may be needed, requiring proper decision and notice |
| Support SaaS missing from inventory | Discovery/vendor coordination | Cannot conclude search scope is complete |
| Marketing CSVs unhandled | Consent/processing propagation | Activities that should stop may continue |
| Pseudonymized data still linkable | Classification and lineage | "No name" does not prove data is unrelated to individuals |
| Backup restores records | Recovery/delete reconciliation | Primary deletion is insufficient to preserve results |
| Portal closes case too early | Operating effectiveness/evidence | "Completed" is unsupported by evidence |

### 16.2. Redesigning the workflow

**Step 1 — Verify and scope:** Identify subject, identities/aliases, exact request, and right rules/conditions. Never blindly delete before checking data required to be kept.

**Step 2 — Reconcile inventory:** List Customer DB, Order DB, support SaaS, BI, vendor CSVs, backups, logs, and related systems. Flag unknowns and assign owners.

**Step 3 — Decide per dataset:** Privacy/legal and data owners determine deletion, retention, restriction, or other substantiated handling; avoid a single account-wide flag.

**Step 4 — Safe execution:** Use least-privilege connectors, right subject IDs, idempotency, and version checks; avoid destroying mandatory transaction data.

**Step 5 — Downstream/vendors:** Send decisions to recipients needing action, log responses, verify where possible, and escalate if missing.

**Step 6 — Backups and replay:** Establish restore reconciliation, test data resurrection, and record retention/hold conditions.

**Step 7 — Secure response:** Report only what was genuinely done, substantiated retained items, and related limits per obligations. Never claim "all data" when unverified.

**Step 8 — Assurance retest:** Test a simulated cross-system case and inspect real data-protected cases; evaluate source coverage, decisions, timing, and evidence.

### 16.3. Pre-remediation assurance conclusion

> **Claim:** For the inspected cases, the workflow issued profile deletion commands in Customer DB by account ID within current deployment scope.
>
> **Evidence:** Case records, Customer DB command logs, and record states at inspection time.
>
> **Limitations:** Insufficient evidence to conclude deletion requests were properly handled system-wide: missing identity/retention decisions, support SaaS, marketing exports, BI data, and backup reconciliation.
>
> **Follow-up:** Open findings, assess residual risk, assign control owners, and complete end-to-end tests before expanding conclusions.

This is a **narrow yet substantiated conclusion**, rather than a generic PASS hiding persisting data.

## 17. Common mistakes

| Mistake | Why insufficient? | Improvement direction |
|---|---|---|
| Treating DSAR as all right request types | Fails to separate access from edit/delete/object | Classify rights and separate conditions |
| Assuming all rights always apply identically | Laws, contexts, and exceptions differ | Obligation matrix confirmed by privacy/legal |
| Checking only sender email | Impersonation and sending sensitive data to wrong person | Risk-based verification, secure delivery |
| Demanding sensitive ID docs for all cases | Over-collection creating new data to protect | Proportionate verification, minimization |
| Not verifying representatives | Outsiders receive data beyond authorization | Check authority, expiry, and scope |
| Searching only by one current email | Misses aliases, old accounts, and vendor copies | Identity mapping + data inventory/lineage |
| Failing scanner treated as "no data" | Creates false negatives and false claims | UNKNOWN/DEGRADED, retry/escalation |
| Exporting all DB data | Leaks others' data, secrets, improper internal notes | Permissions, redaction, review, and tests |
| Deleting everything on request | May breach retention duties or delete others' data | Substantiated retention/legal hold decisions |
| Deleting primary then saying "all deleted" | Caches, queues, logs, backups, vendors remain | Downstream disposition and restore safeguards |
| Only flipping UI consent flag | Campaigns and SaaS still process | Propagation and actual testing |
| Closing case when vendor accepts ticket | No outcome or confirmed scope yet | Acknowledgment + verification/escalation |
| Unbounded export download links | Creates leak point during delivery | Authz, expiration, revocation, logging |
| Failing to distinguish denied vs. failed | Substantiated refusals can still be valid handling | Clear statuses and decision records |
| Equating "on time" with "right" | May send to wrong person or omit data | Quality/coverage checks alongside timing |
| Counting only portal cases | Support requests missing from denominator | Reconcile all intake channels |
| Logging raw PII in tickets/audits | Creates uncontrolled sensitive data stores | Metadata/evidence refs and access control |
| Not updating workflow on new vendor/app | New sources missed by search/handling | Change-triggered inventory and retests |

## 18. Practical exercises

### Exercise 1 — Classifying requests and rights

A customer emails: "Tell me what data you store on me, fix my wrong shipping address, and stop using my email for ads." Support wants to merge it all into a "data deletion request".

**Task:** Classify the distinct rights potentially invoked, describe **conditions to verify**, accountable systems, subject verification, and evidence for each outcome. Explain why one right cannot replace another for operational convenience.

### Exercise 2 — Threat model for a spoofed DSAR

Someone knowing only a victim's name, email, and a few order details wants the purchase history file via "Download my data".

**Task:** Identify trust boundaries and attacker leverage points across **intake, identity verification, search, export, and delivery**; write at least **six security controls** and two negative tests. Propose evidence for auditors to verify no cross-tenant leaks.

**Hint:** Valid login to one account does not prove authority to represent someone else or receive all data in shared transactions.

### Exercise 3 — Erasure and retention decisions

A subject requests data erasure. The system holds Customer DB, settled transaction ledgers, support attachments, analytics caches, and backups. Some transaction records fall under retention obligations and part is under a confirmed legal hold.

**Task:** Build a matrix of **dataset – proposed decision – basis needing privacy/legal confirmation – technical action – owner – evidence – limitation**. Explain why you cannot delete everything immediately or reject everything outright without per-item review.

### Exercise 4 — Checking completeness and vendors

Data inventory lists five in-scope sources; the DSR system connects only three. One missing source is support SaaS, one is CSV exports to an analytics vendor. Dashboard reports "100% requests fulfilled" because jobs succeeded on all three connected connectors.

**Task:** Point out the **flawed denominator** and how to report coverage accurately, write two findings with owners and retest criteria, and design a vendor acknowledgment tracking mechanism. Explain what must be tested before marking a case full-scope complete.

### Exercise 5 — Testing data resurrection after restore

Record C100 was erased under a valid decision. After an outage, the system restores a pre-erasure backup and replays old queue events.

**Task:** Propose a design for **deletion ledger/tombstone, restore reconciliation, access restriction during recovery, idempotency, and audit evidence**. Write three test scenarios, including unintended re-creation and a record kept under another exception.

### Exercise 6 — Calculating and interpreting metrics

In a period, 80 requests are in scope: 60 closed with evidence, 10 awaiting verification/review, 6 with vendor/source gaps, and 4 missing response records. Another support channel was never reconciled so more requests may exist.

**Task:** Calculate **evidence-backed completion rate** on the known 80, explain its limits, and design separate metrics for **intake completeness, timeliness, source coverage, secure delivery, and quality**. Explain why a substantiated refusal is not automatically FAIL.

### Exercise 7 — Designing case workflow and tests

The system receives a phone number correction request. The customer has two account IDs, an old alias, marketing SaaS, and CRM. Only Customer DB currently receives the update.

**Task:** Design the state machine and search plan, specifying account mapping verification, authoritative source, downstream sync, error paths, and expected/actual evidence. Write Gherkin for two cases: **right subject updated completely** and **a failing source cannot count as complete**.

### Exercise 8 — Writing Claim–Argument–Evidence conclusions

Engineering has DSR form screenshots, API 200 logs, and a "100% completed" report. Missing are identity verification records, vendor responses, source dispositions, or third-party disclosure checks.

**Task:** Write an assurance conclusion **strictly within existing evidence**, at least five additional checks, and a list of findings to manage. Distinguish **control defined, implemented, and operating effectively**.

## 19. Data subject rights checklist for privacy assurance

- **Obligations:** Have actually applicable rights, conditions, exceptions, deadlines, and legal roles been identified?
- **Intake:** Are all in-scope intake channels recognized with case IDs, owners, and deadline rules?
- **Identity:** Are requesters/representatives verified proportionately without over-collecting ID info?
- **Authorization:** Are searches/responses/actions restricted to exact subject, tenant, purpose, and delegation authority?
- **Data inventory:** Are primary DB, logs, exports, caches, analytics, queues, backups, SaaS, vendors, and legacy systems included?
- **Identity mapping:** Does search use trusted aliases/IDs, checking false matches and others' data?
- **Decision:** Does each right have conditions, retention/legal holds, exceptions, and empowered reviewers?
- **Fulfillment:** Are expected/actual and authoritative sources verified after editing, deleting, restricting, or porting?
- **Downstream:** Do recipients, processors/vendors, and copies have clear dispositions/acknowledgments/tracking?
- **Restore:** Could handled data resurrect via backups or event replay; are there tests preventing it?
- **Delivery:** Do export files have redaction, secure channels, link lifecycles, verified recipients, and audits?
- **Evidence:** Are policy versions, inventory versions, case timestamps, sources, actual results, and limits present without leaking raw PII?
- **Quality:** Are impersonation, cross-tenant, missing sources, wrong-record deletion, legal holds, vendor failures, and recovery tested?
- **Governance:** Do privacy/legal, data/system owners, control owners, case managers, risk owners, and assurance reviewers have clear accountability/authority?
- **Metrics:** Are accurate denominators reported for intake, rights, source coverage, timeliness, quality, and findings?
- **Exceptions:** Do valid refusals/restrictions have sound bases; are unmet items logged as findings rather than flipped to PASS?
- **Continuous assurance:** Do changes in apps, schemas, vendors, consent/retention, identity mapping, or incidents trigger reviews and retests?

**Takeaway:** **Data subject rights** are not fulfilled simply by a "Download/Delete my data" form. Privacy assurance requires **right rights per applicable obligations, right subject, right data and purpose, right decisions/exceptions, right actions across copies/recipients, and right response channels**. Conclusions are credible only with **traceable evidence and end-to-end testing**, transparently disclosing unverified areas and continuously tracking remediation across the system lifecycle.
