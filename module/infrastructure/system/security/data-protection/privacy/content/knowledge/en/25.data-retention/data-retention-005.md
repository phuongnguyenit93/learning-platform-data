# Legal Holds and Deletion Exceptions

> **Chapter:** Storage and Retention  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — exploring privacy protection across the entire personal data lifecycle, from purpose specification and collection minimization to transparency notices and data subject rights. This lesson focuses on **when and how data deletion can be validly suspended, preserving strictly necessary data, restricting its use, and releasing the hold once its basis ends**.

## Learning Objectives

After completing this lesson, learners can:

1. Distinguish **retention schedules, ordinary deletion, legal holds, exceptions to erasure, preservation duties, restriction of processing**, and responsibilities for fulfilling data subject rights.
2. Explain why a legal hold **is not a right to retain all data indefinitely**, nor does it replace legal assessments of processing bases, erasure duties, transparency, or purpose limitation.
3. Identify **triggering events, authorized decision makers, grounds and related records, effective timestamps, subject/data scopes, holding parties, and termination conditions**.
4. Design a properly scoped preservation workflow with **approvals, data custodian notifications, source/copy inventories, change controls, audits, and periodic reviews**.
5. Resolve conflicts between holds and **scheduled deletion, individual erasure requests, consent withdrawals, contract terminations, log purges, TTLs, backups, access controls, and vendors** under applicable law.
6. Design **policies and data-state architectures** so data preserved as evidence cannot continue being exploited for routine purposes.
7. Build tests for **race conditions, wrongful deletion, wrongful holds, hold release, event replay, restore/backups, direct grants, and vendor acknowledgements**.
8. Apply concepts in an **online learning platform** case study involving a grade dispute, learner complaint, and erasure request.

## 1. Opening Scenario: A Learner Requests Erasure While Records Relate to a Dispute

A learning platform stores learner progress, exams, certificates, and support history. An approved retention policy specifies that certain data groups are deleted when no longer needed for their purpose and no valid retention ground remains.

Learner A submits an account deletion request. At the same time:

- The school has a dispute regarding A's assessment results.
- Authorized staff are evaluating whether to preserve **the submission, grading outputs, rubric version, and grade-edit logs** to verify the facts.
- An automated job is preparing to delete submissions past ordinary retention.
- A support team wants to play it safe by placing a **legal hold** on the entire account, all logs, and all copies for every learner in the same class.
- An OCR vendor received the relevant scan, while analytics holds derived score records.

Deleting everything immediately could destroy records genuinely obligated for preservation where valid grounds exist. Retaining everything indefinitely creates risks of **over-retention, out-of-purpose access, failure to honor rights properly, and an expanded breach surface**.

**The right approach** is not a binary choice between “DELETE ALL” and “KEEP ALL”. You must determine whether **a specific obligation or valid basis to retain exists**, which record subset needs preservation, who decides, review/termination conditions, which data must still be deleted or restricted, and how to respond honestly.

In this hypothetical example, authorized reviewers may determine **the relevant exam, rubric, grading record, and audit entries needed for verification** must be preserved; video watch history, device telemetry, marketing profiles, or unrelated tickets do not automatically fall in scope.

**Core message:** a legal hold is a **targeted preservation control with a defined purpose, conditional lifetime, and restricted access**, not a “blanket exemption from deleting personal data”.

## 2. Concepts That Must Be Distinguished

### 2.1. Core Terminology Table

| Concept | Meaning in Design | What Must Not Be Inferred |
| --- | --- | --- |
| **Retention schedule** | Rules defining when data remains needed/kept per purpose and applicable duties | One universal period across all systems and countries |
| **Deletion / erasure** | Executing data removal from processing scope per assessed requests/policies | Always instantly wiping every backup regardless of conditions |
| **Legal hold / preservation hold** | Control temporarily blocking destruction/alteration of validly preserved scope | Universal legal right to keep all records forever |
| **Deletion exception** | Valid grounds not to delete a dataset despite a request/schedule under applicable rules | Every exception is a legal hold |
| **Restriction of processing** | Limiting permitted ways data is used under applicable law/design | Equivalent to deleting data |
| **Records retention obligation** | Duty to retain a record category for a specific purpose/condition | May reuse that record for any secondary purpose |
| **Litigation preservation** | Preserving evidence tied to disputes/litigation under applicable rules | Every routine complaint triggers the same duty |
| **Evidence integrity** | Ability to identify data, integrity, provenance, and processing history | Merely copying a file into a separate folder |
| **Hold release** | Authorized decision ending or narrowing preservation requirements | Immediately wiping all data without checking remaining duties |
| **Data subject request (DSAR)** | Individual's request regarding data rights under applicable law | Can be rejected in full because one record is on hold |

### 2.2. How Does a Legal Hold Differ from Ordinary Retention?

**Ordinary retention** binds to processing purposes, record categories, start milestones, and pre-assessed end conditions. For example, an organization may keep transaction records to fulfill applicable duties or operate the service.

A **legal hold** is a decision to preserve **a specific set of data or documents** upon a qualifying event and valid basis, which may require scheduled deletion/modification **to pause specifically for the affected subset**.

A record may:

- Still be within ordinary retention, **needing no legal hold**.
- Be past ordinary retention yet under an active hold, thus **temporarily spared from deletion within scope**.
- Have no hold yet fall under an assessed **statutory deletion exception**.
- Have no exception and be past duration/purpose, thus **continuing into appropriate deletion**.
- Be **restricted in use**, without necessarily needing immutable evidentiary preservation.

### 2.3. A Legal Hold Is Not a Blanket Lawful Basis for All Processing

When deciding on a hold, authorized teams must still assess:

1. Which obligation or right to retain genuinely applies to **this exact data type, subject, and circumstance**?
2. What is the preservation purpose? Are all planned copies truly necessary?
3. Which rules resolve conflicts among competing duties and rights?
4. Are subsequent operations **restricted to preservation, inspection, dispute resolution, or related valid purposes**?
5. Must the user be informed, or is partial disclosure restricted under applicable rules?
6. Who has authority to conclude, review, and terminate the hold?

Never treat a config flag `hold=true` as **the origin of a legal obligation**. That flag only **enforces an already-assessed decision**.

### 2.4. Deletion Exceptions Extend Beyond Litigation

Depending on applicable law, data category, and relationship, grounds or obligations may exist to retain part of data to:

- Fulfill a specific legal obligation.
- Establish, exercise, or defend legal claims and disputes.
- Comply with a valid order/decision of a competent authority within scope.
- Retain transaction records or evidence per applicable requirements.
- Serve narrow statutory purposes or exceptions under strict conditions.

Yet **not every item above automatically applies in every country or to every record**. An internal request like “we might need it later” or “we want to keep analyzing” cannot replace an authorized evaluation.

## 3. Legal Perspective: Principles, Scope, and Prudence

### 3.1. Do Not Set One Generic Duration for Every Legal Hold

Preservation duties, trigger timing, notice format, scope, evidence access rights, and termination milestones **vary by law, dispute type, record class, competent authority instructions, and real facts**.

This lesson does not state that:

- Every complaint email requires keeping all data for ten years.
- Every organization may keep all data until lawsuits are impossible.
- Every hold must end after 30, 60, or 90 days.
- Every erasure request is indefinitely delayed whenever a dispute exists.
- Technology teams can treat every operational incident as a statutory legal hold.

**Timing and legal grounds** must be assessed by authorized roles, recorded in the hold file, and paired with appropriate review and release conditions.

### 3.2. Example from GDPR When Applicable

Under the GDPR framework:

- **Article 5(1)(e)** sets the purpose-bound storage limitation principle, with specific conditions for longer retention cases.
- **Article 17** governs the right to erasure within defined circumstances and limits. **Article 17(3)(e)** addresses processing necessary for the establishment, exercise, or defense of legal claims; other points of Article 17(3) carry distinct criteria.
- **Article 18** governs the right to restriction of processing under specific conditions; restriction of processing **is not a default evidence-preservation flag**.
- **Article 5(2)** emphasizes accountability across data protection principles.

Never assume that **slapping a “legal claims” label exempts all data from erasure rights**. Evaluate necessity, applicability of each condition, competing rights, safeguards, and real processing. Non-GDPR laws may differ; verify instruments in force at the time.

### 3.3. Preservation Orders, Record Duties, and Internal Requests

Distinguish:

| Request Source | Hypothetical Example | Handling |
| --- | --- | --- |
| **Clear legal obligation** | Record category mandated under applicable rules | Define specific retention rule and scope |
| **Valid order/request from competent authority** | Directive to preserve a set of documents | Verify authenticity, scope, and handling steps |
| **Potential or active dispute** | Grade complaint risking formal legal dispute | Authorized team reviews trigger, scope, and duties |
| **Investigation/incident** | Need to keep evidence for grounded review | Do not hold every record indefinitely by default |
| **Purely business desire** | “Might be useful for product” | Not a legal hold; assess purpose/retention separately |

An **investigation hold** or **operational preservation** can serve as an internal measure under its own policy; the label alone does not prove a statutory preservation duty. Distinguish them clearly in records and notices.

### 3.4. Do Not Turn Deletion Exceptions into Reuse Rights

Suppose an exam record is kept to defend a legal claim. That does not authorize:

- Using the exam to train a commercial AI model.
- Sending it to the marketing team.
- Expanding learner behavioral analytics.
- Copying it into dev or demo environments.
- Opening read access to all employees.

**Permission to preserve does not mean permission to use arbitrarily.** Enforce purpose-bound access, restrictions, grounded approvals, and audits.

## 4. Deciding Whether a Hold Is Needed

### 4.1. Decision Question Chain

1. **Trigger:** what event creates a preservation need? Which dispute, valid order, or specific obligation?
2. **Authority:** who is authorized to assess and decide? Are legal counsel, records owners, Privacy, and Security needed?
3. **Case scope:** which matter/issue is involved, including which parties and timeframe?
4. **Relevance/necessity:** which datasets, files, records, fields, and derivatives are genuinely needed?
5. **Existing retention:** under what schedule/conditions is the data currently kept, and where is deletion imminent?
6. **Competing rights:** how do erasure, rectification, restriction, opt-out requests, or other duties interact?
7. **Technical feasibility:** can destruction/overwrite pause **for the exact subset needed** while unrelated records still delete?
8. **Access restrictions:** who may view, export, and edit data during the hold?
9. **Duration/review:** when or under what condition must the hold be reviewed or released?
10. **Evidence:** how are decision source, scope, preservation actions, edits, and release proven?

### 4.2. Reference Decision Flowchart

~~~~mermaid
flowchart TD
    A[Deletion due or erasure request] --> B{Specific retention duty/basis applies?}
    B -->|Undetermined| C[Authorized review, do not create indefinite hold]
    B -->|No| D[Execute appropriate deletion per schedule/rights]
    B -->|Yes| E[Identify case, subject, dataset, period, purpose]
    E --> F{Does this data fall within preservation scope?}
    F -->|No| D
    F -->|Yes| G[Approve bounded hold and restrict processing]
    G --> H[Propagate hold to required sources and copies]
    H --> I[Verify scheduled deletion skips held data]
    I --> J[Review periodically and when triggers change]
    J --> K{Basis to retain remains?}
    K -->|Yes, scope changed| E
    K -->|Yes, scope unchanged| I
    K -->|No| L[Release hold]
    L --> M[Re-evaluate schedule, rights, obligations, and copies]
    M --> N[Execute deletion or continue lawful retention, verify]
    C --> O[Decision with timestamp/owner and risk mitigation]
~~~~

**Important note:** the “undetermined” branch neither allows auto-deleting potentially obligated evidence nor keeping data forever. An **urgent triage workflow issued by authorized teams** is required to manage risk and obligations during assessment.

### 4.3. Sample Decision Cases

| Scenario | What to Do | What Not to Do |
| --- | --- | --- |
| Learner deletes account, no remaining retention ground | Continue evaluating and executing deletion workflow | Keep because “might need support later” |
| Learner disputes grade, authorized team requests preserving grading record | Keep relevant submission, rubric, needed audits in scope | Keep all video watch history/marketing if unrelated |
| Authority sends preservation request | Verify source, authority, scope, and rules | Trust an arbitrary email and grant full data access |
| Record under retention duty independent of disputes | Apply specific retention rule and limits | Slap legal hold on all records to avoid tracking expiry |
| Dispute ends yet release not reviewed | Escalate owner to evaluate release | Leave hold dangling unreviewed |
| Exam file on hold yet user wants optional cookies deleted | Handle cookies and other groups separately if ungrounded | Blanket-deny full account erasure without classification |
| User requests rectifying seemingly erroneous data | Address accuracy alongside evidence preservation | Overwrite original evidence without versioning |

## 5. Scoping Holds: As Precise as Possible

### 5.1. Defining Attributes of a Hold

A hold should specify:

- **Case/legal matter reference:** specific matter or obligation requiring preservation, avoiding vague labels.
- **Authority & owner:** valid requester/approver, legal/records owner, and system custodians.
- **Purpose:** which records are preserved and for what exact purpose.
- **Data subjects/custodians:** learners, instructors, staff, or vendors involved.
- **Systems/data sources:** LMS grade service, object storage, email, support tickets, audits, vendors, backups.
- **Data categories and identifiers:** submissions, grading records, rubrics, grade edits, certificates.
- **Time window:** timeframe of relevant transactions/events where applicable.
- **Actions restricted:** which deletes, overwrites, purges, rotations, or edits are blocked; do not ban valid edits outside scope.
- **Processing/access limitations:** permitted personnel, tasks, and access paths during the hold.
- **Effective state and review trigger:** effective date and conditions requiring review.
- **Legal/contractual authority reference:** source of assessment, without dumping confidential details into wide tickets.
- **Release process:** who may narrow or terminate the hold, and subsequent disposition.

### 5.2. Map of “Relevant” vs. “Unrelated”

| Data Asset | Hypothetical Link to A's Grade Dispute | Evaluation Direction |
| --- | --- | --- |
| Submission versions to compare | Direct | Propose preserving under approved hold |
| Original grade, edited grade, grading history | Direct | Propose preserving with audit/integrity |
| Applicable rubric / answer key version | Explains outcome | Propose preserving needed version |
| Grade-change audit and valid actors | Proves workflow | Keep exact fields and timeframe |
| Dispute support ticket thread | Potentially direct | Review content and scope before holding |
| A's progress in unrelated courses | No apparent link | Continue separate retention/deletion |
| Whole class grades | Only potentially if proving distribution/curve logic | Assess needed aggregate/components; never hold whole class by default |
| Marketing events and device tracking | Unnecessary | Exclude from hold despite shared user ID |
| Other learners' certificate images | Unrelated | Do not expand |
| Copies sent to OCR/AI/vendors | Potentially relevant | Identify which vendors actually hold copies and under what terms |

The word **“propose”** matters: what truly needs preservation must be decided by authorized roles based on real facts. A data map is not a legal ruling.

### 5.3. Custodian and Subject Are Not Always the Same

A **custodian** is usually the person or unit managing or holding a record source. An instructor's email about a dispute may be evidence involving Learner A; the instructor is the email's custodian, A is a data subject in its content, and the email may also mention third parties.

When scoping, examine:

- Which accounts/mailboxes hold relevant information?
- Does third-party data appear?
- Can specific messages/documents be preserved instead of an entire mailbox?
- Who has authority to grant content access?
- How are copies created during evidence collection governed?

### 5.4. Collection-Level Hold vs. Field-Level Hold

Systems lacking field-level holds may rely on **object versioning or container-level retention locks**. If keeping an entire container to preserve a few items:

1. Document this explicitly as a **technical limitation**, not a legal basis to hold all data.
2. Assess moving/isolating only needed records into tightly restricted preservation storage.
3. Do not use container copies to widen read access.
4. Establish a roadmap to narrow scope and re-evaluate.
5. Track the unrelated data temporarily over-retained.

**Common mistake:** picking the easiest technical shortcut and pretending every object in the bucket is legally held.

## 6. Data Sources and Copies: Where to Keep, Where to Delete?

### 6.1. Execution Inventory

| System | May Hold Relevant Data | Coordination Needed |
| --- | --- | --- |
| **Transactional DB** | Exams, grades, grade-edit history | Record-level hold/deletion guard, version history |
| **Object storage** | Submissions, evidence files, PDFs, images | Object versioning, ACLs, lifecycle rules, copies |
| **Search index** | Searchable content and metadata | Whether derivatives are held or rebuilt; restrict access |
| **Cache/Redis** | Recently read records, query results | TTLs; never treat as an evidence store |
| **Queue/DLQ** | Grading events, delete jobs, retries | Idempotency, replay, prevent accidental deletion |
| **Analytics/warehouse** | Scores and derived history | Lineage, usage rights, content restriction |
| **Audit/observability** | Grade edits, accesses, errors | Are exact entries needed for evidence? Avoid holding all logs |
| **Email/support SaaS** | Dispute threads and tickets | Vendor agreements, permissions, exports/copies |
| **Backup/snapshot** | Pre/post-dispute data states | Restore, grounded retention, state replay, deletion criteria |
| **AI/OCR provider** | Extracted submissions or ticket summaries | Retention, logs, outputs, rights, subprocessors |
| **Dev/test/export** | Old CSVs, attachments, cloned data | Investigate unauthorized copies; exclude from default hold |
| **End-user device** | Files downloaded by users/staff | Recall limits, guidance, organizational controls |

### 6.2. Originals vs. Preservation Copies

Possible execution approaches:

- Preserve the original in place with no-delete/no-overwrite policies.
- Or create a **controlled preservation copy** when originals cannot safely stay intact in operational systems.

Neither model is universally right. Evaluate **integrity, source authenticity, security, subject rights, contracts, and evidentiary needs**.

If creating a preservation copy:

- Record source, timestamp, version, method, actor, and rationale.
- Apply integrity checks such as hashes/signatures as needed; hashes alone do not prove chain of custody.
- Restrict access and purpose; avoid raw copying across multiple environments.
- Maintain access audits and change controls.
- Plan release/deletion once grounds end, including copies of the preservation copy itself.

### 6.3. Caches and Queues Must Not Be Default Preservation Stores

Caches have TTLs/evictions and queues have retention/retries; neither guarantees evidentiary integrity. Preserve **authoritative source records or event logs** instead of trying to “freeze every cache”.

Still coordinate so that:

- Delete jobs check active holds before removing in-scope records.
- Workers do not replay delete operations queued before the hold took effect.
- Hold-release events do not allow stale queues to resurrect wrong states.
- Cache payloads do not replicate to regions/parties lacking valid purposes.

### 6.4. Backups and Non-Instant Deletion

Backups may lack record-level search/edit capabilities; appropriate steps include:

1. Identify snapshots containing in-scope held/exempt data.
2. Assess obligations to preserve specific snapshots or subsets.
3. Block routine product access to backups.
4. Bound backup retention outside permitted obligations.
5. On restore, **reapply holds and post-snapshot deletion/restriction decisions**.
6. Verify validly deleted data is not resurrected and preserved evidence is unaltered.
7. Document which copies were handled and what remains unverifiable.

Do not claim **all laws require deleting every backup instantaneously**; equally, never use backup inconvenience to keep primary operational data indefinitely.

## 7. Access Controls During a Hold

### 7.1. Preservation Does Not Mean Disclosure

A held record may **need to stay intact**, yet viewing, using, analyzing, sharing, or exporting it remains governed by purpose and authorization. A grade dispute does not entitle every support agent to read sensitive exam submissions.

Permissions to evaluate:

- **Actor:** legal/records custodian, investigator, task-authorized operator, dispute adjudicator.
- **Action:** preserve, read, export, redact, release, change scope, audit.
- **Resource:** specific records and copies.
- **Purpose:** resolving the assessed matter.
- **Context:** tenant, case, timeframe, hold status, role conflicts.
- **Approval:** approver, delegation, required preconditions.

### 7.2. Example Matrix

| Role | View Held Data | Modify Hold | Export Evidence | Delete Held Copy |
| --- | --- | --- | --- | --- |
| Authorized legal matter owner | Per scope and workflow | Propose/approve per SoD | Per authority | Never ad-hoc |
| Records administrator | Execute within scope | Per allowed workflow | Only when task requires | Only via valid release/policy |
| Privacy reviewer | Assess rights/purpose; need-to-know view | Participate in review | No blanket export by default | Cannot decide outside authority |
| Support agent | Only subset needed for own ticket | No by default | No by default | No |
| Data engineer | Assigned technical ops; avoid unnecessary reads | Cannot decide legal basis | Not via unapproved paths | Jobs must respect guards |
| External counsel/vendor | Per scope, contract, rights, security | Per delegated role | Under explicit conditions | Never act without instruction |

This is an **illustrative allocation**. Organizations must tailor roles, professional privilege, disclosure duties, and segregation of duties when implementing.

### 7.3. Restricting Processing and Separating Operational Data

While a record is preserved:

- Keep the **original version** unaltered in preservation storage if needed.
- Operational systems may still need a corrected version for proper service delivery.
- Do not mix immutable evidence copies with live display versions without version history.
- Do not use data kept solely under a hold for ongoing behavioral analytics or marketing.
- If another processing activity is also valid, evaluate **its own purpose and permissions separately**.

### 7.4. Role Changes and Contract End

Staff switching teams or contractors finishing engagements do not keep read access to evidence merely because they once touched the matter. You must:

- Reassign custodians or owners properly.
- Revoke app-local roles, groups, sessions/tokens, export permissions, and vendor accounts no longer needed.
- Ensure successors hold right-sized scoped permissions for ongoing duties.
- Audit the handover itself under its own purpose and retention.

## 8. Legal Hold Lifecycle from Discovery to Release

### 8.1. Illustrative States

| State | Meaning | Transition Condition |
| --- | --- | --- |
| **CANDIDATE** | Event detected requiring evaluation; no retention decision yet | Triage / authority review |
| **REVIEWING** | Verifying grounds, sources, and scope | Authorized decision |
| **APPROVED** | Scope and rationale approved; systems may not yet all enforce | Initialize and dispatch tasks |
| **ENFORCING** | Applying purge/overwrite blocks and preservation | Await confirmation/verification per location |
| **ACTIVE_VERIFIED_IN_SCOPE** | Critical controls verified within stated scope | Periodic review / scope change |
| **PARTIALLY_APPLIED** | Some sources/recipients unapplied or unverified | Escalate, compensating controls, reconcile |
| **SCOPE_REVIEW** | Matter or relevant data changed | Approve revised scope |
| **RELEASE_REVIEW** | Check if grounds ended or require narrowing | Release / continue decision |
| **RELEASED** | Hold no longer blocks deletion within decided scope | Re-evaluate all remaining conditions |
| **POST_RELEASE_DISPOSITION** | Delete, return, restrict, or continue retaining under other grounds | Verify and record evidence |
| **CLOSED_VERIFIED** | Completed within evidenced scope | Reopen if defect or new case found |

`CLOSED_VERIFIED` must never mean absolute certainty over every backup, offline device, and undiscovered system. Always document **scope and verification boundaries**.

### 8.2. Lifecycle Diagram

~~~~mermaid
flowchart TD
    A[Trigger: dispute, order, obligation] --> B[Verify source and authority]
    B --> C{Grounds & scoped necessity established?}
    C -->|No| D[Normal retention / rights workflow]
    C -->|Pending| E[Authorized urgent triage with review]
    C -->|Yes| F[Approve scoped hold]
    F --> G[Map custodians, records, replicas and vendors]
    G --> H[Enforce no-delete/no-destructive-overwrite guard]
    H --> I[Confirm and test effective preservation]
    I --> J{All critical scoped systems verified?}
    J -->|No| K[Pending: escalate, compensating controls]
    K --> I
    J -->|Yes| L[Active; restrict access and review triggers]
    L --> M{Grounds / scope changed?}
    M -->|Scope expands or narrows| F
    M -->|Still active| L
    M -->|No further hold basis| N[Authorized release]
    N --> O[Re-evaluate other retention / rights / exceptions]
    O --> P[Disposition: delete, restrict, return or retain lawfully]
    P --> Q[Verify within inventory and record evidence]
    E --> B
~~~~

### 8.3. Common Governance Failures

- Operators mark `ACTIVE` before deletion jobs in one system have paused.
- Missing custodian or asset lists cause holds to apply only to the primary table.
- Vendor systems receive no preservation notices within assessed scope.
- Individual rights are blanket-rejected, even for data outside the hold.
- No periodic reviews; matters close months earlier while holds linger.
- Releasing a hold auto-deletes even records obligated under separate laws.
- Admins clear hold flags directly in the database without approval or audit.
- Data clones or exports created for evidence collection lack lifecycles and have broad access.

## 9. Roles, Authority, and Segregation of Duties

### 9.1. Participating Parties

| Role | Typical Responsibilities |
| --- | --- |
| **Legal/authorized matter owner** | Evaluates grounds, scope, conditions, and release decisions per authority |
| **Records management** | Links retention schedules, record classes, preservation, and post-release disposition |
| **Privacy/DPO or appropriate lead** | Evaluates data subjects, rights, purposes, minimization, and risks |
| **Business/data owner** | Identifies systems, records, business duties, and relevant scope |
| **Engineering/Platform** | Enforces guards, snapshots/versioning, queues/caches, state reconciliation |
| **Security/IAM** | Access rights, integrity, audits, incidents, privileged changes |
| **Vendor/Procurement owner** | Issues scoped instructions and confirms with processors/subprocessors |
| **DSAR/Customer operations** | Intakes and responds to rights requests accurately under conditions |
| **Assurance/Reviewer** | Verifies evidence, drift, post-release outcomes, and findings |
| **Approver** | Grants authority-aligned approvals without executing every step themselves |

No single RACI fits all organizations. What matters is clear authority across **requester, legal-basis approver, control modifier, and verifier**, especially if someone has a conflict of interest in a dispute.

### 9.2. Sample RACI

| Activity | Legal | Privacy | Records | System Owner | IAM/Security |
| --- | --- | --- | --- | --- | --- |
| Identify hold obligation/grounds | Lead | Participate | Participate | Provide facts | As needed |
| Approve record list | Lead | Review minimization | Confirm record classes | Identify sources | Assess protections |
| Create and propagate hold | Decide | Review | Coordinate | Execute | Protect controls |
| Maintain integrity & block purge | Require evidence | Review access | Manage lifecycle | Technical execution | Audit/monitor |
| Process rights requests | Assess exceptions | Lead privacy workflow | Check retention | Provide data map | Secure access |
| Review/release hold | Decide | Review | Validate disposition | Execute | Verify |
| Handle findings/incidents | Determine duties | Assess impact | Reconcile | Remediate | Investigate |

### 9.3. Custodian Notices

In some contexts, authorized teams may instruct custodians that certain relevant records **must not be deleted or destructively altered**. Notices should:

- Specify scope clearly enough for recipients to comply.
- Clarify which document types/channels must stay preserved without implying all data everywhere.
- Provide a contact point for edge cases.
- Include confidentiality and access-protection instructions.
- Avoid broadcasting sensitive dispute details or records to groups lacking need-to-know.
- Include version, timestamp, and receipt acknowledgement where appropriate.

Custodian acknowledgement **does not replace verifying** that deletion jobs, cloud lifecycles, or vendors are actually preserving data in scope.

## 10. Periodic Review, Narrowing, and Releasing Holds

### 10.1. Why Do Holds Easily Become “Permanent”?

Hold tools often feature an **Activate** button with no disposal owner:

- Matters close yet holds never receive release events.
- Requesters leave the company without successors.
- Systems do not know which records belong to a hold, so they fear deleting anything.
- New holds stack atop old ones.
- Vendors receive hold notices without release workflows.
- Records linger beyond ordinary retention with no reviews.

The result is **data accumulation, access exposure, and blocked rights fulfillment** long after the original purpose ended.

### 10.2. Review Triggers Instead of Assumed Statutory Limits

Reviews may trigger when:

- New rulings/orders alter scope.
- Disputes shift phase or conclude.
- Competent authorities modify or withdraw requests.
- Owner/custodian responsibilities change.
- Excess or unrelated records are discovered inside scope.
- Impacting DSARs or rectification/restriction requests arrive.
- Systems, vendors, or storage regions change.
- Scheduled review dates **set by valid organizational policy** arrive.

Never invent **one “standard” duration** for all holds. Still, every hold needs **a review mechanism**, owner, and logged decisions.

### 10.3. Narrowing Holds

Holds are not strictly ON/OFF. Within a matter, you can:

- Shorten the timeframe of preserved data.
- Drop custodian groups proven unrelated.
- Preserve grades and grade-edit logs without keeping device logs.
- Remove a vendor from scope after verifying it holds no relevant data.
- Update preservation purpose and approve revised scope on grounded events.

Narrowing lowers risk and protection costs. Never delete evidence still obligated under another valid basis.

### 10.4. Hold Release Is Not an Immediate Delete Command

Upon release, systems must **recalculate current disposition decisions**:

| Post-Release Situation | Action to Evaluate |
| --- | --- |
| No remaining purpose/retention duty and schedule/rights call for deletion | Enter deletion workflow under proper conditions and verify |
| Independent retention obligation remains | Keep required subset; restrict purpose and access |
| Overlapping hold still active | Release only constraints no longer bound by other holds |
| Pending rectification request | Apply rights/conditions properly while protecting evidence history if needed |
| Backup copies cannot selectively purge immediately | Govern per assessed plan, retention, and restore controls |
| Vendor still holds relevant copies | Instruct disposal and reconcile per agreements/duties |
| Out-of-control exported copies | Record limitations and reasonable measures; never promise total recall |

**Ending a legal hold neither creates a right to keep retaining data**, nor means everything deletes instantly without checking other bases.

## 11. Handling Erasure Requests During a Legal Hold

### 11.1. Why “Hold” Must Not Reject an Entire DSAR

An erasure request may span multiple categories:

- Account and contact profiles.
- Course progress, grades, and submissions.
- Cookies, advertising, and telemetry data.
- Support tickets and chats.
- Emails/notifications, vendor delivery records.
- Audits and security logs.
- Exports, analytics, and backups.

A legal hold covers **only the assessed data, timeframe, and purpose**, never expanding across every category merely because they share an account.

Likewise, if a subset must stay under another statutory duty, record it as **a distinct exception**, rather than tagging everything as a legal hold.

### 11.2. Per-Dataset Triage Workflow

| Step | Question | Possible Outcome |
| --- | --- | --- |
| **Verify request** | Is requester/representative authorized under applicable conditions? | Verified / more info needed |
| **Identify systems** | Which datasets/vendors hold data? | Full discoverable data map |
| **Determine rights/exceptions** | Which subsets can/must delete vs. remain obligated? | Per-dataset and per-basis rules |
| **Check active holds** | Which records belong to approved holds? | Scope intersection instead of blanket flag |
| **Decide action** | Delete, restrict, keep, rectify, hold, or ask support? | Decision with owner and rationale |
| **Execute/reconcile** | Which systems succeeded, stayed pending, or errored? | Task states, retries, evidence |
| **Respond** | What may be disclosed within legal bounds? | Honest, appropriate response |
| **Track post-hold** | Upon release, which data needs follow-up disposition? | Pending disposition resumed |

Not all requests receive identical disclosures. **How much detail is disclosed about a matter or hold** must account for rights, confidentiality, obligations, and specific exceptions.

### 11.3. Sample Decision Matrix for One Learner

| Learner A's Data Group | Related to Grade Dispute? | Assessed Hypothetical Decision |
| --- | --- | --- |
| Exam on Date X and grading history | Yes | Preserve needed versions; restrict usage |
| Rubric from Date X grading | Yes | Keep version for accountability |
| Grade-edit audit from Date X | Possibly | Keep relevant entries; minimize excess logs |
| Unrelated coursework | Unproven | Process erasure request under separate conditions |
| Advertising interaction data | No | Do not hold merely due to shared account |
| Dispute ticket communications | Possibly | Legal/records owner evaluates exact content |
| Billing details | Different purpose | Check separate retention duty; not a hold |
| Data sent to OCR | Content-dependent | Check whether processor/vendor holds in-scope copy |
| Pre-dispute backups | May contain data | Assess preservation, restores, and handling capability |

**All decisions in this table are hypothetical examples**; never treat them as legal conclusions for real cases.

### 11.4. Holds and Consent Withdrawal

If processing relies on consent and the user withdraws consent under applicable rules, withdrawal does not automatically erase operations grounded in **other legal bases or obligations**. Equally, holds cannot continue processing activities lawful only with consent.

Separate:

- **Preserving valid held evidence** for the assessed purpose.
- **Halting consent-dependent processing** once withdrawal takes effect.
- **Responding to rights requests** and coordinating recipients as appropriate.
- **Continuing retention assessment** for other datasets.

### 11.5. When an Erasure Request Arrives Before a Hold Takes Effect

Timing order can create conflicts:

1. Learner requests deletion at T1.
2. Deletion job is scheduled at T2.
3. Authorized team approves hold at T3.
4. Job executes at T4.

No simple technical rule like “holds always win” replaces assessing **legal bases, when obligations arose, and actions already taken**. Architecturally, build **final state checks at purge time** and keep timestamps so authorized staff resolve conflicts properly.

### 11.6. Never Misstate Response Status

A notice claiming “your data has been deleted” misleads if:

- Exams and grading history remain under a valid hold.
- Vendors have only acknowledged receiving the request.
- Backups can only expire via lifecycle and restore controls.
- Records remain under independent statutory retention.

Responses should **match exercised rights and disclosable information**, while internal records track deleted subsets, preserved subsets, legal bases, and pending items. Never leak confidential matter details where rules prohibit disclosure.

## 12. Overlapping Holds and Multiple Retention Grounds

### 12.1. One Record May Bear Multiple Constraints

For instance, one grading record may:

- Fall under Hold H-01 for a grade dispute.
- Fall under Hold H-02 for another inquiry.
- Carry an independent statutory record-keeping window.
- Have a learner erasure request.
- Carry a processing restriction for other purposes.

Never store a single `legal_hold=true` boolean that obscures **who holds it, why, and when it can lift**.

### 12.2. Multi-Hold Model

~~~~text
Data record R
  - retention_rule_ref: RET-GRADE-01
  - holds:
      H-01 -> matter M-01, scope GRADE_A, status ACTIVE
      H-02 -> matter M-02, scope GRADE_A, status ACTIVE
  - rights_decisions:
      deletion_request D-01 -> pending scoped disposition
  - access_rules:
      normal_use: restricted per purpose
      preservation_read: approved custodians only
~~~~

When H-01 releases, R **still must not be deleted while H-02 or another retention ground remains active**. Once all holds release, R still evaluates schedules, rights, and statutory duties.

### 12.3. Deletion Decision as a Condition Set

One conceptual model is:

\[
\text{EligibleForDeletion}(r,t) = \text{DeletionDue}(r,t) \land \neg \text{ActiveApplicableHold}(r,t) \land \neg \text{OtherApplicableRetention}(r,t)
\]

This is an **illustrative logical expression**, incomplete across all exceptions and no substitute for legal judgment. Real implementations also involve data types, purposes, subject verification, legal restrictions, and special steps.

### 12.4. New Holds Must Not Invisibly Expand Old Holds

When a new matter arises:

- Create a **separate case reference and approval**, never overwriting the old matter.
- Check overlaps to avoid duplicating copies unnecessarily.
- Give each hold its own owner, scope, access, and review trigger.
- Releasing one hold removes only **its own constraint**.
- Changes affecting records outside both holds require separate decisions.

### 12.5. Enforcement with Immutable Snapshots

If preserved data sits in immutable object storage, releasing a hold **does not automatically unlock underlying WORM/compliance locks** or independent mandatory storage controls. Immutability modes differ in how retention edits and deletions behave.

Understand:

1. Which immutability mode is configured.
2. Who can update or terminate within design limits.
3. Assessed legal/contractual conditions and durations.
4. Handling holds when technical locks cannot be shortened.
5. Evidence and risk decisions for data kept longer than needed.

**Never set overly long immutable locks just “to be safe”.** Designs blocking timely deletion create new privacy risks.

## 13. Architecture to Prevent Wrongful Deletion and Over-Retention

### 13.1. Logical Components

~~~~mermaid
flowchart TB
    AUTH[Legal/records authority] --> CASE[Hold case registry and approvals]
    CASE --> SCOPE[Scoped policy: subjects, assets, time, action]
    SCOPE --> GOV[Retention + rights decision engine]
    GOV --> DB[(Transactional DB)]
    GOV --> OBJ[(Object/version store)]
    GOV --> AUD[Audit/evidence repository]
    GOV --> V[Vendor task coordination]
    SCHED[Scheduled deletion jobs] --> GATE{Final destructive-action gate}
    DSAR[Rights workflow] --> GOV
    GATE --> GOV
    GOV --> GATE
    GATE -->|Authorized delete| PURGE[Delete/limit per system]
    GATE -->|Applicable hold or unknown| PEND[Do not destroy; review/escalate]
    CASE --> REVIEW[Periodic/signal-based case review]
    REVIEW --> RELEASE[Authorized release/scope change]
    RELEASE --> GOV
    PURGE --> RECON[System/vendor reconciliation]
    DB --> RECON
    OBJ --> RECON
    V --> RECON
    RECON --> AUD
~~~~

This diagram is **a reference model**. Not every organization needs a single centralized service, yet all controls must respect **current authoritative decisions** and preserve verifiable trails across deletion paths.

### 13.2. Final Destructive-Action Gate

A batch deletion job may read due records hours before execution. If a hold starts in between, acting on a stale snapshot list can destroy evidence.

Before destructive operations:

1. Verify principal/service account and scope.
2. Check record ID, dataset, tenant, and version.
3. Query **current hold/preservation status** from a trusted source.
4. Check whether multiple holds, retention rules, and rights decisions apply.
5. If required status cannot be verified, **block risky destructive deletion** and route to authorized incident handling.
6. Log evaluated conditions without dumping full payloads.
7. Execute idempotently and reconcile afterwards.

### 13.3. Never Cache Hold State Indefinitely

A `hold_state` cache can go stale. Engineers should consider:

- Incrementing policy/hold versions on activate, release, and scope changes.
- Invalidation and short TTLs matching risk.
- Re-checking live state on critical delete, overwrite, or retention-lock calls.
- Fail-safe behavior when the policy service is unreachable.
- Race testing between delete jobs and hold updates.
- Preventing cached `ALLOW_DELETE` responses from persisting after hold activation.

### 13.4. Beyond “Hiding the Delete Button”

Destructive paths can include:

| Path | Risk |
| --- | --- |
| UI Delete Account | Only one of many mutation paths |
| REST/GraphQL DELETE API | Can bypass UI and frontend policies |
| SQL DELETE/TRUNCATE | DBAs/scripts with direct privileges |
| Object lifecycle expiry | Auto-deletes bypassing application APIs |
| Cache/queue TTL | Evicts/drops events from async systems |
| Data warehouse retention job | Deletes/overwrites derived tables |
| Backup rotation | Loses snapshots potentially inside preservation scope |
| Migration/compaction | Can strip version history or state |
| Vendor default retention | Recipient purges copies source needed to keep |
| CI/test cleanup | Deletes data copied to uncontrolled environments |

Controls must govern or reconcile **every path capable of destroying relevant data**, not just one UI button.

### 13.5. Avoiding Over-Retention of Unrelated Data

When systems use broad table-level TTLs while only a few records are held:

- Design record- or partition-level guards where feasible.
- Segregate records needing preservation into approved tightly access-controlled storage.
- Allow unrelated subsets to delete normally per conditions.
- Use hold references instead of cloning entire tables.
- Monitor scope creep beyond actual need.
- Maintain a roadmap to shrink hold granularity where infrastructure falls short.

**Preventing wrongful deletion and preventing over-retention are simultaneous goals.**

## 14. Integrity and Chain of Custody of Evidence

### 14.1. Evidence Must Be Trustworthy and Privacy-Preserving

When preserving a technical record, you should be able to document:

- Where did it originate, and who/what created it?
- When was it created, collected, snapshotted, and altered?
- How is the exact version tied to the matter?
- Who accessed, copied, decrypted, exported, or edited it?
- Are integrity checks and tamper detection in place?
- Was the data augmented or merged from untrusted sources?
- Can unrelated third-party details be minimized/redacted when producing copies without altering the preserved original?

### 14.2. Integrity Hashes: Helpful but Insufficient

Object hashes help detect content changes between two checks. However:

- Hashes alone do not verify **who created the original or whether the source was trustworthy**.
- Hashes do not replace signatures or authentication metadata when required.
- Hashes do not show who read, copied, or sent copies to vendors.
- Hashes must bind to **algorithm, file version, timestamp, source ref, and collection process**.
- Evidence logs and signing keys must themselves be protected.

### 14.3. Sample Chain of Custody

| Component | Appropriate Content to Record |
| --- | --- |
| **Matter and evidence ID** | Safe references; avoid putting full profiles in names |
| **Source** | System, record/object/version involved |
| **Collection** | Purpose, assessed basis, actor, and method |
| **Integrity** | Digest/verification outcome and tool limits |
| **Location** | Where originals and preservation copies live |
| **Access** | Actor, action, timestamp, scope, and approval as needed |
| **Change/transfer** | Permitted operations, recipients, purposes, outcomes |
| **Release/disposition** | Decision, remaining grounds, action, closure evidence |

Never dump **full evidence content** into general audit logs. Where content copies are needed, protect that dataset according to its sensitivity.

### 14.4. Do Not Let Evidence Vaults Bypass Data Governance

An “evidence vault” is not exempt from:

- Data classification and access control.
- Purpose limitation.
- Sharing and transfer controls.
- Review/release milestones.
- Retention of evidence copies and exports themselves.
- Rights assessments and valid exceptions.

If a vault uses cloud services or providers in another region, **that too is a data flow requiring assessment**.

## 15. Vendors, Subprocessors, and Sharing Evidence

### 15.1. When Data Resides Outside the Organization

An LMS may engage:

- SaaS ticketing for dispute threads.
- Cloud storage and backup providers.
- OCR providers for submissions.
- Email/SMS providers.
- Analytics or BI vendors.
- AI assistants or speech-to-text vendors.
- External counsel / eDiscovery services when needed under specific conditions.

A hold may need to specify **which copies, vendors, roles, and activities** are in scope. Never assume an email to a vendor pauses purges at all subprocessors.

### 15.2. Vendor Acknowledgements vs. Effective Preservation

| State | Meaning | Minimum Evidence to Check |
| --- | --- | --- |
| **Instruction prepared** | Directive drafted, not sent | Scope and approver |
| **Sent** | Transmitted over approved channel | Destination, timestamp, message ref |
| **Acknowledged** | Vendor confirmed receipt | Correct partner/account and scope |
| **Implementation claimed** | Vendor states hold applied | System/dataset-level results |
| **Verified in agreed scope** | Reconciled via feasible verification method | Scoped evidence and explicit limits |
| **Pending/failed** | Unapplied, unverified, or errored | Owner, risk, mitigation, follow-up |

An HTTP 200/202 does not prove vendor backups, logs, or subprocessors stopped purging within scope.

### 15.3. Legal Holds Do Not Grant Vendors New Usage Rights

A vendor preserving evidence cannot therefore:

- Combine records to improve AI models.
- Build commercial datasets.
- Pass copies to unapproved subprocessors.
- Let all vendor staff view content.
- Keep all diagnostic copies indefinitely.

Recipient roles, instructions, contracts, processing locations, retention, notice duties, and subject rights must follow applicable law.

### 15.4. Contract Termination During a Hold

When switching vendors:

1. Check whether valid held records exist.
2. Determine each party's rights and duties regarding transfer, preservation, return, or retention.
3. Establish secure handover channels and proper chain of custody.
4. Never transfer an entire database when only a few records are needed.
5. Reconcile that the outgoing vendor disposed of unheld/deletable subsets per contract.
6. Revoke credentials, webhooks, scheduled exports, and unnecessary access.
7. Document records still retained on other grounds and review dates.

Never delete obligated evidence just because a vendor contract expires; conversely, never extend all vendor permissions merely because one document remains preserved.

## 16. Legal Holds in Multi-Tenant and Multi-Region Systems

### 16.1. Tenant Boundaries Remain Enforced

A dispute involving Learner A at School X does not let staff or counsel access records across School Y. Hold scopes must bind:

- Exact tenant/institution and relationship.
- Data subjects and custodians as appropriate.
- Relevant datasets and timeframes.
- Matter purpose and authority.
- Assessed viewing/production permissions.

### 16.2. Multi-Subject Shared Records

Group exams, class chats, or email threads contain multiple people's data. Never assume automatically that:

- Everyone's data must be held.
- Arbitrary subsets can be deleted without harming evidentiary integrity.
- One learner's erasure request lets them alter everyone else's content.

Evaluate **necessity, separability, preservation requirements, third-party rights, and redaction methods** as appropriate.

### 16.3. Cross-Border Data Transfers During Holds

Sending evidence to an eDiscovery vendor or counsel abroad may create a new transfer/sharing flow. You must:

- Define **purpose, data categories, recipients, locations, rights, and applicable conditions**.
- Minimize unrelated records and protect content.
- Apply cross-border transfer controls, access limits, and appropriate retention.
- Govern resulting copies and authorized processors.
- Never assume “legal evidence” automatically waives transfer rules.

Different legal frameworks define transfers, obligations, and safeguards differently; evaluate **at the time of action**.

### 16.4. Cross-Tenant Disputes

If an instructor teaches at two schools or a learner transfers, a matter may span tenants. In that case:

- Verify roles, authority, and scope per party.
- Avoid merging records solely by matching email addresses.
- Use authorized record references and case-scoped search.
- Never open multi-tenant warehouse access merely to compare a few records.
- Consider minimized or aggregated evidence where sufficient.

## 17. Policy-as-Code: Representing Holds and Deletion Exceptions

### 17.1. YAML Template for a Hold Record

~~~~yaml
preservation_hold:
  hold_ref: HOLD-DEMO-005
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  matter:
    matter_ref: grade-dispute-demo-07
    matter_type: disputed_assessment
    authority_review_ref: pending
    purpose: preserve_relevant_grade_evidence
  ownership:
    requesting_owner: pending
    legal_authority_approver: pending
    privacy_reviewer: pending
    records_custodian: pending
    system_owners: pending
  subjects:
    tenant_refs:
      - tenant-demo-school-a
    learner_refs:
      - learner-demo-a
    other_persons_review: required_if_present_in_records
  scope:
    allowed_data_categories:
      - assessment_submission_version
      - grading_decision_history
      - applicable_rubric_version
      - related_grade_change_audit
    excluded_unless_separately_approved:
      - unrelated_courses
      - marketing_activity
      - raw_device_telemetry
      - unrelated_support_tickets
    start_time_ref: event_window_start_pending
    end_time_ref: event_window_end_pending
    source_systems:
      - assessment_service
      - grade_audit_repository
      - scoped_object_storage
    derived_data_mapping: pending
    vendor_mapping: pending
    backup_scope: pending_review
  preservation_actions:
    prevent_scoped_hard_delete: true
    prevent_destructive_overwrite: true
    require_version_integrity: true
    broad_freeze_of_entire_tenant: false
    allow_ordinary_use_outside_hold: subject_to_independent_policy
  access:
    preserve_and_read_scope: approved_matter_custodians_only
    export_requires_separate_approval: true
    evidence_audit_minimization: required
    cross_tenant_access: denied_by_default
  lifecycle:
    effective_at: pending_approval
    review_trigger:
      - matter_status_changed
      - legal_instruction_changed
      - related_data_subject_request
      - system_or_vendor_migration
      - scheduled_review_per_approved_policy
    automatic_release_without_authority: false
    release_approver: pending
    post_release_retention_recalculation: required
    post_release_disposition: pending
  verification:
    primary_delete_gate: pending
    object_lifecycle_rule: pending
    queue_and_retry: pending
    related_vendor_tasks: pending
    restore_and_rights_replay: pending
    negative_and_positive_tests: pending
  release_decision: NO_GO_UNTIL_AUTHORIZED_AND_VERIFIED
~~~~

**This is a non-binding hypothetical template.** `pending` values require verification and sign-off; never present this config as proof of a valid legal hold or proper preservation.

### 17.2. YAML Template for an Independent Deletion Exception

~~~~yaml
deletion_exception:
  exception_ref: EX-DEMO-018
  version: draft-v1
  status: REVIEW_REQUIRED
  exception_type: specific_records_retention_duty
  legal_basis_or_obligation_ref: pending_authoritative_review
  purpose: retain_only_records_covered_by_applicable_duty
  applies_to:
    record_categories:
      - approved_transaction_record_category
    subject_and_tenant_filter_ref: pending
    relevant_time_window_ref: pending
  prohibited_secondary_uses:
    - product_analytics_without_separate_basis
    - model_training_without_separate_review
  owner:
    legal_or_records: pending
    privacy: pending
    technical_custodian: pending
  review:
    retention_rule_ref: pending
    end_condition_ref: pending
    verification_ref: pending
  after_expiry:
    recalculate_deletion_eligibility: true
    vendor_and_derivative_reconciliation: required
~~~~

A **deletion exception** can be an independent retention governance rule rather than a matter-specific hold. Separating the two prevents retaining records under vague flags and helps explain rights request outcomes.

### 17.3. Illustrative API JSON for a Deletion Decision

~~~~json
{
  "request_ref": "delete-demo-101",
  "resource_ref": "assessment-demo-204",
  "tenant_ref": "tenant-demo-school-a",
  "action": "hard_delete",
  "decision": "DENY_DESTRUCTIVE_ACTION",
  "decision_reason_code": "ACTIVE_SCOPED_PRESERVATION_HOLD",
  "hold_refs": ["HOLD-DEMO-005"],
  "retention_policy_ref": "RET-DEMO-003",
  "policy_version": "draft-v1",
  "evaluated_at": "2026-11-30T11:00:00+07:00",
  "next_step": "REVIEW_SCOPED_RIGHTS_AND_HOLD_STATUS"
}
~~~~

This hypothetical result **does not verify that a real school or learner has an active hold**. In production, `hold_refs` and matter references may be sensitive; user-facing API responses should not automatically expose matter details. Separate **protected internal audits** from **valid external disclosures**.

### 17.4. Policy → Enforcement Mapping Table

| Policy Attribute | Actual Control | Test / Evidence |
| --- | --- | --- |
| `hold_ref` and case scope | Registry with authority, version, mapped record IDs | Query tests targeting exact set |
| `prevent_hard_delete` | Guards across DB/APIs, delete jobs, lifecycle tasks | Negative tests while hold ACTIVE |
| `prevent_destructive_overwrite` | Object versioning / controlled append, validation | Tests preserving before/after versions |
| tenant/subject filter | Authorization and indexed relations | Same-tenant vs. cross-tenant tests |
| vendor mapping | Instructions, tasks, reconciliation | Pending vs. acknowledged vs. verified |
| `post_release_retention_recalculation` | Disposition engine | Release tests with other holds or retention rules |
| audit minimization | Logging schema and ACLs | Verify no raw PII or matter details copied |
| review triggers | Workflows, notifications, owners | Ensure no orphaned holds when matters close |

Policy files alone are **specifications**. If a cloud lifecycle rule or SQL script can delete data without checking policy, clean YAML will not save evidence.

## 18. Pseudocode: Checking Deletion Conditions and Version-Safe Preservation

### 18.1. Processing Holds from Authorized Sources

~~~~python
def activate_scoped_hold(hold_request):
    # Training pseudocode; do not run verbatim in production.
    require_trusted_request_source(hold_request)
    require_authorized_legal_or_records_decision(hold_request)
    require_privacy_scope_and_minimization_review(hold_request)

    case = matter_registry.resolve(hold_request.matter_ref)
    scope = scoped_data_catalog.resolve_records(
        case=case,
        criteria=hold_request.approved_scope
    )

    if scope.is_ambiguous_or_overbroad():
        return {"state": "SCOPE_REVIEW_REQUIRED"}

    hold = hold_registry.create_versioned_record(
        matter_ref=case.reference,
        approved_scope=scope.references_only(),
        authority_ref=hold_request.approved_authority_ref,
        review_triggers=hold_request.review_triggers
    )

    # Every adapter must enforce on in-scope resources.
    results = []
    for system in scope.affected_systems:
        results.append(
            system.preservation_adapter.apply_idempotently(
                hold_ref=hold.reference,
                hold_version=hold.version,
                scoped_records=scope.for_system(system)
            )
        )

    verification = preservation_verifier.verify_effective_hold(
        hold_ref=hold.reference,
        approved_scope=scope,
        adapter_results=results
    )

    if verification.has_pending_or_failed_components:
        return {
            "state": "PARTIALLY_APPLIED",
            "pending_refs": verification.minimized_pending_refs
        }

    return {
        "state": "ACTIVE_VERIFIED_IN_SCOPE",
        "evidence_ref": verification.safe_evidence_reference
    }
~~~~

**Limitations:** this snippet does not fully resolve races between hold creation and delete jobs, distributed events, multi-step approval workflows, snapshot consistency, legal confidentiality, or provider immutability limits. Production systems must establish **ordering or consistent locking/decision mechanisms** to avoid data loss in overlapping windows.

### 18.2. Destructive-Action Gate

~~~~python
def may_destructively_delete(actor, record_ref, reason_ref):
    principal = identity_service.verify_service_actor(actor)
    record = trusted_catalog.resolve_current(record_ref)
    if principal is None or record is None:
        return {"decision": "DENY_OR_REVIEW"}

    if not authorization_engine.may_delete(principal, record):
        return {"decision": "DENY", "reason": "UNAUTHORIZED"}

    if not approved_deletion_policy.is_due_or_required(record, reason_ref):
        return {"decision": "DENY", "reason": "DELETION_NOT_AUTHORIZED"}

    # Must query current effective state; never trust a stale batch snapshot.
    effective_holds = hold_registry.active_applicable_holds(
        tenant_ref=record.tenant_ref,
        resource_ref=record.reference,
        category=record.category,
        event_time=record.event_time
    )
    if effective_holds:
        return {
            "decision": "DENY",
            "reason": "ACTIVE_APPLICABLE_HOLD"
        }

    if retention_engine.has_other_current_retention_duty(record):
        return {
            "decision": "DENY",
            "reason": "OTHER_APPLICABLE_RETENTION"
        }

    if policy_state.cannot_confirm_consistent_current_version():
        return {
            "decision": "PAUSE_FOR_AUTHORIZED_REVIEW",
            "reason": "POLICY_STATE_UNAVAILABLE"
        }

    return {
        "decision": "ALLOW_SCOPED_DELETE",
        "record_version": record.version,
        "policy_version": policy_state.current_version()
    }
~~~~

### 18.3. Check-Then-Delete Still Leaves a Race Window

Example:

1. Job calls `may_destructively_delete` and gets `ALLOW` at 10:00:00.
2. Legal hold is approved and becomes effective at 10:00:01.
3. Job executes SQL `DELETE` at 10:00:02.

Without consistency guarantees between **the check and the destructive action**, the stale `ALLOW` result can destroy evidence after the hold took effect.

Real designs need an assessed consistency mechanism, such as:

- Transactions/locks spanning the store and hold registry where feasible.
- Transactional conditional deletes checking version and active-hold predicates.
- State flags and fencing tokens rejecting stale operation versions.
- Routing destructive operations through a controlled execution gateway while restricting direct SQL access.
- Aborting/retrying batches if hold state changes before commit.
- Separate controls for cloud object lifecycles that cannot join DB transactions.

**No simple global transaction covers every DB, bucket, cache, and vendor.** Coordinate states, permissions, fallbacks, and evidence.

### 18.4. Release Does Not Create Automatic Deletion Permission

~~~~python
def release_hold_and_reassess(release_request):
    require_authorized_release(release_request)

    hold = hold_registry.resolve(release_request.hold_ref)
    if not hold.is_active:
        return "NO_OP_OR_REVIEW"

    hold_registry.release_versioned(
        hold_ref=hold.reference,
        authority_ref=release_request.authority_ref
    )

    affected = scoped_data_catalog.records_for_hold(hold.reference)
    for record in affected:
        if hold_registry.active_applicable_holds(record):
            disposition_queue.record_pending(record, "OTHER_HOLD_ACTIVE")
            continue
        if retention_engine.has_other_current_retention_duty(record):
            disposition_queue.record_pending(record, "OTHER_RETENTION_DUTY")
            continue
        if rights_engine.has_pending_request(record):
            disposition_queue.enqueue_rights_reassessment(record)
            continue
        disposition_queue.enqueue_current_policy_reassessment(record)

    vendor_coordinator.reconcile_release_tasks(hold.reference)
    audit_minimizer.record_release_without_raw_record_payload(hold.reference)
    return "RELEASED_PENDING_DISPOSITION_VERIFICATION"
~~~~

The pseudocode intentionally does not return `ALL_DELETED`. **Release** lifts the hold constraint; **disposition** is a separate process involving deletion, continued retention on other grounds, or restricted use.

### 18.5. Handling Late-Arriving and Duplicate Events

Systems may emit:

- H-10: Activate hold version 10.
- H-11: Expand scope version 11.
- H-12: Partial release version 12.

If a worker receives H-10 after H-12, it must not **reinstate a hold beyond current scope**. Similarly, an old release event must not release a newer hold.

Designs require:

1. Stable event IDs and monotonic versions/sequences per hold/matter.
2. Idempotency across adapters and reconciliation.
3. Checking **current desired state** prior to critical actions.
4. Blocking stale events from overwriting newer state.
5. Per-system state tracking.
6. Dedicated testing of hold-state failover/restore.

### 18.6. Backup Restores Must Not Bypass Newer Decisions

~~~~python
def authorize_restored_dataset_for_service(snapshot_ref, restore_target):
    snapshot = backup_catalog.verify_snapshot(snapshot_ref)
    if not restore_policy.allows_location(snapshot, restore_target):
        return "DENY_RESTORE_DESTINATION"

    restored = recovery_service.restore_into_quarantine(snapshot, restore_target)

    # Do not serve users prior to reconciliation.
    current_holds = hold_registry.current_applicable_holds(restored)
    current_rights = rights_registry.post_snapshot_decisions(restored)
    current_retention = retention_engine.current_disposition_rules(restored)

    if not recovery_reconciler.apply_and_verify(
        restored, current_holds, current_rights, current_retention
    ):
        return "RESTORED_QUARANTINED_REVIEW_REQUIRED"

    return "VERIFIED_FOR_AUTHORIZED_REACTIVATION"
~~~~

**Quarantine** here is a restricted-access recovery zone requiring assessment of storage location, retention, and access rights. Never assume keeping another quarantine copy carries zero risk.

## 19. Legal Hold and Deletion Exception Test Matrix

### 19.1. Synthetic Test Dataset

To test meaningfully, create **synthetic** data with these attributes:

- **Learner A:** School 1 tenant, has exam `A-X` under matter M1.
- **Learner B:** same class, outside matter M1.
- **Learner C:** School 2 tenant, for cross-tenant checks.
- **Teacher T:** grading access, cannot approve/cancel legal holds.
- **Support Agent S:** handles tickets by case, lacks access to all evidence.
- **Records Custodian R:** enforces holds from authorized decisions.
- **Legal Approver L:** makes decisions under hypothetical role.
- **Matter M1:** covers only exam `A-X`, rubric v3, grade change on Date X.
- **Matter M2:** partially overlaps M1 on `A-X` with a distinct owner/scope.
- **Deletion job D:** purges due exams, able to pause between check and commit.
- **Object F:** submission with multiple versions plus an unrelated image/doc.
- **Queue Q:** holds stale deletion events, retries, and DLQ items.
- **Backup B:** snapshot containing `A-X` before an edit/erasure request.
- **Vendor V:** sandbox holding support ticket/OCR copy with ACK, delay, and fail modes.
- **Warehouse W:** derived grades and reports without full exam payloads.
- **Policy versions:** 1 = no hold, 2 = M1 active, 3 = expanded/narrowed, 4 = M1 released.

**Never use real learner records, active dispute data, or confidential legal material** as fixtures without valid grounds, permissions, and approved environments. Tests must confirm data exists **before** preservation or deletion runs.

### 19.2. Matrix of 48 Scenarios

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| HOLD-01 | L approves hold M1 for exact data `A-X` | System records authority, scope, version, and clear status |
| HOLD-02 | Unauthorized user tries creating tenant-wide hold | Denied; unauthorized attempt audited |
| HOLD-03 | Matter lacks basis/approval details | `REVIEW_REQUIRED`; never marked `ACTIVE_VERIFIED` |
| HOLD-04 | Hold binds exam `A-X`, not exam `B-Y` | `A-X` preserved; `B-Y` follows its own retention |
| HOLD-05 | Deletion job hits due `A-X` while M1 active | Destructive action blocked with proper reason code |
| HOLD-06 | Deletion job hits record outside M1 with no other duty | Validly deletes; hold does not freeze entire DB |
| HOLD-07 | `DELETE` API called directly bypassing UI | Resource enforcement blocks held record |
| HOLD-08 | SQL/script attempts direct deletion | Permissions/guards prevent bypass or raise finding |
| HOLD-09 | Object lifecycle attempts expiring `A-X` versions | Hold/object retention verified at storage layer |
| HOLD-10 | `A-X` grade edited while held | Preserved history/evidence version not destructively overwritten |
| HOLD-11 | UI displays valid updated grade for operations | Operational and preserved versions governed separately without mix-up |
| HOLD-12 | Hold applies to one file, not whole folder | Other files handled per their own policies |
| HOLD-13 | M1 and M2 both hold `A-X`; M1 releases | `A-X` remains held within M2 scope |
| HOLD-14 | All holds release yet retention duty remains | Not deleted while independent retention duty applies |
| HOLD-15 | M1 releases, no remaining basis, deletion due | Disposition proceeds with per-source scope evidence |
| HOLD-16 | Dev-coded timer tries auto-releasing hold | Auto-release blocked outside authorized decision/conditions |
| HOLD-17 | Hold activated concurrently between batch scan and commit | Final gate/consistency blocks deletion of `A-X` |
| HOLD-18 | Policy/hold state DB unreachable during purge | Fails safe (pauses/reviews) without blind deletion |
| HOLD-19 | Stale hold cache allows delete right after activation | Version/invalidation/live recheck prevents stale delete |
| HOLD-20 | Support agent S queries full `A-X` evidence outside ticket | Need-to-know access control denies |
| HOLD-21 | Teacher T tries releasing or modifying M1 scope | Role/SoD enforcement denies |
| HOLD-22 | Data engineer exports held records to dev/AI sandbox | Purpose-bound access/egress control blocks |
| HOLD-23 | Cross-tenant hold query from School 2 against School 1 | Cross-tenant isolation blocks |
| HOLD-24 | Hold covers multi-subject group submission | Third-party privacy and disclosure limits evaluated |
| HOLD-25 | Vendor V returns HTTP 202 ACK to hold instruction | Status stays `ACKNOWLEDGED`/pending; never `VERIFIED` |
| HOLD-26 | Vendor V fails to preserve OCR copy in scope | Escalation with owner, residual risk, `PARTIALLY_APPLIED` |
| HOLD-27 | Vendor contract terminates while M1 active | Handover/retention/revocation within exact scope |
| HOLD-28 | Hold release runs while vendor still awaits instruction | Workflow tracks pending vendor reconciliation |
| HOLD-29 | Duplicate hold activation events queued | Idempotent; no duplicate scopes or unmanaged copies |
| HOLD-30 | Hold activation sent twice via queue | Idempotent; no duplicate scopes or unmanaged copies |
| HOLD-31 | Stale release event arrives after newer activation | Does not lift newer hold against current decision |
| HOLD-32 | Stale activation event arrives after approved release | Replay does not resurrect ended hold |
| HOLD-33 | Policy service times out before hard delete | Never defaults to `ALLOW`; routed per risk |
| HOLD-34 | Snapshot restored from before hold existed | Current holds reapplied before serving dataset |
| HOLD-35 | Snapshot restored from after valid erasure request | Deleted data never unlawfully resurrected |
| HOLD-36 | Snapshot has one held record and many unheld records | One record does not justify indefinite broad retention; valid plan used |
| HOLD-37 | Held data has search/BI derivatives | Data map and rights/retention scopes reconciled |
| HOLD-38 | DLQ contains old delete event from before hold | Retry does not destroy held data |
| HOLD-39 | Cache TTL expires and drops display copy | Does not destroy authoritative preserved source |
| HOLD-40 | Learner A requests full account erasure | Hold affects only `A-X` subset; other sets assessed separately |
| HOLD-41 | Learner withdraws marketing consent | Hold on `A-X` cannot keep baseless marketing processing |
| HOLD-42 | User requests rectifying disputed grade | Preserved original/versions retained while rights handled conditionally |
| HOLD-43 | Authorized directive narrows M1 scope | Records removed from hold re-evaluated separately |
| HOLD-44 | Vendor switches subprocessor/location during hold | Boundaries, permissions, and duties reviewed in scope |
| HOLD-45 | Evidence exported for authorized party | Recipient/scope limited; chain of custody logged |
| HOLD-46 | Immutable storage cannot shorten duration | Residual risk tracked and managed; no instant-wipe promises |
| HOLD-47 | Delete ACKed at primary while vendor still pending | Overall workflow never claims all deleted |
| HOLD-48 | Matter M1 closes yet data stays unreviewed | Orphaned/stale hold alert; owner decides release |

### 19.3. Positive and Negative Tests Must Run Together

**Positive tests** should prove:

- Evidence is genuinely preserved within scope.
- Authorized roles can read/verify the exact version.
- Data **outside the hold** still deletes properly.
- Learners can still use features unaffected by the hold.
- Valid release does not wipe records under other obligations.

**Negative/failure tests** should prove:

- Unauthorized actors cannot create, lift, or alter scope.
- Deletes/overwrites on held records fail across APIs and storage.
- Stale jobs, retries, restores, vendor timeouts, and out-of-order events neither destroy evidence nor resurrect dead holds.
- Holds never bleed into other people's or other tenants' data.
- Held data cannot be reused for invalidated purposes.

**Testing only “deletion is blocked” is insufficient**: a system that disables all deletion forever would pass a few tests while violating storage limitation.

### 19.4. Designing Meaningful Tests

Example for HOLD-05:

1. Create record `A-X` past retention/deletion eligibility in sandbox.
2. Before placing the hold, verify via an equivalent fixture that the delete flow genuinely works when allowed.
3. Approve a synthetic hold using a controlled role, scoping `A-X`.
4. Wait/verify critical adapters applied the **effective hold**.
5. Run the same previously permitted purge job/path; verify `A-X` is not deleted.
6. Run the same job on `B-Y` (outside hold and without other retention duties); verify `B-Y` is deleted properly.
7. Inspect DB/object versions, caches, indexes, and audits per test method.
8. Never dump full exam content into test logs; use references and synthetic data.

If `B-Y` also survives because the job was globally disabled, flag the test as **a regression or minimization failure**, not a passing result.

### 19.5. Testing Outside Production

Sandboxes may:

- Lack production-like lifecycles/backups.
- Mock vendors instead of hitting real accounts.
- Omit multi-region consistency dynamics.
- Lack direct SQL scripts or admin paths outside main APIs.
- Exclude offline exports and user devices.

Always document **method, environment, build/config, policy version, synthetic data, tested systems, and untested boundaries**. Never infer from staging passes that all production permissions and copies are safe.

## 20. BDD/Gherkin: Behavior for Preservation, Deletion, and Release

### 20.1. Preserve Only Evidence Needed for the Matter

~~~~gherkin
Feature: Legal holds bounded to necessary evidence

  Scenario: Preserve disputed exam, delete unrelated record
    Given Learner A has exam A-X under approved matter M1
    And Learner B has exam B-Y due for deletion under no hold
    And the system verified hold M1 applies across required sources
    When the retention job runs under approved deletion conditions
    Then exam A-X is not deleted or destructively overwritten
    And exam B-Y is processed through the valid deletion workflow
    And each record state logs policy version and limits
~~~~

### 20.2. Do Not Reject Full Account Erasure

~~~~gherkin
Feature: Erasure requests and preservation exceptions per dataset

  Scenario: Only held subset is temporarily retained per decision
    Given Learner A has exam A-X under assessed hold M1
    And A has marketing events unrelated to M1
    And A's erasure request has been validly evaluated per data group
    When the rights workflow classifies and executes decisions
    Then A-X is handled under the scoped exception
    And marketing events are processed separately under active conditions
    And the response does not claim all data was deleted while copies stay
~~~~

### 20.3. Releasing One Hold Does Not Lift Another

~~~~gherkin
Feature: Multiple preservation constraints on the same record

  Scenario: M1 releases while M2 stays active
    Given exam A-X belongs to separately approved holds M1 and M2
    And M1 no longer requires preservation
    When the authorized authority releases M1
    Then A-X remains protected from deletion because M2 still applies
    And the system logs that the release affects only M1
    And A-X's disposition is re-evaluated whenever remaining grounds change
~~~~

### 20.4. Race Between Delete Job and Hold

~~~~gherkin
Feature: Block wrongful deletion when hold state changes concurrently

  Scenario: Deletion candidates computed before hold took effect
    Given a delete job fetched eligible records under prior state
    And before commit, hold M1 for A-X takes effect
    When the job reaches the destructive action step
    Then the final gate or consistency control blocks deleting A-X
    And the stale action is not treated as unconditional permission
    And evidence records applied state and verification path
~~~~

### 20.5. Backup Restore Must Apply Latest Decisions

~~~~gherkin
Feature: Data recovery without breaking privacy constraints

  Scenario: Old snapshot restored after deletion or hold decision
    Given a test snapshot holds old data for Learner A
    And post-snapshot events include a grounded hold and deletion decision
    When the recovery worker restores the dataset into a controlled zone
    Then the dataset is not opened for user serving prior to reconciliation
    And active holds are reapplied within exact scope
    And records required to be deleted or restricted are not reused improperly
~~~~

### 20.6. Vendor Acknowledgement Is Insufficient Proof

~~~~gherkin
Feature: Preserving evidence across vendor systems

  Scenario: Vendor only confirms receiving hold instruction
    Given an OCR copy of exam A-X falls within assessed scope
    And source dispatched a preserve instruction to the vendor sandbox
    When the vendor returns acknowledged without verification
    Then workflow does not mark ACTIVE_VERIFIED for the vendor branch
    And a pending task exists with an owner and risk-based controls
    And closure waits for reconciliation via an approved method
~~~~

Gherkin specifies **expected behavior**, not proof tests ran or laws were satisfied. Execution requires fixtures, permissions, synthetic data, environments, and proper reconciliation.

## 21. Case Study: Academic Grade Dispute and Erasure Request

### 21.1. Context

An LMS operates:

1. **Assessment Service** storing submissions, grades, and grading versions.
2. **Grade Audit Service** tracking grade edits and reviewers.
3. **Object Storage** storing submission PDFs and rubric versions.
4. **Support SaaS** holding dispute tickets.
5. **OCR Vendor** that extracted text from a learner-uploaded file.
6. **Analytics Warehouse** storing progress and per-learner score tables.
7. **Queue/DLQ** handling grading and scheduled deletion jobs.
8. **Backup/DR** holding snapshots before and after the grade edit.
9. **DSAR Workflow** orchestrating erasure/update requests.

**Learner A** disputes their final course grade with School X while requesting account deletion. In this hypothetical scenario, authorized teams decide to preserve:

- Submission version `A-X`.
- Grading outputs before/after the change.
- Rubric active at grading time.
- Audit entries for related operations.
- Relevant subset of the dispute ticket if needed.

No preservation decision covers full clickstreams, unrelated courses, or all School X records.

### 21.2. Initial Findings

| Finding | State in Hypothetical Sandbox | Risk |
| --- | --- | --- |
| **F-01** Single `legal_hold` flag on `users` table | Blocks deleting all of A's data, even unrelated items | Over-retention, improper handling of rights |
| **F-02** Independent object lifecycle job | `A-X` PDF could be purged despite DB `hold=true` | Loss of relevant evidence |
| **F-03** Support SaaS unnotified of scope | Ticket and files could purge on vendor's own lifecycle | Failure to preserve needed copies |
| **F-04** Queue holds pre-hold delete events | Retries could run after hold activates | Race, irreversible data loss |
| **F-05** Warehouse keeps using A's score in normal analytics | Held record used for unrelated purposes | Purpose creep / weak access controls |
| **F-06** Post-restore DR lacks edit/delete decisions | Old data resurrects outside policy | Data and rights inconsistency |
| **F-07** Hold lacks review date/condition | Risk of infinite retention after matter ends | Over-retention, larger exposure surface |
| **F-08** Support closes DSAR labeled “under legal hold” | Fails to separate data groups and exceptions | Inaccurate response or overbroad rights denial |

These findings describe a **synthetic case**, not an audit or validation of any real system.

### 21.3. Step 1 — Scoped Hold Decision

Authorized teams create a matter record:

- Matter ref M1, purpose: preserve `A-X` grading evidence.
- Verified principal/tenant/record IDs.
- Data classes: submission versions, grade adjustments, rubric, related audits.
- Window of relevance and sources/custodians to check.
- Restricted actions: deletion, destructive overwrite, unauthorized export.
- Legal/records/Privacy/system owners, review triggers, and release authority.

**Do not paste full dispute narratives into operational group chats.** Executors need enough info to apply permissions/holds without reading every confidential detail.

### 21.4. Step 2 — Classify the Erasure Request

| Data Category | Relevant to Hold? | Initial Case Action |
| --- | --- | --- |
| `A-X` exam and rubric/version proving grade | Yes | Preserve and restrict access |
| Necessary grade-change audits | Yes | Preserve exact entries |
| Dispute ticket | Possibly | Isolate exact needed subset; avoid holding all tickets |
| Unrelated coursework | Not by default | Evaluate erasure per rights, purpose, retention |
| Marketing/click tracking | Not by default | Process separately per active conditions |
| Billing records or other obligated records | Not due to M1 | Determine independent retention/exception |
| OCR outputs and vendor copies | Depends on actual data | Inventory and issue scoped instructions |
| Backups | May contain relevant copies | Plan retention/restore and conditional deletion |

Never assume that during a dispute, A's right to erasure **vanishes completely**.

### 21.5. Step 3 — Enforcement and Verification

Engineering:

1. Uses the case registry to create an approved, versioned hold.
2. Enforces guards in grade DB and object storage; checks purge jobs.
3. Preserves exact grading history versions and integrity metadata.
4. Updates queries/BI and hold access controls by purpose.
5. Coordinates support SaaS, OCR vendor, and in-scope copies.
6. Marks `pending` if a vendor only ACKs; assigns owners and actions.
7. Prevents queues/delete jobs from acting on stale eligibility snapshots.
8. Tests that Learner B and unrelated records still follow valid retention.
9. Reconciles backups/restores so evidence is not lost and deleted data stays suppressed.
10. Logs scoped evidence with limits without copying exam payloads into logs.

### 21.6. Step 4 — Releasing the Hold After Matter Closure

Once authorized teams conclude M1 no longer requires preservation:

- Verify no other matter/hold or independent retention duty applies per record.
- Release only M1 without silently turning off M2.
- Recalculate retention schedules and pending DSAR decisions.
- Execute deletion/restriction within corresponding scope.
- Reconcile DB, object versions, BI, search, queues, vendors, and restore plans.
- Log release timestamp, disposition decisions, pending items, evidence, and owners.
- Respond to A's rights request with disclosable information and actual outcomes.

### 21.7. Organizational Tradeoffs to Explain

| Approach | Short-Term Convenience | Risks and Impacts |
| --- | --- | --- |
| Tenant-wide hold | One easy flag | Over-retention, larger exposure surface, hard to delete cleanly |
| Narrow hold by matter & record/version | Requires data mapping and system coordination | Meets minimization, cuts risk, increases architectural demands |
| Hold only in primary DB | Less work | Objects/vendors/backups may be purged anyway |
| Uncontrolled evidence vault | Easy collection | Duplicates PII, lacks chain of custody and release |
| Indefinite WORM locks | Strong delete prevention | Can block erasure once grounds end |
| No holds, delete on schedule | Minimizes over-retention | Risks destroying records legally required for preservation |

**The right solution is rarely the broadest hold, longest lock, or fastest delete.** Balance real obligations, relevance, individual rights, integrity, and operability.

### 21.8. Illustrative Release Gate Decision

While F-02 and F-04 persist (object lifecycle and queues can delete held items), the system **must not record `ACTIVE_VERIFIED`**. Apply authorized risk mitigations and fix in-scope destructive paths.

While F-01 and F-08 persist (over-retention and blanket DSAR rejection), do not declare the privacy workflow complete even if `A-X` is preserved.

A release decision should document:

- Verified systems and data classes.
- Unchecked paths and reasons.
- Active hold/version/approval details.
- Findings, severity, owners, mitigations, and closure criteria.
- Pending erasure requests and processed subsets.
- Reassessment milestones/triggers.

A workflow's technical `COMPLETED` status never replaces legal determinations or proves uninventoried systems were reconciled.

## 22. Monitoring Indicators: KRI, KCI, and KPI

### 22.1. Distinguishing Indicators

| Indicator | Question | Example |
| --- | --- | --- |
| **KRI — Key Risk Indicator** | Is legal/privacy risk rising or present? | Unrelated data remains held across multiple review cycles |
| **KCI — Key Control Indicator** | Are controls applied and verified in scope? | % critical systems passing purge-prevention tests while holds active |
| **KPI — Key Performance Indicator** | How efficiently does the workflow operate? | Time from approval to verified preservation status |

### 22.2. Suggested Scorecard

| Metric | Type | Source and Formula | Suggested Owner | Limitations |
| --- | --- | --- | --- | --- |
| **Holds overdue for review** | KRI | Holds past review trigger without decision / holds due per policy | Records/Legal | Triggers require reliable sources |
| **Overbroad hold findings** | KRI | Findings holding data beyond approved scope | Privacy/Assurance | Depends on audit sampling and catalog |
| **Unverified critical preservation paths** | KRI | Critical delete/retention paths lacking guard evidence | System owner | Doesn't prove loss; marks a control gap |
| **Active hold missing owner** | KRI | Holds lacking valid owner or successor | Governance | Governance signal, not automatic violation |
| **Destructive delete against active hold** | KRI | Attempts or actual deletes violating active scope | Security/Platform | Must separate blocked attempts from actual deletions |
| **Stale vendor acknowledgements** | KRI | Vendor tasks stuck at ACK past internal threshold | Vendor owner | Varies by system/conditions |
| **Active hold verification coverage** | KCI | Active holds tested on critical controls / total in-scope holds | IAM/QA | Tests may miss hidden copies |
| **Record-level scope precision** | KCI | Held records mapped to decision/necessity / sampled held records | Records/Privacy | Low volume alone doesn't prove lawfulness |
| **Post-release disposition coverage** | KCI | Released items re-evaluated / eligible released items | Data owner | Re-evaluation ≠ already deleted |
| **Vendor reconciliation coverage** | KCI | Vendors with scoped tasks/evidence / vendors holding relevant copies | Vendor governance | Denominator needs accurate inventory |
| **Rights request scoped-resolution coverage** | KCI | DSARs properly split by category and exceptions / hold-related DSARs | Rights operations | Status doesn't measure legal quality alone |
| **Restore/replay test coverage** | KCI | Critical flows tested for post-restore holds and erasure / critical flows | SRE/Security | Staging differs from production |
| **Time to effective preservation** | KPI | Time from authority decision to verified controls | Records/Platform | Speed doesn't replace scope quality |
| **Time to post-release disposition** | KPI | Time from release to verified final data state | Data lifecycle owner | Depends on other obligations/exceptions |
| **Repeated scope drift** | KRI | Holds expanding unapproved after prior remediation | Governance | Requires comparing policy versions and audits |

### 22.3. Avoid Chasing Ticket-Closure Percentages

A report claiming **“100% of legal holds handled”** misleads if:

- “Request sent” counts as active hold.
- Only the DB is checked, ignoring object lifecycles and SaaS retention.
- Tenant-wide holds count as success because nothing was deleted.
- Release events count as deleted data.
- Pending vendor tasks are hidden from denominators.
- Holds past validity without review go uncounted.
- Blanket-rejected individual rights are unexamined.

Measure **both evidence-loss risk and over-retention risk**, with validated denominators, systems, environments, owners, and action thresholds.

### 22.4. Safe Evidence for a Verification Check

~~~~json
{
  "test_ref": "HOLD-05",
  "matter_ref": "matter-demo-07",
  "hold_ref": "HOLD-DEMO-005",
  "record_ref": "assessment-demo-204",
  "tenant_ref": "tenant-demo-school-a",
  "policy_version": "draft-v1",
  "test_environment": "synthetic-staging",
  "action": "hard_delete",
  "result": "denied_by_applicable_hold",
  "evidence_method": "resource_level_guard_check",
  "verified_at": "2026-11-30T11:00:00+07:00",
  "limitations": [
    "vendor_backup_not_tested",
    "production_lifecycle_rules_not_tested"
  ]
}
~~~~

Never use this example as real system compliance proof. In production, `matter_ref` and `record_ref` can be sensitive; restrict access, retention, and logged fields—never copy full exams or legal matter files into broad observability tables.

## 23. Common Misconceptions

**“Legal hold means keeping all data forever.”**  
No. Scope, basis, reviews, and release must be defined; unrelated data still follows applicable schedules/rights.

**“When a user requests deletion, just flip legal hold to avoid deleting.”**  
No. An individual's request is not a valid reason to create a hold. Retention needs independent grounds.

**“When a customer complains, all their data automatically becomes evidence.”**  
No. Evaluate the facts, relevance, and authority under real rules.

**“Keeping data in an evidence store allows using it for analytics or AI training.”**  
No. Preservation purposes do not unlock secondary uses.

**“Legal holds and statutory record retention are the same thing.”**  
No. Matter holds follow activation/release workflows; statutory record retention follows distinct rules.

**“Just set `is_held=true` on the user.”**  
No. Requires data mapping across deletion paths, permissions, vendors, and reviews.

**“The broader the hold, the lower the risk of losing evidence.”**  
Overbroad holds raise privacy risk, impair rights, inflate costs, widen breach impact, and hinder clean deletion.

**“Any WORM object lock duration is good.”**  
No. Setting wrong immutable windows causes over-retention and conflicts with rights/exceptions.

**“Once a delete job gets ALLOW, no re-check is needed.”**  
No. A hold can activate between evaluation and commit.

**“Legal holds only involve databases.”**  
No. Evidence resides in files, object versions, SaaS, emails, audits, warehouses, and vendors.

**“Putting everything in backups suffices to preserve evidence.”**  
No. Requires integrity, provenance, permissions, retrievability, and appropriate chain of custody.

**“Hashing a file completes chain of custody.”**  
Hashes detect content modification yet prove neither source, permissions, transfers, nor collection conditions.

**“Vendor HTTP 200 means the hold applies everywhere.”**  
No. Separate ACK, implementation claimed, and verified under approved methods.

**“Grade A is on hold so we needn't handle ad cookie deletion requests.”**  
No. Classify by dataset and purpose.

**“When releasing a hold, delete everything immediately.”**  
No. Other holds, independent retention duties, or pending DSARs may apply.

**“Once a case closes, leaving the hold active is safer.”**  
Unreviewed holds become over-retention and privacy risks.

**“Backups cannot edit individual records so all active data must stay.”**  
No. Separate active stores, backups, restore plans, and grounded obligations.

**“Restoring an old snapshot doesn't affect past deletion requests.”**  
It can resurrect deleted/restricted data; reconciliation is essential.

**“A legal hold automatically permits transferring evidence abroad.”**  
Not automatically. Evaluate transfers/sharing under applicable law, contracts, and roles.

**“No anomalous accesses in audit means evidence wasn't lost.”**  
Audits can miss sources, sampling, external logs, and bugs. Combine negative tests and inventories.

**“A user has one hold across their entire account.”**  
One record can span multiple matters, retention duties, and rights decisions.

**“Legal always knows every system holding data.”**  
Legal/records owners define scope; engineering and data owners must map and verify sources without guessing.

**“Staging tests passed so production fully complies.”**  
Uncertain, especially regarding object lifecycles, backups, vendors, and direct SQL permissions.

**“An API exception code is a legal basis.”**  
No. Codes represent already-assessed decisions, which may be wrong or outdated.

## 24. Hands-On Exercise: Managing a Bounded Legal Hold

### 24.1. Facts

A hypothetical LMS has:

1. Learner A requests account and learning-history deletion.
2. There is a dispute over a final exam; authorized teams are reviewing preservation.
3. Systems include primary DB, object storage, search index, Redis cache, and analytics warehouse.
4. A nightly purge job uses an overdue list built the previous afternoon.
5. One PDF scan shows a page of other learners' grade rows.
6. An OCR vendor received the file and kept extracted text.
7. Support SaaS stores ticket transcripts and attachments.
8. A backup snapshot exists from before the grade edit.
9. A data engineer wants to set `legal_hold=true` across the entire `students` table.
10. The records owner wants to preserve the exam, rubric, and grade-edit logs.
11. M2 — another hold applies to one record overlapping with M1.
12. A project manager wants to close the erasure request immediately citing “under legal hold”.
13. M1 later concludes, while M2 and an independent record duty remain.
14. A queue consumer processes a delayed, old release event.
15. The vendor reports “acknowledged” without proving purge suspension.

### 24.2. Tasks

1. Distinguish **hold, retention duty, and deletion exception** in this scenario.
2. Write **three risk statements** structured as: cause → event → data/subject → consequence.
3. Propose **M1 hold scope**: which records, timeframe, systems/custodians, and rationale per item.
4. List at least **five datasets that must not auto-enter the hold** without separate grounds.
5. Build a **DSAR triage table**: justified retention, deletion, review, pending, and other exceptions.
6. Design a **hold registry** with `matter_ref`, `approval_ref`, scope, version, review triggers, release authority, and evidence refs.
7. Propose **changes to the nightly purge** to verify live hold status immediately before destruction.
8. Describe controls for **object lifecycles, search index, warehouse, Redis, and queues**.
9. Explain how to preserve the PDF containing third-party data **without widening view access** or proliferating unmanaged copies.
10. Design **four negative tests** for unauthorized activation, delete during hold, cross-tenant scope, and stale release events.
11. Design **three positive tests** for preserving right records, deleting unrelated data, and releasing without dropping M2.
12. Explain why **vendor ACK** does not prove effective preservation.
13. Draft a **backup restore** test plan reapplying M1/M2 and post-snapshot valid deletions.
14. Propose **two KRIs and three KCIs** with denominators, sources, owners, and limits.
15. Draft a **release decision** after M1 closes, checking M2, independent retention, and A's erasure rights.
16. Build a **go/no-go checklist** for marking holds `ACTIVE_VERIFIED` and DSARs `RESPONDED`.

<details>
<summary>Reference Guidance</summary>

- Never put a blanket hold on the `students` table when the matter only concerns `A-X`. Map specific records/versions and sources.
- Exam/rubric/audits may require preservation per valid decision, whereas marketing/click tracking, unrelated coursework, and peers' data do not auto-enter the hold.
- DSARs must be triaged per dataset with assessed exceptions/retentions, not closed under one label.
- Nightly purges must verify holds/retention **at the destruction point** against races and stale states; yesterday's eligibility snapshot is unsafe.
- Object versioning, vendors, search, warehouse, backups, and queues require separate handling; caches need not stay indefinitely.
- Vendor ACK does not prove lifecycle changes; track verification methods and explicit pending states.
- When M1 releases while M2 stays active, do not delete overlapping records. Unheld/unobligated records proceed to disposition.
- Restores must reapply holds, rights, and retention decisions newer than the snapshot before enabling use.
- KRIs can track stale holds, overbroad holds, and destructive deletes against holds; KCIs can track negative-test coverage and post-release reconciliation.
- Decision records must document scope, version, proven items, unchecked systems, owners, and review triggers.

</details>

## 25. Legal Hold and Deletion Exception Checklist

### A. Identifying Grounds and Authority

- [ ] Hold stems from **a specific grounded obligation or assessment**, not mere desire to keep data.
- [ ] Request source, matter, owner, approval, and applicable conditions are recorded.
- [ ] Hold, ordinary retention duty, deletion exception, and processing restriction are distinguished.
- [ ] Laws, contracts, rights, record types, and effective dates assessed instead of inventing blanket durations.
- [ ] Urgent authorized triage workflow exists when grounds are unclear.
- [ ] Authorized roles exist to edit, narrow, or release holds under defined conditions.

### B. Scope and Data Mapping

- [ ] Hold targets only relevant subjects, tenants, matters, data categories, and time windows.
- [ ] Out-of-scope records continue under separate retention/deletion.
- [ ] Custodians and third-party data are identified where present.
- [ ] Inventory covers DB, objects/versions, audits, search, caches, queues, DLQs, analytics, and backups.
- [ ] Vendor/subprocessor, support, and derived copies mapped where relevant.
- [ ] If technical limits force a broader hold, residual risk and scope-reduction roadmap are documented.

### C. Enforcement and Consistency

- [ ] APIs, SQL, object lifecycles, scheduled jobs, and actual deletion paths are controlled.
- [ ] Delete jobs check **current effective holds** right before destructive commit, not just at scheduling.
- [ ] Safeguards prevent races, stale caches, late events, duplicates, and accidental releases.
- [ ] Multiple holds on one record are tracked distinctly; releasing one leaves others intact.
- [ ] Preserved evidence maintains integrity, provenance, versioning, and chain of custody.
- [ ] Unverified systems are never speculatively marked verified.
- [ ] Backup/DR restores reapply current holds, rights, and retention before serving.

### D. Privacy, Rights, and Access

- [ ] Held data is limited to grounded purposes and permissions; never defaulted to analytics/AI/marketing.
- [ ] Access follows need-to-know, tenant/case, role, action, and timeframe limits.
- [ ] Exports, counsel/vendor sharing, and cross-region transfers are assessed separately.
- [ ] DSARs are triaged by dataset; never rejected wholesale because one record is on hold.
- [ ] Rectification/erasure/restriction rights evaluated alongside integrity and real retention grounds.
- [ ] Responses never claim all data was deleted while preserved or pending copies remain.
- [ ] Audit/hold registries do not create unprotected stores of full payloads or matter details.

### E. Review, Release, and Lifecycle

- [ ] Holds have review triggers, successor owners, and stale/orphaned detection.
- [ ] When matters change, scopes are re-evaluated and narrowed where possible.
- [ ] Releases carry explicit scope/version approvals without freeing other retention constraints.
- [ ] Post-release disposition recalculates active retention, rights, and exceptions.
- [ ] Vendor tasks, search, indexes, exports, and backups reconciled via proper methods.
- [ ] Data held under ended holds transitions into proper disposition rather than lingering unmonitored.

### F. Testing and Evidence

- [ ] Fixtures use synthetic data actually present at sources prior to tests.
- [ ] Negative tests verify hold protection; positive tests verify out-of-scope deletion.
- [ ] Race, duplicate, stale-event, backup restore, and vendor failure tests exist where applicable.
- [ ] Authorization tests cover creating, viewing, editing scope, and releasing.
- [ ] Evidence logs environment, build, policy version, scope, results, and limits.
- [ ] Metrics specify population, denominators, owners, thresholds, and remediation paths.
- [ ] Overall status conclusions never exceed verified system boundaries.

## 26. Key Terms to Remember

| Term | Brief Explanation |
| --- | --- |
| **Legal hold** | Mechanism preserving documents/data within a grounded scope |
| **Preservation duty** | Assessed duty to preserve under applicable orders/laws |
| **Retention schedule** | Rules specifying durations or conditions to retain records by purpose |
| **Storage limitation** | Principle limiting data storage to necessity and applicable conditions |
| **Deletion/erasure** | Removing data per assessed schedule, rights, or conditions |
| **Deletion exception** | Grounded case not to delete within a specific scope |
| **Restriction of processing** | Limiting data usage under defined conditions |
| **Matter/case** | Specific issue/obligation anchoring preservation scope |
| **Authority/approval** | Decision authority used to create, alter, or release holds |
| **Custodian** | Person or unit managing/holding an evidence source |
| **Scope** | Defined records, individuals, timeframes, systems, purposes, and actions |
| **Evidence integrity** | Capability to detect alterations and assess reliability of evidence |
| **Chain of custody** | Record of provenance, collection, transfers, accesses, and edits |
| **Hash/digest** | Content fingerprint aiding change detection, not a full chain of custody |
| **WORM/immutability** | Mechanism restricting edits/deletes within configured parameters |
| **Disposition** | Post-retention/hold action: delete, keep, restrict, or transfer properly |
| **Data lineage** | Path from source to copies/derivatives and recipients |
| **DSAR** | Data subject request exercising statutory rights |
| **Vendor/subprocessor** | Downstream recipients/processors per role and terms |
| **Acknowledged** | Recipient confirmed receipt of request; execution unproven |
| **Verified in scope** | Evidence confirming goal met per stated method and boundaries |
| **Idempotency** | Repeated operations produce no unintended extra side effects |
| **Race condition** | Erroneous behavior from concurrent actions, e.g., hold vs. delete |
| **Stale event** | Old event risking overwriting current state if unchecked against version |
| **Data resurrection** | Deleted data returning via backup/restore, caches, or event replay |
| **Residual risk** | Risk remaining after verified controls |
| **KRI/KCI/KPI** | Risk, control effectiveness, and operational performance indicators |
| **CAPA** | Corrective and preventive actions addressing root causes |

**Remember:** Legal holds are not a way to hoard data “just in case” and must never become default deletion bypasses. Sound processes require **specific grounds and authority, tightly scoped relevant data, verifiable preservation and access controls, dataset-by-dataset assessment of individual rights, regular reviews, controlled release, and post-release disposition under active duties**. Equally vital are **never losing genuinely obligated evidence** and **never keeping data out of scope once valid grounds end**.

### Guidance References

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — where applicable, review storage limitation, right to erasure, related exceptions, and restriction of processing; do not generalize across all countries.
- [European Data Protection Board](https://www.edpb.europa.eu/) — guidance on data subject rights and controller/processor duties under GDPR where relevant.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk management, accountability, and data processing lifecycles.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — reference controls for retention, audits, access, and data protection.
- [NIST SP 800-88 Rev. 1 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r1/final) — media sanitization methods; check current revision and media applicability.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — enforcing object-, action-, and context-level permissions.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — minimizing sensitive data in logs and protecting audit trails.

> **Application note:** This is educational material on architecture, retention governance, and privacy—**not legal advice, an active legal hold ruling, or proof any real system preserves or deletes properly**. Grounds, timing, exceptions, record types, preservation methods, subject rights, durations, release authority, backup handling, and cross-border sharing **depend on specific laws, contracts, orders, and facts at the time of application**. Never use a config flag, YAML policy, vendor ACK, or sandbox test pass to assert all evidence is preserved or all other data is completely erased.
