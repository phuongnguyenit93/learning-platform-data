# Right to Rectification of Inaccurate Data

A learner registers for a course with the name "Trần Minh An", but the system mistakenly records "Trần Mình An". The learner edits the name on their profile page, yet the digital certificate still displays the wrong name; the email service keeps using the old name, and reports sent to the sponsoring organization remain unchanged. In this case, **successfully updating a single input field does not mean the organization has fully fulfilled a personal data rectification request**.

This lesson belongs to the **Data Subject Rights** chapter in the **SECURITY_DATA_PROTECTION_PRIVACY** module. The focus is the right to rectify inaccurate data (*right to rectification*) and how to ensure information is accurate, complete, and up to date in accordance with the **processing purpose**. The content connects directly to *Privacy by Design*, collection minimization, determining bases and purposes, transparent notice, sharing, data subject rights, retention, erasure/destruction, and privacy impact assessments.

> **Core idea:** The right to rectification is not a right to arbitrarily overwrite every record. The workflow must **identify what information is inaccurate, verify it in context, correct the authoritative source record, synchronize necessary copies, protect history subject to retention duties, and respond with evidence**. If rectification is impossible for legitimate reasons, explain this according to applicable legal requirements.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish **wrong data**, **incomplete data**, **outdated data**, **disputed data**, and **historical records accurate at the time of occurrence**.
2. Explain the right to view, rectify, or request rectification of personal data in Vietnam, while recognizing the right to rectification under GDPR.
3. Design a workflow for intake, authority verification, evidence evaluation, modification, recipient coordination, and response.
4. Define the **authoritative data source**, and how to handle copies, caches, data warehouses, certificates, and issued documents.
5. Choose the appropriate rectification mechanism: replacing current values, adding a supplementary statement, marking as disputed, creating an adjustment record, or preserving controlled history.
6. Design idempotent, versioned APIs, events, and update jobs that do not overwrite newer data with stale events.
7. Build a test matrix covering multi-system data, multi-subject data, vendors, and cases where rectification cannot occur.
8. Assess risks and completion evidence without collecting unnecessary additional personal data.

## 2. Why Is Accuracy a Privacy Principle?

Personal data is used to contact individuals, calculate grades, issue certificates, authenticate, or make decisions. An inaccurate value can cause real consequences:

| Inaccurate data | Situation | Possible impact |
| --- | --- | --- |
| Full name | Wrong name on certificate | Difficult to verify achievement, requires re-issuance |
| Email | Email mistyped by one character | Notifications sent to someone else, potential data leak |
| Date of birth | Wrong age attached | Incorrect application of child protection conditions |
| Learner ID | Linked to the wrong account | Accessing or modifying another person's data |
| Exam score | Calculation error / wrong paper pulled | Incorrect evaluation results and academic decisions |
| Progress | Duplicate event ingestion | System assumes learner completed a course when they did not |
| Consent status | CRM retains stale state | Continuing to use data for a purpose without valid conditions |
| Contact address | Information changed | Missing relevant notifications |

**Accuracy is contextual and time-dependent.** A contact address from last month may have been accurate last month yet no longer suitable for sending mail today. A remark stating "instructor assessed submission as failing" may be an opinion/assessment whose source must be recorded, rather than automatically becoming "factually false" merely because the learner disagrees.

### 2.1. Accuracy Differs from Completeness, Currency, and Consistency

- **Accurate:** the value reflects reality or status relative to the purpose, time, and verified source.
- **Complete:** data contains the parts necessary for the purpose; missing a middle name may or may not be an omission depending on usage.
- **Timely:** records are updated when changes need to be applied.
- **Consistent:** places expected to use the same value reference the same current version.
- **Traceable:** knowing where data came from, who confirmed it, and when it was modified.

Do not turn a "fix for accuracy" request into an excuse to collect full identity documents, family details, or biometric info. **The necessity of verification evidence** must also be assessed.

## 3. Legal Foundations: Vietnam and GDPR Are Not Identical

### 3.1. Vietnam: Articles 3, 4, and 13 of Law 91/2025/QH15

In Vietnam, the **Law on Personal Data Protection No. 91/2025/QH15**, effective **01/01/2026**, provides:

- **Article 3(3):** principle of ensuring accuracy of personal data and rectifying, updating, and supplementing when necessary; retention is also tied to purpose.
- **Point c, Article 4(1):** data subjects have the right to **view, rectify, or request rectification** of personal data.
- **Article 13:** data subjects may self-rectify certain data types by agreement with the controller or controller-and-processor; or request these parties to rectify. These parties are responsible for rectifying upon request/regulation and requesting processors or third parties to rectify where relevant. Rectification must ensure accuracy; if unable to rectify for legitimate reasons, the requester must be notified.

The right to rectification does **not** mean anyone sending an arbitrary email can alter every record or demand changes to another person's data. Conditions, procedures, identity/authority, contracts, and related legitimate rights and interests must be considered.

### 3.2. Vietnam: Procedures and Deadlines Under Decree 356/2025/NĐ-CP

**Decree No. 356/2025/NĐ-CP**, effective **01/01/2026**, under **Article 5(3)** provides for requests to view, rectify/request rectification, or provide personal data **following proper procedures**:

- The controller or controller-and-processor must **respond within 02 working days**, provide procedural information, and execute within **10 days**.
- Where it is necessary to request a processor or third party to **rectify**, execution is within **15 days**.
- Depending on nature and complexity, an extension is prescribed **at most once, not exceeding 10 days**, requiring notification of reasons and accountability to prove the extension is necessary and reasonable.

These milestones must be applied **according to the exact situation, calculation method, and applicable procedure**, rather than taking deadlines from the right to erasure or consent withdrawal and applying them to rectification. Request management systems must classify the right accurately from the outset and review current legislation during operation.

### 3.3. GDPR: Right to Rectification and Related Obligations

Within the EU **GDPR** framework:

- **Article 5(1)(d)** sets out the accuracy principle and taking every reasonable step to ensure inaccurate data is erased or rectified having regard to the purposes of processing.
- **Article 16** provides the right to obtain rectification of inaccurate personal data **without undue delay**; incomplete data may be completed, including by means of a supplementary statement, taking into account the purposes of processing.
- **Article 18(1)(a)** relates to the right to restriction of processing while verifying accuracy when contested by the data subject, subject to legal conditions.
- **Article 19** sets out the obligation to communicate rectification to each recipient to whom data was disclosed, except in legally permitted cases, and inform the data subject about recipients upon request.
- **Article 12** sets out response conditions and general deadlines for relevant rights.

**Do not equate** GDPR phrasing, deadlines, and exceptions with Vietnamese law. Platforms serving multiple jurisdictions must determine which framework actually applies to each activity.

### 3.4. Distinguishing Scopes of Responsibility

| Issue | Assessment approach |
| --- | --- |
| Subject self-rectifies | Only permitted fields and actions, with proportionate verification |
| Subject requests rectification | Intake, verification, and decision per procedure |
| Processor holds copies | Coordinate per role/instruction, verify outcomes |
| Independent third party received data | Determine responsibility and notice/coordination mechanisms under applicable law |
| Dispute over facts | Evaluate evidence, sources, and possible restriction during verification |
| Cannot rectify for legitimate reasons | Notify and explain appropriately, do not simply close the ticket silently |

> This document provides knowledge and system design guidance, not a legal conclusion for a specific request. Operational examples must be verified against applicable laws, data types, business duties, and sector obligations during deployment.

## 4. Accurately Identifying "Inaccurate Data"

A rectification request can fall into many distinct categories.

| Category | Example | Preliminary handling |
| --- | --- | --- |
| **Typo** | "Minh" entered as "Mình" | Cross-check source, fix value |
| **Wrong linkage** | Score A saved to account B | Check identity mapping and security impact |
| **Outdated data** | Old email or phone number | Verify new contact method, update targets |
| **Missing required info** | Incomplete full name for accurate certificate issuance | Verify and supplement appropriately |
| **Computation error** | Total score wrong due to rounding bug | Check source and recalculate, evaluate impact |
| **Error from third-party source** | Partner entered wrong course completion date | Verify responsibility, fix source and copies |
| **Inferred data error** | Model flags "dropout risk" without basis | Assess verifiability, purpose, and corrective measures |
| **Evaluation dispute** | Learner believes instructor graded unfairly | Appeal/review workflow instead of arbitrary overwriting |
| **Valid history vs. changed present** | Address at time of past transaction | Keep controlled historical trail, update current contact |

### 4.1. Must Answer "Accurate for Which Purpose, at Which Point in Time?"

For example, a system has:

- `current_email` for sending notifications today;
- `invoice_email_at_purchase` to evidence details on a completed transaction;
- `notification_recipient_email` at the email provider;
- `marketing_contact_email` in the marketing system if the activity is appropriate.

When a learner changes their current email, it does not necessarily render a historical invoice "wrong". However, if the invoice was wrong from the beginning due to a system bug, handle it per accounting document procedures and applicable legal requirements.

**The same data string can have different meanings** as a current value, a point-in-time record, or data originating from another party.

## 5. Distinguishing Rectification from Other Rights

| Right / Mechanism | Goal | Do not confuse with |
| --- | --- | --- |
| View / access data | Know what data is processed | Viewing alone does not allow self-editing |
| **Rectification of data** | Fix wrong values or complete info under conditions | Arbitrary deletion or record creation |
| Erasure of data | Remove data within applicable scope and conditions | Not the way to resolve every grade dispute |
| Restriction of processing | Limit use of part of data when conditions met | Does not necessarily delete the source record |
| Objection to processing | Request discontinuing an activity under statutory circumstances | Does not mean the data is inaccurate |
| Withdrawal of consent | Change the legal basis for consent-based activities | Does not automatically update contact info |
| Academic appeal | Review grading methodology, scores, or decisions | Must not be ignored merely because the UI has an edit-profile button |

A real request may combine **multiple rights**. "My grade is wrong, do not use it for ranking during re-grading" requires evaluating both **data rectification** and **processing during a dispute**. Do not assume receiving a rectification request forces all processing to halt immediately in every framework, yet assess applicable conditions and the risk of continuing to use wrong data.

## 6. Authoritative Data Source: Where to Fix?

In distributed architectures, fixing the right place is the hardest step.

**System of Record (SoR)** is the system designated as authoritative for an information type or attribute in a specific context. Do not assume all personal data shares the same SoR.

| Attribute | Illustrative authoritative source | Common copies / outputs |
| --- | --- | --- |
| Current email | Identity/Profile Service | CRM, Notification, Support |
| Display name | Profile Service after verification | New certificates, dashboard |
| Name on certificate | Verified profile for certificate issuance | Certificate PDF, verification page |
| Assessment score | Grading/Assessment Service | Progress, Certificate, Partner reports |
| Completion status | Learning Progress Service | Analytics warehouse, dashboard |
| Address at transaction time | Transaction/document system | Accounting reports, document archive |
| Consent status | Consent/Preference Service | Marketing worker, SDK, processor |

Choosing the SoR is not just about where data appeared "first". Determine:

- Which fields may be self-edited, and which require verification by an accountable unit?
- Are there multiple valid values depending on purpose and time?
- Did the record originate from the subject, an educational institution, or a competent authority?
- Must history be preserved and adjusted via an append/adjustment record?
- Who decides when two sources conflict?

Editing a **read-only copy** and letting source synchronization overwrite it again is a common failure.

## 7. Designing Rectification Request Channels and User Experience

A learning platform should offer at least two appropriate intake paths:

1. **Self-service** for editable fields like email or phone number, with verification and impact controls.
2. **Reviewed requests** for legal names on certificates, assessment scores, data originating from third parties, or when users can no longer access their accounts.

The interface should help users understand:

- What current data the organization is using (within permitted display scope)?
- **Which field** the user wants to fix and **to what value**?
- Is an explanation/evidence required and why?
- Which features will be affected by the change?
- Where are the follow-on handling channel, request ID, and status?
- When full rectification is impossible or only partial, are reasons and a feedback channel provided?

### 7.1. Sample UI Text for Rectification Requests

> **Request Information Correction**
>
> You can update certain contact details directly in your account. If you notice an inaccuracy in your certificate name or learning records, please submit a request via **[actual platform channel]**, specifying the information to check and the reason. We will verify as needed, process according to applicable regulations, and notify you of the result or why full correction cannot be performed.

This is an **academic template** and must not be published verbatim with placeholders. Specific deadlines, evidence types, and workflows must reflect actual policies, laws, and systems.

### 7.2. Avoid "Obstructive" Patterns or Excessive Data Collection

- Do not force users to upload ID card photos for every typo verifiable via their current account.
- Do not force someone locked out of their account to log in using an impossible method.
- Do not use statements like "all system-generated data is accurate and uneditable" to invalidate requests.
- Do not force users to create a new account to fix an old value; doing so spawns duplicate copies and breaks linkages.
- Do not display other people's data inside "suggested duplicate profile" forms.

## 8. Risk-Based Verification of Identity and Rectification Evidence

Requests to change emails, grades, or identity profiles can be abused to take over accounts or tamper with others' records. **Verification must be proportionate** to the consequences of the operation.

| Modification type | Primary risk | Control examples |
| --- | --- | --- |
| Display name not used for certification | Impersonation or inappropriate content | Valid login session and data validation |
| Login email | Account takeover, missed notifications | Verify control of new address, protect current session |
| Recovery phone number | Account recovery takeover | Sensitive info change verification workflow |
| Name on certificate | Misattributing achievement to identity | Appropriate evidence, authorized reviewer approval |
| Grades or results | Academic/fraud manipulation affecting multiple people | Cross-check submissions, rubrics, grading history |
| Learner ID / tenant | Exposing/altering others' data | Never allow clients to modify identifier keys |
| Info from partners | Scope of responsibility mismatch | Confirm source and coordination agreement |

Do not rely solely on a name, email, or ID **self-declared** by the requester. Conversely, if reliable evidence already exists in the system, do not repeatedly ask for unnecessary documents.

### 8.1. Representation Authority and Children's Data

When a parent or representative requests rectifying a child's data, verify authority and specific conditions under applicable law. Do not infer that anyone sharing a surname, address, or login has the right to edit every record.

If a group submission involves multiple learners, editing A's fields must not corrupt the data or rights of B and C.

## 9. Standardizing the Rectification Request Workflow

```mermaid
flowchart TD
    A["User detects wrong data"] --> B["Self-editable?"]
    B -->|"Yes"| C["Authenticate, validate policy/data type"]
    B -->|"No"| D["Intake request, assign ID and timestamp"]
    C --> E["Write to authoritative source"]
    D --> F["Verify subject and authority"]
    F --> G["Analyze purpose, context, and evidence"]
    G --> H{"Sufficient basis to rectify?"}
    H -->|"Need clarification"| I["Request reasonable info / consider restriction if appropriate"]
    I --> G
    H -->|"Yes"| E
    H -->|"Cannot due to legitimate reasons"| J["Notify reasons, handle possible parts, and next channel"]
    E --> K["Emit events/instructions to update related copies"]
    K --> L["Reconcile caches, search, analytics, processors, outputs"]
    L --> M{"All mandatory targets reached?"}
    M -->|"Not yet"| N["Track errors, retry, mitigate risks"]
    N --> L
    M -->|"Reached"| O["Respond with results, store minimal evidence"]
```

Real-world workflows must check applicable laws and deadlines for each request; not every field is self-editable or automatically rejected if initial evidence is lacking.

### 9.1. Steps with Accountable Owners

1. **Intake:** classify data and issue; log timestamp, channel, scope.
2. **Verify:** identity/authority at an appropriate level, avoiding exposing others' info.
3. **Locate source:** use the data map to find original records, copies, and recipients.
4. **Assess:** which data is wrong, reliability of evidence, is there a dispute or history to keep?
5. **Decide:** rectify, supplement, mark disputed, apply restriction when conditions apply, or notify reasons why it cannot be fixed.
6. **Execute:** update the true SoR and dependent mechanisms without letting stale events overwrite.
7. **Reconcile:** check outcomes across all in-scope targets, including vendors.
8. **Respond:** state fixed fields, remaining parts, reasons, and next steps.
9. **Audit:** keep sufficient evidence without copying full documents or sensitive records.

## 10. Request Statuses: Do Not Equate "Submitted" with "Corrected"

| Illustrative status | Meaning | Transition condition |
| --- | --- | --- |
| `received` | Request received | Assigned ID, timestamp, initial triage |
| `verification_pending` | Authority verification needed | No sensitive edit access granted yet |
| `assessment_pending` | Cross-checking sources/evidence | Assigned owner and deadline |
| `disputed` | Accuracy currently contested | Assess restriction measures if law applies |
| `approved_for_correction` | Scope to fix determined | Decision and targets defined |
| `source_updated` | Authoritative source changed | Copies may not be complete yet |
| `propagation_pending` | Syncing/notifying recipients | Retries and per-target status active |
| `partially_completed` | Some targets unfinished or have exceptions | Needs remediation/explanation |
| `verified_completed` | Reconciled across approved scope | Evidence and response ready |
| `not_correctable_with_reason` | Cannot rectify for reviewed legitimate reasons | Appropriate notice and next path provided |

Do not allow arbitrary transitions from `received` to `verified_completed` without verification. Conversely, do not pretend to fix accurate data: **a decision not to rectify for legitimate reasons must also be logged, explained, and protective of related rights**.

## 11. Choosing a Rectification Method by Data Type

There are at least five technical/business strategies:

| Method | When to use | Risks to control |
| --- | --- | --- |
| **Update current value** | Verified current email, contact number | Stale cache/processor state, account takeover |
| **Supplement data** | Incomplete name, missing mandatory elements for purpose | Over-collection, altering historical values |
| **Record adjustment / correction event** | Issued certificates, business results needing an audit trail | Old copy stays public, new copy unused |
| **Mark as disputed** | Exam scores or evaluation data not yet conclusive | Continuing to use disputed data in risky decisions |
| **Fix mapping / lineage** | A's data wrongly assigned to B | Exposing/tampering with another's profile, wrong reports |

Fixing a record does not mean erasing change history. **There are cases where originals must be retained under obligation**, yet the original's purpose must be protected so it is not used as current data.

### 11.1. Example: Digitally Signed Certificates

If a name on a digitally signed PDF certificate is wrong, patching a few bytes directly breaks signature integrity. A suitable solution may be:

1. Verify the correct name and request authority.
2. Mark the old certificate **no longer valid for use** in the verification system where appropriate.
3. Issue a corrected certificate with a new ID/version and fresh signature.
4. Link the correction history, protecting the old copy under obligations.
5. Update the certificate verification page and notify relevant recipients within necessary scope.

This is a combined business and legal design decision, **not a mandatory uniform rule for every certificate**.

## 12. Assessing Accuracy of Grades and Academic Decisions

A grade is **personal data concerning the learner**, yet correcting grades requires a verification workflow different from fixing typos.

Questions:

- Was a submission mistakenly matched to the wrong learner?
- Was there a calculation, import/export, rounding, or late-submission handling bug?
- Was the correct version of the grading rubric applied?
- Is the result an arithmetic error of fact or a professional evaluation under dispute?
- Is there data belonging to others, instructors, or independent evaluators?
- Were significant decisions already made based on the grade that need review?

For example, if the current score is 65 because the system omitted 20 essay points already graded by the instructor, rectification has a technical basis. If the learner disagrees with professional feedback, use an appeal channel and record the outcome rather than letting the learner pick a value.

### 12.1. A Dispute Is No Reason to Ignore Rights

If facts are not yet established, **verify, log the dispute status, and consider measures regarding data usage** under applicable law. Under GDPR, Article 18(1)(a) provides a mechanism to restrict processing during accuracy verification when conditions are met.

Do not declare "system-generated data is always accurate" or "any data a user objects to must be deleted immediately". Both lack analysis.

## 13. Data Field Modeling: Timestamps and Versions

A table with only `student_id` and `email` fails to capture scenarios where multiple updates compete.

A record can distinguish:

```yaml
recordId: profile-student-demo
subjectRef: subject-demo
field: contactEmail
currentValue: learner-new@example.test
version: 8
validFrom: "2026-11-20T09:00:00Z"
sourceSystem: identity_service
verificationLevel: verified_control_of_new_email
sourceRequestRef: rectification-request-104
lastCorrectionAt: "2026-11-20T09:00:00Z"
downstreamStatus:
  notification_service: verified
  support_system: pending
```

**This template is solely to illustrate structure**, not advice to put real email addresses into logs, audit tables, or guides. For sensitive data, evidence should generally be stored by reference with restricted reading of pre/post-correction values.

### 13.1. Valid Time vs. Transaction Time

Distinguish:

- **Valid time:** from when the value is considered true in the business domain.
- **Transaction time:** when the system recorded or modified the data.
- **Review time:** when the verification decision was made.
- **Propagation time:** when each copy/recipient applied the update.

If a grade is corrected on Nov 20 for a bug occurring since October, the system may need to fix derived decisions made between the two dates. Do not merely update `updated_at` and ignore already-issued reports or certificates.

## 14. Safe Database Updates: Preventing Stale Overwrites

PostgreSQL example illustrating **optimistic concurrency** to prevent an old request from overwriting newer information:

```sql
-- PostgreSQL example, simulated data and table names.
UPDATE student_profiles
SET
    contact_email = :verified_new_email,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE student_id = :verified_student_id
  AND tenant_id = :authorized_tenant_id
  AND version = :expected_version
RETURNING student_id, version;
```

A returned row only proves the conditional update occurred; **it does not by itself prove caller authority**, new email verification, or synchronization to other places.

If no rows are returned:

- The version may have changed; re-read state and evaluate the conflict.
- The tenant or ID may be wrong; do not reveal the existence of others' data.
- Do not drop the `version` check just to "make it pass".
- Verify which party has authority to modify this field.

Updates should occur inside a transaction paired with writing a **correction event/outbox** to avoid "DB updated but sync event never emitted".

## 15. Synchronizing Stores and Derived Data

A correction must be traced across **the data map**, not just a single service.

```mermaid
flowchart LR
    U["Learner / valid representative"] --> R["Request portal"]
    R --> V["Verify and decide correction"]
    V --> S[("Source of Record")]
    S --> O["Transactional Outbox"]
    O --> E["Correction Event Bus"]
    E --> C["Cache / Search"]
    E --> N["Notification / CRM"]
    E --> W["Warehouse / Analytics"]
    E --> P["Processor / Third party per responsibility"]
    C --> Q["Reconciliation"]
    N --> Q
    W --> Q
    P --> Q
    Q --> A["Response and minimal audit"]
```

### 15.1. Each Target Has Different Checks

| Target | Typically must check | Pitfalls |
| --- | --- | --- |
| Source database | Updated right value, record, tenant, and version? | Fixing wrong person or wrong source |
| Replica / cache | Refreshed/evicted stale version? | UI shows old data even after source updated |
| Search index | Reindexed fields holding old value? | Search results still display wrong data |
| Object / PDF | Reissued/corrected document? | Editing breaks signatures or loses history |
| Email provider | Name/address for next sends updated? | Continuing to send to old email, leaking data |
| CRM | Partner received and applied change within scope? | Only acknowledged receipt, not yet fixed |
| Warehouse | Do views/derived datasets need updates or historical flags? | Rebuilding stale value in batch jobs |
| Dashboard | Displays accurate value or disputed warning? | Exported reports still treated as current |
| Backup / snapshot | Does restore bring back old state? | Reintroducing wrong data after recovery |
| Logs / audit | Must history be preserved for purpose and access control? | Rewriting all logs breaks evidence or leaks sensitive values |

**Do not assume by default** that all logs and snapshots must be rewritten immediately. Analyze the purpose of historical records, obligations, backup policies, access rights, and how to restore correct state after an incident. Yet never keep treating an old value as current once established to be wrong.

## 16. Asynchronous Coordination: Events Must Not Introduce New Drift

Example of a verified email correction request:

1. Identity Service updates `email` from v7 to v8.
2. Transaction writes `CorrectionApproved` to outbox.
3. Notification Service and CRM receive the event and update their copies.
4. An old data export job still carrying email v7 arrives late.
5. Without version checking, the stale job could overwrite v8 and reintroduce wrong info.

### 16.1. Illustrative Event Contract

```json
{
  "eventType": "PersonalDataCorrected",
  "correctionId": "CORR-DEMO-104",
  "subjectRef": "scoped-subject-id",
  "dataClass": "contact_email",
  "sourceVersion": 8,
  "effectiveAt": "2026-11-20T09:00:00Z",
  "originSystem": "identity_service",
  "targetHint": "authorized-consumer-scope"
}
```

Pass **references and versions** rather than broadcasting full old/new emails across the event bus if consumers can fetch protected data via authorized APIs. If values must be transmitted to update, limit recipients, protect channels, retention, and logs.

### 16.2. Required Technical Properties

- **Idempotency:** processing the same `correctionId` multiple times creates no duplicate/wrong records.
- **Monotonic versioning:** never apply an event with a version lower than stored state.
- **Transactional outbox:** never lose events when DB commits but the queue fails.
- **Retry + dead-letter:** resilient tracking and error handling.
- **Reconciliation:** verify targets after events, not just "published" status.
- **Scoped identity:** references scoped to tenant and subject, exposing no other users.
- **Block write-backs:** partner batch imports do not treat stale data as authoritative.

## 17. TypeScript Example: Planning and Checking Modifications

The following snippet illustrates separating **a verified decision** from **technical tasks to execute**. It is not a tool to adjudicate legal requests automatically.

```ts
type Target = "identity" | "search" | "notification" | "crm";

type VerifiedCorrection = {
  requestId: string;
  subjectRef: string;
  tenantId: string;
  field: "displayName" | "contactEmail";
  verified: true;
  approved: true;
  sourceVersion: number;
  newValueRef: string; // Reference to protected value.
};

type Task = {
  target: Target;
  correctionId: string;
  sourceVersion: number;
  status: "queued" | "applied" | "failed" | "not_applicable";
};

function planCorrection(
  request: VerifiedCorrection,
  mappedTargets: readonly Target[],
): Task[] {
  // Backend must authenticate and verify approved before calling.
  const unique = [...new Set(mappedTargets)];
  return unique.map((target) => ({
    target,
    correctionId: request.requestId,
    sourceVersion: request.sourceVersion,
    status: "queued",
  }));
}

function shouldApplyVersion(
  incomingVersion: number,
  storedVersion: number,
): boolean {
  return Number.isInteger(incomingVersion)
    && incomingVersion > storedVersion;
}

function isReconciled(tasks: readonly Task[]): boolean {
  return tasks.length > 0 && tasks.every((t) =>
    t.status === "applied" || t.status === "not_applicable",
  );
}
```

**Limitations of this example:**

- The type `verified: true` does not itself verify identity; object creation must sit behind a trusted workflow.
- `mappedTargets` must come from an approved data map/backend, not declared by the client.
- `not_applicable` needs a verified reason, not a way to skip a failing target.
- Do not pass `newValueRef` if the reference can be used to read unauthorized data.
- Versions need a **consistent scope**: per subject, field, source, and tenant; do not mix version sequences across unrelated systems.
- Assessing sources, controlling historical documents, exceptions, and others' rights still requires the business layer.
- To conclude completion, besides task status, **actual data at mandatory targets** must be verified.

## 18. TypeScript Tests: Preventing Overwrites and Missed Targets

Example using Vitest to illustrate unit testing; assumes functions from the previous section are exported from an application module.

```ts
import { describe, expect, it } from "vitest";

describe("personal data rectification", () => {
  it("rejects stale versions", () => {
    expect(shouldApplyVersion(7, 8)).toBe(false);
    expect(shouldApplyVersion(8, 8)).toBe(false);
    expect(shouldApplyVersion(9, 8)).toBe(true);
  });

  it("creates one task for each distinct mapped target", () => {
    const request: VerifiedCorrection = {
      requestId: "CORR-104",
      subjectRef: "subject-demo",
      tenantId: "tenant-demo",
      field: "contactEmail",
      verified: true,
      approved: true,
      sourceVersion: 8,
      newValueRef: "vault-value-104",
    };
    const tasks = planCorrection(
      request, ["identity", "search", "search", "notification"],
    );
    expect(tasks).toHaveLength(3);
  });

  it("does not close when a mandatory target is still pending", () => {
    expect(isReconciled([
      {
        target: "identity", correctionId: "CORR-104",
        sourceVersion: 8, status: "applied",
      },
      {
        target: "crm", correctionId: "CORR-104",
        sourceVersion: 8, status: "queued",
      },
    ])).toBe(false);
  });
});
```

These test only **orchestration logic**. Integration tests must confirm the record is genuinely corrected for the right person, caches are refreshed, processors apply the change, stale data does not return after import/replay/restore, and the response to the subject carries evidence. In production, add access controls, network failure handling, transactions, timeouts, tenant isolation, and log lifecycle management.

## 19. Data Disputes and the Risk of Making Decisions on Wrong Information

Not every request can be concluded immediately. While data is disputed, the biggest risk is sometimes **continuing to use it to make decisions** before verification.

Examples:

- Final grade is disputed yet the system automatically denies certificate issuance.
- Wrong birth date causes a learner to be misclassified into the wrong age group.
- Fraud alert record may be linked to the wrong account.
- "Dropout risk" analytics model uses incomplete or inaccurate source data.

A design may store `accuracy_under_review` for a field/dataset, then determine **which activities must be restricted** if law and risk levels require. Do not assume "disputed" = "every process must stop" or "just fixing the UI display is enough".

### 19.1. Evaluating Evidence

| Evidence | What it can prove | Limitation |
| --- | --- | --- |
| Subject declares new value | A request requiring review exists | Does not prove all other data is wrong |
| Verification of email control | User controls the new email | Does not prove they have the right to alter grades |
| Submission and rubric | Source to check grading | May still require professional evaluation |
| Versioned import logs | Pinpoints cause of ingestion error | Logs may be incomplete or mis-scoped |
| Signed documents | Document state at a point in time | Current changes may need adjustment rather than rewriting history |
| Third-party confirmation | Helps reconcile copies | Must verify whether the third party has authority/complete data |

Do not retain copies of verification documents indefinitely inside tickets. If evidence must be kept, apply appropriate purpose, access control, and retention periods.

## 20. Managing Processors and Independent Recipients

Under Article 13 of the Vietnamese Law, the controller or controller-and-processor must handle rectification as prescribed and request processors/third parties to rectify where relevant. Under GDPR, Article 19 sets out the duty to notify recipients to whom data was disclosed within prescribed scope and exceptions.

### 20.1. Delegating Does Not Mean Completed

A workflow should distinguish:

| Status | Meaning |
| --- | --- |
| `sent` | Notification/correction request sent to recipient |
| `acknowledged` | Recipient confirmed receipt |
| `applied` | Recipient reported fix/application done |
| `verified` | Reconciled or necessary evidence obtained |
| `failed` | Not executed, needs retry or incident handling |
| `exception_reviewed` | Assessed limit/exception, not automatically treated as fixed |

Contracts and processor registers should state **how rectification instructions are received, record identifiers, cooperation deadlines, result confirmation, handling of copies, and end-of-contract procedures**.

### 20.2. Recipients Are Not Always Processors

If a platform sends progress to a partner school so the school independently decides scholarship awards, that school may hold **independent** roles and obligations. Evaluate the relationship and communication mechanism appropriately, without promising "we can fix all data at every partner" if lacking that authority or capability.

However, lacking direct edit rights at an independent party does not waive the responsibility to **identify, notify, and coordinate within the proper scope under applicable law**.

## 21. Practical Story: Fixing a Name on an Issued Certificate

### 21.1. Context

Learner H has two states of data:

- Profile shows the right name after self-editing.
- The old PDF certificate still shows the wrong name and carries a public verification code.
- The search index still searches by the wrong name.
- A partner school previously received an achievement report.

### 21.2. Analyzing the Errors

| Component | Status | Workflow to inspect |
| --- | --- | --- |
| Profile Service | Correct | Verified value with version |
| Certificate Service | Wrong | Name source, signature, correction/re-issuance workflow |
| Verification page | Wrong | Invalidate/mark old copy, link new copy |
| Search index | Stale | Reindex by right version |
| Partner report | Contains old name | Notify/coordinate per role and obligations |
| Analytics | May have linked data | Check if name or derived identifiers need correction |
| Backup | Has old snapshots | Restore must not revert wrong value as current |

### 21.3. Resolution Sequence

1. Intake the correction request, verify the right learner.
2. Cross-check name evidence per certificate procedures.
3. Determine which certificate copy is currently valid; record the correction decision.
4. Reissue/correct appropriately and update the verification service.
5. Refresh the search index, active pages, and notify relevant recipients.
6. Track that partners received and applied the request where responsible.
7. Test that a new query does not return the old certificate as currently valid.
8. Reply to the learner with corrected scope, pending parts, and how to verify.
9. Store minimal evidence without releasing unnecessary personal data.

### 21.4. Pass/Fail Criteria

- **Pass:** new certificate has correct name, valid signature/version; verification page reflects accurate status; search no longer treats old name as current; partner coordination records show outcomes; learner response is truthful.
- **Fail:** UI shows fixed name yet old certificate still verifies as valid; partner has not acted yet ticket marked done; nightly import job overwrites with wrong name; another learner's profile altered due to ID bug.

## 22. End-to-End Testing Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| RECT-01 | Learner self-edits display name within permitted scope | Correct source and version updated |
| RECT-02 | User edits login email without verifying control | Prevent takeover or redirecting sensitive notices |
| RECT-03 | Learner A edits learner B's data via ID in URL | Backend rejects without exposing B's profile |
| RECT-04 | Tenant A account attempts to edit tenant B record | Rejected by record and tenant isolation |
| RECT-05 | Request to fix child's data via representative | Verify authority, do not guess relationship |
| RECT-06 | Name on certificate wrong due to input typo | Corrected/reissued per workflow, old copy governed |
| RECT-07 | Exam score dispute not yet concluded | Status logged, verified per academic process |
| RECT-08 | Score wrong due to proven calculation bug | Source fixed, necessary derived outputs recalculated |
| RECT-09 | Request refused for legitimate reasons | Reasons/scope notified per law, not silently closed |
| RECT-10 | Source DB fixed yet cache remains stale | Do not mark overall case completed |
| RECT-11 | Search index uses old name | Reindex or exclude stale version |
| RECT-12 | CRM received request yet hasn't updated | Status remains other than `verified_completed` |
| RECT-13 | Stale event version arrives after newer version | Does not overwrite current value |
| RECT-14 | Single event received multiple times | Does not create duplicate edits, wrong versions, or uncontrolled resends |
| RECT-15 | Queue fails after DB committed | Outbox/retry ensures eventual reconciliation |
| RECT-16 | Nightly ETL job re-ingests old name | Detect stale source and block write-back |
| RECT-17 | Transaction document preserves address at time of occurrence | Distinguishes accurate history from current address |
| RECT-18 | Grade fix affects issued certificate | Review workflow evaluates and reissues/corrects where appropriate |
| RECT-19 | Group submission contains multiple people's data | Does not alter others' data out of scope |
| RECT-20 | Learner can no longer log in | Alternative intake and verification channel exists |
| RECT-21 | Email sent to wrong address prior to correction | Assess breach risk, mitigate, and fix affected flow |
| RECT-22 | Name fixed yet old export file remains in use | Identify recipient scope and act per obligations |
| RECT-23 | Backup restore brings back wrong data | System replays correction events / reconciles |
| RECT-24 | User submits evidence with excessive sensitive info | Do not over-retain, protect channel/evidence |
| RECT-25 | Procedurally valid request nears statutory deadline | Deadline alert and valid extension workflow when needed |
| RECT-26 | User requests verification of outcome | Clearly states fixed fields and unfixable parts |
| RECT-27 | Target system omitted from data map | Testing catches missing scope and remediates |
| RECT-28 | Independent recipient governs its own purpose | Do not promise fixing everywhere; assess coordination per law |

**Each test case** must state preconditions, environment, simulated data, legal/policy scope, actions, expected results, and end-to-end evidence. Merely checking HTTP 200 responses does not prove the right was fulfilled.

## 23. Checking Deadlines and Response Quality

Within the scope cited in **Article 5(3) of Decree 356/2025/NĐ-CP**, milestones of 02 working days to respond, 10 days to execute, 15 days when requiring a processor/third party to rectify, and a single extension of up to 10 days are key operational parameters in Vietnam. Verify **the exact starting trigger, procedural validity conditions, and extension notification** under regulations, rather than simply adding days in source code.

### 23.1. What a Deadline Record Should Contain

```yaml
requestId: CORR-DEMO-104
rightType: rectification
jurisdiction: VN
receivedAt: "2026-11-20T09:00:00Z"
proceduralValidity: to_be_verified
acknowledgement:
  status: pending
  dueRuleRef: VN_DECREE_356_ART_5_P3
execution:
  status: pending
  requiresThirdParty: true
  dueRuleRef: VN_DECREE_356_ART_5_P3
extension:
  requested: false
  approved: false
  reasonRef: null
ownerRole: rights_operations
```

**Do not turn illustrative fields into legal determinations.** Real systems must clarify working-day calendars, valid receipt times, timezones, conditions, exceptions, extension scopes, and approvers.

### 23.2. What Should a Completion Response Include?

- Identify the request and data reviewed within scope.
- State what was fixed, supplemented, or corrected and effective date, avoiding unnecessary sensitive data display.
- State what remains pending at processors/partners, if any, and next steps.
- Explain cases where rectification is impossible due to legitimate reasons under law.
- Provide contact, complaint, or review request channels under applicable regulations.
- Protect the response channel so sensitive details are not sent to unverified emails.

**Do not say "all data fixed" when only the source table changed.** Conversely, if a historical record is validly retained, distinguish it from the corrected current data.

## 24. Incident Tracking, Risks, and Privacy by Design Improvements

A rectification error can reveal broader system problems:

- Input fields lacking format validation or wrong ID entry.
- No clear authoritative data source.
- Data copied to many places without lineage.
- Missing record/tenant-level access controls.
- ETL using `SELECT *` and copying unnecessary contact fields.
- Processors lacking a channel to receive rectification requests.
- Restore jobs failing to replay post-snapshot updates.
- Critical decisions relying on data without verified quality.

If wrong data caused a leak, granted wrong permissions, or caused harm, invoke **incident response workflows and related obligations**, rather than treating it as just a fixed typo.

### 24.1. When to Conduct a Privacy Impact Assessment?

Consider an appropriate impact assessment when:

- The system processes sensitive data or children's data.
- Wrong names/identifiers could leak profiles across tenants.
- Wrong data affects automated decisions with significant impact.
- Multiple recipients and data stores prevent synchronous updates.
- An inference algorithm produces hard-to-verify personal labels.
- Rectification workflows require collecting high-risk identity documents.
- Source/accuracy cannot be verified yet data is still used for decisions.

**Improve at the root:** collect less data, design purpose-aligned validation, standardize identity, restrict copies, establish data lineage, versioning, and clear rights workflows from the beginning.

## 25. Metrics to Know Whether Rectification Works in Substance

| Metric | Meaning | Avoiding misinterpretation |
| --- | --- | --- |
| % requests triaged with owner | Intake and assignment capability | Having an owner does not prove correction |
| Time from receipt to acknowledgement | Procedural milestone tracking | Use accurate working calendars/applicable laws |
| Time from approval to SoR update | Technical execution efficiency | Excludes recipients |
| % targets reconciled | End-to-end coverage | Must know actual total targets |
| Open requests by risk level | Remaining backlog | Do not count closed tickets alone |
| Overwrite bugs from stale events | Sync quality | Zero count might reflect lack of monitoring |
| Repeated data disputes | Source/grading quality | Distinguish substantiated vs. resolved complaints |
| % unrectifiable requests with explanation | Outcome transparency | Do not use exception labels to close quickly |
| Data regression bugs after restore | Recovery quality | Requires verified drills |
| Data fields lacking an owner | Governance risk | Coverage metric, not violation count |

Set alert thresholds and internal SLAs by risk and regulation; do not treat "99% closed" as proof of fulfilling all rights if the remaining 1% causes severe wrongful decisions.

## 26. Rectification Implementation Checklist

- [ ] Data subjects have accessible channels to view and request data rectification.
- [ ] Alternatives exist for users unable to log in and for authorized representatives.
- [ ] Verification workflows match data type without over-collecting ID documents.
- [ ] Every field has an owner and authoritative source by purpose.
- [ ] System distinguishes current values, point-in-time history, and disputed data.
- [ ] Review workflows exist for grades/certificates/signed documents without uncontrolled edits.
- [ ] Appeal or evidence-review mechanisms exist if the true value cannot yet be concluded.
- [ ] Assessed capability to restrict usage when data is disputed under applicable law.
- [ ] APIs prevent modifying data belonging to other users or tenants.
- [ ] Databases use transactions and versioning to prevent overwriting newer changes.
- [ ] Outbox/idempotent events, retries, and reconciliation cover dependent systems.
- [ ] Data map includes caches, search, warehouses, object stores, CRM, vendors, and exports.
- [ ] Processor contracts or workflows can receive, execute, and confirm requests.
- [ ] Backup/restore does not revert corrected data back to stale values as current.
- [ ] Statuses distinguish assignment, execution, and verified completion.
- [ ] Clear responses provided when unable to rectify for legitimate reasons.
- [ ] Deadlines configured per right type, law, and verified procedural conditions.
- [ ] Correction evidence avoids over-retaining old/new values or sensitive documents.
- [ ] Tests cover cross-tenant, stale events, offline jobs, unresponsive processors, and restores.
- [ ] Privacy notice accurately describes rights, contact channels, conditions, and actual workflows.

## 27. Self-Check Questions and Exercises

### Questions

1. Why does "outdated" data differ from "wrong from the start"? Give examples of contact emails and historical invoices.
2. What forms of rectification does Article 13 of Law 91/2025/QH15 allow data subjects to exercise?
3. Why is a user entering a new value not always sufficient to change an exam result?
4. When one field resides across five databases, how do you identify the **source of truth**?
5. If CRM still holds the old email, why can't you declare the rectification request system-wide complete?
6. What bug does monotonic versioning prevent when events arrive out of order?
7. When reissuing a digitally signed certificate, why shouldn't you edit the old file directly?
8. When a grade is disputed, when should processing restriction during verification be considered?
9. Why shouldn't ID card photos be demanded by default for every data entry typo?
10. What handling milestones does Decree 356/2025/NĐ-CP specify in Article 5(3), and what conditions require attention?
11. What type of risk beyond accuracy can arise if an email was previously sent to the wrong address?
12. What is the difference between `acknowledged`, `applied`, and `verified` at a processor?
13. If a backup restore brings back stale pre-correction data, which step needs improvement?
14. When asked to fix an output involving multiple individuals, what permission control is mandatory?
15. Why does an HTTP 200 test not prove all copies of data have been rectified?

### Practical Exercise

An online learning platform has:

- `identity_db`: name, email, phone, learner identifier.
- `learning_db`: submissions, scores, and progress.
- `certificate_service`: signed PDF certificates and verification page.
- `analytics_warehouse`: course aggregations and learner reports.
- `notification_provider`: name and email used for messaging.
- `partner_school`: partner receiving grade reports.
- `backup_archive`: scheduled snapshots.

Learner A requests: **"The name on my certificate is off by one character, my final exam score is lower than the score notified to me, and my current email has changed."**

Tasks:

1. Classify into **three separate rectification requests**, stating evidence and the authoritative confirmer for each.
2. Build a table: **field → SoR → copy locations → fix scope → owner → evidence**.
3. Propose a workflow preserving integrity of signed certificates and issuing a corrected version.
4. Establish a policy for disputed scores, explaining conditions to continue or restrict usage during verification.
5. Write at least **eight test cases**, including cross-tenant, unverified new email, stale event overwrite, partner report, cache, certificate verification, restore, and unresponsive vendor.
6. Design statuses per request and deadlines under applicable law; define when "completed" can be reported.
7. Describe how to retain necessary evidence without over-storing ID documents or others' info.
8. If the wrong score is found to have caused a certification denial, propose steps to assess impact and remediate derived decisions.

**Evaluation criteria:** Solutions must demonstrate **which data is wrong, who verifies the facts, where it is fixed, which copies need correction, which recipients require coordination, when reconciliation is considered complete, and how the learner is notified**.

## 28. Key Takeaways and References

- **The right to rectification is not an arbitrary overwrite right.** Purpose, time, source, and evidence govern the value to fix.
- **Accuracy is a lifecycle-wide principle.** Wrong data can cause wrong decisions or disclosure risks.
- **Vietnam sets rules in Articles 3, 4, and 13 of Law 91/2025/QH15**, along with procedures in Article 5 of Decree 356/2025/NĐ-CP.
- **GDPR has Article 16 on rectification**, along with provisions on accuracy, processing restriction, and recipient notification.
- **Fixing the source is not enough:** caches, search, warehouses, certificates, vendors, and recovery mechanisms must be reconciled.
- **When facts are disputed**, mechanisms to evaluate and restrict usage are needed if applicable conditions require, rather than arbitrarily changing or ignoring.
- **Sending an instruction differs from executing and verifying it.** Evidence must reflect real outcomes.
- **Privacy by Design prevents errors at the source** via validation, authoritative sources, minimal data, versioning, and clear rights workflows.

**Official sources for verification when applying:**

1. [Law on Personal Data Protection No. 91/2025/QH15](https://congbao.cdnchinhphu.vn/CongBaoCP/VanBan/2025/6/45578/57730-1-2025971-97291-2025-qh15.pdf), especially Articles 3, 4, and 13 (Official Gazette of the Government).
2. [Decree 356/2025/NĐ-CP](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/01/356-nd.signed.pdf), especially Article 5(3) on procedures for requests to view/rectify/provide personal data (Government Legal Documents Portal).
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), especially Articles 5(1)(d), 12, 16, 18, and 19 (EUR-Lex).
4. [European Data Protection Board](https://www.edpb.europa.eu/) — guidance on GDPR application and data subject rights.

Lesson content is for educational and system design guidance. During real deployment, verify fully against applicable laws, procedures, sector obligations, and organization-approved processes.

Ask yourself after every request: **"Have we verified what was wrong, fixed the right source, synchronized downstream targets, preserved required history, and obtained evidence to truthfully inform the learner of the real outcome?"**
