# Data Subject Rights

A learner reads an online learning platform’s privacy notice and sees the sentence “We respect your privacy.” Yet they cannot find how to view stored data, fix an inaccurate profile, withdraw marketing preferences, or request data handling when leaving the platform. Support forwards the request across multiple teams, while the system has only a “Delete Account” button disconnected from the analytics warehouse and external vendors. **A privacy notice with positive phrasing is not enough for data subject rights to actually be exercised.**

This lesson belongs to the **Privacy Notices** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. The topic is **data subject rights**: the substance of those rights, how to explain them clearly in a notice, how to receive and fulfill requests, and controls and evidence across the personal data lifecycle. Content connects with purpose specification, collection minimization, lawful basis, consent, sharing, retention, data deletion, privacy impact assessment, and *Privacy by Design*.

> **Principle:** A notice must not merely list right names, but clearly specify **which rights apply, where data subjects submit requests, how the organization verifies and processes them, what scope or exceptions may exist, and how to track outcomes**. Having a policy page without execution workflows is a privacy gap.

## 1. Learning Objectives

After this lesson, you can:

1. State the groups of data subject rights and distinguish Vietnam’s framework from GDPR.
2. Explain the rights to be informed, view/access, request provision, rectify, withdraw consent, restrict, object, and erase in context.
3. Recognize the right to data portability and rights regarding automated decision-making under GDPR, without equating them to differently worded rights in Vietnam.
4. Write a “Your Rights” section for a privacy notice using transparent language and concrete execution instructions.
5. Design workflows for intake, verification, classification, legal checks, execution, reconciliation, and response.
6. Analyze rights in systems spanning multiple purposes, multiple stores, backups, and data recipients.
7. Build rights-protection tests to prevent exposing others’ data or falsely marking incomplete deletions as finished.

## 2. Data Subjects, Controllers, and Processors

A **personal data subject** is the individual to whom the processed data relates. On a learning platform, that may be a registrant, learner, instructor, support contact, or someone named/referenced in a record.

**Data subject rights** are rights established by law enabling individuals to know, request, or seek protective measures regarding their data under specific conditions.

| Role | Example | Role in Fulfilling Rights |
| --- | --- | --- |
| Data subject | Learner requests to view grades and profile details | Submits request, performs appropriate verification when needed |
| Controller | Entity deciding course-management purposes | Determines conditions, organizes intake, processing, and response |
| Controller and processor | Entity both deciding purposes and directly operating the system | Fulfills duties under the applicable legal framework |
| Processor | Email or infrastructure provider acting under instructions | Assists request handling within scope of responsibility |
| Independent controller | Partner having its own usage purposes | Bears separate responsibility for its own activities |
| Joint controllers, if any | Two entities jointly deciding an activity | Allocate duties and coordinate so data subjects are not dropped |

Learners should not have to understand system architecture to find the right department to receive requests. The notice must provide a **clear point of contact** and internal workflows to coordinate.

### 2.1. Rights Are Not Isolated UI Features

- An “Edit Profile” button may update only the UI record without updating vendors.
- A “Download Data” button may export only account info while omitting related data in other stores.
- A “Delete” button may set only a hidden flag without handling caches, search, analytics, or backups.
- A marketing purpose may stop upon consent withdrawal, yet a billing record still needs retention under an independent valid obligation.

**Protecting rights must traverse the entire data flow**, not just the profile page.

## 3. Distinguish Legal Systems Before Listing Rights

A single privacy notice may serve multiple jurisdictions. Never copy one country’s list of rights and claim all users share identical content, conditions, and procedures.

### 3.1. Vietnam: Personal Data Protection Law No. 91/2025/QH15

Law No. **91/2025/QH15** takes effect on **01/01/2026**. **Clause 1, Article 4** sets out the groups of rights of personal data subjects:

- **To be informed** about personal data processing activities.
- **To consent or not consent**, and to request **withdrawal of consent**.
- **To view, rectify, or request rectification** of personal data.
- **To request provision, deletion, restriction of processing**, and **to submit requests to object** to personal data processing.
- **To file complaints, denunciations, lawsuits, and claim damages** in accordance with law.
- **To request competent authorities or relevant parties to implement measures protecting** personal data in accordance with law.

The list above is an identification framework. Examine **conditions, procedures, exceptions, and sector-specific rules** for each right. The law also prescribes obligations of data subjects; a right is not a license to disclose other people’s data.

**Decree 356/2025/NĐ-CP**, effective **01/01/2026**, details procedures, execution guidance, and corresponding timelines for exercising rights. Do not assume all request types share the exact same deadline or extension mechanism.

### 3.2. GDPR: Rights Under Chapter III

Under **GDPR**, Chapter III (especially **Articles 12–22**) outlines transparency duties and rights: to be informed, access, rectification, erasure, restriction, data portability, objection, and rights relating to decisions based solely on automated processing under specified conditions.

| Right Group | Vietnam — Law 91/2025 | GDPR — Reference Provisions |
| --- | --- | --- |
| Know about processing | Article 4 and related information obligations | Articles 12–14 on transparency and information |
| View / access / provision | Article 4 and corresponding procedures | Article 15 on right of access |
| Rectification | Article 4 | Article 16 |
| Deletion / erasure | Article 4, relevant conditions | Article 17, with limits/exceptions |
| Restriction | Article 4 and specific conditions | Article 18 |
| Objection | Article 4, right to submit objection requests | Article 21, depending on basis/purpose |
| Withdraw consent | Article 4 and related provisions | Article 7(3) for consent-based processing |
| Data portability | Not identical to the right to request provision | Article 20, with applicable conditions |
| Automated decisions | Check requirements in applicable law | Article 22, with specific conditions |
| Complaints and protective remedies | Article 4 and relevant laws | Mechanisms under Chapter VIII and other articles |

**Do not assume similarly named rights carry identical conditions.** For instance, GDPR’s right to data portability is not every ordinary data download request; nor does its scope necessarily cover all system-inferred data.

## 4. Right to Be Informed: Core Objective of a Privacy Notice

The right to be informed helps users understand **who processes which data, for what purpose, and what happens next**. A useful notice must answer questions matching applicable obligations:

| User Question | Content That Should Be Clear |
| --- | --- |
| Who is responsible? | Organization, role, and active contact channel |
| What data is collected? | Data categories and sources, including auto-recorded data if relevant |
| Why is it processed? | Specific purposes, separating operations, security, analytics, marketing |
| On what condition? | Lawful basis or conditions under actually applicable law |
| Who receives the data? | Processors and recipients with separate purposes where relevant |
| How long is it kept? | Retention period or criteria, exceptions if any |
| Which rights apply? | List appropriate to jurisdiction, basis, and conditions |
| How to exercise them? | Contact channel, management page, basic workflow |
| Are there significant automated decisions/profiling? | Corresponding disclosures and safeguards when required by law |
| Where to complain? | Contact point and mechanisms aligned with applicable framework |

Do not write only “we use data to enhance experience” if learning data is actually used to build advertising profiles or share results with partners.

### 4.1. Layered Notice

An accessible design typically includes:

1. **Immediate notice at collection point:** core content and relevant choices.
2. **Full privacy notice page:** purposes, data, recipients, retention, rights, contact.
3. **Privacy center:** review choices, submit requests, and track status.
4. **Contextual explanations:** why exam scores are used to issue certificates or why billing details are needed.

Short layers are a presentation format, not an excuse to omit mandatory information. Content must stay consistent across UI, APIs, documentation, and reality.

## 5. Rights to View, Access, and Request Provision

Learners want to know what information the platform holds about them. A profile page may display email and name, yet data resides in many places:

- Submission, score, certificate, and progress stores.
- Support tickets and correspondence history.
- Interaction events linkable via ID.
- Statistics stores, object storage, search indexes, exports.
- Email providers or partners sharing data within responsibility scope.

Assess **right scope and relevant data**, without assuming every raw log or third party’s data must be supplied. When the right applies, provide a way to aggregate scoped information, check access permissions, and generate an understandable response.

### 5.1. Points to Test

- Does the API return data for the right learner and right tenant?
- Is data missed in new stores or under pseudonymous IDs?
- Does a ticket containing third-party info require masking/redaction?
- Are exported files protected with access controls and appropriate download expiry?
- Is derived data within scope under applicable law?
- If no in-scope data exists, does the response explain honestly?

An HTTP 200 does not prove the access right was properly fulfilled.

## 6. Right to Rectify or Request Rectification

Learners may change their email, fix a phone number, or report a misspelled name on a certificate. Systems must distinguish **editing display data**, **editing source data**, **updating copies**, and **amending records requiring history preservation**.

| Situation | Analysis and Handling Direction |
| --- | --- |
| Wrong phone number | Verify appropriately, fix contact info, sync targets |
| Misspelled name on certificate | Check original record, amend/reissue per history-preserving workflow |
| Email changed | Update authentication, notification, and relevant copy channels |
| Disputed exam score | Use a reconciliation workflow; never overwrite unverified results |
| DB accurate but CRM wrong | Coordinate correction per recipient role and confirm execution |
| Group submission with multiple learners | Do not improperly alter others’ data out of scope |

Rectifying personal data does not mean erasing every audit trail serving valid obligations; historical records require their own purpose, access control, and retention limit.

## 7. Right to Withdraw Consent and Manage Choices

A learner wants to **stop promotional newsletters about new courses** while continuing courses already purchased. This requires separating purposes and processing bases:

- Course operational notifications must be evaluated under separate conditions.
- Consent-based advertising, if any, must follow currently active consent scope.
- Withdrawing consent for one purpose does not automatically erase all data having other valid bases.
- Data persisting for another purpose must never be used as a workaround to continue halted marketing.

**Clear UI is insufficient if the backend still processes wrongly.** Check queues, email-sending jobs, SDKs, CRMs, and analytics systems too.

### 7.1. Stale-State Bug

Example: a mailing list is generated at 09:00, the user changes preferences effective 09:05, and the worker sends at 09:20. If sending must stop, the worker must check active preference state **at the point of data use** or use an equivalent mechanism; never rely solely on a scheduling-time snapshot.

How changes/withdrawals work, effective timing, and exceptions must follow applicable law. Do not assume all changes carry identical retroactive effect.

## 8. Rights to Restrict Processing and Object

Restricting processing can mean data remains kept under control yet **is not further used for certain activities**. Objection is a request to cease processing within the scope and conditions of relevant law.

Examples:

- A learner believes an assessment result is inaccurate and requests restricting its use during verification.
- A user submits an objection to an advertising profiling activity.
- An organization must keep an invoice yet has no ground to continue using it for marketing.

Do not handle all such requests with one “delete all” button, nor reply “cannot delete, so nothing can be done.”

| Business Status | Meaning | Controls Needed |
| --- | --- | --- |
| `pending_review` | Verifying or assessing right | Processing milestone, interim safeguards if needed |
| `restricted_for_purpose` | One activity restricted per decision | APIs, ETLs, jobs, and recipients do not use out of scope |
| `objected` | Objection request present | Analyze objection conditions and outcome to apply |
| `consent_withdrawn` | Consent withdrawn within effective scope | Halt processing relying on that consent |
| `processing_ended` | A purpose has ended | Retain, delete/destroy, or restrict remainder |

Status names are illustrative design only; they do not replace legal determinations.

## 9. Right to Request Deletion and Valid Limits

A “Delete Account” button may be an intake point, not proof that data was destroyed across all systems.

An account may exist across:

- Identity stores and login tokens.
- Submission, progress, and certificate stores.
- Support systems, CRMs, and notification providers.
- Caches, search indexes, object storage, event logs.
- Warehouses/feature stores, CSV files, and recipient exports.
- Backups/snapshots and transaction record stores.

**Not every record takes the same action.** Some data qualifies for deletion, some needs restriction, and some must be retained under valid obligations. Requests must be evaluated by purpose, data category, party roles, law, and real scope.

### 9.1. Notice on Deletion Rights Should State

- How to submit requests and appropriate verification.
- Potential statutory exceptions or limits.
- How the organization communicates outcomes, remaining items, and reasons when not fully executed.
- Coordination mechanisms with processors where relevant.
- Backup lifecycle realities and how data is prevented from being restored out of scope.

Avoid promising “permanently delete all data immediately” when systems cannot do so or retention duties remain; avoid using backups as an excuse to ignore all duties.

## 10. GDPR-Specific Rights to Highlight Separately

### 10.1. Data Portability

GDPR Article 20 establishes the right to data portability under specific conditions. Where applicable, inspect scope, processing basis, automated processing method, and structured, commonly used, machine-readable formats.

For example, JSON/CSV with clear schemas can be useful, yet download channels and other people’s data must be protected. **Do not automatically equate this right with the right to request data provision under Vietnamese law**, as legal conditions and objectives may differ.

### 10.2. Decisions Based Solely on Automated Processing

GDPR Article 22 regulates decisions based solely on automated processing producing legal or similarly significant effects. A lesson recommendation system does not naturally fall in the same tier as an automated system rejecting job applicants, yet real context must be evaluated.

If a feature significantly impacts individuals, privacy notices and workflows may need to explain corresponding information and safeguards under applicable law. Do not write “no algorithmic decision-making used” if the live system actually uses it.

## 11. Writing an Understandable “Your Rights” Section

A strong section includes:

1. **Rights and conditions:** state rights under applicable law, avoiding over-promising scope.
2. **Execution instructions:** channels, where to log in, how to contact without an active account.
3. **Response workflow:** reasonable verification, timelines/conditions/exceptions, and complaint channels where applicable.

### 11.1. Customizable Wording Sample

> **Your Rights Regarding Personal Data**
>
> Depending on applicable law and processing circumstances, you may view or request provision of information relating to your personal data, request correction of inaccurate data, submit a request to delete or restrict processing, object to a processing activity, and change or withdraw consent for activities based on consent. You may submit requests via **[privacy contact channel]** or use **[privacy management page]**.
>
> We may require appropriate verification to protect your data and others’. Some requests carry legal conditions or exceptions; if limitations apply, we will explain the scope and appropriate handling. You may use our contact channel or complaint mechanisms under applicable regulations.

This is a **learning sample**, not legal text ready to publish verbatim. Upon deployment, replace placeholders with real channels, add mandatory rights/info, verified timelines, and accurately reflect organizational capabilities.

### 11.2. Phrases to Avoid

| Phrase | Issue | Alternative Wording |
| --- | --- | --- |
| “You have complete rights over your data” | Risks promising beyond rights and exceptions | State specific rights, conditions, and contact methods |
| “Contact us if you have issues” | Lacks a clear channel | Active address/form/channel and submission steps |
| “We will immediately delete all data” | Ignores multiple stores and retention duties | State evaluation/handling workflow within accurate scope |
| “We do not share data” | Processors or recipients may exist | Accurately describe roles and sharing categories |
| “All requests are processed within 30 days” | Deadlines may vary by right and law | Use separate verified deadlines |
| “You have all GDPR rights” | Inaccurate for all users/regions | Present per applicable legal scope |

## 12. Privacy Centers Turn Notices Into Actions

| Feature | What Users Do | Backend Controls |
| --- | --- | --- |
| View profile | Check basic info | Read correct subject/tenant and purpose |
| Update contact | Change email or phone number | Appropriate verification, sync permitted targets |
| Marketing preferences | Toggle per purpose/channel | Consent registry, workers, CRM, and SDKs |
| Access/provision request | Submit request, receive data per applicable scope | Coordinate multiple stores, protect export files |
| Rectification request | Flag inaccurate data | Verification workflow, update source/copies |
| Deletion/restriction/objection request | Specify purpose or dataset | Analyze conditions, exceptions, execute |
| Status tracking | Know which step the request is at | Ticket ID, real status, deadlines |
| Contact/complaints | Send feedback or inquiries | Working channel, owner, and responses |

Must support **users who can no longer log in**, mobile devices, accessibility (screen readers, keyboard, clear labels), and appropriate alternative channels. Never design solely for active logged-in accounts.

## 13. Rights Request Handling Workflow

```mermaid
flowchart TD
    A["Subject reads notice and submits request"] --> B["Intake, record ID and timestamp"]
    B --> C["Classify right, scope, applicable law"]
    C --> D["Proportionate identity / authority verification"]
    D --> E["Consult data map: purposes, stores, recipients"]
    E --> F["Assess conditions, exceptions, third-party data"]
    F --> G["Plan and execute per target"]
    G --> H["Reconcile outcomes, retry/remediate"]
    H --> I["Respond within scope and retain minimal evidence"]
```

Steps:

1. **Intake:** log request type, milestone, channel, and reference code; avoid over-collection.
2. **Verification:** ensure requester holds authority; avoid unnecessarily disclosing account existence.
3. **Classification:** multiple rights may be combined in one sentence; parse each part separately.
4. **Determine law/conditions:** check processing basis, subject rights, exceptions, deadlines.
5. **Locate data:** trace databases, analytics, relevant logs, backups, and recipients.
6. **Execute:** view/provide/rectify/restrict/delete or handle objection and consent.
7. **Reconcile:** track status per target; do not confuse receiving a request with completion.
8. **Respond:** state results, justified exceptions, and next steps.
9. **Protect evidence:** access controls, minimization, and separate retention.

### 13.1. State Model

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verification: Needs verification
    Verification --> Assessment: Verified
    Received --> Assessment: Verification basis already present
    Assessment --> NeedInfo: Reasonable clarification needed
    NeedInfo --> Assessment: Info received
    Assessment --> InProgress: Scope defined
    InProgress --> Reconcile: Per-target results in
    Reconcile --> Completed: All closure criteria met
    Reconcile --> Partial: Errors or exceptions remain
    Partial --> InProgress: Remediate / retry
    Completed --> [*]
```

**Do not mark `completed`** if a required store remains unprocessed or a processor has only acknowledged receipt. Valid exceptions require a dedicated status/explanation rather than turning into “fully deleted.”

## 14. Identity Verification Without Creating Excessive Barriers

An impostor might request someone else’s grade export or certificate deletion. Verification is therefore vital, yet demanding ID photos for every action can also create risk.

| Issue | Proportionate Approach |
| --- | --- |
| Request to export sensitive data | Sufficiently strong authentication before providing |
| User with closed account | Alternative verification method not requiring login |
| Colliding learner IDs or different tenants | Server-side record and scope enforcement |
| Authorized representative | Verify authority under law and specific case |
| Changing contact email | Do not trust only an old email no longer controlled |
| Request via support | Do not send data directly to an unverified self-declared email |
| Collecting ID photos | Only when necessary; protect and handle under clear lifecycle |

Distinguish **someone knowing the system holds an account** from **someone authorized to access that account’s data**. Error or verification messages should not leak unnecessary data.

## 15. Children, Representatives, and Multi-Person Data

A learning platform may involve children or group assignments. Assess specific rules on children, representatives, age thresholds, and other people’s rights under applicable law.

Examples:

- Parent submits a request regarding a child: verify authority and scope.
- Learner A requests export of a group chat containing B’s and C’s emails and phone numbers: do not automatically release all info.
- A certificate contains info of both instructor and learner: weigh providing/masking info per rights and conditions.

One may need to supply **partially redacted data**, request reasonable additional verification, or explain exceptions. Never reject every request by default solely because another person’s data appears.

## 16. Coordinating Across Stores and Third Parties

```mermaid
flowchart LR
    R["Rights request portal"] --> O["Rights orchestrator"]
    O --> I[("Identity DB")]
    O --> L[("Learning DB")]
    O --> S["Search / object storage"]
    O --> A[("Analytics / warehouse")]
    O --> P["Email provider / CRM / processor"]
    O --> B["Backup lifecycle"]
    I --> V["Reconciliation and response"]
    L --> V
    S --> V
    A --> V
    P --> V
    B --> V
```

A **data map** should record for each target: data, purpose, lookup key, accountable owner, edit/delete capability, retention conditions, and verification method.

### 16.1. Backups Must Not Become an Excuse to Ignore Rights

Backups may be immutable or incapable of single-record deletion. Manage lifecycle, restrict access, and run restore procedures that reconcile rights requests processed after snapshot creation, preventing data from “resurrecting” out of scope.

The extent to which a specific right requires backup handling depends on law, contracts, technology, and situation. Do not promise “immediately deleted from all backups” without verifying.

### 16.2. Recipients: Distinguish Sent From Completed

- `requested`: request sent to processor.
- `acknowledged`: recipient acknowledged receipt.
- `completed`: recipient confirmed handling within scope.
- `verified`: necessary evidence/reconciliation obtained to conclude.

With independent controllers, delineate separate responsibilities; do not assume you can command deletion of all data they control. With processors, establish instruction, assistance, and confirmation mechanisms per contract/law.

## 17. Data Model for Tracking Requests

**Simulated** work ticket example containing no real user data:

```yaml
requestId: DSAR-DEMO-001
subjectRef: scoped-subject-key
rightType: access
receivedAt: "2026-11-20T08:00:00Z"
jurisdiction: reviewed_case_context
verification:
  status: verified
  evidenceRef: scoped-verification-reference
assessment:
  status: approved_for_scope
  policyVersion: rights-v3
targets:
  - system: identity_database
    action: collect_eligible_data
    status: queued
  - system: learning_database
    action: collect_eligible_data
    status: queued
  - system: analytics_warehouse
    action: check_applicability
    status: queued
response:
  channel: authenticated_portal
  status: not_sent
```

Production records need access controls, retention limits, an owner, and exception decisions. Never let clients self-assert `verification.status = verified` or tamper with `rightType` to obtain others’ data.

### 17.1. Minimum Evidence Fields

- Request ID, right type, intake timestamp, channel.
- Verification outcome, without retaining excessive identity documents.
- Scope of processing activities and relevant data.
- Determination on conditions, exceptions, and decision source.
- Status of each store/recipient, outcome timestamp, and errors.
- Evidence of response, explanations, and next steps.
- Version of applicable policy/workflow.

**Audit records can also be personal data** if linkable via IDs. Do not turn the deletion-request tracker into a store holding copies of all data slated for deletion.

## 18. TypeScript Example: Workflow Control Gate

This example illustrates **verifying and assessing scope before creating tasks**, not automatically making legal conclusions.

```ts
type Right = "access" | "rectify" | "erase" | "restrict";

type RightsRequest = {
  requestId: string;
  subjectRef: string;
  tenantId: string;
  right: Right;
  verification: "pending" | "verified";
  assessment: "pending" | "approved" | "limited";
};

type Task = {
  target: string;
  action: "collect" | "correct" | "delete" | "restrict";
  status: "queued" | "completed" | "failed" | "not_applicable";
};

const actionByRight: Record<Right, Task["action"]> = {
  access: "collect",
  rectify: "correct",
  erase: "delete",
  restrict: "restrict",
};

function planTasks(
  request: RightsRequest,
  approvedTargets: readonly string[],
): Task[] {
  if (request.verification !== "verified") {
    throw new Error("Request subject not verified");
  }
  if (request.assessment !== "approved") {
    throw new Error("Rights scope requires assessment");
  }

  // Targets must be fetched by the backend from an approved data map/policy.
  return approvedTargets.map((target) => ({
    target,
    action: actionByRight[request.right],
    status: "queued",
  }));
}

function allTargetsResolved(tasks: readonly Task[]): boolean {
  return tasks.every(
    (t) => t.status === "completed" || t.status === "not_applicable",
  );
}
```

**Limitations:**

- Applicable law and exceptions are determined beforehand, not inferred from `right`.
- `not_applicable` must carry a verified explanation, not serve as a label to close tickets.
- Production systems must check authentication, per-record/tenant authorization, idempotency, retries, outbox, linked identifiers, secure export channels, and third-party data.
- Conditional/limited rights need their own assessment model, not ignored merely because status differs from `approved`.
- One service’s result does not prove all stores were handled.
- `allTargetsResolved` is useful only when the target list is **complete and verified**.

## 19. Test Matrix for Notice and Rights Execution

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| RIGHTS-01 | User cannot find rights section | UX check fails; easily discoverable path required |
| RIGHTS-02 | Request submission link broken | Test fails; intake channel must work |
| RIGHTS-03 | User with closed account submits request | Alternative channel and verification option exist |
| RIGHTS-04 | User A requests B’s data | No unauthorized data leaked |
| RIGHTS-05 | User corrects email | Source updated accurately, permitted targets synced |
| RIGHTS-06 | Disputed exam score | Controlled verification/amendment workflow exists |
| RIGHTS-07 | Withdraw marketing consent | Jobs, queues, and vendors stop processing within effective scope |
| RIGHTS-08 | Withdraw marketing while learning account valid | No over-broad deletion/restriction |
| RIGHTS-09 | Deletion request with valid retained invoices | Exception analyzed; minimal necessary part kept |
| RIGHTS-10 | Deleted in DB yet data remains in search | Workflow does not conclude completion |
| RIGHTS-11 | Old backup restored | Processed deletions are not resurrected out of scope |
| RIGHTS-12 | Vendor only acknowledges receipt | Does not automatically flip status to completed |
| RIGHTS-13 | Group submission contains B, C data | Do not export all third-party data |
| RIGHTS-14 | Representative submits request for child | Authority verified under applicable conditions |
| RIGHTS-15 | User alters purpose in request | Backend validates scope, does not trust client-supplied params |
| RIGHTS-16 | Access request spans multiple stores | Data traced per data map and scope |
| RIGHTS-17 | Data export downloadable via public link | Blocked; channel and access expiry controlled |
| RIGHTS-18 | New purpose absent from privacy notice | Triggers review and content update |
| RIGHTS-19 | Worker loses connection mid-flight | Safe retry, durable state persisted |
| RIGHTS-20 | Rights page unusable by keyboard | Accessibility test fails |
| RIGHTS-21 | Partner has independent purpose | Responsibilities delineated; no unauthorized commitments on partner’s behalf |
| RIGHTS-22 | Single request includes both view and delete | Classified and executed per separate scopes and deadlines |
| RIGHTS-23 | GDPR portability accepted | Provided in appropriate scope/format and securely |
| RIGHTS-24 | Dashboard reports complete while task failed | Fails request closure criteria |
| RIGHTS-25 | Automated AI outputs have major impact while notice claims none | Review conditions, fix disclosures and safeguards |

Test on synthetic multi-user/multi-tenant data to avoid real violations. Do not inspect only HTTP responses: verify actual data provided, modified, or deleted within proper scope.

## 20. Deadlines, Responses, and Accountability

Processing deadlines can differ by request type, law, verification factors, complexity, processors, and extension conditions. **GDPR Article 12** and **Vietnam’s Decree 356/2025/NĐ-CP** have rules requiring specific verification rather than applying one blanket config like `dueInDays = 30` to all requests.

Milestones to manage:

| Milestone | Meaning |
| --- | --- |
| Intake | Establish receipt timestamp and request type |
| Verification | Know whether needed info suffices, avoiding redundant questions |
| Legal/scope analysis | Compute correct deadline/conditions per specific right |
| Dispatch to targets | Miss no locations where data is stored/processed |
| Per-target outcome | Distinguish dispatched, executed, and verified |
| Extension or limitation if valid | Grounded reasons and appropriate notice |
| Subject response | Accurately reflects status and related rights |
| Case closure | All items requiring action reconciled or valid conclusion reached |

Do not promise “all requests within 24 hours” if law or real systems cannot guarantee it. Do not stall merely because a clear accountable team is missing.

### 20.1. Operational Metrics

- Request volume by right type and status.
- Age of open requests and count at risk of missing deadlines.
- Rate of requests needing additional verification and reasons.
- In-scope completion rate per store/recipient.
- Count of incomplete handling, retry errors, or post-deletion data resurrection.
- Rate of responses with explanations when exceptions apply.
- Count of UI bugs, broken links, hard-to-use forms.
- Rate of requests holding minimal evidence without excess data.

## 21. End-to-End Scenario: Learner Requests Access, Correction, and Stopping Use

**Context:** Learner A has an account, grades, submissions, support tickets, and receives marketing newsletters. They ask: “Tell me what the system stores, fix my wrong email, and stop using my learning scores for advertising.”

### 21.1. Do Not Merge Three Requests Into One

| Request Part | Right/Mechanism to Examine | Actions Needed |
| --- | --- | --- |
| Know and view data | To be informed, view/access/request provision under applicable law | Verify; inspect stores; aggregate within proper scope |
| Correct email | Rectify / request rectification | Check info; update source and relevant recipients |
| Stop using scores for ads | Withdraw consent/restrict/object or review purpose and basis, as applicable | Determine under what conditions it is processed; stop flows that must stop; reconcile |

### 21.2. Data Stores Potentially Requiring Lookup

| Store | Related Data | Checks Needed |
| --- | --- | --- |
| `identity_db` | Email, account | Verify, update, and protect contact channel |
| `learning_db` | Grades, submissions | Access rights, independent learning purpose |
| `support_service` | Tickets, third-party data | Redact info if needed, handle within scope |
| `analytics_warehouse` | Events/pseudonymous IDs | Linkability and advertising activity |
| `email_processor` | Email lists | Sync edits/preference changes, confirm outcome |
| `marketing_crm` | Segments/ads | Review purpose, recipient, cease usage appropriately |
| `backup_archive` | Snapshots | Lifecycle, restoration does not recreate invalid state |

### 21.3. Illustrative Response

> We have received your request regarding your personal data. To protect your information, we will verify the request appropriately and then process each part: providing information within applicable scope, checking and updating your email, and evaluating the use of learning scores for advertising purposes. We will notify you of the outcome or any justified limitations within the statutory timeframe via our published contact channel.

This is an **acknowledgment** message, not confirmation that all data was fixed, deleted, or stopped. Reply “completed” only after real reconciliation results exist.

## 22. Common Anti-Patterns

| Anti-Pattern | Problem | Improvement |
| --- | --- | --- |
| “We respect all rights” | Fails to explain rights or how to exercise them | State specific rights and contact points |
| “Having a privacy policy is enough” | Lacks capability to fulfill requests | Execution workflows and systems |
| “All users have all GDPR rights” | Inaccurate legal scope and conditions | Distinguish laws and exceptions |
| “Everyone must log in to submit a request” | Excludes users who lost accounts | Alternative verification channel |
| “Always send ID card photos” | Collects unnecessary extra data | Proportionate verification |
| “Withdrawing consent deletes all records” | May over-delete out of scope | Separate purposes, bases, and obligations |
| “Delete command sent equals deleted” | Misses stores/recipients | Reconcile, retry, respond accurately |
| “Deleted in UI” | Backend, caches, backups remain | Check reality across systems |
| “All rights share the same deadline” | May violate law | Track per right/framework |
| “Third party holds data so our duty ends” | Fails to establish party relationships | Allocate duties and coordinate |
| “Verified by self-declared email” | May expose another person’s data | Check authority before providing |
| “Return the whole ticket” | Contains third-party data | Assess scope and redaction |
| “Keep full copies in audit” | Creates new personal data store | Minimal evidence, retention |
| “Notice never needs updating” | Purposes and rights change | Trigger on product/legal change |

## 23. Checklist for Reviewing Privacy Notices and Rights Systems

- [ ] Rights list matches applicable law without conflating two frameworks into one.
- [ ] Notice states who is responsible, data, purposes, recipients, retention periods/criteria, and contact channels.
- [ ] Rights are explained in plain language with conditions/exceptions where needed.
- [ ] Rights-exercise channels actually exist, are easy to find, and offer options for users without active accounts.
- [ ] Verification protects rights without over-collecting data.
- [ ] Data map covers sources, primary stores, derived stores, processors, and copies.
- [ ] Data access/provision checks correct person, tenant, data type, and others’ rights.
- [ ] Data correction includes verification and updates relevant targets.
- [ ] Consent withdrawal, restriction, and objection are processed per appropriate purpose/conditions.
- [ ] Deletion includes cross-system planning, retention exceptions, and backup handling.
- [ ] Handlers exist for requests involving children/representatives.
- [ ] Per-task status, retries, and reconciliation exist instead of one global `done`.
- [ ] Deadlines per request type and law are verified.
- [ ] Evidence exists for responses, exceptions, and incomplete targets.
- [ ] Request logs/tickets do not store excess personal data.
- [ ] Tests cover cross-tenant, spoofed requests, stale queues, partners, and restores.
- [ ] Notice updates when product, recipients, laws, or retention rules change.
- [ ] Privacy impact assessments are conducted when changes carry risks needing review.

## 24. Self-Check Questions and Exercises

### Questions

1. Why can a “Your Rights” section not just be a list of right names?
2. Name four right groups under Article 4 of Law 91/2025/QH15 with one practical example each.
3. Why can the right to request provision in Vietnam not be equated with GDPR data portability?
4. Is an account deletion button that ignores backups sufficient to claim all data is destroyed?
5. Why do users who closed their accounts still need a rights-request channel?
6. When correcting an email, why must the email delivery provider also be considered?
7. A learner withdraws ad consent yet keeps using courses. Which purposes must be distinguished?
8. A support ticket contains two people’s details. What must be checked before providing it?
9. When does `acknowledged` differ from `completed` for a processor?
10. Why must request-handling deadlines be managed by right type and applicable law?
11. If a representative submits a request for a child, what verification steps must be considered?
12. Which parts of a notice may relate to an automated grading system that significantly affects learners?

### Practical Exercise

Assume a platform has `identity_db`, `learning_db`, `support_service`, `analytics_warehouse`, `email_processor`, and `backup_archive`. A learner submits three requests: **view data**, **fix email**, **stop using learning progress for ads**.

Complete the following:

1. Separate the three requests by right/mechanism group and state conditions to evaluate.
2. Build a matrix: **right → data → store/recipient → action → owner → evidence**.
3. Write a short notice snippet with a contact channel and honest limitation explanation.
4. Diagram the verification and execution flow, ensuring no other tenant’s data can be provided.
5. Write at least six test cases covering cross-tenant, third-party data, CRM sync, delayed mailer worker, pseudonymous warehouse ID, and unresponsive target.
6. Propose statuses, metrics, responsibilities, and closure criteria.
7. Identify what the **notice promised** and what evidence proves the system **executed properly**.

**Evaluation Criteria:** A strong solution answers who holds rights, which conditions apply, where subjects contact, who verifies/approves, which data is affected, and what evidence demonstrates real outcomes.

## 25. Key Takeaways and References

- **Data subject rights must be explained and executable**, not merely listed in a long document.
- **Rights frameworks differ across legal systems.** Present only appropriate rights, conditions, and exceptions.
- **Proportionate verification** prevents leaking others’ data without turning procedures into excessive barriers.
- **Withdrawing consent, objecting, restricting, accessing, and deleting are distinct actions** requiring properly scoped workflows and controls.
- **One request can span multiple systems and recipients.** Data maps, retention, reconciliation, and backup handling matter greatly.
- **Evidence must prove real results.** Received, dispatched, executed, and verified are different states.
- **Privacy by Design builds rights in from the start**, before products collect and share new data.

**Official Sources for Reference:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160), especially Article 4 on data subject rights.
2. [Decree 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) guiding implementation of the Personal Data Protection Law.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), especially Chapter III, Articles 12–22.
4. [European Data Protection Board — Data subject rights](https://www.edpb.europa.eu/topics/key-gdpr-concepts/data-subject-rights_en).

This lesson is academic/system-design material, not a legal conclusion for a specific contract or organization. In practice, verify current enactments, sector-specific obligations, and real data.

When evaluating a privacy notice, ask: **“If tomorrow a learner wants to view, correct, restrict, or delete data, does the notice point a clear way — and can the system locate, process, reconcile, and explain outcomes across every relevant target?”**
